import smtplib
from unittest.mock import patch

from django.core import mail
from django.test import TestCase, override_settings
from django.urls import reverse

from .forms import (
    AviationConsultancyEnquiryForm, B2BEnquiryForm, ESimEnquiryForm,
    FlightEnquiryForm, HotelEnquiryForm, TravelEnquiryForm,
    TravelInsuranceEnquiryForm, UmrahEnquiryForm, VisaEnquiryForm,
)
from .security import notify_staff_of_enquiry
from .test_forms import valid_data
from .models import (
    AviationConsultancyEnquiry, B2BEnquiry, ESimEnquiry, FlightEnquiry,
    HotelEnquiry, TravelEnquiry, TravelInsuranceEnquiry, UmrahEnquiry, VisaEnquiry,
)


class EnquiryWorkflowTests(TestCase):
    def test_each_service_post_persists_and_redirects_to_success(self):
        cases = [
            ("submit_enquiry", TravelEnquiryForm, TravelEnquiry),
            ("flight_enquiry", FlightEnquiryForm, FlightEnquiry),
            ("visa_enquiry", VisaEnquiryForm, VisaEnquiry),
            ("hotel_enquiry", HotelEnquiryForm, HotelEnquiry),
            ("esim_enquiry", ESimEnquiryForm, ESimEnquiry),
            ("umrah_enquiry", UmrahEnquiryForm, UmrahEnquiry),
            ("travel_insurance_enquiry", TravelInsuranceEnquiryForm, TravelInsuranceEnquiry),
            ("b2b_enquiry", B2BEnquiryForm, B2BEnquiry),
            ("aviation_consultancy_enquiry", AviationConsultancyEnquiryForm, AviationConsultancyEnquiry),
        ]
        for url_name, form_class, model in cases:
            with self.subTest(url=url_name):
                response = self.client.post(reverse(url_name), valid_data(form_class), HTTP_HOST="localhost")
                self.assertRedirects(response, reverse("enquiry_success"), fetch_redirect_response=False)
                self.assertEqual(model.objects.count(), 1)

    def test_invalid_service_post_renders_errors_without_saving(self):
        response = self.client.post(reverse("flight_enquiry"), {}, HTTP_HOST="localhost")
        self.assertEqual(response.status_code, 400)
        self.assertContains(response, "Please correct the highlighted fields", status_code=400)
        self.assertEqual(FlightEnquiry.objects.count(), 0)

    @override_settings(
        SMTP_EMAIL_ENABLED=True,
        ENQUIRY_NOTIFICATION_EMAIL="staff@example.test",
        DEFAULT_FROM_EMAIL="travel@example.test",
        MAILERS={"default": {"BACKEND": "django.core.mail.backends.locmem.EmailBackend"}},
    )
    def test_staff_notification_uses_local_memory_mail_backend(self):
        notify_staff_of_enquiry("Test enquiry", "Test body")
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to, ["staff@example.test"])
        self.assertIn("Test body", mail.outbox[0].body)
        self.assertEqual(mail.outbox[0].alternatives[0][1], "text/html")

    @override_settings(SMTP_EMAIL_ENABLED=True, ENQUIRY_NOTIFICATION_EMAIL="staff@example.test")
    @patch(
        "lets_travel_core.security.send_mail",
        side_effect=smtplib.SMTPException("test mail failure"),
    )
    def test_staff_mail_failure_does_not_propagate(self, mocked_send):
        notify_staff_of_enquiry("Test enquiry", "Test body")
        mocked_send.assert_called_once()

    @override_settings(
        SMTP_EMAIL_ENABLED=True,
        ENQUIRY_NOTIFICATION_EMAIL="staff@example.test",
        DEFAULT_FROM_EMAIL="travel@example.test",
        MAILERS={"default": {"BACKEND": "django.core.mail.backends.locmem.EmailBackend"}},
    )
    def test_valid_customer_enquiry_sends_staff_and_receipt_emails(self):
        data = valid_data(
            TravelEnquiryForm,
            {"email": "traveller@example.test"},
        )
        response = self.client.post(reverse("submit_enquiry"), data)
        self.assertRedirects(
            response,
            reverse("enquiry_success"),
            fetch_redirect_response=False,
        )
        self.assertEqual([message.to for message in mail.outbox], [
            ["staff@example.test"],
            ["traveller@example.test"],
        ])
        self.assertIn("not a booking", mail.outbox[1].body.lower())
        self.assertIn("not a booking", mail.outbox[1].alternatives[0][0].lower())

    @override_settings(
        SMTP_EMAIL_ENABLED=True,
        ENQUIRY_NOTIFICATION_EMAIL="staff@example.test",
        DEFAULT_FROM_EMAIL="travel@example.test",
        MAILERS={"default": {"BACKEND": "django.core.mail.backends.locmem.EmailBackend"}},
    )
    def test_optional_blank_customer_email_does_not_send_a_receipt(self):
        response = self.client.post(
            reverse("submit_enquiry"),
            valid_data(TravelEnquiryForm),
        )
        self.assertRedirects(
            response,
            reverse("enquiry_success"),
            fetch_redirect_response=False,
        )
        self.assertEqual(len(mail.outbox), 1)

    @override_settings(CACHES={"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache", "LOCATION": "rate-limit-tests"}})
    def test_rate_limit_blocks_requests_after_limit(self):
        from django.test import RequestFactory
        from django.core.cache import cache
        from .security import is_rate_limited
        cache.clear()
        request = RequestFactory().get("/", REMOTE_ADDR="192.0.2.12")
        self.assertFalse(is_rate_limited(request, "test", limit=2, window_seconds=60))
        self.assertFalse(is_rate_limited(request, "test", limit=2, window_seconds=60))
        self.assertTrue(is_rate_limited(request, "test", limit=2, window_seconds=60))
