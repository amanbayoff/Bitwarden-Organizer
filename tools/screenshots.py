"""Render every page with the SYNTHETIC sample vault to docs/screenshots/*.png.

Usage: [BWO_LANG=ru|en] python tools/screenshots.py [WIDTH HEIGHT]   (default: Russian UI)
"""

from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


def main() -> int:
    from PySide6.QtWidgets import QApplication

    from app.i18n import set_language

    set_language(os.environ.get("BWO_LANG", "ru"))
    from app.main_window import MainWindow
    from app.services.app_state import AppState
    from app.services.settings_store import SettingsStore
    from app.ui.theme import apply_theme
    from app.utils.paths import resource

    w, h = (int(sys.argv[1]), int(sys.argv[2])) if len(sys.argv) > 2 else (1440, 900)
    out = ROOT / "docs" / "screenshots"
    out.mkdir(parents=True, exist_ok=True)
    app = QApplication.instance() or QApplication([])
    apply_theme(app)
    tmp = Path(tempfile.mkdtemp())
    state = AppState(SettingsStore(tmp / "s.json"))
    win = MainWindow(state)
    win.resize(w, h)
    win.show()
    vault, analysis = state.import_job(str(resource("sample_vault.json")))
    state.set_vault(vault, analysis)
    suffix = "" if (w, h) == (1440, 900) else f"_{w}x{h}"
    for key in win.pages:
        win.go(key)
        for _ in range(5):
            app.processEvents()
        win.grab().save(str(out / f"{key}{suffix}.png"))
    print(f"saved to {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
