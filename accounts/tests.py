from datetime import timedelta
import re
from unittest.mock import patch

from django.contrib import admin
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from bookings.models import Booking
from home.models import Notification
from mytrashbolt.models import SavedAddress
from services.models import Service

from .models import EmailVerificationCode, User, UserProfile


class EmailOTPFlowTests(TestCase):
    def _digits(self, code):
        return {f"digit_{index + 1}": digit for index, digit in enumerate(code)}

    def _code_from_email(self, send_mail_mock):
        message = send_mail_mock.call_args.kwargs["message"]
        return re.search(r"\b(\d{6})\b", message).group(1)

    def test_authenticated_customer_is_redirected_from_login_and_signup_to_home(self):
        user = User.objects.create_user(
            email="already-logged-in@example.com",
            full_name="Already Logged In",
            is_active=True,
        )
        self.client.force_login(user)

        for route in ("accounts:login", "accounts:signup"):
            with self.subTest(route=route):
                response = self.client.get(reverse(route))
                self.assertRedirects(response, reverse("home:home"))

    @patch("accounts.views.send_mail", return_value=1)
    def test_signup_verifies_email_before_authenticating(self, send_mail_mock):
        response = self.client.post(
            reverse("accounts:signup"),
            {
                "full_name": "Amina Okafor",
                "email": "amina@example.com",
                "phone": "801 234 5678",
            },
        )

        self.assertRedirects(response, reverse("accounts:otp"))
        user = User.objects.get(email="amina@example.com")
        self.assertFalse(user.is_active)
        self.assertEqual(user.profile.phone_number, "+2348012345678")
        code = self._code_from_email(send_mail_mock)
        email_args = send_mail_mock.call_args.kwargs
        self.assertIn("verify your email", email_args["message"].lower())
        self.assertIn("expires in 10 minutes", email_args["message"])
        self.assertIn("never share", email_args["message"].lower())
        self.assertIn(code, email_args["html_message"])
        self.assertIn("Verify your email", email_args["html_message"])

        invalid_response = self.client.post(
            reverse("accounts:otp"),
            self._digits("000000"),
        )
        self.assertContains(invalid_response, "invalid or has expired")
        user.refresh_from_db()
        self.assertFalse(user.is_active)
        self.assertEqual(user.verification_codes.get().failed_attempts, 1)

        response = self.client.post(reverse("accounts:otp"), self._digits(code))

        self.assertRedirects(response, reverse("home:home"))
        user.refresh_from_db()
        self.assertTrue(user.is_active)
        self.assertTrue(self.client.session.get("_auth_user_id"))
        self.assertIsNotNone(user.verification_codes.get().consumed_at)

    @patch("accounts.views.send_mail", return_value=1)
    def test_otp_page_includes_expiry_and_resend_countdowns(self, send_mail_mock):
        self.client.post(
            reverse("accounts:signup"),
            {
                "full_name": "Amina Okafor",
                "email": "amina@example.com",
                "phone": "8012345678",
            },
        )

        response = self.client.get(reverse("accounts:otp"))

        self.assertContains(response, 'id="otp-expiry-countdown"')
        self.assertContains(response, 'id="resend-countdown"')
        self.assertContains(response, 'id="resend-btn"', html=False)
        self.assertContains(response, "disabled", html=False)
        self.assertGreater(response.context["otp_resend_seconds"], 0)
        self.assertGreater(response.context["otp_expiry_seconds"], 0)

    @patch("accounts.views.send_mail", return_value=1)
    def test_login_sends_and_consumes_one_time_code(self, send_mail_mock):
        user = User.objects.create_user(
            email="existing@example.com",
            full_name="Existing User",
            is_active=True,
        )

        response = self.client.post(
            reverse("accounts:login"),
            {"email": "EXISTING@example.com"},
        )

        self.assertRedirects(response, reverse("accounts:otp"))
        code = self._code_from_email(send_mail_mock)
        self.assertIn("sign in to your Trashbolt account", send_mail_mock.call_args.kwargs["message"])
        response = self.client.post(reverse("accounts:otp"), self._digits(code))

        self.assertRedirects(response, reverse("home:home"))
        self.assertEqual(self.client.session.get("_auth_user_id"), str(user.pk))
        self.assertEqual(
            EmailVerificationCode.objects.filter(user=user, consumed_at__isnull=False).count(),
            1,
        )

    @patch("accounts.views.send_mail", return_value=1)
    def test_resend_is_throttled(self, send_mail_mock):
        self.client.post(
            reverse("accounts:signup"),
            {
                "full_name": "Amina Okafor",
                "email": "amina@example.com",
                "phone": "8012345678",
            },
        )

        response = self.client.post(reverse("accounts:otp_resend"))

        self.assertRedirects(response, reverse("accounts:otp"))
        self.assertEqual(send_mail_mock.call_count, 1)
        self.assertEqual(EmailVerificationCode.objects.count(), 1)


