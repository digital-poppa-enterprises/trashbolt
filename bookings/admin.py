from django.contrib import admin

from .models import (
    Booking,
    CollectionVisit,
    ScheduledPickupSchedule,
    UnavailableScheduledPickupDate,
)


class CollectionVisitInline(admin.TabularInline):
    model = CollectionVisit
    extra = 0
    readonly_fields = ("visit_number",)
    fields = ("visit_number", "collection_date", "time_slot", "status")


@admin.register(Booking)
class BookingAdmin(admin.ModelAdmin):
    list_display = (
        "reference",
        "user",
        "service",
        "get_collection_route_display",
        "status",
        "collection_date",
        "created_at",
    )
    list_filter = ("service", "collection_route", "status", "created_at")
    search_fields = ("user__email", "user__full_name", "collection_address", "service__name")
    readonly_fields = ("created_at", "updated_at")
    date_hierarchy = "created_at"
    list_select_related = ("user", "service")
    list_per_page = 50
    inlines = (CollectionVisitInline,)


@admin.register(ScheduledPickupSchedule)
class ScheduledPickupScheduleAdmin(admin.ModelAdmin):
    fields = (
        "monday",
        "tuesday",
        "wednesday",
        "thursday",
        "friday",
        "saturday",
        "sunday",
    )

    def has_add_permission(self, request):
        return not ScheduledPickupSchedule.objects.exists()

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(UnavailableScheduledPickupDate)
class UnavailableScheduledPickupDateAdmin(admin.ModelAdmin):
    list_display = ("date", "reason")
    list_filter = ("date",)
    date_hierarchy = "date"
    ordering = ("date",)
    fields = ("date", "reason")
