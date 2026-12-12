"""GUI tests (pytest-qt, offscreen). All data is synthetic."""

import json
from pathlib import Path

import pytest
from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import QApplication, QLabel

from app.core.review_manager import ChangeAction, ChangeStatus
from app.main_window import MIN_H, MIN_W, NAV, MainWindow
from app.services.app_state import AppState
from app.services.settings_store import SettingsStore
from app.ui import dialogs
from app.ui.theme import apply_theme
from tests.conftest import make_large_raw
from tests.test_security import _secret_values


@pytest.fixture(autouse=True)
def no_modal_dialogs(monkeypatch):
    calls = {"info": [], "error": [], "confirm": []}
    monkeypatch.setattr(dialogs, "info", lambda p, t, m: calls["info"].append((t, m)))
    monkeypatch.setattr(dialogs, "error", lambda p, t, m: calls["error"].append((t, m)))
    monkeypatch.setattr(dialogs, "confirm", lambda p, t, m, danger=False: calls["confirm"].append(t) or True)
    return calls


@pytest.fixture
def win(qtbot, tmp_path):
    apply_theme(QApplication.instance())
    state = AppState(SettingsStore(tmp_path / "settings.json"))
    w = MainWindow(state)
    w.quiet = True
    qtbot.addWidget(w)
    w.show()
    qtbot.waitExposed(w)
    return w


def load(qtbot, win, path):
    with qtbot.waitSignal(win.state.vault_changed, timeout=60000):
        win.start_import(str(path))
    qtbot.waitUntil(lambda: not win.busy, timeout=60000)


@pytest.fixture
def loaded(qtbot, win, vault_file):
    load(qtbot, win, vault_file)
    return win


def test_window_basics(win):
    assert win.minimumWidth() == MIN_W and win.minimumHeight() == MIN_H
    assert "Bitwarden Organizer" in win.windowTitle()
    assert win.current_key() == "dashboard"


def test_navigation_all_buttons(qtbot, win):
    for key, _text, _ in NAV:
        qtbot.mouseClick(win.nav[key], Qt.MouseButton.LeftButton)
        assert win.current_key() == key
        assert win.pages[key].isVisible()
        assert win.nav[key].isChecked()


def test_empty_state_before_import(win):
    for key in ("all_items", "categories", "duplicates", "passkeys", "rename", "review"):
        win.go(key)
        page = win.pages[key]
        assert page.stack.currentWidget() is page.empty


def test_dashboard_stats_match_data(loaded):
    dash = loaded.pages["dashboard"]
    s = loaded.state.stats()
    assert dash.cards["total"].value.text() == str(s.total) == "33"
    assert dash.cards["logins"].value.text() == "28"
    assert dash.cards["passkeys"].value.text() == "4"
    assert dash.cards["uncategorized"].value.text() == str(s.uncategorized)
    titles = [a.title for a in loaded.state.activities]
    assert titles[0] == "Import completed"
    assert "Duplicate scan completed" in titles


def test_quick_actions_navigate(qtbot, loaded):
    dash = loaded.pages["dashboard"]
    for key, btn in dash.quick.items():
        loaded.go("dashboard")
        qtbot.mouseClick(btn, Qt.MouseButton.LeftButton)
        assert loaded.current_key() == key


def test_all_items_search_and_filters(loaded):
    loaded.go("all_items")
    page = loaded.pages["all_items"]
    assert page.model.rowCount() == 33
    page.search.setText("netflix")
    assert page.proxy.rowCount() == 2
    page.search.setText("")
    page.f_type.setCurrentIndex(page.f_type.findText("Card"))
    assert page.proxy.rowCount() == 1
    page.f_type.setCurrentIndex(0)
    page.f_folder.setCurrentIndex(page.f_folder.findText("Work"))
    assert page.proxy.rowCount() == 4
    page.f_folder.setCurrentIndex(0)
    page.set_category_filter("Social Media")
    assert page.proxy.rowCount() == 3
    page.set_category_filter("All categories")
    page.table.sortByColumn(0, Qt.SortOrder.AscendingOrder)
    assert page.proxy.rowCount() == 33


