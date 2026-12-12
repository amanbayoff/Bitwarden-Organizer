"""Update UI: startup check, update dialog, download/apply and the "What's new" window."""

from __future__ import annotations

import html
import logging
from pathlib import Path

from PySide6.QtCore import QObject, QTimer, QUrl, Signal
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (
    QApplication,
    QDialog,
    QDialogButtonBox,
    QLabel,
    QTextBrowser,
    QVBoxLayout,
    QWidget,
)

from app.i18n import language as current_language
from app.i18n import tr
from app.services import updater, workers
from app.services.app_state import AppState
from app.version import __version__

log = logging.getLogger(__name__)


def _notes_html(entries: list[tuple[str, list[str]]]) -> str:
    out = []
    for title, lines in entries:
        out.append(f"<h3>{html.escape(title)}</h3><ul>")
        out += [f"<li>{html.escape(x)}</li>" for x in lines]
        out.append("</ul>")
    return "".join(out)


class NotesDialog(QDialog):
    """A message with a list of release notes and up to two buttons."""

    def __init__(
        self, parent: QWidget | None, title: str, text: str, notes_html: str, ok: str, cancel: str = ""
    ):
        super().__init__(parent)
        self.setWindowTitle(title)
        self.setMinimumSize(520, 380)
        lay = QVBoxLayout(self)
        self.text = QLabel(text)
        self.text.setWordWrap(True)
        lay.addWidget(self.text)
        self.notes = QTextBrowser()
        self.notes.setHtml(notes_html)
        self.notes.setOpenExternalLinks(False)
        lay.addWidget(self.notes, 1)
        self.buttons = QDialogButtonBox()
        self.ok_button = self.buttons.addButton(ok, QDialogButtonBox.ButtonRole.AcceptRole)
        self.ok_button.setObjectName("Primary")
        if cancel:
            self.buttons.addButton(cancel, QDialogButtonBox.ButtonRole.RejectRole)
        self.buttons.accepted.connect(self.accept)
        self.buttons.rejected.connect(self.reject)
        lay.addWidget(self.buttons)


