"""Security headers and lightweight response hardening middleware."""


class SecurityHeadersMiddleware:
    """Attach hardened CSP, Permissions-Policy, and cross-origin headers."""

    CONTENT_SECURITY_POLICY = (
        "default-src 'self'; "
        "script-src 'self'; "
        "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; "
        "font-src 'self' https://fonts.gstatic.com data:; "
        "img-src 'self' https: data:; "
        "connect-src 'self'; "
        "frame-ancestors 'none'; "
        "base-uri 'self'; "
        "form-action 'self'; "
        "object-src 'none';"
    )

    PERMISSIONS_POLICY = (
        "geolocation=(), microphone=(), camera=(), payment=(), usb=(), "
        "magnetometer=(), gyroscope=(), accelerometer=()"
    )

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)

        # Keep Django Admin functional without overly restricting admin inline assets
        from django.conf import settings
        admin_prefix = "/" + settings.ADMIN_URL.lstrip("/")
        if request.path.startswith(admin_prefix):
            # Keep staff pages out of search without advertising the path in robots.txt
            response["X-Robots-Tag"] = "noindex, nofollow"
        else:
            response.setdefault("Content-Security-Policy", self.CONTENT_SECURITY_POLICY)

        response.setdefault("Permissions-Policy", self.PERMISSIONS_POLICY)
        response.setdefault("X-Content-Type-Options", "nosniff")
        response.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        response.setdefault("Cross-Origin-Opener-Policy", "same-origin")

        # Hide server/framework fingerprinting headers if present
        if "Server" in response:
            del response["Server"]

        # Cache static assets aggressively in production (versioned via ManifestStaticFilesStorage)
        if request.path.startswith("/static/") and response.status_code == 200:
            response.setdefault("Cache-Control", "public, max-age=86400")

        return response
