from pathlib import Path

from django.conf import settings
from django.test import Client, TestCase
from django.urls import reverse

from .models import Country, Destination, TourPackage


class PackageCatalogueTests(TestCase):
    def setUp(self):
        self.client = Client(HTTP_HOST="localhost")
        self.uae = Country.objects.create(
            name="United Arab Emirates", slug="united-arab-emirates", iso_code="AE"
        )
        self.pakistan = Country.objects.create(
            name="Pakistan", slug="pakistan", iso_code="PK"
        )
        self.dubai = Destination.objects.create(
            name="Dubai",
            slug="dubai",
            country="United Arab Emirates",
            country_record=self.uae,
            city="Dubai",
            region=Destination.Region.INTERNATIONAL,
            region_label="International · City",
            category=Destination.Category.CITY,
            short_description="Discover Dubai.",
        )
        self.hunza = Destination.objects.create(
            name="Hunza",
            slug="hunza",
            country="Pakistan",
            country_record=self.pakistan,
            city="Hunza",
            region=Destination.Region.PAKISTAN,
            region_label="Gilgit-Baltistan",
            category=Destination.Category.MOUNTAINS,
            short_description="Mountain scenery.",
        )
        self.dubai_package = TourPackage.objects.create(
            title="Dubai Explorer",
            slug="dubai-explorer",
            destination="Dubai",
            category=TourPackage.Category.INTERNATIONAL,
            short_description="Experience Dubai's iconic attractions.",
            description="Explore Dubai with an enquiry based travel experience.",
            destination_page=self.dubai,
            nights=4,
            duration_days=5,
        )
        self.dubai_package.countries.add(self.uae)

    def test_dedicated_catalogue_routes_and_region_membership(self):
        all_response = self.client.get(reverse("package_catalogue"))
        international_response = self.client.get(reverse("international_packages"))
        pakistan_response = self.client.get(reverse("pakistan_packages"))

        self.assertEqual(all_response.status_code, 200)
        self.assertContains(all_response, "Dubai Explorer")
        self.assertContains(all_response, "Price on Request")
        self.assertContains(all_response, reverse("package_detail", args=["dubai-explorer"]))
        self.assertEqual(international_response.status_code, 200)
        self.assertContains(international_response, "Dubai Explorer")
        self.assertEqual(pakistan_response.status_code, 200)
        self.assertContains(pakistan_response, "Pakistan trips, planned individually")
        self.assertNotContains(pakistan_response, "Dubai Explorer")

    def test_country_destination_category_and_search_filters(self):
        url = reverse("package_catalogue")
        self.assertContains(
            self.client.get(url, {"country": self.uae.slug}), "Dubai Explorer"
        )
        self.assertContains(
            self.client.get(url, {"destination": self.dubai.slug}), "Dubai Explorer"
        )
        self.assertContains(
            self.client.get(url, {"category": TourPackage.Category.INTERNATIONAL}),
            "Dubai Explorer",
        )
        self.assertContains(self.client.get(url, {"q": "iconic attractions"}), "Dubai Explorer")
        self.assertContains(self.client.get(url, {"q": "no such package"}), "No matching packages")

    def test_inactive_packages_are_not_public(self):
        self.dubai_package.is_active = False
        self.dubai_package.save(update_fields=["is_active"])
        response = self.client.get(reverse("international_packages"))
        self.assertContains(response, "International trips, planned individually")
        self.assertNotContains(response, "Dubai Explorer")
        self.assertEqual(
            self.client.get(reverse("package_detail", args=["dubai-explorer"])).status_code,
            404,
        )

    def test_category_navigation_and_enquiry_actions_keep_existing_destinations(self):
        response = self.client.get(reverse("international_packages"))
        self.assertContains(response, reverse("pakistan_packages"))
        self.assertContains(response, reverse("international_packages"))
        self.assertContains(response, reverse("home") + "#contact")
        self.assertContains(response, "International Tours")
        self.assertContains(response, "We confirm the final price and availability when you enquire")
        self.assertContains(response, reverse("destination_detail", args=["dubai"]))
        self.assertContains(response, reverse("country_detail", args=[self.uae.slug]))

    def test_destination_relationships_derive_country_for_filters(self):
        self.dubai_package.countries.clear()
        response = self.client.get(reverse("international_packages"))
        self.assertContains(response, "United Arab Emirates")
        self.assertContains(
            self.client.get(
                reverse("international_packages"), {"country": self.uae.slug}
            ),
            "Dubai Explorer",
        )

    def test_mobile_quick_contact_bar_is_viewport_sized_with_three_columns(self):
        css_path = Path(settings.BASE_DIR) / "lets_travel_core" / "static" / "lets_travel_core" / "style.css"
        css = css_path.read_text(encoding="utf-8")
        self.assertIn(".mobile-quickbar {", css)
        self.assertIn("width: 100vw;", css)
        self.assertIn("grid-template-columns: repeat(3, minmax(0, 1fr));", css)

