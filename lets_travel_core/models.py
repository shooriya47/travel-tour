
from django.db import models
from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator
from django.utils import timezone
from django.utils.text import slugify


CONSENT_VERSION_CURRENT = "2026-12-v1"


class ConsentFieldsMixin(models.Model):
    """Non-retroactive privacy acknowledgement and optional marketing consent."""

    privacy_acknowledged = models.BooleanField(
        default=False,
        help_text="Visitor acknowledged the Privacy Policy at submission time.",
    )
    marketing_consent = models.BooleanField(
        default=False,
        help_text="Optional consent to receive promotional offers or new package updates.",
    )
    consent_version = models.CharField(
        max_length=20,
        blank=True,
        default="",
        help_text="Privacy policy version presented when consent was recorded.",
    )

    class Meta:
        abstract = True


def _pick_gallery_primary(images):
    """Return primary gallery image first, else lowest sort_order item."""
    items = list(images)
    if not items:
        return None
    for item in items:
        if getattr(item, "is_primary", False):
            return item
    return items[0]


class Country(models.Model):
    name = models.CharField(max_length=120, unique=True)
    slug = models.SlugField(unique=True)
    iso_code = models.CharField(max_length=2, blank=True)
    region_label = models.CharField(max_length=100, blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name


class Destination(models.Model):
    class Region(models.TextChoices):
        PAKISTAN = "pakistan", "Pakistan Domestic"
        INTERNATIONAL = "international", "International"

    class Category(models.TextChoices):
        MOUNTAINS = "mountains", "Mountains"
        NATURE = "nature", "Nature"
        ADVENTURE = "adventure", "Adventure"
        CITY = "city", "City"
        CULTURE = "culture", "Culture & Heritage"
        COASTAL = "coastal", "Coastal"
        PILGRIMAGE = "pilgrimage", "Pilgrimage"

    name = models.CharField(max_length=150)
    country = models.CharField(max_length=100)
    country_record = models.ForeignKey(
        "Country", null=True, blank=True, on_delete=models.PROTECT, related_name="destinations"
    )
    city = models.CharField(max_length=100, blank=True)
    region = models.CharField(
        max_length=20,
        choices=Region.choices,
        default=Region.INTERNATIONAL,
        db_index=True,
    )
    region_label = models.CharField(
        max_length=100,
        blank=True,
        help_text="Short card eyebrow, e.g. Gilgit-Baltistan, UAE, Southeast Asia.",
    )
    category = models.CharField(
        max_length=20,
        choices=Category.choices,
        blank=True,
        null=True,
        db_index=True,
        help_text="Primary discovery category. Leave blank when the destination is not classified.",
    )
    slug = models.SlugField(unique=True)
    short_description = models.CharField(max_length=300, blank=True)
    description = models.TextField(blank=True)
    image_url = models.URLField(blank=True)
    is_featured = models.BooleanField(default=False)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["country", "name"]

    def __str__(self):
        return f"{self.name}, {self.country}"

    @property
    def primary_gallery_image(self):
        return _pick_gallery_primary(self.gallery_images.all())


class TourPackage(models.Model):
    class Category(models.TextChoices):
        INTERNATIONAL = "international", "International Tours"
        DOMESTIC = "domestic", "Domestic Tours"
        HONEYMOON = "honeymoon", "Honeymoon"
        FAMILY = "family", "Family"
        GROUP = "group", "Group"
        CORPORATE = "corporate", "Corporate"

    title = models.CharField(max_length=150)
    slug = models.SlugField(max_length=180, unique=True)
    destination = models.CharField(max_length=150)
    category = models.CharField(
        max_length=20,
        choices=Category.choices,
        default=Category.INTERNATIONAL,
        db_index=True,
    )
    countries = models.ManyToManyField("Country", blank=True, related_name="tour_packages")

    star_rating = models.PositiveSmallIntegerField(
        blank=True,
        null=True,
        help_text="Optional hotel tier, e.g. 3, 4, or 5.",
    )
    cities = models.CharField(
        max_length=250,
        blank=True,
        help_text="Comma-separated cities included, e.g. Baku, Gabala, Shahdag.",
    )
    image_url = models.URLField(
        blank=True,
        help_text="Primary package image URL (falls back to destination image).",
    )
    secondary_image_url = models.URLField(
        blank=True,
        help_text="Optional second image URL for dual-photo card layout.",
    )
    short_description = models.CharField(max_length=250)
    description = models.TextField()

    price_from = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        blank=True,
        null=True
    )

    currency = models.CharField(max_length=3, default="PKR")
    price_basis = models.CharField(
        max_length=20,
        choices=[
            ("per_person", "Per person"),
            ("per_couple", "Per couple"),
            ("per_package", "Per package"),
        ],
        blank=True,
        null=True,
        help_text="Leave blank when the price basis has not been verified.",
    )
    price_verified_at = models.DateField(null=True, blank=True)
    nights = models.PositiveSmallIntegerField(blank=True, null=True)
    duration_days = models.PositiveSmallIntegerField(blank=True, null=True)
    is_featured = models.BooleanField(default=False)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    destination_page = models.ForeignKey(
        "Destination",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="packages"
    )
    validity_start = models.DateField(null=True, blank=True)
    validity_end = models.DateField(null=True, blank=True)
    validity_type = models.CharField(
        max_length=20,
        choices=[
            ("price_quote", "Price quotation validity"),
            ("promotional", "Promotional validity"),
            ("travel_dates", "Travel date window"),
        ],
        blank=True,
        default="",
        help_text="Clarifies whether validity dates apply to pricing, a promotion, or travel dates.",
    )
    itinerary = models.TextField(blank=True)
    inclusions = models.TextField(blank=True)
    exclusions = models.TextField(blank=True)
    flyer_url = models.URLField(blank=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "Tour package"
        verbose_name_plural = "Tour packages"
        constraints = [
            models.CheckConstraint(
                condition=(
                    models.Q(validity_start__isnull=True)
                    | models.Q(validity_end__isnull=True)
                    | models.Q(validity_end__gte=models.F("validity_start"))
                ),
                name="tourpackage_validity_date_order",
            ),
        ]

    def __str__(self):
        return self.title

    def clean(self):
        super().clean()
        if (
            self.validity_start
            and self.validity_end
            and self.validity_end < self.validity_start
        ):
            raise ValidationError({
                "validity_end": "Validity end date must be on or after the validity start date.",
            })

    @property
    def primary_gallery_image(self):
        return _pick_gallery_primary(self.gallery_images.all())

    @property
    def secondary_gallery_image(self):
        primary = self.primary_gallery_image
        if not primary:
            return None
        for item in self.gallery_images.all():
            if item.pk != primary.pk:
                return item
        return None

    @property
    def has_expired_price(self):
        """Return True when a dated price quotation or promo has passed."""
        if not self.validity_end:
            return False
        if self.validity_type == "travel_dates":
            return False
        return self.validity_end < timezone.localdate()

    @property
    def is_price_upcoming(self):
        return bool(self.validity_start and self.validity_start > timezone.localdate())

    @property
    def display_price_active(self):
        """Package stays visible even if old price expired; triggers Price on Request."""
        return self.price_from is not None and not self.has_expired_price

    @property
    def validity_label(self):
        if not self.validity_end:
            return ""
        if self.validity_type == "promotional":
            return "Promo valid until"
        if self.validity_type == "travel_dates":
            return "Travel window until"
        return "Quote valid until"

    @property
    def canonical_countries(self):
        """Return unique active Country records via M2M or linked destination."""
        seen = {}
        for country in self.countries.all():
            if country.is_active:
                seen[country.pk] = country
        if (
            self.destination_page_id
            and self.destination_page.country_record_id
            and self.destination_page.country_record.is_active
        ):
            cr = self.destination_page.country_record
            seen.setdefault(cr.pk, cr)
        return list(seen.values())


class VisaCountry(models.Model):
    """One row of the visa list on /visas/. Blank prices show as "Ask us"."""

    class Region(models.TextChoices):
        GULF = "gulf", "Gulf and Middle East"
        ASIA = "asia", "Asia"
        CENTRAL_ASIA = "central_asia", "Central Asia and Caucasus"
        EUROPE = "europe", "Europe and Türkiye"
        AFRICA = "africa", "Africa"
        AMERICAS = "americas", "Americas and Australia"

    class Format(models.TextChoices):
        EVISA = "evisa", "e-Visa"
        ETA = "eta", "Online permit"
        ARRIVAL = "arrival", "On arrival"
        AGENCY = "agency", "Through an agency"
        STICKER = "sticker", "Visa sticker"
        EMBASSY = "embassy", "Embassy application"

    country = models.CharField(max_length=100, unique=True)
    # db_default on the newer columns lets an older release keep saving records after a rollback.
    country_code = models.CharField(
        max_length=2, blank=True, default="", db_default="",
        help_text="Two letters for the flag, for example my for Malaysia or tr for Türkiye.",
    )
    region = models.CharField(max_length=20, choices=Region.choices, blank=True, default="", db_default="")
    visa_format = models.CharField(
        "how it is issued", max_length=20, choices=Format.choices, blank=True, default="", db_default="",
    )
    visa_type = models.CharField(max_length=100, blank=True)
    stay = models.CharField(
        max_length=100, blank=True, default="", db_default="", help_text="For example: Up to 30 days",
    )
    price = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        null=True,
        blank=True,
        help_text="Your own rate per person. Leave blank to show \"Ask us\".",
    )
    currency = models.CharField(max_length=10, default="PKR")
    processing_time = models.CharField(max_length=100, blank=True)
    requirements = models.TextField(blank=True, help_text="Shown to visitors. Put one document on each line.")
    good_to_know = models.CharField(
        max_length=500, blank=True, default="", db_default="", help_text="One or two sentences shown to visitors.",
    )
    search_words = models.CharField(
        max_length=300, blank=True, default="", db_default="",
        help_text="Other words people search for, such as cities or older country names.",
    )
    sort_order = models.PositiveSmallIntegerField(
        default=100, db_default=100, help_text="Lower numbers come first. The first eight also show on the homepage.",
    )
    notes = models.TextField(blank=True, help_text="For staff only. Not shown on the website.")
    image_url = models.URLField(blank=True)
    is_active = models.BooleanField(default=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["country"]
        verbose_name = "Visa Country"
        verbose_name_plural = "Visa Countries"

    def __str__(self):
        return self.country

    @property
    def anchor(self):
        return f"visa-{slugify(self.country)}"

    @property
    def requirement_list(self):
        return [line.strip(" -•\t") for line in self.requirements.splitlines() if line.strip(" -•\t")]


class VisaOption(models.Model):
    """One rate line under a country, for example "30 days, single entry"."""

    visa_country = models.ForeignKey(VisaCountry, on_delete=models.CASCADE, related_name="options")
    name = models.CharField(max_length=120, help_text="For example: 30 days, single entry")
    price = models.DecimalField(
        max_digits=12, decimal_places=2, null=True, blank=True, validators=[MinValueValidator(0)],
        help_text="Your own rate per person. Leave blank to show \"Ask us\".",
    )
    currency = models.CharField(max_length=10, default="PKR")
    price_note = models.CharField(
        "added to the rate", max_length=60, blank=True, default="", db_default="",
        help_text="For example: + service charges",
    )
    is_child = models.BooleanField("child rate", default=False, db_default=False)
    processing_time = models.CharField(max_length=100, blank=True)
    sort_order = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ["sort_order", "pk"]
        verbose_name = "Visa option and rate"
        verbose_name_plural = "Visa options and rates"

    def __str__(self):
        return f"{self.visa_country}: {self.name}"


class UmrahDeparture(models.Model):
    package = models.ForeignKey(
        TourPackage,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="umrah_departures"
    )
    departure_date = models.DateField()
    return_date = models.DateField(null=True, blank=True)
    hotel_name = models.CharField(max_length=200, blank=True)
    makkah_hotel = models.CharField(max_length=200, blank=True)
    madinah_hotel = models.CharField(max_length=200, blank=True)
    room_sharing = models.CharField(max_length=100, blank=True)
    price_per_person = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        null=True,
        blank=True
    )
    currency = models.CharField(max_length=10, default="PKR")
    available_seats = models.PositiveIntegerField(default=0)
    description = models.TextField(blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["departure_date"]

    def __str__(self):
        return f"Umrah departure: {self.departure_date}"

    @property
    def is_upcoming(self):
        return self.departure_date >= timezone.localdate()


class CustomerReview(models.Model):
    customer_name = models.CharField(max_length=120)
    rating = models.PositiveSmallIntegerField(default=5)
    review_text = models.TextField()
    source = models.CharField(max_length=50, blank=True)
    is_approved = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.customer_name} - {self.rating}/5"


