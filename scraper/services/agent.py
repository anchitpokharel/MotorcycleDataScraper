from dataclasses import dataclass, field
from pathlib import Path
import logging

from django.conf import settings
from pydantic import BaseModel, Field, create_model

from .common import clamp_page_limit, merge_records, normalize_records
from .exporter import export_motorcycles_to_excel
from .motorcycle_schema import EXCEL_COLUMNS, field_prompt
from .scraper import fallback_scrape_motorcycles

logger = logging.getLogger(__name__)


MotorcycleSpecItem = create_model(
    "MotorcycleSpecItem",
    **{
        column.key: (
            str,
            Field(
                default="",
                description=column.label.replace("\n", " ") or column.key,
            ),
        )
        for column in EXCEL_COLUMNS
        if column.key != "row_number"
    },
)


class BikeSearchResult(BaseModel):
    motorcycles: list[MotorcycleSpecItem] = Field(
        default_factory=list,
        description="Unique motorcycles that match the user query and the workbook schema",
    )


@dataclass
class ScrapeOutcome:
    records: list[dict[str, str]]
    engine_used: str
    reference_urls: list[str]
    source_pages: list[dict] = field(default_factory=list)


def run_agentic_scrape(
    query: str,
    page_limit: int | None = None,
    mode: str = "focused",
    year: str = "",
    country: str = "US",
) -> ScrapeOutcome:
    page_limit = clamp_page_limit(page_limit)
    mode = mode if mode in {"focused", "deep"} else "focused"

    if mode == "deep":
        return _run_deep_pipeline(query=query, page_limit=page_limit, year=year, country=country)

    return _run_focused_pipeline(query=query, page_limit=page_limit, year=year, country=country)


def _run_focused_pipeline(query: str, page_limit: int, year: str = "", country: str = "US") -> ScrapeOutcome:
    try:
        return _run_scrapegraph_search(query=query, page_limit=page_limit, year=year, country=country)
    except Exception:
        logger.exception("Primary ScrapeGraphAI pipeline failed for query=%s", query)
        fallback = fallback_scrape_motorcycles(
            query=query,
            page_limit=page_limit,
            mode="focused",
            year=year,
            country=country,
        )
        return ScrapeOutcome(
            records=fallback.records,
            engine_used=fallback.engine_used,
            reference_urls=fallback.reference_urls,
            source_pages=fallback.source_pages,
        )


def _run_deep_pipeline(query: str, page_limit: int, year: str = "", country: str = "US") -> ScrapeOutcome:
    records: list[dict] = []
    reference_urls: list[str] = []
    source_pages: list[dict] = []
    engines: list[str] = []
    errors: list[str] = []

    try:
        scrapegraph = _run_scrapegraph_search(query=query, page_limit=page_limit, year=year, country=country)
        records.extend(scrapegraph.records)
        reference_urls.extend(scrapegraph.reference_urls)
        source_pages.extend(scrapegraph.source_pages)
        engines.append(scrapegraph.engine_used)
    except Exception as exc:
        errors.append(f"ScrapeGraphAI: {exc}")
        logger.exception("Deep ScrapeGraphAI pass failed for query=%s", query)

    try:
        fallback = fallback_scrape_motorcycles(
            query=query,
            page_limit=page_limit,
            mode="deep",
            year=year,
            country=country,
        )
        records.extend(fallback.records)
        reference_urls.extend(fallback.reference_urls)
        source_pages.extend(fallback.source_pages)
        engines.append(fallback.engine_used)
    except Exception as exc:
        errors.append(f"Fallback: {exc}")
        logger.exception("Deep fallback pass failed for query=%s", query)

    merged = merge_records(records, engine="+".join(engines))
    if not merged:
        raise RuntimeError("; ".join(errors) or "No motorcycle records were extracted.")

    return ScrapeOutcome(
        records=merged,
        engine_used="+".join(engines) or "deep-pipeline",
        reference_urls=_unique_strings(reference_urls),
        source_pages=source_pages,
    )


