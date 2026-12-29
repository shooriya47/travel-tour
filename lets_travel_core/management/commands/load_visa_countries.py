"""Add the starter visa list for /visas/.

Preview first, then apply:
    python manage.py load_visa_countries
    python manage.py load_visa_countries --apply

A country that is already in Django Admin keeps everything staff have entered:
only the newer blank details (flag, region, how the visa is issued, search words)
are filled in. Prices are never set here. They are the agency's own rates and are
added in Django Admin.

Visa rules were read on REVIEWED_ON from the official page stored with each country.
A country without a source has no rules stated, only what we ask applicants for.
"""

from datetime import date

from django.core.management.base import BaseCommand
from django.db import transaction

from lets_travel_core.models import VisaCountry, VisaCountryContentSource

REVIEWED_ON = date(2026, 12, 30)

R = VisaCountry.Region
F = VisaCountry.Format

FULL_FILE = (
    "Passport and any older passports\n"
    "Recent photos in the size the embassy asks for\n"
    "Bank statement and account maintenance certificate\n"
    "Proof of work, business or study\n"
    "Travel plan, hotel and flight reservations\n"
    "Family registration certificate"
)

VISA_COUNTRIES = (
    {
        "country": "United Arab Emirates", "country_code": "ae", "region": R.GULF, "sort_order": 10,
        "visa_format": F.AGENCY, "visa_type": "Tourist visa", "stay": "30 or 60 days",
        "requirements": "Passport copy\nOne photo\nCNIC copy (asked of Pakistani applicants)",
        "good_to_know": "The visa is applied for by a UAE tourism company, hotel or airline on your behalf, not by you at an embassy.",
        "search_words": "UAE Dubai Abu Dhabi Sharjah Emirates",
        "sources": (("Single-entry tourist visa", "GDRFA Dubai", "https://gdrfad.gov.ae/en/node/13896"),),
    },
    {
        "country": "Saudi Arabia", "country_code": "sa", "region": R.GULF, "sort_order": 20,
        "visa_format": F.AGENCY, "visa_type": "Umrah visa",
        "requirements": "Passport\nRecent photo\nYour travel dates and the names of everyone travelling",
        "good_to_know": "We plan the Umrah visa together with your hotels, transport and dates. Ask us which vaccinations are needed for your travel date.",
        "search_words": "KSA Umrah Makkah Madinah Jeddah Riyadh",
    },
    {
        "country": "Türkiye", "country_code": "tr", "region": R.EUROPE, "sort_order": 30,
        "visa_format": F.STICKER, "visa_type": "Tourist visa",
        "requirements": (
            "Passport valid for at least 6 months, with two empty pages\n"
            "Biometric photo, 50 x 60 mm, white background\n"
            "Cover letter about your trip and who is paying\n"
            "Employment letter and three months of salary slips\n"
            "Bank statement for six months and account maintenance certificate\n"
            "Flight and hotel reservations\n"
            "Family or marriage registration certificate\n"
            "NTN or FBR record"
        ),
        "good_to_know": (
            "You hand in the file yourself at the consulate's visa centre. Travellers with a valid US, UK or Schengen visa "
            "may be able to use the e-Visa instead, so tell us if you have one. Do not buy non-refundable tickets before the visa is issued."
        ),
        "search_words": "Turkey Istanbul Cappadocia Antalya",
        "sources": (("Tourist visa checklist", "Consulate General of Türkiye, Karachi", "https://karachi-cg.mfa.gov.tr/Mission/ShowInfoNote/415169"),),
    },
    {
        "country": "Malaysia", "country_code": "my", "region": R.ASIA, "sort_order": 40,
        "visa_format": F.EVISA, "visa_type": "Tourist visa", "stay": "Up to 30 days per entry",
        "processing_time": "About 2 working days",
        "requirements": (
            "Passport valid for more than 6 months from your travel date\n"
            "Passport-size studio photo\n"
            "Return ticket\n"
            "Proof of paid accommodation\n"
            "Birth certificate for a child"
        ),
        "good_to_know": "Weekends, public holidays and system downtime are not counted. Apply at least two weeks before you fly.",
        "search_words": "Kuala Lumpur Langkawi Penang",
        "sources": (
            ("eVISA portal", "Immigration Department of Malaysia", "https://malaysiavisa.imi.gov.my/"),
            ("eVISA questions and answers", "Malaysia eVISA FAQ (usm.my copy)", "https://pbast2024.eng.usm.my/wp-content/uploads/2023/12/FAQ_eVisa.pdf"),
        ),
    },
    {
        "country": "Azerbaijan", "country_code": "az", "region": R.CENTRAL_ASIA, "sort_order": 50,
        "visa_format": F.EVISA, "visa_type": "Tourist visa", "stay": "Up to 30 days",
        "processing_time": "3 working days",
        "requirements": "Passport scan\nTravel dates\nAddress where you will stay",
        "good_to_know": "The e-Visa is for one entry. There is also an urgent service that takes about three hours.",
        "search_words": "Baku Gabala",
        "sources": (
            ("Countries eligible for the e-Visa", "ASAN Visa", "https://evisa.gov.az/en/countries"),
            ("e-Visa stay and decision times", "Ministry of Foreign Affairs of Azerbaijan", "https://tbilisi.mfa.gov.az/en/content/40/evisa"),
        ),
    },
    {
        "country": "Thailand", "country_code": "th", "region": R.ASIA, "sort_order": 60,
        "visa_format": F.EVISA, "visa_type": "Tourist visa",
        "processing_time": "About 14 working days",
        "requirements": (
            "Passport information page\n"
            "Photo taken in the last 6 months\n"
            "Proof that you are living in Pakistan now, such as a utility bill\n"
            "Genuine flight and hotel bookings"
        ),
        "good_to_know": (
            "The days are counted after the embassy receives the visa fee. You must stay in Pakistan while the application is open, "
            "and a fake ticket or hotel booking can lead to a ban."
        ),
        "search_words": "Bangkok Phuket Pattaya",
        "sources": (
            ("Questions and answers on the e-Visa", "Royal Thai Embassy, Islamabad",
             "https://image.mfa.go.th/mfa/0/eb9u2bRVs7/VISA/2025/FAQs_on_Thailand_s_e-visa/FAQs_on_Thailand.pdf"),
        ),
    },
    {
        "country": "United Kingdom", "country_code": "gb", "region": R.EUROPE, "sort_order": 70,
        "visa_format": F.EMBASSY, "visa_type": "Visit visa", "stay": "Up to 6 months",
        "processing_time": "Usually within 3 weeks",
        "requirements": (
            "Passport valid for your whole stay\n"
            "Travel dates and where you will stay\n"
            "What the trip will cost and who is paying\n"
            "Proof of income and work\n"
            "Certified translation of any document not in English"
        ),
        "good_to_know": (
            "You can apply up to 3 months before you travel. You also visit a visa application centre to give fingerprints and a photo, "
            "and the 3 weeks start after that."
        ),
        "search_words": "UK England London Scotland Britain",
        "sources": (("Apply for a Standard Visitor visa", "GOV.UK", "https://www.gov.uk/standard-visitor/apply-standard-visitor-visa"),),
    },
    {
        "country": "Schengen countries", "country_code": "eu", "region": R.EUROPE, "sort_order": 80,
        "visa_format": F.EMBASSY, "visa_type": "Visit visa", "stay": "Up to 90 days in any 180 days",
        "processing_time": "Usually 15 days, up to 45",
        "requirements": (
            "Passport valid for 3 months after you leave the Schengen area\n"
            "Visa form and photo\n"
            "Travel medical insurance\n"
            "Proof of the purpose of your trip, your money and where you will stay\n"
            "Proof that you will return home\n"
            "Fingerprints"
        ),
        "good_to_know": (
            "Apply at the consulate of the country where you will stay longest, between 6 months and 15 days before you travel. "
            "Appointments can be hard to get, so start early."
        ),
        "search_words": "Europe France Germany Italy Spain Netherlands Switzerland Austria Greece Portugal Belgium Sweden Norway Denmark Finland Poland",
        "sources": (("Applying for a Schengen visa", "European Commission", "https://home-affairs.ec.europa.eu/policies/schengen/visa-policy/applying-schengen-visa_en"),),
    },
    {
        "country": "Singapore", "country_code": "sg", "region": R.ASIA, "sort_order": 90,
        "visa_format": F.AGENCY, "visa_type": "Visit visa",
        "processing_time": "Usually 3 to 5 working days",
        "requirements": (
            "Passport copy, valid for at least 6 months from arrival\n"
            "Photo taken in the last 3 months\n"
            "Completed visa form"
        ),
        "good_to_know": "The application goes through an authorised visa agent or a contact in Singapore. Apply in the 30 days before you arrive.",
        "sources": (("Visa requirements", "Immigration and Checkpoints Authority, Singapore", "https://www.ica.gov.sg/enter-depart/entry_requirements/visa_requirements"),),
    },
    {
        "country": "Sri Lanka", "country_code": "lk", "region": R.ASIA, "sort_order": 100,
        "visa_format": F.ETA, "visa_type": "Tourist visa", "stay": "30 days",
        "requirements": "Passport valid for 6 months from arrival\nReturn ticket",
        "good_to_know": "You need the online permit (ETA) before you travel.",
        "search_words": "Colombo Kandy",
        "sources": (("Electronic Travel Authorization", "Department of Immigration and Emigration, Sri Lanka", "https://www.eta.gov.lk/slvisa/"),),
    },
    {
        "country": "Maldives", "country_code": "mv", "region": R.ASIA, "sort_order": 110,
        "visa_format": F.ARRIVAL, "visa_type": "Tourist visa", "stay": "Up to 30 days",
        "processing_time": "At the airport",
        "requirements": "Passport\nReturn ticket\nHotel or resort booking\nOnline traveller declaration",
        "good_to_know": "No visa is needed before you fly. Fill in the online traveller declaration in the 96 hours before your flight. The officer at the airport makes the final decision.",
        "search_words": "Male",
        "sources": (("Visa and passport information", "Maldives High Commission", "https://2026.mdvmission.gov.mv/uk/articles/visa-and-passport-information-17"),),
    },
    {
        "country": "Uzbekistan", "country_code": "uz", "region": R.CENTRAL_ASIA, "sort_order": 120,
        "visa_format": F.EMBASSY, "visa_type": "Tourist visa",
        "requirements": (
            "Passport valid for at least 3 months after the visa ends\n"
            "Two completed application forms\n"
            "Two colour photos, 35 x 45 mm\n"
            "Invitation from a person or company in Uzbekistan"
        ),
        "good_to_know": "Pakistan is not on Uzbekistan's e-Visa list, so an invitation is needed first. Speak to us before you book anything.",
        "search_words": "Tashkent Samarkand Bukhara",
        "sources": (("Visa of the Republic of Uzbekistan", "Ministry of Foreign Affairs, Uzbekistan", "https://gov.uz/en/mfa/pages/o-zbekiston-respublikasi-vizasi"),),
    },
    {
        "country": "United States", "country_code": "us", "region": R.AMERICAS, "sort_order": 130,
        "visa_format": F.EMBASSY, "visa_type": "Visit visa", "requirements": FULL_FILE,
        "good_to_know": "Rules and appointment waits change often. We check the current position with you before you pay any fee.",
        "search_words": "USA America New York",
    },
    {
        "country": "Canada", "country_code": "ca", "region": R.AMERICAS, "sort_order": 140,
        "visa_format": F.EMBASSY, "visa_type": "Visit visa", "requirements": FULL_FILE,
        "good_to_know": "Rules and waiting times change often. We check the current position with you before you pay any fee.",
        "search_words": "Toronto Vancouver Montreal",
    },
    {
        "country": "Australia", "country_code": "au", "region": R.AMERICAS, "sort_order": 150,
        "visa_format": F.EMBASSY, "visa_type": "Visit visa", "requirements": FULL_FILE,
        "good_to_know": "Rules and waiting times change often. We check the current position with you before you pay any fee.",
        "search_words": "Sydney Melbourne",
    },
)

