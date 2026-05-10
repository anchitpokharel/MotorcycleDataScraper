from django.db import models


class ScrapeJob(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        RUNNING = "running", "Running"
        COMPLETED = "completed", "Completed"
        FAILED = "failed", "Failed"

    class Mode(models.TextChoices):
        FOCUSED = "focused", "Focused"
        DEEP = "deep", "Deep"

    query = models.CharField(max_length=255)
    mode = models.CharField(
        max_length=20,
        choices=Mode.choices,
        default=Mode.FOCUSED,
    )
    target_year = models.CharField(max_length=10, blank=True)
    country = models.CharField(max_length=50, default="US")
    page_limit = models.PositiveSmallIntegerField(default=10)
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.PENDING,
    )
    engine_used = models.CharField(max_length=64, blank=True)
    error_message = models.TextField(blank=True)
    reference_urls = models.JSONField(default=list, blank=True)
    output_file = models.FileField(upload_to="exports/", blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("-created_at",)

    def __str__(self) -> str:
        return f"{self.query} ({self.status})"


class BikeRecord(models.Model):
    job = models.ForeignKey(
        ScrapeJob,
        related_name="records",
        on_delete=models.CASCADE,
    )
    brand = models.CharField(max_length=255, blank=True)
    model = models.CharField(max_length=255, blank=True)
    engine = models.CharField(max_length=255, blank=True)
    price = models.CharField(max_length=255, blank=True)
    source = models.CharField(max_length=500, blank=True)
    data = models.JSONField(default=dict, blank=True)
    confidence_score = models.FloatField(default=0)
    source_count = models.PositiveSmallIntegerField(default=0)
    extraction_engine = models.CharField(max_length=100, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("brand", "model", "id")

    def __str__(self) -> str:
        title = " ".join(part for part in [self.brand, self.model] if part).strip()
        return title or self.source


class SourcePage(models.Model):
    class Status(models.TextChoices):
        DISCOVERED = "discovered", "Discovered"
        FETCHED = "fetched", "Fetched"
        EXTRACTED = "extracted", "Extracted"
        FAILED = "failed", "Failed"

    job = models.ForeignKey(
        ScrapeJob,
        related_name="source_pages",
        on_delete=models.CASCADE,
    )
    url = models.URLField(max_length=1000)
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.DISCOVERED,
    )
    fetch_engine = models.CharField(max_length=64, blank=True)
    title = models.CharField(max_length=500, blank=True)
    record_count = models.PositiveSmallIntegerField(default=0)
    error_message = models.TextField(blank=True)
    metadata = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("id",)

    def __str__(self) -> str:
        return self.url
