from __future__ import annotations

from dataclasses import dataclass, field
from urllib.parse import parse_qs, unquote, urlparse
import json
import logging
import re

from bs4 import BeautifulSoup
from django.conf import settings
import requests

from .catalog import infer_manufacturer
from .common import clamp_page_limit, merge_records, normalize_records
from .motorcycle_schema import EXTRACTION_SECTIONS, field_prompt_for_keys

logger = logging.getLogger(__name__)

SEARCH_URL = "https://html.duckduckgo.com/html/"
BRAVE_SEARCH_URL = "https://api.search.brave.com/res/v1/web/search"
FIRECRAWL_SCRAPE_URL = "https://api.firecrawl.dev/v2/scrape"


@dataclass
class PageSnapshot:
    url: str
    text: str
    title: str = ""
    fetch_engine: str = "requests"


@dataclass
class FallbackScrapeResult:
    records: list[dict]
    reference_urls: list[str]
    source_pages: list[dict] = field(default_factory=list)
    engine_used: str = "discovery+requests+groq"


def fallback_scrape_motorcycles(
    query: str,
    page_limit: int | None = None,
    mode: str = "focused",
    year: str = "",
    country: str = "US",
) -> FallbackScrapeResult:
    if not settings.GROQ_API_KEY:
        raise RuntimeError("GROQ_API_KEY is not configured.")

    page_limit = clamp_page_limit(page_limit)
    urls = discover_source_urls(query=query, limit=page_limit, mode=mode, year=year, country=country)
    if not urls:
        raise RuntimeError("No search results were found for the fallback scraper.")

    try:
        from groq import Groq
    except ImportError as exc:
        raise RuntimeError("groq is not installed.") from exc

    client = Groq(api_key=settings.GROQ_API_KEY)
    records: list[dict] = []
    source_pages: list[dict] = []

    for url in urls:
        report = {
            "url": url,
            "status": "discovered",
            "fetch_engine": "",
            "title": "",
            "record_count": 0,
            "error_message": "",
        }
        try:
            snapshot = fetch_page_snapshot(url=url, mode=mode)
            report["status"] = "fetched"
            report["fetch_engine"] = snapshot.fetch_engine
            report["title"] = snapshot.title

            if not snapshot.text:
                report["status"] = "failed"
                report["error_message"] = "No visible text was extracted."
                source_pages.append(report)
                continue

            extracted = extract_structured_bikes(
                client=client,
                query=query,
                source_url=url,
                page_text=snapshot.text,
                mode=mode,
                year=year,
                country=country,
            )
            report["record_count"] = len(extracted)
            report["status"] = "extracted" if extracted else "fetched"
            records.extend(extracted)
        except Exception as exc:
            report["status"] = "failed"
            report["error_message"] = str(exc)
            logger.exception("Fallback scraping failed for url=%s", url)
        finally:
            source_pages.append(report)

    normalized = merge_records(records, engine="discovery+requests+groq")
    if not normalized:
        raise RuntimeError("Fallback scraping did not extract any motorcycle data.")

    logger.info("Fallback scraper returned %s records for query=%s", len(normalized), query)
    return FallbackScrapeResult(
        records=normalized,
        reference_urls=urls,
        source_pages=source_pages,
    )


def discover_source_urls(
    query: str,
    limit: int,
    mode: str = "focused",
    year: str = "",
    country: str = "US",
) -> list[str]:
    urls: list[str] = []
    for search_query in _discovery_queries(query=query, mode=mode, year=year, country=country):
        if settings.BRAVE_SEARCH_API_KEY:
            urls.extend(brave_search_result_urls(search_query, limit=limit))
        if len(urls) < limit:
            urls.extend(duckduckgo_search_result_urls(search_query, limit=limit))
        urls = _dedupe_urls(urls)
        if len(urls) >= limit:
            break
    return urls[:limit]


def duckduckgo_search_result_urls(query: str, limit: int) -> list[str]:
    response = requests.get(
        SEARCH_URL,
        params={"q": query},
        headers=_request_headers(),
        timeout=settings.REQUEST_TIMEOUT,
    )
    response.raise_for_status()

    soup = BeautifulSoup(response.text, "html.parser")
    urls: list[str] = []

    for anchor in soup.select("a.result__a, .links_main a, a[data-testid='result-title-a']"):
        href = _clean_search_href(anchor.get("href", ""))
        if not _is_http_url(href):
            continue
        urls.append(href)
        if len(_dedupe_urls(urls)) >= limit:
            break

    return _dedupe_urls(urls)


