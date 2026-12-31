from django.db import migrations


def update_scheduled_description(apps, schema_editor):
    Service = apps.get_model("services", "Service")
    Service.objects.filter(code="scheduled").update(
        description=(
            "Choose 1, 2, or 3 pickup dates on the available weekdays within "
            "30 days, with a morning or evening window for each pickup."
        )
    )


class Migration(migrations.Migration):

    dependencies = [
        ("services", "0005_scheduled_route_terms"),
    ]

    operations = [
        migrations.RunPython(
            update_scheduled_description,
            migrations.RunPython.noop,
        ),
    ]
