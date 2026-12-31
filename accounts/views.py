import secrets
from datetime import timedelta

from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.hashers import check_password, make_password
from django.core.mail import send_mail
from django.db import transaction
from django.db.models import F
from django.shortcuts import redirect, render
from django.template.loader import render_to_string
from django.utils import timezone
from django.views.decorators.http import require_POST

from .forms import OTPVerificationForm, SignInForm, SignUpForm
from .models import EmailVerificationCode, User, UserProfile


OTP_LENGTH = 6
OTP_LIFETIME = timedelta(minutes=10)
OTP_RESEND_DELAY = timedelta(seconds=60)
OTP_MAX_ATTEMPTS = 5
OTP_SESSION_KEYS = ("otp_user_id", "otp_email", "otp_purpose")


def _mask_email(email):
    local_part, separator, domain = email.partition("@")
    if not separator:
        return email
    masked_local = f"{local_part[0]}***{local_part[-1]}" if len(local_part) > 1 else "***"
    return f"{masked_local}@{domain}"


def _issue_code(user, purpose):
    now = timezone.now()
    recent_code = EmailVerificationCode.objects.filter(
        user=user,
        purpose=purpose,
        consumed_at__isnull=True,
        expires_at__gt=now,
        created_at__gt=now - OTP_RESEND_DELAY,
    ).exists()
    if recent_code:
        return False

    EmailVerificationCode.objects.filter(
        user=user,
        purpose=purpose,
        consumed_at__isnull=True,
    ).update(consumed_at=now)

    code = f"{secrets.randbelow(10 ** OTP_LENGTH):0{OTP_LENGTH}d}"
    EmailVerificationCode.objects.create(
        user=user,
        purpose=purpose,
        code_hash=make_password(code),
        expires_at=now + OTP_LIFETIME,
    )
    email_context = {
        "code": code,
        "full_name": user.full_name or "there",
        "is_signup": purpose == EmailVerificationCode.Purpose.SIGNUP,
    }
    sent_count = send_mail(
        subject="Your Trashbolt verification code",
        message=render_to_string("accounts/emails/otp_code.txt", email_context),
        from_email=None,
        recipient_list=[user.email],
        html_message=render_to_string("accounts/emails/otp_code.html", email_context),
        fail_silently=False,
    )
    if sent_count != 1:
        raise RuntimeError("The verification email could not be sent.")
    return True


def signup(request):
    if request.user.is_authenticated:
        if request.user.is_staff or request.user.is_superuser:
            return redirect("admin:index")
        return redirect("home:home")

    form = SignUpForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        with transaction.atomic():
            user = User.objects.create_user(
                email=form.cleaned_data["email"],
                full_name=form.cleaned_data["full_name"],
                is_active=False,
            )
            UserProfile.objects.create(
                user=user,
                phone_number=form.cleaned_data["phone"],
            )
            _issue_code(user, EmailVerificationCode.Purpose.SIGNUP)
            request.session["otp_user_id"] = user.pk
            request.session["otp_email"] = user.email
            request.session["otp_purpose"] = EmailVerificationCode.Purpose.SIGNUP

        messages.info(request, "Check your email for a verification code.")
        return redirect("accounts:otp")

    return render(request, "accounts/signup.html", {"form": form})


def login_view(request):
    if request.user.is_authenticated and not (
        request.user.is_staff or request.user.is_superuser
    ):
        return redirect("home:home")

    form = SignInForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        email = form.cleaned_data["email"]
        user = User.objects.filter(email__iexact=email).first()
        purpose = None

        if user is not None:
            purpose = (
                EmailVerificationCode.Purpose.LOGIN
                if user.is_active
                else EmailVerificationCode.Purpose.SIGNUP
            )
            _issue_code(user, purpose)

        request.session["otp_user_id"] = user.pk if user else None
        request.session["otp_email"] = email
        request.session["otp_purpose"] = purpose or EmailVerificationCode.Purpose.LOGIN
        messages.info(
            request,
            "If an account exists for this email, a verification code has been sent.",
        )
        return redirect("accounts:otp")

    return render(request, "accounts/login.html", {"form": form})


def verify_email(request):
    email = request.session.get("otp_email")
    user_id = request.session.get("otp_user_id")
    purpose = request.session.get("otp_purpose")
    if not email or not purpose:
        return redirect("accounts:login")

    otp_context = {}
    user = User.objects.filter(pk=user_id).first() if user_id else None
    if user is not None:
        verification = (
            EmailVerificationCode.objects.filter(
                user=user,
                purpose=purpose,
                consumed_at__isnull=True,
            )
            .order_by("-created_at")
            .first()
        )
        if verification is not None:
            now = timezone.now()
            resend_at = verification.created_at + OTP_RESEND_DELAY
            otp_context["otp_resend_seconds"] = max(
                0,
                int((resend_at - now).total_seconds()),
            )
            otp_context["otp_expiry_seconds"] = max(
                0,
                int((verification.expires_at - now).total_seconds()),
            )

    form = OTPVerificationForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        verification = None
        if user is not None:
            verification = EmailVerificationCode.objects.filter(
                user=user,
                purpose=purpose,
                consumed_at__isnull=True,
                expires_at__gt=timezone.now(),
                failed_attempts__lt=OTP_MAX_ATTEMPTS,
            ).order_by("-created_at").first()

        code_matches = bool(
            verification
            and check_password(form.cleaned_data["code"], verification.code_hash)
        )
        if code_matches:
            now = timezone.now()
            consumed = EmailVerificationCode.objects.filter(
                pk=verification.pk,
                consumed_at__isnull=True,
                expires_at__gt=now,
                failed_attempts__lt=OTP_MAX_ATTEMPTS,
            ).update(consumed_at=now)
            if consumed:
                if purpose == EmailVerificationCode.Purpose.SIGNUP and not user.is_active:
                    user.is_active = True
                    user.save(update_fields=["is_active"])
                if user.is_active:
                    login(request, user, backend="django.contrib.auth.backends.ModelBackend")
                    for key in OTP_SESSION_KEYS:
                        request.session.pop(key, None)
                    messages.success(request, "Your email has been verified.")
                    return redirect("home:home")

        elif verification:
            EmailVerificationCode.objects.filter(
                pk=verification.pk,
                consumed_at__isnull=True,
                failed_attempts__lt=OTP_MAX_ATTEMPTS,
            ).update(failed_attempts=F("failed_attempts") + 1)

        form.add_error(None, "The verification code is invalid or has expired.")

    return render(
        request,
        "verifications/otp_verification.html",
        {
            "form": form,
            "masked_email": _mask_email(email),
            **otp_context,
        },
    )


@require_POST
def resend_code(request):
    user_id = request.session.get("otp_user_id")
    email = request.session.get("otp_email")
    purpose = request.session.get("otp_purpose")
    user = User.objects.filter(pk=user_id).first() if user_id else None

    if user is not None and purpose:
        sent = _issue_code(user, purpose)
        if sent:
            messages.info(request, "A new verification code has been sent.")
        else:
            messages.info(request, "Please wait before requesting another code.")
    else:
        messages.info(
            request,
            "If an account exists for this email, a verification code has been sent.",
        )

    if not email or not purpose:
        return redirect("accounts:login")
    return redirect("accounts:otp")
