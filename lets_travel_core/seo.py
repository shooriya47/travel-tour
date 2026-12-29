"""SEO helpers: robots.txt, dynamic XML sitemap, and safe JSON-LD builders."""

from __future__ import annotations

from xml.sax.saxutils import escape

from django.http import HttpResponse
from django.urls import reverse

from .models import Country, Destination, TourPackage
from .queries import active_destinations_queryset, active_packages_queryset


def robots_txt(request):
    from django.conf import settings

    sitemap_url = (
        settings.SITE_BASE_URL.rstrip("/") + reverse("sitemap_xml")
        if getattr(settings, "SITE_BASE_URL", "")
        else request.build_absolute_uri(reverse("sitemap_xml"))
    )
    # The admin path is deliberately absent: robots.txt is public, so listing it
    # would reveal it. SecurityHeadersMiddleware sends X-Robots-Tag there instead.
    lines = [
        "User-agent: *",
        "Allow: /",
        "Disallow: /enquiry/",
        f"Sitemap: {sitemap_url}",
    ]
    return HttpResponse("\n".join(lines) + "\n", content_type="text/plain; charset=utf-8")


def _url_entry(loc: str, lastmod: str = "", changefreq: str = "weekly", priority: str = "0.7") -> str:
    parts = [f"  <url>", f"    <loc>{escape(loc)}</loc>"]
    if lastmod:
        parts.append(f"    <lastmod>{escape(lastmod)}</lastmod>")
    parts.append(f"    <changefreq>{changefreq}</changefreq>")
    parts.append(f"    <priority>{priority}</priority>")
    parts.append("  </url>")
    return "\n".join(parts)


def sitemap_xml(request):
    """XML sitemap containing strictly canonical, active, public pages."""
    entries: list[str] = []
    from django.conf import settings

    base_url = settings.SITE_BASE_URL.rstrip("/") if getattr(settings, "SITE_BASE_URL", "") else ""

    def absolute(path):
        return base_url + path if base_url else request.build_absolute_uri(path)

    static_routes = [
        ("home", "daily", "1.0"),
        ("destinations", "weekly", "0.9"),
        ("pakistan_tours", "weekly", "0.8"),
        ("international_tours", "weekly", "0.8"),
        ("country_index", "weekly", "0.8"),
        ("package_catalogue", "weekly", "0.9"),
        ("pakistan_packages", "weekly", "0.8"),
        ("international_packages", "weekly", "0.8"),
        ("custom_trip_wizard", "monthly", "0.8"),
        ("flight_enquiry", "monthly", "0.7"),
        ("visa_enquiry", "monthly", "0.7"),
        ("hotel_enquiry", "monthly", "0.7"),
        ("esim_enquiry", "monthly", "0.7"),
        ("umrah_enquiry", "weekly", "0.8"),
        ("travel_insurance_enquiry", "monthly", "0.6"),
        ("b2b_enquiry", "monthly", "0.6"),
        ("aviation_consultancy_enquiry", "monthly", "0.6"),
        ("privacy_policy", "yearly", "0.3"),
        ("terms_and_conditions", "yearly", "0.3"),
    ]
    for name, freq, prio in static_routes:
        entries.append(_url_entry(absolute(reverse(name)), changefreq=freq, priority=prio))

    for country in Country.objects.filter(is_active=True, destinations__is_active=True).distinct().order_by("name"):
        entries.append(
            _url_entry(
                absolute(reverse("country_detail", args=[country.slug])),
                changefreq="weekly",
                priority="0.7",
            )
        )

    for dest in active_destinations_queryset():
        entries.append(
            _url_entry(
                absolute(reverse("destination_detail", args=[dest.slug])),
                changefreq="weekly",
                priority="0.8",
            )
        )

    for pkg in active_packages_queryset():
        lastmod = pkg.updated_at.date().isoformat() if pkg.updated_at else ""
        entries.append(
            _url_entry(
                absolute(reverse("package_detail", args=[pkg.slug])),
                lastmod=lastmod,
                changefreq="weekly",
                priority="0.8",
            )
        )

    xml = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        + "\n".join(entries)
        + "\n</urlset>\n"
    )
    return HttpResponse(xml, content_type="application/xml; charset=utf-8")


def build_agency_schema(request, brand: dict) -> dict:
    """Verified-only TravelAgency JSON-LD schema (no fabricated ratings or offers)."""
    from django.conf import settings
    from django.core.exceptions import DisallowedHost

    try:
        origin = (
            settings.SITE_BASE_URL.rstrip("/")
            if getattr(settings, "SITE_BASE_URL", "")
            else request.build_absolute_uri("/")
        )
        logo_url = (
            settings.SITE_BASE_URL.rstrip("/")
            + "/static/lets_travel_core/images/logo-light-bg.png"
            if getattr(settings, "SITE_BASE_URL", "")
            else request.build_absolute_uri("/static/lets_travel_core/images/logo-light-bg.png")
        )
    except DisallowedHost:
        origin = getattr(settings, "SITE_BASE_URL", "") or "http://localhost/"
        logo_url = (
            getattr(settings, "SITE_BASE_URL", "").rstrip("/")
            + "/static/lets_travel_core/images/logo-light-bg.png"
            if getattr(settings, "SITE_BASE_URL", "")
            else "http://localhost/static/lets_travel_core/images/logo-light-bg.png"
        )
    return {
        "@context": "https://schema.org",
        "@type": "TravelAgency",
        "name": brand["name"],
        "url": origin,
        "logo": logo_url,
        "image": logo_url,
        "telephone": brand["phone_display"],
        "email": brand["email"],
        "slogan": brand["tagline"],
        "identifier": {
            "@type": "PropertyValue",
            "name": "Government licence number",
            "value": brand["license"],
        },
        "address": {
            "@type": "PostalAddress",
            "streetAddress": brand["street_address"],
            "addressLocality": brand["address_locality"],
            "addressCountry": brand["country_code"],
        },
        "contactPoint": [
            {
                "@type": "ContactPoint",
                "telephone": brand["landline_display"],
                "contactType": "customer service",
                "email": brand["email"],
            }
        ],
        "areaServed": "PK",
    }
