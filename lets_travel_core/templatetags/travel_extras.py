import json

from django import template
from django.contrib.staticfiles.finders import find
from django.core.serializers.json import DjangoJSONEncoder
from django.utils.safestring import mark_safe

from lets_travel_core.security import is_safe_url

register = template.Library()

_JSON_LD_ESCAPES = {ord("<"): "\\u003C", ord(">"): "\\u003E", ord("&"): "\\u0026"}


@register.filter
def json_ld(value):
    """Render a dict as schema.org JSON-LD.

    Django's json_script outputs type="application/json", which search engines
    ignore as structured data. This uses the same escaping with the right type.
    """
    data = json.dumps(value, cls=DjangoJSONEncoder).translate(_JSON_LD_ESCAPES)
    return mark_safe(f'<script type="application/ld+json">{data}</script>')


@register.filter
def has_local_destination_photo(slug):
    if not slug:
        return False
    image_path = f"lets_travel_core/images/travel/destinations/{slug}"
    return bool(find(f"{image_path}-1200.webp") and find(f"{image_path}-1920.webp"))


@register.filter
def flag_path(country_code):
    """Static path of a country's flag, or blank when we have no file for that code."""
    code = str(country_code or "").strip().lower()
    path = f"lets_travel_core/images/flags/{code}.svg"
    return path if len(code) == 2 and code.isalpha() and find(path) else ""


@register.filter
def split_csv(value):
    """Split a comma-separated string into clean non-empty items."""
    if not value:
        return []
    return [part.strip() for part in str(value).split(",") if part.strip()]


@register.filter
def safe_url(value):
    """Return URL only if scheme is http/https or a safe local relative path."""
    if is_safe_url(value):
        return value.strip()
    return ""


@register.filter
def format_price(value):
    """Format Decimal prices cleanly (no .00 when whole number, with commas)."""
    if value is None or value == "":
        return ""
    try:
        num = float(value)
        if num.is_integer():
            return f"{int(num):,}"
        return f"{num:,.2f}"
    except (ValueError, TypeError):
        return str(value)


@register.filter
def star_string(value):
    """Render up to 5 crisp star symbols."""
    try:
        count = max(0, min(5, int(value)))
    except (ValueError, TypeError):
        return ""
    return "★" * count


@register.simple_tag
def breadcrumb_schema(request, *args):
    """Build BreadcrumbList JSON-LD dict from alternating name, url_or_path arguments."""
    from django.conf import settings

    items = []
    for idx in range(0, len(args) - 1, 2):
        name, target = args[idx], args[idx + 1]
        if getattr(settings, "SITE_BASE_URL", ""):
            url = settings.SITE_BASE_URL.rstrip("/") + (target or request.path)
        else:
            url = request.build_absolute_uri(target if target else request.path)
        items.append({
            "@type": "ListItem",
            "position": (idx // 2) + 1,
            "name": name,
            "item": url,
        })
    return {
        "@context": "https://schema.org",
        "@type": "BreadcrumbList",
        "itemListElement": items,
    }
