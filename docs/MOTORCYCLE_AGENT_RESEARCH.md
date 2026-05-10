# Motorcycle Data Agent Research

Current date researched: 2026-05-09

## Target Workbook Contract

The pasted workbook has a much richer contract than the first app version:

- 69 columns from `Manufacturer` through `Max Speed (mph)`
- three top rows for section headers, column labels, and notes
- grouped sections: General Information, Engine, Transmission, Electronic Rider Aids, Electronics, Convenience/Comfort, Dimensions & Capacities, Performance
- pick-list sheets for standardized values like year, manufacturer, style, engine type, final drive, yes/no feature state, and gear count
- 936 example rows spanning 2023-2026, with 2025 and 2026 as the dominant model years

The app now stores full workbook-shaped records in `BikeRecord.data` while keeping the old display columns (`brand`, `model`, `engine`, `price`, `source`) for the UI.

## Best Tool Fit

### 1. ScrapeGraphAI v2 Search and Extract

Use this as the first production path because the project already uses ScrapeGraphAI and its current v2 API supports web search plus structured extraction with JSON Schema/Pydantic.

Relevant docs:

- Search supports `num_results` up to 20, `prompt`, `schema`, country localization via `location_geo_code`, and recency filters: https://docs.scrapegraphai.com/services/search
- Extract can pull typed JSON from a URL, raw HTML, or markdown with a schema: https://docs.scrapegraphai.com/services/extract
- Scrape can return markdown, HTML, links, images, screenshots, and structured JSON: https://docs.scrapegraphai.com/services/scrape
- Crawl handles multi-page same-site crawling with depth/page limits and fetch config: https://docs.scrapegraphai.com/services/crawl

Recommended use in this app:

- Use `search(..., location_geo_code="us")` to discover US-market model pages.
- Use a strict 69-column schema so the LLM is always targeting the workbook.
- For brand sites with many model pages, use Crawl/Scrape to gather model URLs first, then extract per model page.

### 2. Firecrawl Agent/Scrape/Crawl

Use Firecrawl as the strongest upgrade when you need autonomous navigation and better handling of JavaScript-heavy manufacturer sites.

Relevant docs:

- Agent can search, navigate, and extract structured data without requiring URLs; it accepts Pydantic/Zod schemas and optional URLs: https://docs.firecrawl.dev/features/agent
- Scrape converts pages to markdown/HTML/screenshots/images and supports JSON schema extraction: https://docs.firecrawl.dev/features/scrape
- Search can return web results and optionally scrape full content from each result: https://docs.firecrawl.dev/features/search
- Crawl recursively discovers and scrapes pages, handles sitemaps, JavaScript rendering, and rate limits: https://docs.firecrawl.dev/features/crawl

Recommended use in this app:

- Add Firecrawl as an optional provider for brands where ScrapeGraphAI misses pages.
- Run Agent in batches by manufacturer or by 3-5 known URLs, because Firecrawl notes that large structured outputs should be split into smaller runs.
- Use Scrape JSON mode for known model URLs because it is cheaper and synchronous compared with autonomous Agent runs.

### 3. Tavily Search/Extract/Map

Use Tavily for URL discovery and content retrieval, not as the final structured-data extractor.

Relevant docs:

- Search supports max results up to 20, raw content, country boosting, include/exclude domains, and search depth choices: https://docs.tavily.com/documentation/api-reference/endpoint/search
- Extract pulls markdown/text from one or more URLs and has an advanced mode for more data including tables and embedded content: https://docs.tavily.com/documentation/api-reference/endpoint/extract
- Map discovers site URLs with path/domain filters and depth/breadth limits: https://docs.tavily.com/documentation/api-reference/endpoint/map

Recommended use in this app:

- Use Search for candidate model pages with `country="united states"` and `include_domains` for official manufacturer domains.
- Use Map on manufacturer websites to discover `/motorcycle/`, `/models/`, `/supersport/`, `/adventure/`, and similar pages.
- Feed the URLs into ScrapeGraphAI Extract, Firecrawl Scrape JSON, or Groq structured extraction.

### 4. NHTSA vPIC

Use vPIC as a seed and validation source, not as the final spec database.

Relevant docs:

