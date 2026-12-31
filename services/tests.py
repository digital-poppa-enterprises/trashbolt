from django.test import TestCase
from django.urls import reverse

from accounts.models import User
from .models import Service


class ServiceBookingLinksTests(TestCase):
    def test_service_links_use_the_booking_create_route(self):
        user = User.objects.create_user(
            email="services@example.com",
            full_name="Services User",
            is_active=True,
        )
        self.client.force_login(user)

        response = self.client.get(reverse("services:services"))

        for service_code in ("instant", "scheduled", "monthly"):
            self.assertContains(
                response,
                f'href="{reverse("bookings:create")}?service={service_code}"',
            )

    def test_launch_prices_and_routes_are_shown(self):
        user = User.objects.create_user(
            email="launch-prices@example.com",
            full_name="Launch Price User",
            is_active=True,
        )
        self.client.force_login(user)

        response = self.client.get(reverse("services:services"))

        self.assertEqual(
            {
                service.code: service.price
                for service in Service.objects.all()
            },
            {
                "instant": 5500,
                "scheduled": 1500,
                "monthly": 4000,
            },
        )
        self.assertContains(response, "₦5,500")
        self.assertContains(response, "₦1,500")
        self.assertContains(response, "₦4,000")
        self.assertContains(response, "₦1,000 per visit")
        self.assertContains(response, "New Owerri / Works Layout")
        self.assertContains(response, "Ikenegbu / Aladinma")
        self.assertContains(response, "Douglas Road / Tetlow / Relief Market")
        self.assertContains(response, "Monday")
        self.assertContains(response, "Wednesday")
        self.assertContains(response, "Saturday")
        self.assertContains(
            response,
            "Tuesday · New Owerri / Works Layout",
        )
        self.assertContains(
            response,
            "Thursday · Ikenegbu / Aladinma",
        )
        self.assertContains(
            response,
            "Friday · Douglas Road / Tetlow / Relief Market",
        )
        self.assertContains(
            response,
            "Tuesday for New Owerri / Works Layout",
        )
