"""Replace the original seeded destination text with the customer-friendly version.

Preview first, then apply:
    python manage.py refresh_destination_copy
    python manage.py refresh_destination_copy --apply

Only text that is blank or still exactly matches the original seed is replaced,
so anything staff have edited in Django Admin is left alone.
"""

import hashlib

from django.core.management.base import BaseCommand
from django.db import transaction

from lets_travel_core.management.commands.load_phase13c_destinations import DESTINATIONS
from lets_travel_core.models import Destination, DestinationHighlight

# Fingerprints of the original seed text, used to recognise unedited records.
ORIGINAL_FINGERPRINTS = {
    "hunza": {"short": "4d3a9cb2bcd36571", "description": "73afafb9166d4cb3", "highlight": "856f25180542d275"},
    "skardu": {"short": "935f06cd9e503150", "description": "10fcc0116fac5914", "highlight": "fcbebadc6c9d8c70"},
    "fairy-meadows": {"short": "611ded8935590f6c", "description": "e9242323134e8f24", "highlight": "26245dcd68a5b4a8"},
    "naran-kaghan": {"short": "39cac836d842e328", "description": "4a89051d04b8b529", "highlight": "fa9cc390c9c3d4aa"},
    "swat": {"short": "213ab292175be117", "description": "16babf02e977dd12", "highlight": "41e819b0d13b20bf"},
    "neelum-valley": {"short": "982521f9261e56fb", "description": "45364c11fb3d7c1b", "highlight": "cb292ff9a69ac9fc"},
    "murree-galiyat": {"short": "f32cb7a7ff533ccc", "description": "5163c5b5be245e0c", "highlight": "dbd89894a6fa0f4e"},
    "lahore": {"short": "68d8ba80737de8da", "description": "337869f11baf7158", "highlight": "6d1e0e1a1107deb1"},
    "dubai": {"short": "e3b0c44298fc1c14", "description": "e3b0c44298fc1c14", "highlight": "6e43d59627d41f1a"},
    "abu-dhabi": {"short": "25c60ec70cf5097a", "description": "eb75b275e8a77b36", "highlight": "327f7983e0783280"},
    "istanbul": {"short": "3e1c0e10cc41f571", "description": "bfc0d6fcd87fe781", "highlight": "a6a50f6592d1ea98"},
    "cappadocia": {"short": "d65ab89a4d337f4f", "description": "500740f1dbfdf99c", "highlight": "fa8cae7ea07aa02a"},
    "kuala-lumpur": {"short": "e853cbbcf2e14f40", "description": "02503cfe6d5740b5", "highlight": "8e883627bc5542ac"},
    "langkawi": {"short": "885addcd181ec956", "description": "da994e291f7256ff", "highlight": "24b5e092b5679ab6"},
    "bangkok": {"short": "0fe96cc165a66416", "description": "58bfd74210942f58", "highlight": "805049428ced621f"},
    "phuket": {"short": "c543903de32dcf8a", "description": "57bf902e43573659", "highlight": "2a57a2d44b068081"},
    "baku": {"short": "4f451337006d543d", "description": "aac96210f62fd6d5", "highlight": "b193cc2339988d53"},
    "tashkent": {"short": "579667d26d1fe417", "description": "e16fc3d65311284b", "highlight": "f76ab9026ff1758d"},
    "makkah": {"short": "6b8b0a212f4d54b9", "description": "6579c0b7350b3e64", "highlight": "66af6c45dca92269"},
    "madinah": {"short": "2f45ef5e7b4e878d", "description": "5b3f95c7fe12280e", "highlight": "e8647a47b1dd12d1"},
}


def fingerprint(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]


class Command(BaseCommand):
    help = "Update unedited seeded destination text. Shows a preview unless --apply is given."

    def add_arguments(self, parser):
        parser.add_argument("--apply", action="store_true", help="Save the changes instead of previewing them.")
        parser.add_argument("--slugs", nargs="*", help="Only update these destinations.")

    @transaction.atomic
    def handle(self, *args, **options):
        apply_changes = options["apply"]
        changed = kept = 0

        for item in DESTINATIONS:
            slug = item["slug"]
            if options["slugs"] is not None and slug not in options["slugs"]:
                continue
            original = ORIGINAL_FINGERPRINTS[slug]
            destination = Destination.objects.filter(slug=slug).first()
            if destination is None:
                self.stdout.write(f"{slug}: not in this database, skipped")
                continue

            update_fields = []
            for field, key in (("short_description", "short"), ("description", "description")):
                current = getattr(destination, field)
                if current == item[key]:
                    continue
                if current.strip() and fingerprint(current) != original[key]:
                    kept += 1
                    self.stdout.write(f"{slug}: {field} was edited by staff, kept")
                    continue
                self.stdout.write(f"{slug}: {field}\n    old: {current or '(blank)'}\n    new: {item[key]}")
                setattr(destination, field, item[key])
                update_fields.append(field)
            if update_fields:
                changed += len(update_fields)
                if apply_changes:
                    destination.save(update_fields=update_fields)

            title, description = item["highlight"]
            for highlight in DestinationHighlight.objects.filter(destination=destination, source_url=item["url"]):
                if fingerprint(f"{highlight.title}|{highlight.description}") != original["highlight"]:
                    continue
                self.stdout.write(f"{slug}: highlight\n    old: {highlight.description}\n    new: {description}")
                changed += 1
                if apply_changes:
                    highlight.title = title
                    highlight.description = description
                    highlight.save(update_fields=["title", "description"])

        summary = f"{changed} text field(s) {'updated' if apply_changes else 'would be updated'}, {kept} staff edit(s) kept."
        self.stdout.write(self.style.SUCCESS(summary))
        if changed and not apply_changes:
            self.stdout.write("Preview only. Run again with --apply to save.")
        return None if options["verbosity"] else summary
