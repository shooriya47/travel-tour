from datetime import date, timedelta
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from django.core.cache import cache
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import IntegrityError, transaction
from django.forms import inlineformset_factory
from django.test import Client, TestCase, override_settings
from django.urls import reverse
from django.utils import timezone
from PIL import Image

from backup_database import create_backup
from .admin import SinglePrimaryInlineFormSet
from .forms import CustomTripEnquiryForm, FlightEnquiryForm, UmrahEnquiryForm
from .views import custom_400, custom_403
from .models import (
    CONSENT_VERSION_CURRENT,
    Country,
    CustomTripEnquiry,
    Destination,
    DestinationImage,
    TourPackage,
    TourPackageImage,
    TourPackageItineraryDay,
    UmrahDeparture,
)
from .security import validate_image_upload
from .test_forms import valid_data


def _make_png_bytes(color=(46, 160, 217), size=(24, 16)):
    buf = BytesIO()
    Image.new("RGB", size, color).save(buf, format="PNG")
    return buf.getvalue()


class CustomTripWizardTests(TestCase):
    def setUp(self):
        cache.clear()
        self.client = Client(HTTP_HOST="localhost")
        self.uae = Country.objects.create(name="UAE", slug="uae")
        self.dubai = Destination.objects.create(
            name="Dubai", slug="dubai", country="UAE", country_record=self.uae,
            region=Destination.Region.INTERNATIONAL,
        )
        self.hunza = Destination.objects.create(
            name="Hunza", slug="hunza", country="Pakistan",
            region=Destination.Region.PAKISTAN,
        )

    def _valid_post(self, **overrides):
        data = {
            "destinations": [str(self.dubai.pk)],
            "destination_details": "",
            "travel_start_date": (timezone.localdate() + timedelta(days=30)).isoformat(),
            "travel_end_date": (timezone.localdate() + timedelta(days=36)).isoformat(),
            "date_flexibility": CustomTripEnquiry.DateFlexibility.FIXED,
            "number_of_adults": "2",
            "number_of_children": "1",
            "number_of_infants": "0",
            "number_of_rooms": "1",
            "room_requirements": "Family suite",
            "travel_style": CustomTripEnquiry.TravelStyle.CULTURAL,
            "budget_amount": "250000",
            "budget_currency": "PKR",
            "full_name": "Amina Test",
            "email": "amina@example.test",
            "phone": "+92 300 5550101",
            "additional_requests": "Direct flights preferred",
            "privacy_acknowledged": "on",
            "website_check": "",
        }
        data.update(overrides)
        return data

    def test_wizard_get_renders_all_six_accessible_steps_without_js(self):
        response = self.client.get(reverse("custom_trip_wizard"), {"destination": "dubai"})
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'data-wizard-step="1"')
        self.assertContains(response, 'data-wizard-step="6"')
        self.assertContains(response, "Cultural")
        self.assertContains(response, "Religious")
        self.assertContains(response, "custom_trip.js")
        self.assertContains(response, "checked")

    def test_wizard_post_persists_record_consent_and_minimal_email(self):
        with patch("lets_travel_core.views.notify_staff_of_enquiry") as mock_notify:
            response = self.client.post(
                reverse("custom_trip_wizard"),
                self._valid_post(travel_style=CustomTripEnquiry.TravelStyle.RELIGIOUS, marketing_consent="on"),
            )
        self.assertRedirects(response, reverse("enquiry_success"), fetch_redirect_response=False)
        enquiry = CustomTripEnquiry.objects.get()
        self.assertEqual(enquiry.travel_style, CustomTripEnquiry.TravelStyle.RELIGIOUS)
        self.assertTrue(enquiry.privacy_acknowledged)
        self.assertTrue(enquiry.marketing_consent)
        self.assertEqual(enquiry.consent_version, CONSENT_VERSION_CURRENT)
        self.assertEqual(list(enquiry.destinations.all()), [self.dubai])
        # Verify email notification does not leak customer message/phone/email
        mock_notify.assert_called_once()
        _, body = mock_notify.call_args[0]
        self.assertNotIn("+92 300 5550101", body)
        self.assertNotIn("amina@example.test", body)

    def test_wizard_rejects_missing_consent_honeypot_and_past_start_date(self):
        no_consent = self.client.post(reverse("custom_trip_wizard"), self._valid_post(privacy_acknowledged=""))
        self.assertEqual(no_consent.status_code, 400)
        self.assertContains(no_consent, "acknowledge our Privacy Policy", status_code=400)

        past_date = (timezone.localdate() - timedelta(days=2)).isoformat()
        end_date = (timezone.localdate() + timedelta(days=3)).isoformat()
        bad_date = self.client.post(reverse("custom_trip_wizard"), self._valid_post(travel_start_date=past_date, travel_end_date=end_date))
        self.assertEqual(bad_date.status_code, 400)
        self.assertContains(bad_date, "cannot be in the past", status_code=400)

        bot = self.client.post(reverse("custom_trip_wizard"), self._valid_post(website_check="spam"))
        self.assertEqual(bot.status_code, 400)
        self.assertEqual(CustomTripEnquiry.objects.count(), 0)

    def test_wizard_rate_limits_after_five_submissions(self):
        codes = [
            self.client.post(reverse("custom_trip_wizard"), {}).status_code
            for _ in range(6)
        ]
        self.assertEqual(codes, [400, 400, 400, 400, 400, 429])


