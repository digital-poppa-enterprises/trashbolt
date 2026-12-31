from django.contrib import messages
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from accounts.decorators import customer_login_required
from accounts.forms import ProfileUpdateForm
from accounts.models import UserProfile

from .forms import SavedAddressForm
from .models import SavedAddress


def _get_user_profile(user):
    profile, _ = UserProfile.objects.get_or_create(
        user=user,
        defaults={"phone_number": ""},
    )
    return profile


@customer_login_required
def profile(request):
    user_profile = _get_user_profile(request.user)

    profile_form = ProfileUpdateForm(
        initial={"full_name": request.user.full_name, "phone_number": user_profile.phone_number}
    )
    address_form = SavedAddressForm()

    if request.method == "POST" and request.POST.get("action") == "profile":
        profile_form = ProfileUpdateForm(request.POST)
        if profile_form.is_valid():
            request.user.full_name = profile_form.cleaned_data["full_name"]
            request.user.save(update_fields=["full_name", "updated_at"])
            user_profile.phone_number = profile_form.cleaned_data["phone_number"]
            user_profile.save(update_fields=["phone_number"])
            messages.success(request, "Your personal information has been updated.")
            return redirect("mytrashbolt:profile")
        messages.error(request, "Please correct the highlighted profile details.")

    return _render_profile(request, profile_form, address_form, user_profile)


def _render_profile(request, profile_form, address_form, user_profile=None):
    if user_profile is None:
        user_profile = _get_user_profile(request.user)
    return render(
        request,
        "mytrashbolt/profile.html",
        {
            "profile_form": profile_form,
            "address_form": address_form,
            "saved_addresses": SavedAddress.objects.filter(user=request.user),
            "profile_phone": user_profile.phone_number,
        },
    )


@customer_login_required
@require_POST
def add_address(request):
    form = SavedAddressForm(request.POST)
    if form.is_valid():
        address = form.save(commit=False)
        address.user = request.user
        address.save()
        messages.success(request, "Saved address added.")
        return redirect("mytrashbolt:profile")
    messages.error(request, "Please correct the highlighted address details.")
    user_profile = _get_user_profile(request.user)
    profile_form = ProfileUpdateForm(
        initial={"full_name": request.user.full_name, "phone_number": user_profile.phone_number}
    )
    return _render_profile(request, profile_form, form, user_profile)


@customer_login_required
@require_POST
def edit_address(request, pk):
    address = get_object_or_404(SavedAddress, pk=pk, user=request.user)
    form = SavedAddressForm(request.POST, instance=address)
    if form.is_valid():
        form.save()
        messages.success(request, "Saved address updated.")
        return redirect("mytrashbolt:profile")
    messages.error(request, "Please correct the highlighted address details.")
    user_profile = _get_user_profile(request.user)
    profile_form = ProfileUpdateForm(
        initial={"full_name": request.user.full_name, "phone_number": user_profile.phone_number}
    )
    return _render_profile(request, profile_form, form, user_profile)


@customer_login_required
@require_POST
def delete_address(request, pk):
    address = get_object_or_404(SavedAddress, pk=pk, user=request.user)
    address.delete()
    messages.success(request, "Saved address removed.")
    return redirect("mytrashbolt:profile")
