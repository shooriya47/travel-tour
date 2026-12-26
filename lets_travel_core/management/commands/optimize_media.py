from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand
from PIL import Image, ImageOps


class Command(BaseCommand):
    help = "Create optimized WebP copies for local images in MEDIA_ROOT (max width 1600px) without modifying originals."

    def add_arguments(self, parser):
        parser.add_argument("--max-width", type=int, default=1600)
        parser.add_argument("--quality", type=int, default=82)
        parser.add_argument("--dry-run", action="store_true")

    def handle(self, *args, **options):
        media_root = Path(settings.MEDIA_ROOT)
        if not media_root.is_dir():
            self.stdout.write("MEDIA_ROOT does not exist yet; nothing to optimize.")
            return

        max_w = max(320, min(2400, options["max_width"]))
        quality = max(40, min(95, options["quality"]))
        count = 0
        for path in sorted(media_root.rglob("*")):
            if not path.is_file() or path.suffix.lower() not in {".jpg", ".jpeg", ".png"}:
                continue
            target = path.with_suffix(".webp")
            if target.exists():
                continue
            count += 1
            if options["dry_run"]:
                self.stdout.write(f"[dry-run] Would optimize {path} -> {target}")
                continue
            with Image.open(path) as img:
                img = ImageOps.exif_transpose(img)
                if img.width > max_w:
                    new_h = int(img.height * max_w / img.width)
                    img = img.resize((max_w, new_h), Image.LANCZOS)
                save_img = img if img.mode in ("RGB", "RGBA") else img.convert("RGB")
                save_img.save(target, format="WEBP", quality=quality, method=6)
            self.stdout.write(f"Optimized {path.name} -> {target.name}")

        self.stdout.write(self.style.SUCCESS(f"Done. {count} image(s) processed."))
