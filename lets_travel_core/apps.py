from django.apps import AppConfig
from django.db.backends.signals import connection_created


def _configure_sqlite(sender, connection, **kwargs):
    """Enable WAL mode, fast synchronous writes, and foreign keys for SQLite."""
    if connection.vendor == "sqlite":
        with connection.cursor() as cursor:
            cursor.execute("PRAGMA journal_mode=WAL;")
            cursor.execute("PRAGMA synchronous=NORMAL;")
            cursor.execute("PRAGMA foreign_keys=ON;")
            cursor.execute("PRAGMA busy_timeout=20000;")


class LetsTravelCoreConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "lets_travel_core"

    def ready(self):
        connection_created.connect(_configure_sqlite)
