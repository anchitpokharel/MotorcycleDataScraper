from pathlib import Path
import shutil

from django.conf import settings
from django.test import TestCase
from django.urls import reverse
from unittest.mock import patch

from .models import ScrapeJob
from .services.agent import ScrapeOutcome


class ScraperViewsTests(TestCase):
    def tearDown(self) -> None:
        shutil.rmtree(Path(settings.MEDIA_ROOT), ignore_errors=True)

    @patch("scraper.views.run_agentic_scrape")
    def test_post_query_creates_job_records_and_export(self, mock_run_agentic_scrape):
        mock_run_agentic_scrape.return_value = ScrapeOutcome(
            records=[
                {
                    "brand": "Yamaha",
                    "model": "R15",
                    "engine": "155 cc",
                    "price": "NPR 549,900",
                    "source": "https://example.com/yamaha-r15",
                    "_metadata": {
                        "confidence_score": 0.62,
                        "source_count": 2,
                        "engine": "test-engine",
                        "source_urls": [
                            "https://example.com/yamaha-r15",
                            "https://example.com/yamaha-r15-specs",
                        ],
                    },
                }
            ],
            engine_used="scrapegraphai",
            reference_urls=["https://example.com/yamaha-r15"],
            source_pages=[
                {
                    "url": "https://example.com/yamaha-r15",
                    "status": "extracted",
                    "fetch_engine": "requests",
                    "record_count": 1,
                }
            ],
        )

        response = self.client.post(reverse("scraper:home"), {"query": "Yamaha R15"})

        self.assertEqual(response.status_code, 302)
        job = ScrapeJob.objects.get()
        self.assertEqual(job.status, ScrapeJob.Status.COMPLETED)
        self.assertEqual(job.records.count(), 1)
        self.assertEqual(job.source_pages.count(), 1)
        record = job.records.get()
        self.assertEqual(record.confidence_score, 0.62)
        self.assertEqual(record.source_count, 2)
        self.assertEqual(record.extraction_engine, "test-engine")
        self.assertTrue(job.output_file.name.endswith(".xlsx"))
        self.assertTrue(Path(job.output_file.path).exists())

    @patch("scraper.views.run_agentic_scrape")
    def test_download_returns_excel_file(self, mock_run_agentic_scrape):
        mock_run_agentic_scrape.return_value = ScrapeOutcome(
            records=[
                {
                    "brand": "BMW",
                    "model": "G 310 R",
                    "engine": "313 cc",
                    "price": "USD 5,690",
                    "source": "https://example.com/bmw-g310r",
                }
            ],
            engine_used="beautifulsoup+groq",
            reference_urls=["https://example.com/bmw-g310r"],
        )

        self.client.post(reverse("scraper:home"), {"query": "BMW bikes"})
        job = ScrapeJob.objects.get()

        response = self.client.get(reverse("scraper:download_excel", args=[job.id]))

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response["Content-Type"],
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        )
