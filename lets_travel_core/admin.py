from io import StringIO

from django import forms
from django.contrib import admin, messages
from django.core.exceptions import ValidationError
from django.core.management import call_command

from .security import validate_image_upload

from .models import (
    Country,
    CountryContentSource,
    CountryFlagAsset,
    CustomTripEnquiry,
    DestinationContentSource,
    DestinationHighlight,
    DestinationImage,
    TourPackageContentSource,
    TourPackageImage,
    TourPackageItineraryDay,
    VisaCountryContentSource,
    AviationConsultancyEnquiry,
    B2BEnquiry,
    CustomerReview,
    Destination,
    ESimEnquiry,
    FlightEnquiry,
    HotelEnquiry,
    TourPackage,
    TravelEnquiry,
    TravelInsuranceEnquiry,
    UmrahDeparture,
    UmrahEnquiry,
    VisaCountry,
    VisaEnquiry,
    VisaOption,
)


@admin.register(Destination)
class DestinationAdmin(admin.ModelAdmin):
    actions = ("use_new_website_text",)

    @admin.action(description="Use the new website text (keeps staff edits)", permissions=["change"])
    def use_new_website_text(self, request, queryset):
        """Same as `refresh_destination_copy --apply`, for hosts without a terminal."""
        slugs = list(queryset.values_list("slug", flat=True))
        summary = call_command("refresh_destination_copy", apply=True, slugs=slugs, verbosity=0, stdout=StringIO())
        self.message_user(request, summary, messages.SUCCESS)

    list_display = ("name", "country", "country_record", "city", "region", "category", "is_featured", "is_active", "created_at")
    list_filter = ("region", "country_record", "category", "is_featured", "is_active", "created_at")
    search_fields = ("name", "country", "country_record__name", "city", "region_label", "short_description")
    date_hierarchy = "created_at"
    ordering = ("country", "name")
    prepopulated_fields = {"slug": ("name",)}
    list_per_page = 30
    save_on_top = True
    fieldsets = (
        ("Destination", {"fields": (("name", "slug"), ("country", "country_record", "city"), ("region", "region_label", "category"))}),
        ("Content", {"fields": ("short_description", "description", "image_url"), "description": "Use verified copy and a reviewed image URL."}),
        ("Visibility", {"fields": (("is_featured", "is_active"),), "classes": ("collapse",)}),
        ("Record details", {"fields": ("created_at",), "classes": ("collapse",)}),
    )
    readonly_fields = ("created_at",)


@admin.register(TourPackage)
class TourPackageAdmin(admin.ModelAdmin):
    list_display = ("title", "destination", "category", "price_from", "currency", "price_basis", "price_verified_at", "duration_days", "is_featured", "is_active", "updated_at")
    list_filter = ("category", "currency", "price_basis", "is_featured", "is_active", "validity_start", "validity_end")
    search_fields = ("title", "destination", "cities", "short_description", "destination_page__name", "destination_page__country")
    date_hierarchy = "created_at"
    ordering = ("-is_featured", "-updated_at")
    prepopulated_fields = {"slug": ("title",)}
    list_select_related = ("destination_page",)
    list_per_page = 30
    save_on_top = True
    fieldsets = (
        ("Package identity", {"fields": (("title", "slug"), ("destination", "destination_page"), "countries", ("category", "star_rating"))}),
        ("Description and images", {"fields": ("short_description", "description", "image_url", "secondary_image_url", "flyer_url")}),
        ("Price and duration", {"fields": (("price_from", "currency", "price_basis"), "price_verified_at", ("duration_days", "nights"), "cities")}),
        ("Journey content", {"fields": ("itinerary", "inclusions", "exclusions")}),
        ("Validity and publication", {"fields": (("validity_start", "validity_end", "validity_type"), ("is_featured", "is_active"))}),
        ("Record details", {"fields": ("created_at", "updated_at"), "classes": ("collapse",)}),
    )
    readonly_fields = ("created_at", "updated_at")