# Details that did not exist before this release, so a blank means "never filled in".
FILL_WHEN_BLANK = ("country_code", "region", "visa_format", "search_words")


class Command(BaseCommand):
    help = "Add missing countries to the visa list. Shows a preview unless --apply is given."

    def add_arguments(self, parser):
        parser.add_argument("--apply", action="store_true", help="Save the changes instead of previewing them.")
        parser.add_argument(
            "--only-when-empty", action="store_true",
            help="Do nothing if there is any visa country already, so a country staff deleted does not come back.",
        )

    @transaction.atomic
    def handle(self, *args, **options):
        if options["only_when_empty"] and VisaCountry.objects.exists():
            self.stdout.write("The visa list already has countries, so nothing was added.")
            return
        added = filled = 0
        for item in VISA_COUNTRIES:
            values = dict(item)
            sources = values.pop("sources", ())
            existing = VisaCountry.objects.filter(country__iexact=values["country"]).first()
            if existing:
                blanks = [field for field in FILL_WHEN_BLANK if values.get(field) and not getattr(existing, field)]
                for field in blanks:
                    setattr(existing, field, values[field])
                if blanks:
                    filled += 1
                    self.stdout.write(f"{existing.country}: kept, filled in {', '.join(blanks)}")
                    if options["apply"]:
                        existing.save(update_fields=blanks)
                continue
            added += 1
            self.stdout.write(f"{values['country']}: new")
            if not options["apply"]:
                continue
            visa_country = VisaCountry.objects.create(**values)
            for title, publisher, url in sources:
                VisaCountryContentSource.objects.create(
                    visa_country=visa_country, title=title, publisher=publisher, source_url=url, reviewed_on=REVIEWED_ON,
                )
        verb = "Added" if options["apply"] else "Preview only: would add"
        self.stdout.write(f"{verb} {added} visa countries and fill in details on {filled}.")
