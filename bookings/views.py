from datetime import timedelta

from django.db import transaction
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from accounts.decorators import customer_login_required
from services.models import Service

from .forms import BookingForm
from .models import (
    Booking,
    CollectionVisit,
    ScheduledPickupSchedule,
    UnavailableScheduledPickupDate,
)


@customer_login_required
def create_booking(request):
    if request.method == "POST":
        form = BookingForm(request.POST, user=request.user)
        if form.is_valid():
            with transaction.atomic():
                booking = form.save(commit=False)
                booking.user = request.user
                visits = []
                if booking.service.code == Service.Code.SCHEDULED:
                    pickup_count = int(form.cleaned_data["scheduled_pickup_count"])
                    booking.collection_date = form.cleaned_data["scheduled_date_1"]
                    visits = [
                        CollectionVisit(
                            booking=booking,
                            visit_number=visit_number,
                            collection_date=form.cleaned_data[
                                f"scheduled_date_{visit_number}"
                            ],
                            time_slot=form.cleaned_data[
                                f"scheduled_slot_{visit_number}"
                            ],
                        )
                        for visit_number in range(1, pickup_count + 1)
                    ]
                elif booking.service.code == Service.Code.MONTHLY:
                    visits = [
                        CollectionVisit(
                            booking=booking,
                            visit_number=visit_number,
                            time_slot=form.cleaned_data[
                                f"monthly_slot_{visit_number}"
                            ],
                        )
                        for visit_number in range(
                            1,
                            Booking.MONTHLY_VISIT_COUNT + 1,
                        )
                    ]
                booking.save()
                if visits:
                    CollectionVisit.objects.bulk_create(visits)
            return redirect("payments:review", booking_id=booking.pk)
    else:
        service_code = request.GET.get("service", Service.Code.INSTANT)
        service = Service.objects.filter(
            code=service_code,
            is_active=True,
        ).first()
        if service is None:
            service = Service.objects.filter(
                code=Service.Code.INSTANT,
                is_active=True,
            ).first()
        form = BookingForm(initial={"service": service}, user=request.user)

    service_ids = {
        service.code: service.pk
        for service in form.fields["service"].queryset
    }
    service_prices = {
        service.code: f"{service.price:,.0f}"
        for service in form.fields["service"].queryset
    }
    selected_service_id = form["service"].value()
    selected_service_code = next(
        (
            code
            for code, service_id in service_ids.items()
            if str(service_id) == str(selected_service_id)
        ),
        "",
    )
    monthly_slot_fields = [
        form[f"monthly_slot_{visit_number}"]
        for visit_number in range(1, Booking.MONTHLY_VISIT_COUNT + 1)
    ]
    scheduled_pickup_fields = [
        (
            form[f"scheduled_date_{visit_number}"],
            form[f"scheduled_slot_{visit_number}"],
        )
        for visit_number in range(1, Booking.SCHEDULED_PICKUP_MAX_COUNT + 1)
    ]
    schedule = ScheduledPickupSchedule.get_current()
    today = timezone.localdate()
    unavailable_scheduled_dates = ",".join(
        date.isoformat()
        for date in UnavailableScheduledPickupDate.objects.filter(
            date__gte=today,
            date__lte=today + timedelta(days=30),
        ).values_list("date", flat=True)
    )
    return render(
        request,
        "bookings/collection-details.html",
        {
            "form": form,
            "service_ids": service_ids,
            "service_prices": service_prices,
            "selected_service_code": selected_service_code,
            "monthly_slot_fields": monthly_slot_fields,
            "scheduled_pickup_fields": scheduled_pickup_fields,
            "available_weekdays": schedule.available_weekday_numbers,
            "scheduled_route_weekdays": ",".join(
                f"{route}:{weekday}"
                for route, weekday in Booking.SCHEDULED_ROUTE_WEEKDAYS.items()
            ),
            "unavailable_scheduled_dates": unavailable_scheduled_dates,
        },
    )


@customer_login_required
def my_bookings(request):
    bookings = Booking.objects.filter(user=request.user)
    current_filter = request.GET.get("filter", "all")

    if current_filter == "upcoming":
        bookings = bookings.filter(status__in=Booking.UPCOMING_STATUSES)
    elif current_filter == "completed":
        bookings = bookings.filter(status=Booking.Status.COMPLETED)
    elif current_filter == "cancelled":
        bookings = bookings.filter(status=Booking.Status.CANCELLED)
    elif current_filter != "all":
        current_filter = "all"

    return render(
        request,
        "bookings/my-bookings.html",
        {
            "bookings": bookings,
            "current_filter": current_filter,
            "filters": (
                ("all", "All"),
                ("upcoming", "Upcoming"),
                ("completed", "Completed"),
                ("cancelled", "Cancelled"),
            ),
        },
    )


@customer_login_required
def booking_details(request, pk):
    booking = get_object_or_404(Booking, pk=pk, user=request.user)
    return render(request, "bookings/booking-details.html", {"booking": booking})