@admin.register(VisaCountry)
class VisaCountryAdmin(admin.ModelAdmin):
    list_display = ("country", "region", "visa_format", "price", "currency", "processing_time", "sort_order", "is_active", "updated_at")
    list_editable = ("price", "processing_time", "sort_order", "is_active")
    list_filter = ("is_active", "region", "visa_format", "currency", "updated_at")
    search_fields = ("country", "visa_type", "processing_time", "requirements", "search_words")
    ordering = ("sort_order", "country")
    list_per_page = 60
    fieldsets = (
        ("Country", {"fields": (("country", "country_code"), ("region", "sort_order"), "search_words", "is_active")}),
        ("Visa", {"fields": (("visa_format", "visa_type"), ("stay", "processing_time"), "requirements", "good_to_know")}),
        ("Your rate", {
            "fields": (("price", "currency"),),
            "description": "Use this when there is one rate. For several visas, add a line for each one under \"Visa options and rates\" below.",
        }),
        ("Staff notes and record", {"fields": ("notes", "image_url", "updated_at"), "classes": ("collapse",)}),
    )
    readonly_fields = ("updated_at",)


@admin.register(UmrahDeparture)
class UmrahDepartureAdmin(admin.ModelAdmin):
    list_display = ("departure_date", "return_date", "package", "price_per_person", "currency", "available_seats", "is_active")
    list_filter = ("is_active", "departure_date", "return_date", "currency", "room_sharing")
    search_fields = ("hotel_name", "makkah_hotel", "madinah_hotel", "package__title")
    date_hierarchy = "departure_date"
    ordering = ("departure_date",)
    list_select_related = ("package",)
    list_per_page = 30
    fieldsets = (
        ("Departure", {"fields": ("package", ("departure_date", "return_date"), "is_active")}),
        ("Accommodation", {"fields": ("hotel_name", "makkah_hotel", "madinah_hotel", "room_sharing")}),
        ("Pricing and seats", {"fields": (("price_per_person", "currency"), "available_seats")}),
        ("Description and record", {"fields": ("description", "created_at"), "classes": ("collapse",)}),
    )
    readonly_fields = ("created_at",)


@admin.register(CustomerReview)
class CustomerReviewAdmin(admin.ModelAdmin):
    list_display = ("customer_name", "rating", "source", "is_approved", "created_at")
    list_filter = ("is_approved", "rating", "source", "created_at")
    search_fields = ("customer_name", "review_text", "source")
    date_hierarchy = "created_at"
    ordering = ("-created_at",)
    list_per_page = 30
    fieldsets = (
        ("Review", {"fields": ("customer_name", "rating", "review_text", "source")}),
        ("Publication", {"fields": ("is_approved", "created_at")}),
    )
    readonly_fields = ("created_at",)


class EnquiryAdminBase(admin.ModelAdmin):
    date_hierarchy = "created_at"
    ordering = ("-created_at",)
    list_per_page = 30
    save_on_top = True
    readonly_fields = ("privacy_acknowledged", "marketing_consent", "consent_version", "created_at", "updated_at")


@admin.register(TravelEnquiry)
class TravelEnquiryAdmin(EnquiryAdminBase):
    list_display = ("full_name", "service", "phone", "destination", "status", "created_at")
    list_filter = ("service", "status", "created_at")
    search_fields = ("full_name", "email", "phone", "destination")
    fieldsets = (("Customer request", {"fields": ("full_name", "email", "phone", "service", "destination", "departure_date", "number_of_travellers", "package", "message")}), ("Follow-up", {"fields": ("status", "staff_notes")}), ("Timestamps", {"fields": ("created_at", "updated_at"), "classes": ("collapse",)}))
    readonly_fields = ("created_at", "updated_at")
    list_select_related = ("package",)


