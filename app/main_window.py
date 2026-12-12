"""Main window: fixed sidebar navigation + stacked pages + background jobs."""

from __future__ import annotations

import logging
from pathlib import Path

from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QAction, QIcon, QKeySequence
from PySide6.QtWidgets import (
    QButtonGroup,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QProgressBar,
    QPushButton,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from app.core.exporter import ExportResult
from app.i18n import tr
from app.services import workers
from app.services.app_state import AppState
from app.ui import dialogs, icons, theme
from app.ui.all_items import AllItemsPage
from app.ui.categories import CategoriesPage
from app.ui.dashboard import DashboardPage
from app.ui.duplicates import DuplicatesPage
from app.ui.passkeys import PasskeysPage
from app.ui.rename import RenamePage
from app.ui.review import ReviewPage
from app.ui.settings import SettingsPage
from app.ui.update_ui import UpdateController
from app.ui.widgets import IconLabel, ShieldLogo
from app.utils.paths import resource
from app.version import APP_NAME, __version__

log = logging.getLogger(__name__)

NAV = [
    ("dashboard", "Dashboard", "dashboard"),
    ("all_items", "All Items", "list"),
    ("categories", "Categories", "folder"),
    ("duplicates", "Duplicates", "copy"),
    ("passkeys", "Passkeys", "key"),
    ("rename", "Rename", "pencil"),
    ("review", "Review Changes", "review"),
    ("settings", "Settings", "settings"),
]

MIN_W, MIN_H = 1100, 700


class NavButton(QPushButton):
    def __init__(self, text: str, icon_name: str) -> None:
        super().__init__(text)
        self.setObjectName("NavButton")
        self.setCheckable(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setIcon(icons.icon(icon_name, theme.TEXT, 20, active_color=theme.ACCENT))
        self.setIconSize(QSize(20, 20))
        self.setMinimumHeight(44)
        self.setAccessibleName(text)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 10, 0)
        lay.addStretch(1)
        self.badge = QLabel()
        self.badge.setObjectName("NavBadge")
        self.badge.setFixedHeight(20)
        self.badge.setMinimumWidth(20)
        self.badge.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.badge.hide()
        lay.addWidget(self.badge)
        self.accent = QFrame(self)
        self.accent.setFixedWidth(3)
        self.accent.setStyleSheet(f"background: {theme.ACCENT}; border-radius: 1px;")
        self.accent.hide()
        self.toggled.connect(self.accent.setVisible)

    def resizeEvent(self, e) -> None:  # noqa: N802
        super().resizeEvent(e)
        self.accent.setGeometry(0, 8, 3, self.height() - 16)

    def set_badge(self, n: int) -> None:
        self.badge.setText(str(n) if n < 1000 else "999+")
        self.badge.setVisible(n > 0)


class MainWindow(QMainWindow):
    def __init__(self, state: AppState | None = None) -> None:
        super().__init__()
        self.state = state or AppState()
        self.setWindowTitle(f"{APP_NAME} v{__version__}")
        icon_path = resource("icon.png")
        if icon_path.exists():
            self.setWindowIcon(QIcon(str(icon_path)))
        self.setMinimumSize(MIN_W, MIN_H)
        self.resize(1360, 860)
        self.busy = False
        self.quiet = False  # suppress modal result dialogs (self-test / automation)
        self._job: workers.Worker | None = None

        root = QWidget()
        root.setObjectName("Root")
        h = QHBoxLayout(root)
        h.setContentsMargins(0, 0, 0, 0)
        h.setSpacing(0)
        h.addWidget(self._build_sidebar())

        self.stack = QStackedWidget()
        self.pages: dict[str, QWidget] = {
            "dashboard": DashboardPage(self.state),
            "all_items": AllItemsPage(self.state),
            "categories": CategoriesPage(self.state),
            "duplicates": DuplicatesPage(self.state),
            "passkeys": PasskeysPage(self.state),
            "rename": RenamePage(self.state),
            "review": ReviewPage(self.state),
            "settings": SettingsPage(self.state),
        }
        for p in self.pages.values():
            self.stack.addWidget(p)
        h.addWidget(self.stack, 1)
        self.setCentralWidget(root)

        sb = self.statusBar()
        self.status_text = QLabel(tr("Ready · vault data stays on this device"))
        self.progress = QProgressBar()
        self.progress.setFixedWidth(220)
        self.progress.setRange(0, 100)
        self.progress.hide()
        sb.addWidget(self.status_text, 1)
        sb.addPermanentWidget(self.progress)

        dash: DashboardPage = self.pages["dashboard"]  # type: ignore[assignment]
        dash.request_import.connect(self.import_dialog)
        dash.request_export.connect(self.export_dialog)
        review: ReviewPage = self.pages["review"]  # type: ignore[assignment]
        review.request_export.connect(self.export_dialog)
        self.updates = UpdateController(self.state, self)
        self.updates.status.connect(self.status_text.setText)
        settings_page: SettingsPage = self.pages["settings"]  # type: ignore[assignment]
        settings_page.attach_updates(self.updates)
        self.state.navigate.connect(self.on_navigate)
        self.state.review_changed.connect(self._update_badge)
        self.state.vault_changed.connect(self._update_badge)

        for text, seq, slot in (
            (tr("Import"), QKeySequence.StandardKey.Open, self.import_dialog),
            (tr("Export"), QKeySequence.StandardKey.Save, self.export_dialog),
        ):
            act = QAction(text, self)
            act.setShortcut(seq)
            act.triggered.connect(slot)
            self.addAction(act)
        self.go("dashboard")

    # ------------------------------------------------------------ layout
    def _build_sidebar(self) -> QFrame:
        side = QFrame()
        side.setObjectName("Sidebar")
        side.setFixedWidth(250)
        v = QVBoxLayout(side)
        v.setContentsMargins(14, 18, 14, 16)
        v.setSpacing(4)
        brand = QHBoxLayout()
        brand.setContentsMargins(8, 0, 0, 0)
        brand.setSpacing(10)
        brand.addWidget(ShieldLogo(26))
        t = QLabel(APP_NAME)
        t.setObjectName("BrandTitle")
        brand.addWidget(t, 1)
        v.addLayout(brand)
        v.addSpacing(26)
        self.nav_group = QButtonGroup(self)
        self.nav_group.setExclusive(True)
        self.nav: dict[str, NavButton] = {}
        for key, text, ic in NAV:
            b = NavButton(tr(text), ic)
            b.clicked.connect(lambda _=False, k=key: self.go(k))
            self.nav_group.addButton(b)
            self.nav[key] = b
            v.addWidget(b)
        v.addStretch(1)
        priv = QFrame()
        priv.setObjectName("PrivacyCard")
        pl = QHBoxLayout(priv)
        pl.setContentsMargins(14, 12, 14, 12)
        pl.setSpacing(12)
        pl.addWidget(IconLabel("shield-check", theme.SUCCESS, 30), 0, Qt.AlignmentFlag.AlignTop)
        pc = QVBoxLayout()
        pc.setSpacing(2)
        a = QLabel(tr("Your data stays\non your device"))
        a.setStyleSheet("background: transparent;")
        b = QLabel(tr("No internet required"))
        b.setStyleSheet(f"color: {theme.SUCCESS}; font-size: 12px; background: transparent;")
        pc.addWidget(a)
        pc.addWidget(b)
        pl.addLayout(pc, 1)
        v.addWidget(priv)
        v.addSpacing(10)
        ver = QLabel(f"v{__version__}")
        ver.setObjectName("VersionLabel")
        ver.setContentsMargins(8, 0, 0, 0)
        v.addWidget(ver)
        return side

    # -------------------------------------------------------- navigation
    def go(self, key: str) -> None:
        page = self.pages[key]
        self.stack.setCurrentWidget(page)
        self.nav[key].setChecked(True)

    def current_key(self) -> str:
        w = self.stack.currentWidget()
        return next(k for k, p in self.pages.items() if p is w)

    def on_navigate(self, target: str) -> None:
        if target == "import":
            self.import_dialog()
        elif target == "export":
            self.export_dialog()
        elif target.startswith("all_items:"):
            self.go("all_items")
            page: AllItemsPage = self.pages["all_items"]  # type: ignore[assignment]
            page.set_category_filter(target.split(":", 1)[1])
        elif target in self.pages:
            self.go(target)

    def _update_badge(self) -> None:
        self.nav["review"].set_badge(self.state.review.pending_count())

    # ------------------------------------------------------------ import
    def import_dialog(self) -> None:
        if self.busy:
            return
        has_work = bool(self.state.review.pending_count() or self.state.review.approved())
        if has_work and not dialogs.confirm(
            self,
            tr("Import another file"),
            tr("Importing a new file discards all current proposals. Continue?"),
        ):
            return
        path, _ = QFileDialog.getOpenFileName(
            self,
            tr("Import Bitwarden JSON export"),
            str(Path.home()),
            tr("Bitwarden JSON export (*.json);;All files (*)"),
        )
        if path:
            self.start_import(path)

    def start_import(self, path: str) -> workers.Worker:
        w = workers.Worker(self.state.import_job, path)
        w.signals.progress.connect(self._on_progress)
        w.signals.finished.connect(self._import_done)
        w.signals.failed.connect(self._import_failed)
        self._set_busy(True, tr("Importing {name}…").format(name=Path(path).name))
        self._job = w  # keep the runnable (and its signals) alive until done
        workers.start(w)
        return w

    def _import_done(self, result) -> None:
        vault, analysis = result
        self._set_busy(False, tr("Items loaded: {n}").format(n=len(vault.items)))
        self.state.set_vault(vault, analysis)
        self.go("dashboard")

    def _import_failed(self, message: str) -> None:
        self._set_busy(False, tr("Import failed"))
        self.state.add_activity(tr("Import failed"), message, "error")
        dialogs.error(self, tr("Import failed"), message)

    # ------------------------------------------------------------ export
    def export_dialog(self) -> None:
        if self.busy:
            return
        v = self.state.vault
        if v is None:
            dialogs.info(self, tr("Nothing to export"), tr("Import a Bitwarden JSON export first."))
            return
        approved = len(self.state.review.approved())
        pending = self.state.review.pending_count()
        if pending and not dialogs.confirm(
            self,
            tr("Pending changes"),
            tr(
                "Pending changes: {pending}. They will NOT be applied. "
                "Export with approved changes: {approved}?"
            ).format(pending=pending, approved=approved),
        ):
            return
        src = Path(v.source_path) if v.source_path else Path.home() / "vault.json"
        default = src.with_name(src.stem + "_organized.json")
        path, _ = QFileDialog.getSaveFileName(
            self, tr("Export organized vault"), str(default), tr("Bitwarden JSON export (*.json)")
        )
        if path:
            if not path.lower().endswith(".json"):
                path += ".json"
            self.start_export(path)

    def start_export(self, path: str) -> workers.Worker:
        w = workers.Worker(self.state.export_job, path)
        w.signals.progress.connect(self._on_progress)
        w.signals.finished.connect(self._export_done)
        w.signals.failed.connect(self._export_failed)
        self._set_busy(True, tr("Exporting…"))
        self._job = w
        workers.start(w)
        return w

    def _export_done(self, result: ExportResult) -> None:
        self.state.last_export = result
        self._set_busy(False, tr("Exported to {name}").format(name=Path(result.output_path or "").name))
        self.state.add_activity(
            tr("Export completed"),
            tr("Items: {n}, changes applied: {a}").format(n=result.item_count_after, a=result.applied),
            "success",
        )
        extra = (
            "\n" + tr("Summary report: {name}").format(name=Path(result.report_path).name)
            if result.report_path
            else ""
        )
        if not self.quiet:
            dialogs.info(
                self,
                tr("Export completed"),
                tr(
                    "Saved {name}\n\nRenamed: {renamed}\nMoved: {moved}\n"
                    "Categorised: {categorized}\nDeleted: {deleted}\nMerged: {merged}\n"
                    "Folders created: {folders}"
                ).format(
                    name=Path(result.output_path or "").name,
                    renamed=result.renamed,
                    moved=result.moved,
                    categorized=result.categorized,
                    deleted=result.deleted,
                    merged=result.merged,
                    folders=len(result.folders_created),
                )
                + extra
                + "\n\n"
                + tr(
                    "The original file was not modified. Store the export securely "
                    "and delete it after importing into Bitwarden."
                ),
            )

    def _export_failed(self, message: str) -> None:
        self._set_busy(False, tr("Export failed"))
        self.state.add_activity(tr("Export failed"), message, "error")
        dialogs.error(self, tr("Export failed"), message)

    # ------------------------------------------------------------ busy
    def _on_progress(self, pct: int, text: str) -> None:
        self.progress.setValue(pct)
        self.status_text.setText(text)

    def _set_busy(self, on: bool, text: str) -> None:
        self.busy = on
        self.progress.setVisible(on)
        self.progress.setValue(0)
        self.status_text.setText(text)
        if on:
            self.setCursor(Qt.CursorShape.BusyCursor)
        else:
            self.unsetCursor()
