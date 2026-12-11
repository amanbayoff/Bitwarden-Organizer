"""Shared pytest fixtures. All vault data used in tests is SYNTHETIC."""

from __future__ import annotations

import json
import os
import shutil
from pathlib import Path

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

FIXTURES = Path(__file__).parent / "fixtures"


@pytest.fixture(autouse=True)
def _isolated_config(tmp_path, monkeypatch):
    """Never touch the real user profile while testing (and test in English by default)."""
    from app import i18n

    i18n.set_language("en")
    monkeypatch.setenv("BWO_CONFIG_DIR", str(tmp_path / "config"))


@pytest.fixture
def fixture_path() -> Path:
    return FIXTURES / "synthetic_vault.json"


@pytest.fixture
def vault_file(tmp_path, fixture_path) -> Path:
    """A private copy of the synthetic vault inside tmp_path."""
    dst = tmp_path / "vault.json"
    shutil.copyfile(fixture_path, dst)
    return dst


@pytest.fixture
def raw_vault(fixture_path) -> dict:
    return json.loads(fixture_path.read_text(encoding="utf-8"))


@pytest.fixture
def vault(vault_file):
    from app.core.importer import load_file

    return load_file(vault_file)


@pytest.fixture
def analysis(vault):
    from app.services.analysis import analyze

    return analyze(vault)


def make_large_raw(n: int) -> dict:
    """Generate a large SYNTHETIC export in memory."""
    brands = [
        "google.com",
        "github.com",
        "netflix.com",
        "amazon.com",
        "paypal.com",
        "example.org",
        "spotify.com",
        "dropbox.com",
        "reddit.com",
        "zoom.us",
    ]
    items = []
    for i in range(n):
        dom = brands[i % len(brands)]
        items.append(
            {
                "id": f"00000000-0000-4000-8000-{i:012d}",
                "type": 1,
                "name": f"{dom} login {i}",
                "folderId": None,
                "organizationId": None,
                "favorite": False,
                "notes": None,
                "fields": [],
                "reprompt": 0,
                "collectionIds": None,
                "login": {
                    "username": f"user{i % 97}@example.com",
                    "password": f"synthetic-{i}",
                    "totp": None,
                    "uris": [{"match": None, "uri": f"https://{dom}/"}],
                },
            }
        )
    return {"encrypted": False, "folders": [], "items": items}
