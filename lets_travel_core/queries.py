"""Canonical queryset helpers for Country, Destination, Package, and Umrah data."""

from django.db.models import Q
from django.utils import timezone

from .models import Country, Destination, TourPackage, UmrahDeparture, VisaCountry


def active_destinations_queryset():
    """Return active destinations belonging to active (or unlinked) countries."""
    return (
        Destination.objects.filter(is_active=True)
        .filter(Q(country_record__isnull=True) | Q(country_record__is_active=True))
        .select_related("country_record")
        .prefetch_related("gallery_images", "highlights")
        .order_by("-is_featured", "country_record__name", "name")
    )


def active_packages_queryset():
    """Return active packages with gallery, itinerary, and country relations prefetched."""
    return (
        TourPackage.objects.filter(is_active=True)
        .select_related("destination_page", "destination_page__country_record")
        .prefetch_related("countries", "gallery_images", "destination_page__gallery_images")
    )


def packages_for_country(country: Country):
    """Canonical Country -> TourPackage lookup (honors M2M countries + destination_page)."""
    return (
        active_packages_queryset()
        .filter(
            Q(countries=country)
            | Q(destination_page__country_record=country)
            | Q(
                destination_page__isnull=True,
                countries__isnull=True,
                destination__iexact=country.name,
            )
        )
        .distinct()
        .order_by("-is_featured", "-created_at")
    )


def packages_for_destination(destination: Destination):
    """Canonical Destination -> TourPackage lookup (honors FK + legacy unlinked text match)."""
    return (
        active_packages_queryset()
        .filter(
            Q(destination_page=destination)
            | Q(destination_page__isnull=True, destination__iexact=destination.name)
        )
        .distinct()
        .order_by("-is_featured", "-created_at")
    )


def packages_for_region(region: str):
    """Canonical region filter matching destination_page region, M2M country, or legacy category."""
    packages = active_packages_queryset()
    if region == Destination.Region.PAKISTAN:
        return (
            packages.filter(
                Q(destination_page__region=Destination.Region.PAKISTAN)
                | Q(countries__slug="pakistan")
                | Q(
                    category=TourPackage.Category.DOMESTIC,
                    destination_page__isnull=True,
                    countries__isnull=True,
                )
            )
            .distinct()
            .order_by("-is_featured", "title")
        )
    if region == Destination.Region.INTERNATIONAL:
        return (
            packages.filter(
                Q(destination_page__region=Destination.Region.INTERNATIONAL)
                | Q(countries__slug__in=Country.objects.exclude(slug="pakistan").values("slug"))
                | Q(
                    category=TourPackage.Category.INTERNATIONAL,
                    destination_page__isnull=True,
                    countries__isnull=True,
                )
            )
            .exclude(
                Q(destination_page__region=Destination.Region.PAKISTAN)
                | Q(countries__slug="pakistan")
            )
            .distinct()
            .order_by("-is_featured", "title")
        )
    return packages.order_by("-is_featured", "title")


def upcoming_umrah_departures_queryset():
    """Only active departures on or after today (evaluated dynamically at query time)."""
    return (
        UmrahDeparture.objects.filter(
            is_active=True,
            departure_date__gte=timezone.localdate(),
        )
        .select_related("package")
        .order_by("departure_date")
    )


def visa_directory_queryset():
    """Active visa countries in display order, with rates and official sources loaded."""
    return (
        VisaCountry.objects.filter(is_active=True)
        .prefetch_related("options", "content_sources")
        .order_by("sort_order", "country")
    )
