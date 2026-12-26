"""Shared verified business identity and SEO context available across all templates."""

from django.conf import settings
from django.core.exceptions import DisallowedHost

from .brand import BUSINESS_IDENTITY
from .seo import build_agency_schema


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
        "canonical_url": canonical_url,
        "agency_schema": build_agency_schema(request, brand),
        "default_og_image": default_og_image,
    }
