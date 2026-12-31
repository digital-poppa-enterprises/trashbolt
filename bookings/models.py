from datetime import timedelta

from django.conf import settings
from django.db import models
from django.utils import timezone


class Booking(models.Model):
    MONTHLY_VISIT_COUNT = 4
    MONTHLY_VISIT_INTERVAL_DAYS = 7

    class Route(models.TextChoices):
        NEW_OWERRI_WORKS_LAYOUT = "new_owerri_works", "New Owerri / Works Layout"
        IKENEGU_ALADINMA = "ikenegbu_aladinma", "Ikenegbu / Aladinma"
        DOUGLAS_TETLOW_RELIEF_MARKET = (
            "douglas_tetlow_relief",
            "Douglas Road / Tetlow / Relief Market",
        )

    SCHEDULED_PICKUP_MAX_COUNT = 3

    ROUTE_WEEKDAYS = {
        Route.NEW_OWERRI_WORKS_LAYOUT: 0,
        Route.IKENEGU_ALADINMA: 2,
        Route.DOUGLAS_TETLOW_RELIEF_MARKET: 5,
    }
    SCHEDULED_ROUTE_WEEKDAYS = {
        Route.NEW_OWERRI_WORKS_LAYOUT: 1,
        Route.IKENEGU_ALADINMA: 3,
        Route.DOUGLAS_TETLOW_RELIEF_MARKET: 4,
    }

    class Status(models.TextChoices):
        REQUEST_RECEIVED = "request_received", "Request Received"
        CONFIRMED = "confirmed", "Paid · Schedule Pending"
        TEAM_ASSIGNED = "team_assigned", "Team Assigned"
        WASTE_COLLECTED = "waste_collected", "Waste Collected"
        COMPLETED = "completed", "Completed"
        CANCELLED = "cancelled", "Cancelled"

    UPCOMING_STATUSES = (
        Status.REQUEST_RECEIVED,
        Status.CONFIRMED,
        Status.TEAM_ASSIGNED,
    )

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="bookings",
    )
    service = models.ForeignKey(
        "services.Service",
        on_delete=models.PROTECT,
        related_name="bookings",
    )
    collection_route = models.CharField(
        max_length=32,
        choices=Route.choices,
        blank=True,
        default="",
    )
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.REQUEST_RECEIVED,
    )
    collection_address = models.CharField(max_length=500)
    collection_date = models.DateField(blank=True, null=True)
    collection_time = models.TimeField(blank=True, null=True)
    instructions = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("-created_at",)
        indexes = [
            models.Index(fields=("user", "-created_at"), name="booking_user_recent_idx"),
            models.Index(fields=("user", "status"), name="booking_user_status_idx"),
        ]

    @property
    def reference(self):
        return f"TB-{self.pk:06d}" if self.pk else "TB-PENDING"

    def __str__(self):
        return f"{self.reference} - {self.service.name}"

    @property
    def pickup_count(self):
        visit_count = self.collection_visits.count()
        if visit_count:
            return visit_count
        if self.service.code == "monthly":
            return self.MONTHLY_VISIT_COUNT
        return 1

    @property
    def total_price(self):
        if self.service.code == "scheduled":
            return self.service.price * self.pickup_count
        return self.service.price

    def confirm_after_payment(self):
        self.status = self.Status.CONFIRMED
        self.save(update_fields=["status", "updated_at"])
        if self.service.code != "monthly":
            return

        route_weekday = self.ROUTE_WEEKDAYS.get(self.collection_route)
        if route_weekday is None:
            return

        today = timezone.localdate()
        days_until_route = (route_weekday - today.weekday()) % 7 or 7
        first_collection_date = today + timedelta(days=days_until_route)
        visits = list(
            self.collection_visits.filter(
                collection_date__isnull=True,
            ).order_by("visit_number")
        )
        for visit in visits:
            visit.collection_date = first_collection_date + timedelta(
                days=self.MONTHLY_VISIT_INTERVAL_DAYS * (visit.visit_number - 1)
            )
        if visits:
            CollectionVisit.objects.bulk_update(visits, ("collection_date",))

    def get_collection_route_weekday_display(self):
        weekdays = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")
        route_weekday = self.ROUTE_WEEKDAYS.get(self.collection_route)
        return weekdays[route_weekday] if route_weekday is not None else ""

    def save(self, *args, **kwargs):
        update_fields = kwargs.get("update_fields")
        is_new = self.pk is None
        previous_status = None
        if not is_new:
            previous_status = type(self).objects.filter(pk=self.pk).values_list("status", flat=True).first()

        super().save(*args, **kwargs)

        from home.models import Notification

        if is_new:
            Notification.objects.create(
                recipient=self.user,
                title="Booking request received",
                body=(
                    f"Your {self.service.name} request has been received. "
                    "The route and collection schedule are not confirmed yet."
                ),
                booking=self,
                kind=Notification.Kind.BOOKING_REQUEST,
            )
        elif (
            previous_status is not None
            and previous_status != self.status
            and (update_fields is None or "status" in update_fields)
        ):
            Notification.objects.create(
                recipient=self.user,
                title=self._status_notification_title(),
                body=self._status_notification_body(),
                booking=self,
                kind=self._status_notification_kind(),
            )

    def _status_notification_title(self):
        titles = {
            self.Status.CONFIRMED: "Payment received",
            self.Status.TEAM_ASSIGNED: "Collection team assigned",
            self.Status.WASTE_COLLECTED: "Waste collected",
            self.Status.COMPLETED: "Collection completed",
            self.Status.CANCELLED: "Booking cancelled",
        }
        return titles.get(self.status, "Booking status updated")

    def _status_notification_body(self):
        bodies = {
            self.Status.CONFIRMED: (
                f"Payment for your {self.service.name} booking was successful. "
                "The team will confirm your collection schedule."
            ),
            self.Status.TEAM_ASSIGNED: "A collection team has been assigned to your booking.",
            self.Status.WASTE_COLLECTED: "Your waste has been collected.",
            self.Status.COMPLETED: "Your collection request has been completed.",
            self.Status.CANCELLED: "Your booking has been cancelled.",
        }
        return bodies.get(self.status, f"Your booking status is now {self.get_status_display()}.")

    def _status_notification_kind(self):
        from home.models import Notification

        kinds = {
            self.Status.CONFIRMED: Notification.Kind.BOOKING_CONFIRMED,
            self.Status.TEAM_ASSIGNED: Notification.Kind.TEAM_ASSIGNED,
            self.Status.WASTE_COLLECTED: Notification.Kind.WASTE_COLLECTED,
            self.Status.COMPLETED: Notification.Kind.COMPLETED,
            self.Status.CANCELLED: Notification.Kind.CANCELLED,
        }
        return kinds.get(self.status, Notification.Kind.ADMIN_MESSAGE)


