"""Built-in smoke test used to validate packaged executables.

Runs the real GUI and core pipeline against the bundled SYNTHETIC sample vault,
then writes a JSON report. Exit code 0 means every check passed.
"""

from __future__ import annotations

import hashlib
import json
import platform
import shutil
import sys
import tempfile
import time
import traceback
from pathlib import Path

from app.version import __version__


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def run_self_test(report_path: str | None) -> int:
    from PySide6.QtWidgets import QApplication

    from app.core.importer import load_file
    from app.core.review_manager import ChangeAction
    from app.main_window import MainWindow
    from app.services.app_state import AppState
    from app.services.settings_store import SettingsStore
    from app.utils.paths import resource

    checks: list[dict] = []
    started = time.perf_counter()

    def check(name: str, ok: bool, detail: str = "") -> None:
        checks.append({"name": name, "ok": bool(ok), "detail": detail})

    tmp = Path(tempfile.mkdtemp(prefix="bwo-selftest-"))
    try:
        app = QApplication.instance()
        check("qt_application", app is not None)
        sample = resource("sample_vault.json")
        check("sample_resource_present", sample.exists(), str(sample.name))
        src = tmp / "sample_vault.json"
        shutil.copyfile(sample, src)
        before = _sha(src)

        state = AppState(SettingsStore(tmp / "settings.json"))
        win = MainWindow(state)
        win.quiet = True
        win.show()
        app.processEvents()
        from app.i18n import language, tr

        check(
            "ui_language",
            win.nav["dashboard"].text() == tr("Dashboard"),
            f"{language()}: {win.nav['dashboard'].text()}",
        )
        for key in win.pages:
            win.go(key)
            app.processEvents()
            check(f"page_{key}", win.current_key() == key and win.pages[key].isVisible())

        vault, analysis = state.import_job(str(src))
        state.set_vault(vault, analysis)
        app.processEvents()
        check("import_items", len(vault.items) > 0, f"{len(vault.items)} items")
        check("passkeys_detected", len(analysis.passkeys.passkeys) > 0)
        check("duplicates_detected", len(analysis.duplicates) > 0)
        check("renames_suggested", len(analysis.renames) > 0)

        for key in win.pages:
            win.go(key)
            app.processEvents()
        check("all_pages_after_import", True)

        sug = analysis.renames[0]
        item = vault.item_by_key(sug.item_key)
        ch = state.propose(item, ChangeAction.RENAME, item.name, sug.suggested, "self-test")
        state.review.approve([ch.change_id])
        out = tmp / "export.json"
        result = state.export_job(str(out))
        check("export_written", out.exists() and out.stat().st_size > 0)
        check("export_report_written", bool(result.report_path and Path(result.report_path).exists()))
        re_vault = load_file(out)
        check("reimport_ok", len(re_vault.items) == len(vault.items))
        renamed = [i for i in re_vault.items if i.key == item.key]
        check("approved_rename_applied", bool(renamed) and renamed[0].name == sug.suggested)
        orig = json.loads(src.read_text(encoding="utf-8"))
        new = json.loads(out.read_text(encoding="utf-8"))
        orig["items"][item.index]["name"] = sug.suggested
        check("only_approved_change_applied", orig == new)
        check("merge_suggested", len(analysis.merges) > 0)
        if analysis.merges:
            m = analysis.merges[0]
            state.review.clear()
            mc = state.propose_merge(
                vault.item_by_key(m.source_key), vault.item_by_key(m.target_key), "self-test"
            )
            state.review.approve([mc.change_id])
            out2 = tmp / "export_merge.json"
            res2 = state.export_job(str(out2))
            merged_doc = json.loads(out2.read_text(encoding="utf-8"))
            tgt = next((i for i in merged_doc["items"] if i.get("id") == m.target_key), {})
            check(
                "merge_applied",
                res2.merged == 1
                and len(merged_doc["items"]) == len(vault.items) - 1
                and bool(tgt.get("login", {}).get("fido2Credentials")),
            )
        check("source_unchanged", _sha(src) == before)
        win.close()
        app.processEvents()
    except Exception as exc:  # noqa: BLE001 - reported in self-test output
        check("unexpected_exception", False, f"{type(exc).__name__}: {exc}\n{traceback.format_exc()}")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    ok = all(c["ok"] for c in checks) and bool(checks)
    report = {
        "app_version": __version__,
        "python": sys.version.split()[0],
        "platform": platform.platform(),
        "frozen": bool(getattr(sys, "frozen", False)),
        "passed": ok,
        "duration_s": round(time.perf_counter() - started, 3),
        "checks": checks,
    }
    text = json.dumps(report, indent=2)
    if report_path:
        Path(report_path).write_text(text, encoding="utf-8")
    if sys.stdout is not None:
        try:
            print(text)
        except OSError:
            pass
    return 0 if ok else 1