def brave_search_result_urls(query: str, limit: int) -> list[str]:
    response = requests.get(
        BRAVE_SEARCH_URL,
        params={"q": query, "count": min(limit, 20), "country": "us", "search_lang": "en"},
        headers={
            **_request_headers(),
            "Accept": "application/json",
            "x-subscription-token": settings.BRAVE_SEARCH_API_KEY,
        },
        timeout=settings.REQUEST_TIMEOUT,
    )
    response.raise_for_status()
    payload = response.json()
    results = payload.get("web", {}).get("results", [])
    urls = [result.get("url", "") for result in results]
    return _dedupe_urls([url for url in urls if _is_http_url(url)])[:limit]


def fetch_page_snapshot(url: str, mode: str = "focused") -> PageSnapshot:
    if settings.FIRECRAWL_API_KEY and mode == "deep":
        try:
            snapshot = fetch_firecrawl_markdown(url)
            if len(snapshot.text) > 500:
                return snapshot
        except Exception:
            logger.exception("Firecrawl scrape failed for url=%s", url)

    snapshot = fetch_requests_text(url)
    if len(snapshot.text) > 500 or mode != "deep":
        return snapshot

    if settings.PLAYWRIGHT_FALLBACK_ENABLED:
        try:
            rendered = fetch_playwright_text(url)
            if len(rendered.text) > len(snapshot.text):
                return rendered
        except Exception:
            logger.exception("Playwright fallback failed for url=%s", url)

    return snapshot


def fetch_requests_text(url: str) -> PageSnapshot:
    response = requests.get(
        url,
        headers=_request_headers(),
        timeout=settings.REQUEST_TIMEOUT,
    )
    response.raise_for_status()

    soup = BeautifulSoup(response.text, "html.parser")
    title = soup.title.get_text(" ", strip=True) if soup.title else ""
    for tag in soup(["script", "style", "noscript", "svg", "form", "header", "footer"]):
        tag.decompose()

    text = soup.get_text(separator=" ", strip=True)
    text = re.sub(r"\s+", " ", text)
    return PageSnapshot(url=url, title=title, text=text[: settings.MAX_PAGE_TEXT_CHARS], fetch_engine="requests")


def fetch_firecrawl_markdown(url: str) -> PageSnapshot:
    response = requests.post(
        FIRECRAWL_SCRAPE_URL,
        headers={
            "Authorization": f"Bearer {settings.FIRECRAWL_API_KEY}",
            "Content-Type": "application/json",
        },
        json={
            "url": url,
            "formats": ["markdown"],
            "onlyMainContent": True,
            "location": {"country": "US", "languages": ["en-US"]},
            "timeout": settings.REQUEST_TIMEOUT * 1000,
        },
        timeout=settings.REQUEST_TIMEOUT + 10,
    )
    response.raise_for_status()
    payload = response.json()
    data = payload.get("data") or payload
    markdown = data.get("markdown") or data.get("content") or ""
    title = data.get("metadata", {}).get("title", "")
    return PageSnapshot(url=url, title=title, text=markdown[: settings.MAX_PAGE_TEXT_CHARS], fetch_engine="firecrawl")


def fetch_playwright_text(url: str) -> PageSnapshot:
    from playwright.sync_api import sync_playwright

    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(headless=True)
        page = browser.new_page(user_agent=_request_headers()["User-Agent"])
        page.goto(url, wait_until="networkidle", timeout=settings.REQUEST_TIMEOUT * 1000)
        title = page.title()
        text = page.locator("body").inner_text(timeout=settings.REQUEST_TIMEOUT * 1000)
        browser.close()

    text = re.sub(r"\s+", " ", text)
    return PageSnapshot(url=url, title=title, text=text[: settings.MAX_PAGE_TEXT_CHARS], fetch_engine="playwright")


def fetch_visible_text(url: str) -> str:
    return fetch_requests_text(url).text


def extract_structured_bikes(
    client,
    query: str,
    source_url: str,
    page_text: str,
    mode: str = "focused",
    year: str = "",
    country: str = "US",
) -> list[dict]:
    section_names = ["general_information", "engine", "dimensions_and_capacities"]
    if mode == "deep":
        section_names = list(EXTRACTION_SECTIONS.keys())

    partial_records: list[dict] = []
    for section_name in section_names:
        keys = EXTRACTION_SECTIONS[section_name]
        try:
            section_records = extract_section_records(
                client=client,
                query=query,
                source_url=source_url,
                page_text=page_text,
                section_name=section_name,
                keys=keys,
                year=year,
                country=country,
            )
            partial_records.extend(section_records)
        except Exception:
            logger.exception("Groq extraction failed for section=%s url=%s", section_name, source_url)

    return merge_records(partial_records, engine=f"groq:{settings.GROQ_MODEL}")


