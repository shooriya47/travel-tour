from datetime import date

from django import forms
from django.test import TestCase

from .forms import (
    AviationConsultancyEnquiryForm, B2BEnquiryForm, ESimEnquiryForm,
    FlightEnquiryForm, HotelEnquiryForm, TravelEnquiryForm,
    TravelInsuranceEnquiryForm, UmrahEnquiryForm, VisaEnquiryForm,
)
from .models import UmrahDeparture


FORM_CASES = (
    (TravelEnquiryForm, {"full_name": "Test Traveller", "phone": "+92 300 1234567", "service": "holidays", "destination": "Test destination"}),
    (FlightEnquiryForm, {"full_name": "Test Traveller", "phone": "+92 300 1234567", "trip_type": "one_way", "origin": "Karachi", "destination": "Dubai", "departure_date": "2030-05-01"}),
    (VisaEnquiryForm, {"full_name": "Test Traveller", "phone": "+92 300 1234567", "nationality": "Pakistani", "destination_country": "Test country"}),
    (HotelEnquiryForm, {"full_name": "Test Traveller", "phone": "+92 300 1234567", "destination": "Test city", "check_in_date": "2030-05-01", "check_out_date": "2030-05-05"}),
    (ESimEnquiryForm, {"full_name": "Test Traveller", "phone": "+92 300 1234567", "destination_country": "Test country", "travel_start_date": "2030-05-01", "travel_end_date": "2030-05-05"}),
    (UmrahEnquiryForm, {"full_name": "Test Traveller", "phone": "+92 300 1234567"}),
    (TravelInsuranceEnquiryForm, {"full_name": "Test Traveller", "phone": "+92 300 1234567", "destination_country": "Test country", "departure_date": "2030-05-01"}),
    (B2BEnquiryForm, {"company_name": "Test Company", "contact_person": "Test Contact", "email": "contact@example.test", "phone": "+92 300 1234567", "services_required": "Test service request"}),
    (AviationConsultancyEnquiryForm, {"company_name": "Test Company", "contact_person": "Test Contact", "email": "contact@example.test", "phone": "+92 300 1234567", "country": "Test country", "consultancy_area": "airline_startup", "project_details": "Test project details"}),
)


def valid_data(form_class, overrides=None):
    data = {}
    for name, field in form_class().fields.items():
        if not field.required or isinstance(field, (forms.ModelChoiceField, forms.ModelMultipleChoiceField)):
            continue
        if isinstance(field, forms.EmailField):
            data[name] = "traveller@example.test"
        elif isinstance(field, forms.DateField):
            data[name] = "2030-05-01"
        elif isinstance(field, (forms.IntegerField, forms.DecimalField, forms.FloatField)):
            data[name] = "1"
        elif isinstance(field, forms.ChoiceField):
            data[name] = next(value for value, _ in field.choices if value not in ("", None))
        else:
            data[name] = "Test value"
    data.update(dict(FORM_CASES)[form_class] if form_class in dict(FORM_CASES) else {})
    data.setdefault("privacy_acknowledged", True)
    if overrides:
        data.update(overrides)
    return data


class EnquiryFormTests(TestCase):
    def test_all_nine_forms_accept_valid_data_and_save_in_test_database(self):
        for form_class, _ in FORM_CASES:
            with self.subTest(form=form_class.__name__):
                form = form_class(data=valid_data(form_class))
                self.assertTrue(form.is_valid(), form.errors)
                instance = form.save()
                self.assertIsNotNone(instance.pk)

    def test_all_nine_forms_reject_missing_required_fields(self):
        for form_class, _ in FORM_CASES:
            with self.subTest(form=form_class.__name__):
                form = form_class(data={})
                self.assertFalse(form.is_valid())
                self.assertTrue(form.errors)

    def test_phone_validation_for_all_forms(self):
        for form_class, required_data in FORM_CASES:
            with self.subTest(form=form_class.__name__):
                data = valid_data(form_class)
                data["phone"] = "not a phone"
                form = form_class(data=data)
                self.assertFalse(form.is_valid())
                self.assertIn("phone", form.errors)

    def test_honeypot_fields_reject_nonempty_values(self):
        for form_class, _ in FORM_CASES:
            with self.subTest(form=form_class.__name__):
                field_name = "website_check" if "website_check" in form_class().fields else "website"
                form = form_class(data=valid_data(form_class, {field_name: "bot-filled"}))
                self.assertFalse(form.is_valid())
                self.assertIn(field_name, form.errors)

    def test_date_order_validators(self):
        cases = [
            (FlightEnquiryForm, {"trip_type": "return", "departure_date": "2030-05-10", "return_date": "2030-05-09"}, "return_date"),
            (HotelEnquiryForm, {"check_in_date": "2030-05-10", "check_out_date": "2030-05-10"}, "check_out_date"),
            (ESimEnquiryForm, {"travel_start_date": "2030-05-10", "travel_end_date": "2030-05-09"}, "travel_end_date"),
            (TravelInsuranceEnquiryForm, {"departure_date": "2030-05-10", "return_date": "2030-05-10"}, "return_date"),
        ]
        for form_class, values, error_field in cases:
            with self.subTest(form=form_class.__name__):
                form = form_class(data=valid_data(form_class, values))
                self.assertFalse(form.is_valid())
                self.assertIn(error_field, form.errors)

    def test_flight_return_and_multicity_require_their_details(self):
        for trip_type, field in (("return", "return_date"), ("multi_city", "multi_city_routes")):
            form = FlightEnquiryForm(data=valid_data(FlightEnquiryForm, {"trip_type": trip_type, "return_date": "", "multi_city_routes": ""}))
            self.assertFalse(form.is_valid())
            self.assertIn(field, form.errors)

    def test_umrah_departure_queryset_excludes_inactive_departures(self):
        departure = UmrahDeparture.objects.create(departure_date=date(2030, 5, 1), is_active=False)
        form = UmrahEnquiryForm(data=valid_data(UmrahEnquiryForm, {"umrah_departure": departure.pk}))
        self.assertFalse(form.is_valid())
        self.assertIn("umrah_departure", form.errors)
