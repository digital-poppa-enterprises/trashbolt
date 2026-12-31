from django.db import migrations


def update_scheduled_description(apps, schema_editor):
    Service = apps.get_model("services", "Service")
    Service.objects.filter(code="scheduled").update(
        description=(
            "Choose 1, 2, or 3 pickup dates in a 30-day period. Available "
            "Tuesday, Thursday, and Friday on every route, with a morning "
            "or evening window for each pickup."
        )
    )


class Migration(migrations.Migration):
    dependencies = [
        ("services", "0004_monthly_route_schedule"),
    ]

    operations = [
        migrations.RunPython(
            update_scheduled_description,
            migrations.RunPython.noop,
        ),
    ]
