from django.db.models import F
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from accounts.decorators import customer_login_required
from bookings.models import Booking

from .models import Notification


def landing(request):
    if request.user.is_authenticated and not (
        request.user.is_staff or request.user.is_superuser
    ):
        return redirect("home:home")
    return render(request, "landing.html")


def privacy(request):
    return render(request, "privacy.html")


def terms(request):
    return render(request, "terms.html")


@customer_login_required
def home(request):
    upcoming_collections = (
        Booking.objects.filter(
            user=request.user,
            status__in=Booking.UPCOMING_STATUSES,
        )
        .order_by(
            F("collection_date").asc(nulls_last=True),
            "collection_time",
            "created_at",
        )[:3]
    )
    recent_activity = Booking.objects.filter(user=request.user).order_by(
        "-updated_at",
        "-created_at",
    )[:3]
    return render(
        request,
        "home/home.html",
        {
            "upcoming_collections": upcoming_collections,
            "recent_activity": recent_activity,
        },
    )


@customer_login_required
def notifications(request):
    notifications = Notification.objects.filter(recipient=request.user)
    today = timezone.localdate()
    today_notifications = notifications.filter(created_at__date=today)
    earlier_notifications = notifications.exclude(created_at__date=today)
    return render(
        request,
        "home/notifications.html",
        {
            "today_notifications": today_notifications,
            "earlier_notifications": earlier_notifications,
            "notifications": notifications,
            "unread_count": notifications.filter(read_at__isnull=True).count(),
        },
    )


@customer_login_required
@require_POST
def mark_all_notifications_read(request):
    Notification.objects.filter(
        recipient=request.user,
        read_at__isnull=True,
    ).update(read_at=timezone.now())
    return redirect("home:notifications")


@customer_login_required
@require_POST
def open_notification(request, pk):
    notification = get_object_or_404(
        Notification,
        pk=pk,
        recipient=request.user,
    )
    if notification.read_at is None:
        notification.read_at = timezone.now()
        notification.save(update_fields=["read_at"])

    if notification.booking_id:
        get_object_or_404(
            Booking,
            pk=notification.booking_id,
            user=request.user,
        )
        return redirect("bookings:detail", pk=notification.booking_id)
    return redirect("home:notifications")
