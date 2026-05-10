from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):

    dependencies = [
        ("scraper", "0002_bikerecord_data"),
    ]

    operations = [
        migrations.AddField(
            model_name="scrapejob",
            name="country",
            field=models.CharField(default="US", max_length=50),
        ),
        migrations.AddField(
            model_name="scrapejob",
            name="mode",
            field=models.CharField(
                choices=[("focused", "Focused"), ("deep", "Deep")],
                default="focused",
                max_length=20,
            ),
        ),
        migrations.AddField(
            model_name="scrapejob",
            name="page_limit",
            field=models.PositiveSmallIntegerField(default=10),
        ),
        migrations.AddField(
            model_name="scrapejob",
            name="target_year",
            field=models.CharField(blank=True, max_length=10),
        ),
        migrations.AddField(
            model_name="bikerecord",
            name="confidence_score",
            field=models.FloatField(default=0),
        ),
        migrations.AddField(
            model_name="bikerecord",
            name="extraction_engine",
            field=models.CharField(blank=True, max_length=100),
        ),
        migrations.AddField(
            model_name="bikerecord",
            name="source_count",
            field=models.PositiveSmallIntegerField(default=0),
        ),
        migrations.CreateModel(
            name="SourcePage",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("url", models.URLField(max_length=1000)),
                (
                    "status",
                    models.CharField(
                        choices=[
                            ("discovered", "Discovered"),
                            ("fetched", "Fetched"),
                            ("extracted", "Extracted"),
                            ("failed", "Failed"),
                        ],
                        default="discovered",
                        max_length=20,
                    ),
                ),
                ("fetch_engine", models.CharField(blank=True, max_length=64)),
                ("title", models.CharField(blank=True, max_length=500)),
                ("record_count", models.PositiveSmallIntegerField(default=0)),
                ("error_message", models.TextField(blank=True)),
                ("metadata", models.JSONField(blank=True, default=dict)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                (
                    "job",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="source_pages",
                        to="scraper.scrapejob",
                    ),
                ),
            ],
            options={
                "ordering": ("id",),
            },
        ),
    ]
