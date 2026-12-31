from django.db import migrations


def update_scheduled_description(apps, schema_editor):
    Service = apps.get_model("services", "Service")
    Service.objects.filter(code="scheduled").update(
        description=(
            "Choose pickup dates on the weekday assigned to the selected route. "
            "Dates must be within 30 days, with a morning or evening window for "
            "each pickup."
        )
    )


class Migration(migrations.Migration):

    dependencies = [
        ("services", "0007_reduce_pickup_prices"),
    ]

    operations = [
        migrations.RunPython(
            update_scheduled_description,
            migrations.RunPython.noop,
        ),
    ]
