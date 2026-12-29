from datetime import date

from django.core.exceptions import ValidationError
from django.db.models import Prefetch, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.utils.text import slugify
from django.views.decorators.http import require_POST

from .forms import (
    AviationConsultancyEnquiryForm,
    B2BEnquiryForm,
    CustomTripEnquiryForm,
    ESimEnquiryForm,
    FlightEnquiryForm,
    HotelEnquiryForm,
    TravelEnquiryForm,
    TravelInsuranceEnquiryForm,
    UmrahEnquiryForm,
    VisaEnquiryForm,
)
from .models import (
    Country,
    CustomerReview,
    CustomTripEnquiry,
    Destination,
    TourPackage,
    UmrahEnquiry,
    VisaCountry,
    VisaEnquiry,
)
from .queries import (
    active_destinations_queryset,
    active_packages_queryset,
    packages_for_country,
    packages_for_destination,
    packages_for_region,
    upcoming_umrah_departures_queryset,
    visa_directory_queryset,
)
from .security import (
    is_rate_limited,
    notify_staff_of_enquiry,
    send_customer_enquiry_confirmation,
)


def _home_context(enquiry_form=None):
    """Build optimized homepage context using canonical querysets (zero N+1)."""
    featured_packages = active_packages_queryset().filter(is_featured=True)[:6]
    pakistan_destinations = (
        active_destinations_queryset()
        .filter(region=Destination.Region.PAKISTAN)[:8]
    )
    international_destinations = (
        active_destinations_queryset()
        .filter(region=Destination.Region.INTERNATIONAL)[:8]
    )
    visa_countries = visa_directory_queryset()[:8]
    umrah_departures = upcoming_umrah_departures_queryset()[:3]
    approved_reviews = CustomerReview.objects.filter(is_approved=True)[:6]

    finder_destinations = Destination.objects.filter(is_active=True).order_by("name")
    finder_countries = sorted(
        set(Country.objects.filter(is_active=True).exclude(name__iexact="Pakistan").values_list("name", flat=True))
        | set(VisaCountry.objects.filter(is_active=True).values_list("country", flat=True))
    )

    return {
        "company_name": "Let's Travel & Tours",
        "finder_destinations": finder_destinations,
        "finder_styles": CustomTripEnquiry.TravelStyle.choices,
        "finder_rooms": UmrahEnquiry.RoomSharing.choices,
        "finder_purposes": VisaEnquiry.TravelPurpose.choices,
        "finder_countries": finder_countries,
        "today": timezone.localdate().isoformat(),
        "featured_packages": featured_packages,
        "pakistan_destinations": pakistan_destinations,
        "international_destinations": international_destinations,
        "visa_countries": visa_countries,
        "umrah_departures": umrah_departures,
        "approved_reviews": approved_reviews,
        "enquiry_form": enquiry_form or TravelEnquiryForm(),
    }


def _rate_limited_response(request, scope):
    return render(
        request,
        "lets_travel_core/429.html",
        {"scope": scope},
        status=429,
    )


def _minimal_staff_email(label: str, enquiry) -> tuple[str, str]:
    """Compose a privacy-conscious email pointing staff to Django Admin."""
    subject = f"New {label} Enquiry (#{enquiry.pk})"
    body = (
        f"A new {label.lower()} enquiry (#{enquiry.pk}) has been received.\n\n"
        f"Please sign in to Django Admin to review the full request safely."
    )
    return subject, body


def _send_enquiry_emails(label: str, enquiry) -> None:
    subject, body = _minimal_staff_email(label, enquiry)
    notify_staff_of_enquiry(subject, body)
    send_customer_enquiry_confirmation(
        getattr(enquiry, "email", ""),
        enquiry.pk,
        label,
    )


# ==========================================
# HOME PAGE
# ==========================================

def home(request):
    return render(request, "lets_travel_core/home.html", _home_context())


# ==========================================
# GENERAL CUSTOMER ENQUIRY
# ==========================================

