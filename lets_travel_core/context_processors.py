"""Shared verified business identity and SEO context available across all templates."""

from urllib.parse import quote

from django.conf import settings
from django.core.exceptions import DisallowedHost

from .brand import BUSINESS_IDENTITY
from .seo import build_agency_schema


# What the visitor is likely asking about, by page, for the WhatsApp buttons.
WHATSAPP_TOPICS = {
    "flight_enquiry": "a flight",
    "visa_enquiry": "visa help",
    "hotel_enquiry": "a hotel",
    "esim_enquiry": "a travel eSIM",
    "umrah_enquiry": "Umrah",
    "travel_insurance_enquiry": "travel insurance",
    "b2b_enquiry": "B2B services",
    "aviation_consultancy_enquiry": "aviation consultancy",
    "package_catalogue": "your tour packages",
    "pakistan_packages": "your Pakistan tour packages",
    "international_packages": "your international tour packages",
    "pakistan_tours": "a trip in Pakistan",
    "international_tours": "a trip abroad",
}


def whatsapp_page_url(request, base_url):
    """WhatsApp link with an opening message that matches the current page."""
    match = getattr(request, "resolver_match", None)
    topic = "planning a trip"
    if match:
        topic = WHATSAPP_TOPICS.get(match.url_name, topic)
        slug = match.kwargs.get("slug", "")
        if slug and match.url_name in ("destination_detail", "country_detail", "package_detail"):
            topic = f"a trip: {slug.replace('-', ' ').title()}"
    message = f"Assalam-o-Alaikum, I would like to ask about {topic}."
    return f"{base_url}?text={quote(message)}"


def site_context(request):
    brand = BUSINESS_IDENTITY.copy()
    try:
        canonical_url = (
            getattr(settings, "SITE_BASE_URL", "").rstrip("/") + request.path
            if getattr(settings, "SITE_BASE_URL", "")
            else request.build_absolute_uri(request.path)
        )
        default_og_image = (
            getattr(settings, "SITE_BASE_URL", "").rstrip("/")
            + "/static/lets_travel_core/images/og-preview.png"
            if getattr(settings, "SITE_BASE_URL", "")
            else request.build_absolute_uri("/static/lets_travel_core/images/og-preview.png")
        )
    except DisallowedHost:
        canonical_url = getattr(settings, "SITE_BASE_URL", "") or "http://localhost/"
        default_og_image = (
            getattr(settings, "SITE_BASE_URL", "").rstrip("/")
            + "/static/lets_travel_core/images/og-preview.png"
            if getattr(settings, "SITE_BASE_URL", "")
            else "http://localhost/static/lets_travel_core/images/og-preview.png"
        )
    return {
        "brand": brand,
        "whatsapp_page_url": whatsapp_page_url(request, brand["whatsapp_url"]),
        "canonical_url": canonical_url,
        "agency_schema": build_agency_schema(request, brand),
        "default_og_image": default_og_image,
    }
