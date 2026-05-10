# Agentic Motorcycle Scraper

This project is a Django-based web application that searches the web for motorcycle data, structures the results with AI, stores them locally, and exports the output as an Excel file.

The application is still lightweight enough to run locally, but the scraping flow is now closer to the production architecture described in the research PDF:

- A user enters a query such as `2026 Yamaha motorcycles` or `BMW R 1300 GS`
- The backend can run in `Focused` mode for lower-cost extraction or `Deep` mode for a broader multi-step pass
- ScrapeGraphAI v2 Search is used as the primary agentic source when configured
- The local pipeline discovers source URLs, fetches pages, extracts specs section-by-section with Groq, merges duplicate rows, and scores confidence
- Structured bike records are saved in SQLite
- The user can download the final dataset as `output.xlsx`

For a ScrapeGraphAI-only deep dive, see [docs/SCRAPEGRAPHAI.md](/home/anchit-pokharel/Hitee/Agentic%20Scraper/docs/SCRAPEGRAPHAI.md).

For the richer 2026-style workbook target, scraping tool research, and the recommended production pipeline, see [docs/MOTORCYCLE_AGENT_RESEARCH.md](/home/anchit-pokharel/Hitee/Agentic%20Scraper/docs/MOTORCYCLE_AGENT_RESEARCH.md).

## What The Tool Does

The tool collects motorcycle information from web pages and normalizes it into a workbook-shaped schema. The UI still shows the compact fields:

```json
{
  "brand": "",
  "model": "",
  "engine": "",
  "price": "",
  "source": ""
}
```

Each saved row also keeps the full 69-column motorcycle workbook payload in `BikeRecord.data`, so the Excel export can include general information, engine, transmission, rider aids, electronics, comfort, dimensions, and performance columns.

It is designed as an incremental version of a manufacturer-driven research system. It does not yet require PostgreSQL, Celery, or Redis, but it now keeps source lineage and confidence metadata so those upgrades can be added without changing the export contract.

## Main Components

- Django UI and request handling: receives the query, runs the scrape pipeline, renders results, and serves the Excel file
- ScrapeGraphAI integration: primary v2 search and extraction path, with legacy SearchScraper compatibility fallback
- Discovery layer: Brave Search API when configured, otherwise DuckDuckGo HTML
- Fallback scraper: `requests` and `BeautifulSoup` pull visible page text; Firecrawl and Playwright are optional deep-mode fetch fallbacks
- Section extraction: Groq extracts general info, engine, dimensions, performance, rider aids, and comfort/electronics in smaller schema-first passes
- Merge and scoring: records are deduplicated, merged, unit-normalized, source-counted, and assigned confidence scores
- OpenPyXL export: converts normalized records into a 69-column workbook with grouped headers, notes, pick lists, filters, and hyperlinks
- SQLite persistence: stores scrape jobs, source pages, and bike records

## Request Lifecycle

The current flow is synchronous. That means the browser waits for the server to finish scraping before it receives the final response.

```text
Browser form submit
    ->
Django view creates ScrapeJob
    ->
Primary scrape: ScrapeGraphAI v2 Search
    ->
If focused and primary fails: discovery + fetch + Groq section extraction
If deep: combine ScrapeGraphAI and local section extraction
    ->
Normalize, merge, score, and attribute records
    ->
Save SourcePage and BikeRecord rows
    ->
Build workbook-style Excel with OpenPyXL
    ->
Save export path on job
    ->
Redirect back to results page
```

## End-To-End Flow In Detail

### 1. User submits a query

The HTML form in `templates/scraper/home.html` posts the query to the home view.

The page now includes a loader overlay so the user sees immediate feedback while the synchronous scrape is running.

### 2. Django creates a scrape job

The view creates a `ScrapeJob` row with status `running`.

Each job stores:

- `query`
- `mode`
- `target_year`
- `country`
- `page_limit`
- `status`
- `engine_used`
- `error_message`
- `reference_urls`
- `output_file`

