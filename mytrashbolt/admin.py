from django.contrib import admin

from .models import SavedAddress


@admin.register(SavedAddress)
class SavedAddressAdmin(admin.ModelAdmin):
    list_display = ("label", "street", "area", "user", "created_at")
    list_filter = ("created_at",)
    search_fields = ("label", "street", "area", "user__email", "user__full_name")
    autocomplete_fields = ("user",)
    list_select_related = ("user",)
    readonly_fields = ("created_at", "updated_at")