class ScheduledPickupSchedule(models.Model):
    DEFAULT_AVAILABLE_WEEKDAYS = (1, 3, 4)

    WEEKDAY_FIELDS = (
        ("Monday", "monday"),
        ("Tuesday", "tuesday"),
        ("Wednesday", "wednesday"),
        ("Thursday", "thursday"),
        ("Friday", "friday"),
        ("Saturday", "saturday"),
        ("Sunday", "sunday"),
    )

    monday = models.BooleanField(default=False)
    tuesday = models.BooleanField(default=True)
    wednesday = models.BooleanField(default=False)
    thursday = models.BooleanField(default=True)
    friday = models.BooleanField(default=True)
    saturday = models.BooleanField(default=False)
    sunday = models.BooleanField(default=False)

    class Meta:
        verbose_name = "scheduled pickup availability"
        verbose_name_plural = "scheduled pickup availability"

    def __str__(self):
        return "Scheduled pickup availability"

    @property
    def available_weekday_numbers(self):
        return tuple(
            weekday
            for weekday, (_, field_name) in enumerate(self.WEEKDAY_FIELDS)
            if getattr(self, field_name)
        )

    @classmethod
    def get_current(cls):
        return cls.objects.get(pk=1)


class UnavailableScheduledPickupDate(models.Model):
    date = models.DateField(
        unique=True,
        help_text=(
            "New scheduled pickup bookings cannot use this date. Existing bookings "
            "for the date are not changed."
        ),
    )
    reason = models.CharField(max_length=200, blank=True)

    class Meta:
        ordering = ("date",)
        verbose_name = "unavailable scheduled pickup date"
        verbose_name_plural = "unavailable scheduled pickup dates"

    def __str__(self):
        return f"{self.date}: {self.reason}" if self.reason else str(self.date)


class CollectionVisit(models.Model):
    class TimeSlot(models.TextChoices):
        MORNING = "morning", "Morning"
        EVENING = "evening", "Evening"

    class Status(models.TextChoices):
        PLANNED = "planned", "Awaiting team confirmation"
        CONFIRMED = "confirmed", "Confirmed"
        COMPLETED = "completed", "Completed"
        CANCELLED = "cancelled", "Cancelled"

    booking = models.ForeignKey(
        Booking,
        on_delete=models.CASCADE,
        related_name="collection_visits",
    )
    visit_number = models.PositiveSmallIntegerField()
    collection_date = models.DateField(blank=True, null=True)
    time_slot = models.CharField(
        max_length=8,
        choices=TimeSlot.choices,
        blank=True,
        default="",
    )
    status = models.CharField(
        max_length=12,
        choices=Status.choices,
        default=Status.PLANNED,
    )

    class Meta:
        ordering = ("visit_number",)
        constraints = [
            models.UniqueConstraint(
                fields=("booking", "visit_number"),
                name="unique_booking_visit_number",
            ),
        ]

    def __str__(self):
        return f"{self.booking.reference} visit {self.visit_number}"