@require_POST
def submit_enquiry(request):
    if is_rate_limited(request, "general", limit=5, window_seconds=600):
        return _rate_limited_response(request, "general enquiry")

    form = TravelEnquiryForm(request.POST)
    if form.is_valid():
        enquiry = form.save()
        _send_enquiry_emails(enquiry.get_service_display(), enquiry)
        return redirect("enquiry_success")

    return render(
        request,
        "lets_travel_core/home.html",
        _home_context(enquiry_form=form),
        status=400,
    )


# ==========================================
# CUSTOM TRIP 6-STEP WIZARD (/plan-your-trip/)
# ==========================================

def _custom_trip_context(form):
    active_dests = list(active_destinations_queryset())
    pakistan_dests = [d for d in active_dests if d.region == Destination.Region.PAKISTAN]
    international_dests = [d for d in active_dests if d.region != Destination.Region.PAKISTAN]

    # Map field errors to wizard steps so JS jumps straight to the first error step.
    step_fields = {
        1: ("destinations", "destination_details"),
        2: ("travel_start_date", "travel_end_date", "date_flexibility"),
        3: ("number_of_adults", "number_of_children", "number_of_infants", "number_of_rooms", "room_requirements"),
        4: ("travel_style",),
        5: ("budget_amount", "budget_currency"),
        6: ("full_name", "email", "phone", "additional_requests", "privacy_acknowledged", "marketing_consent", "website_check"),
    }
    initial_step = 1
    if form.errors:
        for step_num, fields in step_fields.items():
            if any(name in form.errors for name in fields):
                initial_step = step_num
                break

    selected_dest_ids = set()
    if form.is_bound:
        selected_dest_ids = {str(v) for v in form.data.getlist("destinations")}
    elif form.initial.get("destinations"):
        selected_dest_ids = {str(v) for v in form.initial["destinations"]}

    return {
        "form": form,
        "pakistan_destinations": pakistan_dests,
        "international_destinations": international_dests,
        "selected_dest_ids": selected_dest_ids,
        "initial_step": initial_step,
        "currency_presets": ("PKR", "USD", "AED", "SAR", "GBP", "EUR"),
    }


def custom_trip_wizard(request):
    status_code = 200
    if request.method == "POST":
        if is_rate_limited(request, "custom_trip", limit=5, window_seconds=600):
            return _rate_limited_response(request, "custom trip")

        form = CustomTripEnquiryForm(request.POST)
        if form.is_valid():
            enquiry = form.save()
            _send_enquiry_emails("Custom Trip", enquiry)
            return redirect("enquiry_success")
        status_code = 400
    else:
        initial = {}
        preselect = request.GET.get("destination", "").strip()
        if preselect:
            dest = Destination.objects.filter(slug=preselect, is_active=True).first()
            if dest:
                initial["destinations"] = [str(dest.pk)]
        style = request.GET.get("style", "").strip().lower()
        if style in CustomTripEnquiry.TravelStyle.values:
            initial["travel_style"] = style
        form = CustomTripEnquiryForm(initial=initial)

    return render(
        request,
        "lets_travel_core/plan_your_trip.html",
        _custom_trip_context(form),
        status=status_code,
    )


# ==========================================
# ENQUIRY SUCCESS, LEGAL & ERROR PAGES
# ==========================================

def enquiry_success(request):
    return render(request, "lets_travel_core/enquiry_success.html")


def privacy_policy(request):
    return render(request, "lets_travel_core/privacy_policy.html")


def terms_and_conditions(request):
    return render(request, "lets_travel_core/terms_and_conditions.html")


def custom_404(request, exception=None):
    return render(request, "lets_travel_core/404.html", status=404)


def custom_400(request, exception=None):
    return render(request, "lets_travel_core/400.html", status=400)


def custom_403(request, exception=None):
    return render(request, "lets_travel_core/403.html", status=403)


def custom_500(request):
    return render(request, "lets_travel_core/500.html", status=500)


# ==========================================
# DESTINATION DISCOVERY & COUNTRY BROWSING
# ==========================================