def extract_section_records(
    client,
    query: str,
    source_url: str,
    page_text: str,
    section_name: str,
    keys: list[str],
    year: str = "",
    country: str = "US",
) -> list[dict]:
    completion = client.chat.completions.create(
        model=settings.GROQ_MODEL,
        temperature=0,
        response_format={"type": "json_object"},
        messages=[
            {
                "role": "system",
                "content": (
                    "You extract motorcycle facts from raw web content. "
                    "Return valid JSON only. Never invent missing specs."
                ),
            },
            {
                "role": "user",
                "content": _section_prompt(
                    query=query,
                    source_url=source_url,
                    page_text=page_text,
                    section_name=section_name,
                    keys=keys,
                    year=year,
                    country=country,
                ),
            },
        ],
    )

    content = completion.choices[0].message.content or '{"motorcycles": []}'
    payload = json.loads(content)
    records = normalize_records(payload, fallback_sources=[source_url], engine=f"groq:{settings.GROQ_MODEL}")
    for record in records:
        metadata = record.setdefault("_metadata", {})
        metadata["section"] = section_name
    return records


def search_result_urls(query: str, limit: int) -> list[str]:
    return duckduckgo_search_result_urls(f"{query} motorcycle specs price", limit=limit)


def _section_prompt(
    query: str,
    source_url: str,
    page_text: str,
    section_name: str,
    keys: list[str],
    year: str = "",
    country: str = "US",
) -> str:
    year_rule = f'- Prefer model year "{year}" when present.' if year else "- Extract the model year when the page states it."
    return f"""
Extract the "{section_name}" motorcycle data that matches this request: "{query}".

Return a JSON object with this shape:
{{
  "motorcycles": [
    {{
      "manufacturer": "",
      "year": "",
      "model": "",
      "model_url": "{source_url}"
    }}
  ]
}}

Allowed field keys for this step:
{field_prompt_for_keys(keys)}

Rules:
- Extract only motorcycles that are clearly relevant to the request.
- Prefer {country}-market model data.
{year_rule}
- Always include manufacturer, model, year if visible, and model_url.
- Use "{source_url}" as model_url unless a more exact model page URL appears in the page.
- Use plain numeric US units where possible: USD MSRP without currency symbols, cc, bhp, ft lbs, lb, gal, inches, mph.
- Use "N/A" only when the page proves the value is not applicable.
- Do not infer yes/no features. If the page does not state it, leave it blank.
- If nothing relevant is present, return {{"motorcycles": []}}.

Webpage text:
{page_text}
""".strip()


def _discovery_queries(query: str, mode: str = "focused", year: str = "", country: str = "US") -> list[str]:
    manufacturer = infer_manufacturer(query)
    year_text = f"{year} " if year else ""
    country_text = "USA" if country.upper() == "US" else country

    queries: list[str] = []
    if manufacturer:
        queries.append(f"site:{manufacturer.search_domain} {year_text}{query} motorcycle specs MSRP")
        queries.append(f"site:{manufacturer.search_domain} {year_text}{manufacturer.name} motorcycles")

    queries.append(f"{year_text}{query} motorcycle official specs MSRP {country_text}")
    queries.append(f"{year_text}{query} motorcycle horsepower torque weight seat height")

    if mode == "deep":
        queries.append(f"{year_text}{query} motorcycle ABS traction control tire size wheelbase")
        queries.append(f"{year_text}{query} motorcycle model page official")

    return _unique_strings(queries)


def _clean_search_href(href: str) -> str:
    if not href:
        return ""
    parsed = urlparse(href)
    if "duckduckgo.com" in parsed.netloc and parsed.path.startswith("/l/"):
        encoded_url = parse_qs(parsed.query).get("uddg", [""])[0]
        return unquote(encoded_url)
    return href


def _request_headers() -> dict[str, str]:
    return {
        "User-Agent": (
            "Mozilla/5.0 (X11; Linux x86_64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/124.0.0.0 Safari/537.36"
        )
    }


def _dedupe_urls(urls: list[str]) -> list[str]:
    output: list[str] = []
    seen: set[str] = set()
    for url in urls:
        cleaned = url.strip()
        if not _is_http_url(cleaned):
            continue
        parsed = urlparse(cleaned)
        key = f"{parsed.netloc.lower()}{parsed.path.rstrip('/')}".lower()
        if key in seen:
            continue
        seen.add(key)
        output.append(cleaned)
    return output


def _is_http_url(url: str) -> bool:
    return bool(url and url.startswith(("http://", "https://")))


def _unique_strings(values: list[str]) -> list[str]:
    output: list[str] = []
    seen: set[str] = set()
    for value in values:
        cleaned = re.sub(r"\s+", " ", value).strip()
        key = cleaned.lower()
        if not cleaned or key in seen:
            continue
        seen.add(key)
        output.append(cleaned)
    return output
