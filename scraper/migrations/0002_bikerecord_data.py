from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("scraper", "0001_initial"),
    ]

    operations = [
        migrations.AddField(
            model_name="bikerecord",
            name="data",
            field=models.JSONField(blank=True, default=dict),
        ),
    ]
