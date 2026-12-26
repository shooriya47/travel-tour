from datetime import date
from tempfile import TemporaryDirectory

from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import IntegrityError
from django.test import TestCase, override_settings

from .forms import CustomTripEnquiryForm
from .models import (
    Country,
    CountryContentSource,
    CountryFlagAsset,
    CustomTripEnquiry,
    Destination,
    DestinationContentSource,
    DestinationHighlight,
    DestinationImage,
    TourPackage,
    TourPackageContentSource,
    TourPackageImage,
    TourPackageItineraryDay,
)


class Phase13BModelTests(TestCase):
    def setUp(self):
        self.country = Country.objects.create(name="Test Country", slug="test-country")
        self.destination = Destination.objects.create(
            name="Test Place",
            country="Test Country",
            country_record=self.country,
            city="Test City",
            slug="test-place",
        )
        self.package = TourPackage.objects.create(
            title="Test Package",
            slug="test-package",
            destination="Test Place",
            short_description="Test description",
            description="Test package detail",
            destination_page=self.destination,
            price_from=None,
        )

    def test_country_destination_and_package_relationships(self):
        self.package.countries.add(self.country)
        self.assertEqual(self.destination.country_record, self.country)
        self.assertEqual(list(self.country.destinations.all()), [self.destination])
        self.assertEqual(list(self.package.countries.all()), [self.country])
        self.assertEqual(self.package.destination_page, self.destination)
        self.assertIsNone(self.package.price_from)
        self.assertIsNone(self.package.price_basis)
        self.assertIsNone(self.package.price_verified_at)

    def test_highlight_itinerary_and_source_records_allow_optional_notes(self):
        highlight = DestinationHighlight.objects.create(
            destination=self.destination,
            title="Sourced highlight",
            description="A test-only sourced description.",
            source_url="https://example.test/destination",
            reviewed_on=date(2030, 1, 2),
        )
        day = TourPackageItineraryDay.objects.create(
            package=self.package,
            day_number=1,
            title="Arrival",
        )
        destination_source = DestinationContentSource.objects.create(
            destination=self.destination,
            title="Destination source",
            source_url="https://example.test/place",
            reviewed_on=date(2030, 1, 2),
        )
        package_source = TourPackageContentSource.objects.create(
            package=self.package,
            title="Package source",
            source_url="https://example.test/package",
            reviewed_on=date(2030, 1, 2),
        )
        country_source = CountryContentSource.objects.create(
            country=self.country,
            title="Country source",
            source_url="https://example.test/country",
            reviewed_on=date(2030, 1, 2),
        )
        self.assertEqual(highlight.source_name, "")
        self.assertEqual(day.location, "")
        self.assertEqual(day.description, "")
        self.assertEqual(destination_source.publisher, "")
        self.assertEqual(package_source.notes, "")
        self.assertEqual(country_source.publisher, "")

    def test_itinerary_day_number_is_unique_per_package(self):
        TourPackageItineraryDay.objects.create(package=self.package, day_number=1, title="First")
        with self.assertRaises(IntegrityError):
            TourPackageItineraryDay.objects.create(package=self.package, day_number=1, title="Duplicate")

    def test_gallery_and_flag_assets_keep_required_provenance_metadata(self):
        with TemporaryDirectory() as media_dir, override_settings(MEDIA_ROOT=media_dir):
            image_file = lambda name: SimpleUploadedFile(name, b"phase13b-test-fixture", content_type="image/png")
            image_data = {
                "alt_text": "Test-only image fixture",
                "source_url": "https://example.test/fixture",
                "licence_name": "Test fixture only",
                "verified_on": date(2030, 1, 2),
            }
            destination_image = DestinationImage.objects.create(
                destination=self.destination,
                image=image_file("destination.png"),
                **image_data,
            )
            package_image = TourPackageImage.objects.create(
                package=self.package,
                image=image_file("package.png"),
                **image_data,
            )
            flag = CountryFlagAsset.objects.create(
                country=self.country,
                image=image_file("country.png"),
                **image_data,
            )
            self.assertEqual(destination_image.source_url, image_data["source_url"])
            self.assertEqual(package_image.licence_name, image_data["licence_name"])
            self.assertEqual(flag.alt_text, image_data["alt_text"])


