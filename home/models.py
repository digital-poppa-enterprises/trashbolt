from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.utils import timezone


class Notification(models.Model):
    class Kind(models.TextChoices):
        ADMIN_MESSAGE = "admin_message", "Admin message"
        BOOKING_REQUEST = "booking_request", "Booking request"
        BOOKING_CONFIRMED = "booking_confirmed", "Booking confirmed"
        TEAM_ASSIGNED = "team_assigned", "Team assigned"
        WASTE_COLLECTED = "waste_collected", "Waste collected"
        COMPLETED = "completed", "Collection completed"
        CANCELLED = "cancelled", "Booking cancelled"

    recipient = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="notifications",
    )
    title = models.CharField(max_length=160)
    body = models.TextField()
    booking = models.ForeignKey(
        "bookings.Booking",
        on_delete=models.SET_NULL,
        related_name="notifications",
        blank=True,
        null=True,
    )
    kind = models.CharField(max_length=32, choices=Kind.choices)
    created_at = models.DateTimeField(default=timezone.now, db_index=True)
    read_at = models.DateTimeField(blank=True, null=True)

    class Meta:
        ordering = ("-created_at",)
        indexes = [
            models.Index(fields=("recipient", "-created_at"), name="notif_recipient_recent_idx"),
            models.Index(fields=("recipient", "read_at"), name="notif_recipient_read_idx"),
        ]

    def clean(self):
        super().clean()
        if self.booking_id and self.recipient_id:
            if self.booking.user_id != self.recipient_id:
                raise ValidationError({"booking": "The linked booking must belong to the recipient."})

    def __str__(self):
        return f"{self.title} -> {self.recipient}"