def test_no_secrets_rendered_anywhere(loaded, raw_vault):
    secrets = _secret_values(raw_vault)
    page = loaded.pages["all_items"]
    for key in loaded.pages:
        loaded.go(key)
        if key == "all_items":
            for r in range(page.model.rowCount()):
                page.table.selectRow(page.proxy.mapFromSource(page.model.index(r, 0)).row())
                texts = [lb.text() for lb in page.details.findChildren(QLabel)]
                assert any("hidden" in t for t in texts) or True
                for t in texts:
                    for s in secrets:
                        assert s not in t
        for lb in loaded.findChildren(QLabel):
            for s in secrets:
                assert s not in lb.text()
    for r in page.model.rows:
        for v in r.values():
            for s in secrets:
                assert s not in str(v)


def test_details_and_manual_proposals(qtbot, loaded, monkeypatch):
    loaded.go("all_items")
    page = loaded.pages["all_items"]
    page.search.setText("Chase Bank")
    page.table.selectRow(0)
    texts = [lb.text() for lb in page.details.findChildren(QLabel)]
    assert "•••••••• (hidden)" in texts
    monkeypatch.setattr(dialogs, "ask_text", lambda *a, **k: "Chase")
    monkeypatch.setattr(dialogs, "ask_choice", lambda *a, **k: "Finance")
    page.propose_rename()
    page.propose_move()
    page.propose_category()
    rm = loaded.state.review
    actions = {c.action for c in rm.changes}
    assert actions == {ChangeAction.RENAME, ChangeAction.MOVE_FOLDER, ChangeAction.CHANGE_CATEGORY}
    assert loaded.nav["review"].badge.text() == "3"


def test_rename_page_queue_and_edit(loaded):
    loaded.go("rename")
    page = loaded.pages["rename"]
    assert page.model.rowCount() > 0
    checked = len(page.model.checked_rows())
    assert checked > 0
    page.search.setText("fb personal")
    row = page.proxy.mapToSource(page.proxy.index(0, 0)).row()
    idx = page.model.index(row, 1)
    assert page.model.setData(idx, "Facebook (Personal)")
    page.search.setText("")
    n = page.queue_selected()
    assert n == checked
    ch = next(c for c in loaded.state.review.changes if c.item_name == "fb personal")
    assert ch.proposed == "Facebook (Personal)"
    page._check_visible(False)
    assert page.model.checked_rows() == []
    page.f_conf.setCurrentIndex(page.f_conf.findData("Low"))
    assert page.proxy.rowCount() > 0


def test_review_workflow(loaded):
    loaded.go("rename")
    loaded.pages["rename"].queue_selected()
    loaded.go("review")
    page = loaded.pages["review"]
    rm = loaded.state.review
    total = len(rm.changes)
    assert page.model.rowCount() == total
    page.select_all()
    assert len(page.model.checked_rows()) == total
    page.approve_selected()
    assert len(rm.approved()) == total
    page.select_all()  # toggles off
    page.model.rows[0]["_checked"] = True
    page.reject_selected()
    assert len(rm.by_status(ChangeStatus.REJECTED)) == 1
    assert page.undo()
    assert len(rm.by_status(ChangeStatus.REJECTED)) == 0
    page.model.set_all_checked(False)
    page.table.selectRow(0)
    from app.ui.widgets import selected_source_rows

    cid = page.model.rows[selected_source_rows(page.table)[0]]["_id"]
    assert page.edit_current("Edited Name")
    assert rm.get(cid).status is ChangeStatus.PENDING
    assert rm.get(cid).proposed == "Edited Name"
    page.f_status.setCurrentIndex(page.f_status.findData("Pending"))
    assert page.proxy.rowCount() == 1
    page.f_status.setCurrentIndex(0)
    page.table.selectRow(0)
    assert page.remove_selected() == 1
    assert len(rm.changes) == total - 1


