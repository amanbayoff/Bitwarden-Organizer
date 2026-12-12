"""Update channel: manifest parsing, delta/full download, install, UI (no real network)."""

from __future__ import annotations

import hashlib
import json
import os
import random

import bsdiff4
import pytest
from PySide6.QtWidgets import QApplication, QDialog

from app.main_window import MainWindow
from app.services import updater
from app.services.app_state import AppState
from app.services.settings_store import SettingsStore
from app.ui import dialogs, update_ui
from app.ui.theme import apply_theme
from app.version import __version__

BASE = "https://github.com/amanbayoff/Bitwarden-Organizer/releases/download"


def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def blobs():
    rnd = random.Random(1)  # noqa: S311 - synthetic test data
    old = bytes(rnd.getrandbits(8) for _ in range(200_000))
    new = bytearray(old)
    new[1000:1200] = b"x" * 200
    new += b"appended data" * 50
    return old, bytes(new)


def manifest(version: str, new: bytes, deltas=(), platform="windows-x64") -> dict:
    return {
        "schema": 1,
        "platform": platform,
        "version": version,
        "date": "2026-12-12",
        "notes": {"ru": ["Новое"], "en": ["New"]},
        "full": {"url": f"{BASE}/v{version}/BitwardenOrganizer.exe", "sha256": sha(new), "size": len(new)},
        "deltas": list(deltas),
    }


class FakeNet:
    def __init__(self, files: dict[str, bytes]):
        self.files, self.calls = files, []

    def __call__(self, url, max_bytes, progress=None):
        self.calls.append(url)
        if url not in self.files:
            raise updater.UpdateError("network error: HTTPError")
        data = self.files[url]
        if len(data) > max_bytes:
            raise updater.UpdateError("download is larger than expected")
        if progress:
            progress(len(data), len(data))
        return data


def channel(version="9.0.0"):
    old, new = blobs()
    patch = bsdiff4.diff(old, new)
    d = {
        "from": __version__,
        "from_sha256": sha(old),
        "url": f"{BASE}/v{version}/BitwardenOrganizer-{__version__}-to-{version}.patch",
        "sha256": sha(patch),
        "size": len(patch),
    }
    m = manifest(version, new, [d])
    net = FakeNet({updater.MANIFEST_URL: json.dumps(m).encode(), d["url"]: patch, m["full"]["url"]: new})
    return old, new, patch, m, net


# ---------------------------------------------------------------- parsing
def test_versions():
    assert updater.is_newer("1.10.0", "1.9.9")
    assert not updater.is_newer("1.2.0", "1.2.0")
    with pytest.raises(updater.UpdateError):
        updater.parse_version("1.2")


def test_parse_manifest_and_validation():
    _, new, _, m, _ = channel()
    info = updater.parse_manifest(json.dumps(m))
    assert info.version == "9.0.0" and info.deltas[0].from_version == __version__
    assert info.notes_for("ru") == ["Новое"] and info.notes_for("de") == ["New"]
    bad = [
        {**m, "platform": "android"},
        {**m, "schema": 2},
        {**m, "version": "nine"},
        {**m, "full": {**m["full"], "url": "https://evil.example.com/x.exe"}},
        {**m, "full": {**m["full"], "url": "http://github.com/x.exe"}},
        {**m, "full": {**m["full"], "sha256": "abc"}},
        {**m, "full": {**m["full"], "size": 0}},
        {**m, "deltas": [{**m["deltas"][0], "from_sha256": "zz"}]},
    ]
    for doc in bad:
        with pytest.raises(updater.UpdateError):
            updater.parse_manifest(json.dumps(doc))
    with pytest.raises(updater.UpdateError):
        updater.parse_manifest(b"{not json")


def test_check_returns_only_newer():
    *_, net = channel("9.0.0")
    assert updater.check(__version__, net).version == "9.0.0"
    *_, net_same = channel(__version__)
    assert updater.check(__version__, net_same) is None


def test_url_allow_list_without_network(monkeypatch):
    monkeypatch.setattr(updater, "_opener", lambda: pytest.fail("must not open a connection"))
    for url in ("https://example.com/a", "http://github.com/a", "file:///etc/passwd", "ftp://github.com/x"):
        with pytest.raises(updater.UpdateError):
            updater.http_get(url, 10)


def test_redirect_outside_allow_list_is_refused():
    h = updater._SafeRedirect()
    with pytest.raises(updater.UpdateError):
        h.redirect_request(None, None, 302, "Found", {}, "https://evil.example.com/x")