### 3. The app tries ScrapeGraphAI first

The primary path lives in `scraper/services/agent.py`.

What happens there:

- The query is sent to ScrapeGraphAI v2 `search`
- We ask for a limited number of US-localized search results
- We pass a Pydantic-derived JSON schema so the output targets the 69-column workbook shape
- We collect the extracted result payload and source URLs
- We normalize and deduplicate the records

If Focused mode succeeds, the job is marked as completed with engine `scrapegraphai-v2-search`. If the v2 client is unavailable or fails, the app tries the legacy `SearchScraper` path before falling back to the local scraper.

In Deep mode, the app tries ScrapeGraphAI and the local multi-step extractor, then merges the results.

### 4. The app falls back if primary extraction fails

The fallback path lives in `scraper/services/scraper.py`.

What happens there:

- The app builds manufacturer-aware discovery queries when it recognizes a brand
- It searches Brave Search API when configured, otherwise DuckDuckGo HTML
- It takes a limited number of result links
- It fetches each page with `requests`, with optional Firecrawl/Playwright fallbacks in Deep mode
- It removes non-visible content with `BeautifulSoup`
- It trims the page text to a manageable size
- It sends the text to Groq in section-specific extraction passes
- It normalizes, merges, deduplicates, and scores the results

If this path succeeds, the job is marked as completed with engine `discovery+requests+groq`.

### 5. The app stores the records

Each normalized record is saved as a `BikeRecord` row linked to the `ScrapeJob`. The compact display fields are denormalized, confidence/source-count metadata is stored on the row, and the full workbook payload is stored in `BikeRecord.data`.

Each fetched/discovered page is saved as a `SourcePage`, including status, fetch engine, title, record count, and error message when a page fails.

### 6. The app exports Excel

The records are written to an `.xlsx` file under `media/exports/` with the same kind of multi-row header, notes row, pick-list sheet, validation dropdowns, filters, and hyperlink formatting found in the sample workbook.

The download endpoint returns the file as `output.xlsx`.

## Data Model

### `ScrapeJob`

Represents one user submission.

Important fields:

- `query`: the original user search term
- `mode`: focused or deep
- `target_year`: optional model year
- `page_limit`: capped between 3 and 20
- `status`: pending, running, completed, or failed
- `engine_used`: which extraction engine actually produced the result
- `reference_urls`: pages used during extraction
- `output_file`: generated Excel file

### `BikeRecord`

Represents one motorcycle row linked to a job.

Fields:

- `brand`
- `model`
- `engine`
- `price`
- `source`
- `data`: full 69-column workbook row as JSON
- `confidence_score`
- `source_count`
- `extraction_engine`

### `SourcePage`

Represents one discovered or fetched source URL for a job.

Fields:

- `url`
- `status`
- `fetch_engine`
- `title`
- `record_count`
- `error_message`

## Files That Matter Most

- `scraper/views.py`: request handling, job execution, persistence, export serving
- `scraper/services/agent.py`: primary ScrapeGraphAI path and Excel export
- `scraper/services/scraper.py`: discovery, fetching, Firecrawl/Playwright optional fallbacks, and Groq section extraction
- `scraper/services/common.py`: record normalization, merging, deduplication, source metadata, and confidence scoring
- `scraper/services/catalog.py`: known manufacturer URLs used for cleaner discovery queries
- `scraper/services/motorcycle_schema.py`: canonical 69-column workbook schema, aliases, pick lists, and unit cleanup
- `scraper/services/exporter.py`: OpenPyXL workbook generator
- `templates/scraper/home.html`: user interface and loader
- `scraper/models.py`: database models
- `motorcycle_scraper/settings.py`: environment loading, logging, media paths

## Environment Variables

Create a `.env` file based on `.env.example`.

Important keys:

