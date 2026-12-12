import json

from app.services.analysis import compute_stats
from app.services.settings_store import Settings, SettingsStore, config_dir


def test_defaults_when_missing(tmp_path):
    s = SettingsStore(tmp_path / "s.json").load()
    assert s == Settings()


def test_roundtrip(tmp_path):
    store = SettingsStore(tmp_path / "s.json")
    s = Settings(confidence_threshold=0.8, category_folder_prefix="Cat/", write_report=False)
    store.save(s)
    assert store.load() == s


def test_corrupt_file_falls_back(tmp_path):
    p = tmp_path / "s.json"
    p.write_text("{not json")
    assert SettingsStore(p).load() == Settings()


def test_unknown_keys_ignored_and_clamped(tmp_path):
    p = tmp_path / "s.json"
    p.write_text(
        json.dumps({"confidence_threshold": 7, "similarity_threshold": 0.1, "max_file_mb": 0, "bogus": 1})
    )
    s = SettingsStore(p).load()
    assert s.confidence_threshold == 1.0
    assert s.similarity_threshold == 0.5
    assert s.max_file_mb == 1


def test_category_objects_dedupe_and_other():
    s = Settings(categories=[{"name": "A"}, {"name": "A"}])
    names = [c.name for c in s.category_objects()]
    assert names == ["A", "Other"]


def test_config_dir_override(monkeypatch, tmp_path):
    monkeypatch.setenv("BWO_CONFIG_DIR", str(tmp_path))
    assert config_dir() == tmp_path
    monkeypatch.delenv("BWO_CONFIG_DIR")
    assert config_dir().name == "BitwardenOrganizer"


def test_dashboard_stats(vault, analysis):
    s = compute_stats(vault, analysis)
    assert (s.total, s.logins, s.notes, s.cards, s.identities) == (33, 28, 1, 1, 1)
    assert s.other_types == 2
    assert s.passkeys == 4 and s.passkey_items == 4
    assert s.duplicate_groups == len(analysis.duplicates)
    assert s.uncategorized == analysis.uncategorized_count()
    assert round(s.pct(s.logins), 1) == 84.8
    empty = compute_stats(None, None)
    assert empty.total == 0 and empty.pct(1) == 0.0