@admin.register(FlightEnquiry)
class FlightEnquiryAdmin(EnquiryAdminBase):
    list_display = ("full_name", "origin", "destination", "trip_type", "departure_date", "number_of_adults", "cabin_class", "status", "created_at")
    list_filter = ("status", "trip_type", "cabin_class", "departure_date", "created_at")
    search_fields = ("full_name", "email", "phone", "origin", "destination", "multi_city_routes")
    fieldsets = (("Contact", {"fields": ("full_name", "email", "phone")}), ("Journey", {"fields": ("trip_type", "origin", "destination", "departure_date", "return_date", "multi_city_routes")}), ("Passengers", {"fields": ("number_of_adults", "number_of_children", "number_of_infants", "cabin_class")}), ("Follow-up", {"fields": ("status", "staff_notes", "message")}), ("Timestamps", {"fields": ("created_at", "updated_at"), "classes": ("collapse",)}))
    readonly_fields = ("created_at", "updated_at")


@admin.register(VisaEnquiry)
class VisaEnquiryAdmin(EnquiryAdminBase):
    list_display = ("full_name", "destination_country", "travel_purpose", "intended_travel_date", "number_of_applicants", "status", "created_at")
    list_filter = ("status", "travel_purpose", "destination_country", "intended_travel_date", "created_at")
    search_fields = ("full_name", "email", "phone", "nationality", "destination_country", "visa_type")
    fieldsets = (("Applicant", {"fields": ("full_name", "email", "phone", "nationality")}), ("Visa request", {"fields": ("destination_country", "visa_type", "travel_purpose", "intended_travel_date", "number_of_applicants", "message")}), ("Follow-up", {"fields": ("status", "staff_notes")}), ("Timestamps", {"fields": ("created_at", "updated_at"), "classes": ("collapse",)}))
    readonly_fields = ("created_at", "updated_at")


@admin.register(HotelEnquiry)
class HotelEnquiryAdmin(EnquiryAdminBase):
    list_display = ("full_name", "destination", "hotel_name", "check_in_date", "check_out_date", "number_of_rooms", "status", "created_at")
    list_filter = ("status", "room_preference", "check_in_date", "check_out_date", "created_at")
    search_fields = ("full_name", "email", "phone", "destination", "hotel_name")
    fieldsets = (("Guest", {"fields": ("full_name", "email", "phone")}), ("Stay", {"fields": ("destination", "hotel_name", "check_in_date", "check_out_date", "number_of_rooms", "number_of_adults", "number_of_children", "room_preference", "message")}), ("Follow-up", {"fields": ("status", "staff_notes")}), ("Timestamps", {"fields": ("created_at", "updated_at"), "classes": ("collapse",)}))
    readonly_fields = ("created_at", "updated_at")


@admin.register(ESimEnquiry)
class ESimEnquiryAdmin(EnquiryAdminBase):
    list_display = ("full_name", "destination_country", "travel_start_date", "travel_end_date", "number_of_travellers", "data_plan", "status", "created_at")
    list_filter = ("status", "data_plan", "destination_country", "travel_start_date", "created_at")
    search_fields = ("full_name", "email", "phone", "destination_country", "phone_model")
    fieldsets = (("Traveller", {"fields": ("full_name", "email", "phone")}), ("Connectivity request", {"fields": ("destination_country", "travel_start_date", "travel_end_date", "number_of_travellers", "data_plan", "phone_model", "message")}), ("Follow-up", {"fields": ("status", "staff_notes")}), ("Timestamps", {"fields": ("created_at", "updated_at"), "classes": ("collapse",)}))
    readonly_fields = ("created_at", "updated_at")


@admin.register(UmrahEnquiry)
class UmrahEnquiryAdmin(EnquiryAdminBase):
    list_display = ("full_name", "phone", "preferred_departure_date", "number_of_adults", "number_of_children", "number_of_infants", "room_sharing", "status", "created_at")
    list_filter = ("status", "room_sharing", "preferred_departure_date", "created_at")
    search_fields = ("full_name", "email", "phone", "nationality", "makkah_hotel_preference", "madinah_hotel_preference")
    fieldsets = (("Traveller", {"fields": ("full_name", "email", "phone", "nationality")}), ("Journey and room", {"fields": ("umrah_departure", "preferred_departure_date", "number_of_adults", "number_of_children", "number_of_infants", "room_sharing", "makkah_hotel_preference", "madinah_hotel_preference", "message")}), ("Follow-up", {"fields": ("status", "staff_notes")}), ("Timestamps", {"fields": ("created_at", "updated_at"), "classes": ("collapse",)}))
    readonly_fields = ("created_at", "updated_at")
    list_select_related = ("umrah_departure",)


