"""Regression tests for the December 2026 site audit fixes."""

import json
import re
from datetime import timedelta
from io import StringIO
from pathlib import Path

from django.conf import settings
from django.core.management import call_command
from django.test import Client, TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from .forms import TravelEnquiryForm
from .models import Destination, TourPackage, TravelEnquiry

STATIC = Path(settings.BASE_DIR) / "lets_travel_core" / "static" / "lets_travel_core"
PUBLIC_PAGES = (
    "home", "destinations", "pakistan_tours", "international_tours", "country_index",
    "package_catalogue", "pakistan_packages", "international_packages", "custom_trip_wizard",
    "privacy_policy", "terms_and_conditions", "flight_enquiry", "visa_enquiry", "hotel_enquiry",
    "esim_enquiry", "umrah_enquiry", "travel_insurance_enquiry", "b2b_enquiry",
    "aviation_consultancy_enquiry", "enquiry_success",
)


def enquiry_data(**overrides):
    data = {
        "full_name": "Test Traveller", "phone": "+92 300 1234567", "service": "flights",
        "number_of_travellers": "2", "privacy_acknowledged": "on",
    }
    data.update(overrides)
    return data


class RouteAndLegalTests(TestCase):
    def setUp(self):
        self.client = Client(HTTP_HOST="localhost")

    def test_friendly_urls_redirect_permanently(self):
        for path, target in (("/about/", "/#about"), ("/contact/", "/#contact")):
            response = self.client.get(path)
            self.assertEqual(response.status_code, 301)
            self.assertEqual(response["Location"], target)

    def test_terms_are_linked_from_footer_and_every_enquiry_form(self):
        url = reverse("terms_and_conditions")
        self.assertContains(self.client.get(reverse("destinations")), f'href="{url}"')
        for name in ("home", "custom_trip_wizard", "flight_enquiry", "visa_enquiry", "hotel_enquiry",
                     "esim_enquiry", "umrah_enquiry", "travel_insurance_enquiry", "b2b_enquiry"):
            with self.subTest(name=name):
                self.assertContains(self.client.get(reverse(name)), 'class="consent-note"')
        self.assertContains(self.client.get(reverse("sitemap_xml")), url)

    def test_internal_notes_never_reach_visitors(self):
        for name in PUBLIC_PAGES:
            html = self.client.get(reverse(name)).content.decode()
            with self.subTest(name=name):
                for text in ("owner/legal review", "OWNER", "REVIEW 3", "Draft policy", "PLACEHOLDER", "[REAL CUSTOMER"):
                    self.assertNotIn(text, html)

    @override_settings(ADMIN_URL="secret-desk/")
    def test_robots_does_not_reveal_admin_path(self):
        robots = self.client.get("/robots.txt")
        self.assertNotContains(robots, "secret-desk")
        self.assertContains(robots, "Disallow: /enquiry/")

    def test_admin_is_noindex_and_public_pages_are_not(self):
        admin_response = self.client.get(reverse("admin:login"))
        self.assertEqual(admin_response["X-Robots-Tag"], "noindex, nofollow")
        self.assertNotIn("X-Robots-Tag", self.client.get("/"))