def _catalogue_context(request, fixed_region=""):
    destination_qs = active_destinations_queryset()
    selected_region = fixed_region or request.GET.get("region", "").strip().lower()
    selected_country = request.GET.get("country", "").strip().lower()
    selected_category = request.GET.get("category", "").strip().lower()
    query = request.GET.get("q", "").strip()[:100]
    valid_regions = {choice[0] for choice in Destination.Region.choices}
    valid_categories = {choice[0] for choice in Destination.Category.choices}
    package_categories = {choice[0] for choice in TourPackage.Category.choices}
    package_category = ""

    if selected_category not in valid_categories:
        if selected_category in package_categories:
            package_category = selected_category
        selected_category = ""

    if selected_region not in valid_regions:
        selected_region = ""
    if selected_region:
        destination_qs = destination_qs.filter(region=selected_region)
    if selected_country:
        destination_qs = destination_qs.filter(
            Q(country_record__slug=selected_country)
            | Q(country__iexact=selected_country.replace("-", " "))
        )
    if selected_category:
        destination_qs = destination_qs.filter(category=selected_category)
    if query:
        destination_qs = destination_qs.filter(
            Q(name__icontains=query)
            | Q(city__icontains=query)
            | Q(country__icontains=query)
            | Q(region_label__icontains=query)
            | Q(short_description__icontains=query)
        )

    destination_list = list(destination_qs)
    pakistan_destinations = [d for d in destination_list if d.region == Destination.Region.PAKISTAN]
    international_destinations = [d for d in destination_list if d.region == Destination.Region.INTERNATIONAL]

    package_qs = packages_for_region(selected_region)
    if selected_country:
        package_qs = package_qs.filter(
            Q(countries__slug=selected_country)
            | Q(destination_page__country_record__slug=selected_country)
            | Q(destination_page__country__iexact=selected_country.replace("-", " "))
        )
    if package_category:
        package_qs = package_qs.filter(category=package_category)
    if query:
        package_qs = package_qs.filter(
            Q(title__icontains=query)
            | Q(destination__icontains=query)
            | Q(short_description__icontains=query)
            | Q(cities__icontains=query)
        )
    packages = list(package_qs.distinct().order_by("-is_featured", "-created_at"))

    countries = (
        Country.objects.filter(is_active=True, destinations__is_active=True)
        .distinct()
        .order_by("name")
    )
    return {
        "destinations": destination_list,
        "pakistan_destinations": pakistan_destinations,
        "international_destinations": international_destinations,
        "packages": packages,
        "countries": countries,
        "destination_countries": countries,
        "selected_region": selected_region,
        "selected_country": selected_country,
        "selected_category": selected_category,
        "selected_package_category": package_category,
        "search_query": query,
        "region_choices": Destination.Region.choices,
        "category_choices": Destination.Category.choices,
        "package_categories": sorted({p.category for p in packages if p.category}),
        "package_destinations": sorted({p.destination.strip() for p in packages if p.destination.strip()}),
    }


def destinations(request):
    return render(request, "lets_travel_core/destinations.html", _catalogue_context(request))


def pakistan_tours(request):
    return render(
        request,
        "lets_travel_core/destinations.html",
        _catalogue_context(request, Destination.Region.PAKISTAN),
    )


def international_tours(request):
    return render(
        request,
        "lets_travel_core/destinations.html",
        _catalogue_context(request, Destination.Region.INTERNATIONAL),
    )


def country_index(request):
    countries = (
        Country.objects.filter(is_active=True, destinations__is_active=True)
        .distinct()
        .prefetch_related(
            Prefetch(
                "destinations",
                queryset=active_destinations_queryset(),
                to_attr="active_destinations",
            ),
            "flag_asset",
        )
        .order_by("name")
    )
    return render(request, "lets_travel_core/country_index.html", {"countries": countries})


def country_detail(request, slug):
    country = get_object_or_404(
        Country.objects.prefetch_related("flag_asset", "content_sources"),
        slug=slug,
        is_active=True,
    )
    destinations_for_country = list(
        active_destinations_queryset().filter(country_record=country)
    )
    packages = list(packages_for_country(country))
    return render(
        request,
        "lets_travel_core/country_detail.html",
        {"country": country, "destinations": destinations_for_country, "packages": packages},
    )