@admin.register(TravelInsuranceEnquiry)
class TravelInsuranceEnquiryAdmin(EnquiryAdminBase):
    list_display = ("full_name", "destination_country", "departure_date", "return_date", "number_of_travellers", "coverage_type", "status", "created_at")
    list_filter = ("status", "coverage_type", "travel_purpose", "destination_country", "departure_date", "created_at")
    search_fields = ("full_name", "email", "phone", "destination_country", "traveller_ages")
    fieldsets = (("Traveller", {"fields": ("full_name", "email", "phone")}), ("Coverage request", {"fields": ("destination_country", "departure_date", "return_date", "number_of_travellers", "coverage_type", "travel_purpose", "traveller_ages", "message")}), ("Follow-up", {"fields": ("status", "staff_notes")}), ("Timestamps", {"fields": ("created_at", "updated_at"), "classes": ("collapse",)}))
    readonly_fields = ("created_at", "updated_at")


@admin.register(B2BEnquiry)
class B2BEnquiryAdmin(EnquiryAdminBase):
    list_display = ("company_name", "contact_person", "business_type", "country", "status", "created_at")
    list_filter = ("status", "business_type", "country", "created_at")
    search_fields = ("company_name", "contact_person", "designation", "email", "phone", "country")
    fieldsets = (("Business contact", {"fields": ("company_name", "contact_person", "designation", "email", "phone", "country", "website")}), ("Partnership request", {"fields": ("business_type", "services_required", "message")}), ("Follow-up", {"fields": ("status", "staff_notes")}), ("Timestamps", {"fields": ("created_at", "updated_at"), "classes": ("collapse",)}))
    readonly_fields = ("created_at", "updated_at")


@admin.register(AviationConsultancyEnquiry)
class AviationConsultancyEnquiryAdmin(EnquiryAdminBase):
    list_display = ("company_name", "contact_person", "country", "consultancy_area", "project_stage", "status", "created_at")
    list_filter = ("status", "consultancy_area", "project_stage", "country", "expected_start_date", "created_at")
    search_fields = ("company_name", "contact_person", "designation", "email", "phone", "country", "project_details")
    fieldsets = (("Business contact", {"fields": ("company_name", "contact_person", "designation", "email", "phone", "country")}), ("Project", {"fields": ("consultancy_area", "project_stage", "expected_start_date", "project_details", "message")}), ("Follow-up", {"fields": ("status", "staff_notes")}), ("Timestamps", {"fields": ("created_at", "updated_at"), "classes": ("collapse",)}))
    readonly_fields = ("created_at", "updated_at")

class ValidatedAssetForm(forms.ModelForm):
    def clean_image(self):
        image = self.cleaned_data.get("image")
        if image and hasattr(image, "size"):
            # Only validate newly uploaded files (FieldFile on existing unchanged row has no content_type).
            if getattr(image, "content_type", None) or not getattr(image, "_committed", True):
                validate_image_upload(image)
        return image


class SinglePrimaryInlineFormSet(forms.BaseInlineFormSet):
    def clean(self):
        super().clean()
        primary_count = sum(
            1
            for form in self.forms
            if form.cleaned_data
            and not form.cleaned_data.get("DELETE", False)
            and form.cleaned_data.get("is_primary", False)
        )
        if primary_count > 1:
            raise ValidationError("Select only one primary image per gallery.")


class DestinationImageInline(admin.TabularInline):
    model = DestinationImage
    form = ValidatedAssetForm
    formset = SinglePrimaryInlineFormSet
    extra = 0
    fields = ("image", "alt_text", "source_url", "source_creator", "licence_name", "attribution", "verified_on", "sort_order", "is_primary")