- NHTSA says vPIC is manufacturer-reported data and includes motorcycles among vehicle categories: https://vpic.nhtsa.dot.gov/About
- The API lists makes/models by year and vehicle type, including motorcycle-like filters: https://vpic.nhtsa.dot.gov/api/Home/Index
- NHTSA’s manufacturer page lists available motorcycle manufacturers and points to vPIC as centralized manufacturer-reported data: https://www.nhtsa.gov/vehicle-manufacturers

Recommended use in this app:

- Use vPIC to seed `make + year + motorcycle` candidates.
- Use it to avoid missing brands and obvious model names.
- Do not rely on it for MSRP, horsepower, rider aids, suspension, seat height, tires, or performance columns.

### 5. Playwright / Apify / Crawlee

Use these when API-based scrapers cannot reliably fetch dynamic sites or when you want scheduled large-scale crawling.

Relevant docs:

- Playwright Python is a general-purpose browser automation API and supports Chromium/WebKit/Firefox: https://playwright.dev/python/docs/intro
- Apify/Crawlee supports HTTP crawlers and Playwright crawlers for JavaScript-rendered content, and Apify stores structured results in datasets: https://docs.apify.com/sdk/python/docs/guides/crawlee

Recommended use in this app:

- Keep local Playwright as a fallback for official pages where content is rendered client-side and API scrapers return empty markdown.
- Use Apify if this becomes a scheduled production crawler with monitoring, proxies, and persisted datasets.

## Recommended Production Pipeline

1. Seed sources:
   - Start from known manufacturer list plus vPIC make/model/year queries.
   - Add manual official US homepage URLs for brands that vPIC names differently.

2. Discover model URLs:
   - Use ScrapeGraphAI Search v2 and Tavily Search/Map with US localization.
   - Prefer official manufacturer US URLs.
   - Keep result URLs in a `SourcePage` table if this grows further.

3. Extract per page:
   - Known official URL: ScrapeGraphAI Extract or Firecrawl Scrape JSON with the 69-column schema.
   - Unknown/multi-domain search: Firecrawl Agent or ScrapeGraphAI Search.
   - Fallback: requests + BeautifulSoup + Groq structured output.

4. Validate:
   - Pydantic schema parses all outputs.
   - Normalize units into the workbook's US columns.
   - Never infer feature flags unless a source states them.
   - Save source URL and optionally confidence/field provenance for audit.

5. Persist:
   - Store the full workbook row in `BikeRecord.data`.
   - Keep legacy UI fields as denormalized display helpers.

6. Export:
   - Use `openpyxl` to write the workbook shape, section headers, notes, pick lists, validations, filters, and hyperlinks.
   - Export blanks for unknown values rather than hallucinating.

## Why Not One Giant Agent Run?

The sample workbook has nearly a thousand rows and 69 columns. One giant prompt will be expensive, brittle, and likely to omit rows. The reliable pattern is many smaller jobs:

- one manufacturer/year batch
- or one discovered model URL per extraction
- then merge/dedupe in Python

That also lets you rerun only failed brands instead of regenerating the entire workbook.

## Implemented In This Django App Now

The current project implements a practical local version of the research architecture:

- Focused and Deep scrape modes
- manufacturer-aware discovery queries through `scraper/services/catalog.py`
- Brave Search API support when `BRAVE_SEARCH_API_KEY` is configured
- DuckDuckGo HTML discovery fallback
- ScrapeGraphAI v2 Search first, legacy SearchScraper fallback
- requests/BeautifulSoup page fetching
- optional Firecrawl v2 scrape fallback in Deep mode when `FIRECRAWL_API_KEY` is configured
- optional Playwright fallback in Deep mode if Playwright is installed locally
- section-by-section Groq extraction instead of one giant prompt
- Pydantic-derived 69-column workbook schema
- unit cleanup and yes/no value normalization
- duplicate merging across sources
- confidence scoring and source counting
- `SourcePage` persistence for URL lineage and failures
- OpenPyXL workbook export matching the sample workbook structure

## Still Best As The Next Scale-Up

These are intentionally not forced into the local app yet:

- PostgreSQL for concurrent large runs
- Celery + Redis for background queues
- Celery Beat for scheduled manufacturer refreshes
- Crawl4AI as the primary browser crawler
- proxy rotation for difficult sites
- Sentry/Prometheus monitoring
- historical version tables for price/spec changes over time

The current implementation keeps the code path compatible with those upgrades: source pages, extraction engines, full JSON row payloads, and confidence scores are already stored in the database.
