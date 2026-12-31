from django import forms

from .models import SavedAddress


class SavedAddressForm(forms.ModelForm):
    class Meta:
        model = SavedAddress
        fields = ("label", "street", "area")
        labels = {
            "label": "Address Label (Optional)",
            "street": "Full Address",
            "area": "Area or Neighbourhood",
        }
        widgets = {
            "label": forms.TextInput(attrs={"placeholder": "e.g. Home, Office"}),
            "street": forms.TextInput(attrs={"placeholder": "House number and street name"}),
            "area": forms.TextInput(attrs={"placeholder": "e.g. Ikenegbu, New Owerri"}),
        }

    def clean_street(self):
        street = self.cleaned_data["street"].strip()
        if not street:
            raise forms.ValidationError("Please enter the house number and street name.")
        return street

    def clean_area(self):
        area = self.cleaned_data["area"].strip()
        if not area:
            raise forms.ValidationError("Please enter the neighbourhood or area.")
        return area