def destination_detail(request, slug):
    destination = get_object_or_404(
        Destination.objects.select_related("country_record")
        .prefetch_related("gallery_images", "highlights", "content_sources")
        .filter(Q(country_record__isnull=True) | Q(country_record__is_active=True)),
        slug=slug,
        is_active=True,
    )
    packages = list(packages_for_destination(destination))

    # Four other places: the same country first, then the same region.
    others = list(active_destinations_queryset().exclude(pk=destination.pk).filter(region=destination.region))
    others.sort(key=lambda place: (place.country != destination.country, place.category != destination.category))
    return render(
        request,
        "lets_travel_core/destination_detail.html",
        {"destination": destination, "packages": packages, "related_destinations": others[:4]},
    )


# ==========================================
# TOUR PACKAGE CATALOGUE & DETAIL
# ==========================================

def package_detail(request, slug):
    package = get_object_or_404(
        active_packages_queryset().prefetch_related("itinerary_days", "content_sources"),
        slug=slug,
    )
    related_packages = list(
        active_packages_queryset().exclude(pk=package.pk)[:3]
    )
    return render(
        request,
        "lets_travel_core/package_detail.html",
        {
            "package": package,
            "related_packages": related_packages,
            "itinerary_days": list(package.itinerary_days.all()),
            "gallery_images": list(package.gallery_images.all()),
            "content_sources": list(package.content_sources.all()),
        },
    )


def _package_catalogue_context(request, region=""):
    base_qs = packages_for_region(region)
    packages = base_qs
    active_categories = set(packages.values_list("category", flat=True).distinct())
    selected_category = request.GET.get("category", "").strip().lower()
    valid_categories = {value for value, _ in TourPackage.Category.choices}
    if selected_category not in valid_categories:
        selected_category = ""
    selected_country = request.GET.get("country", "").strip().lower()
    selected_destination = request.GET.get("destination", "").strip().lower()
    query = request.GET.get("q", "").strip()[:100]

    if selected_category:
        packages = packages.filter(category=selected_category)
    if selected_country:
        packages = packages.filter(
            Q(countries__slug=selected_country)
            | Q(destination_page__country_record__slug=selected_country)
        )
    if selected_destination:
        matching_destination = Destination.objects.filter(
            slug=selected_destination, is_active=True
        ).first()
        if matching_destination:
            packages = packages.filter(
                Q(destination_page=matching_destination)
                | Q(destination_page__isnull=True, destination__iexact=matching_destination.name)
            )
        else:
            matching_names = [
                pkg.destination
                for pkg in base_qs
                if slugify(pkg.destination) == selected_destination
            ]
            packages = packages.filter(destination__in=matching_names) if matching_names else packages.none()
    if query:
        packages = packages.filter(
            Q(title__icontains=query)
            | Q(destination__icontains=query)
            | Q(short_description__icontains=query)
            | Q(description__icontains=query)
            | Q(cities__icontains=query)
            | Q(countries__name__icontains=query)
            | Q(destination_page__name__icontains=query)
            | Q(destination_page__country__icontains=query)
        )
    package_list = list(packages.distinct().order_by("-is_featured", "title"))

    country_ids = set()
    destination_options = {}
    for pkg in package_list:
        country_ids.update(c.pk for c in pkg.canonical_countries)
        destination_value = pkg.destination_page.slug if pkg.destination_page_id else slugify(pkg.destination)
        destination_label = pkg.destination_page.name if pkg.destination_page_id else pkg.destination
        destination_options.setdefault(destination_value, destination_label)
    countries = Country.objects.filter(pk__in=country_ids, is_active=True).order_by("name")

    if region == Destination.Region.PAKISTAN:
        page_title = "Pakistan tour packages"
        page_heading = "Pakistan journeys"
        page_intro = "Mountain valleys, heritage cities and family breaks across Pakistan, arranged from our Karachi office."
        empty_copy = "We have no ready-made Pakistan packages online right now, so we plan each trip individually. Share your dates, budget and group size, and our Karachi team will prepare a quotation for you."
    elif region == Destination.Region.INTERNATIONAL:
        page_title = "International tour packages"
        page_heading = "International journeys"
        page_intro = "City breaks, beach holidays and cultural trips abroad, arranged from our Karachi office."
        empty_copy = "We have no ready-made international packages online right now, so we plan each trip individually. Share your dates, budget and group size, and our Karachi team will prepare a quotation for you."
    else:
        page_title = "Tour packages"
        page_heading = "Tour packages"
        page_intro = "Choose a published package, or let our Karachi team build a trip around your dates and budget."
        empty_copy = "We have no ready-made packages online right now, so we plan each trip individually. Share your dates, budget and group size, and our Karachi team will prepare a quotation for you."

    category_label = dict(TourPackage.Category.choices).get(selected_category, "")
    has_filters = bool(query or selected_category or selected_country or selected_destination)
    # active_categories holds one entry per category in use, so empty means no packages at all.
    catalogue_is_empty = not active_categories
    if not catalogue_is_empty and has_filters:
        empty_copy = "Try clearing a filter, or tell us what you have in mind and our Karachi team will prepare a quotation for you."

    suggested_destinations = []
    if not package_list:
        suggestions = active_destinations_queryset()
        if region:
            suggestions = suggestions.filter(region=region)
        suggested_destinations = list(suggestions[:3])

    return {
        "packages": package_list,
        "catalogue_is_empty": catalogue_is_empty,
        "selected_category_label": category_label,
        "planner_style": selected_category if selected_category in CustomTripEnquiry.TravelStyle.values else "",
        "suggested_destinations": suggested_destinations,
        "page_title": page_title,
        "page_heading": page_heading,
        "page_intro": page_intro,
        "empty_copy": empty_copy,
        "package_region": region,
        "selected_category": selected_category,
        "selected_country": selected_country,
        "selected_destination": selected_destination,
        "search_query": query,
        "category_choices": TourPackage.Category.choices,
        "active_category_choices": [
            (value, label)
            for value, label in TourPackage.Category.choices
            if value in active_categories
        ],
        "package_countries": countries,
        "destination_options": sorted(destination_options.items(), key=lambda item: item[1].casefold()),
        "has_filters": has_filters,
    }