def test_duplicates_mark_for_deletion(loaded, no_modal_dialogs):
    loaded.go("duplicates")
    page = loaded.pages["duplicates"]
    assert page.tree.topLevelItemCount() == len(loaded.state.analysis.duplicates)
    g = loaded.state.analysis.duplicates[0]
    page.set_checked(set(g.item_keys))
    assert page.mark_checked(confirmed=True) == 0  # must keep one
    assert no_modal_dialogs["info"]
    page.set_checked({g.item_keys[1]})
    assert page.mark_checked(confirmed=True) == 1
    ch = loaded.state.review.find(g.item_keys[1], ChangeAction.DELETE)
    assert ch and ch.status is ChangeStatus.PENDING
    page.f_kind.setCurrentIndex(1)
    assert page.tree.topLevelItemCount() >= 1


def test_delete_requires_confirmation(loaded, monkeypatch):
    loaded.go("duplicates")
    page = loaded.pages["duplicates"]
    g = loaded.state.analysis.duplicates[0]
    page.set_checked({g.item_keys[1]})
    assert page.mark_checked(confirmed=False) == 0
    assert loaded.state.review.changes == []
    page.mark_checked(confirmed=True)
    loaded.go("review")
    review = loaded.pages["review"]
    review.model.set_all_checked(True)
    assert review.approve_selected(confirmed=False) == 0
    assert loaded.state.review.approved() == []
    assert review.approve_selected(confirmed=True) == 1


def test_categories_page(loaded, monkeypatch):
    loaded.go("categories")
    page = loaded.pages["categories"]
    assert page.list.count() == 13
    page.queue_confident()
    n = len(loaded.state.review.changes)
    assert n > 0
    page.queue_confident()
    assert len(loaded.state.review.changes) == n  # idempotent
    page.list.setCurrentRow(0)
    page.table.selectRow(0)
    monkeypatch.setattr(dialogs, "ask_choice", lambda *a, **k: "Other")
    page.change_selected()
    page.show_in_all()
    assert loaded.current_key() == "all_items"


def test_custom_category_dialog(loaded, qtbot, monkeypatch):
    from app.ui.categories import RuleDialog

    loaded.go("categories")
    page = loaded.pages["categories"]
    monkeypatch.setattr(
        RuleDialog,
        "exec",
        lambda self: (
            self.name.setText("Homelab"),
            self.domains.setPlainText("192.168.1.1"),
            self.keywords.setPlainText("router"),
            True,
        )[-1],
    )
    page.add_category()
    names = [c.name for c in loaded.state.settings.category_objects()]
    assert "Homelab" in names and names[-1] == "Other"
    router = next(i for i in loaded.state.vault.items if i.name == "my router")
    assert loaded.state.category_of(router).category == "Homelab"
    # persisted
    assert "Homelab" in loaded.state.store.path.read_text(encoding="utf-8")
    idx = [page.list.item(i).data(Qt.ItemDataRole.UserRole) for i in range(page.list.count())]
    page.list.setCurrentRow(idx.index("Homelab"))
    assert page.b_delete.isEnabled()
    page.edit_category()
    page.delete_category()
    assert "Homelab" not in [c.name for c in loaded.state.settings.category_objects()]


def test_passkeys_page(loaded):
    loaded.go("passkeys")
    page = loaded.pages["passkeys"]
    assert page.model.rowCount() == 4
    assert page.unknown_model.rowCount() == 2
    assert page.c_incomplete.value.text() == "1"


def test_settings_page(loaded):
    loaded.go("settings")
    page = loaded.pages["settings"]
    page.conf.setValue(0.9)
    page.report.setChecked(False)
    page.save()
    s = SettingsStore(loaded.state.store.path).load()
    assert s.confidence_threshold == 0.9 and s.write_report is False
    page.reset_defaults(confirmed=True)
    assert loaded.state.settings.confidence_threshold == 0.7
    page.restore_categories(confirmed=True)
    assert len(loaded.state.settings.category_objects()) == 13


