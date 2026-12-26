"""Compatibility delegate to the repaired project-root backup utility."""

from __future__ import annotations

import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from backup_database import create_backup, main  # noqa: E402, F401

if __name__ == "__main__":
    raise SystemExit(main())