def export_records_to_excel(records: list[dict[str, str]], destination: Path) -> Path:
    return export_motorcycles_to_excel(records=records, destination=destination)


def _run_scrapegraph_search(query: str, page_limit: int, year: str = "", country: str = "US") -> ScrapeOutcome:
    if not settings.SGAI_API_KEY:
        raise RuntimeError("SGAI_API_KEY is not configured.")

    return _run_scrapegraph_v2_search(query=query, page_limit=page_limit, year=year, country=country)


def _run_scrapegraph_v2_search(query: str, page_limit: int, year: str = "", country: str = "US") -> ScrapeOutcome:
    try:
        from scrapegraph_py import ScrapeGraphAI
    except ImportError as exc:
        raise ImportError("ScrapeGraphAI v2 client is not installed.") from exc

    sgai = ScrapeGraphAI(api_key=settings.SGAI_API_KEY)
    response = sgai.search(
        query,
        num_results=page_limit,
        prompt=_build_search_prompt(query, year=year, country=country),
        schema=BikeSearchResult.model_json_schema(),
        location_geo_code=country.lower(),
    )

    status = _response_get(response, "status")
    error_message = _response_get(response, "error")
    if status and str(status).lower() not in {"success", "completed"}:
        raise RuntimeError(error_message or "ScrapeGraphAI v2 search request failed.")

    data = _response_get(response, "data") or response
    result = (
        _response_get(data, "json_data")
        or _response_get(data, "json")
        or _response_get(data, "result")
        or data
    )
    reference_urls = _extract_reference_urls(data)
    records = normalize_records(result, fallback_sources=reference_urls, engine="scrapegraphai-v2-search")

    if not records:
        raise RuntimeError("ScrapeGraphAI v2 returned no motorcycle records.")

    logger.info(
        "ScrapeGraphAI v2 returned %s records for query=%s",
        len(records),
        query,
    )
    return ScrapeOutcome(
        records=records,
        engine_used="scrapegraphai-v2-search",
        reference_urls=reference_urls,
        source_pages=[
            {
                "url": url,
                "status": "extracted",
                "fetch_engine": "scrapegraphai",
                "record_count": 0,
                "error_message": "",
            }
            for url in reference_urls
        ],
    )


def _build_search_prompt(query: str, year: str = "", country: str = "US") -> str:
    year_rule = f'- Prefer model year "{year}" when present.' if year else "- Extract model year only when the source states it."
    return f"""
Search the web for US motorcycle information that matches the query: "{query}".
Use up to the selected number of websites and extract only motorcycles that are available
or announced for the {country} market.

For each matching motorcycle, return the richest possible workbook row using these field keys:
{field_prompt()}

Rules:
- Include only motorcycles or bikes that clearly match the query.
- Prefer official manufacturer US pages first, then reputable specification pages, then dealer listings.
- Use the exact model page URL in model_url and the manufacturer US homepage in manufacturer_url when available.
{year_rule}
- Use plain numeric US units where possible: USD MSRP without currency symbols, cc, bhp, ft lbs, lb, gal, inches, mph.
- Use "N/A" only where the source proves the value is not applicable, such as cc for an electric motorcycle.
- Use empty strings for missing values.
- Deduplicate repeated motorcycles across sources.
- Do not infer safety/electronic features unless the source states them.
""".strip()


def _response_get(response, key: str):
    if isinstance(response, dict):
        return response.get(key)
    return getattr(response, key, None)


def _extract_reference_urls(data) -> list[str]:
    reference_urls = _response_get(data, "reference_urls") or []
    if reference_urls:
        return [str(url) for url in reference_urls if url]

    results = _response_get(data, "results") or []
    urls: list[str] = []
    for result in results:
        url = _response_get(result, "url")
        if url and url not in urls:
            urls.append(str(url))
    return urls


def _unique_strings(values: list[str]) -> list[str]:
    output: list[str] = []
    seen: set[str] = set()
    for value in values:
        cleaned = str(value).strip()
        key = cleaned.lower()
        if not cleaned or key in seen:
            continue
        seen.add(key)
        output.append(cleaned)
    return output
