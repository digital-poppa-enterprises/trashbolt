from datetime import timedelta
from io import StringIO
from unittest.mock import Mock, patch

from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import TestCase
from django.test import override_settings
from django.urls import reverse
from django.utils import timezone

from accounts.models import User
from bookings.models import Booking, CollectionVisit, ScheduledPickupSchedule
from payments.models import Payment
from services.models import Service
from .services.paystack import PaystackService


class PaystackConfigurationTests(TestCase):
    @override_settings(PAYSTACK_SECRET_KEY="rk_test_example")
    def test_restricted_key_is_accepted_when_permissions_are_configured_in_paystack(self):
        service = PaystackService()

        self.assertTrue(service.is_configured())
        self.assertEqual(service.configuration_error(), "")

    @override_settings(PAYSTACK_SECRET_KEY="sk_test_example")
    def test_standard_secret_key_is_accepted(self):
        self.assertTrue(PaystackService().is_configured())

    @override_settings(PAYSTACK_SECRET_KEY="sk_test_example")
    def test_scheduled_booking_initializes_payment_for_all_selected_pickups(self):
        user = User.objects.create_user(
            email="scheduled-payment@example.com",
            full_name="Scheduled Payment User",
            is_active=True,
        )
        service = Service.objects.get(code=Service.Code.SCHEDULED)
        today = timezone.localdate()
        available_weekdays = ScheduledPickupSchedule.get_current().available_weekday_numbers
        route_weekday = Booking.SCHEDULED_ROUTE_WEEKDAYS[
            Booking.Route.NEW_OWERRI_WORKS_LAYOUT
        ]
        collection_dates = [
            today + timedelta(days=offset)
            for offset in range(2, 31)
            if (today + timedelta(days=offset)).weekday() == route_weekday
            and route_weekday in available_weekdays
        ][:3]
        booking = Booking.objects.create(
            user=user,
            service=service,
            collection_route=Booking.Route.NEW_OWERRI_WORKS_LAYOUT,
            collection_address="1 Wetheral Road, Owerri",
            collection_date=collection_dates[0],
        )
        CollectionVisit.objects.bulk_create(
            [
                CollectionVisit(
                    booking=booking,
                    visit_number=visit_number,
                    collection_date=collection_date,
                    time_slot=CollectionVisit.TimeSlot.MORNING,
                )
                for visit_number, collection_date in enumerate(collection_dates, start=1)
            ]
        )
        response = Mock(status_code=200)
        response.json.return_value = {
            "status": True,
            "data": {"authorization_url": "https://paystack.test/checkout"},
        }

        with patch("payments.services.paystack.requests.post", return_value=response) as post:
            result = PaystackService().initialize_payment(booking, "test-reference")

        self.assertTrue(result["success"])
        self.assertEqual(post.call_args.kwargs["json"]["amount"], 450_000)


class PendingPaymentReconciliationTests(TestCase):
    def setUp(self):
        user = User.objects.create_user(
            email="reconcile-payment@example.com",
            full_name="Reconcile Payment User",
            is_active=True,
        )
        booking = Booking.objects.create(
            user=user,
            service=Service.objects.get(code=Service.Code.INSTANT),
            collection_address="1 Wetheral Road, Owerri",
        )
        self.payment = Payment.objects.create(
            booking=booking,
            payment_reference="reconcile-test-reference",
            amount=booking.total_price,
        )
        Payment.objects.filter(pk=self.payment.pk).update(
            updated_at=timezone.now() - timedelta(hours=48),
        )
        self.payment.refresh_from_db()

    @staticmethod
    def verification(status, **overrides):
        result = {
            "success": True,
            "verified": status == "SUCCESSFUL",
            "reference": "reconcile-test-reference",
            "amount": Payment.objects.get(
                payment_reference="reconcile-test-reference"
            ).amount,
            "currency": "NGN",
            "status": status,
            "gateway_response": {"status": status.lower()},
        }
        result.update(overrides)
        return result

    def run_reconciliation(self, verification, *args, **kwargs):
        output = StringIO()
        with patch(
            "payments.management.commands.reconcile_pending_payments.PaystackService"
        ) as service_class:
            service = service_class.return_value
            service.is_configured.return_value = True
            service.verify_payment.return_value = verification
            call_command(
                "reconcile_pending_payments",
                *args,
                stdout=output,
                **kwargs,
            )
        return output.getvalue(), service

    def test_reconciles_provider_success_and_confirms_booking(self):
        output, service = self.run_reconciliation(self.verification("SUCCESSFUL"))

        self.payment.refresh_from_db()
        self.payment.booking.refresh_from_db()
        self.assertIn("marked successful", output)
        service.verify_payment.assert_called_once_with(self.payment.payment_reference)
        self.assertEqual(self.payment.payment_status, "SUCCESSFUL")
        self.assertEqual(self.payment.booking.status, Booking.Status.CONFIRMED)

    def test_reconciles_provider_failure(self):
        output, _ = self.run_reconciliation(self.verification("FAILED"))

        self.payment.refresh_from_db()
        self.assertIn("marked failed", output)
        self.assertEqual(self.payment.payment_status, "FAILED")

    def test_keeps_provider_pending_payment_pending_and_refreshes_check_time(self):
        output, _ = self.run_reconciliation(self.verification("PENDING"))

        self.payment.refresh_from_db()
        self.assertIn("still pending", output)
        self.assertEqual(self.payment.payment_status, "PENDING")
        self.assertGreater(self.payment.updated_at, timezone.now() - timedelta(minutes=1))

    def test_dry_run_does_not_change_payment_or_booking(self):
        self.run_reconciliation(
            self.verification("SUCCESSFUL"),
            "--dry-run",
        )

        self.payment.refresh_from_db()
        self.payment.booking.refresh_from_db()
        self.assertEqual(self.payment.payment_status, "PENDING")
        self.assertEqual(self.payment.booking.status, Booking.Status.REQUEST_RECEIVED)

    def test_leaves_payment_pending_when_verification_data_does_not_match(self):
        output = StringIO()
        error_output = StringIO()
        with patch(
            "payments.management.commands.reconcile_pending_payments.PaystackService"
        ) as service_class:
            service = service_class.return_value
            service.is_configured.return_value = True
            service.verify_payment.return_value = self.verification(
                "SUCCESSFUL",
                amount=self.payment.amount + 1,
            )
            with self.assertRaises(CommandError):
                call_command(
                    "reconcile_pending_payments",
                    stdout=output,
                    stderr=error_output,
                )

        self.payment.refresh_from_db()
        self.assertEqual(self.payment.payment_status, "PENDING")
        self.assertIn("did not match", error_output.getvalue())

    def test_skips_recent_pending_payment(self):
        Payment.objects.filter(pk=self.payment.pk).update(updated_at=timezone.now())

        output, service = self.run_reconciliation(self.verification("PENDING"))

        self.assertIn("No stale pending payments found.", output)
        service.verify_payment.assert_not_called()


