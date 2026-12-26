from django.contrib import admin
from django.core.management import call_command
from django.test import Client, TestCase
from django.urls import reverse

from .models import (
    Country,
    CountryContentSource,
    Destination,
    DestinationContentSource,
    DestinationHighlight,
    TourPackage,
    VisaCountry,
)


class DestinationCatalogueTests(TestCase):
    def setUp(self):
        self.client = Client(HTTP_HOST="localhost")
        self.country = Country.objects.create(
            name="Testland", slug="testland", iso_code="TL", region_label="Test Region"
        )
        self.destination = Destination.objects.create(
            name="Test Bay",
            country="Testland",
            country_record=self.country,
            city="Test Bay",
            region=Destination.Region.INTERNATIONAL,
            region_label="Test Region",
            category=Destination.Category.COASTAL,
            slug="test-bay",
            short_description="A test destination.",
        )

    def test_destination_category_is_staff_editable_and_related_assets_are_registered(self):
        destination_admin = admin.site._registry[Destination]
        self.assertIn("category", destination_admin.list_filter)
        fields = []
        for _, options in destination_admin.fieldsets:
            for row in options["fields"]:
                fields.extend(row if isinstance(row, tuple) else (row,))
        self.assertIn("category", fields)
        self.assertIn("country_record", fields)
        self.assertTrue(destination_admin.inlines)
        self.assertIn("DestinationImage", {model.__name__ for model in admin.site._registry})
        self.assertIn("DestinationHighlight", {model.__name__ for model in admin.site._registry})
        self.assertIn("CountryFlagAsset", {model.__name__ for model in admin.site._registry})

    def test_dedicated_catalogue_and_country_routes_render(self):
        checks = (
            ("destinations", None, "Destinations to discover"),
            ("pakistan_tours", None, "Discover Pakistan"),
            ("international_tours", None, "Explore beyond borders"),
            ("country_index", None, "Places, grouped by country"),
            ("country_detail", [self.country.slug], "Testland"),
            ("destination_detail", [self.destination.slug], "Test Bay"),
        )
        for name, args, phrase in checks:
            with self.subTest(name=name):
                response = self.client.get(reverse(name, args=args))
                self.assertEqual(response.status_code, 200)
                self.assertContains(response, phrase)

    def test_region_country_category_search_and_empty_filters(self):
        response = self.client.get(reverse("destinations"), {"region": "international", "country": "testland", "category": "coastal", "q": "bay"})
        self.assertContains(response, "Test Bay")
        self.assertNotContains(response, "No matching destinations")
        response = self.client.get(reverse("destinations"), {"category": "pilgrimage"})
        self.assertContains(response, "No matching destinations")
        self.assertNotContains(response, "Test Bay")

    def test_country_detail_excludes_inactive_destination_and_country(self):
        inactive = Destination.objects.create(
            name="Hidden Place", country="Testland", country_record=self.country,
            slug="hidden-place", region=Destination.Region.INTERNATIONAL, is_active=False,
        )
        response = self.client.get(reverse("country_detail", args=[self.country.slug]))
        self.assertContains(response, "Test Bay")
        self.assertNotContains(response, inactive.name)
        inactive_country = Country.objects.create(name="Hidden Country", slug="hidden-country", is_active=False)
        self.assertEqual(self.client.get(reverse("country_detail", args=[inactive_country.slug])).status_code, 404)
        hidden_destination = Destination.objects.create(
            name="Hidden Country Place", country=inactive_country.name,
            country_record=inactive_country, slug="hidden-country-place",
            region=Destination.Region.INTERNATIONAL,
        )
        self.assertEqual(self.client.get(reverse("destination_detail", args=[hidden_destination.slug])).status_code, 404)
        inactive_country.is_active = True
        inactive_country.save(update_fields=["is_active"])
        self.assertEqual(self.client.get(reverse("country_detail", args=["missing-country"])).status_code, 404)

    def test_source_backed_highlight_and_unavailable_image_fallback(self):
        DestinationContentSource.objects.create(
            destination=self.destination, title="Test source", publisher="Test authority",
            source_url="https://example.com/destination", reviewed_on="2026-12-23",
        )
        DestinationHighlight.objects.create(
            destination=self.destination, title="A verified highlight", description="A sourced detail.",
            source_url="https://example.com/destination", source_name="Test authority", reviewed_on="2026-12-23",
        )
        response = self.client.get(reverse("destination_detail", args=[self.destination.slug]))
        self.assertContains(response, "A verified highlight")
        self.assertContains(response, "Destination photography is not yet available")
        self.assertNotContains(response, "test-bay-1920.webp")
        self.assertContains(response, "destination_catalogue.css")


