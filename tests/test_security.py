"""Security and privacy tests."""

import ast
import json
import logging
import os
import socket
import subprocess
import sys
from pathlib import Path

import pytest

from app.core.exporter import write_export
from app.core.importer import load_file
from app.core.review_manager import ChangeAction, ReviewManager
from app.services.analysis import analyze
from app.utils.logging_setup import RedactingFilter, redact, setup_logging
from app.utils.safe_io import atomic_write_text

ROOT = Path(__file__).resolve().parents[1]
APP = ROOT / "app"
FORBIDDEN_IMPORTS = {
    "socket",
    "requests",
    "httpx",
    "urllib.request",
    "urllib3",
    "http.client",
    "aiohttp",
    "ftplib",
    "smtplib",
    "telnetlib",
    "PySide6.QtNetwork",
    "PySide6.QtWebEngineWidgets",
    "websocket",
    "paramiko",
}
# The optional update check is the only code allowed to talk to the network.
NETWORK_ALLOWED = {"updater.py": {"urllib.request"}}
SECRET_KEYS = {
    "password",
    "totp",
    "keyValue",
    "number",
    "code",
    "ssn",
    "passportNumber",
    "licenseNumber",
    "privateKey",
    "userHandle",
    "notes",
    "value",
}


def _secret_values(obj, out=None):
    out = set() if out is None else out
    if isinstance(obj, dict):
        for k, v in obj.items():
            if k in SECRET_KEYS and isinstance(v, str) and v:
                out.add(v)
            _secret_values(v, out)
    elif isinstance(obj, list):
        for v in obj:
            _secret_values(v, out)
    return out


def _py_files():
    return list(APP.rglob("*.py")) + [ROOT / "main.py"]


def test_no_network_modules_imported():
    for path in _py_files():
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            names = []
            if isinstance(node, ast.Import):
                names = [a.name for a in node.names]
            elif isinstance(node, ast.ImportFrom) and node.module:
                names = [node.module] + [f"{node.module}.{a.name}" for a in node.names]
            allowed = NETWORK_ALLOWED.get(path.name, set()) if path.parent.name == "services" else set()
            for n in names:
                assert n not in FORBIDDEN_IMPORTS - allowed, f"{path.name} imports {n}"


def test_network_code_is_confined_to_the_updater():
    users = []
    for path in _py_files():
        text = path.read_text(encoding="utf-8")
        if "urllib.request" in text or "http_get(" in text:
            users.append(path.relative_to(ROOT).as_posix())
    assert set(users) <= {"app/services/updater.py", "app/ui/update_ui.py"}, users


def test_updater_only_allows_https_github_hosts():
    from app.services import updater

    assert updater.MANIFEST_URL.startswith("https://github.com/")
    assert set(updater.ALLOWED_HOSTS) == {
        "github.com",
        "objects.githubusercontent.com",
        "release-assets.githubusercontent.com",
    }


def test_main_window_starts_without_network(qtbot, monkeypatch, tmp_path):
    from app.main_window import MainWindow
    from app.services.app_state import AppState
    from app.services.settings_store import SettingsStore

    def guard(*a, **k):
        raise AssertionError("network access attempted")

    monkeypatch.setattr(socket.socket, "connect", guard)
    monkeypatch.setattr(socket, "create_connection", guard)
    monkeypatch.setattr(socket, "getaddrinfo", guard)
    st = AppState(SettingsStore(tmp_path / "s.json"))
    st.settings.auto_update_check = False
    w = MainWindow(st)
    w.quiet = True
    qtbot.addWidget(w)
    w.updates.on_startup(None, False)
    qtbot.wait(1800)
    assert not w.updates.checking


def test_no_clipboard_usage():
    for path in _py_files():
        tree = ast.parse(path.read_text(encoding="utf-8"))
        # No clipboard API anywhere in code (identifiers/attributes); UI text may mention it.
        for node in ast.walk(tree):
            name = (
                node.id
                if isinstance(node, ast.Name)
                else node.attr
                if isinstance(node, ast.Attribute)
                else ""
            )
            assert "clipboard" not in name.lower(), f"{path.name}: {name}"
            if isinstance(node, (ast.Import, ast.ImportFrom)):
                names = [a.name for a in node.names]
                assert not any("clipboard" in n.lower() for n in names), path.name


def test_no_network_calls_at_runtime(monkeypatch, vault_file, tmp_path):
    attempts = []

    def guard(*a, **k):
        attempts.append(a)
        raise AssertionError("network access attempted")

    monkeypatch.setattr(socket.socket, "connect", guard)
    monkeypatch.setattr(socket, "create_connection", guard)
    monkeypatch.setattr(socket, "getaddrinfo", guard)
    v = load_file(vault_file)
    analyze(v)
    write_export(v, [], tmp_path / "o.json")
    assert attempts == []


