
from django.db import models


class Destination(models.Model):
    name = models.CharField(max_length=150)
    country = models.CharField(max_length=100)
    city = models.CharField(max_length=100, blank=True)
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


class TourPackage(models.Model):
    title = models.CharField(max_length=200)
    slug = models.SlugField(unique=True)
    destination = models.CharField(max_length=150)
    short_description = models.CharField(max_length=300)
    description = models.TextField(blank=True)
    price_from = models.DecimalField(max_digits=12, decimal_places=2)
    currency = models.CharField(max_length=10, default="PKR")
    duration_days = models.PositiveIntegerField(default=1)
    is_featured = models.BooleanField(default=False)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    # New package details
    destination_page = models.ForeignKey(
        Destination,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="packages"
    )
    validity_start = models.DateField(null=True, blank=True)
    validity_end = models.DateField(null=True, blank=True)
    itinerary = models.TextField(blank=True)
    inclusions = models.TextField(blank=True)
    exclusions = models.TextField(blank=True)
    flyer_url = models.URLField(blank=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return self.title


class VisaCountry(models.Model):
    country = models.CharField(max_length=100, unique=True)
    visa_type = models.CharField(max_length=100, blank=True)
    price = models.DecimalField(
        max_digits=12, decimal_places=2, null=True, blank=True
    )
    currency = models.CharField(max_length=10, default="PKR")
    processing_time = models.CharField(max_length=100, blank=True)
    requirements = models.TextField(blank=True)
    notes = models.TextField(blank=True)
    image_url = models.URLField(blank=True)
    is_active = models.BooleanField(default=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["country"]

    def __str__(self):
        return self.country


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
        max_digits=12, decimal_places=2, null=True, blank=True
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


class TravelEnquiry(models.Model):
    class ServiceType(models.TextChoices):
        FLIGHTS = "flights", "Flight Services"
        VISAS = "visas", "Visa Services"
        HOTELS = "hotels", "Hotels"
        ESIMS = "esims", "Worldwide E-Sims"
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
    email = models.EmailField()
    phone = models.CharField(max_length=30)
    service = models.CharField(max_length=20, choices=ServiceType.choices)
    package = models.ForeignKey(
        TourPackage,
        on_delete=models.SET_NULL,
        null=True,
        blank=True
    )
    destination = models.CharField(max_length=150, blank=True)
    departure_date = models.DateField(null=True, blank=True)
    number_of_travellers = models.PositiveIntegerField(default=1)
    message = models.TextField(blank=True)
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.NEW
    )
    staff_notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.full_name} - {self.service}"