class TravelEnquiry(ConsentFieldsMixin):

    class ServiceType(models.TextChoices):
        FLIGHTS = "flights", "Flights"
        VISAS = "visas", "Visas"
        HOTELS = "hotels", "Hotels"
        ESIMS = "esims", "Worldwide eSIMs"
        UMRAH = "umrah", "Umrah"
        HOLIDAYS = "holidays", "Holidays"
        B2B = "b2b", "B2B Services"
        AVIATION = "aviation", "Aviation Consultancy"
        INSURANCE = "insurance", "Travel Insurance"

    class Status(models.TextChoices):
        NEW = "new", "New"
        CONTACTED = "contacted", "Contacted"
        CONFIRMED = "confirmed", "Confirmed"
        CLOSED = "closed", "Closed"

    full_name = models.CharField(max_length=120)
    email = models.EmailField(blank=True)
    phone = models.CharField(max_length=30)
    service = models.CharField(max_length=20, choices=ServiceType.choices)

    package = models.ForeignKey(
        TourPackage,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="enquiries"
    )

    destination = models.CharField(max_length=150, blank=True)
    departure_date = models.DateField(blank=True, null=True)

    number_of_travellers = models.PositiveSmallIntegerField(
        default=1,
        validators=[MinValueValidator(1)]
    )

    message = models.TextField(blank=True)

    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default="new",
        db_index=True
    )

    staff_notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "Travel enquiry"
        verbose_name_plural = "Travel enquiries"

    def __str__(self):
        return f"{self.full_name} - {self.service}"


