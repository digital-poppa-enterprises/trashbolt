from django.contrib import admin
from .models import Payment


@admin.register(Payment)
class PaymentAdmin(admin.ModelAdmin):
    list_display = (
        "payment_reference",
        "booking",
        "amount",
        "payment_status",
        "created_at",
    )
    list_filter = ("payment_status", "payment_provider")
    search_fields = ("payment_reference", "booking__collection_address")
    readonly_fields = (
        "booking",
        "payment_provider",
        "payment_reference",
        "amount",
        "gateway_response",
        "created_at",
        "updated_at",
    )
