from datetime import timedelta

from django import forms
from django.utils import timezone

from services.models import Service

from .models import (
    Booking,
    CollectionVisit,
    ScheduledPickupSchedule,
    UnavailableScheduledPickupDate,
)


INPUT_CLASSES = (
    "w-full min-h-[48px] px-gutter-md rounded-md bg-background text-on-surface "
    "border border-outline font-body text-body-md focus:border-primary "
    "focus:ring-2 focus:ring-primary/20 focus:outline-none"
)


class BookingForm(forms.ModelForm):
    from mytrashbolt.models import SavedAddress

    saved_address = forms.ModelChoiceField(
        queryset=SavedAddress.objects.none(),
        required=False,
        label="Use a saved address",
        empty_label="Choose a saved address",
        widget=forms.Select(attrs={"class": INPUT_CLASSES, "id": "id_saved_address"}),
    )

    class Meta:
        model = Booking
        fields = (
            "service",
            "collection_route",
            "saved_address",
            "collection_address",
            "instructions",
        )
        widgets = {
            "service": forms.Select(attrs={"class": INPUT_CLASSES}),
            "collection_route": forms.Select(attrs={"class": INPUT_CLASSES}),
            "collection_address": forms.TextInput(
                attrs={
                    "class": INPUT_CLASSES,
                    "autocomplete": "street-address",
                    "placeholder": "House number, street, area, and city",
                }
            ),
            "instructions": forms.Textarea(
                attrs={
                    "class": (
                        "w-full p-gutter-md rounded-md bg-background text-on-surface "
                        "border border-outline font-body text-body-md focus:border-primary "
                        "focus:ring-2 focus:ring-primary/20 focus:outline-none resize-y"
                    ),
                    "rows": 3,
                    "placeholder": "Optional instructions for the collection team",
                }
            ),
        }
        labels = {
            "service": "Collection service",
            "collection_route": "Collection route",
            "collection_address": "Collection address",
            "instructions": "Collection instructions (optional)",
        }

    def __init__(self, *args, **kwargs):
        user = kwargs.pop("user", None)
        super().__init__(*args, **kwargs)
        self.fields["service"].queryset = Service.objects.filter(
            is_active=True
        ).order_by("display_order", "name")
        self.fields["collection_route"].choices = [
            ("", "Choose a collection route"),
            *Booking.Route.choices,
        ]
        self.fields["collection_route"].required = True
        schedule = ScheduledPickupSchedule.get_current()
        self.available_weekdays = schedule.available_weekday_numbers
        today = timezone.localdate()
        earliest_scheduled_date = today + timedelta(days=2)
        date_widget_attrs = {
            "class": INPUT_CLASSES,
            "type": "date",
            "min": earliest_scheduled_date.isoformat(),
            "max": (today + timedelta(days=30)).isoformat(),
        }
        self.fields["scheduled_pickup_count"] = forms.ChoiceField(
            choices=(
                ("", "Choose pickup frequency"),
                ("1", "Once in the next 30 days"),
                ("2", "Twice in the next 30 days"),
                ("3", "Three times in the next 30 days"),
            ),
            required=False,
            label="Pickups in the next 30 days",
            widget=forms.Select(attrs={"class": INPUT_CLASSES}),
        )
        for visit_number in range(1, Booking.SCHEDULED_PICKUP_MAX_COUNT + 1):
            self.fields[f"scheduled_date_{visit_number}"] = forms.DateField(
                required=False,
                label=f"Pickup {visit_number} date",
                widget=forms.DateInput(attrs=date_widget_attrs.copy()),
            )
            self.fields[f"scheduled_slot_{visit_number}"] = forms.ChoiceField(
                choices=(
                    ("", "Choose a time"),
                    *CollectionVisit.TimeSlot.choices,
                ),
                required=False,
                label=f"Pickup {visit_number} window",
                widget=forms.Select(attrs={"class": INPUT_CLASSES}),
            )
        for visit_number in range(1, Booking.MONTHLY_VISIT_COUNT + 1):
            self.fields[f"monthly_slot_{visit_number}"] = forms.ChoiceField(
                choices=(
                    ("", "Choose a time"),
                    *CollectionVisit.TimeSlot.choices,
                ),
                required=False,
                label=f"Pickup {visit_number}",
                widget=forms.Select(attrs={"class": INPUT_CLASSES}),
            )
        if user is not None:
            self.fields["saved_address"].queryset = self.saved_address_queryset(user)

    @staticmethod
    def saved_address_queryset(user):
        from mytrashbolt.models import SavedAddress
        return SavedAddress.objects.filter(user=user).order_by("created_at")

    def clean(self):
        cleaned_data = super().clean()
        saved_address = cleaned_data.get("saved_address")
        if saved_address:
            cleaned_data["collection_address"] = saved_address.display_address
            self.cleaned_data["collection_address"] = saved_address.display_address
        service = cleaned_data.get("service")
        if service and service.code == Service.Code.SCHEDULED:
            selected_route = cleaned_data.get("collection_route")
            route_weekday = Booking.SCHEDULED_ROUTE_WEEKDAYS.get(selected_route)
            pickup_count_value = cleaned_data.get("scheduled_pickup_count")
            if not pickup_count_value:
                self.add_error(
                    "scheduled_pickup_count",
                    "Choose 1, 2, or 3 pickups.",
                )
                pickup_count = 0
            else:
                pickup_count = int(pickup_count_value)

            today = timezone.localdate()
            earliest_available_date = today + timedelta(days=2)
            last_available_date = today + timedelta(days=30)
            selected_dates = set()
            selected_dates_by_field = {}
            for visit_number in range(
                1,
                Booking.SCHEDULED_PICKUP_MAX_COUNT + 1,
            ):
                date_field = f"scheduled_date_{visit_number}"
                slot_field = f"scheduled_slot_{visit_number}"
                collection_date = cleaned_data.get(date_field)
                time_slot = cleaned_data.get(slot_field)

                if visit_number <= pickup_count:
                    if not collection_date:
                        self.add_error(date_field, "Choose a pickup date.")
                    else:
                        if (
                            collection_date < earliest_available_date
                            or collection_date > last_available_date
                        ):
                            self.add_error(
                                date_field,
                                "Choose a date at least two days ahead and within the next 30 days.",
                            )
                        if route_weekday is None:
                            availability_error = "Choose a collection route for this pickup."
                            self.add_error(date_field, availability_error)
                        elif route_weekday not in self.available_weekdays:
                            self.add_error(
                                date_field,
                                "Scheduled pickups for this route are currently unavailable.",
                            )
                        elif collection_date.weekday() != route_weekday:
                            route_name = dict(Booking.Route.choices)[selected_route]
                            weekday_name = ScheduledPickupSchedule.WEEKDAY_FIELDS[
                                route_weekday
                            ][0]
                            availability_error = (
                                f"Scheduled pickups for {route_name} are only available "
                                f"on {weekday_name}."
                            )
                            self.add_error(date_field, availability_error)
                        if collection_date in selected_dates:
                            self.add_error(date_field, "Choose a different pickup date.")
                        selected_dates.add(collection_date)
                        selected_dates_by_field[date_field] = collection_date
                    if not time_slot:
                        self.add_error(slot_field, "Choose Morning or Evening.")
                else:
                    cleaned_data[date_field] = None
                    cleaned_data[slot_field] = ""

            unavailable_dates = dict(
                UnavailableScheduledPickupDate.objects.filter(
                    date__in=selected_dates,
                ).values_list("date", "reason")
            )
            for date_field, collection_date in selected_dates_by_field.items():
                reason = unavailable_dates.get(collection_date)
                if collection_date in unavailable_dates:
                    message = "Scheduled pickups are unavailable on this date."
                    if reason:
                        message = f"{message} {reason}"
                    self.add_error(date_field, message)
        elif service and service.code == Service.Code.MONTHLY:
            for visit_number in range(1, Booking.MONTHLY_VISIT_COUNT + 1):
                field_name = f"monthly_slot_{visit_number}"
                if not cleaned_data.get(field_name):
                    self.add_error(field_name, "Choose Morning or Evening.")

        return cleaned_data
