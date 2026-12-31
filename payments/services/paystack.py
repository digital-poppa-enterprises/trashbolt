import hmac
import hashlib
import json
import logging
import requests
from decimal import Decimal
from typing import Dict, Optional
from django.conf import settings

logger = logging.getLogger(__name__)


class PaystackService:
    """
    Service client for Paystack payment gateway REST API.
    """
    provider_name = "PAYSTACK"
    BASE_URL = "https://api.paystack.co"

    def __init__(self, secret_key: Optional[str] = None):
        self.secret_key = secret_key or getattr(settings, 'PAYSTACK_SECRET_KEY', '')

    def is_configured(self) -> bool:
        secret = self.secret_key.strip()
        return secret.startswith(("sk_test_", "sk_live_", "rk_test_", "rk_live_")) if secret else False

    def configuration_error(self) -> str:
        if not self.is_configured():
            return "A valid Paystack API key is not configured."
        return ""

    def _get_headers(self) -> Dict[str, str]:
        return {
            "Authorization": f"Bearer {self.secret_key}",
            "Content-Type": "application/json",
            "Accept": "application/json",
        }

    def _connection_error(self, exc: requests.RequestException, operation: str) -> str:
        detail = str(exc).replace(self.secret_key, "[redacted]")[:240]
        logger.exception("Paystack %s request failed: %s", operation, detail)
        return f"Could not connect to Paystack ({type(exc).__name__}: {detail})."

    def initialize_payment(self, booking, reference: str, callback_url: Optional[str] = None):
        """
        Initializes a transaction on Paystack and returns the authorization URL.
        Amount must be provided in Kobo (NGN * 100).
        """
        if not self.is_configured():
            logger.error("Paystack initialization failed: PAYSTACK_SECRET_KEY is not configured.")
            return {"success": False, "error": self.configuration_error()}

        # Calculate amount in Kobo
        amount = Decimal(str(booking.total_price)).quantize(Decimal("0.01"))
        amount_kobo = int(amount * 100)

        payload = {
            "email": booking.user.email,
            "amount": amount_kobo,
            "reference": reference,
            "currency": "NGN",
            "metadata": {
                "booking_id": booking.id,
                "booking_reference": booking.reference,
                "customer_name": booking.user.full_name,
                "custom_fields": [
                    {
                        "display_name": "Booking Reference",
                        "variable_name": "booking_reference",
                        "value": booking.reference
                    }
                ]
            }
        }
        if callback_url:
            payload["callback_url"] = callback_url

        url = f"{self.BASE_URL}/transaction/initialize"
        try:
            response = requests.post(url, json=payload, headers=self._get_headers(), timeout=20)
            try:
                data = response.json()
            except requests.exceptions.JSONDecodeError:
                return {"success": False, "error": "Paystack returned an invalid response.", "raw_data": {}}

            if response.status_code == 200 and data.get("status") is True:
                auth_url = data.get("data", {}).get("authorization_url", "")
                return {
                    "success": True,
                    "checkout_url": auth_url,
                    "reference": reference,
                    "amount": amount,
                    "raw_data": data.get("data", {}),
                }
            else:
                err_msg = data.get("message", "Paystack initialization failed.")
                logger.error(f"Paystack initialization error [{response.status_code}]: {err_msg}")
                return {"success": False, "error": err_msg, "raw_data": data}
        except requests.RequestException as exc:
            return {"success": False, "error": self._connection_error(exc, "initialization")}

    def verify_payment(self, reference: str, transaction_id: Optional[str] = None):
        """
        Verifies a transaction with Paystack using the payment reference.
        """
        if not self.is_configured():
            logger.error("Paystack verification failed: PAYSTACK_SECRET_KEY is not configured.")
            return {"success": False, "verified": False, "error": self.configuration_error()}

        url = f"{self.BASE_URL}/transaction/verify/{reference}"
        try:
            response = requests.get(url, headers=self._get_headers(), timeout=20)
            try:
                data = response.json()
            except requests.exceptions.JSONDecodeError:
                return {"success": False, "verified": False, "status": "FAILED", "error": "Paystack returned an invalid response.", "gateway_response": {}}

            if response.status_code == 200 and data.get("status") is True:
                tx_data = data.get("data", {})
                paystack_status = tx_data.get("status", "").lower()
                amount_kobo = tx_data.get("amount", 0)
                amount_naira = (Decimal(str(amount_kobo)) / Decimal("100.00")).quantize(Decimal("0.01"))
                currency = tx_data.get("currency", "NGN").upper()
                tx_ref = tx_data.get("reference", reference)

                if paystack_status == "success":
                    mapped_status = "SUCCESSFUL"
                    is_verified = True
                elif paystack_status in ("failed", "abandoned"):
                    mapped_status = "FAILED"
                    is_verified = False
                else:
                    mapped_status = "PENDING"
                    is_verified = False

                return {
                    "success": True,
                    "verified": is_verified,
                    "reference": tx_ref,
                    "amount": amount_naira,
                    "currency": currency,
                    "status": mapped_status,
                    "gateway_response": tx_data,
                }
            else:
                err_msg = data.get("message", "Paystack transaction verification failed.")
                return {"success": False, "verified": False, "status": "FAILED", "error": err_msg, "gateway_response": data}
        except requests.RequestException as exc:
            error = self._connection_error(exc, "verification")
            return {
                "success": False,
                "verified": False,
                "status": "FAILED",
                "error": error,
                "gateway_response": {},
            }

    def verify_webhook_signature(self, request_body: bytes, headers: dict) -> bool:
        """
        Validates Paystack webhook HMAC-SHA512 signature from request headers.
        """
        if not self.secret_key:
            return False

        signature = (
            headers.get("x-paystack-signature") or
            headers.get("X-Paystack-Signature") or
            headers.get("HTTP_X_PAYSTACK_SIGNATURE") or
            ""
        )
        if not signature:
            return False

        computed_signature = hmac.new(
            self.secret_key.encode("utf-8"),
            msg=request_body,
            digestmod=hashlib.sha512
        ).hexdigest()

        return hmac.compare_digest(computed_signature, signature)