from django.contrib import admin
from django.core.exceptions import ValidationError
from django import forms

from .models import Notification


class NotificationAdminForm(forms.ModelForm):
    class Meta:
        model = Notification
        fields = ("recipient", "booking", "title", "body")

    def clean(self):
        cleaned = super().clean()
        recipient = cleaned.get("recipient")
        booking = cleaned.get("booking")
        if recipient and booking and booking.user_id != recipient.id:
            raise ValidationError("The linked booking must belong to the recipient.")
        return cleaned


@admin.register(Notification)
class NotificationAdmin(admin.ModelAdmin):
    form = NotificationAdminForm
    list_display = ("title", "recipient", "kind", "booking", "created_at", "read_at")
    list_filter = ("kind", "created_at", "read_at")
    search_fields = ("title", "body", "recipient__email", "recipient__full_name")
    readonly_fields = ("created_at", "read_at")
    autocomplete_fields = ("recipient", "booking")
    list_select_related = ("recipient", "booking")
    date_hierarchy = "created_at"

    def save_model(self, request, obj, form, change):
        if not change:
            obj.kind = Notification.Kind.ADMIN_MESSAGE
        super().save_model(request, obj, form, change)