class UpdateController(QObject):
    """Owns every update interaction of the main window."""

    status = Signal(str)
    state_changed = Signal()

    def __init__(self, state: AppState, parent_widget: QWidget, fetch=updater.http_get) -> None:
        super().__init__(parent_widget)
        self.state = state
        self.win = parent_widget
        self.fetch = fetch
        self.checking = False
        self.downloading = False
        self.available: updater.UpdateInfo | None = None
        self.last_result = ""
        self.dialogs: list[NotesDialog] = []  # for tests
        self._job: workers.Worker | None = None

    # ------------------------------------------------------------- startup
    def on_startup(self, updated_from: str | None, settings_existed: bool) -> None:
        """Show "What's new" after an update and schedule the automatic check."""
        updater.cleanup_previous()
        previous = (
            updated_from or self.state.settings.last_seen_version or ("1.1.0" if settings_existed else "")
        )
        if previous and updater.changes_since(previous, __version__):
            self.show_changelog(previous)
        self._remember_version()
        if self.state.settings.auto_update_check:
            QTimer.singleShot(1500, lambda: self.check(manual=False))

    def _remember_version(self) -> None:
        if self.state.settings.last_seen_version != __version__:
            self.state.settings.last_seen_version = __version__
            try:
                self.state.store.save(self.state.settings)
            except OSError:
                log.warning("Could not save settings")

    def show_changelog(self, previous: str) -> NotesDialog:
        lang = current_language()
        entries = [
            (tr("Version {v}").format(v=e["version"]), e.get(lang) or e.get("en") or [])
            for e in updater.changes_since(previous, __version__)
        ]
        dlg = NotesDialog(
            self.win,
            tr("What's new"),
            tr("Bitwarden Organizer was updated to version {v}.").format(v=__version__),
            _notes_html(entries),
            tr("OK"),
        )
        self.dialogs.append(dlg)
        dlg.exec()
        return dlg

    # --------------------------------------------------------------- check
    def check(self, manual: bool = True) -> None:
        if self.checking or self.downloading:
            return
        self.checking = True
        self.status.emit(tr("Checking for updates…"))
        self.state_changed.emit()
        w = workers.Worker(lambda progress: updater.check(__version__, self.fetch))
        w.signals.finished.connect(lambda info: self._checked(info, manual))
        w.signals.failed.connect(lambda msg: self._check_failed(msg, manual))
        self._job = w  # keep the runnable (and its signals) alive until done
        workers.start(w)

    def _checked(self, info: updater.UpdateInfo | None, manual: bool) -> None:
        self.checking = False
        self.available = info
        if info is None:
            self.last_result = tr("You have the latest version ({v}).").format(v=__version__)
            self.status.emit(self.last_result)
            self.state_changed.emit()
            if manual:
                self._info(tr("Updates"), self.last_result)
            return
        self.last_result = tr("Version {v} is available.").format(v=info.version)
        self.status.emit(self.last_result)
        self.state.add_activity(tr("Update available"), self.last_result, "info")
        self.state_changed.emit()
        self.offer(info)

    def _check_failed(self, message: str, manual: bool) -> None:
        self.checking = False
        self.last_result = tr("Could not check for updates: {e}").format(e=message)
        self.status.emit(self.last_result)
        self.state_changed.emit()
        log.info("Update check failed: %s", message)
        if manual:
            self._info(tr("Updates"), self.last_result)

    def _info(self, title: str, text: str) -> None:
        if getattr(self.win, "quiet", False):
            return
        from app.ui import dialogs

        dialogs.info(self.win, title, text)

    # --------------------------------------------------------------- offer
    def offer(self, info: updater.UpdateInfo) -> bool:
        lang = current_language()
        can = updater.can_self_update()
        text = tr("A new version {v} is available (you have {cur}).").format(v=info.version, cur=__version__)
        if not can:
            text += "\n\n" + tr(
                "Automatic installation works only for the Windows EXE. "
                "Download the new version from the releases page."
            )
        dlg = NotesDialog(
            self.win,
            tr("Update available"),
            text,
            _notes_html([(tr("Version {v}").format(v=info.version), info.notes_for(lang))]),
            tr("Update now") if can else tr("Open download page"),
            tr("Later"),
        )
        self.dialogs.append(dlg)
        if dlg.exec() != QDialog.DialogCode.Accepted:
            return False
        if can:
            self.download_and_install(info)
        else:
            QDesktopServices.openUrl(QUrl(updater.RELEASES_PAGE))
        return True

    # ------------------------------------------------------------- install
    def download_and_install(self, info: updater.UpdateInfo, exe: Path | None = None) -> None:
        exe = exe or updater.current_executable()
        if exe is None or self.downloading:
            return
        self.downloading = True
        self.state_changed.emit()
        self.status.emit(tr("Downloading update {v}…").format(v=info.version))

        def job(progress):
            current = Path(exe).read_bytes()

            def prog(done: int, total: int) -> None:
                if total:
                    progress(int(100 * done / total), tr("Downloading update {v}…").format(v=info.version))

            dl = updater.build_new_file(info, current, __version__, self.fetch, prog)
            updater.install(Path(exe), dl.data)
            return dl

        w = workers.Worker(job)
        w.signals.finished.connect(lambda dl: self._installed(info, Path(exe), dl))
        w.signals.failed.connect(self._install_failed)
        self._job = w
        workers.start(w)

    def _installed(self, info: updater.UpdateInfo, exe: Path, dl: updater.Download) -> None:
        self.downloading = False
        mib = dl.downloaded / (1024 * 1024)
        kind = tr("delta update") if dl.used_delta else tr("full download")
        msg = tr("Update {v} installed ({kind}, {mb:.1f} MiB downloaded).").format(
            v=info.version, kind=kind, mb=mib
        )
        self.state.add_activity(tr("Update installed"), msg, "success")
        self.status.emit(msg)
        self.state_changed.emit()
        if getattr(self.win, "quiet", False):
            return
        from app.ui import dialogs

        if dialogs.confirm(self.win, tr("Update installed"), msg + "\n\n" + tr("Restart the program now?")):
            updater.restart(exe, __version__)
            QApplication.quit()

    def _install_failed(self, message: str) -> None:
        self.downloading = False
        text = tr("The update could not be installed: {e}").format(e=message)
        self.state.add_activity(tr("Update failed"), text, "error")
        self.status.emit(text)
        self.state_changed.emit()
        if not getattr(self.win, "quiet", False):
            from app.ui import dialogs

            dialogs.error(self.win, tr("Update failed"), text)


def settings_existed_before() -> bool:
    from app.services.settings_store import config_dir

    return (config_dir() / "settings.json").exists()