- `DJANGO_SECRET_KEY`: Django secret
- `DJANGO_DEBUG`: `True` or `False`
- `DJANGO_ALLOWED_HOSTS`: comma-separated hosts
- `SGAI_API_KEY`: ScrapeGraphAI API key
- `GROQ_API_KEY`: Groq API key
- `GROQ_MODEL`: Groq model name used for fallback extraction
- `BRAVE_SEARCH_API_KEY`: optional better search discovery
- `FIRECRAWL_API_KEY`: optional deep-mode page fetch fallback
- `PLAYWRIGHT_FALLBACK_ENABLED`: optional local browser-rendering fallback
- `SCRAPE_PAGE_LIMIT`: limited to 3-20 in the app
- `REQUEST_TIMEOUT`: HTTP timeout for fallback requests
- `MAX_PAGE_TEXT_CHARS`: max page text sent to section extraction

## How To Run Locally

### 1. Create and activate the virtual environment

```bash
uv venv .venv
source .venv/bin/activate
```

### 2. Install dependencies

```bash
uv pip install -r requirements.txt
```

### 3. Configure environment variables

```bash
cp .env.example .env
```

Then fill in your real API keys.

### 4. Run migrations

```bash
.venv/bin/python manage.py migrate
```

### 5. Start the server

```bash
.venv/bin/python manage.py runserver
```

Open `http://127.0.0.1:8000/`.

## Logging

Basic logging is configured in Django settings.

Logs go to:

- console output
- `logs/app.log`

Typical logging events:

- job success
- job failure
- primary pipeline failure before fallback
- per-page fallback extraction failure

## Error Handling Strategy

The app tries to fail gracefully:

- Missing query shows a validation message
- Missing ScrapeGraphAI key makes the primary pipeline fail immediately
- Primary pipeline exceptions automatically trigger fallback
- Missing Groq key makes the fallback pipeline fail
- Empty extraction results become user-visible job failures
- Missing Excel files return `404`

## Current Design Limits

These are intentional tradeoffs in the current version:

- The request is synchronous, so the browser waits for scraping to finish
- The loader is visual only, not true progress tracking
- Search depth is capped to avoid over-crawling
- Deep mode can use Firecrawl or Playwright if configured, but they are optional
- SQLite is still used locally; PostgreSQL/Celery/Redis are the correct next step for scheduled large crawls
- The final dataset quality depends on the quality of the source pages and LLM extraction

## How The Tool Decides Which Data To Keep

After extraction, all records go through normalization:

- alternate field names are mapped into the target schema
- empty values become empty strings
- duplicate rows are removed
- duplicate rows can be merged when one source has price and another has dimensions/features
- records with no useful brand or model are discarded
- missing `source` values can inherit a fallback source URL when available
- confidence scores are calculated from important-field coverage, source count, official-source hints, and identity completeness

This means the stored result set is cleaner than the raw LLM output.

## Why There Are Two Extraction Paths

Using only raw HTML scraping would be brittle and noisy.
Using only an external AI scraping service would create a single point of failure.

The hybrid approach gives us:

- better structured extraction when ScrapeGraphAI works
- a local rescue path when the primary service fails
- deeper section-by-section extraction when the user selects Deep mode
- stable final output schema across both paths

## Verification Completed In This Project

The project was already verified locally with:

```bash
.venv/bin/python manage.py check
.venv/bin/python manage.py migrate --noinput
.venv/bin/python manage.py test
```

## Official References

These are the main external references used for the ScrapeGraphAI integration:

- ScrapeGraphAI Introduction: https://docs.scrapegraphai.com/
- ScrapeGraphAI Search service: https://docs.scrapegraphai.com/services/search
- SearchScraper service: https://docs.scrapegraphai.com/services/searchscraper
- Python SDK: https://docs.scrapegraphai.com/sdks/python
- API reference intro: https://docs.scrapegraphai.com/api-reference/introduction
- Dashboard overview: https://docs.scrapegraphai.com/dashboard/overview
- Brave Search API: https://brave.com/search/api/
- Firecrawl v2 Scrape API: https://docs.firecrawl.dev/api-reference/v2-endpoint/scrape