def package_catalogue(request):
    return render(
        request,
        "lets_travel_core/package_catalogue.html",
        _package_catalogue_context(request),
    )


def pakistan_packages(request):
    return render(
        request,
        "lets_travel_core/package_catalogue.html",
        _package_catalogue_context(request, Destination.Region.PAKISTAN),
    )


def international_packages(request):
    return render(
        request,
        "lets_travel_core/package_catalogue.html",
        _package_catalogue_context(request, Destination.Region.INTERNATIONAL),
    )


# ==========================================
# SHARED ENQUIRY VIEW HELPER
# ==========================================

ENQUIRY_LABELS = {"esim": "eSIM", "b2b_business_partnership": "B2B Business Partnership"}


def _prefill(request, form_class, field_names):
    """Trip details passed in a link or by the homepage search, checked by the form's own fields.

    Only travel details belong in field_names: never names, phones or emails, because
    addresses are kept in browser history and server logs.
    """
    initial = {}
    for name in field_names:
        raw = request.GET.get(name, "").strip()
        if not raw or len(raw) > 150:
            continue
        try:
            value = form_class.base_fields[name].clean(raw)
        except ValidationError:
            continue
        if isinstance(value, date) and value < timezone.localdate():
            continue
        if isinstance(value, int) and value < 1:
            continue
        initial[name] = value
    return initial


def _handle_enquiry(request, form_class, template_name, scope, extra_context=None, prefill=()):
    status_code = 200
    initial = {}
    if request.method == "POST":
        if is_rate_limited(request, scope, limit=5, window_seconds=600):
            return _rate_limited_response(request, scope)

        form = form_class(request.POST)
        if form.is_valid():
            enquiry = form.save()
            _send_enquiry_emails(ENQUIRY_LABELS.get(scope, scope.replace("_", " ").title()), enquiry)
            return redirect("enquiry_success")
        status_code = 400
    else:
        initial = _prefill(request, form_class, prefill)
        if initial.get("return_date"):
            initial["trip_type"] = "return"
        form = form_class(initial=initial)

    context = {"form": form, "is_prefilled": bool(initial)}
    if extra_context:
        context.update(extra_context)
    return render(request, template_name, context, status=status_code)


