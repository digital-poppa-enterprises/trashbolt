from django.db import migrations


def update_monthly_description(apps, schema_editor):
    Service = apps.get_model("services", "Service")
    Service.objects.filter(code="monthly").update(
        description=(
            "Prepay for four weekly household-waste pickups on your route day. "
            "Choose a morning or evening window for each pickup."
        )
    )


class Migration(migrations.Migration):
    dependencies = [
        ("services", "0003_launch_routes_and_pricing"),
    ]

    operations = [
        migrations.RunPython(
            update_monthly_description,
            migrations.RunPython.noop,
        ),
    ]
