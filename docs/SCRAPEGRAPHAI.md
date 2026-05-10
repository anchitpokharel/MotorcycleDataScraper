# ScrapeGraphAI In This Project

This document explains exactly how ScrapeGraphAI is used inside this Django tool, what it is responsible for, and what happens before and after its response.

This file focuses only on the primary pipeline in `scraper/services/agent.py`.

## Short Answer

In this project, ScrapeGraphAI is the primary agentic search-and-extraction engine.

The current code tries ScrapeGraphAI v2 `search` first, then falls back to the older `SearchScraper` service if the installed SDK does not expose the v2 client or the v2 request fails.

We use ScrapeGraphAI to:

- search multiple websites for a motorcycle query
- extract motorcycle information into the 69-column workbook schema
- return source URLs alongside the extracted data

If that step fails for any reason, our code falls back to a separate path using `requests`, `BeautifulSoup`, and Groq.

## The Exact Service We Use

We do not use the open-source graph classes directly in this project.
We use the hosted ScrapeGraphAI API through the official Python SDK package `scrapegraph-py`.

The preferred service is:

- `Search`

The compatibility fallback service is:

- `SearchScraper`

Official references:

- https://docs.scrapegraphai.com/services/search
- https://docs.scrapegraphai.com/services/searchscraper

According to the official docs, SearchScraper:

- searches and extracts information from multiple web sources using AI
- supports an AI extraction mode
- accepts an `output_schema`
- returns extracted results plus reference URLs

## Why We Use Search

Our user does not provide a URL.
They provide a search query such as:

- `BMW bikes`
- `Yamaha R15`
- `Royal Enfield Hunter 350`

Because the input is a query rather than a known page, ScrapeGraphAI Search is a better fit than a single-page extraction tool.

It can start from the query, search the web, and then extract the requested data from the returned pages.

## Where It Lives In Our Code

The ScrapeGraphAI integration is in:

- `scraper/services/agent.py`

The main flow is:

1. `run_agentic_scrape()` is called by the Django view
2. `run_agentic_scrape()` tries `_run_scrapegraph_search()`
3. `_run_scrapegraph_search()` initializes the ScrapeGraphAI client
4. It calls `client.searchscraper(...)`
5. The response is normalized into our bike schema
6. The view stores the data and exports Excel

## What We Send To ScrapeGraphAI

We send three important things:

### 1. The user prompt

Our prompt asks ScrapeGraphAI to:

- search the web for motorcycle information matching the query
- use only a limited number of websites
- extract only relevant motorcycles
- return `brand`, `model`, `engine`, `price`, and `source`
- prefer official or reputable sources
- deduplicate repeated motorcycles

This prompt is the instruction layer that tells the service what to collect.

### 2. The website limit

We pass `num_results=page_limit`.

In our app, `page_limit` is clamped to 5-10.

Why this matters:

- it limits cost and latency
- it avoids over-crawling
- it keeps results targeted instead of overly broad

The ScrapeGraphAI docs list `num_results` as the number of websites to search.

### 3. The output schema

We pass a Pydantic model called `BikeSearchResult`.

That schema contains:

```python
class BikeItem(BaseModel):
    brand: str
    model: str
    engine: str
    price: str
    source: str


class BikeSearchResult(BaseModel):
    bikes: list[BikeItem]
```

This is important because it tells ScrapeGraphAI what shape we want back.

According to the official docs, SearchScraper supports `output_schema` in AI extraction mode, which lets the service return structured data instead of loose text.

## What ScrapeGraphAI Does For Us

Based on the official documentation, ScrapeGraphAI SearchScraper is responsible for:

- taking the query prompt
- searching for relevant web pages
- processing multiple sources
- using AI extraction mode to produce structured output
- returning reference URLs

In practical terms, that means ScrapeGraphAI replaces a lot of manual work we would otherwise need to build ourselves:

- query-to-search-engine handling
- source discovery
- multi-page retrieval coordination
- AI extraction orchestration
- result synthesis into a schema

