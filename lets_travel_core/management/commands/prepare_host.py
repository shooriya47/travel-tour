"""Bring the production database up to date during a Vercel build.

Safe to run on every deployment: it applies pending migrations, makes sure the
shared cache table exists, and loads the destination catalogue and the visa list
only when they are completely empty. It never deletes or overwrites records.
"""

import os

from django.core.management import call_command
from django.core.management.base import BaseCommand

from lets_travel_core.models import Destination


class Command(BaseCommand):
    help = "Apply migrations and first-run data on production deployments."

    def handle(self, *args, **options):
        environment = os.environ.get("VERCEL_ENV", "")
        if environment != "production":
            self.stdout.write(f"Skipped: VERCEL_ENV is {environment or 'not set'}, not production.")
            return
        call_command("migrate", interactive=False, verbosity=1, stdout=self.stdout)
        call_command("createcachetable", verbosity=1, stdout=self.stdout)
        if Destination.objects.exists():
            self.stdout.write("Destinations already exist, so the starter catalogue was not loaded.")
        else:
            call_command("load_phase13c_destinations", stdout=self.stdout)
        call_command("load_visa_countries", apply=True, only_when_empty=True, refresh=True, stdout=self.stdout)
        call_command("load_visa_rates", apply=True, only_when_empty=True, stdout=self.stdout)
        self.stdout.write(self.style.SUCCESS("Database is ready."))
