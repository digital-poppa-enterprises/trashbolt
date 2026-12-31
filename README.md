# Trashbolt

A web application built with Django.

## Local setup

1. Create and activate a Python virtual environment.
2. Install dependencies:

   ```powershell
   python -m pip install -r requirements.txt
   ```

3. Set the required `SECRET_KEY` environment variable. Optional integrations may require additional environment variables.
4. Initialize the local database and start the development server:

   ```powershell
   python manage.py migrate
   python manage.py runserver
   ```

## Tests

Run the test suite with:

```powershell
python manage.py test
```

## Pending Paystack payments

To reconcile pending payments that have not been updated in at least 24 hours,
run:

```powershell
python manage.py reconcile_pending_payments --dry-run
python manage.py reconcile_pending_payments
```

The command verifies each reference with Paystack before updating local records.
Confirmed successes are applied to the booking, and confirmed failures are marked
failed. Transactions that Paystack still reports as pending remain pending and are
checked again after another 24 hours. Verification errors or amount/reference
mismatches are reported and left unchanged. Run the command periodically with a
valid `PAYSTACK_SECRET_KEY` configured.
