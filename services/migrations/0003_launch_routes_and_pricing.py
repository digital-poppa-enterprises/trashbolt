from decimal import Decimal

from django.db import migrations


def set_launch_offer(apps, schema_editor):
    Service = apps.get_model("services", "Service")
    launch_offer = {
        "instant": (
            Decimal("5500.00"),
            "Request a standard household-waste pickup at the earliest available time on your route. Next-day pickup is subject to capacity.",
        ),
        "scheduled": (
            Decimal("4000.00"),
            "Choose an available date and time for one standard household-waste pickup on a launch route.",
        ),
        "monthly": (
            Decimal("5000.00"),
            "Prepay for four weekly standard household-waste pickups over 30 days. Your route day is confirmed after booking; renew manually when the plan expires.",
        ),
    }

    for code, (price, description) in launch_offer.items():
        Service.objects.filter(code=code).update(
            price=price,
            description=description,
        )


class Migration(migrations.Migration):
    dependencies = [
        ("services", "0002_service_price"),
    ]

    operations = [
        migrations.RunPython(set_launch_offer, migrations.RunPython.noop),
    ]