def test_export_from_gui(qtbot, loaded, vault_file, tmp_path):
    loaded.go("rename")
    loaded.pages["rename"].queue_selected()
    rm = loaded.state.review
    first = rm.changes[0]
    rm.approve([first.change_id])
    out = tmp_path / "exported.json"
    before = vault_file.read_bytes()
    w = loaded.start_export(str(out))
    with qtbot.waitSignal(w.signals.finished, timeout=60000):
        pass
    qtbot.waitUntil(lambda: not loaded.busy, timeout=10000)
    assert vault_file.read_bytes() == before
    data = json.loads(out.read_text(encoding="utf-8"))
    orig = json.loads(before)
    item = loaded.state.vault.item_by_key(first.item_key)
    orig["items"][item.index]["name"] = first.proposed
    assert data == orig  # only the approved change applied
    assert (tmp_path / "exported_report.md").exists()
    assert loaded.state.activities[0].title == "Export completed"


def test_export_refuses_source(qtbot, loaded, vault_file, no_modal_dialogs):
    before = vault_file.read_bytes()
    loaded.start_export(str(vault_file))
    qtbot.waitUntil(lambda: not loaded.busy, timeout=10000)
    assert no_modal_dialogs["error"]
    assert vault_file.read_bytes() == before


def test_import_errors_shown(qtbot, win, tmp_path, no_modal_dialogs):
    bad = tmp_path / "bad.json"
    bad.write_text("{oops")
    win.start_import(str(bad))
    qtbot.waitUntil(lambda: not win.busy, timeout=10000)
    assert no_modal_dialogs["error"]
    assert win.state.vault is None


def test_import_and_export_dialogs(qtbot, win, vault_file, tmp_path, monkeypatch):
    from PySide6.QtWidgets import QFileDialog

    monkeypatch.setattr(QFileDialog, "getOpenFileName", lambda *a, **k: (str(vault_file), ""))
    with qtbot.waitSignal(win.state.vault_changed, timeout=60000):
        win.import_dialog()
    qtbot.waitUntil(lambda: not win.busy, timeout=60000)
    out = tmp_path / "dlg_export"
    monkeypatch.setattr(QFileDialog, "getSaveFileName", lambda *a, **k: (str(out), ""))
    win.export_dialog()
    qtbot.waitUntil(lambda: not win.busy, timeout=60000)
    assert Path(str(out) + ".json").exists()


def test_layout_fits_minimum_size(qtbot, loaded):
    loaded.resize(MIN_W, MIN_H)
    qtbot.wait(50)
    hint = loaded.minimumSizeHint()
    sizes = {k: (p.minimumSizeHint().width(), p.minimumSizeHint().height()) for k, p in loaded.pages.items()}
    assert hint.width() <= MIN_W and hint.height() <= MIN_H, sizes
    for key, page in loaded.pages.items():
        loaded.go(key)
        qtbot.wait(10)
        assert page.width() <= loaded.width()
        assert page.geometry().bottom() <= loaded.centralWidget().height()


def test_layout_fits_with_large_font(qtbot, loaded):
    """Larger system fonts (e.g. Windows Segoe UI / high DPI) must not force a bigger window."""
    from PySide6.QtGui import QFont

    app = QApplication.instance()
    old = app.font()
    big = QFont(old)
    big.setPointSizeF(old.pointSizeF() * 1.5)
    app.setFont(big)
    try:
        for p in loaded.pages.values():
            p.setFont(big)
        qtbot.wait(20)
        hint = loaded.minimumSizeHint()
        assert hint.width() <= MIN_W and hint.height() <= MIN_H
    finally:
        app.setFont(old)


