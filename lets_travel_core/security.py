"""Rate limiting, safe URL checks, upload validation, and enquiry helpers."""

import hashlib
import ipaddress
import logging
import os
import smtplib
import time
from io import BytesIO
from pathlib import Path
from urllib.parse import urlparse

from django.conf import settings
from django.core.cache import cache
from django.core.exceptions import ValidationError
from django.core.mail import send_mail
from django.template import TemplateDoesNotExist, TemplateSyntaxError
from django.template.loader import render_to_string
from PIL import Image, UnidentifiedImageError

from .brand import BUSINESS_IDENTITY

logger = logging.getLogger("lets_travel_core.security")

ALLOWED_IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp", ".avif"}
ALLOWED_IMAGE_FORMATS = {"JPEG", "PNG", "WEBP", "AVIF"}
MAX_IMAGE_UPLOAD_BYTES = 2 * 1024 * 1024  # 2 MiB


def get_client_ip(request) -> str:
    """Return client IP safely without blindly trusting spoofed headers."""
    if getattr(settings, "IS_PRODUCTION", False):
        # Vercel sets X-Real-IP itself and discards any value the visitor sends.
        # Without it, every visitor would share one proxy address and one rate limit.
        if os.environ.get("VERCEL"):
            try:
                return str(ipaddress.ip_address(request.META.get("HTTP_X_REAL_IP", "").strip()))
            except ValueError:
                pass
        peer = request.META.get("REMOTE_ADDR", "unknown")
        trusted_networks = getattr(settings, "TRUSTED_PROXY_CIDRS", [])
        try:
            peer_ip = ipaddress.ip_address(peer)
            is_trusted_proxy = any(
                peer_ip in ipaddress.ip_network(network) for network in trusted_networks
            )
        except ValueError:
            is_trusted_proxy = False
        forwarded = request.META.get("HTTP_X_FORWARDED_FOR", "")
        if forwarded and is_trusted_proxy:
            chain = [part.strip() for part in forwarded.split(",") if part.strip()] + [peer]
            for candidate in reversed(chain):
                try:
                    candidate_ip = ipaddress.ip_address(candidate)
                except ValueError:
                    continue
                if not any(
                    candidate_ip in ipaddress.ip_network(network)
                    for network in trusted_networks
                ):
                    return str(candidate_ip)
            return peer
    return request.META.get("REMOTE_ADDR", "unknown")


def is_rate_limited(request, scope: str, limit: int = 5, window_seconds: int = 600) -> bool:
    """Cache-backed per-IP throttle returning True when caller exceeds `limit`."""
    ip = get_client_ip(request)
    ip_hash = hashlib.sha256(ip.encode("utf-8")).hexdigest()[:16]
    key = f"rl:{scope}:{ip_hash}"

    now = int(time.time())
    bucket = cache.get(key)
    if not bucket or now - bucket["start"] >= window_seconds:
        cache.set(key, {"start": now, "count": 1}, timeout=window_seconds)
        return False

    bucket["count"] += 1
    remaining = max(1, window_seconds - (now - bucket["start"]))
    cache.set(key, bucket, timeout=remaining)

    if bucket["count"] > limit:
        logger.warning("Rate limit exceeded for scope=%s ip_hash=%s", scope, ip_hash)
        return True
    return False


def is_safe_url(url: str) -> bool:
    """Allow only http/https absolute URLs or safe local relative paths."""
    if not url:
        return False
    url = url.strip()
    if url.startswith("/") and not url.startswith("//"):
        return True
    parsed = urlparse(url)
    return parsed.scheme in {"http", "https"} and bool(parsed.netloc)


def validate_image_upload(uploaded_file) -> None:
    """Validate uploaded image extension, size, and real binary content via Pillow."""
    if not uploaded_file:
        return
    if uploaded_file.size > MAX_IMAGE_UPLOAD_BYTES:
        raise ValidationError("Image file must be 2 MB or smaller.")
    ext = Path(uploaded_file.name).suffix.lower()
    if ext not in ALLOWED_IMAGE_EXTENSIONS:
        raise ValidationError(
            "Unsupported image format. Upload JPG, PNG, WebP, or AVIF files only."
        )
    pos = uploaded_file.tell() if hasattr(uploaded_file, "tell") else 0
    try:
        raw = uploaded_file.read()
        with Image.open(BytesIO(raw)) as img:
            fmt = (img.format or "").upper()
            img.verify()
        if fmt not in ALLOWED_IMAGE_FORMATS:
            raise ValidationError("Uploaded file is not a valid supported image.")
    except (UnidentifiedImageError, OSError) as exc:
        raise ValidationError("Uploaded file could not be verified as a valid image.") from exc
    finally:
        if hasattr(uploaded_file, "seek"):
            uploaded_file.seek(pos)


def notify_staff_of_enquiry(subject: str, body: str) -> None:
    """Send minimal staff notification email without breaking the visitor response."""
    if not getattr(settings, "SMTP_EMAIL_ENABLED", False):
        return
    recipient = getattr(settings, "ENQUIRY_NOTIFICATION_EMAIL", "").strip()
    if not recipient:
        logger.error("No enquiry notification recipient is configured; staff email was not sent.")
        return
    _send_branded_enquiry_email(
        subject=subject,
        recipient=recipient,
        text_template="lets_travel_core/emails/staff_enquiry.txt",
        html_template="lets_travel_core/emails/staff_enquiry.html",
        context={"subject": subject, "message": body},
        purpose="staff enquiry notification",
    )


def send_customer_enquiry_confirmation(
    recipient: str, enquiry_reference: int, enquiry_type: str
) -> None:
    """Send a non-promotional receipt only when the visitor supplied an email."""
    if not recipient or not recipient.strip():
        return
    _send_branded_enquiry_email(
        subject=f"We received your {enquiry_type.lower()} enquiry (#{enquiry_reference})",
        recipient=recipient.strip(),
        text_template="lets_travel_core/emails/customer_enquiry_confirmation.txt",
        html_template="lets_travel_core/emails/customer_enquiry_confirmation.html",
        context={
            "enquiry_reference": enquiry_reference,
            "enquiry_type": enquiry_type,
        },
        purpose="customer enquiry confirmation",
    )


def _send_branded_enquiry_email(
    subject: str,
    recipient: str,
    text_template: str,
    html_template: str,
    context: dict,
    purpose: str,
) -> None:
    email_context = {
        "brand": BUSINESS_IDENTITY,
        "site_url": getattr(settings, "SITE_BASE_URL", "")
        or BUSINESS_IDENTITY["website"],
        **context,
    }
    try:
        send_mail(
            subject=subject,
            message=render_to_string(text_template, email_context),
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=[recipient],
            fail_silently=False,
            html_message=render_to_string(html_template, email_context),
        )
    except (
        OSError,
        smtplib.SMTPException,
        TemplateDoesNotExist,
        TemplateSyntaxError,
        UnicodeError,
        ValueError,
    ):
        logger.exception("Failed to send %s email", purpose)