## What Happens After ScrapeGraphAI Returns

The raw response does not go directly into the database.
Our code still performs a cleanup pass.

We do the following:

- read `result` from the response
- read `reference_urls` from the response
- normalize keys into our standard schema
- convert any missing values to empty strings
- remove duplicates
- discard records that have neither a brand nor a model

This means ScrapeGraphAI gives us the first structured pass, and our application turns that into stable saved records.

## The Process Behind It Scraping All This Info

There are two parts to this answer:

### Officially documented behavior

The official SearchScraper documentation says it:

- searches and extracts information from multiple web sources using AI
- supports AI extraction mode
- can return structured results using an output schema
- includes reference URLs

That is the documented contract we rely on.

### Integration-level understanding in our tool

Based on the docs and the shape of the API, the practical flow in our app is:

1. We send a natural-language query plus extraction instructions.
2. SearchScraper finds relevant pages on the web.
3. It reads those pages and applies AI extraction against our schema.
4. It returns structured records and the URLs it used.
5. We normalize, deduplicate, persist, and export the result.

The exact internal ranking, crawling, page parsing, and model orchestration used inside ScrapeGraphAI are not exposed in our codebase, so any deeper statement than that would be inference rather than confirmed implementation detail.

## What ScrapeGraphAI Does Not Do In Our Tool

ScrapeGraphAI is not responsible for:

- rendering the Django UI
- saving rows to SQLite
- generating the Excel file
- serving the download route
- running the fallback Groq extraction path
- showing the page loader

Those pieces are all handled by our application code.

## How We Know ScrapeGraphAI Failed

The primary pipeline is considered failed when:

- the API key is missing
- the SDK is not installed
- the request raises an exception
- the response status is failed
- the result contains no usable motorcycle records

When that happens, our code logs the error and switches to fallback extraction.

## Why The Output Schema Matters So Much

Without a schema, multi-source AI extraction can come back in inconsistent shapes.

For example:

- `brand` might appear as `manufacturer`
- `engine` might appear as `displacement`
- `source` might be missing entirely

Using `output_schema` improves consistency at the source.
Our normalization layer then handles the remaining variation.

## Source Attribution

ScrapeGraphAI returns `reference_urls`.

We use those URLs in two ways:

- we store them on the `ScrapeJob`
- we use them as fallback source references during normalization when needed

This helps the user understand where the extracted data came from.

## Cost And Performance Notes

According to the SearchScraper docs:

- AI extraction mode is the default
- AI extraction mode costs more than markdown mode

The docs currently describe:

- AI extraction mode: 10 credits per page
- Markdown mode: 2 credits per page

Because our app uses AI extraction mode with a structured schema, increasing the page limit can increase both cost and wait time.

That is why the app keeps the search depth limited.

## Reliability Tradeoff

ScrapeGraphAI gives us stronger extraction quality than a plain HTML-only scraper, but it is still an external dependency.

That means real-world failures can come from:

- network issues
- upstream service errors
- exhausted credits
- site accessibility issues
- low-signal or ambiguous search results

Our fallback path exists specifically to reduce the impact of those failures.

## Debugging The ScrapeGraphAI Path

If the ScrapeGraphAI path is not working, check these first:

1. `SGAI_API_KEY` is present in `.env`
2. the key is valid and has available credits
3. the query is specific enough to produce relevant search results
4. the environment can reach the ScrapeGraphAI API
5. `logs/app.log` contains the failure details

## Relationship To The Fallback Path

ScrapeGraphAI is the preferred route.
Fallback is the recovery route.

The application behavior is:

- try ScrapeGraphAI first
- if it returns usable records, stop there
- if it fails, run the fallback pipeline

This keeps the app simple while still being resilient.

## Official References

- SearchScraper docs: https://docs.scrapegraphai.com/services/searchscraper
- Python SDK docs: https://docs.scrapegraphai.com/sdks/python
- API introduction: https://docs.scrapegraphai.com/api-reference/introduction
- Dashboard overview: https://docs.scrapegraphai.com/dashboard/overview