class DestinationHighlightInline(admin.TabularInline):
    model = DestinationHighlight
    extra = 0
    fields = ("title", "description", "sort_order", "source_url", "source_name", "reviewed_on")


class DestinationContentSourceInline(admin.TabularInline):
    model = DestinationContentSource
    extra = 0
    fields = ("title", "publisher", "source_url", "reviewed_on", "notes")


class CountryFlagAssetInline(admin.StackedInline):
    model = CountryFlagAsset
    form = ValidatedAssetForm
    extra = 0
    max_num = 1
    fields = ("image", "alt_text", "source_url", "source_creator", "licence_name", "attribution", "verified_on")


class CountryContentSourceInline(admin.TabularInline):
    model = CountryContentSource
    extra = 0
    fields = ("title", "publisher", "source_url", "reviewed_on", "notes")


class TourPackageImageInline(admin.TabularInline):
    model = TourPackageImage
    form = ValidatedAssetForm
    formset = SinglePrimaryInlineFormSet
    extra = 0
    fields = ("image", "alt_text", "source_url", "source_creator", "licence_name", "attribution", "verified_on", "sort_order", "is_primary")


class TourPackageItineraryDayInline(admin.TabularInline):
    model = TourPackageItineraryDay
    extra = 0
    fields = ("day_number", "title", "location", "description")
    ordering = ("day_number",)


class TourPackageContentSourceInline(admin.TabularInline):
    model = TourPackageContentSource
    extra = 0
    fields = ("title", "publisher", "source_url", "reviewed_on", "notes")


class VisaOptionInline(admin.TabularInline):
    model = VisaOption
    extra = 1
    fields = ("name", "is_child", "price", "currency", "price_note", "processing_time", "sort_order")


class VisaCountryContentSourceInline(admin.TabularInline):
    model = VisaCountryContentSource
    extra = 0
    fields = ("title", "publisher", "source_url", "reviewed_on", "notes")


DestinationAdmin.inlines = (DestinationImageInline, DestinationHighlightInline, DestinationContentSourceInline)
TourPackageAdmin.inlines = (TourPackageImageInline, TourPackageItineraryDayInline, TourPackageContentSourceInline)
VisaCountryAdmin.inlines = (VisaOptionInline, VisaCountryContentSourceInline)


@admin.register(Country)
class CountryAdmin(admin.ModelAdmin):
    list_display = ("name", "slug", "iso_code", "region_label", "is_active", "created_at")
    list_filter = ("is_active", "region_label", "created_at")
    search_fields = ("name", "slug", "iso_code", "region_label")
    date_hierarchy = "created_at"
    ordering = ("name",)
    prepopulated_fields = {"slug": ("name",)}
    readonly_fields = ("created_at",)
    inlines = (CountryFlagAssetInline, CountryContentSourceInline)


@admin.register(CountryFlagAsset)
class CountryFlagAssetAdmin(admin.ModelAdmin):
    form = ValidatedAssetForm
    list_display = ("country", "licence_name", "source_creator", "verified_on")
    list_filter = ("licence_name", "verified_on")
    search_fields = ("country__name", "alt_text", "source_url", "source_creator", "licence_name")
    date_hierarchy = "verified_on"
    list_select_related = ("country",)


@admin.register(DestinationImage)
class DestinationImageAdmin(admin.ModelAdmin):
    form = ValidatedAssetForm
    list_display = ("destination", "alt_text", "licence_name", "verified_on", "sort_order", "is_primary")
    list_filter = ("licence_name", "verified_on", "is_primary")
    search_fields = ("destination__name", "destination__country", "alt_text", "source_url", "source_creator", "licence_name")
    date_hierarchy = "verified_on"
    list_select_related = ("destination",)


