"""The Android app shares data with the desktop engine through generated files."""

from __future__ import annotations

import json
from pathlib import Path

from tools import gen_android

ROOT = Path(__file__).resolve().parents[1]


def test_generated_android_files_are_up_to_date():
    stale = [
        str(path.relative_to(ROOT))
        for path, text in gen_android.outputs().items()
        if not path.exists() or path.read_text(encoding="utf-8") != text
    ]
    assert not stale, f"run python tools/gen_android.py: {stale}"


def test_golden_file_is_synthetic_and_english():
    doc = json.loads(gen_android.GOLDEN.read_text(encoding="utf-8"))
    assert "SYNTHETIC" in doc["_note"]
    assert doc["fixture"]["merges"], "the fixture must keep a merge case"
    assert doc["export"]["counts"][4] == 1
