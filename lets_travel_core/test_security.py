import os
import subprocess
import sys
from pathlib import Path
from unittest.mock import patch

from django.conf import settings
from django.test import Client, RequestFactory, TestCase, override_settings

from .security import get_client_ip


class SecurityRegressionTests(TestCase):
    def test_security_headers_and_script_csp(self):
        response = Client(HTTP_HOST="localhost").get("/")
        self.assertIn("Content-Security-Policy", response)
        self.assertNotIn("'unsafe-inline'", response["Content-Security-Policy"].split("script-src", 1)[1].split(";", 1)[0])
        for name in ("Permissions-Policy", "X-Content-Type-Options", "Referrer-Policy", "Cross-Origin-Opener-Policy"):
            self.assertIn(name, response)

    def test_allowed_host_and_csrf_rejection(self):
        self.assertEqual(Client(HTTP_HOST="invalid.example").get("/").status_code, 400)
        client = Client(HTTP_HOST="localhost", enforce_csrf_checks=True)
        self.assertEqual(client.post("/enquiry/submit/", {}).status_code, 403)

    @override_settings(SECURE_SSL_REDIRECT=True)
    def test_https_redirect(self):
        response = Client(HTTP_HOST="localhost").get("/")
        self.assertEqual(response.status_code, 301)
        self.assertTrue(response["Location"].startswith("https://"))

    @override_settings(SECURE_HSTS_SECONDS=3600, SECURE_HSTS_INCLUDE_SUBDOMAINS=True)
    def test_hsts_on_secure_response(self):
        response = Client(HTTP_HOST="localhost").get("/", secure=True)
        self.assertIn("max-age=3600", response["Strict-Transport-Security"])

    def test_production_proxy_headers_are_ignored_without_trusted_peer(self):
        request = RequestFactory().get("/", REMOTE_ADDR="198.51.100.9", HTTP_X_FORWARDED_FOR="203.0.113.1")
        with override_settings(IS_PRODUCTION=True, TRUSTED_PROXY_CIDRS=[]):
            self.assertEqual(get_client_ip(request), "198.51.100.9")

    def test_vercel_visitor_address_is_used_only_on_vercel(self):
        request = RequestFactory().get("/", REMOTE_ADDR="127.0.0.1", HTTP_X_REAL_IP="203.0.113.7")
        with override_settings(IS_PRODUCTION=True, TRUSTED_PROXY_CIDRS=[]):
            with patch.dict(os.environ, {"VERCEL": "1"}):
                self.assertEqual(get_client_ip(request), "203.0.113.7")
            with patch.dict(os.environ, {"VERCEL": ""}):
                self.assertEqual(get_client_ip(request), "127.0.0.1")

    def test_proxy_chain_uses_configured_trusted_network(self):
        request = RequestFactory().get("/", REMOTE_ADDR="10.0.0.2", HTTP_X_FORWARDED_FOR="203.0.113.5, 10.0.0.1")
        with override_settings(IS_PRODUCTION=True, TRUSTED_PROXY_CIDRS=["10.0.0.0/8"]):
            self.assertEqual(get_client_ip(request), "203.0.113.5")

    def test_production_missing_secret_is_rejected(self):
        env = os.environ.copy()
        env.update({"DJANGO_SETTINGS_MODULE": "travel_config.settings", "DJANGO_ENV": "production", "DJANGO_DEBUG": "False", "DJANGO_SECRET_KEY": "", "DJANGO_ALLOWED_HOSTS": "localhost", "DJANGO_CSRF_TRUSTED_ORIGINS": "https://localhost", "EMAIL_HOST": "smtp.invalid", "ENQUIRY_NOTIFICATION_EMAIL": "notify@example.invalid"})
        result = subprocess.run([sys.executable, "-c", "import travel_config.settings"], cwd=settings.BASE_DIR, env=env, capture_output=True, text=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("DJANGO_SECRET_KEY", result.stderr)
        self.assertNotIn("DJANGO_SECRET_KEY=", result.stderr)

    def test_production_rejects_debug_and_wildcard_hosts(self):
        for overrides, expected in (({"DJANGO_DEBUG": "True", "DJANGO_ALLOWED_HOSTS": "localhost"}, "DJANGO_DEBUG=False"), ({"DJANGO_DEBUG": "False", "DJANGO_ALLOWED_HOSTS": "*"}, "wildcard hosts")):
            env = os.environ.copy()
            env.update({"DJANGO_SETTINGS_MODULE": "travel_config.settings", "DJANGO_ENV": "production", "DJANGO_SECRET_KEY": "synthetic-test-key-only-1234567890-abcdef", "DJANGO_CSRF_TRUSTED_ORIGINS": "https://localhost", "EMAIL_HOST": "smtp.invalid", "ENQUIRY_NOTIFICATION_EMAIL": "notify@example.invalid"})
            env.update(overrides)
            result = subprocess.run([sys.executable, "-c", "import travel_config.settings"], cwd=settings.BASE_DIR, env=env, capture_output=True, text=True)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn(expected, result.stderr)

    def test_upload_and_request_limits_are_configured(self):
        self.assertEqual(settings.DATA_UPLOAD_MAX_MEMORY_SIZE, 2 * 1024 * 1024)
        self.assertEqual(settings.FILE_UPLOAD_MAX_MEMORY_SIZE, 2 * 1024 * 1024)

    def test_production_cache_is_shared_backed_by_environment(self):
        env = os.environ.copy()
        env.update({
            "DJANGO_SETTINGS_MODULE": "travel_config.settings",
            "DJANGO_ENV": "production",
            "DJANGO_DEBUG": "False",
            "DJANGO_SECRET_KEY": "synthetic-test-key-only-1234567890-abcdef",
            "DJANGO_ALLOWED_HOSTS": "localhost",
            "DJANGO_CSRF_TRUSTED_ORIGINS": "https://localhost",
            "EMAIL_HOST": "smtp.invalid",
            "ENQUIRY_NOTIFICATION_EMAIL": "notify@example.invalid",
        })
        env.pop("DJANGO_CACHE_BACKEND", None)
        result = subprocess.run(
            [sys.executable, "-c", "import travel_config.settings"],
            cwd=settings.BASE_DIR,
            env=env,
            capture_output=True,
            text=True,
        )
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("DJANGO_CACHE_BACKEND", result.stderr)

    def test_template_and_static_entry_points_exist(self):
        self.assertTrue((settings.BASE_DIR / "lets_travel_core/static/lets_travel_core/style.css").is_file())
        self.assertTrue((settings.BASE_DIR / "lets_travel_core/static/lets_travel_core/main.js").is_file())
        self.assertTrue((settings.BASE_DIR / "lets_travel_core/templates/lets_travel_core/500.html").is_file())
