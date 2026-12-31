from datetime import timedelta

from django.db.models.deletion import ProtectedError
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from accounts.models import User
from mytrashbolt.models import SavedAddress
from services.models import Service

from .models import (
    Booking,
    CollectionVisit,
    ScheduledPickupSchedule,
    UnavailableScheduledPickupDate,
)


def next_scheduled_dates(count, route=Booking.Route.NEW_OWERRI_WORKS_LAYOUT):
    today = timezone.localdate()
    available_weekdays = ScheduledPickupSchedule.get_current().available_weekday_numbers
    route_weekday = Booking.SCHEDULED_ROUTE_WEEKDAYS[route]
    candidates = (
        today + timedelta(days=offset)
        for offset in range(2, 31)
        if (today + timedelta(days=offset)).weekday() == route_weekday
        and route_weekday in available_weekdays
    )
    return list(candidates)[:count]


class BookingFlowTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            email="booking@example.com",
            full_name="Booking User",
            is_active=True,
        )
        self.client.force_login(self.user)

    def test_scheduled_request_is_saved_for_current_user(self):
        collection_dates = next_scheduled_dates(2)
        response = self.client.post(
            reverse("bookings:create"),
            {
                "service": Service.objects.get(code=Service.Code.SCHEDULED).pk,
                "collection_route": Booking.Route.NEW_OWERRI_WORKS_LAYOUT,
                "collection_address": "1 Wetheral Road, Owerri",
                "scheduled_pickup_count": "2",
                "scheduled_date_1": collection_dates[0].isoformat(),
                "scheduled_slot_1": CollectionVisit.TimeSlot.MORNING,
                "scheduled_date_2": collection_dates[1].isoformat(),
                "scheduled_slot_2": CollectionVisit.TimeSlot.EVENING,
                "instructions": "Call on arrival.",
            },
        )

        booking = Booking.objects.get()
        self.assertRedirects(
            response,
            reverse("payments:review", args=[booking.pk]),
        )
        self.assertEqual(booking.user, self.user)
        self.assertEqual(booking.status, Booking.Status.REQUEST_RECEIVED)
        self.assertEqual(booking.collection_date, collection_dates[0])
        self.assertEqual(booking.total_price, booking.service.price * 2)
        self.assertEqual(booking.collection_visits.count(), 2)
        self.assertEqual(
            list(booking.collection_visits.values_list("collection_date", flat=True)),
            collection_dates,
        )
        self.assertContains(
            self.client.get(reverse("bookings:detail", args=[booking.pk])),
            "First requested pickup",
        )

    def test_saved_address_populates_booking_and_rejects_another_users_address(self):
        own_address = SavedAddress.objects.create(
            user=self.user,
            label="Home",
            street="12 Main Street",
            area="New Owerri",
        )
        other_user = User.objects.create_user(
            email="booking-other@example.com",
            full_name="Other Booking User",
            is_active=True,
        )
        other_address = SavedAddress.objects.create(
            user=other_user,
            label="Private",
            street="99 Hidden Road",
            area="Secret Area",
        )

        get_response = self.client.get(reverse("bookings:create"))
        self.assertContains(get_response, "12 Main Street")
        self.assertNotContains(get_response, "99 Hidden Road")
        self.assertContains(get_response, "(Use a saved address)")
        self.assertContains(get_response, "flex items-center justify-between gap-gutter-sm")

        valid_response = self.client.post(
            reverse("bookings:create"),
            {
                "service": Service.objects.get(code=Service.Code.INSTANT).pk,
                "collection_route": Booking.Route.NEW_OWERRI_WORKS_LAYOUT,
                "saved_address": own_address.pk,
                "collection_address": "Wrong manual address",
            },
        )
        booking = Booking.objects.get()
        self.assertRedirects(valid_response, reverse("payments:review", args=[booking.pk]))
        self.assertEqual(booking.collection_address, "12 Main Street, New Owerri")

        invalid_response = self.client.post(
            reverse("bookings:create"),
            {
                "service": Service.objects.get(code=Service.Code.INSTANT).pk,
                "collection_route": Booking.Route.NEW_OWERRI_WORKS_LAYOUT,
                "saved_address": other_address.pk,
                "collection_address": "Manual fallback",
            },
        )
        self.assertEqual(invalid_response.status_code, 200)
        self.assertContains(invalid_response, "Select a valid choice")
        self.assertEqual(Booking.objects.count(), 1)

    def test_scheduled_request_requires_pickup_count(self):
        response = self.client.post(
            reverse("bookings:create"),
            {
                "service": Service.objects.get(code=Service.Code.SCHEDULED).pk,
                "collection_route": Booking.Route.NEW_OWERRI_WORKS_LAYOUT,
                "collection_address": "1 Wetheral Road, Owerri",
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertFalse(Booking.objects.exists())
        self.assertContains(response, "Choose 1, 2, or 3 pickups.")

    def test_scheduled_pickup_requires_date_and_time_window(self):
        response = self.client.post(
            reverse("bookings:create"),
            {
                "service": Service.objects.get(code=Service.Code.SCHEDULED).pk,
                "collection_route": Booking.Route.NEW_OWERRI_WORKS_LAYOUT,
                "collection_address": "1 Wetheral Road, Owerri",
                "scheduled_pickup_count": "1",
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertFalse(Booking.objects.exists())
        self.assertContains(response, "Choose a pickup date.")
        self.assertContains(response, "Choose Morning or Evening.")

    def test_scheduled_pickups_only_allow_the_selected_routes_weekday(self):
        today = timezone.localdate()
        schedule = ScheduledPickupSchedule.get_current()
        unavailable_date = next(
            today + timedelta(days=offset)
            for offset in range(2, 31)
            if (today + timedelta(days=offset)).weekday()
            in schedule.available_weekday_numbers
            and (today + timedelta(days=offset)).weekday()
            != Booking.SCHEDULED_ROUTE_WEEKDAYS[
                Booking.Route.NEW_OWERRI_WORKS_LAYOUT
            ]
        )
        response = self.client.post(
            reverse("bookings:create"),
            {
                "service": Service.objects.get(code=Service.Code.SCHEDULED).pk,
                "collection_route": Booking.Route.NEW_OWERRI_WORKS_LAYOUT,
                "collection_address": "1 Wetheral Road, Owerri",
                "scheduled_pickup_count": "1",
                "scheduled_date_1": unavailable_date.isoformat(),
                "scheduled_slot_1": CollectionVisit.TimeSlot.MORNING,
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertFalse(Booking.objects.exists())
        self.assertContains(
            response,
            "Scheduled pickups for New Owerri / Works Layout are only available on Tuesday.",
        )

    def test_scheduled_pickup_rejects_a_date_marked_unavailable(self):
        unavailable_date = next_scheduled_dates(1)[0]
        UnavailableScheduledPickupDate.objects.create(
            date=unavailable_date,
            reason="Public holiday",
        )

        response = self.client.post(
            reverse("bookings:create"),
            {
                "service": Service.objects.get(code=Service.Code.SCHEDULED).pk,
                "collection_route": Booking.Route.NEW_OWERRI_WORKS_LAYOUT,
                "collection_address": "1 Wetheral Road, Owerri",
                "scheduled_pickup_count": "1",
                "scheduled_date_1": unavailable_date.isoformat(),
                "scheduled_slot_1": CollectionVisit.TimeSlot.MORNING,
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertFalse(Booking.objects.exists())
        self.assertContains(
            response,
            "Scheduled pickups are unavailable on this date. Public holiday",
        )

    def test_scheduled_pickup_days_match_each_route(self):
        today = timezone.localdate()
        for route, weekday in Booking.SCHEDULED_ROUTE_WEEKDAYS.items():
            collection_date = next(
                today + timedelta(days=offset)
                for offset in range(2, 31)
                if (today + timedelta(days=offset)).weekday() == weekday
            )
            response = self.client.post(
                reverse("bookings:create"),
                {
                    "service": Service.objects.get(code=Service.Code.SCHEDULED).pk,
                    "collection_route": route,
                    "collection_address": "1 Wetheral Road, Owerri",
                    "scheduled_pickup_count": "1",
                    "scheduled_date_1": collection_date.isoformat(),
                    "scheduled_slot_1": CollectionVisit.TimeSlot.MORNING,
                },
            )
            booking = Booking.objects.get(collection_route=route)
            self.assertRedirects(
                response,
                reverse("payments:review", args=[booking.pk]),
            )
            self.assertEqual(booking.collection_date, collection_date)

    def test_scheduled_pickup_cannot_be_booked_for_tomorrow(self):
        tomorrow = timezone.localdate() + timedelta(days=1)
        schedule = ScheduledPickupSchedule.get_current()
        for weekday, (_, field_name) in enumerate(schedule.WEEKDAY_FIELDS):
            setattr(schedule, field_name, weekday == tomorrow.weekday())
        schedule.save()

        response = self.client.post(
            reverse("bookings:create"),
            {
                "service": Service.objects.get(code=Service.Code.SCHEDULED).pk,
                "collection_route": Booking.Route.NEW_OWERRI_WORKS_LAYOUT,
                "collection_address": "1 Wetheral Road, Owerri",
                "scheduled_pickup_count": "1",
                "scheduled_date_1": tomorrow.isoformat(),
                "scheduled_slot_1": CollectionVisit.TimeSlot.MORNING,
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertFalse(Booking.objects.exists())
        self.assertContains(response, "Choose a date at least two days ahead")

    def test_scheduled_calendar_uses_admin_selected_days_and_minimum_date(self):
        today = timezone.localdate()
        selected_date = today + timedelta(days=2)
        UnavailableScheduledPickupDate.objects.create(
            date=selected_date,
            reason="Maintenance",
        )
        schedule = ScheduledPickupSchedule.get_current()
        for weekday, (_, field_name) in enumerate(schedule.WEEKDAY_FIELDS):
            setattr(schedule, field_name, weekday == selected_date.weekday())
        schedule.save()

        response = self.client.get(f"{reverse('bookings:create')}?service=scheduled")

        self.assertContains(response, 'data-scheduled-route-weekdays="')
        self.assertContains(
            response,
            "new_owerri_works:1,ikenegbu_aladinma:3,douglas_tetlow_relief:4",
        )
        self.assertContains(response, f'min="{selected_date.isoformat()}"')
        self.assertContains(
            response,
            f'data-scheduled-unavailable-dates="{selected_date.isoformat()}"',
        )
        self.assertContains(response, "at least two days ahead")

    def test_admin_can_add_a_one_day_scheduled_pickup_closure(self):
        admin_user = User.objects.create_user(
            email="closure-admin@example.com",
            full_name="Closure Admin",
            is_active=True,
        )
        admin_user.is_staff = True
        admin_user.is_superuser = True
        admin_user.save(update_fields=("is_staff", "is_superuser"))
        self.client.force_login(admin_user)
        closure_date = next_scheduled_dates(1)[0]

        add_url = reverse("admin:bookings_unavailablescheduledpickupdate_add")
        add_page = self.client.get(add_url)
        self.assertContains(add_page, "Existing bookings for the date are not changed.")
        response = self.client.post(
            add_url,
            {
                "date": closure_date.isoformat(),
                "reason": "Public holiday",
                "_save": "Save",
            },
        )

        self.assertEqual(response.status_code, 302)
        closure = UnavailableScheduledPickupDate.objects.get()
        self.assertEqual(closure.date, closure_date)
        self.assertEqual(closure.reason, "Public holiday")

    def test_admin_schedule_change_controls_available_pickup_dates(self):
        admin_user = User.objects.create_user(
            email="schedule-admin@example.com",
            full_name="Schedule Admin",
            is_active=True,
        )
        admin_user.is_staff = True
        admin_user.is_superuser = True
        admin_user.save(update_fields=("is_staff", "is_superuser"))
        self.client.force_login(admin_user)

        admin_change_url = reverse(
            "admin:bookings_scheduledpickupschedule_change",
            args=(1,),
        )
        admin_response = self.client.post(
            admin_change_url,
            {"tuesday": "on", "_save": "Save"},
        )
        self.assertEqual(admin_response.status_code, 302)
        schedule = ScheduledPickupSchedule.get_current()
        self.assertEqual(schedule.available_weekday_numbers, (1,))
        self.client.force_login(self.user)

        today = timezone.localdate()
        unavailable_date = next(
            today + timedelta(days=offset)
            for offset in range(2, 31)
            if (today + timedelta(days=offset)).weekday() == 3
        )
        unavailable_response = self.client.post(
            reverse("bookings:create"),
            {
                "service": Service.objects.get(code=Service.Code.SCHEDULED).pk,
                "collection_route": Booking.Route.IKENEGU_ALADINMA,
                "collection_address": "1 Wetheral Road, Owerri",
                "scheduled_pickup_count": "1",
                "scheduled_date_1": unavailable_date.isoformat(),
                "scheduled_slot_1": CollectionVisit.TimeSlot.MORNING,
            },
        )
        self.assertEqual(unavailable_response.status_code, 200)
        self.assertFalse(Booking.objects.exists())
        self.assertContains(
            unavailable_response,
            "Scheduled pickups for this route are currently unavailable.",
        )

        available_date = next(
            today + timedelta(days=offset)
            for offset in range(2, 31)
            if (today + timedelta(days=offset)).weekday() == 1
        )
        available_response = self.client.post(
            reverse("bookings:create"),
            {
                "service": Service.objects.get(code=Service.Code.SCHEDULED).pk,
                "collection_route": Booking.Route.NEW_OWERRI_WORKS_LAYOUT,
                "collection_address": "1 Wetheral Road, Owerri",
                "scheduled_pickup_count": "1",
                "scheduled_date_1": available_date.isoformat(),
                "scheduled_slot_1": CollectionVisit.TimeSlot.MORNING,
            },
        )
        booking = Booking.objects.get()
        self.assertRedirects(
            available_response,
            reverse("payments:review", args=[booking.pk]),
        )

    def test_collection_route_is_required(self):
        response = self.client.post(
            reverse("bookings:create"),
            {
                "service": Service.objects.get(code=Service.Code.INSTANT).pk,
                "collection_address": "1 Wetheral Road, Owerri",
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertFalse(Booking.objects.exists())
        self.assertContains(response, "This field is required.")

    def test_collection_route_select_uses_shared_form_control_styles(self):
        response = self.client.get(reverse("bookings:create"))
        route_widget = response.context["form"].fields["collection_route"].widget

        self.assertIn("min-h-[48px]", route_widget.attrs["class"])
        self.assertIn("border-outline", route_widget.attrs["class"])
        self.assertIn("focus:ring-2", route_widget.attrs["class"])

    def test_scheduled_form_shows_per_pickup_price_and_estimated_total(self):
        response = self.client.get(f"{reverse('bookings:create')}?service=scheduled")

        self.assertContains(response, "₦1,500 per pickup")
        self.assertContains(response, "Select a frequency to see the estimated total.")

    def test_instant_request_leaves_schedule_fields_unset(self):
        response = self.client.post(
            reverse("bookings:create"),
            {
                "service": Service.objects.get(code=Service.Code.INSTANT).pk,
                "collection_route": Booking.Route.NEW_OWERRI_WORKS_LAYOUT,
                "collection_address": "1 Wetheral Road, Owerri",
            },
        )

        booking = Booking.objects.get()
        self.assertRedirects(
            response,
            reverse("payments:review", args=[booking.pk]),
        )
        self.assertIsNone(booking.collection_date)
        self.assertIsNone(booking.collection_time)

    def test_monthly_plan_saves_four_per_visit_route_time_choices(self):
        response = self.client.post(
            reverse("bookings:create"),
            {
                "service": Service.objects.get(code=Service.Code.MONTHLY).pk,
                "collection_route": Booking.Route.IKENEGU_ALADINMA,
                "collection_address": "12 Aladinma Street, Owerri",
                "monthly_slot_1": CollectionVisit.TimeSlot.MORNING,
                "monthly_slot_2": CollectionVisit.TimeSlot.EVENING,
                "monthly_slot_3": CollectionVisit.TimeSlot.MORNING,
                "monthly_slot_4": CollectionVisit.TimeSlot.EVENING,
            },
        )

        booking = Booking.objects.get()
        visits = list(booking.collection_visits.all())
        self.assertRedirects(
            response,
            reverse("payments:review", args=[booking.pk]),
        )
        self.assertEqual(booking.collection_route, Booking.Route.IKENEGU_ALADINMA)
        self.assertIsNone(booking.collection_date)
        self.assertIsNone(booking.collection_time)
        self.assertEqual(len(visits), Booking.MONTHLY_VISIT_COUNT)
        self.assertEqual(
            [visit.time_slot for visit in visits],
            [
                CollectionVisit.TimeSlot.MORNING,
                CollectionVisit.TimeSlot.EVENING,
                CollectionVisit.TimeSlot.MORNING,
                CollectionVisit.TimeSlot.EVENING,
            ],
        )
        self.assertTrue(all(visit.collection_date is None for visit in visits))
        self.assertContains(
            self.client.get(reverse("bookings:detail", args=[booking.pk])),
            "Your four weekly pickups",
        )

    def test_monthly_plan_requires_a_time_window_for_every_pickup(self):
        response = self.client.post(
            reverse("bookings:create"),
            {
                "service": Service.objects.get(code=Service.Code.MONTHLY).pk,
                "collection_route": Booking.Route.IKENEGU_ALADINMA,
                "collection_address": "12 Aladinma Street, Owerri",
                "monthly_slot_1": CollectionVisit.TimeSlot.MORNING,
                "monthly_slot_2": CollectionVisit.TimeSlot.EVENING,
                "monthly_slot_3": CollectionVisit.TimeSlot.MORNING,
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertFalse(Booking.objects.exists())
        self.assertContains(response, "Choose Morning or Evening.")

    def test_payment_review_shows_scheduled_pickups_and_total_price(self):
        collection_dates = next_scheduled_dates(2)
        booking = Booking.objects.create(
            user=self.user,
            service=Service.objects.get(code=Service.Code.SCHEDULED),
            collection_route=Booking.Route.NEW_OWERRI_WORKS_LAYOUT,
            collection_address="1 Wetheral Road, Owerri",
            collection_date=collection_dates[0],
        )
        CollectionVisit.objects.bulk_create(
            [
                CollectionVisit(
                    booking=booking,
                    visit_number=visit_number,
                    collection_date=collection_dates[visit_number - 1],
                    time_slot=(
                        CollectionVisit.TimeSlot.MORNING
                        if visit_number == 1
                        else CollectionVisit.TimeSlot.EVENING
                    ),
                )
                for visit_number in range(1, 3)
            ]
        )

        response = self.client.get(reverse("payments:review", args=[booking.pk]))

        self.assertContains(response, "Pickup schedule")
        self.assertContains(response, "Pickup 1")
        self.assertContains(response, "Morning")
        self.assertContains(response, "Pickup 2")
        self.assertContains(response, "Evening")
        self.assertContains(response, "You selected 2 pickups at ₦1,500 each.")
        self.assertContains(response, "₦3,000")
        self.assertContains(response, "The team confirms or adjusts the requested dates after payment.")

    def test_payment_assigns_four_weekly_route_dates_and_keeps_them_pending_confirmation(self):
        booking = Booking.objects.create(
            user=self.user,
            service=Service.objects.get(code=Service.Code.MONTHLY),
            collection_route=Booking.Route.IKENEGU_ALADINMA,
            collection_address="12 Aladinma Street, Owerri",
        )
        CollectionVisit.objects.bulk_create(
            [
                CollectionVisit(
                    booking=booking,
                    visit_number=visit_number,
                    time_slot=(
                        CollectionVisit.TimeSlot.MORNING
                        if visit_number % 2
                        else CollectionVisit.TimeSlot.EVENING
                    ),
                )
                for visit_number in range(1, Booking.MONTHLY_VISIT_COUNT + 1)
            ]
        )
        today = timezone.localdate()
        days_until_wednesday = (2 - today.weekday()) % 7 or 7
        first_collection_date = today + timedelta(days=days_until_wednesday)

        booking.confirm_after_payment()

        booking.refresh_from_db()
        visits = list(booking.collection_visits.all())
        self.assertEqual(booking.status, Booking.Status.CONFIRMED)
        self.assertEqual(
            [visit.collection_date for visit in visits],
            [
                first_collection_date + timedelta(days=7 * index)
                for index in range(Booking.MONTHLY_VISIT_COUNT)
            ],
        )
        self.assertTrue(
            all(visit.status == CollectionVisit.Status.PLANNED for visit in visits)
        )

    def test_users_only_see_their_own_bookings(self):
        own_booking = Booking.objects.create(
            user=self.user,
            service=Service.objects.get(code=Service.Code.INSTANT),
            collection_address="My collection address",
        )
        other_user = User.objects.create_user(
            email="other@example.com",
            full_name="Other User",
            is_active=True,
        )
        other_booking = Booking.objects.create(
            user=other_user,
            service=Service.objects.get(code=Service.Code.INSTANT),
            collection_address="Private collection address",
        )

        response = self.client.get(reverse("bookings:list"))
        detail_response = self.client.get(
            reverse("bookings:detail", args=[own_booking.pk])
        )

        self.assertContains(response, own_booking.reference)
        self.assertNotContains(response, other_booking.reference)
        self.assertNotContains(response, "Private collection address")
        self.assertContains(detail_response, own_booking.reference)
        self.assertContains(detail_response, "My collection address")
        self.assertEqual(
            self.client.get(
                reverse("bookings:detail", args=[other_booking.pk])
            ).status_code,
            404,
        )

    def test_my_bookings_controls_preserve_filters_and_routes(self):
        booking = Booking.objects.create(
            user=self.user,
            service=Service.objects.get(code=Service.Code.INSTANT),
            collection_address="My collection address",
        )

        response = self.client.get(
            reverse("bookings:list"),
            {"filter": "all"},
        )

        self.assertContains(response, 'aria-label="Filter bookings"')
        self.assertContains(response, 'aria-current="page"')
        self.assertContains(response, 'href="?filter=upcoming"')
        self.assertContains(response, "View Details")
        self.assertContains(
            response,
            reverse("bookings:detail", args=[booking.pk]),
        )

        empty_response = self.client.get(
            reverse("bookings:list"),
            {"filter": "cancelled"},
        )
        self.assertContains(empty_response, "Explore Services")
        self.assertContains(
            empty_response,
            reverse("services:services"),
        )

    def test_my_bookings_view_details_reuses_arrow_link_styles(self):
        booking = Booking.objects.create(
            user=self.user,
            service=Service.objects.get(code=Service.Code.INSTANT),
            collection_address="My collection address",
        )

        response = self.client.get(reverse("bookings:list"))

        self.assertContains(response, "tb-arrow-link")
        self.assertContains(response, "tb-arrow-text")
        self.assertContains(response, "tb-arrow-icon")
        self.assertContains(
            response,
            reverse("bookings:detail", args=[booking.pk]),
        )

    def test_service_cannot_be_deleted_while_bookings_reference_it(self):
        service = Service.objects.get(code=Service.Code.INSTANT)
        Booking.objects.create(
            user=self.user,
            service=service,
            collection_address="My collection address",
        )

        with self.assertRaises(ProtectedError):
            service.delete()