class FlightEnquiry(ConsentFieldsMixin):

    class TripType(models.TextChoices):
        ONE_WAY = "one_way", "One Way"
        RETURN = "return", "Return"
        MULTI_CITY = "multi_city", "Multi City"

    class CabinClass(models.TextChoices):
        ECONOMY = "economy", "Economy"
        PREMIUM_ECONOMY = "premium_economy", "Premium Economy"
        BUSINESS = "business", "Business"
        FIRST = "first", "First Class"

    class Status(models.TextChoices):
        NEW = "new", "New"
        CONTACTED = "contacted", "Contacted"
        QUOTED = "quoted", "Quotation Sent"
        CONFIRMED = "confirmed", "Confirmed"
        CLOSED = "closed", "Closed"

    full_name = models.CharField(max_length=120)
    email = models.EmailField(blank=True)
    phone = models.CharField(max_length=30)

    trip_type = models.CharField(
        max_length=20,
        choices=TripType.choices,
        default=TripType.ONE_WAY
    )

    origin = models.CharField(max_length=150)
    destination = models.CharField(max_length=150)

    departure_date = models.DateField()
    return_date = models.DateField(null=True, blank=True)

    number_of_adults = models.PositiveSmallIntegerField(
        default=1,
        validators=[MinValueValidator(1)]
    )

    number_of_children = models.PositiveSmallIntegerField(default=0)
    number_of_infants = models.PositiveSmallIntegerField(default=0)

    cabin_class = models.CharField(
        max_length=30,
        choices=CabinClass.choices,
        default=CabinClass.ECONOMY
    )

    multi_city_routes = models.TextField(blank=True)
    message = models.TextField(blank=True)

    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.NEW,
        db_index=True
    )

    staff_notes = models.TextField(blank=True)

    created_at = models.DateTimeField(
        auto_now_add=True,
        db_index=True
    )

    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "Flight enquiry"
        verbose_name_plural = "Flight enquiries"

    def __str__(self):
        return f"{self.full_name} - {self.origin} to {self.destination}"