class MarkupTests(TestCase):
    def setUp(self):
        self.client = Client(HTTP_HOST="localhost")
        call_command("load_phase13c_destinations", stdout=StringIO())

    def pages(self):
        for name in PUBLIC_PAGES:
            yield name, self.client.get(reverse(name)).content.decode()
        yield "baku", self.client.get(reverse("destination_detail", args=["baku"])).content.decode()
        yield "country", self.client.get(reverse("country_detail", args=["malaysia"])).content.decode()

    def test_no_empty_images_and_consistent_esim_name(self):
        for name, html in self.pages():
            with self.subTest(name=name):
                self.assertNotRegex(html, r'<img[^>]*\ssrc=""')
                self.assertEqual(len(re.findall(r"<img\b", html)), len(re.findall(r"<img\b[^>]*\ssrc=", html)))
                self.assertNotRegex(html, r"E-S[Ii][Mm]")

    def test_structured_data_uses_the_type_search_engines_read(self):
        html = self.client.get("/").content.decode()
        block = re.search(r'<script type="application/ld\+json">(.*?)</script>', html, re.S)
        data = json.loads(block.group(1))
        self.assertEqual(data["@type"], "TravelAgency")
        self.assertEqual(data["telephone"], "+92 316 6011454")
        self.assertEqual(data["identifier"]["value"], "GL.3943")
        self.assertEqual(data["address"]["addressLocality"], "Karachi")

    def test_honeymoon_links_all_point_to_one_url(self):
        html = self.client.get("/").content.decode()
        links = re.findall(r'href="([^"]*category=honeymoon)"', html)
        self.assertGreaterEqual(len(links), 3)
        self.assertEqual(set(links), {"/tour-packages/?category=honeymoon"})

    def test_dropdown_triggers_expose_state(self):
        html = self.client.get("/").content.decode()
        for menu in ("menuTourism", "menuServices"):
            self.assertRegex(html, rf'aria-haspopup="true" aria-expanded="false" aria-controls="{menu}"')
            self.assertIn(f'id="{menu}"', html)

    def test_destination_page_has_one_confirmation_note(self):
        html = self.client.get(reverse("destination_detail", args=["baku"])).content.decode()
        self.assertEqual(html.count("when you enquire"), 1)
        self.assertNotIn("does not confirm", html)

    def test_nothing_above_the_fold_starts_hidden(self):
        for name in ("style.css", "destination_catalogue.css", "custom_trip.css"):
            self.assertNotIn("@keyframes", (STATIC / name).read_text(encoding="utf-8"))


class EmptyPackageTests(TestCase):
    def setUp(self):
        self.client = Client(HTTP_HOST="localhost")

    def test_empty_catalogue_leads_to_the_planner(self):
        response = self.client.get(reverse("package_catalogue"), {"category": "honeymoon"})
        self.assertContains(response, "Honeymoon trips, planned individually")
        self.assertContains(response, "/plan-your-trip/?style=honeymoon")
        self.assertNotContains(response, 'class="package-filter"')
        self.assertNotContains(self.client.get("/"), "each linked to available tour packages")

    def test_filters_stay_when_packages_exist(self):
        TourPackage.objects.create(title="A", slug="a", destination="Dubai", short_description="S", description="D")
        response = self.client.get(reverse("package_catalogue"), {"category": "honeymoon"})
        self.assertContains(response, 'class="package-filter"')
        self.assertContains(response, "No matching packages")

    def test_planner_preselects_only_known_styles(self):
        url = reverse("custom_trip_wizard")
        self.assertRegex(self.client.get(url, {"style": "honeymoon"}).content.decode(), r'value="honeymoon"[^>]*checked')
        self.assertNotIn("checked", self.client.get(url, {"style": "nonsense"}).content.decode())


class EnquiryFormTests(TestCase):
    def test_travellers_and_date_minimums(self):
        form = TravelEnquiryForm()
        self.assertIn('min="1"', str(form["number_of_travellers"]))
        self.assertIn(f'min="{timezone.localdate().isoformat()}"', str(form["departure_date"]))

    def test_server_rejects_past_dates_and_zero_travellers(self):
        yesterday = (timezone.localdate() - timedelta(days=1)).isoformat()
        self.assertIn("departure_date", TravelEnquiryForm(enquiry_data(departure_date=yesterday)).errors)
        self.assertIn("number_of_travellers", TravelEnquiryForm(enquiry_data(number_of_travellers="0")).errors)
        for value in (timezone.localdate().isoformat(), ""):
            form = TravelEnquiryForm(enquiry_data(departure_date=value))
            self.assertTrue(form.is_valid(), form.errors)

    def test_every_enquiry_form_blocks_past_dates(self):
        from django import forms as django_forms

        from . import forms as site_forms

        yesterday = (timezone.localdate() - timedelta(days=1)).isoformat()
        checked = 0
        for form_class in site_forms.EnquiryConsentFormMixin.__subclasses__():
            for name, field in form_class().fields.items():
                if isinstance(field, django_forms.DateField):
                    with self.subTest(form=form_class.__name__, field=name):
                        self.assertIn("min=", str(form_class()[name]))
                        self.assertIn("cannot be in the past", str(form_class({name: yesterday}).errors[name]))
                        checked += 1
        self.assertGreaterEqual(checked, 10)

    def test_valid_enquiry_still_saves(self):
        response = Client(HTTP_HOST="localhost").post(reverse("submit_enquiry"), enquiry_data())
        self.assertRedirects(response, reverse("enquiry_success"), fetch_redirect_response=False)
        self.assertEqual(TravelEnquiry.objects.get().number_of_travellers, 2)


