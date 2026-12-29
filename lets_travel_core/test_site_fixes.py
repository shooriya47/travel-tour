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
from .models import Country, Destination, TourPackage, TravelEnquiry, VisaCountry, VisaOption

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


class HomeSearchTests(TestCase):
    """Each homepage tab opens its own form with the trip details already filled in."""

    def setUp(self):
        self.client = Client(HTTP_HOST="localhost")
        self.soon = timezone.localdate() + timedelta(days=30)

    def test_every_tab_points_to_a_working_form(self):
        home = self.client.get("/").content.decode()
        for path in ("/flights/", "/umrah/#umrah-form", "/plan-your-trip/", "/visas/#visa-form", "/hotels/"):
            self.assertIn(f'method="get" action="{path}"', home)
        for tab in ("flights", "umrah", "holidays", "visas", "hotels"):
            self.assertIn(f'aria-controls="finder-{tab}"', home)
            self.assertIn(f'id="finder-{tab}"', home)

    def test_flight_details_are_carried_over(self):
        response = self.client.get("/flights/", {
            "origin": "Karachi", "destination": "Dubai",
            "departure_date": self.soon.isoformat(),
            "return_date": (self.soon + timedelta(days=7)).isoformat(),
        })
        form = response.context["form"]
        self.assertEqual(form.initial["trip_type"], "return")
        self.assertContains(response, f'value="{self.soon.isoformat()}"')
        self.assertContains(response, "We have filled in your trip details")

    def test_bad_or_private_values_are_ignored(self):
        response = self.client.get("/visas/", {
            "destination_country": "<script>alert(1)</script>", "travel_purpose": "not-a-choice",
            "number_of_applicants": "0", "full_name": "Someone", "phone": "03001234567",
        })
        self.assertEqual(set(response.context["form"].initial), {"destination_country"})
        self.assertNotContains(response, "<script>alert(1)</script>")
        past = self.client.get("/hotels/", {"check_in_date": "2020-01-01"})
        self.assertEqual(past.context["form"].initial, {})
        self.assertNotContains(past, "We have filled in your trip details")


class PageDetailTests(TestCase):
    def setUp(self):
        self.client = Client(HTTP_HOST="localhost")

    def test_b2b_company_website_box_is_visible_and_saved(self):
        page = self.client.get("/b2b/").content.decode()
        self.assertRegex(page, r'<input type="url" name="website"')
        css = (Path(__file__).parent / "static/lets_travel_core/style.css").read_text(encoding="utf-8")
        self.assertIn('input[type="hidden"][name="website"]', css)
        self.assertNotIn('\ninput[name="website"]', css)

    def test_whatsapp_message_matches_the_page(self):
        self.assertContains(self.client.get("/visas/"), "ask%20about%20visa%20help.")
        Destination.objects.create(name="Baku", slug="baku", country="Azerbaijan")
        self.assertContains(self.client.get("/destinations/baku/"), "a%20trip%3A%20Baku.")
        self.assertEqual(self.client.get("/no-such-page/").status_code, 404)

    def test_destination_page_links_to_services_and_similar_places(self):
        make = Destination.objects.create
        make(name="Baku", slug="baku", country="Azerbaijan", region="international")
        make(name="Istanbul", slug="istanbul", country="Türkiye", region="international")
        make(name="Cappadocia", slug="cappadocia", country="Türkiye", region="international")
        make(name="Hunza", slug="hunza", country="Pakistan", region="pakistan")
        response = self.client.get("/destinations/istanbul/")
        self.assertEqual([d.slug for d in response.context["related_destinations"]], ["cappadocia", "baku"])
        self.assertContains(response, "/visas/?destination_country=T%C3%BCrkiye#visa-turkiye")
        self.assertContains(response, "/flights/?destination=Istanbul")
        self.assertNotContains(self.client.get("/destinations/hunza/"), "/visas/?destination_country")


