"""Validate that the required project structure exists (used by CI).

Exit code 1 lists missing paths.
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

REQUIRED = [
    "main.py",
    "requirements.txt",
    "requirements-dev.txt",
    "README.md",
    "QA_REPORT.md",
    ".gitignore",
    ".gitleaks.toml",
    "build.bat",
    "BitwardenOrganizer.spec",
    "pyproject.toml",
    "design/reference.png",
    "app/__init__.py",
    "app/version.py",
    "app/main_window.py",
    "app/selftest.py",
    "app/core/importer.py",
    "app/core/exporter.py",
    "app/core/categorizer.py",
    "app/core/duplicate_detector.py",
    "app/core/passkey_detector.py",
    "app/core/renamer.py",
    "app/core/review_manager.py",
    "app/ui/dashboard.py",
    "app/ui/all_items.py",
    "app/ui/categories.py",
    "app/ui/duplicates.py",
    "app/ui/passkeys.py",
    "app/ui/rename.py",
    "app/ui/review.py",
    "app/ui/settings.py",
    "app/models/vault.py",
    "app/services/app_state.py",
    "app/services/workers.py",
    "app/utils/safe_io.py",
    "app/resources/icon.ico",
    "app/resources/icon.png",
    "app/resources/sample_vault.json",
    "tests/fixtures/synthetic_vault.json",
    "tests/test_importer.py",
    "tests/test_exporter.py",
    "tests/test_categorizer.py",
    "tests/test_duplicates.py",
    "tests/test_passkeys.py",
    "tests/test_review.py",
    "tests/test_security.py",
    "tests/test_gui.py",
    ".github/workflows/ci-cd.yml",
]


def main() -> int:
    missing = [p for p in REQUIRED if not (ROOT / p).exists()]
    empty = [
        p
        for p in REQUIRED
        if (ROOT / p).is_file() and (ROOT / p).stat().st_size == 0 and not p.endswith("__init__.py")
    ]
    for p in missing:
        print(f"MISSING: {p}")
    for p in empty:
        print(f"EMPTY: {p}")
    if missing or empty:
        return 1
    print(f"Project structure OK ({len(REQUIRED)} required paths)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
