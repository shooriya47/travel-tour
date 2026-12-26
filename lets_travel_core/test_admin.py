from django.contrib import admin
from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from .models import (
    Country, CountryContentSource, CountryFlagAsset, CustomTripEnquiry,
    DestinationContentSource, DestinationHighlight, DestinationImage,
    TourPackageContentSource, TourPackageImage, TourPackageItineraryDay,
    VisaCountryContentSource,
    AviationConsultancyEnquiry, B2BEnquiry, CustomerReview, Destination,
    ESimEnquiry, FlightEnquiry, HotelEnquiry, TourPackage, TravelEnquiry,
    TravelInsuranceEnquiry, UmrahDeparture, UmrahEnquiry, VisaCountry, VisaEnquiry,
)


EXPECTED_MODELS = (
    Country, CountryContentSource, CountryFlagAsset, CustomTripEnquiry,
    DestinationContentSource, DestinationHighlight, DestinationImage,
    TourPackageContentSource, TourPackageImage, TourPackageItineraryDay,
    VisaCountryContentSource,
    Destination, TourPackage, VisaCountry, UmrahDeparture, CustomerReview,
    TravelEnquiry, FlightEnquiry, VisaEnquiry, HotelEnquiry, ESimEnquiry,
    UmrahEnquiry, TravelInsuranceEnquiry, B2BEnquiry, AviationConsultancyEnquiry,
)


class AdminRegressionTests(TestCase):
    def test_all_expected_models_are_registered(self):
        for model in EXPECTED_MODELS:
            with self.subTest(model=model.__name__):
                self.assertIn(model, admin.site._registry)

    def test_admin_requires_login_and_authenticated_index_loads(self):
        response = self.client.get(reverse("admin:index"), HTTP_HOST="localhost")
        self.assertEqual(response.status_code, 302)
        self.assertIn(reverse("admin:login"), response["Location"])
        user = get_user_model().objects.create_superuser("admin-test", "admin@example.test", "Test-only-Strong-Pass-123!")
        self.client.force_login(user)
        self.assertEqual(self.client.get(reverse("admin:index"), HTTP_HOST="localhost").status_code, 200)

    def test_all_registered_model_pages_load_and_admin_fields_are_valid(self):
        user = get_user_model().objects.create_superuser("admin-pages", "admin-pages@example.test", "Test-only-Strong-Pass-123!")
        self.client.force_login(user)
        for model in EXPECTED_MODELS:
            with self.subTest(model=model.__name__):
                model_admin = admin.site._registry[model]
                url = reverse(f"admin:{model._meta.app_label}_{model._meta.model_name}_changelist")
                self.assertEqual(self.client.get(url, HTTP_HOST="localhost").status_code, 200)
                for field_name in model_admin.list_display:
                    if isinstance(field_name, str) and "__" not in field_name:
                        self.assertTrue(hasattr(model_admin, field_name) or any(f.name == field_name for f in model._meta.fields))
                if hasattr(model_admin, "status") and model in (TravelEnquiry, FlightEnquiry, VisaEnquiry, HotelEnquiry, ESimEnquiry, UmrahEnquiry, TravelInsuranceEnquiry, B2BEnquiry, AviationConsultancyEnquiry):
                    self.assertIn("status", str(model_admin.fieldsets))
                    self.assertIn("staff_notes", str(model_admin.fieldsets))
