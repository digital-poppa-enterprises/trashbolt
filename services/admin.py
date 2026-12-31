from django.contrib import admin

from .models import Service


@admin.register(Service)
class ServiceAdmin(admin.ModelAdmin):
    list_display = ("name", "code", "price", "is_active", "display_order")
    list_filter = ("is_active",)
    search_fields = ("name", "code")
    list_editable = ("is_active", "display_order")
    ordering = ("display_order", "name")
