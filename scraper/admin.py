from django.contrib import admin

from .models import BikeRecord, ScrapeJob, SourcePage


class BikeRecordInline(admin.TabularInline):
    model = BikeRecord
    extra = 0
    fields = ("brand", "model", "price", "confidence_score", "source_count", "source")


class SourcePageInline(admin.TabularInline):
    model = SourcePage
    extra = 0
    fields = ("url", "status", "fetch_engine", "record_count", "error_message")


@admin.register(ScrapeJob)
class ScrapeJobAdmin(admin.ModelAdmin):
    list_display = ("query", "mode", "target_year", "status", "engine_used", "created_at")
    list_filter = ("status", "mode", "engine_used", "created_at")
    search_fields = ("query", "engine_used")
    inlines = [BikeRecordInline, SourcePageInline]


@admin.register(BikeRecord)
class BikeRecordAdmin(admin.ModelAdmin):
    list_display = ("brand", "model", "price", "confidence_score", "source_count", "source", "created_at")
    list_filter = ("brand", "extraction_engine", "created_at")
    search_fields = ("brand", "model", "source")


@admin.register(SourcePage)
class SourcePageAdmin(admin.ModelAdmin):
    list_display = ("url", "status", "fetch_engine", "record_count", "created_at")
    list_filter = ("status", "fetch_engine", "created_at")
    search_fields = ("url", "title", "error_message")
