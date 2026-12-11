"""Russian interface: dictionary completeness and rendering."""

from __future__ import annotations

import re
import sys
from pathlib import Path

import pytest

from app import i18n
from app.i18n_ru import RU

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from i18n_strings import all_strings

PLACEHOLDER = re.compile(r"\{[a-z_]*\}")


@pytest.fixture
def russian():
    i18n.set_language("ru")
    yield
    i18n.set_language("en")


def test_every_ui_string_has_a_russian_translation():
    missing = sorted(s for s in all_strings() if s not in RU)
    assert not missing, f"Missing Russian translations: {missing}"


def test_translations_keep_placeholders():
    for en, ru in RU.items():
        assert sorted(PLACEHOLDER.findall(en)) == sorted(PLACEHOLDER.findall(ru)), en


def test_translations_are_not_empty():
    assert all(v.strip() for v in RU.values())


def test_default_language_is_russian(tmp_path):
    from app.services.settings_store import Settings, SettingsStore

    assert Settings().language == "ru"
    store = SettingsStore(tmp_path / "s.json")
    s = Settings()
    s.language = "en"
    store.save(s)
    assert store.load().language == "en"
    s.language = "xx"
    assert s.validated().language == "ru"


def test_tr_and_untr(russian):
    assert i18n.tr("Dashboard") == "Главная"
    assert i18n.tr("Not in dictionary") == "Not in dictionary"
    assert i18n.untr("Финансы", ["Email", "Finance"]) == "Finance"
    assert i18n.untr("Custom", ["Email"]) == "Custom"


def test_english_mode_is_identity():
    i18n.set_language("en")
    assert i18n.tr("Dashboard") == "Dashboard"
    i18n.set_language("zz")  # unknown -> default (Russian)
    assert i18n.language() == "ru"
    i18n.set_language("en")


@pytest.mark.parametrize(
    ("n", "form"), [(1, "файл"), (2, "файла"), (5, "файлов"), (11, "файлов"), (21, "файл"), (104, "файла")]
)
def test_plural_ru(n, form):
    assert i18n.plural_ru(n, "файл", "файла", "файлов") == form


def test_main_window_in_russian(russian, qtbot, tmp_path, vault_file):
    from app.main_window import MainWindow
    from app.services.app_state import AppState
    from app.services.settings_store import SettingsStore

    state = AppState(SettingsStore(tmp_path / "settings.json"))
    win = MainWindow(state)
    win.quiet = True
    qtbot.addWidget(win)
    win.show()
    assert win.nav["dashboard"].text() == "Главная"
    assert win.nav["review"].text() == "Проверка изменений"
    vault, analysis = state.import_job(str(vault_file))
    state.set_vault(vault, analysis)
    for key in win.pages:
        win.go(key)
        qtbot.wait(5)
    assert state.activities[0].title == "Импорт завершён"
    assert win.pages["dashboard"].header.title.text() == "Главная"


def test_russian_errors_and_export_report(russian, tmp_path, raw_vault):
    import json

    from app.core.exporter import write_export
    from app.core.importer import ImportErrorBW, parse_document, parse_text
    from app.core.review_manager import ChangeAction, ReviewManager

    with pytest.raises(ImportErrorBW, match="зашифрованный"):
        parse_text(json.dumps({"encrypted": True, "items": []}))
    vault = parse_document(raw_vault)
    it = vault.items[0]
    rm = ReviewManager()
    c = rm.propose(it.key, it.name, ChangeAction.CHANGE_CATEGORY, "", "Finance")
    rm.approve([c.change_id])
    res = write_export(vault, rm.changes, tmp_path / "out.json")
    doc = json.loads((tmp_path / "out.json").read_text(encoding="utf-8"))
    assert any(f["name"] == "Финансы" for f in doc["folders"])
    assert "Отчёт об экспорте" in Path(res.report_path).read_text(encoding="utf-8")


def test_russian_layout_fits_minimum_window(russian, qtbot, tmp_path, vault_file):
    from app.main_window import MIN_H, MIN_W, MainWindow
    from app.services.app_state import AppState
    from app.services.settings_store import SettingsStore

    state = AppState(SettingsStore(tmp_path / "settings.json"))
    win = MainWindow(state)
    win.quiet = True
    qtbot.addWidget(win)
    win.show()
    state.set_vault(*state.import_job(str(vault_file)))
    win.resize(MIN_W, MIN_H)
    qtbot.wait(20)
    hint = win.minimumSizeHint()
    assert hint.width() <= MIN_W and hint.height() <= MIN_H
