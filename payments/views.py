import json
import logging
import uuid
from decimal import Decimal

from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.http import HttpRequest, HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_GET, require_POST

from bookings.models import Booking
from .models import Payment
from .services import PaystackService

logger = logging.getLogger(__name__)


@login_required
@require_GET
def review(request: HttpRequest, booking_id: int):
    booking = get_object_or_404(Booking, pk=booking_id, user=request.user)
    payment = getattr(booking, "payment", None)
    amount = booking.total_price
    amount_display = f"{amount:,.0f}"
    unit_price_display = f"{booking.service.price:,.0f}"
    return render(
        request,
        "payments/review-and-payment.html",
        {
            "booking": booking,
            "payment": payment,
            "amount": amount,
            "amount_display": amount_display,
            "unit_price_display": unit_price_display,
        },
    )


@login_required
@require_POST
def initialize(request: HttpRequest, booking_id: int):
    booking = get_object_or_404(Booking, pk=booking_id, user=request.user)
    amount = booking.total_price
    if amount <= 0:
        return render(
            request,
            "payments/payment-result.html",
            {"success": False, "error": "This service has no valid price configured."},
            status=400,
        )

    payment = getattr(booking, "payment", None)
    if payment and payment.payment_status == "SUCCESSFUL":
        return redirect("payments:result")

    reference = (
        payment.payment_reference
        if payment and payment.payment_status == "PENDING"
        else f"{booking.reference}-{uuid.uuid4().hex[:12]}"
    )
    callback_url = request.build_absolute_uri("/payments/result/")
    service = PaystackService()
    result = service.initialize_payment(booking, reference, callback_url)
    if not result["success"]:
        return render(
            request,
            "payments/payment-result.html",
            {"success": False, "error": result["error"]},
            status=502,
        )

    with transaction.atomic():
        payment, _ = Payment.objects.update_or_create(
            booking=booking,
            defaults={
                "payment_provider": "PAYSTACK",
                "payment_reference": reference,
                "payment_status": "PENDING",
                "amount": amount,
                "gateway_response": result["raw_data"],
            },
        )
    return redirect(result["checkout_url"])


@login_required
@require_GET
def result(request: HttpRequest):
    reference = request.GET.get("reference", "").strip()
    if not reference:
        return render(
            request,
            "payments/payment-result.html",
            {"success": False, "error": "Paystack did not return a payment reference."},
        )

    payment = get_object_or_404(Payment.objects.select_related("booking"), payment_reference=reference)
    if payment.booking.user != request.user:
        return render(
            request,
            "payments/payment-result.html",
            {"success": False, "error": "Payment not found."},
            status=404,
        )

    if payment.payment_status == "SUCCESSFUL":
        return render(
            request,
            "payments/payment-result.html",
            {"success": True, "payment": payment, "booking": payment.booking},
        )

    verification = PaystackService().verify_payment(reference)
    if not verification.get("success"):
        return render(
            request,
            "payments/payment-result.html",
            {
                "success": False,
                "error": (
                    "We could not confirm your payment yet. Its status has not been "
                    "changed; please check again shortly."
                ),
                "payment": payment,
                "pending": True,
            },
        )

    if verification.get("reference") != payment.payment_reference:
        logger.error(
            "Paystack verification reference mismatch for %s",
            payment.payment_reference,
        )
        return render(
            request,
            "payments/payment-result.html",
            {
                "success": False,
                "error": "The payment reference could not be verified.",
                "payment": payment,
                "pending": True,
            },
            status=400,
        )

    if verification.get("status") == "FAILED":
        payment.mark_failed(verification.get("gateway_response"))
        return render(
            request,
            "payments/payment-result.html",
            {
                "success": False,
                "error": verification.get("error") or "Paystack reports that the payment was not successful.",
                "payment": payment,
            },
            status=400,
        )

    if (
        verification.get("status") != "SUCCESSFUL"
        or not verification.get("verified")
    ):
        return render(
            request,
            "payments/payment-result.html",
            {
                "success": False,
                "error": (
                    "Your payment is still processing. Its status has not been "
                    "changed; please check again shortly."
                ),
                "payment": payment,
                "pending": True,
            },
        )

    if verification.get("currency") != "NGN" or verification.get("amount") != payment.amount:
        logger.error("Paystack result amount/currency mismatch for %s", reference)
        return render(
            request,
            "payments/payment-result.html",
            {
                "success": False,
                "error": "The payment amount or currency could not be verified.",
                "payment": payment,
                "pending": True,
            },
            status=400,
        )

    with transaction.atomic():
        payment.mark_successful(verification["gateway_response"])
        payment.booking.confirm_after_payment()

    return render(
        request,
        "payments/payment-result.html",
        {"success": True, "payment": payment, "booking": payment.booking},
    )


@csrf_exempt
@require_POST
def webhook(request: HttpRequest):
    service = PaystackService()
    if not service.verify_webhook_signature(request.body, request.META):
        logger.warning("Rejected Paystack webhook with an invalid signature.")
        return JsonResponse({"error": "Invalid webhook signature."}, status=400)

    try:
        payload = json.loads(request.body.decode("utf-8"))
    except (json.JSONDecodeError, UnicodeDecodeError):
        return JsonResponse({"error": "Invalid JSON payload."}, status=400)

    if payload.get("event") != "charge.success":
        return JsonResponse({"status": "ignored"})

    data = payload.get("data", {})
    reference = data.get("reference")
    if not reference:
        return JsonResponse({"error": "Missing payment reference."}, status=400)

    payment = Payment.objects.select_related("booking").filter(payment_reference=reference).first()
    if not payment:
        return JsonResponse({"status": "ignored"})
    if payment.payment_status == "SUCCESSFUL":
        return JsonResponse({"status": "already_processed"})

    amount_kobo = data.get("amount")
    currency = str(data.get("currency", "NGN")).upper()
    if amount_kobo is None:
        return JsonResponse({"error": "Missing payment amount."}, status=400)

    try:
        amount_naira = Decimal(str(amount_kobo)) / Decimal("100")
    except Exception:
        return JsonResponse({"error": "Invalid payment amount."}, status=400)

    if currency != "NGN" or amount_naira != payment.amount:
        logger.error("Paystack webhook amount/currency mismatch for %s", reference)
        return JsonResponse({"error": "Amount or currency mismatch."}, status=400)

    verification = service.verify_payment(reference)
    if not verification["success"] or not verification["verified"]:
        return JsonResponse({"error": "Paystack verification failed."}, status=400)

    with transaction.atomic():
        payment.mark_successful(data)
        payment.booking.confirm_after_payment()

    return JsonResponse({"status": "processed"})