class VisaDirectoryTests(TestCase):
    """The country list on /visas/: rates come only from staff, facts only with a source."""

    def setUp(self):
        self.client = Client(HTTP_HOST="localhost")

    def load(self, **options):
        out = StringIO()
        call_command("load_visa_countries", stdout=out, **options)
        return out.getvalue()

    def test_page_works_with_an_empty_list(self):
        page = self.client.get("/visas/")
        self.assertNotContains(page, 'id="visa-list"')
        self.assertContains(page, 'id="visa-form"')
        self.assertNotContains(self.client.get("/"), "visa-quick")

    def test_starter_list_has_no_prices_and_names_its_sources(self):
        self.load()
        self.assertEqual(VisaCountry.objects.count(), 0)
        self.load(apply=True)
        self.assertGreaterEqual(VisaCountry.objects.count(), 15)
        self.assertFalse(VisaCountry.objects.filter(price__isnull=False).exists())
        self.assertFalse(VisaOption.objects.exists())
        for visa in VisaCountry.objects.all():
            self.assertTrue(visa.region and visa.visa_format and visa.requirement_list, visa.country)
            self.assertTrue((STATIC / "images" / "flags" / f"{visa.country_code}.svg").exists(), visa.country)
            if visa.processing_time or visa.stay:
                self.assertTrue(visa.content_sources.exists(), f"{visa.country} states a rule without a source")
        page = self.client.get("/visas/")
        self.assertNotContains(page, "PKR")
        self.assertNotContains(page, "Our rate, per person")
        self.assertContains(page, 'id="visa-turkiye"')
        self.assertContains(page, "https://www.gov.uk/standard-visitor/apply-standard-visitor-visa")

    def test_loading_never_changes_what_staff_entered(self):
        VisaCountry.objects.create(
            country="Malaysia", visa_type="Family visa", price="45000", processing_time="Ask Ali", requirements="Our list",
        )
        self.load(apply=True)
        visa = VisaCountry.objects.get(country="Malaysia")
        self.assertEqual(
            (visa.visa_type, visa.price, visa.processing_time, visa.requirements),
            ("Family visa", 45000, "Ask Ali", "Our list"),
        )
        self.assertEqual((visa.country_code, visa.region, visa.visa_format), ("my", "asia", "evisa"))
        VisaCountry.objects.filter(country="Canada").delete()
        self.assertIn("0 visa countries added", self.load(apply=True, only_when_empty=True))
        self.assertFalse(VisaCountry.objects.filter(country="Canada").exists())

    def test_refresh_updates_only_records_staff_never_saved(self):
        self.load(apply=True)
        self.assertIn(" 0 updated", self.load(apply=True, refresh=True))
        VisaCountry.objects.filter(country__in=("Malaysia", "Thailand", "Azerbaijan")).update(processing_time="Old rule")
        VisaCountry.objects.get(country="Thailand").save()  # as Django Admin does
        VisaOption.objects.create(visa_country=VisaCountry.objects.get(country="Azerbaijan"), name="One entry", price="9000")
        self.assertIn(" 1 updated", self.load(apply=True, refresh=True))
        times = dict(VisaCountry.objects.values_list("country", "processing_time"))
        self.assertEqual((times["Thailand"], times["Azerbaijan"]), ("Old rule", "Old rule"))
        self.assertEqual(times["Malaysia"], "2 to 7 working days")
        self.assertIn(" 0 updated", self.load(apply=True, refresh=True))

    def test_staff_rates_show_with_the_lowest_first(self):
        visa = VisaCountry.objects.create(country="Malaysia", region="asia", notes="Private staff note")
        VisaCountry.objects.create(country="Oman", region="gulf")
        VisaCountry.objects.create(country="Hidden", region="gulf", is_active=False)
        VisaOption.objects.create(visa_country=visa, name="Two entries", price="22000")
        VisaOption.objects.create(visa_country=visa, name="One entry", price="15000")
        VisaOption.objects.create(visa_country=visa, name="Express")
        page = self.client.get("/visas/")
        self.assertContains(page, "<small>from</small> PKR 15,000")
        self.assertContains(page, "PKR 22,000")
        self.assertContains(page, "Ask us</span>")
        self.assertNotContains(page, "Private staff note")
        self.assertNotContains(page, "Hidden")

    def test_opening_rates_show_adult_prices_and_never_replace_staff_rates(self):
        self.load(apply=True)
        VisaCountry.objects.filter(country="Thailand").update(price="99000")
        call_command("load_visa_rates", stdout=StringIO())
        self.assertFalse(VisaOption.objects.exists())
        call_command("load_visa_rates", apply=True, stdout=StringIO())
        call_command("load_visa_rates", apply=True, stdout=StringIO())
        self.assertEqual(VisaOption.objects.filter(visa_country__country="United Arab Emirates").count(), 4)
        self.assertFalse(VisaOption.objects.filter(visa_country__country="Thailand").exists())

        page = self.client.get("/visas/")
        shown = {
            visa.country: (visa.shown_price, visa.shown_currency, visa.price_is_from)
            for visa in page.context["visa_countries"]
        }
        self.assertEqual(shown["United Arab Emirates"], (320, "AED", True))  # not the child rate
        self.assertEqual(shown["Türkiye"][0], None)  # the e-Visa is not for everyone
        self.assertEqual(shown["Malaysia"], (12500, "PKR", False))
        self.assertEqual(shown["Thailand"], (99000, "PKR", False))
        self.assertEqual(shown["Sri Lanka"][0], None)
        self.assertContains(page, "30 days, child")
        self.assertContains(page, "AUD 200 <small>+ service charges</small>")
        self.assertContains(page, "See visa prices")

    def test_links_open_the_right_country_and_form(self):
        country = Country.objects.create(name="Malaysia", slug="malaysia")
        Destination.objects.create(name="Langkawi", slug="langkawi", country="Malaysia", country_record=country, region="international")
        VisaCountry.objects.create(country="Malaysia", region="asia", visa_format="evisa")
        page = self.client.get("/visas/")
        self.assertContains(page, "/visas/?destination_country=Malaysia#visa-form")
        self.assertContains(page, "a%20visa%20for%20Malaysia.")
        self.assertContains(page, "/countries/malaysia/")
        self.assertContains(self.client.get("/"), "/visas/#visa-malaysia")
        self.assertContains(self.client.post("/visas/", {}), "Please correct the highlighted fields", status_code=400)

    def test_page_does_not_query_once_per_country(self):
        self.load(apply=True)
        with self.assertNumQueries(4):
            self.client.get("/visas/")