class VisaEnquiry(ConsentFieldsMixin):

    class TravelPurpose(models.TextChoices):
        TOURISM = "tourism", "Tourism"
        BUSINESS = "business", "Business"
        FAMILY = "family", "Family Visit"
        TRANSIT = "transit", "Transit"
        STUDY = "study", "Study"
        OTHER = "other", "Other"

    class Status(models.TextChoices):
        NEW = "new", "New"
        CONTACTED = "contacted", "Contacted"
        DOCUMENTS_REQUESTED = "documents_requested", "Documents Requested"
        QUOTED = "quoted", "Quotation Sent"
        CLOSED = "closed", "Closed"

    full_name = models.CharField(max_length=120)
    email = models.EmailField(blank=True)
    phone = models.CharField(max_length=30)

    nationality = models.CharField(max_length=100)
    destination_country = models.CharField(max_length=100)
    visa_type = models.CharField(max_length=100, blank=True)

    travel_purpose = models.CharField(
        max_length=20,
        choices=TravelPurpose.choices,
        default=TravelPurpose.TOURISM
    )

    intended_travel_date = models.DateField(null=True, blank=True)

    number_of_applicants = models.PositiveSmallIntegerField(
        default=1,
        validators=[MinValueValidator(1)]
    )

    message = models.TextField(blank=True)

    status = models.CharField(
        max_length=30,
        choices=Status.choices,
        default=Status.NEW,
        db_index=True
    )

    staff_notes = models.TextField(blank=True)

    created_at = models.DateTimeField(
        auto_now_add=True,
        db_index=True
    )

    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "Visa enquiry"
        verbose_name_plural = "Visa enquiries"

    def __str__(self):
        return f"{self.full_name} - {self.destination_country}"


