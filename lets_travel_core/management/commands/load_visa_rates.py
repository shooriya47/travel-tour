"""Add opening visa rates to the list on /visas/.

Preview first, then apply:
    python manage.py load_visa_rates
    python manage.py load_visa_rates --apply

These amounts were asked for by the agency and match the public rates of another Karachi
agency on 30 December 2026. Supplier costs differ, so check each one and change it in
Django Admin under Visa Countries. A country that already has a rate or an option is left alone.

Left as "Ask us" on purpose:
- Sri Lanka: the government lists the 30-day tourist ETA as free for Pakistani passports,
  so any charge is a service fee for the agency to set.
- Maldives, United Kingdom, Schengen countries and United States: no public rate to match.
"""

from decimal import Decimal

from django.core.management.base import BaseCommand
from django.db import transaction

from lets_travel_core.models import VisaCountry, VisaOption

SERVICE = "+ service charges"
CHILD = True

# country: (option, amount, currency, added to the rate, child rate)
RATES = {
    "United Arab Emirates": (
        ("30 days", 320, "AED", "", False), ("30 days", 90, "AED", "", CHILD),
        ("60 days", 490, "AED", "", False), ("60 days", 180, "AED", "", CHILD),
    ),
    "Saudi Arabia": (
        ("Umrah visa, 10 days", 480, "SAR", "+ transport", False),
        ("Umrah visa, 15 days", 490, "SAR", "+ transport", False),
        ("Umrah visa, 20 days", 500, "SAR", "+ transport", False),
        ("Umrah visa, 28 days", 525, "SAR", "+ transport", False),
        ("Umrah visa, 80 days, with Absher", 610, "SAR", "+ transport", False),
    ),
    # The e-Visa is only for some travellers, so the list must not show its price as the general one.
    "Türkiye": (
        ("Visa sticker", None, "PKR", "", False),
        ("e-Visa, if you hold a valid US, UK or Schengen visa", 23500, "PKR", "", False),
    ),
    "Malaysia": (("e-Visa, single entry", 12500, "PKR", "", False),),
    "Thailand": (("Single entry", 16000, "PKR", "", False), ("Multiple entry", 70000, "PKR", "", False)),
    "Singapore": (
        ("Through the consulate, double entry", 12500, "PKR", "", False),
        ("Online, single entry", 14500, "PKR", "", False),
    ),
    "Azerbaijan": (("Standard", 11500, "PKR", "", False), ("Urgent", 23500, "PKR", "", False)),
    "Uzbekistan": (("30 days", 42000, "PKR", "", False),),
    "Australia": (("Visit visa", 200, "AUD", SERVICE, False),),
    "Canada": (("Visit visa", 185, "CAD", SERVICE, False),),
}


class Command(BaseCommand):
    help = "Add opening visa rates where staff have entered none. Shows a preview unless --apply is given."

    def add_arguments(self, parser):
        parser.add_argument("--apply", action="store_true", help="Save the rates instead of previewing them.")
        parser.add_argument(
            "--only-when-empty", action="store_true", help="Do nothing if any country has a rate already.",
        )

    @transaction.atomic
    def handle(self, *args, **options):
        if options["only_when_empty"] and (
            VisaOption.objects.exists() or VisaCountry.objects.filter(price__isnull=False).exists()
        ):
            self.stdout.write("There are rates already, so none were added.")
            return
        priced = 0
        for country, rates in RATES.items():
            visa_country = VisaCountry.objects.filter(country__iexact=country).first()
            if visa_country is None or visa_country.price is not None or visa_country.options.exists():
                self.stdout.write(f"{country}: left alone")
                continue
            priced += 1
            for order, (name, amount, currency, note, is_child) in enumerate(rates):
                self.stdout.write(f"{country}: {name}{' (child)' if is_child else ''} = {currency} {amount or 'Ask us'} {note}")
                if options["apply"]:
                    VisaOption.objects.create(
                        visa_country=visa_country, name=name, price=None if amount is None else Decimal(amount),
                        currency=currency, price_note=note, is_child=is_child, sort_order=order,
                    )
        self.stdout.write(f"{'Done' if options['apply'] else 'Preview only'}: rates for {priced} countries.")
