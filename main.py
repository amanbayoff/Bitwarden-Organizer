"""Bitwarden Organizer entry point."""

from __future__ import annotations

import argparse
import os
import sys


def parse_args(argv: list[str]) -> argparse.Namespace:
    p = argparse.ArgumentParser(prog="BitwardenOrganizer", add_help=True)
    p.add_argument("--version", action="store_true", help="print version and exit")
    p.add_argument(
        "--self-test", action="store_true", help="run the built-in smoke test against synthetic data and exit"
    )
    p.add_argument("--report", help="write --self-test / --version output to this file")
    p.add_argument("--offscreen", action="store_true", help="use the Qt offscreen platform (headless CI)")
    p.add_argument("--updated-from", help=argparse.SUPPRESS)
    p.add_argument("file", nargs="?", help="optional Bitwarden JSON export to open")
    return p.parse_known_args(argv)[0]


def main(argv: list[str] | None = None) -> int:
    args = parse_args(sys.argv[1:] if argv is None else argv)

    from app.version import APP_NAME, __version__

    if args.version:
        text = f"{APP_NAME} {__version__}"
        if args.report:
            with open(args.report, "w", encoding="utf-8") as fh:
                fh.write(text + "\n")
        if sys.stdout is not None:
            print(text)
        return 0

    if args.offscreen or (args.self_test and not os.environ.get("QT_QPA_PLATFORM")):
        os.environ["QT_QPA_PLATFORM"] = "offscreen"

    from PySide6.QtWidgets import QApplication

    from app.i18n import install_qt_translator, set_language
    from app.services.settings_store import SettingsStore, config_dir
    from app.ui.theme import apply_theme
    from app.utils.logging_setup import setup_logging

    app = QApplication.instance() or QApplication(sys.argv[:1])
    app.setApplicationName(APP_NAME)
    app.setApplicationVersion(__version__)
    app.setOrganizationName("BitwardenOrganizer")
    apply_theme(app)

    if args.self_test:
        set_language("ru")
        install_qt_translator(app)
        setup_logging(None)
        from app.selftest import run_self_test

        return run_self_test(args.report)

    setup_logging(config_dir() / "logs")
    store = SettingsStore()
    settings_existed = store.path.exists()
    set_language(store.load().language)
    install_qt_translator(app)
    from app.main_window import MainWindow
    from app.services.app_state import AppState

    win = MainWindow(AppState(store))
    win.show()
    win.updates.on_startup(args.updated_from, settings_existed)
    if args.file:
        win.start_import(args.file)
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