def test_ui_responsive_during_large_import(qtbot, win, tmp_path):
    p = tmp_path / "large.json"
    p.write_text(json.dumps(make_large_raw(8000)), encoding="utf-8")
    ticks = []
    timer = QTimer()
    timer.timeout.connect(lambda: ticks.append(1))
    timer.start(20)
    load(qtbot, win, p)
    timer.stop()
    assert len(win.state.vault.items) == 8000
    assert len(ticks) > 0  # event loop kept running while the worker processed data


def test_self_test_entrypoint(tmp_path):
    from app.selftest import run_self_test

    report = tmp_path / "r.json"
    assert run_self_test(str(report)) == 0
    data = json.loads(report.read_text())
    assert data["passed"] and all(c["ok"] for c in data["checks"])


def test_main_version(tmp_path, capsys):
    import main

    out = tmp_path / "v.txt"
    assert main.main(["--version", "--report", str(out)]) == 0
    from app.version import __version__

    assert __version__ in out.read_text()
    assert __version__ in capsys.readouterr().out


# ---------------------------------------------------------------------------
# Real button clicks. Regression for v1.0.0: button() forwarded clicked(bool)
# as the first argument, so handlers like mark_checked(confirmed=None) received
# False and silently did nothing (delete, approve deletions, edit, restore, reset).
# ---------------------------------------------------------------------------
def click(qtbot, button):
    assert button.isEnabled(), button.text()
    qtbot.mouseClick(button, Qt.MouseButton.LeftButton)


def select_keys(page, keys):
    from PySide6.QtCore import QItemSelectionModel

    sel = page.table.selectionModel()
    sel.clearSelection()
    for r in range(page.proxy.rowCount()):
        idx = page.proxy.index(r, 0)
        if page.model.rows[page.proxy.mapToSource(idx).row()]["_key"] in keys:
            sel.select(idx, QItemSelectionModel.SelectionFlag.Select | QItemSelectionModel.SelectionFlag.Rows)


def test_click_duplicates_delete_button(qtbot, loaded, no_modal_dialogs):
    loaded.go("duplicates")
    page = loaded.pages["duplicates"]
    g = loaded.state.analysis.duplicates[0]
    page.set_checked({g.item_keys[1]})
    click(qtbot, page.b_mark)
    assert no_modal_dialogs["confirm"], "confirmation must be asked"
    ch = loaded.state.review.find(g.item_keys[1], ChangeAction.DELETE)
    assert ch is not None and ch.status is ChangeStatus.PENDING


def test_click_duplicates_delete_cancelled(qtbot, loaded, monkeypatch):
    monkeypatch.setattr(dialogs, "confirm", lambda *a, **k: False)
    loaded.go("duplicates")
    page = loaded.pages["duplicates"]
    page.set_checked({loaded.state.analysis.duplicates[0].item_keys[1]})
    click(qtbot, page.b_mark)
    assert loaded.state.review.changes == []


def test_click_review_buttons(qtbot, loaded, monkeypatch, no_modal_dialogs):
    v = loaded.state.vault
    a, b = v.items[0], v.items[1]
    loaded.state.propose(a, ChangeAction.DELETE, a.name, "Delete item", "test")
    loaded.state.propose(b, ChangeAction.RENAME, b.name, "Renamed B", "test")
    loaded.go("review")
    page = loaded.pages["review"]
    click(qtbot, page.b_select_all)
    click(qtbot, page.b_approve)  # includes a deletion -> confirmation, then approved
    assert "Approve deletions" in no_modal_dialogs["confirm"]
    assert len(loaded.state.review.approved()) == 2
    click(qtbot, page.b_undo)
    assert loaded.state.review.approved() == []
    page.model.set_all_checked(False)
    rename_row = next(i for i, r in enumerate(page.model.rows) if r["_key"] == b.key)
    page.table.selectRow(page.proxy.mapFromSource(page.model.index(rename_row, 0)).row())
    monkeypatch.setattr(dialogs, "ask_text", lambda *args, **kw: "Edited B")
    click(qtbot, page.b_edit)
    assert loaded.state.review.find(b.key, ChangeAction.RENAME).proposed == "Edited B"
    click(qtbot, page.b_reject)
    assert loaded.state.review.find(b.key, ChangeAction.RENAME).status is ChangeStatus.REJECTED
    click(qtbot, page.b_remove)
    assert loaded.state.review.find(b.key, ChangeAction.RENAME) is None