class HotelEnquiry(ConsentFieldsMixin):

    class RoomPreference(models.TextChoices):
        ANY = "any", "Any Suitable Room"
        STANDARD = "standard", "Standard"
        DELUXE = "deluxe", "Deluxe"
        SUITE = "suite", "Suite"

    class Status(models.TextChoices):
        NEW = "new", "New"
        CONTACTED = "contacted", "Contacted"
        QUOTED = "quoted", "Quotation Sent"
        CONFIRMED = "confirmed", "Confirmed"
        CLOSED = "closed", "Closed"

    full_name = models.CharField(max_length=120)
    email = models.EmailField(blank=True)
    phone = models.CharField(max_length=30)

    destination = models.CharField(max_length=150)
    hotel_name = models.CharField(max_length=150, blank=True)

    check_in_date = models.DateField()
    check_out_date = models.DateField()

    number_of_rooms = models.PositiveSmallIntegerField(
        default=1,
        validators=[MinValueValidator(1)]
    )

    number_of_adults = models.PositiveSmallIntegerField(
        default=1,
        validators=[MinValueValidator(1)]
    )

    number_of_children = models.PositiveSmallIntegerField(default=0)

    room_preference = models.CharField(
        max_length=20,
        choices=RoomPreference.choices,
        default=RoomPreference.ANY
    )

    message = models.TextField(blank=True)

    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.NEW,
        db_index=True
    )

    staff_notes = models.TextField(blank=True)

    created_at = models.DateTimeField(
        auto_now_add=True,
        db_index=True
    )

    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "Hotel enquiry"
        verbose_name_plural = "Hotel enquiries"

    def __str__(self):
        return f"{self.full_name} - {self.destination}"


class ESimEnquiry(ConsentFieldsMixin):

    class DataPlan(models.TextChoices):
        GB_1 = "1gb", "1 GB"
        GB_3 = "3gb", "3 GB"
        GB_5 = "5gb", "5 GB"
        GB_10 = "10gb", "10 GB"
        UNLIMITED = "unlimited", "Unlimited"

    class Status(models.TextChoices):
        NEW = "new", "New"
        CONTACTED = "contacted", "Contacted"
        QUOTED = "quoted", "Quotation Sent"
        CONFIRMED = "confirmed", "Confirmed"
        CLOSED = "closed", "Closed"

    full_name = models.CharField(max_length=120)
    email = models.EmailField(blank=True)
    phone = models.CharField(max_length=30)

    destination_country = models.CharField(max_length=100)

    travel_start_date = models.DateField()
    travel_end_date = models.DateField()

    number_of_travellers = models.PositiveSmallIntegerField(
        default=1,
        validators=[MinValueValidator(1)]
    )

    data_plan = models.CharField(
        max_length=20,
        choices=DataPlan.choices,
        default=DataPlan.GB_5,
        help_text="Preferred data allowance per traveller."
    )

    phone_model = models.CharField(max_length=150, blank=True)

    message = models.TextField(blank=True)

    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.NEW,
        db_index=True
    )

    staff_notes = models.TextField(blank=True)

    created_at = models.DateTimeField(
        auto_now_add=True,
        db_index=True
    )

    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "eSIM enquiry"
        verbose_name_plural = "eSIM enquiries"

    def __str__(self):
        return f"{self.full_name} - {self.destination_country}"


class UmrahEnquiry(ConsentFieldsMixin):

    class RoomSharing(models.TextChoices):
        SHARING_4 = "quad", "Quad Sharing"
        SHARING_3 = "triple", "Triple Sharing"
        SHARING_2 = "double", "Double Sharing"
        SHARING_1 = "single", "Single Room"

    class Status(models.TextChoices):
        NEW = "new", "New"
        CONTACTED = "contacted", "Contacted"
        QUOTED = "quoted", "Quotation Sent"
        CONFIRMED = "confirmed", "Confirmed"
        CLOSED = "closed", "Closed"

    full_name = models.CharField(max_length=120)
    email = models.EmailField(blank=True)
    phone = models.CharField(max_length=30)
    nationality = models.CharField(max_length=100, blank=True)

    umrah_departure = models.ForeignKey(
        UmrahDeparture,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="enquiries"
    )

    preferred_departure_date = models.DateField(
        null=True,
        blank=True
    )

    number_of_adults = models.PositiveSmallIntegerField(
        default=1,
        validators=[MinValueValidator(1)]
    )

    number_of_children = models.PositiveSmallIntegerField(default=0)
    number_of_infants = models.PositiveSmallIntegerField(default=0)

    room_sharing = models.CharField(
        max_length=20,
        choices=RoomSharing.choices,
        default=RoomSharing.SHARING_4
    )

    makkah_hotel_preference = models.CharField(
        max_length=200,
        blank=True
    )

    madinah_hotel_preference = models.CharField(
        max_length=200,
        blank=True
    )

    message = models.TextField(blank=True)

    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.NEW,
        db_index=True
    )

    staff_notes = models.TextField(blank=True)

    created_at = models.DateTimeField(
        auto_now_add=True,
        db_index=True
    )

    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "Umrah enquiry"
        verbose_name_plural = "Umrah enquiries"

    def __str__(self):
        return f"{self.full_name} - Umrah"