class PackageAndUmrahValidityTests(TestCase):
    def setUp(self):
        self.client = Client(HTTP_HOST="localhost")
        self.uae = Country.objects.create(name="UAE", slug="uae")
        self.dubai = Destination.objects.create(name="Dubai", slug="dubai", country="UAE", country_record=self.uae)
        self.pkg = TourPackage.objects.create(
            title="Expired Quote Package",
            slug="expired-quote",
            destination="Dubai",
            short_description="Still visible package",
            description="Details available on request.",
            destination_page=self.dubai,
            price_from=125000,
            currency="PKR",
            validity_type="price_quote",
            validity_end=timezone.localdate() - timedelta(days=5),
        )
        self.pkg.countries.add(self.uae)

    def test_expired_price_keeps_package_public_as_price_on_request(self):
        self.assertTrue(self.pkg.has_expired_price)
        self.assertFalse(self.pkg.display_price_active)
        cat_resp = self.client.get(reverse("package_catalogue"))
        self.assertEqual(cat_resp.status_code, 200)
        self.assertContains(cat_resp, "Expired Quote Package")
        self.assertContains(cat_resp, "Price on Request")
        self.assertContains(cat_resp, "Price recheck required")
        self.assertNotContains(cat_resp, "125,000")

        det_resp = self.client.get(reverse("package_detail", args=[self.pkg.slug]))
        self.assertEqual(det_resp.status_code, 200)
        self.assertContains(det_resp, "previous quotation expired")

    def test_travel_dates_window_does_not_mark_price_expired(self):
        self.pkg.validity_type = "travel_dates"
        self.pkg.save(update_fields=["validity_type"])
        self.assertFalse(self.pkg.has_expired_price)
        self.assertTrue(self.pkg.display_price_active)

    def test_package_validity_model_and_database_reject_reversed_dates(self):
        self.pkg.validity_start = timezone.localdate() + timedelta(days=10)
        self.pkg.validity_end = timezone.localdate()
        with self.assertRaises(ValidationError):
            self.pkg.full_clean()

        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                TourPackage.objects.create(
                    title="Invalid Dates",
                    slug="invalid-dates",
                    destination="Dubai",
                    short_description="Invalid test",
                    description="Invalid test",
                    validity_start=timezone.localdate() + timedelta(days=10),
                    validity_end=timezone.localdate(),
                )

    def test_m2m_only_country_link_appears_on_country_detail(self):
        self.pkg.destination_page = None
        self.pkg.save(update_fields=["destination_page"])
        resp = self.client.get(reverse("country_detail", args=[self.uae.slug]))
        self.assertContains(resp, "Expired Quote Package")

    def test_umrah_excludes_past_departures_and_rejects_past_preferred_date(self):
        past_dep = UmrahDeparture.objects.create(departure_date=timezone.localdate() - timedelta(days=1), is_active=True)
        future_dep = UmrahDeparture.objects.create(departure_date=timezone.localdate() + timedelta(days=30), is_active=True)

        form_past = UmrahEnquiryForm(data=valid_data(UmrahEnquiryForm, {"umrah_departure": past_dep.pk}))
        self.assertFalse(form_past.is_valid())
        self.assertIn("umrah_departure", form_past.errors)

        form_pref_past = UmrahEnquiryForm(
            data=valid_data(UmrahEnquiryForm, {"preferred_departure_date": (timezone.localdate() - timedelta(days=3)).isoformat()})
        )
        self.assertFalse(form_pref_past.is_valid())
        self.assertIn("preferred_departure_date", form_pref_past.errors)

        form_future = UmrahEnquiryForm(data=valid_data(UmrahEnquiryForm, {"umrah_departure": future_dep.pk}))
        self.assertTrue(form_future.is_valid(), form_future.errors)

        page = self.client.get(reverse("umrah_enquiry"))
        self.assertEqual(page.status_code, 200)
        self.assertContains(page, "FAQs.")
        self.assertContains(page, future_dep.departure_date.strftime("%d %b %Y"))