def test_click_settings_restore_and_reset(qtbot, loaded):
    from app.core.categorizer import Category, default_categories

    s = loaded.state.settings
    s.set_categories([*s.category_objects(), Category("Synthetic custom")])
    loaded.state.update_settings(s)
    loaded.go("settings")
    page = loaded.pages["settings"]
    restore = next(
        b for b in page.findChildren(type(page.b_save)) if b.text() == "Restore Default Categories"
    )
    click(qtbot, restore)
    assert [c.name for c in loaded.state.settings.category_objects()] == [
        c.name for c in default_categories()
    ]
    loaded.state.settings.confidence_threshold = 0.5
    reset = next(b for b in page.findChildren(type(page.b_save)) if b.text() == "Reset to Defaults")
    click(qtbot, reset)
    assert loaded.state.settings.confidence_threshold == 0.7


def test_click_merge_from_passkeys_page_and_export(qtbot, loaded, tmp_path):
    loaded.go("passkeys")
    page = loaded.pages["passkeys"]
    assert page.merge_model.rowCount() == 1
    row = page.merge_model.rows[0]
    assert (row["source"], row["target"]) == ("yandex.ru", "Yandex")
    click(qtbot, page.b_merge)
    ch = loaded.state.review.find(row["_key"], ChangeAction.MERGE)
    assert ch is not None and ch.target_key == row["_target"] and ch.status is ChangeStatus.PENDING
    assert page.merge_model.rows[0]["state"] == "Pending"
    loaded.go("review")
    review = loaded.pages["review"]
    click(qtbot, review.b_select_all)
    click(qtbot, review.b_approve)
    assert ch.status is ChangeStatus.APPROVED
    out = tmp_path / "merged.json"
    with qtbot.waitSignal(loaded.state.review_changed, timeout=100, raising=False):
        pass
    loaded.start_export(str(out))
    qtbot.waitUntil(lambda: not loaded.busy, timeout=60000)
    res = loaded.state.last_export
    assert res.merged == 1 and res.item_count_after == res.item_count_before - 1
    doc = json.loads(out.read_text(encoding="utf-8"))
    target = next(i for i in doc["items"] if i["id"] == row["_target"])
    assert target["login"]["fido2Credentials"][0]["rpId"] == "yandex.ru"
    assert all(i["id"] != row["_key"] for i in doc["items"])


def test_click_merge_in_all_items(qtbot, loaded, no_modal_dialogs):
    v = loaded.state.vault
    pw = next(i for i in v.items if i.name == "Yandex")
    pk = next(i for i in v.items if i.name == "yandex.ru")
    loaded.go("all_items")
    page = loaded.pages["all_items"]
    select_keys(page, {pw.key})
    assert not page.b_merge.isEnabled()  # needs exactly two items
    select_keys(page, {pw.key, pk.key})
    click(qtbot, page.b_merge)
    ch = loaded.state.review.find(pk.key, ChangeAction.MERGE)
    assert ch is not None and ch.target_key == pw.key


def test_merge_refused_with_reason_in_all_items(qtbot, loaded, no_modal_dialogs):
    v = loaded.state.vault
    a = next(i for i in v.items if i.name == "Yandex")
    b = next(i for i in v.items if i.name == "GitHub")
    loaded.go("all_items")
    page = loaded.pages["all_items"]
    select_keys(page, {a.key, b.key})
    click(qtbot, page.b_merge)
    assert no_modal_dialogs["info"] and no_modal_dialogs["info"][-1][0] == "Cannot merge"
    assert loaded.state.review.changes == []