# ==========================================
# TRAVEL INSURANCE ENQUIRY
# ==========================================

class TravelInsuranceEnquiry(ConsentFieldsMixin):

    class CoverageType(models.TextChoices):
        COMPREHENSIVE = "comprehensive", "Comprehensive"
        MEDICAL = "medical", "Medical Coverage"
        CANCELLATION = "cancellation", "Trip Cancellation"
        BAGGAGE = "baggage", "Baggage Coverage"
        OTHER = "other", "Other"

    class TravelPurpose(models.TextChoices):
        HOLIDAY = "holiday", "Holiday"
        BUSINESS = "business", "Business"
        UMRAH = "umrah", "Umrah"
        OTHER = "other", "Other"

    class Status(models.TextChoices):
        NEW = "new", "New"
        CONTACTED = "contacted", "Contacted"
        QUOTED = "quoted", "Quotation Sent"
        CONFIRMED = "confirmed", "Confirmed"
        CLOSED = "closed", "Closed"

    full_name = models.CharField(max_length=120)
    email = models.EmailField(blank=True)
    phone = models.CharField(max_length=30)

    destination_country = models.CharField(max_length=100)

    departure_date = models.DateField()
    return_date = models.DateField(null=True, blank=True)

    number_of_travellers = models.PositiveSmallIntegerField(
        default=1,
        validators=[MinValueValidator(1)]
    )

    coverage_type = models.CharField(
        max_length=30,
        choices=CoverageType.choices,
        default=CoverageType.COMPREHENSIVE
    )

    travel_purpose = models.CharField(
        max_length=20,
        choices=TravelPurpose.choices,
        default=TravelPurpose.HOLIDAY
    )

    traveller_ages = models.CharField(
        max_length=200,
        blank=True,
        help_text="Enter the ages of travellers if available."
    )

    message = models.TextField(blank=True)

    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.NEW,
        db_index=True
    )

    staff_notes = models.TextField(blank=True)

    created_at = models.DateTimeField(
        auto_now_add=True,
        db_index=True
    )

    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "Travel insurance enquiry"
        verbose_name_plural = "Travel insurance enquiries"

    def __str__(self):
        return f"{self.full_name} - {self.destination_country}"


# ==========================================
# B2B SERVICES ENQUIRY
# ==========================================

class B2BEnquiry(ConsentFieldsMixin):

    class BusinessType(models.TextChoices):
        TRAVEL_AGENCY = "travel_agency", "Travel Agency"
        TOUR_OPERATOR = "tour_operator", "Tour Operator"
        CORPORATE = "corporate", "Corporate Business"
        HOTEL = "hotel", "Hotel / Hospitality"
        AIRLINE = "airline", "Airline"
        OTHER = "other", "Other"

    class Status(models.TextChoices):
        NEW = "new", "New"
        CONTACTED = "contacted", "Contacted"
        QUOTED = "quoted", "Proposal Sent"
        CONFIRMED = "confirmed", "Partnership Confirmed"
        CLOSED = "closed", "Closed"

    company_name = models.CharField(max_length=150)
    contact_person = models.CharField(max_length=120)
    designation = models.CharField(max_length=120, blank=True)

    email = models.EmailField()
    phone = models.CharField(max_length=30)

    country = models.CharField(max_length=100, blank=True)
    website = models.URLField(blank=True)

    business_type = models.CharField(
        max_length=30,
        choices=BusinessType.choices,
        default=BusinessType.TRAVEL_AGENCY
    )

    services_required = models.TextField(
        help_text="Describe the B2B services or partnership you need."
    )

    message = models.TextField(blank=True)

    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.NEW,
        db_index=True
    )

    staff_notes = models.TextField(blank=True)

    created_at = models.DateTimeField(
        auto_now_add=True,
        db_index=True
    )

    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "B2B enquiry"
        verbose_name_plural = "B2B enquiries"

    def __str__(self):
        return f"{self.company_name} - {self.contact_person}"


# ==========================================
# AVIATION CONSULTANCY ENQUIRY
# ==========================================