class GalleryItineraryAndUploadTests(TestCase):
    def setUp(self):
        self.client = Client(HTTP_HOST="localhost")
        self.dest = Destination.objects.create(name="Skardu", slug="skardu", country="Pakistan", region=Destination.Region.PAKISTAN)
        self.pkg = TourPackage.objects.create(
            title="Skardu Journey", slug="skardu-journey", destination="Skardu",
            short_description="Test", description="Test", destination_page=self.dest,
        )

    def test_gallery_primary_flag_and_structured_itinerary_render(self):
        with TemporaryDirectory() as media_dir, override_settings(MEDIA_ROOT=media_dir):
            png = _make_png_bytes()
            TourPackageImage.objects.create(
                package=self.pkg, image=SimpleUploadedFile("a.png", png, content_type="image/png"),
                alt_text="Secondary image", source_url="https://example.test/a", licence_name="CC0",
                verified_on=date(2026, 12, 20), sort_order=0, is_primary=False,
            )
            TourPackageImage.objects.create(
                package=self.pkg, image=SimpleUploadedFile("b.png", png, content_type="image/png"),
                alt_text="Primary hero photo", source_url="https://example.test/b", licence_name="CC BY 4.0",
                source_creator="Test Photog", verified_on=date(2026, 12, 20), sort_order=5, is_primary=True,
            )
            TourPackageItineraryDay.objects.create(
                package=self.pkg, day_number=1, title="Arrival in Skardu", location="Skardu Valley", description="Transfer and rest."
            )
            self.assertEqual(self.pkg.primary_gallery_image.alt_text, "Primary hero photo")
            resp = self.client.get(reverse("package_detail", args=[self.pkg.slug]))
            self.assertContains(resp, "Primary hero photo")
            self.assertContains(resp, "Test Photog")
            self.assertContains(resp, "Day 1")
            self.assertContains(resp, "Arrival in Skardu")

    def test_upload_validation_blocks_fake_and_oversized_images(self):
        valid_png = SimpleUploadedFile("ok.png", _make_png_bytes(), content_type="image/png")
        validate_image_upload(valid_png)

        fake_png = SimpleUploadedFile("evil.png", b"<script>alert(1)</script>", content_type="image/png")
        with self.assertRaises(ValidationError):
            validate_image_upload(fake_png)

        bad_ext = SimpleUploadedFile("doc.svg", b"<svg></svg>", content_type="image/svg+xml")
        with self.assertRaises(ValidationError):
            validate_image_upload(bad_ext)

    def test_single_primary_inline_formset_rejects_duplicates(self):
        formset_cls = inlineformset_factory(
            Destination,
            DestinationImage,
            fields=("alt_text", "is_primary"),
            formset=SinglePrimaryInlineFormSet,
            extra=2,
        )
        data = {
            "gallery_images-TOTAL_FORMS": "2",
            "gallery_images-INITIAL_FORMS": "0",
            "gallery_images-MIN_NUM_FORMS": "0",
            "gallery_images-MAX_NUM_FORMS": "1000",
            "gallery_images-0-alt_text": "One",
            "gallery_images-0-is_primary": "on",
            "gallery_images-1-alt_text": "Two",
            "gallery_images-1-is_primary": "on",
        }
        fs = formset_cls(data, instance=self.dest)
        self.assertFalse(fs.is_valid())
        self.assertIn("Select only one primary image", str(fs.non_form_errors()))