class DestinationCopyTests(TestCase):
    def run_command(self, *args):
        out = StringIO()
        call_command("refresh_destination_copy", *args, stdout=out)
        return out.getvalue()

    def test_original_text_is_replaced_and_staff_edits_are_kept(self):
        original = "A sacred city in Saudi Arabia, with destination information published by Visit Saudi."
        Destination.objects.create(name="Madinah", slug="madinah", country="Saudi Arabia", short_description=original)
        Destination.objects.create(name="Baku", slug="baku", country="Azerbaijan", short_description="Written by staff.")

        self.assertIn("Preview only", self.run_command())
        self.assertEqual(Destination.objects.get(slug="madinah").short_description, original)

        self.run_command("--apply")
        self.assertNotIn("Visit Saudi", Destination.objects.get(slug="madinah").short_description)
        self.assertEqual(Destination.objects.get(slug="baku").short_description, "Written by staff.")

    def test_admin_action_updates_selected_destinations(self):
        from django.contrib.auth import get_user_model

        original = "A sacred city in Saudi Arabia, with destination information published by Visit Saudi."
        madinah = Destination.objects.create(name="Madinah", slug="madinah", country="Saudi Arabia", short_description=original)
        client = Client(HTTP_HOST="localhost")
        client.force_login(get_user_model().objects.create_superuser("staff", "s@example.test", "not-a-real-password"))
        response = client.post(
            reverse("admin:lets_travel_core_destination_changelist"),
            {"action": "use_new_website_text", "_selected_action": [madinah.pk]}, follow=True,
        )
        self.assertContains(response, "updated, 0 staff edit(s) kept")
        madinah.refresh_from_db()
        self.assertNotEqual(madinah.short_description, original)


class HomeHeroTests(TestCase):
    def test_trip_finder_opens_the_planner_with_choices(self):
        Destination.objects.create(name="Baku", slug="baku", country="Azerbaijan")
        client = Client(HTTP_HOST="localhost")
        home = client.get("/")
        self.assertContains(home, '<form class="trip-finder" method="get" action="/plan-your-trip/"')
        self.assertContains(home, '<option value="baku">')
        planner = client.get("/plan-your-trip/", {"destination": "baku", "style": "family"}).content.decode()
        self.assertEqual(planner.count(" checked"), 2)


class PrepareHostTests(TestCase):
    def run_in(self, environment):
        import os
        from unittest.mock import patch

        out = StringIO()
        with patch.dict(os.environ, {"VERCEL_ENV": environment}):
            call_command("prepare_host", stdout=out)
        return out.getvalue()

    def test_only_production_is_changed_and_existing_records_are_kept(self):
        self.assertIn("Skipped", self.run_in("preview"))
        self.assertEqual(Destination.objects.count(), 0)

        self.run_in("production")
        self.assertEqual(Destination.objects.count(), 20)

        Destination.objects.filter(slug="baku").update(short_description="Written by staff.")
        Destination.objects.filter(slug="hunza").delete()
        self.run_in("production")
        self.assertEqual(Destination.objects.count(), 19)
        self.assertEqual(Destination.objects.get(slug="baku").short_description, "Written by staff.")
