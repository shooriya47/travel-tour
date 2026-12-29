from django.contrib import admin
from django.test import TestCase, Client, override_settings
from django.urls import reverse

from .models import (
    AviationConsultancyEnquiry, B2BEnquiry, CustomerReview, Destination,
    ESimEnquiry, FlightEnquiry, HotelEnquiry, TourPackage, TravelEnquiry,
    TravelInsuranceEnquiry, UmrahDeparture, UmrahEnquiry, VisaCountry, VisaEnquiry,
)


class PublicSiteRegressionTests(TestCase):
    def setUp(self):
        self.client = Client(HTTP_HOST="localhost")
        self.destination = Destination.objects.create(
            name="Dubai", country="United Arab Emirates", city="Dubai",
            slug="dubai", region=Destination.Region.INTERNATIONAL,
            short_description="Destination test description",
        )
        self.package = TourPackage.objects.create(
            title="Dubai Explorer", slug="dubai-explorer", destination="Dubai",
            short_description="Package test description", description="Package overview",
            destination_page=self.destination, category=TourPackage.Category.INTERNATIONAL,
        )

    def test_all_public_routes_render(self):
        names = [
            "home", "destinations", "privacy_policy", "flight_enquiry", "visa_enquiry",
            "hotel_enquiry", "esim_enquiry", "umrah_enquiry", "travel_insurance_enquiry",
            "b2b_enquiry", "aviation_consultancy_enquiry", "enquiry_success",
        ]
        for name in names:
            with self.subTest(name=name):
                self.assertTrue(reverse(name))
                self.assertEqual(self.client.get(reverse(name)).status_code, 200)

    def test_catalogue_filters_and_empty_results(self):
        self.assertContains(self.client.get(reverse("destinations")), "Dubai")
        self.assertContains(self.client.get(reverse("destinations") + "?region=international&country=United+Arab+Emirates&category=international"), "Dubai Explorer")
        response = self.client.get(reverse("destinations") + "?region=pakistan")
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Destinations to discover")
        self.assertNotContains(response, "Packages Coming Soon")

    def test_destination_and_package_detail_and_fallbacks(self):
        destination_response = self.client.get(reverse("destination_detail", args=[self.destination.slug]))
        self.assertContains(destination_response, "dubai-1920.webp")
        self.assertContains(destination_response, self.package.title)
        package_response = self.client.get(reverse("package_detail", args=[self.package.slug]))
        self.assertContains(package_response, "Price on Request")
        self.assertContains(package_response, "dubai-1920.webp")
        self.assertNotContains(package_response, "Itinerary</h2>")
        self.assertContains(package_response, reverse("destination_detail", args=[self.destination.slug]))

    def test_inactive_and_missing_details_are_404(self):
        self.destination.is_active = False
        self.destination.save(update_fields=["is_active"])
        self.package.is_active = False
        self.package.save(update_fields=["is_active"])
        self.assertEqual(self.client.get(reverse("destination_detail", args=["dubai"])).status_code, 404)
        self.assertEqual(self.client.get(reverse("package_detail", args=["dubai-explorer"])).status_code, 404)
        self.assertEqual(self.client.get(reverse("destination_detail", args=["missing"])).status_code, 404)
        self.assertEqual(self.client.get(reverse("package_detail", args=["missing"])).status_code, 404)

    def test_custom_error_handlers_render(self):
        self.assertEqual(self.client.get("/missing-route/").status_code, 404)
        from django.shortcuts import render
        from .views import custom_500
        request = self.client.get("/").wsgi_request
        self.assertEqual(render(request, "lets_travel_core/429.html", {"scope": "test"}, status=429).status_code, 429)
        self.assertEqual(custom_500(request).status_code, 500)

    def test_static_asset_files_exist(self):
        from pathlib import Path
        from django.conf import settings
        expected = [
            "lets_travel_core/style.css", "lets_travel_core/main.js",
            "lets_travel_core/destination_catalogue.css",
            "lets_travel_core/images/logo-wide-dark-bg.webp",
            "lets_travel_core/images/logo-wide-light-bg.webp",
            "lets_travel_core/images/favicon.png", "lets_travel_core/images/apple-touch-icon.png",
        ]
        for asset in expected:
            with self.subTest(asset=asset):
                self.assertTrue((settings.BASE_DIR / "lets_travel_core" / "static" / asset).is_file())

    def test_shared_shell_links_and_reduced_motion_hook(self):
        response = self.client.get(reverse("home"))
        self.assertContains(response, "Skip to main content")
        self.assertContains(response, 'aria-label="Primary navigation"')
        self.assertContains(response, "lets_travel_core/style.css")
        from django.conf import settings
        css = (settings.BASE_DIR / "lets_travel_core/static/lets_travel_core/style.css").read_text(encoding="utf-8")
        self.assertIn("prefers-reduced-motion", css)
