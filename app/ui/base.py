"""Common page scaffolding."""

from __future__ import annotations

from PySide6.QtWidgets import QFrame, QScrollArea, QStackedWidget, QVBoxLayout, QWidget

from app.i18n import tr
from app.services.app_state import AppState
from app.ui.widgets import EmptyState, PageHeader


class BasePage(QWidget):
    """Page with a header, an empty state (no vault) and a content area."""

    title = "Page"
    subtitle = ""
    needs_vault = True

    def __init__(self, state: AppState, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.state = state
        self.setObjectName(f"Page_{type(self).__name__}")
        # The whole page sits in a scroll area so that it always fits the window,
        # whatever the system font / DPI (content scrolls instead of overflowing).
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        self.scroller = QScrollArea()
        self.scroller.setWidgetResizable(True)
        self.scroller.setFrameShape(QFrame.Shape.NoFrame)
        inner = QWidget()
        inner.setObjectName("PageBody")
        self.scroller.setWidget(inner)
        root.addWidget(self.scroller)
        outer = QVBoxLayout(inner)
        outer.setContentsMargins(28, 24, 28, 24)
        outer.setSpacing(18)
        self.page_layout = outer
        self.header = PageHeader(tr(self.title), tr(self.subtitle) if self.subtitle else "")
        outer.addWidget(self.header)
        self.stack = QStackedWidget()
        outer.addWidget(self.stack, 1)
        self.empty = EmptyState(
            tr("No vault loaded"),
            tr(
                "Import an unencrypted Bitwarden JSON export to get started.\n"
                "Everything is processed locally on this device."
            ),
        )
        self.empty.action_clicked.connect(lambda: state.navigate.emit("import"))
        self.content = QWidget()
        self.body = QVBoxLayout(self.content)
        self.body.setContentsMargins(0, 0, 0, 0)
        self.body.setSpacing(14)
        self.stack.addWidget(self.empty)
        self.stack.addWidget(self.content)
        self._dirty = True
        state.vault_changed.connect(self._mark_dirty)
        state.review_changed.connect(self._review_changed)

    def _mark_dirty(self) -> None:
        self._dirty = True
        if self.isVisible():
            self.ensure_fresh()

    def _review_changed(self) -> None:
        if self.isVisible():
            self.on_review_changed()
        else:
            self._dirty = True

    def ensure_fresh(self) -> None:
        """Refresh the page if data changed since it was last shown."""
        if not self._dirty:
            return
        self._dirty = False
        has = self.state.has_vault or not self.needs_vault
        self.stack.setCurrentWidget(self.content if has else self.empty)
        if has:
            self.refresh()

    def showEvent(self, e) -> None:  # noqa: N802
        super().showEvent(e)
        self.ensure_fresh()

    def refresh(self) -> None:  # pragma: no cover - overridden
        pass

    def on_review_changed(self) -> None:
        if self.state.has_vault or not self.needs_vault:
            self.refresh()