class AviationConsultancyEnquiry(ConsentFieldsMixin):

    class ConsultancyArea(models.TextChoices):
        AIRLINE_STARTUP = "airline_startup", "Airline Startup"
        AIRPORT_OPERATIONS = "airport_operations", "Airport Operations"
        ROUTE_DEVELOPMENT = "route_development", "Route Development"
        REGULATORY = "regulatory", "Regulatory Compliance"
        GROUND_HANDLING = "ground_handling", "Ground Handling"
        SAFETY_QUALITY = "safety_quality", "Safety and Quality"
        TRAINING = "training", "Aviation Training"
        OTHER = "other", "Other"

    class ProjectStage(models.TextChoices):
        IDEA = "idea", "Initial Idea"
        PLANNING = "planning", "Planning"
        OPERATIONAL = "operational", "Already Operational"
        EXPANSION = "expansion", "Business Expansion"
        OTHER = "other", "Other"

    class Status(models.TextChoices):
        NEW = "new", "New"
        CONTACTED = "contacted", "Contacted"
        QUOTED = "quoted", "Proposal Sent"
        CONFIRMED = "confirmed", "Confirmed"
        CLOSED = "closed", "Closed"

    company_name = models.CharField(max_length=150)
    contact_person = models.CharField(max_length=120)
    designation = models.CharField(max_length=120, blank=True)

    email = models.EmailField()
    phone = models.CharField(max_length=30)

    country = models.CharField(max_length=100)

    consultancy_area = models.CharField(
        max_length=40,
        choices=ConsultancyArea.choices
    )

    project_stage = models.CharField(
        max_length=20,
        choices=ProjectStage.choices,
        default=ProjectStage.IDEA
    )

    expected_start_date = models.DateField(null=True, blank=True)

    project_details = models.TextField(
        help_text="Describe your aviation consultancy requirements."
    )

    message = models.TextField(blank=True)

    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.NEW,
        db_index=True
    )

    staff_notes = models.TextField(blank=True)

    created_at = models.DateTimeField(
        auto_now_add=True,
        db_index=True
    )

    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "Aviation consultancy enquiry"
        verbose_name_plural = "Aviation consultancy enquiries"

    def __str__(self):
        return f"{self.company_name} - Aviation Consultancy"

class LicensedImageFields(models.Model):
    image = models.ImageField(upload_to="travel-assets/%Y/%m/")
    alt_text = models.CharField(max_length=250)
    source_url = models.URLField()
    source_creator = models.CharField(max_length=200, blank=True)
    licence_name = models.CharField(max_length=120)
    attribution = models.TextField(blank=True)
    verified_on = models.DateField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        abstract = True


class GalleryImageFields(LicensedImageFields):
    sort_order = models.PositiveSmallIntegerField(default=0)
    is_primary = models.BooleanField(default=False)

    class Meta:
        abstract = True


class DestinationImage(GalleryImageFields):
    destination = models.ForeignKey(Destination, on_delete=models.CASCADE, related_name="gallery_images")

    class Meta:
        ordering = ["sort_order", "pk"]
        verbose_name = "Destination gallery image"
        verbose_name_plural = "Destination gallery images"

    def __str__(self):
        return f"{self.destination} image {self.pk or 'new'}"


class DestinationHighlight(models.Model):
    destination = models.ForeignKey(Destination, on_delete=models.CASCADE, related_name="highlights")
    title = models.CharField(max_length=150)
    description = models.TextField()
    sort_order = models.PositiveSmallIntegerField(default=0)
    source_url = models.URLField()
    source_name = models.CharField(max_length=160, blank=True)
    reviewed_on = models.DateField()

    class Meta:
        ordering = ["sort_order", "pk"]

    def __str__(self):
        return f"{self.destination}: {self.title}"


class TourPackageImage(GalleryImageFields):
    package = models.ForeignKey(TourPackage, on_delete=models.CASCADE, related_name="gallery_images")

    class Meta:
        ordering = ["sort_order", "pk"]
        verbose_name = "Package gallery image"
        verbose_name_plural = "Package gallery images"

    def __str__(self):
        return f"{self.package} image {self.pk or 'new'}"


class CountryFlagAsset(LicensedImageFields):
    country = models.OneToOneField(Country, on_delete=models.CASCADE, related_name="flag_asset")

    class Meta:
        verbose_name = "Country flag asset"
        verbose_name_plural = "Country flag assets"

    def __str__(self):
        return f"{self.country} flag asset"


class TourPackageItineraryDay(models.Model):
    package = models.ForeignKey(TourPackage, on_delete=models.CASCADE, related_name="itinerary_days")
    day_number = models.PositiveSmallIntegerField()
    title = models.CharField(max_length=150)
    location = models.CharField(max_length=150, blank=True)
    description = models.TextField(blank=True)

    class Meta:
        ordering = ["day_number"]
        constraints = [
            models.UniqueConstraint(fields=["package", "day_number"], name="unique_package_itinerary_day"),
        ]

    def __str__(self):
        return f"{self.package}: day {self.day_number}"


