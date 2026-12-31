import re

from django import forms
from django.core.exceptions import ValidationError

from .models import User


class SignUpForm(forms.Form):
    full_name = forms.CharField(min_length=2, max_length=255, strip=True)
    email = forms.EmailField()
    phone = forms.CharField(max_length=32, strip=True)

    def clean_email(self):
        email = self.cleaned_data["email"].strip().lower()
        if User.objects.filter(email__iexact=email).exists():
            raise ValidationError("An account with this email already exists.")
        return email

    def clean_phone(self):
        digits = re.sub(r"\D", "", self.cleaned_data["phone"])
        if len(digits) == 11 and digits.startswith("0"):
            digits = digits[1:]
        if len(digits) != 10:
            raise ValidationError("Enter a valid 10-digit Nigerian phone number.")
        return f"+234{digits}"


class ProfileUpdateForm(forms.Form):
    full_name = forms.CharField(min_length=2, max_length=255, strip=True)
    phone_number = forms.CharField(max_length=32, strip=True, label="Phone Number")

    def clean_phone_number(self):
        digits = re.sub(r"\D", "", self.cleaned_data["phone_number"])
        if len(digits) == 11 and digits.startswith("0"):
            digits = digits[1:]
        if len(digits) != 10:
            raise ValidationError("Enter a valid 10-digit Nigerian phone number.")
        return f"+234{digits}"


class SignInForm(forms.Form):
    email = forms.EmailField()

    def clean_email(self):
        return self.cleaned_data["email"].strip().lower()


class OTPVerificationForm(forms.Form):
    digit_1 = forms.RegexField(r"^[0-9]$", max_length=1)
    digit_2 = forms.RegexField(r"^[0-9]$", max_length=1)
    digit_3 = forms.RegexField(r"^[0-9]$", max_length=1)
    digit_4 = forms.RegexField(r"^[0-9]$", max_length=1)
    digit_5 = forms.RegexField(r"^[0-9]$", max_length=1)
    digit_6 = forms.RegexField(r"^[0-9]$", max_length=1)

    def clean(self):
        cleaned_data = super().clean()
        digits = [cleaned_data.get(f"digit_{index}") for index in range(1, 7)]
        if all(digits):
            cleaned_data["code"] = "".join(digits)
        return cleaned_data