class CustomTripEnquiryFormTests(TestCase):
    def setUp(self):
        self.destination = Destination.objects.create(
            name="Test Place",
            country="Test Country",
            city="Test City",
            slug="test-place",
        )

    def valid_data(self, **overrides):
        data = {
            "full_name": "Test Traveller",
            "email": "traveller@example.test",
            "phone": "+92 300 1234567",
            "destinations": [str(self.destination.pk)],
            "destination_details": "",
            "travel_start_date": "2030-05-01",
            "travel_end_date": "2030-05-08",
            "date_flexibility": CustomTripEnquiry.DateFlexibility.FIXED,
            "number_of_adults": "2",
            "number_of_children": "1",
            "number_of_infants": "0",
            "number_of_rooms": "2",
            "room_requirements": "Two rooms",
            "travel_style": CustomTripEnquiry.TravelStyle.FAMILY,
            "budget_amount": "1200.00",
            "budget_currency": "pkr",
            "additional_requests": "Test-only request",
            "privacy_acknowledged": True,
            "marketing_consent": False,
            "website_check": "",
        }
        data.update(overrides)
        return data

    def test_valid_custom_trip_persists_all_steps_and_m2m_destination(self):
        form = CustomTripEnquiryForm(data=self.valid_data())
        self.assertTrue(form.is_valid(), form.errors)
        enquiry = form.save()
        self.assertEqual(enquiry.status, CustomTripEnquiry.Status.NEW)
        self.assertEqual(enquiry.budget_currency, "PKR")
        self.assertEqual(enquiry.number_of_adults, 2)
        self.assertEqual(enquiry.number_of_rooms, 2)
        self.assertEqual(list(enquiry.destinations.all()), [self.destination])
        self.assertEqual(CustomTripEnquiry.objects.count(), 1)

    def test_optional_dates_rooms_budget_email_and_style_can_be_blank(self):
        form = CustomTripEnquiryForm(data=self.valid_data(
            email="",
            destinations=[],
            destination_details="A destination not yet in the catalogue",
            travel_start_date="",
            travel_end_date="",
            date_flexibility=CustomTripEnquiry.DateFlexibility.NOT_SURE,
            number_of_rooms="",
            room_requirements="",
            travel_style="",
            budget_amount="",
            budget_currency="",
            additional_requests="",
        ))
        self.assertTrue(form.is_valid(), form.errors)
        enquiry = form.save()
        self.assertIsNone(enquiry.travel_start_date)
        self.assertIsNone(enquiry.number_of_rooms)
        self.assertIsNone(enquiry.budget_amount)
        self.assertEqual(enquiry.email, "")

    def test_form_rejects_missing_destination_invalid_phone_and_honeypot(self):
        missing = CustomTripEnquiryForm(data=self.valid_data(destinations=[], destination_details=""))
        self.assertFalse(missing.is_valid())
        self.assertIn("destination_details", missing.errors)

        bad_phone = CustomTripEnquiryForm(data=self.valid_data(phone="not a phone"))
        self.assertFalse(bad_phone.is_valid())
        self.assertIn("phone", bad_phone.errors)

        bot = CustomTripEnquiryForm(data=self.valid_data(website_check="filled"))
        self.assertFalse(bot.is_valid())
        self.assertIn("website_check", bot.errors)

    def test_form_rejects_reversed_or_partial_dates_and_incomplete_budget(self):
        reversed_dates = CustomTripEnquiryForm(data=self.valid_data(
            travel_start_date="2030-05-09",
            travel_end_date="2030-05-08",
        ))
        self.assertFalse(reversed_dates.is_valid())
        self.assertIn("travel_end_date", reversed_dates.errors)

        partial_dates = CustomTripEnquiryForm(data=self.valid_data(travel_end_date=""))
        self.assertFalse(partial_dates.is_valid())
        self.assertIn("travel_end_date", partial_dates.errors)

        missing_currency = CustomTripEnquiryForm(data=self.valid_data(budget_currency=""))
        self.assertFalse(missing_currency.is_valid())
        self.assertIn("budget_currency", missing_currency.errors)

    def test_inactive_destinations_are_not_selectable(self):
        self.destination.is_active = False
        self.destination.save(update_fields=["is_active"])
        form = CustomTripEnquiryForm(data=self.valid_data())
        self.assertFalse(form.is_valid())
        self.assertIn("destinations", form.errors)