class ContentSourceFields(models.Model):
    title = models.CharField(max_length=200)
    publisher = models.CharField(max_length=160, blank=True)
    source_url = models.URLField()
    reviewed_on = models.DateField()
    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        abstract = True


class CountryContentSource(ContentSourceFields):
    country = models.ForeignKey(Country, on_delete=models.CASCADE, related_name="content_sources")

    def __str__(self):
        return f"{self.country}: {self.title}"


class DestinationContentSource(ContentSourceFields):
    destination = models.ForeignKey(Destination, on_delete=models.CASCADE, related_name="content_sources")

    def __str__(self):
        return f"{self.destination}: {self.title}"


class TourPackageContentSource(ContentSourceFields):
    package = models.ForeignKey(TourPackage, on_delete=models.CASCADE, related_name="content_sources")

    def __str__(self):
        return f"{self.package}: {self.title}"


class VisaCountryContentSource(ContentSourceFields):
    visa_country = models.ForeignKey(VisaCountry, on_delete=models.CASCADE, related_name="content_sources")

    def __str__(self):
        return f"{self.visa_country}: {self.title}"


class CustomTripEnquiry(ConsentFieldsMixin):
    class DateFlexibility(models.TextChoices):
        FIXED = "fixed_dates", "Fixed dates"
        THREE_DAYS = "plus_3_days", "Flexible by up to 3 days"
        SEVEN_DAYS = "plus_7_days", "Flexible by up to 7 days"
        MONTH = "month_flexible", "Flexible within a month"
        SEASON = "season_flexible", "Flexible within a season"
        NOT_SURE = "not_sure", "Not sure yet"

    class TravelStyle(models.TextChoices):
        FAMILY = "family", "Family"
        HONEYMOON = "honeymoon", "Honeymoon"
        GROUP = "group", "Group"
        ADVENTURE = "adventure", "Adventure"
        LEISURE = "leisure", "Leisure"
        CULTURAL = "cultural", "Cultural"
        RELIGIOUS = "religious", "Religious"
        OTHER = "other", "Other"

    class Status(models.TextChoices):
        NEW = "new", "New"
        CONTACTED = "contacted", "Contacted"
        QUOTED = "quoted", "Quotation prepared"
        CLOSED = "closed", "Closed"

    full_name = models.CharField(max_length=120)
    email = models.EmailField(blank=True)
    phone = models.CharField(max_length=30)
    destinations = models.ManyToManyField(Destination, blank=True, related_name="custom_trip_enquiries")
    destination_details = models.CharField(max_length=300, blank=True)
    travel_start_date = models.DateField(null=True, blank=True)
    travel_end_date = models.DateField(null=True, blank=True)
    date_flexibility = models.CharField(max_length=20, choices=DateFlexibility.choices, default=DateFlexibility.NOT_SURE)
    number_of_adults = models.PositiveSmallIntegerField(default=1, validators=[MinValueValidator(1)])
    number_of_children = models.PositiveSmallIntegerField(default=0)
    number_of_infants = models.PositiveSmallIntegerField(default=0)
    number_of_rooms = models.PositiveSmallIntegerField(null=True, blank=True, validators=[MinValueValidator(1)])
    room_requirements = models.CharField(max_length=300, blank=True)
    travel_style = models.CharField(max_length=20, choices=TravelStyle.choices, blank=True)
    budget_amount = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True, validators=[MinValueValidator(0)])
    budget_currency = models.CharField(max_length=3, blank=True, help_text="Three-letter currency code; optional when no budget is supplied.")
    additional_requests = models.TextField(blank=True)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.NEW, db_index=True)
    staff_notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "Custom trip enquiry"
        verbose_name_plural = "Custom trip enquiries"

    def clean(self):
        super().clean()
        errors = {}
        if bool(self.travel_start_date) != bool(self.travel_end_date):
            errors["travel_end_date"] = "Enter both travel dates or leave both blank."
        elif self.travel_start_date and self.travel_end_date and self.travel_end_date < self.travel_start_date:
            errors["travel_end_date"] = "Travel end date must be on or after the start date."
        if self.date_flexibility == self.DateFlexibility.FIXED and not self.travel_start_date:
            errors["travel_start_date"] = "Enter travel dates when dates are fixed."
        if self.budget_amount is None and self.budget_currency:
            errors["budget_currency"] = "Enter a budget amount or leave the currency blank."
        elif self.budget_amount is not None and not self.budget_currency:
            errors["budget_currency"] = "Select a currency for the supplied budget."
        if errors:
            raise ValidationError(errors)

    def __str__(self):
        return f"{self.full_name} - custom trip"

