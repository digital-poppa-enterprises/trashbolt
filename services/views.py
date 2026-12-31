from django.shortcuts import render

from accounts.decorators import customer_login_required
from bookings.models import Booking, ScheduledPickupSchedule

from .models import Service


@customer_login_required
def services(request):
    services = list(Service.objects.filter(is_active=True))
    monthly_price = next(
        (service.price for service in services if service.code == Service.Code.MONTHLY),
        0,
    )
    service_prices = {
        service.code: f"{service.price:,.0f}"
        for service in services
    }
    service_prices["monthly_per_visit"] = f"{monthly_price / 4:,.0f}"
    schedule = ScheduledPickupSchedule.get_current()
    weekday_names = [label for label, _ in ScheduledPickupSchedule.WEEKDAY_FIELDS]
    route_names = dict(Booking.Route.choices)
    scheduled_route_schedule = [
        {
            "weekday": weekday_names[weekday],
            "route": route_names[route],
            "available": weekday in schedule.available_weekday_numbers,
        }
        for route, weekday in Booking.SCHEDULED_ROUTE_WEEKDAYS.items()
    ]
    return render(
        request,
        "services/services.html",
        {
            "services": services,
            "service_prices": service_prices,
            "scheduled_route_schedule": scheduled_route_schedule,
        },
    )
