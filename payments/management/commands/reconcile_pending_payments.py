from datetime import timedelta

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from payments.models import Payment
from payments.services import PaystackService


class Command(BaseCommand):
    help = "Reconcile stale pending payments against Paystack."

    def add_arguments(self, parser):
        parser.add_argument(
            "--older-than-hours",
            type=int,
            default=24,
            help="Only check payments not updated within this many hours (default: 24).",
        )
        parser.add_argument(
            "--dry-run",
            action="store_true",
            help="Check Paystack without changing local payment or booking records.",
        )

    def handle(self, *args, **options):
        older_than_hours = options["older_than_hours"]
        if older_than_hours < 1:
            raise CommandError("--older-than-hours must be at least 1.")

        service = PaystackService()
        if not service.is_configured():
            raise CommandError(service.configuration_error())

        cutoff = timezone.now() - timedelta(hours=older_than_hours)
        payments = list(
            Payment.objects.filter(
                payment_status="PENDING",
                updated_at__lte=cutoff,
            )
            .select_related("booking")
            .order_by("updated_at", "pk")
        )
        if not payments:
            self.stdout.write("No stale pending payments found.")
            return

        counts = {
            "successful": 0,
            "failed": 0,
            "pending": 0,
            "skipped": 0,
        }
        errors = 0

        for candidate in payments:
            verification = service.verify_payment(candidate.payment_reference)
            if not verification.get("success"):
                errors += 1
                self.stderr.write(
                    f"{candidate.payment_reference}: Paystack verification failed: "
                    f"{verification.get('error', 'unknown error')}"
                )
                continue

            if (
                verification.get("reference") != candidate.payment_reference
                or verification.get("currency") != "NGN"
                or verification.get("amount") != candidate.amount
            ):
                errors += 1
                self.stderr.write(
                    f"{candidate.payment_reference}: verification reference, amount, "
                    "or currency did not match; payment left pending."
                )
                continue

            status = verification.get("status")
            if status == "SUCCESSFUL" and verification.get("verified"):
                outcome = "successful"
            elif status == "FAILED":
                outcome = "failed"
            elif status == "PENDING":
                outcome = "pending"
            else:
                errors += 1
                self.stderr.write(
                    f"{candidate.payment_reference}: Paystack returned an "
                    f"unrecognized status ({status!r}); payment left pending."
                )
                continue

            if options["dry_run"]:
                counts[outcome] += 1
                self.stdout.write(
                    f"{candidate.payment_reference}: would be marked {outcome}."
                )
                continue

            with transaction.atomic():
                payment = (
                    Payment.objects.select_for_update()
                    .select_related("booking")
                    .filter(pk=candidate.pk)
                    .first()
                )
                if payment is None or payment.payment_status != "PENDING":
                    counts["skipped"] += 1
                    continue

                gateway_response = verification.get("gateway_response") or {}
                if outcome == "successful":
                    payment.mark_successful(gateway_response)
                    payment.booking.confirm_after_payment()
                elif outcome == "failed":
                    payment.mark_failed(gateway_response)
                else:
                    payment.gateway_response = gateway_response
                    payment.save(update_fields=("gateway_response", "updated_at"))
                counts[outcome] += 1
                self.stdout.write(
                    f"{payment.payment_reference}: marked {outcome}."
                    if outcome != "pending"
                    else f"{payment.payment_reference}: still pending; will be checked again later."
                )

        self.stdout.write(
            "Reconciliation summary: "
            f"successful={counts['successful']}, failed={counts['failed']}, "
            f"still_pending={counts['pending']}, skipped={counts['skipped']}, "
            f"errors={errors}."
        )
        if errors:
            raise CommandError(
                f"{errors} payment(s) could not be safely reconciled; see errors above."
            )
