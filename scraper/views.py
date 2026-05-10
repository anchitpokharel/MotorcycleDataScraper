from pathlib import Path
import logging

from django.conf import settings
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse

from .models import BikeRecord, ScrapeJob, SourcePage
from .services.common import clamp_page_limit
from .services.agent import export_records_to_excel, run_agentic_scrape

logger = logging.getLogger(__name__)


def home(request):
    if request.method == "POST":
        query = request.POST.get("query", "").strip()
        if not query:
            return render(
                request,
                "scraper/home.html",
                {
                    "error": "Enter a motorcycle query to start scraping.",
                    "job": None,
                    "query": "",
                    "mode": ScrapeJob.Mode.FOCUSED,
                    "year": "",
                    "page_limit": settings.SCRAPE_PAGE_LIMIT,
                    "records": [],
                    "source_pages": [],
                    "avg_confidence": 0,
                },
            )

        mode = request.POST.get("mode", ScrapeJob.Mode.FOCUSED).strip()
        if mode not in {ScrapeJob.Mode.FOCUSED, ScrapeJob.Mode.DEEP}:
            mode = ScrapeJob.Mode.FOCUSED
        year = request.POST.get("year", "").strip()
        page_limit = clamp_page_limit(request.POST.get("page_limit") or settings.SCRAPE_PAGE_LIMIT)

        job = _execute_scrape_job(query, mode=mode, year=year, page_limit=page_limit)
        return redirect(f"{reverse('scraper:home')}?job={job.id}")

    job = None
    job_id = request.GET.get("job")
    if job_id:
        job = get_object_or_404(ScrapeJob.objects.prefetch_related("records", "source_pages"), pk=job_id)

    records = list(job.records.all()) if job else []
    source_pages = list(job.source_pages.all()) if job else []
    avg_confidence = _average_confidence(records)
    return render(
        request,
        "scraper/home.html",
        {
            "job": job,
            "query": job.query if job else "",
            "mode": job.mode if job else ScrapeJob.Mode.FOCUSED,
            "year": job.target_year if job else "",
            "page_limit": job.page_limit if job else settings.SCRAPE_PAGE_LIMIT,
            "records": records,
            "source_pages": source_pages,
            "avg_confidence": avg_confidence,
        },
    )


def download_excel(request, job_id: int):
    job = get_object_or_404(ScrapeJob, pk=job_id)
    if not job.output_file:
        raise Http404("No Excel export is available for this job.")

    file_path = Path(job.output_file.path)
    if not file_path.exists():
        raise Http404("The Excel export file could not be found.")

    return FileResponse(
        file_path.open("rb"),
        as_attachment=True,
        filename="output.xlsx",
        content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )


def _execute_scrape_job(
    query: str,
    mode: str = ScrapeJob.Mode.FOCUSED,
    year: str = "",
    page_limit: int | None = None,
) -> ScrapeJob:
    page_limit = clamp_page_limit(page_limit)
    job = ScrapeJob.objects.create(
        query=query,
        mode=mode,
        target_year=year,
        country="US",
        page_limit=page_limit,
        status=ScrapeJob.Status.RUNNING,
    )

    try:
        outcome = run_agentic_scrape(
            query=query,
            page_limit=page_limit,
            mode=mode,
            year=year,
            country="US",
        )

        _save_records(job, outcome.records, outcome.engine_used)
        _save_source_pages(job, outcome.source_pages, outcome.reference_urls)

        export_path = Path(settings.MEDIA_ROOT) / "exports" / f"output_{job.id}.xlsx"
        export_records_to_excel(outcome.records, export_path)

        job.status = ScrapeJob.Status.COMPLETED
        job.engine_used = outcome.engine_used
        job.error_message = ""
        job.reference_urls = outcome.reference_urls
        job.output_file.name = export_path.relative_to(settings.MEDIA_ROOT).as_posix()
        job.save()
        logger.info(
            "Scrape job %s completed with %s records via %s",
            job.id,
            len(outcome.records),
            outcome.engine_used,
        )
    except Exception as exc:
        job.status = ScrapeJob.Status.FAILED
        job.error_message = str(exc)
        job.save()
        logger.exception("Scrape job %s failed for query=%s", job.id, query)

    return job


def _save_records(job: ScrapeJob, records: list[dict[str, str]], engine_used: str = "") -> None:
    BikeRecord.objects.bulk_create(
        [
            BikeRecord(
                job=job,
                brand=record.get("brand", ""),
                model=record.get("model", ""),
                engine=record.get("engine", ""),
                price=record.get("price", ""),
                source=record.get("source", ""),
                data=record,
                confidence_score=_record_confidence(record),
                source_count=_record_source_count(record),
                extraction_engine=(record.get("_metadata", {}) or {}).get("engine", engine_used)[:100],
            )
            for record in records
        ]
    )


def _save_source_pages(job: ScrapeJob, source_pages: list[dict], reference_urls: list[str]) -> None:
    page_rows = source_pages or [
        {
            "url": url,
            "status": SourcePage.Status.DISCOVERED,
            "fetch_engine": "",
            "record_count": 0,
            "error_message": "",
        }
        for url in reference_urls
    ]
    SourcePage.objects.bulk_create(
        [
            SourcePage(
                job=job,
                url=page.get("url", ""),
                status=page.get("status", SourcePage.Status.DISCOVERED),
                fetch_engine=page.get("fetch_engine", ""),
                title=page.get("title", ""),
                record_count=int(page.get("record_count") or 0),
                error_message=page.get("error_message", ""),
                metadata=page,
            )
            for page in page_rows
            if page.get("url")
        ]
    )


def _record_confidence(record: dict) -> float:
    metadata = record.get("_metadata", {}) if isinstance(record.get("_metadata"), dict) else {}
    try:
        return float(metadata.get("confidence_score") or 0)
    except (TypeError, ValueError):
        return 0


def _record_source_count(record: dict) -> int:
    metadata = record.get("_metadata", {}) if isinstance(record.get("_metadata"), dict) else {}
    try:
        return int(metadata.get("source_count") or 0)
    except (TypeError, ValueError):
        return 0


def _average_confidence(records: list[BikeRecord]) -> float:
    if not records:
        return 0
    return round(sum(record.confidence_score for record in records) / len(records), 2)
