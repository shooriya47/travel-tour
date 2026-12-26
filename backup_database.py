"""Safe, integrity-verified SQLite Online Backup utility for Let's Travel & Tours.

Always resolves the actual configured Django database path from
`settings.DATABASES['default']['NAME']`, uses SQLite's Online Backup API,
creates unique filenames with an exclusive no-overwrite guard, verifies
`PRAGMA integrity_check` read-only, writes a SHA-256 sidecar checksum, and
optionally performs a disposable restore test.
"""

from __future__ import annotations

import argparse
import hashlib
import logging
import os
import secrets
import shutil
import sqlite3
import sys
import tempfile
from datetime import datetime
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent
logger = logging.getLogger("lets_travel_core.backup")


def _ensure_django() -> Path:
    if str(PROJECT_ROOT) not in sys.path:
        sys.path.insert(0, str(PROJECT_ROOT))
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "travel_config.settings")
    import django  # noqa: PLC0415

    django.setup()
    from django.conf import settings  # noqa: PLC0415

    db_conf = settings.DATABASES["default"]
    engine = db_conf.get("ENGINE", "")
    if "sqlite" not in engine:
        raise RuntimeError(
            f"SQLite online backup only supports SQLite databases (configured: {engine})."
        )
    db_name = db_conf.get("NAME")
    if not db_name or str(db_name) == ":memory:":
        raise RuntimeError("Configured SQLite database is empty or in-memory.")
    db_path = Path(db_name).resolve()
    if not db_path.is_file():
        raise FileNotFoundError(f"Configured database file does not exist: {db_path}")
    return db_path


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _verify_sqlite_file(path: Path) -> dict[str, int]:
    uri = f"file:{path.as_posix()}?mode=ro"
    conn = sqlite3.connect(uri, uri=True)
    try:
        result = conn.execute("PRAGMA integrity_check;").fetchall()
        if result != [("ok",)]:
            raise RuntimeError(f"SQLite integrity check failed for {path}: {result}")
        tables = [
            row[0]
            for row in conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table' "
                "AND name NOT LIKE 'sqlite_%' ORDER BY name"
            ).fetchall()
        ]
        return {
            tbl: conn.execute(f'SELECT COUNT(*) FROM "{tbl}"').fetchone()[0]
            for tbl in tables
        }
    finally:
        conn.close()


def _reserve_unique_path(output_dir: Path, stem: str, suffix: str = ".sqlite3") -> Path:
    output_dir.mkdir(parents=True, exist_ok=True)
    for _ in range(20):
        token = secrets.token_hex(4)
        candidate = output_dir / f"{stem}_{token}{suffix}"
        try:
            fd = os.open(str(candidate), os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
            os.close(fd)
            return candidate
        except FileExistsError:
            continue
    raise RuntimeError("Could not allocate a unique backup filename.")


def create_backup(
    output_dir: Path | None = None,
    verify_restore: bool = False,
    db_path_override: Path | None = None,
) -> dict:
    source_db = Path(db_path_override).resolve() if db_path_override else _ensure_django()
    if not source_db.is_file():
        raise FileNotFoundError(f"Database file not found: {source_db}")

    target_dir = Path(output_dir).resolve() if output_dir else (PROJECT_ROOT / "backups")
    timestamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
    backup_path = _reserve_unique_path(target_dir, f"db_backup_{timestamp}")

    try:
        src = sqlite3.connect(str(source_db))
        dst = sqlite3.connect(str(backup_path))
        try:
            src.backup(dst)
        finally:
            dst.close()
            src.close()

        counts = _verify_sqlite_file(backup_path)
        checksum = _sha256(backup_path)
        checksum_path = backup_path.with_suffix(backup_path.suffix + ".sha256")
        checksum_path.write_text(f"{checksum}  {backup_path.name}\n", encoding="utf-8")

        restore_verified = False
        if verify_restore:
            with tempfile.TemporaryDirectory(prefix="ltt_restore_test_") as tmp_dir:
                restored_db = Path(tmp_dir) / "restored.sqlite3"
                shutil.copy2(backup_path, restored_db)
                restored_counts = _verify_sqlite_file(restored_db)
                if restored_counts != counts:
                    raise RuntimeError("Disposable restore table counts do not match backup.")
                if _sha256(restored_db) != checksum:
                    raise RuntimeError("Disposable restore checksum mismatch.")
                restore_verified = True

        result = {
            "source_db": str(source_db),
            "backup_path": str(backup_path),
            "checksum_path": str(checksum_path),
            "size_bytes": backup_path.stat().st_size,
            "sha256": checksum,
            "table_count": len(counts),
            "total_rows": sum(counts.values()),
            "restore_verified": restore_verified,
        }
        logger.info(
            "Database backup verified: path=%s size=%d tables=%d restore_verified=%s",
            backup_path.name,
            result["size_bytes"],
            result["table_count"],
            restore_verified,
        )
        return result
    except Exception:
        if backup_path.exists() and backup_path.stat().st_size == 0:
            backup_path.unlink(missing_ok=True)
        raise


def main(argv: list[str] | None = None) -> int:
    logging.basicConfig(level=logging.INFO, format="[%(asctime)s] %(levelname)s: %(message)s")
    parser = argparse.ArgumentParser(description="Create a verified SQLite online backup.")
    parser.add_argument("--output-dir", type=Path, default=None, help="Backup directory.")
    parser.add_argument(
        "--verify-restore",
        action="store_true",
        help="Perform a disposable restore integrity and checksum test.",
    )
    args = parser.parse_args(argv)
    try:
        info = create_backup(output_dir=args.output_dir, verify_restore=args.verify_restore)
        print("Database backup created and verified.")
        print(f"  Source:   {info['source_db']}")
        print(f"  Backup:   {info['backup_path']} ({info['size_bytes']} bytes)")
        print(f"  SHA-256:  {info['sha256']}")
        print(f"  Tables:   {info['table_count']} ({info['total_rows']} total rows)")
        print(f"  Restore test: {'PASSED' if info['restore_verified'] else 'skipped'}")
        return 0
    except Exception as error:
        logger.error("BACKUP FAILED: %s", error)
        print(f"BACKUP FAILED: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
