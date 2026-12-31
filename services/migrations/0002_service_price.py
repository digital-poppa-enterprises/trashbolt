from django.db import migrations, models


def set_initial_prices(apps, schema_editor):
    Service = apps.get_model("services", "Service")
    prices = {"instant": "5000.00", "scheduled": "7000.00", "monthly": "30000.00"}
    for code, price in prices.items():
        Service.objects.filter(code=code).update(price=price)


class Migration(migrations.Migration):
    dependencies = [("services", "0001_initial")]

    operations = [
        migrations.AddField(
            model_name="service",
            name="price",
            field=models.DecimalField(decimal_places=2, default=0, max_digits=12),
        ),
        migrations.RunPython(set_initial_prices, migrations.RunPython.noop),
    ]
