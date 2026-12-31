from decimal import Decimal

from django.db import migrations


def set_reduced_prices(apps, schema_editor):
    Service = apps.get_model("services", "Service")
    Service.objects.filter(code="scheduled").update(price=Decimal("1500.00"))
    Service.objects.filter(code="monthly").update(price=Decimal("4000.00"))


def restore_previous_prices(apps, schema_editor):
    Service = apps.get_model("services", "Service")
    Service.objects.filter(code="scheduled").update(price=Decimal("4000.00"))
    Service.objects.filter(code="monthly").update(price=Decimal("5000.00"))


class Migration(migrations.Migration):

    dependencies = [
        ("services", "0006_admin_schedule_description"),
    ]

    operations = [
        migrations.RunPython(set_reduced_prices, restore_previous_prices),
    ]