class PaymentResultTests(TestCase):
    def setUp(self):
        user = User.objects.create_user(
            email="payment-result@example.com",
            full_name="Payment Result User",
            is_active=True,
        )
        self.client.force_login(user)
        self.booking = Booking.objects.create(
            user=user,
            service=Service.objects.get(code=Service.Code.INSTANT),
            collection_address="1 Wetheral Road, Owerri",
        )
        self.payment = Payment.objects.create(
            booking=self.booking,
            payment_reference="payment-result-reference",
            amount=self.booking.total_price,
        )

    def verification(self, status, **overrides):
        result = {
            "success": True,
            "verified": status == "SUCCESSFUL",
            "reference": self.payment.payment_reference,
            "amount": self.payment.amount,
            "currency": "NGN",
            "status": status,
            "gateway_response": {"status": status.lower()},
        }
        result.update(overrides)
        return result

    def get_result(self):
        return self.client.get(
            reverse("payments:result"),
            {"reference": self.payment.payment_reference},
        )

    def test_temporary_verification_failure_keeps_payment_pending(self):
        with patch(
            "payments.views.PaystackService.verify_payment",
            return_value={
                "success": False,
                "verified": False,
                "error": "Gateway unavailable",
            },
        ):
            response = self.get_result()

        self.payment.refresh_from_db()
        self.assertContains(response, "status has not been changed")
        self.assertEqual(self.payment.payment_status, "PENDING")

    def test_provider_pending_result_keeps_payment_pending(self):
        with patch(
            "payments.views.PaystackService.verify_payment",
            return_value=self.verification("PENDING"),
        ):
            response = self.get_result()

        self.payment.refresh_from_db()
        self.assertContains(response, "Payment is processing")
        self.assertContains(response, "Your payment is still processing.")
        self.assertEqual(self.payment.payment_status, "PENDING")

    def test_confirmed_provider_failure_marks_payment_failed(self):
        with patch(
            "payments.views.PaystackService.verify_payment",
            return_value=self.verification("FAILED"),
        ):
            response = self.get_result()

        self.payment.refresh_from_db()
        self.assertEqual(response.status_code, 400)
        self.assertEqual(self.payment.payment_status, "FAILED")

    def test_retry_after_confirmed_failure_uses_a_new_reference(self):
        self.payment.mark_failed({"status": "failed"})
        with patch("payments.views.PaystackService") as service_class:
            service_class.return_value.initialize_payment.return_value = {
                "success": True,
                "checkout_url": "https://paystack.test/checkout",
                "raw_data": {},
            }
            response = self.client.post(
                reverse("payments:initialize", args=(self.booking.pk,)),
            )

        self.payment.refresh_from_db()
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response["Location"], "https://paystack.test/checkout")
        self.assertNotEqual(
            self.payment.payment_reference,
            "payment-result-reference",
        )
        self.assertEqual(self.payment.payment_status, "PENDING")