class SeoAndConsentTests(TestCase):
    def setUp(self):
        self.client = Client(HTTP_HOST="localhost")
        self.country = Country.objects.create(name="UAE", slug="uae")
        self.dest = Destination.objects.create(name="Dubai", slug="dubai", country="UAE", country_record=self.country)
        self.inactive_dest = Destination.objects.create(name="Hidden", slug="hidden", country="UAE", country_record=self.country, is_active=False)
        self.pkg = TourPackage.objects.create(title="Dubai Explorer", slug="dubai-explorer", destination="Dubai", short_description="S", description="D", destination_page=self.dest)
        self.inactive_pkg = TourPackage.objects.create(title="Secret", slug="secret", destination="Dubai", short_description="S", description="D", is_active=False)

    def test_robots_and_sitemap_include_active_and_exclude_private(self):
        robots = self.client.get(reverse("robots_txt"))
        self.assertEqual(robots.status_code, 200)
        self.assertContains(robots, "Disallow: /enquiry/")
        self.assertContains(robots, "Sitemap:")

        sitemap = self.client.get(reverse("sitemap_xml"))
        self.assertEqual(sitemap.status_code, 200)
        self.assertContains(sitemap, reverse("custom_trip_wizard"))
        self.assertContains(sitemap, reverse("destination_detail", args=["dubai"]))
        self.assertContains(sitemap, reverse("package_detail", args=["dubai-explorer"]))
        self.assertNotContains(sitemap, reverse("enquiry_success"))
        self.assertNotContains(sitemap, "/hidden/")
        self.assertNotContains(sitemap, "/secret/")

    @override_settings(SITE_BASE_URL="https://www.letstravels.com")
    def test_official_domain_is_used_for_seo_and_business_identity(self):
        home = self.client.get(reverse("home"), HTTP_HOST="localhost")
        self.assertContains(
            home,
            '<link rel="canonical" href="https://www.letstravels.com/">',
        )
        self.assertContains(
            home,
            '<meta property="og:url" content="https://www.letstravels.com/">',
        )
        agency_schema = home.context["agency_schema"]
        self.assertEqual(agency_schema["url"], "https://www.letstravels.com")
        self.assertEqual(agency_schema["email"], "info@letstravels.com")
        self.assertEqual(agency_schema["telephone"], "+92 316 6011454")
        self.assertEqual(
            agency_schema["address"]["streetAddress"],
            "Office No. 505, Shayan Business Corner, PECHS Block 2",
        )
        self.assertEqual(
            agency_schema["contactPoint"][0]["telephone"],
            "+92 21 34550818",
        )
        self.assertContains(home, 'href="tel:+923166011454"')
        self.assertContains(home, 'href="mailto:info@letstravels.com"')
        self.assertContains(home, 'href="tel:+922134550818"')
        self.assertContains(home, 'href="https://wa.me/923166011454"')
        self.assertContains(home, "Office No. 505, Shayan Business Corner, PECHS Block 2")

        robots = self.client.get(reverse("robots_txt"))
        self.assertContains(
            robots,
            "Sitemap: https://www.letstravels.com/sitemap.xml",
        )
        sitemap = self.client.get(reverse("sitemap_xml"))
        self.assertContains(sitemap, "<loc>https://www.letstravels.com/</loc>")

    @override_settings(
        PREPEND_WWW=True,
        ALLOWED_HOSTS=["letstravels.com", "www.letstravels.com"],
    )
    def test_apex_host_redirects_to_canonical_www_host(self):
        response = self.client.get(
            reverse("robots_txt"),
            HTTP_HOST="letstravels.com",
        )
        self.assertEqual(response.status_code, 301)
        self.assertEqual(
            response["Location"],
            "http://www.letstravels.com/robots.txt",
        )

    def test_canonical_og_schema_and_noindex_pages(self):
        home = self.client.get(reverse("home"))
        self.assertContains(home, 'rel="canonical"')
        self.assertContains(home, 'property="og:image"')
        self.assertContains(home, 'name="twitter:card"')
        self.assertContains(home, "TravelAgency")

        dest = self.client.get(reverse("destination_detail", args=["dubai"]))
        self.assertContains(dest, "BreadcrumbList")

        success = self.client.get(reverse("enquiry_success"))
        self.assertContains(success, "noindex, nofollow")

    def test_service_form_requires_privacy_acknowledgement(self):
        form = FlightEnquiryForm(data=valid_data(FlightEnquiryForm, {"privacy_acknowledged": False}))
        self.assertFalse(form.is_valid())
        self.assertIn("privacy_acknowledged", form.errors)

    @override_settings(SITE_BASE_URL="https://letstravels.example")
    def test_configurable_base_url_controls_canonical_and_og_urls(self):
        home = self.client.get(reverse("home"), HTTP_HOST="localhost")
        self.assertContains(home, 'href="https://letstravels.example/"')
        self.assertContains(
            home,
            'https://letstravels.example/static/lets_travel_core/images/og-preview.png',
        )

    def test_public_error_pages_are_custom_and_noindex(self):
        missing = self.client.get("/definitely-missing-route/")
        self.assertEqual(missing.status_code, 404)
        self.assertContains(missing, "Page Not", status_code=404)
        self.assertContains(missing, "noindex, nofollow", status_code=404)

        from django.test import RequestFactory

        request = RequestFactory().get("/")
        bad_request = custom_400(request)
        forbidden = custom_403(request)
        self.assertEqual(bad_request.status_code, 400)
        self.assertEqual(forbidden.status_code, 403)


class BackupUtilityTests(TestCase):
    def test_backup_creates_unique_verified_snapshots_and_passes_restore_test(self):
        import sqlite3

        with TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            src_db = tmp_path / "source.sqlite3"
            conn = sqlite3.connect(str(src_db))
            conn.execute("CREATE TABLE sample (id INTEGER PRIMARY KEY, val TEXT)")
            conn.execute("INSERT INTO sample (val) VALUES ('ok')")
            conn.commit()
            conn.close()

            out_dir = tmp_path / "out"
            b1 = create_backup(output_dir=out_dir, verify_restore=True, db_path_override=src_db)
            b2 = create_backup(output_dir=out_dir, verify_restore=False, db_path_override=src_db)

            self.assertNotEqual(b1["backup_path"], b2["backup_path"])
            self.assertTrue(b1["restore_verified"])
            self.assertTrue(Path(b1["checksum_path"]).is_file())
            self.assertEqual(b1["total_rows"], 1)
