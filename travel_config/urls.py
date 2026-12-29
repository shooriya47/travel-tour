from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import path
from django.views.generic import RedirectView

from lets_travel_core import seo, views

admin.site.site_header = "Let's Travel & Tours — Admin"
admin.site.site_title = "Let's Travel Admin"
admin.site.index_title = "Travel Catalog & Enquiry Management"

handler404 = "lets_travel_core.views.custom_404"
handler500 = "lets_travel_core.views.custom_500"
handler400 = "lets_travel_core.views.custom_400"
handler403 = "lets_travel_core.views.custom_403"

urlpatterns = [
    # SEO
    path("robots.txt", seo.robots_txt, name="robots_txt"),
    path("sitemap.xml", seo.sitemap_xml, name="sitemap_xml"),

    # Core Pages
    path("", views.home, name="home"),
    path("plan-your-trip/", views.custom_trip_wizard, name="custom_trip_wizard"),
    path("destinations/", views.destinations, name="destinations"),
    path("pakistan-tours/", views.pakistan_tours, name="pakistan_tours"),
    path("international-tours/", views.international_tours, name="international_tours"),
    path("countries/", views.country_index, name="country_index"),
    path("countries/<slug:slug>/", views.country_detail, name="country_detail"),
    path("tour-packages/", views.package_catalogue, name="package_catalogue"),
    path("tour-packages/pakistan/", views.pakistan_packages, name="pakistan_packages"),
    path("tour-packages/international/", views.international_packages, name="international_packages"),
    path(
        "destinations/<slug:slug>/",
        views.destination_detail,
        name="destination_detail",
    ),
    path(
        "packages/<slug:slug>/",
        views.package_detail,
        name="package_detail",
    ),
    path("privacy-policy/", views.privacy_policy, name="privacy_policy"),
    path("terms-and-conditions/", views.terms_and_conditions, name="terms_and_conditions"),

    # Friendly URLs for homepage sections
    path("about/", RedirectView.as_view(url="/#about", permanent=True), name="about"),
    path("contact/", RedirectView.as_view(url="/#contact", permanent=True), name="contact"),

    # Service Enquiry Pages (all existing URL names preserved)
    path("flights/", views.flight_enquiry, name="flight_enquiry"),
    path("visas/", views.visa_enquiry, name="visa_enquiry"),
    path("hotels/", views.hotel_enquiry, name="hotel_enquiry"),
    path("esims/", views.esim_enquiry, name="esim_enquiry"),
    path("umrah/", views.umrah_enquiry, name="umrah_enquiry"),
    path(
        "travel-insurance/",
        views.travel_insurance_enquiry,
        name="travel_insurance_enquiry",
    ),
    path("b2b/", views.b2b_enquiry, name="b2b_enquiry"),
    path(
        "aviation-consultancy/",
        views.aviation_consultancy_enquiry,
        name="aviation_consultancy_enquiry",
    ),

    # General Enquiry Endpoints
    path("enquiry/submit/", views.submit_enquiry, name="submit_enquiry"),
    path("enquiry/success/", views.enquiry_success, name="enquiry_success"),

    # Admin (configurable path via DJANGO_ADMIN_URL env var)
    path(settings.ADMIN_URL, admin.site.urls),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