def test_logs_never_contain_secrets(caplog, vault_file, tmp_path, raw_vault):
    secrets = _secret_values(raw_vault)
    assert len(secrets) > 10
    caplog.set_level(logging.DEBUG)
    v = load_file(vault_file)
    a = analyze(v)
    rm = ReviewManager()
    it = v.items[0]
    rm.approve([rm.propose(it.key, it.name, ChangeAction.RENAME, it.name, "Renamed").change_id])
    write_export(v, rm.changes, tmp_path / "o.json")
    assert a.categories
    logged = caplog.text
    for s in secrets:
        assert s not in logged


def test_export_report_has_no_secrets(vault, raw_vault, tmp_path):
    res = write_export(vault, [], tmp_path / "o.json")
    report = Path(res.report_path).read_text(encoding="utf-8")
    for s in _secret_values(raw_vault):
        assert s not in report


def test_redaction():
    assert "hunter2" not in redact('password: "hunter2"')
    assert "abc" not in redact("totp=abc")
    rec = logging.LogRecord("x", logging.INFO, "f", 1, "keyValue=%s", ("zzz",), None)
    RedactingFilter().filter(rec)
    assert "zzz" not in rec.getMessage()


def test_setup_logging_file(tmp_path):
    setup_logging(tmp_path / "logs")
    logging.getLogger("t").info("password=supersecret")
    for h in logging.getLogger().handlers:
        h.flush()
    text = (tmp_path / "logs" / "app.log").read_text(encoding="utf-8")
    assert "supersecret" not in text
    setup_logging(None)


@pytest.mark.skipif(sys.platform == "win32", reason="POSIX permission bits")
def test_atomic_write_private_permissions(tmp_path):
    p = tmp_path / "x.json"
    atomic_write_text(p, "{}")
    assert (p.stat().st_mode & 0o077) == 0


def test_atomic_write_failure_leaves_no_temp(tmp_path, monkeypatch):
    def boom(*a):
        raise OSError("disk full")

    monkeypatch.setattr(os, "replace", boom)
    with pytest.raises(OSError):
        atomic_write_text(tmp_path / "x.json", "{}")
    assert list(tmp_path.iterdir()) == []


def test_fixtures_are_synthetic():
    for path in list((ROOT / "tests" / "fixtures").glob("*.json")) + [
        APP / "resources" / "sample_vault.json"
    ]:
        text = path.read_text(encoding="utf-8")
        if not text.strip() or path.name == "invalid.json":
            continue
        doc = json.loads(text)
        if "items" in doc or doc.get("encrypted"):
            assert "SYNTHETIC" in doc.get("_fixture_notice", "SYNTHETIC" if doc.get("encrypted") else "")
        for s in _secret_values(doc):
            if s.startswith("otpauth://"):
                assert "SYNTHETIC" in s
            else:
                assert s.startswith("synthetic-"), f"{path.name}: non-synthetic secret-like value"
        for item in doc.get("items", []):
            user = (item.get("login") or {}).get("username") or ""
            if "@" in user:
                assert user.split("@")[1].startswith("example."), user


def _git(*args):
    return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True)


@pytest.mark.skipif(not (ROOT / ".git").exists(), reason="not a git checkout")
def test_gitignore_blocks_vault_exports():
    ignored = [
        "bitwarden_export_20250101.json",
        "bitwarden_export.json",
        "my_vault.json",
        "vault_backup.json",
        "exports/anything.json",
        "secrets.env",
        "x_organized.json",
        "x_organized_report.md",
        "dist/BitwardenOrganizer.exe",
    ]
    for name in ignored:
        assert _git("check-ignore", "-q", "--no-index", name).returncode == 0, name
    allowed = [
        "tests/fixtures/synthetic_vault.json",
        "app/resources/sample_vault.json",
        "BitwardenOrganizer.spec",
    ]
    for name in allowed:
        assert _git("check-ignore", "-q", "--no-index", name).returncode == 1, name
    gi = (ROOT / ".gitignore").read_text(encoding="utf-8").splitlines()
    assert "*.json" not in [line.strip() for line in gi]


@pytest.mark.skipif(not (ROOT / ".git").exists(), reason="not a git checkout")
def test_no_real_vault_files_tracked():
    files = _git("ls-files").stdout.splitlines()
    for f in files:
        if f.endswith(".json") and (ROOT / f).exists():
            text = (ROOT / f).read_text(encoding="utf-8", errors="ignore")
            if '"items"' in text:
                assert "SYNTHETIC" in text, f"{f} looks like a vault export"
