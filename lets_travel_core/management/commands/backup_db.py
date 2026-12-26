from pathlib import Path

from django.core.management.base import BaseCommand, CommandError

from backup_database import create_backup


class Command(BaseCommand):
    help = "Create a unique, integrity-verified SQLite online backup using DATABASES['default']['NAME']."

    def add_arguments(self, parser):
        parser.add_argument("--output-dir", type=str, default=None, help="Directory for the backup file.")
        parser.add_argument(
            "--verify-restore",
            action="store_true",
            help="Copy the snapshot to a temp directory and verify integrity and checksum.",
        )

    def handle(self, *args, **options):
        output_dir = Path(options["output_dir"]) if options["output_dir"] else None
        try:
            info = create_backup(
                output_dir=output_dir,
                verify_restore=options["verify_restore"],
            )
        except Exception as exc:
            raise CommandError(f"Backup failed: {exc}") from exc

        self.stdout.write(
            self.style.SUCCESS(
                f"Verified backup created: {info['backup_path']} "
                f"({info['size_bytes']} bytes, sha256={info['sha256'][:16]}..., "
                f"restore_verified={info['restore_verified']})"
            )
        )
