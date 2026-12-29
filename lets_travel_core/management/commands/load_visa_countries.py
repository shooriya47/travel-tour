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
        "requirements": (
            "Passport copy, valid for at least 6 months\n"
            "One photo\n"
            "CNIC copy (asked of Pakistani applicants)\n"
            "Return or onward ticket\n"
            "Medical insurance valid in the UAE"
        ),
        "good_to_know": "A licensed UAE tourism company sponsors this visa for you, so you do not apply at an embassy.",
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
        "visa_format": F.EVISA, "visa_type": "Tourist visa",
        "processing_time": "2 to 7 working days",
        "requirements": (
            "Passport valid for more than 6 months from your travel date, with three blank pages\n"
            "Page showing your previous passport number\n"
            "Studio photo, 35 x 50 mm, plain white background\n"
            "Return ticket\n"
            "Proof of paid accommodation\n"
            "Bank statement for the last three months\n"
            "Birth certificate for a child"
        ),
        "good_to_know": (
            "Tourists get a single-entry visa. Apply at least 14 days before you fly. The Immigration Department advises "
            "travellers to submit the application themselves, so we prepare your file and guide you through each step."
        ),
        "search_words": "Kuala Lumpur Langkawi Penang",
        "sources": (("eVISA questions and answers", "Immigration Department of Malaysia", "https://malaysiavisa.imi.gov.my/faq"),),
    },
    {
        "country": "Azerbaijan", "country_code": "az", "region": R.CENTRAL_ASIA, "sort_order": 50,
        "visa_format": F.EVISA, "visa_type": "Tourist visa", "stay": "30 days",
        "processing_time": "3 working days",
        "requirements": (
            "Passport scan, valid for at least 3 months after the e-Visa ends\n"
            "Travel dates\n"
            "Address where you will stay"
        ),
        "good_to_know": "The e-Visa is for one entry. An urgent e-Visa takes about three hours, also on holidays.",
        "search_words": "Baku Gabala",
        "sources": (
            ("About the e-Visa", "ASAN Visa portal", "https://evisa.gov.az/en/information"),
            ("Countries eligible for the e-Visa", "eligible countries", "https://evisa.gov.az/en/countries"),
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
        "requirements": "Passport copy\nRecent photo\nCompleted visa form",
        "good_to_know": (
            "Pakistani passports need a visa. The application goes through an authorised visa agent, or a contact or "
            "travel agent in Singapore."
        ),
        "sources": (("Visa information", "Singapore Ministry of Foreign Affairs", "https://kl.mfa.gov.sg/consular-services/visa-information/"),),
    },
    {
        "country": "Sri Lanka", "country_code": "lk", "region": R.ASIA, "sort_order": 100,
        "visa_format": F.ETA, "visa_type": "Tourist visa", "stay": "30 days",
        "requirements": "Passport\nTravel dates\nReturn ticket",
        "good_to_know": "You need the online permit (ETA) before you arrive. It allows two entries within the 30 days.",
        "search_words": "Colombo Kandy",
        "sources": (("Electronic Travel Authorization", "Department of Immigration and Emigration, Sri Lanka", "https://www.eta.gov.lk/slvisa/"),),
    },
    {
        "country": "Maldives", "country_code": "mv", "region": R.ASIA, "sort_order": 110,
        "visa_format": F.ARRIVAL, "visa_type": "Tourist visa", "stay": "Up to 30 days",
        "processing_time": "At the airport",
        "requirements": (
            "Machine-readable passport, valid for at least 1 month\n"
            "Confirmed return ticket\n"
            "Prepaid hotel or resort booking\n"
            "Enough money for your stay\n"
            "Online traveller declaration"
        ),
        "good_to_know": (
            "You do not apply for a visa before you fly. Fill in the free online traveller declaration in the 96 hours "
            "before you arrive. The officer at the airport makes the final decision."
        ),
        "search_words": "Male",
        "sources": (("Visa and passport information", "Maldives High Commission, London", "https://mdvmission.gov.mv/uk/articles/visa-and-passport-information-17"),),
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

# Details that did not exist before this list was added, so a blank means "never filled in".
FILL_WHEN_BLANK = ("country_code", "region", "visa_format", "search_words")


def untouched(visa_country):
    """True when nobody has saved the record since this command loaded it together with its sources."""
    source = visa_country.content_sources.order_by("created_at").first()
    return bool(
        source and visa_country.updated_at <= source.created_at
        and visa_country.price is None and not visa_country.options.exists()
    )


class Command(BaseCommand):
    help = "Add missing countries to the visa list. Shows a preview unless --apply is given."

    def add_arguments(self, parser):
        parser.add_argument("--apply", action="store_true", help="Save the changes instead of previewing them.")
        parser.add_argument(
            "--only-when-empty", action="store_true",
            help="Add countries only if there are none yet, so a country staff deleted does not come back.",
        )
        parser.add_argument(
            "--refresh", action="store_true",
            help="Also bring starter records that staff never saved up to the rules in this file.",
        )

    @transaction.atomic
    def handle(self, *args, **options):
        save = options["apply"]
        add_missing = not (options["only_when_empty"] and VisaCountry.objects.exists())
        added = filled = refreshed = 0
        for item in VISA_COUNTRIES:
            values = dict(item)
            sources = values.pop("sources", ())
            existing = VisaCountry.objects.filter(country__iexact=values["country"]).first()
            if existing is None:
                if not add_missing:
                    continue
                added += 1
                self.stdout.write(f"{values['country']}: new")
                if save:
                    self.add_sources(VisaCountry.objects.create(**values), sources)
                continue

            if options["refresh"] and untouched(existing):
                values = {"stay": "", "processing_time": "", "good_to_know": "", "requirements": "", **values}
                stored = set(existing.content_sources.values_list("title", "publisher", "source_url"))
                if stored == set(sources) and all(getattr(existing, name) == value for name, value in values.items()):
                    continue
                refreshed += 1
                self.stdout.write(f"{existing.country}: rules updated")
                if save:
                    for name, value in values.items():
                        setattr(existing, name, value)
                    existing.save()
                    existing.content_sources.all().delete()
                    self.add_sources(existing, sources)
                continue

            blanks = [field for field in FILL_WHEN_BLANK if values.get(field) and not getattr(existing, field)]
            if blanks:
                filled += 1
                self.stdout.write(f"{existing.country}: kept, filled in {', '.join(blanks)}")
                for field in blanks:
                    setattr(existing, field, values[field])
                if save:
                    existing.save(update_fields=blanks)

        self.stdout.write(
            f"{'Done' if save else 'Preview only'}: {added} visa countries added, {refreshed} updated, "
            f"blank details filled in on {filled}."
        )

    def add_sources(self, visa_country, sources):
        for title, publisher, url in sources:
            VisaCountryContentSource.objects.create(
                visa_country=visa_country, title=title, publisher=publisher, source_url=url, reviewed_on=REVIEWED_ON,
            )
