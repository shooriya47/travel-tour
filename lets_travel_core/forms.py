
import re

from django import forms
from django.core.exceptions import ValidationError
from django.utils import timezone

from .models import (
    CONSENT_VERSION_CURRENT,
    CustomTripEnquiry,
    Destination,
    TravelEnquiry,
    FlightEnquiry,
    VisaEnquiry,
    HotelEnquiry,
    ESimEnquiry,
    UmrahEnquiry,
    UmrahDeparture,
    TravelInsuranceEnquiry,
    B2BEnquiry,
    AviationConsultancyEnquiry,
)


class EnquiryConsentFormMixin(forms.ModelForm):
    """Shared privacy acknowledgement (required) and optional marketing consent."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Positive integer model fields force min="0" over the widget's own value,
        # so put back the minimum each form declares (e.g. at least 1 traveller).
        for name, widget in (getattr(self._meta, "widgets", None) or {}).items():
            minimum = getattr(widget, "attrs", {}).get("min")
            if minimum is not None and name in self.fields:
                self.fields[name].widget.attrs["min"] = minimum

        # Every date on an enquiry is a future travel or start date.
        # Set per request so the earliest selectable date is always today.
        today = timezone.localdate().isoformat()
        for field in self.fields.values():
            if isinstance(field, forms.DateField):
                field.widget.attrs["min"] = today

    def clean(self):
        cleaned_data = super().clean()
        today = timezone.localdate()
        for name, field in self.fields.items():
            if isinstance(field, forms.DateField) and name not in self.errors:
                value = cleaned_data.get(name)
                if value and value < today:
                    label = field.label or name.replace("_", " ").capitalize()
                    self.add_error(name, f"{label} cannot be in the past.")
        return cleaned_data

    privacy_acknowledged = forms.BooleanField(
        required=True,
        label="I acknowledge the Privacy Policy and understand my details will be used to review and respond to this enquiry.",
        error_messages={
            "required": "Please acknowledge our Privacy Policy before submitting your enquiry."
        },
    )
    marketing_consent = forms.BooleanField(
        required=False,
        label="Optional: send me future package updates and travel offers.",
    )

    def save(self, commit=True):
        instance = super().save(commit=False)
        instance.privacy_acknowledged = bool(self.cleaned_data.get("privacy_acknowledged"))
        instance.marketing_consent = bool(self.cleaned_data.get("marketing_consent"))
        instance.consent_version = CONSENT_VERSION_CURRENT
        if commit:
            instance.save()
            self.save_m2m()
        return instance


class TravelEnquiryForm(EnquiryConsentFormMixin):

    website = forms.CharField(
        required=False,
        widget=forms.HiddenInput(attrs={"autocomplete": "off"})
    )

    class Meta:
        model = TravelEnquiry
        fields = [
            "full_name",
            "email",
            "phone",
            "service",
            "destination",
            "departure_date",
            "number_of_travellers",
            "message",
        ]

        widgets = {
            "full_name": forms.TextInput(attrs={
                "placeholder": "Your full name",
                "autocomplete": "name",
                "maxlength": 120,
            }),
            "email": forms.EmailInput(attrs={
                "placeholder": "Your email address",
                "autocomplete": "email",
            }),
            "phone": forms.TextInput(attrs={
                "placeholder": "+92 3XX XXXXXXX",
                "autocomplete": "tel",
                "maxlength": 30,
            }),
            "service": forms.Select(),
            "destination": forms.TextInput(attrs={
                "placeholder": "Where would you like to travel?",
                "maxlength": 150,
            }),
            "departure_date": forms.DateInput(attrs={
                "type": "date",
            }),
            "number_of_travellers": forms.NumberInput(attrs={
                "min": 1,
                "max": 99,
            }),
            "message": forms.Textarea(attrs={
                "placeholder": "Tell us about your travel requirements...",
                "rows": 4,
                "maxlength": 2000,
            }),
        }

    def clean_number_of_travellers(self):
        travellers = self.cleaned_data["number_of_travellers"]
        if travellers < 1:
            raise ValidationError("Please include at least 1 traveller.")
        return travellers

    def clean_phone(self):
        phone = self.cleaned_data["phone"].strip()
        digits = re.sub(r"\D", "", phone)

        if not re.fullmatch(r"[0-9+\-\s()]{7,30}", phone) or not (7 <= len(digits) <= 15):
            raise ValidationError("Please enter a valid phone number.")

        return phone

    def clean_website(self):
        website = self.cleaned_data.get("website", "")

        if website:
            raise ValidationError("Unable to submit this enquiry.")

        return website


class FlightEnquiryForm(EnquiryConsentFormMixin):

    website = forms.CharField(
        required=False,
        widget=forms.HiddenInput(attrs={"autocomplete": "off"})
    )

    class Meta:
        model = FlightEnquiry
        fields = [
            "full_name",
            "email",
            "phone",
            "trip_type",
            "origin",
            "destination",
            "departure_date",
            "return_date",
            "number_of_adults",
            "number_of_children",
            "number_of_infants",
            "cabin_class",
            "multi_city_routes",
            "message",
        ]

        widgets = {
            "full_name": forms.TextInput(attrs={
                "placeholder": "Your full name",
                "autocomplete": "name",
                "maxlength": 120,
            }),
            "email": forms.EmailInput(attrs={
                "placeholder": "Your email address",
                "autocomplete": "email",
            }),
            "phone": forms.TextInput(attrs={
                "placeholder": "+92 3XX XXXXXXX",
                "autocomplete": "tel",
                "maxlength": 30,
            }),
            "trip_type": forms.Select(),
            "origin": forms.TextInput(attrs={
                "placeholder": "Departure city or airport",
                "maxlength": 150,
            }),
            "destination": forms.TextInput(attrs={
                "placeholder": "Arrival city or airport",
                "maxlength": 150,
            }),
            "departure_date": forms.DateInput(attrs={
                "type": "date",
            }),
            "return_date": forms.DateInput(attrs={
                "type": "date",
            }),
            "number_of_adults": forms.NumberInput(attrs={
                "min": 1,
                "max": 99,
            }),
            "number_of_children": forms.NumberInput(attrs={
                "min": 0,
                "max": 99,
            }),
            "number_of_infants": forms.NumberInput(attrs={
                "min": 0,
                "max": 99,
            }),
            "cabin_class": forms.Select(),
            "multi_city_routes": forms.Textarea(attrs={
                "placeholder": "Enter each additional route, one per line.",
                "rows": 4,
            }),
            "message": forms.Textarea(attrs={
                "placeholder": "Any additional flight requirements?",
                "rows": 4,
                "maxlength": 2000,
            }),
        }

    def clean_phone(self):
        phone = self.cleaned_data["phone"].strip()
        digits = re.sub(r"\D", "", phone)

        if not re.fullmatch(r"[0-9+\-\s()]{7,30}", phone) or not (7 <= len(digits) <= 15):
            raise ValidationError("Please enter a valid phone number.")

        return phone

    def clean_website(self):
        website = self.cleaned_data.get("website", "")

        if website:
            raise ValidationError("Unable to submit this enquiry.")

        return website

    def clean(self):
        cleaned_data = super().clean()

        trip_type = cleaned_data.get("trip_type")
        departure_date = cleaned_data.get("departure_date")
        return_date = cleaned_data.get("return_date")
        multi_city_routes = cleaned_data.get("multi_city_routes")

        if trip_type == FlightEnquiry.TripType.RETURN:

            if not return_date and "return_date" not in self.errors:
                self.add_error(
                    "return_date",
                    "Please select your return date."
                )

            elif departure_date and return_date and return_date < departure_date:
                self.add_error(
                    "return_date",
                    "Return date cannot be before departure date."
                )

        if trip_type == FlightEnquiry.TripType.MULTI_CITY:

            if not multi_city_routes or not multi_city_routes.strip():
                self.add_error(
                    "multi_city_routes",
                    "Please provide your additional city routes."
                )

        return cleaned_data


class VisaEnquiryForm(EnquiryConsentFormMixin):

    website = forms.CharField(
        required=False,
        widget=forms.HiddenInput(attrs={"autocomplete": "off"})
    )

    class Meta:
        model = VisaEnquiry
        fields = [
            "full_name",
            "email",
            "phone",
            "nationality",
            "destination_country",
            "visa_type",
            "travel_purpose",
            "intended_travel_date",
            "number_of_applicants",
            "message",
        ]

        widgets = {
            "full_name": forms.TextInput(attrs={
                "placeholder": "Your full name",
                "maxlength": 120,
            }),
            "email": forms.EmailInput(attrs={
                "placeholder": "Your email address",
            }),
            "phone": forms.TextInput(attrs={
                "placeholder": "+92 3XX XXXXXXX",
                "maxlength": 30,
            }),
            "nationality": forms.TextInput(attrs={
                "placeholder": "e.g. Pakistani",
                "maxlength": 100,
            }),
            "destination_country": forms.TextInput(attrs={
                "placeholder": "Select or type destination country",
                "maxlength": 100,
                "list": "visa-countries",
            }),
            "visa_type": forms.TextInput(attrs={
                "placeholder": "Select or type visa category",
                "maxlength": 100,
                "list": "visa-types",
            }),
            "travel_purpose": forms.Select(),
            "intended_travel_date": forms.DateInput(attrs={
                "type": "date",
            }),
            "number_of_applicants": forms.NumberInput(attrs={
                "min": 1,
                "max": 99,
            }),
            "message": forms.Textarea(attrs={
                "placeholder": "Additional visa requirements...",
                "rows": 4,
                "maxlength": 2000,
            }),
        }

    def clean_phone(self):
        phone = self.cleaned_data["phone"].strip()
        digits = re.sub(r"\D", "", phone)

        if not re.fullmatch(r"[0-9+\-\s()]{7,30}", phone) or not (7 <= len(digits) <= 15):
            raise ValidationError("Please enter a valid phone number.")

        return phone

    def clean_website(self):
        website = self.cleaned_data.get("website", "")

        if website:
            raise ValidationError("Unable to submit this enquiry.")

        return website


class HotelEnquiryForm(EnquiryConsentFormMixin):

    website = forms.CharField(
        required=False,
        widget=forms.HiddenInput(attrs={"autocomplete": "off"})
    )

    class Meta:
        model = HotelEnquiry

        fields = [
            "full_name",
            "email",
            "phone",
            "destination",
            "hotel_name",
            "check_in_date",
            "check_out_date",
            "number_of_rooms",
            "number_of_adults",
            "number_of_children",
            "room_preference",
            "message",
        ]

        widgets = {
            "full_name": forms.TextInput(attrs={
                "placeholder": "Enter your full name",
                "autocomplete": "name",
                "maxlength": 120,
            }),
            "email": forms.EmailInput(attrs={
                "placeholder": "Enter your email address",
                "autocomplete": "email",
            }),
            "phone": forms.TextInput(attrs={
                "placeholder": "+92 300 1234567",
                "autocomplete": "tel",
                "maxlength": 30,
            }),
            "destination": forms.TextInput(attrs={
                "placeholder": "e.g. Dubai, Bangkok, Istanbul",
                "maxlength": 150,
            }),
            "hotel_name": forms.TextInput(attrs={
                "placeholder": "Preferred hotel (optional)",
                "maxlength": 150,
            }),
            "check_in_date": forms.DateInput(attrs={
                "type": "date",
            }),
            "check_out_date": forms.DateInput(attrs={
                "type": "date",
            }),
            "number_of_rooms": forms.NumberInput(attrs={
                "min": 1,
            }),
            "number_of_adults": forms.NumberInput(attrs={
                "min": 1,
            }),
            "number_of_children": forms.NumberInput(attrs={
                "min": 0,
            }),
            "room_preference": forms.Select(),
            "message": forms.Textarea(attrs={
                "rows": 4,
                "placeholder": "Any special requests or requirements?",
                "maxlength": 2000,
            }),
        }

    def clean_phone(self):
        phone = self.cleaned_data["phone"].strip()
        digits = re.sub(r"\D", "", phone)

        if not re.fullmatch(r"[0-9+\-\s()]{7,30}", phone) or not (7 <= len(digits) <= 15):
            raise ValidationError("Please enter a valid phone number.")

        return phone

    def clean_website(self):
        website = self.cleaned_data.get("website", "")

        if website:
            raise ValidationError("Unable to submit this enquiry.")

        return website

    def clean(self):
        cleaned_data = super().clean()

        check_in = cleaned_data.get("check_in_date")
        check_out = cleaned_data.get("check_out_date")

        if check_in and check_out and check_out <= check_in:
            self.add_error(
                "check_out_date",
                "Check-out date must be after check-in date."
            )

        return cleaned_data


class ESimEnquiryForm(EnquiryConsentFormMixin):

    website = forms.CharField(
        required=False,
        widget=forms.HiddenInput(attrs={"autocomplete": "off"})
    )

    class Meta:
        model = ESimEnquiry

        fields = [
            "full_name",
            "email",
            "phone",
            "destination_country",
            "travel_start_date",
            "travel_end_date",
            "number_of_travellers",
            "data_plan",
            "phone_model",
            "message",
        ]

        widgets = {
            "full_name": forms.TextInput(attrs={
                "placeholder": "Enter your full name",
                "autocomplete": "name",
                "maxlength": 120,
            }),
            "email": forms.EmailInput(attrs={
                "placeholder": "Enter your email address",
                "autocomplete": "email",
            }),
            "phone": forms.TextInput(attrs={
                "placeholder": "+92 300 1234567",
                "autocomplete": "tel",
                "maxlength": 30,
            }),
            "destination_country": forms.TextInput(attrs={
                "placeholder": "e.g. Thailand, UAE, Turkey",
                "maxlength": 100,
            }),
            "travel_start_date": forms.DateInput(attrs={
                "type": "date",
            }),
            "travel_end_date": forms.DateInput(attrs={
                "type": "date",
            }),
            "number_of_travellers": forms.NumberInput(attrs={
                "min": 1,
            }),
            "data_plan": forms.Select(),
            "phone_model": forms.TextInput(attrs={
                "placeholder": "e.g. iPhone 15, Samsung S24",
                "maxlength": 150,
            }),
            "message": forms.Textarea(attrs={
                "rows": 4,
                "placeholder": "Any special requirements?",
                "maxlength": 2000,
            }),
        }

    def clean_phone(self):
        phone = self.cleaned_data["phone"].strip()
        digits = re.sub(r"\D", "", phone)

        if not re.fullmatch(r"[0-9+\-\s()]{7,30}", phone) or not (7 <= len(digits) <= 15):
            raise ValidationError("Please enter a valid phone number.")

        return phone

    def clean_website(self):
        website = self.cleaned_data.get("website", "")

        if website:
            raise ValidationError("Unable to submit this enquiry.")

        return website

    def clean(self):
        cleaned_data = super().clean()

        start_date = cleaned_data.get("travel_start_date")
        end_date = cleaned_data.get("travel_end_date")

        if start_date and end_date and end_date <= start_date:
            self.add_error(
                "travel_end_date",
                "Travel end date must be after the start date."
            )

        return cleaned_data


class UmrahEnquiryForm(EnquiryConsentFormMixin):

    website = forms.CharField(
        required=False,
        widget=forms.HiddenInput(attrs={"autocomplete": "off"})
    )

    umrah_departure = forms.ModelChoiceField(
        queryset=UmrahDeparture.objects.none(),
        required=False,
        empty_label="Select an available upcoming Umrah departure",
        label="Available Umrah Package / Departure"
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Evaluated dynamically on every request so expired departures are never selectable.
        self.fields["umrah_departure"].queryset = UmrahDeparture.objects.filter(
            is_active=True,
            departure_date__gte=timezone.localdate(),
        ).order_by("departure_date")

    def clean_preferred_departure_date(self):
        dep_date = self.cleaned_data.get("preferred_departure_date")
        if dep_date and dep_date < timezone.localdate():
            raise ValidationError("Preferred departure date cannot be in the past.")
        return dep_date

    class Meta:
        model = UmrahEnquiry

        fields = [
            "full_name",
            "email",
            "phone",
            "nationality",
            "umrah_departure",
            "preferred_departure_date",
            "number_of_adults",
            "number_of_children",
            "number_of_infants",
            "room_sharing",
            "makkah_hotel_preference",
            "madinah_hotel_preference",
            "message",
        ]

        widgets = {
            "full_name": forms.TextInput(attrs={
                "placeholder": "Enter your full name",
                "autocomplete": "name",
                "maxlength": 120,
            }),
            "email": forms.EmailInput(attrs={
                "placeholder": "Enter your email address",
                "autocomplete": "email",
            }),
            "phone": forms.TextInput(attrs={
                "placeholder": "+92 300 1234567",
                "autocomplete": "tel",
                "maxlength": 30,
            }),
            "nationality": forms.TextInput(attrs={
                "placeholder": "e.g. Pakistani",
                "maxlength": 100,
            }),
            "preferred_departure_date": forms.DateInput(attrs={
                "type": "date",
            }),
            "number_of_adults": forms.NumberInput(attrs={
                "min": 1,
                "max": 99,
            }),
            "number_of_children": forms.NumberInput(attrs={
                "min": 0,
                "max": 99,
            }),
            "number_of_infants": forms.NumberInput(attrs={
                "min": 0,
                "max": 99,
            }),
            "room_sharing": forms.Select(),
            "makkah_hotel_preference": forms.TextInput(attrs={
                "placeholder": "Preferred hotel in Makkah",
                "maxlength": 200,
            }),
            "madinah_hotel_preference": forms.TextInput(attrs={
                "placeholder": "Preferred hotel in Madinah",
                "maxlength": 200,
            }),
            "message": forms.Textarea(attrs={
                "rows": 4,
                "placeholder": "Any additional Umrah requirements?",
                "maxlength": 2000,
            }),
        }

    def clean_phone(self):
        phone = self.cleaned_data["phone"].strip()
        digits = re.sub(r"\D", "", phone)

        if not re.fullmatch(r"[0-9+\-\s()]{7,30}", phone) or not (7 <= len(digits) <= 15):
            raise ValidationError("Please enter a valid phone number.")

        return phone

    def clean_website(self):
        website = self.cleaned_data.get("website", "")

        if website:
            raise ValidationError("Unable to submit this enquiry.")

        return website


# ==========================================
# TRAVEL INSURANCE ENQUIRY FORM
# ==========================================

class TravelInsuranceEnquiryForm(EnquiryConsentFormMixin):

    website_check = forms.CharField(
        required=False,
        widget=forms.HiddenInput(attrs={"autocomplete": "off"})
    )

    class Meta:
        model = TravelInsuranceEnquiry

        fields = [
            "full_name",
            "email",
            "phone",
            "destination_country",
            "departure_date",
            "return_date",
            "number_of_travellers",
            "coverage_type",
            "travel_purpose",
            "traveller_ages",
            "message",
        ]

        widgets = {
            "full_name": forms.TextInput(attrs={
                "placeholder": "Enter your full name",
                "autocomplete": "name",
                "maxlength": 120,
            }),
            "email": forms.EmailInput(attrs={
                "placeholder": "Enter your email address",
                "autocomplete": "email",
            }),
            "phone": forms.TextInput(attrs={
                "placeholder": "+92 300 1234567",
                "autocomplete": "tel",
                "maxlength": 30,
            }),
            "destination_country": forms.TextInput(attrs={
                "placeholder": "e.g. UAE, Thailand, Turkey",
                "maxlength": 100,
            }),
            "departure_date": forms.DateInput(attrs={
                "type": "date",
            }),
            "return_date": forms.DateInput(attrs={
                "type": "date",
            }),
            "number_of_travellers": forms.NumberInput(attrs={
                "min": 1,
                "max": 99,
            }),
            "coverage_type": forms.Select(),
            "travel_purpose": forms.Select(),
            "traveller_ages": forms.TextInput(attrs={
                "placeholder": "e.g. 25, 32, 8",
                "maxlength": 200,
            }),
            "message": forms.Textarea(attrs={
                "rows": 4,
                "placeholder": "Describe your insurance requirements.",
                "maxlength": 2000,
            }),
        }

    def clean_phone(self):
        phone = self.cleaned_data["phone"].strip()
        digits = re.sub(r"\D", "", phone)

        if not re.fullmatch(r"[0-9+\-\s()]{7,30}", phone) or not (7 <= len(digits) <= 15):
            raise ValidationError("Please enter a valid phone number.")

        return phone

    def clean_website_check(self):
        value = self.cleaned_data.get("website_check", "")

        if value:
            raise ValidationError("Unable to submit this enquiry.")

        return value

    def clean(self):
        cleaned_data = super().clean()

        departure = cleaned_data.get("departure_date")
        return_date = cleaned_data.get("return_date")

        if departure and return_date and return_date <= departure:
            self.add_error(
                "return_date",
                "Return date must be after departure date."
            )

        return cleaned_data


# ==========================================
# B2B SERVICES ENQUIRY FORM
# ==========================================

class B2BEnquiryForm(EnquiryConsentFormMixin):

    website_check = forms.CharField(
        required=False,
        widget=forms.HiddenInput(attrs={"autocomplete": "off"})
    )

    class Meta:
        model = B2BEnquiry

        fields = [
            "company_name",
            "contact_person",
            "designation",
            "email",
            "phone",
            "country",
            "website",
            "business_type",
            "services_required",
            "message",
        ]

        widgets = {
            "company_name": forms.TextInput(attrs={
                "placeholder": "Enter your company name",
                "maxlength": 150,
            }),
            "contact_person": forms.TextInput(attrs={
                "placeholder": "Contact person's full name",
                "maxlength": 120,
            }),
            "designation": forms.TextInput(attrs={
                "placeholder": "e.g. Director, Manager, Owner",
                "maxlength": 120,
            }),
            "email": forms.EmailInput(attrs={
                "placeholder": "Business email address",
                "autocomplete": "email",
            }),
            "phone": forms.TextInput(attrs={
                "placeholder": "+92 300 1234567",
                "autocomplete": "tel",
                "maxlength": 30,
            }),
            "country": forms.TextInput(attrs={
                "placeholder": "Company country",
                "maxlength": 100,
            }),
            "website": forms.URLInput(attrs={
                "placeholder": "https://yourcompany.com",
            }),
            "business_type": forms.Select(),
            "services_required": forms.Textarea(attrs={
                "rows": 4,
                "placeholder": "Describe the B2B services or partnership you need.",
            }),
            "message": forms.Textarea(attrs={
                "rows": 4,
                "placeholder": "Additional business requirements.",
                "maxlength": 2000,
            }),
        }

    def clean_phone(self):
        phone = self.cleaned_data["phone"].strip()
        digits = re.sub(r"\D", "", phone)

        if not re.fullmatch(r"[0-9+\-\s()]{7,30}", phone) or not (7 <= len(digits) <= 15):
            raise ValidationError("Please enter a valid phone number.")

        return phone

    def clean_website_check(self):
        value = self.cleaned_data.get("website_check", "")

        if value:
            raise ValidationError("Unable to submit this enquiry.")

        return value


# ==========================================
# AVIATION CONSULTANCY ENQUIRY FORM
# ==========================================

class AviationConsultancyEnquiryForm(EnquiryConsentFormMixin):

    website_check = forms.CharField(
        required=False,
        widget=forms.HiddenInput(attrs={"autocomplete": "off"})
    )

    class Meta:
        model = AviationConsultancyEnquiry

        fields = [
            "company_name",
            "contact_person",
            "designation",
            "email",
            "phone",
            "country",
            "consultancy_area",
            "project_stage",
            "expected_start_date",
            "project_details",
            "message",
        ]

        widgets = {
            "company_name": forms.TextInput(attrs={
                "placeholder": "Enter your company or organisation",
                "maxlength": 150,
            }),
            "contact_person": forms.TextInput(attrs={
                "placeholder": "Contact person's full name",
                "maxlength": 120,
            }),
            "designation": forms.TextInput(attrs={
                "placeholder": "Your professional designation",
                "maxlength": 120,
            }),
            "email": forms.EmailInput(attrs={
                "placeholder": "Business email address",
                "autocomplete": "email",
            }),
            "phone": forms.TextInput(attrs={
                "placeholder": "+92 300 1234567",
                "autocomplete": "tel",
                "maxlength": 30,
            }),
            "country": forms.TextInput(attrs={
                "placeholder": "Country of operation",
                "maxlength": 100,
            }),
            "consultancy_area": forms.Select(),
            "project_stage": forms.Select(),
            "expected_start_date": forms.DateInput(attrs={
                "type": "date",
            }),
            "project_details": forms.Textarea(attrs={
                "rows": 5,
                "placeholder": "Describe your aviation project and consultancy requirements.",
            }),
            "message": forms.Textarea(attrs={
                "rows": 4,
                "placeholder": "Additional information.",
                "maxlength": 2000,
            }),
        }

    def clean_phone(self):
        phone = self.cleaned_data["phone"].strip()
        digits = re.sub(r"\D", "", phone)

        if not re.fullmatch(r"[0-9+\-\s()]{7,30}", phone) or not (7 <= len(digits) <= 15):
            raise ValidationError("Please enter a valid phone number.")

        return phone

    def clean_website_check(self):
        value = self.cleaned_data.get("website_check", "")

        if value:
            raise ValidationError("Unable to submit this enquiry.")

        return value

class CustomTripEnquiryForm(EnquiryConsentFormMixin):
    website_check = forms.CharField(
        required=False,
        widget=forms.HiddenInput(attrs={"autocomplete": "off"})
    )

    class Meta:
        model = CustomTripEnquiry
        fields = [
            "full_name", "email", "phone", "destinations", "destination_details",
            "travel_start_date", "travel_end_date", "date_flexibility",
            "number_of_adults", "number_of_children", "number_of_infants",
            "number_of_rooms", "room_requirements", "travel_style",
            "budget_amount", "budget_currency", "additional_requests",
        ]
        widgets = {
            "full_name": forms.TextInput(attrs={"placeholder": "Your full name", "autocomplete": "name", "maxlength": 120}),
            "email": forms.EmailInput(attrs={"placeholder": "you@example.com", "autocomplete": "email"}),
            "phone": forms.TextInput(attrs={"placeholder": "+92 3XX XXXXXXX", "autocomplete": "tel", "maxlength": 30}),
            "destinations": forms.CheckboxSelectMultiple(attrs={"aria-describedby": "custom-trip-destinations-help"}),
            "destination_details": forms.TextInput(attrs={"placeholder": "e.g. Multi-city itinerary or unlisted place", "maxlength": 300}),
            "travel_start_date": forms.DateInput(attrs={"type": "date"}),
            "travel_end_date": forms.DateInput(attrs={"type": "date"}),
            "number_of_adults": forms.NumberInput(attrs={"min": 1, "max": 99}),
            "number_of_children": forms.NumberInput(attrs={"min": 0, "max": 99}),
            "number_of_infants": forms.NumberInput(attrs={"min": 0, "max": 99}),
            "number_of_rooms": forms.NumberInput(attrs={"min": 1, "max": 50}),
            "budget_amount": forms.NumberInput(attrs={"min": 0, "step": "0.01", "placeholder": "Optional estimated budget"}),
            "budget_currency": forms.TextInput(attrs={"maxlength": 3, "autocomplete": "off", "placeholder": "PKR"}),
            "room_requirements": forms.TextInput(attrs={"placeholder": "e.g. 1 double room, sea view, adjoining rooms", "maxlength": 300}),
            "additional_requests": forms.Textarea(attrs={"rows": 4, "placeholder": "Share visa needs, flights, preferred hotels, meal preferences, or special occasions."}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["destinations"].queryset = Destination.objects.filter(is_active=True).order_by("region", "country", "name")
        self.fields["destinations"].required = False

    def clean_phone(self):
        phone = self.cleaned_data["phone"].strip()
        digits = re.sub(r"\D", "", phone)
        if not re.fullmatch(r"[0-9+\-\s()]{7,30}", phone) or not (7 <= len(digits) <= 15):
            raise ValidationError("Please enter a valid phone number.")
        return phone

    def clean_budget_currency(self):
        currency = (self.cleaned_data.get("budget_currency") or "").strip().upper()
        if currency and not re.fullmatch(r"[A-Z]{3}", currency):
            raise ValidationError("Enter a three-letter currency code.")
        return currency

    def clean_website_check(self):
        value = self.cleaned_data.get("website_check", "")
        if value:
            raise ValidationError("Unable to submit this enquiry.")
        return value

    def clean(self):
        cleaned_data = super().clean()
        destinations = cleaned_data.get("destinations")
        destination_details = (cleaned_data.get("destination_details") or "").strip()
        if not destinations and not destination_details:
            self.add_error("destination_details", "Choose a destination or describe your preferred trip.")

        start = cleaned_data.get("travel_start_date")
        if start and start < timezone.localdate():
            self.add_error("travel_start_date", "Travel start date cannot be in the past.")
        return cleaned_data