class DestinationCatalogueSeedTests(TestCase):
    def setUp(self):
        self.client = Client(HTTP_HOST="localhost")

    def test_seed_creates_requested_destinations_without_overwriting_existing_content(self):
        uae = Country.objects.create(name="United Arab Emirates", slug="united-arab-emirates", is_active=True)
        dubai = Destination.objects.create(
            name="Dubai", country="United Arab Emirates", country_record=uae, city="Dubai",
            region=Destination.Region.INTERNATIONAL, region_label="Existing label", slug="dubai",
            short_description="Existing short description", description="Existing description",
            is_featured=True, is_active=True,
        )
        package = TourPackage.objects.create(
            title="Dubai Explorer", slug="dubai-explorer", destination="Dubai",
            short_description="Existing package short", description="Existing package description",
            destination_page=dubai, category=TourPackage.Category.INTERNATIONAL,
        )
        visa = VisaCountry.objects.create(country="Thailand", visa_type="Existing type", notes="Existing note")

        call_command("load_phase13c_destinations", verbosity=0)

        self.assertEqual(Country.objects.filter(is_active=True).count(), 8)
        self.assertEqual(Destination.objects.filter(is_active=True).count(), 20)
        self.assertEqual(Destination.objects.filter(region=Destination.Region.PAKISTAN, is_active=True).count(), 8)
        self.assertEqual(Destination.objects.filter(region=Destination.Region.INTERNATIONAL, is_active=True).count(), 12)
        self.assertEqual(Destination.objects.filter(is_active=True, country_record__isnull=True).count(), 0)
        self.assertEqual(TourPackage.objects.count(), 1)
        self.assertEqual(TourPackage.objects.get(pk=package.pk).destination_page_id, dubai.pk)
        dubai.refresh_from_db()
        self.assertEqual(dubai.short_description, "Existing short description")
        self.assertEqual(dubai.description, "Existing description")
        self.assertEqual(dubai.region_label, "Existing label")
        self.assertEqual(dubai.category, Destination.Category.CITY)
        visa.refresh_from_db()
        self.assertEqual((visa.visa_type, visa.notes), ("Existing type", "Existing note"))
        self.assertEqual(CountryContentSource.objects.count(), 8)
        self.assertEqual(DestinationContentSource.objects.count(), 20)
        self.assertEqual(DestinationHighlight.objects.count(), 20)
        self.assertFalse(Destination.objects.exclude(country_record__isnull=True).filter(country_record__is_active=False).exists())
        call_command("load_phase13c_destinations", verbosity=0)
        self.assertEqual(Country.objects.count(), 8)
        self.assertEqual(Destination.objects.count(), 20)
        self.assertEqual(DestinationContentSource.objects.count(), 20)
        self.assertEqual(DestinationHighlight.objects.count(), 20)
        self.assertEqual(self.client.get(reverse("pakistan_tours")).status_code, 200)
        self.assertEqual(self.client.get(reverse("international_tours")).status_code, 200)
        self.assertContains(self.client.get(reverse("destination_detail", args=["dubai"])), "Dubai Explorer")