@admin.register(DestinationHighlight)
class DestinationHighlightAdmin(admin.ModelAdmin):
    list_display = ("title", "destination", "source_name", "reviewed_on", "sort_order")
    list_filter = ("reviewed_on", "destination__country")
    search_fields = ("title", "description", "destination__name", "source_name", "source_url")
    date_hierarchy = "reviewed_on"
    list_select_related = ("destination",)


@admin.register(DestinationContentSource)
class DestinationContentSourceAdmin(admin.ModelAdmin):
    list_display = ("title", "destination", "publisher", "reviewed_on")
    list_filter = ("reviewed_on", "publisher")
    search_fields = ("title", "publisher", "source_url", "destination__name")
    date_hierarchy = "reviewed_on"
    list_select_related = ("destination",)


@admin.register(TourPackageImage)
class TourPackageImageAdmin(admin.ModelAdmin):
    form = ValidatedAssetForm
    list_display = ("package", "alt_text", "licence_name", "verified_on", "sort_order", "is_primary")
    list_filter = ("licence_name", "verified_on", "is_primary")
    search_fields = ("package__title", "alt_text", "source_url", "source_creator", "licence_name")
    date_hierarchy = "verified_on"
    list_select_related = ("package",)


@admin.register(TourPackageItineraryDay)
class TourPackageItineraryDayAdmin(admin.ModelAdmin):
    list_display = ("package", "day_number", "title", "location")
    list_filter = ("day_number",)
    search_fields = ("package__title", "title", "location", "description")
    ordering = ("package", "day_number")
    list_select_related = ("package",)


@admin.register(TourPackageContentSource)
class TourPackageContentSourceAdmin(admin.ModelAdmin):
    list_display = ("title", "package", "publisher", "reviewed_on")
    list_filter = ("reviewed_on", "publisher")
    search_fields = ("title", "publisher", "source_url", "package__title")
    date_hierarchy = "reviewed_on"
    list_select_related = ("package",)


@admin.register(CountryContentSource)
class CountryContentSourceAdmin(admin.ModelAdmin):
    list_display = ("title", "country", "publisher", "reviewed_on")
    list_filter = ("reviewed_on", "publisher")
    search_fields = ("title", "publisher", "source_url", "country__name")
    date_hierarchy = "reviewed_on"
    list_select_related = ("country",)


@admin.register(VisaCountryContentSource)
class VisaCountryContentSourceAdmin(admin.ModelAdmin):
    list_display = ("title", "visa_country", "publisher", "reviewed_on")
    list_filter = ("reviewed_on", "publisher")
    search_fields = ("title", "publisher", "source_url", "visa_country__country")
    date_hierarchy = "reviewed_on"
    list_select_related = ("visa_country",)


@admin.register(CustomTripEnquiry)
class CustomTripEnquiryAdmin(EnquiryAdminBase):
    list_display = ("full_name", "phone", "destination_details", "travel_start_date", "travel_end_date", "travel_style", "status", "created_at")
    list_filter = ("status", "travel_style", "date_flexibility", "created_at")
    search_fields = ("full_name", "email", "phone", "destination_details")
    fieldsets = (
        ("Customer", {"fields": ("full_name", "email", "phone")}),
        ("Destination", {"fields": ("destinations", "destination_details")}),
        ("Dates", {"fields": ("travel_start_date", "travel_end_date", "date_flexibility")}),
        ("Travellers and rooms", {"fields": ("number_of_adults", "number_of_children", "number_of_infants", "number_of_rooms", "room_requirements")}),
        ("Travel style and budget", {"fields": ("travel_style", "budget_amount", "budget_currency")}),
        ("Additional request", {"fields": ("additional_requests",)}),
        ("Follow-up", {"fields": ("status", "staff_notes")}),
        ("Consent & timestamps", {"fields": ("privacy_acknowledged", "marketing_consent", "consent_version", "created_at", "updated_at"), "classes": ("collapse",)}),
    )
    filter_horizontal = ("destinations",)
    readonly_fields = ("privacy_acknowledged", "marketing_consent", "consent_version", "created_at", "updated_at")