# ----------------------------------------------------------- delta / full
def test_delta_update_downloads_only_the_patch():
    old, new, patch, m, net = channel()
    info = updater.parse_manifest(json.dumps(m))
    dl = updater.build_new_file(info, old, __version__, net)
    assert dl.data == new and dl.used_delta and dl.downloaded == len(patch) < len(new) / 2
    assert m["full"]["url"] not in net.calls


def test_delta_falls_back_to_full_when_base_differs_or_patch_corrupt():
    old, new, patch, m, net = channel()
    info = updater.parse_manifest(json.dumps(m))
    dl = updater.build_new_file(info, old + b"modified locally", __version__, net)
    assert dl.data == new and not dl.used_delta
    net.files[m["deltas"][0]["url"]] = b"garbage" * 10
    dl = updater.build_new_file(info, old, __version__, net)
    assert dl.data == new and not dl.used_delta


def test_damaged_full_download_is_rejected():
    old, new, patch, m, net = channel()
    net.files[m["full"]["url"]] = new[:-1] + b"!"
    info = updater.parse_manifest(json.dumps(m))
    with pytest.raises(updater.UpdateError, match="checksum"):
        updater.build_new_file(info, b"other", __version__, net)


def test_install_replaces_exe_and_keeps_old_until_cleanup(tmp_path):
    exe = tmp_path / "BitwardenOrganizer.exe"
    exe.write_bytes(b"old program")
    updater.install(exe, b"new program")
    assert exe.read_bytes() == b"new program"
    assert (tmp_path / "BitwardenOrganizer.exe.old").read_bytes() == b"old program"
    updater.cleanup_previous(exe)
    assert sorted(p.name for p in tmp_path.iterdir()) == ["BitwardenOrganizer.exe"]


def test_install_failure_restores_original(tmp_path, monkeypatch):
    exe = tmp_path / "app.exe"
    exe.write_bytes(b"old")
    real = os.replace
    calls = []

    def flaky(src, dst):
        calls.append((src, dst))
        if len(calls) == 2:
            raise OSError("disk full")
        return real(src, dst)

    monkeypatch.setattr(updater.os, "replace", flaky)
    with pytest.raises(OSError):
        updater.install(exe, b"new")
    assert exe.read_bytes() == b"old"
    assert [p.name for p in tmp_path.iterdir()] == ["app.exe"]


def test_changelog_entries():
    cur = updater.changes_since("1.1.0", __version__)
    assert [e["version"] for e in cur] == [__version__]
    assert cur[0]["ru"] and cur[0]["en"]
    assert updater.changes_since(__version__, __version__) == []
    assert updater.changes_since("garbage", __version__) == []
    assert updater.load_changelog("android")[0]["version"]


# ---------------------------------------------------------------------- UI
@pytest.fixture
def win(qtbot, tmp_path, monkeypatch):
    monkeypatch.setattr(dialogs, "info", lambda *a: None)
    monkeypatch.setattr(dialogs, "error", lambda *a: None)
    apply_theme(QApplication.instance())
    w = MainWindow(AppState(SettingsStore(tmp_path / "settings.json")))
    w.quiet = True
    qtbot.addWidget(w)
    return w


def test_startup_shows_changelog_after_update_and_respects_auto_check(qtbot, win, monkeypatch):
    shown = []
    monkeypatch.setattr(update_ui.NotesDialog, "exec", lambda self: shown.append(self.windowTitle()) or 1)
    checks = []
    monkeypatch.setattr(win.updates, "check", lambda manual=True: checks.append(manual))
    win.state.settings.auto_update_check = False
    win.updates.on_startup("1.1.0", True)
    assert shown == ["What's new"]
    assert win.state.settings.last_seen_version == __version__
    assert SettingsStore(win.state.store.path).load().last_seen_version == __version__
    qtbot.wait(1700)
    assert checks == []
    # second start: nothing new, automatic check scheduled
    shown.clear()
    win.state.settings.auto_update_check = True
    win.updates.on_startup(None, True)
    assert shown == []
    qtbot.waitUntil(lambda: checks == [False], timeout=3000)


def test_fresh_install_shows_no_changelog(win, monkeypatch):
    shown = []
    monkeypatch.setattr(update_ui.NotesDialog, "exec", lambda self: shown.append(1) or 1)
    win.state.settings.auto_update_check = False
    win.updates.on_startup(None, False)
    assert shown == []