class DjangoAdminConfigurationTests(TestCase):
    def setUp(self):
        self.admin_user = User.objects.create_superuser(
            email="admin@example.com",
            password="AdminPassword123!",
            full_name="Trashbolt Admin",
        )
        self.client.force_login(self.admin_user)

    def test_admin_session_is_not_accepted_as_a_customer_login(self):
        response = self.client.get(reverse("home:home"))

        self.assertRedirects(
            response,
            f"{reverse('accounts:login')}?next={reverse('home:home')}",
        )
        self.assertEqual(
            self.client.session.get("_auth_user_id"),
            str(self.admin_user.pk),
        )
        self.assertEqual(self.client.get(reverse("accounts:login")).status_code, 200)
        self.assertEqual(self.client.get(reverse("admin:index")).status_code, 200)

    def test_operational_models_are_registered(self):
        for model in (
            User,
            UserProfile,
            EmailVerificationCode,
            Service,
            Booking,
            SavedAddress,
            Notification,
        ):
            with self.subTest(model=model):
                self.assertIn(model, admin.site._registry)

    def test_user_admin_uses_email_instead_of_username(self):
        response = self.client.get(reverse("admin:accounts_user_add"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'name="email"')
        self.assertContains(response, 'name="full_name"')
        self.assertNotContains(response, 'name="username"')

    def test_user_admin_can_create_an_email_account(self):
        response = self.client.post(
            reverse("admin:accounts_user_add"),
            {
                "email": "created-in-admin@example.com",
                "full_name": "Created in Admin",
                "usable_password": "true",
                "password1": "TrashboltAdmin987!",
                "password2": "TrashboltAdmin987!",
                "profile-TOTAL_FORMS": "0",
                "profile-INITIAL_FORMS": "0",
                "profile-MIN_NUM_FORMS": "0",
                "profile-MAX_NUM_FORMS": "1000",
                "_save": "Save",
            },
        )

        self.assertEqual(response.status_code, 302)
        created_user = User.objects.get(email="created-in-admin@example.com")
        self.assertEqual(created_user.full_name, "Created in Admin")
        self.assertTrue(created_user.check_password("TrashboltAdmin987!"))

    def test_email_verification_admin_hides_hash_and_is_read_only(self):
        user = User.objects.create_user(
            email="verification@example.com",
            full_name="Verification User",
            is_active=True,
        )
        code = EmailVerificationCode.objects.create(
            user=user,
            purpose=EmailVerificationCode.Purpose.LOGIN,
            code_hash="secret-otp-hash",
            expires_at=timezone.now() + timedelta(minutes=10),
        )

        response = self.client.get(
            reverse("admin:accounts_emailverificationcode_change", args=[code.pk])
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, user.email)
        self.assertNotContains(response, "secret-otp-hash")
        self.assertNotContains(response, "code_hash")
        model_admin = admin.site._registry[EmailVerificationCode]
        self.assertFalse(model_admin.has_add_permission(response.wsgi_request))
        self.assertFalse(model_admin.has_delete_permission(response.wsgi_request, code))
