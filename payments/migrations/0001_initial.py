import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):
    initial = True

    dependencies = [
        ("bookings", "0002_booking_service_foreign_key"),
    ]

    operations = [
        migrations.CreateModel(
            name="Payment",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("payment_provider", models.CharField(default="PAYSTACK", editable=False, max_length=50)),
                ("payment_reference", models.CharField(db_index=True, max_length=100, unique=True)),
                ("payment_status", models.CharField(choices=[("PENDING", "Pending"), ("SUCCESSFUL", "Successful"), ("FAILED", "Failed")], default="PENDING", max_length=30)),
                ("amount", models.DecimalField(decimal_places=2, max_digits=12)),
                ("gateway_response", models.JSONField(blank=True, default=dict)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("booking", models.OneToOneField(on_delete=django.db.models.deletion.CASCADE, related_name="payment", to="bookings.booking")),
            ],
            options={"ordering": ["-created_at"]},
        ),
    ]