def test_manual_check_offers_update_and_installs_delta(qtbot, win, tmp_path, monkeypatch):
    old, new, patch, m, net = channel()
    exe = tmp_path / "BitwardenOrganizer.exe"
    exe.write_bytes(old)
    win.updates.fetch = net
    monkeypatch.setattr(updater, "can_self_update", lambda: True)
    monkeypatch.setattr(updater, "current_executable", lambda: exe)
    offered = []

    def accept(self):
        offered.append(self.text.text())
        return QDialog.DialogCode.Accepted

    monkeypatch.setattr(update_ui.NotesDialog, "exec", accept)
    page = win.pages["settings"]
    page.b_check.click()
    qtbot.waitUntil(lambda: exe.read_bytes() == new, timeout=10000)
    qtbot.waitUntil(lambda: not win.updates.downloading, timeout=5000)
    assert "9.0.0" in offered[0]
    assert m["full"]["url"] not in net.calls  # delta only
    assert any("Update installed" in a.title for a in win.state.activities)
    assert (tmp_path / "BitwardenOrganizer.exe.old").read_bytes() == old


def test_manual_check_latest_and_failure_messages(qtbot, win):
    *_, net = channel(__version__)
    win.updates.fetch = net
    win.updates.check(manual=True)
    qtbot.waitUntil(lambda: not win.updates.checking, timeout=5000)
    assert "latest version" in win.updates.last_result
    win.updates.fetch = FakeNet({})
    win.updates.check(manual=True)
    qtbot.waitUntil(lambda: not win.updates.checking, timeout=5000)
    assert "Could not check" in win.updates.last_result
    assert win.pages["settings"].b_check.isEnabled()


def test_auto_update_setting_saved(win):
    page = win.pages["settings"]
    page.refresh()
    assert page.auto_update.isChecked()
    page.auto_update.setChecked(False)
    page.save()
    assert SettingsStore(win.state.store.path).load().auto_update_check is False


def test_not_frozen_offers_download_page(qtbot, win, monkeypatch):
    *_, net = channel()
    win.updates.fetch = net
    opened = []
    monkeypatch.setattr(update_ui.QDesktopServices, "openUrl", lambda url: opened.append(url.toString()))
    monkeypatch.setattr(update_ui.NotesDialog, "exec", lambda self: QDialog.DialogCode.Accepted)
    win.updates.check(manual=False)
    qtbot.waitUntil(lambda: bool(opened), timeout=5000)
    assert opened == [updater.RELEASES_PAGE]


# ------------------------------------------------------------- release tool
def test_make_update_manifest_round_trip(tmp_path):
    from tools import make_update

    old, new = blobs()
    m = make_update.build(
        "windows-x64",
        __version__,
        new,
        "BitwardenOrganizer.exe",
        [("1.1.0", old), (__version__, new)],
        tmp_path,
        make_update.ROOT / "app/resources/changelog.json",
        "2026-12-12",
    )
    info = updater.parse_manifest((tmp_path / "desktop.json").read_bytes())
    assert info.version == __version__ and len(info.deltas) == 1
    assert info.full.url.endswith(f"/v{__version__}/BitwardenOrganizer.exe")
    patch = (tmp_path / f"BitwardenOrganizer-1.1.0-to-{__version__}.patch").read_bytes()
    net = FakeNet({info.deltas[0].url: patch})
    dl = updater.build_new_file(info, old, "1.1.0", net)
    assert dl.data == new and dl.used_delta
    assert m["notes"]["ru"]


def test_make_update_skips_useless_delta(tmp_path):
    from tools import make_update

    rnd = random.Random(2)  # noqa: S311 - synthetic test data
    a = bytes(rnd.getrandbits(8) for _ in range(50_000))
    b = bytes(rnd.getrandbits(8) for _ in range(50_000))
    m = make_update.build(
        "android",
        "1.0.0",
        b,
        "BitwardenOrganizer.apk",
        [("0.9.0", a)],
        tmp_path,
        make_update.ROOT / "app/resources/changelog.json",
        "",
    )
    assert m["deltas"] == [] and m["full"]["url"].endswith("/android-v1.0.0/BitwardenOrganizer.apk")
    assert not list(tmp_path.glob("*.patch"))


def test_changelog_has_entries_for_current_versions():
    from tools import make_update

    cl = make_update.ROOT / "app/resources/changelog.json"
    assert make_update.notes_for("windows-x64", __version__, cl)["ru"]
    android_version = (make_update.ROOT / "android/VERSION").read_text().strip()
    assert make_update.notes_for("android", android_version, cl)["en"]


def test_android_patch_format_and_fixture():
    import base64

    from tools import make_update

    doc = json.loads((make_update.ROOT / "tests/fixtures/update_patch.json").read_text())
    old, new, patch = (base64.b64decode(doc[k]) for k in ("old", "new", "patch"))
    assert make_update.android_patch(old, patch) == new and sha(new) == doc["new_sha256"]
    with pytest.raises(ValueError):
        make_update.android_patch(old, b"BSDIFF40" + patch[8:])
    old2, new2 = blobs()
    assert make_update.android_patch(old2, make_update.android_diff(old2, new2)) == new2
