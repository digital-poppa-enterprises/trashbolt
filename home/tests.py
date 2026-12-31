from datetime import timedelta

from django.contrib import admin
from django.core.exceptions import ValidationError
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from accounts.models import User
from bookings.models import Booking
from services.models import Service

from .models import Notification
from .admin import NotificationAdmin, NotificationAdminForm


class HomePageTests(TestCase):
    def test_privacy_policy_page_is_public_and_ndpa_focused(self):
        response = self.client.get(reverse("privacy"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Nigeria Data Protection Act 2023")
        self.assertContains(response, "Your data protection rights")
        self.assertContains(response, "Nigeria Data Protection Commission")

    def test_terms_page_is_public_and_links_to_privacy_policy(self):
        response = self.client.get(reverse("terms"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Terms &amp; Conditions")
        self.assertContains(response, reverse("privacy"))

    def test_public_landing_page_redirects_authenticated_customers_to_home(self):
        user = User.objects.create_user(
            email="landing@example.com",
            full_name="Landing User",
            is_active=True,
        )
        self.client.force_login(user)

        response = self.client.get(reverse("landing"))

        self.assertRedirects(response, reverse("home:home"))

    def test_anonymous_user_can_view_public_landing_page(self):
        response = self.client.get(reverse("landing"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Waste collection made simple.")

    def test_landing_page_shows_whatsapp_support_link(self):
        response = self.client.get(reverse("landing"))

        self.assertContains(
            response,
            'aria-label="Chat with Trashbolt support on WhatsApp"',
        )
        self.assertContains(response, "<span>WhatsApp</span>")
        self.assertNotContains(response, "<span>WhatsApp support</span>")
        self.assertContains(response, "https://wa.me/2349025674150?text=")
        self.assertContains(response, 'target="_blank"')
        self.assertContains(response, 'rel="noopener noreferrer"')

    def test_home_requires_login(self):
        response = self.client.get(reverse("home:home"))

        self.assertRedirects(
            response,
            f"{reverse('accounts:login')}?next={reverse('home:home')}",
        )

    def test_authenticated_user_sees_home(self):
        user = User.objects.create_user(
            email="home@example.com",
            full_name="Chinedu Okafor",
            is_active=True,
        )
        self.client.force_login(user)

        response = self.client.get(reverse("home:home"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Welcome, Chinedu Okafor.")
        self.assertContains(
            response,
            f'href="{reverse("services:services")}"',
            count=6,
        )

    def test_home_shows_only_the_current_users_bookings(self):
        user = User.objects.create_user(
            email="dashboard@example.com",
            full_name="Dashboard User",
            is_active=True,
        )
        self.client.force_login(user)
        upcoming = Booking.objects.create(
            user=user,
            service=Service.objects.get(code=Service.Code.SCHEDULED),
            status=Booking.Status.CONFIRMED,
            collection_address="1 Wetheral Road, Owerri",
            collection_date=timezone.localdate() + timedelta(days=1),
        )
        other_user = User.objects.create_user(
            email="dashboard-other@example.com",
            full_name="Other User",
            is_active=True,
        )
        Booking.objects.create(
            user=other_user,
            service=Service.objects.get(code=Service.Code.INSTANT),
            collection_address="Another user's private address",
        )

        response = self.client.get(reverse("home:home"))

        self.assertContains(response, "Scheduled Pickup")
        self.assertContains(
            response,
            reverse("bookings:detail", args=[upcoming.pk]),
        )
        self.assertNotContains(response, "Another user's private address")

    def test_home_shows_up_to_three_nearest_upcoming_collections(self):
        user = User.objects.create_user(
            email="upcoming@example.com",
            full_name="Upcoming User",
            is_active=True,
        )
        self.client.force_login(user)
        service = Service.objects.get(code=Service.Code.SCHEDULED)

        bookings = [
            Booking.objects.create(
                user=user,
                service=service,
                status=Booking.Status.CONFIRMED,
                collection_address=f"Address {index}",
                collection_date=timezone.localdate() + timedelta(days=index),
            )
            for index in range(1, 5)
        ]

        response = self.client.get(reverse("home:home"))

        self.assertEqual(
            list(response.context["upcoming_collections"]),
            bookings[:3],
        )
        self.assertContains(
            response,
            reverse("bookings:detail", args=[bookings[0].pk]),
        )

    def test_home_navigation_links_reuse_arrow_link_styles(self):
        user = User.objects.create_user(
            email="arrow-links@example.com",
            full_name="Arrow Links User",
            is_active=True,
        )
        self.client.force_login(user)
        Booking.objects.create(
            user=user,
            service=Service.objects.get(code=Service.Code.SCHEDULED),
            status=Booking.Status.CONFIRMED,
            collection_address="1 Wetheral Road, Owerri",
            collection_date=timezone.localdate() + timedelta(days=1),
        )

        response = self.client.get(reverse("home:home"))

        self.assertContains(response, "View All")
        self.assertContains(response, "View All Bookings")
        self.assertContains(response, "View Details")
        self.assertContains(response, "tb-arrow-link", count=3)
        self.assertContains(response, "tb-arrow-text", count=3)


class NotificationsPageTests(TestCase):
    def test_notifications_requires_login(self):
        response = self.client.get(reverse("home:notifications"))

        self.assertRedirects(
            response,
            f"{reverse('accounts:login')}?next={reverse('home:notifications')}",
        )

    def test_authenticated_user_sees_notifications(self):
        user = User.objects.create_user(
            email="notifications@example.com",
            full_name="Chinedu Okafor",
            is_active=True,
        )
        Notification.objects.create(
            recipient=user,
            title="Booking update",
            body="Your booking was received.",
            kind=Notification.Kind.BOOKING_REQUEST,
        )
        self.client.force_login(user)

        response = self.client.get(reverse("home:notifications"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Notifications")
        self.assertContains(response, 'aria-label="Notifications (1 unread)"')
        self.assertContains(
            response,
            'class="notification-badge bg-primary text-on-primary">1</span>',
        )

    def test_booking_creation_and_status_changes_create_notifications(self):
        user = User.objects.create_user(
            email="notification-flow@example.com",
            full_name="Notification User",
            is_active=True,
        )
        booking = Booking.objects.create(
            user=user,
            service=Service.objects.get(code=Service.Code.INSTANT),
            collection_address="Notification address",
        )

        self.assertEqual(
            list(user.notifications.values_list("kind", flat=True)),
            ["booking_request"],
        )

        booking.status = Booking.Status.CONFIRMED
        booking.save(update_fields=["status"])
        booking.save(update_fields=["status"])

        notifications = list(user.notifications.order_by("-created_at"))
        self.assertEqual(len(notifications), 2)
        self.assertEqual(notifications[0].kind, "booking_confirmed")
        self.assertEqual(notifications[0].booking, booking)

    def test_notification_feed_and_actions_are_user_owned(self):
        user = User.objects.create_user(
            email="notification-owner@example.com",
            full_name="Owner",
            is_active=True,
        )
        other = User.objects.create_user(
            email="notification-other@example.com",
            full_name="Other",
            is_active=True,
        )
        own_booking = Booking.objects.create(
            user=user,
            service=Service.objects.get(code=Service.Code.INSTANT),
            collection_address="Owner address",
        )
        own = user.notifications.create(
            title="Owner update",
            body="Only owner should see this.",
            booking=own_booking,
            kind="booking_confirmed",
        )
        other_notification = other.notifications.create(
            title="Private update",
            body="Not for owner.",
            kind="admin_message",
        )
        self.client.force_login(user)

        response = self.client.get(reverse("home:notifications"))
        self.assertContains(response, "Owner update")
        self.assertNotContains(response, "Private update")

        open_response = self.client.post(
            reverse("home:open_notification", args=[own.pk])
        )
        self.assertRedirects(
            open_response,
            reverse("bookings:detail", args=[own_booking.pk]),
        )
        own.refresh_from_db()
        self.assertIsNotNone(own.read_at)

        self.assertEqual(
            self.client.post(
                reverse("home:open_notification", args=[other_notification.pk])
            ).status_code,
            404,
        )

    def test_mark_all_is_post_only_and_marks_only_current_user(self):
        user = User.objects.create_user(
            email="notification-mark@example.com",
            full_name="Mark User",
            is_active=True,
        )
        other = User.objects.create_user(
            email="notification-mark-other@example.com",
            full_name="Mark Other",
            is_active=True,
        )
        own = user.notifications.create(title="A", body="A", kind="admin_message")
        foreign = other.notifications.create(title="B", body="B", kind="admin_message")
        self.client.force_login(user)

        self.assertEqual(
            self.client.get(reverse("home:mark_all_read")).status_code,
            405,
        )
        response = self.client.post(reverse("home:mark_all_read"))
        self.assertRedirects(response, reverse("home:notifications"))

        own.refresh_from_db()
        foreign.refresh_from_db()
        self.assertIsNotNone(own.read_at)
        self.assertIsNone(foreign.read_at)

    def test_unread_count_is_current_user_only(self):
        user = User.objects.create_user(
            email="notification-count@example.com",
            full_name="Count User",
            is_active=True,
        )
        other = User.objects.create_user(
            email="notification-count-other@example.com",
            full_name="Count Other",
            is_active=True,
        )
        user.notifications.create(title="Unread", body="One", kind="admin_message")
        user.notifications.create(title="Unread", body="Two", kind="admin_message")
        other.notifications.create(title="Unread", body="Other", kind="admin_message")
        self.client.force_login(user)

        response = self.client.get(reverse("home:notifications"))

        self.assertEqual(response.context["unread_count"], 2)
        self.assertEqual(response.context["notification_unread_count"], 2)
        self.assertContains(response, "Notifications (2 unread)")

    def test_admin_message_rejects_booking_from_another_recipient(self):
        recipient = User.objects.create_user(
            email="notification-recipient@example.com",
            full_name="Recipient",
            is_active=True,
        )
        other = User.objects.create_user(
            email="notification-recipient-other@example.com",
            full_name="Other Recipient",
            is_active=True,
        )
        booking = Booking.objects.create(
            user=other,
            service=Service.objects.get(code=Service.Code.INSTANT),
            collection_address="Other address",
        )
        notification = Notification(
            recipient=recipient,
            title="Message",
            body="Invalid linked message",
            booking=booking,
            kind=Notification.Kind.ADMIN_MESSAGE,
        )

        with self.assertRaises(ValidationError):
            notification.clean()

    def test_admin_creation_and_edit_behavior_preserve_notification_kind(self):
        staff = User.objects.create_superuser(
            email="notification-admin@example.com",
            password="test-password",
            full_name="Notification Admin",
        )
        recipient = User.objects.create_user(
            email="notification-admin-recipient@example.com",
            full_name="Admin Recipient",
            is_active=True,
        )
        booking = Booking.objects.create(
            user=recipient,
            service=Service.objects.get(code=Service.Code.INSTANT),
            collection_address="Admin message address",
        )
        form = NotificationAdminForm(
            data={
                "recipient": recipient.pk,
                "booking": booking.pk,
                "title": "Approval context",
                "body": "Your booking has been reviewed.",
            }
        )

        self.assertEqual(
            list(form.fields),
            ["recipient", "booking", "title", "body"],
        )
        self.assertTrue(form.is_valid(), form.errors)

        model_admin = NotificationAdmin(Notification, admin.site)
        created = form.save(commit=False)
        model_admin.save_model(None, created, form, change=False)
        created.refresh_from_db()
        self.assertEqual(created.kind, Notification.Kind.ADMIN_MESSAGE)

        original_kind = created.kind
        edit_form = NotificationAdminForm(
            data={
                "recipient": recipient.pk,
                "booking": booking.pk,
                "title": "Updated approval context",
                "body": "Updated review details.",
            },
            instance=created,
        )
        self.assertTrue(edit_form.is_valid(), edit_form.errors)
        edited = edit_form.save(commit=False)
        model_admin.save_model(None, edited, edit_form, change=True)
        edited.refresh_from_db()
        self.assertEqual(edited.kind, original_kind)

        booking_status_notice = recipient.notifications.create(
            title="Collection confirmed",
            body="Confirmed.",
            booking=booking,
            kind=Notification.Kind.BOOKING_CONFIRMED,
        )
        model_admin.save_model(
            None,
            booking_status_notice,
            edit_form,
            change=True,
        )
        booking_status_notice.refresh_from_db()
        self.assertEqual(
            booking_status_notice.kind,
            Notification.Kind.BOOKING_CONFIRMED,
        )
