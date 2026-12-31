import django.db.models.deletion
from django.db import migrations, models


def map_booking_services(apps, schema_editor):
    Booking = apps.get_model("bookings", "Booking")
    Service = apps.get_model("services", "Service")

    for booking in Booking.objects.all().iterator():
        code = booking.service_code or f"legacy-{booking.pk}"
        service, _ = Service.objects.get_or_create(
            code=code,
            defaults={
                "name": code.replace("_", " ").title(),
                "description": "Migrated booking service.",
                "icon_class": "bi-recycle",
                "display_order": 100,
            },
        )
        booking.service_id = service.pk
        booking.save(update_fields=["service"])


def restore_booking_service_codes(apps, schema_editor):
    Booking = apps.get_model("bookings", "Booking")

    for booking in Booking.objects.select_related("service").all().iterator():
        booking.service_code = booking.service.code
        booking.save(update_fields=["service_code"])


class Migration(migrations.Migration):

    dependencies = [
        ("bookings", "0001_initial"),
        ("services", "0001_initial"),
    ]

    operations = [
        migrations.RenameField(
            model_name="booking",
            old_name="service",
            new_name="service_code",
        ),
        migrations.AddField(
            model_name="booking",
            name="service",
            field=models.ForeignKey(
                null=True,
                on_delete=django.db.models.deletion.PROTECT,
                related_name="bookings",
                to="services.service",
            ),
        ),
        migrations.RunPython(
            map_booking_services,
            restore_booking_service_codes,
        ),
        migrations.AlterField(
            model_name="booking",
            name="service",
            field=models.ForeignKey(
                on_delete=django.db.models.deletion.PROTECT,
                related_name="bookings",
                to="services.service",
            ),
        ),
        migrations.RemoveField(
            model_name="booking",
            name="service_code",
        ),
    ]