# ==========================================
# DEDICATED SERVICE ENQUIRY VIEWS
# ==========================================

def flight_enquiry(request):
    return _handle_enquiry(
        request,
        FlightEnquiryForm,
        "lets_travel_core/flight_enquiry.html",
        "flight",
        prefill=("origin", "destination", "departure_date", "return_date"),
    )


def visa_enquiry(request):
    visa_countries = list(visa_directory_queryset())
    visa_types = sorted({visa.visa_type for visa in visa_countries if visa.visa_type})
    country_pages = {
        country.name.casefold(): country
        for country in Country.objects.filter(is_active=True, destinations__is_active=True).distinct()
    }

    groups = []
    for value, label in [*VisaCountry.Region.choices, ("", "Other countries")]:
        rows = [visa for visa in visa_countries if visa.region == value]
        if rows:
            groups.append({"value": value or "other", "label": label, "rows": rows})
    for visa in visa_countries:
        visa.country_page = country_pages.get(visa.country.casefold())
        # The list shows the main adult rate. Child rates and amounts in another currency are only in the details.
        adult = [option for option in visa.options.all() if not option.is_child]
        main = adult[0] if adult else visa
        same = [option for option in adult if option.price is not None and option.currency == main.currency]
        if main.price is not None and same:
            main = min(same, key=lambda option: option.price)
        visa.shown_price, visa.shown_currency = main.price, main.currency
        visa.shown_note = getattr(main, "price_note", "")
        visa.price_is_from = main.price is not None and len({option.price for option in same}) > 1

    return _handle_enquiry(
        request,
        VisaEnquiryForm,
        "lets_travel_core/visa_enquiry.html",
        "visa",
        {
            "visa_countries": visa_countries,
            "visa_groups": groups,
            "visa_types": visa_types,
            # The fee column appears once the agency has entered at least one rate.
            "show_visa_fees": any(visa.shown_price is not None for visa in visa_countries),
        },
        prefill=("destination_country", "travel_purpose", "number_of_applicants"),
    )


def hotel_enquiry(request):
    return _handle_enquiry(
        request,
        HotelEnquiryForm,
        "lets_travel_core/hotel_enquiry.html",
        "hotel",
        prefill=("destination", "check_in_date", "check_out_date"),
    )


def esim_enquiry(request):
    return _handle_enquiry(
        request,
        ESimEnquiryForm,
        "lets_travel_core/esim_enquiry.html",
        "esim",
        prefill=("destination_country",),
    )


def umrah_enquiry(request):
    departures = upcoming_umrah_departures_queryset()
    holy_cities = list(
        active_destinations_queryset().filter(slug__in=("makkah", "madinah"))
    )
    return _handle_enquiry(
        request,
        UmrahEnquiryForm,
        "lets_travel_core/umrah_enquiry.html",
        "umrah",
        {"departures": departures, "holy_cities": holy_cities},
        prefill=("preferred_departure_date", "number_of_adults", "room_sharing"),
    )


def handle_business_enquiry(request, form_class, page_title, page_intro):
    scope = page_title.lower().replace(" ", "_")
    return _handle_enquiry(
        request,
        form_class,
        "lets_travel_core/service_enquiry.html",
        scope,
        {"page_title": page_title, "page_intro": page_intro},
    )


def travel_insurance_enquiry(request):
    return handle_business_enquiry(
        request,
        TravelInsuranceEnquiryForm,
        "Travel Insurance Enquiry",
        "Tell us about your journey and insurance requirements. Our team will help you explore suitable coverage options.",
    )


def b2b_enquiry(request):
    return handle_business_enquiry(
        request,
        B2BEnquiryForm,
        "B2B Business Partnership",
        "Tell us about your company and partnership requirements. Our team will review your business enquiry.",
    )


def aviation_consultancy_enquiry(request):
    return handle_business_enquiry(
        request,
        AviationConsultancyEnquiryForm,
        "Aviation Consultancy",
        "Share your aviation project and consultancy requirements with our professional team.",
    )
