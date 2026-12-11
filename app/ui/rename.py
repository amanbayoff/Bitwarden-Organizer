"""Smart Rename page: editable suggestions that become review proposals."""

from __future__ import annotations

from PySide6.QtWidgets import QComboBox, QHBoxLayout, QLabel, QLineEdit, QWidget

from app.core.review_manager import ChangeAction, ReviewError
from app.i18n import tr
from app.services.app_state import AppState
from app.ui import dialogs, icons, theme
from app.ui.base import BasePage
from app.ui.widgets import Banner, FilterProxy, RowsModel, button, confidence_color, make_table


class RenamePage(BasePage):
    title = "Smart Rename"
    subtitle = (
        "Standardised names generated from brands and websites. Double-click a "
        "suggestion to edit it. Nothing is renamed without approval."
    )

    def __init__(self, state: AppState, parent: QWidget | None = None) -> None:
        super().__init__(state, parent)
        self.b_queue = self.header.add_action(
            button(tr("Queue Selected for Review"), "review", "Primary", on_click=self.queue_selected)
        )
        bar = QHBoxLayout()
        self.search = QLineEdit()
        self.search.setPlaceholderText(tr("Search suggestions…"))
        self.search.addAction(
            icons.icon("search", theme.TEXT_2, 16), QLineEdit.ActionPosition.LeadingPosition
        )
        self.search.setClearButtonEnabled(True)
        bar.addWidget(self.search, 2)
        self.f_conf = QComboBox()
        self.f_conf.setAccessibleName("Confidence filter")
        for label, val in (
            (tr("All confidence levels"), ""),
            (tr("High (≥ 90%)"), "High"),
            (tr("Medium (70–89%)"), "Medium"),
            (tr("Low (< 70%)"), "Low"),
        ):
            self.f_conf.addItem(label, val)
        bar.addWidget(self.f_conf, 1)
        bar.addWidget(button(tr("Select All"), "check", on_click=lambda: self._check_visible(True)))
        bar.addWidget(button(tr("Select None"), "x", on_click=lambda: self._check_visible(False)))
        self.count = QLabel()
        self.count.setObjectName("Muted")
        bar.addWidget(self.count)
        self.body.addLayout(bar)
        self.model = RowsModel(
            [
                ("original", tr("Original Name")),
                ("suggested", tr("Suggested Name")),
                ("website", tr("Website")),
                ("category", tr("Category")),
                ("confidence", tr("Confidence")),
                ("state", tr("Review")),
            ],
            checkable=True,
            editable={"suggested"},
        )
        self.model.on_edit = self._on_edit
        self.proxy = FilterProxy()
        self.proxy.setSourceModel(self.model)
        self.table = make_table(self.model, self.proxy, 1)
        self.table.setColumnWidth(0, 230)
        self.body.addWidget(self.table, 1)
        self.body.addWidget(
            Banner(
                "info",
                tr(
                    "Checked rows are pre-selected when confidence is at or above the threshold "
                    "set in Settings. Queued renames appear in Review Changes as pending."
                ),
            )
        )
        self.search.textChanged.connect(self._filter)
        self.f_conf.currentIndexChanged.connect(self._filter)
        self.model.checked_changed.connect(self._update_count)

    def refresh(self) -> None:
        a, v = self.state.analysis, self.state.vault
        if a is None or v is None:
            return
        thr = self.state.settings.confidence_threshold
        rows = []
        for s in a.renames:
            it = v.item_by_key(s.item_key)
            if it is None:
                continue
            existing = self.state.review.find(s.item_key, ChangeAction.RENAME)
            cat = self.state.category_of(it)
            level = "High" if s.confidence >= 0.9 else "Medium" if s.confidence >= 0.7 else "Low"
            rows.append(
                {
                    "_key": s.item_key,
                    "_checked": s.confidence >= thr and existing is None,
                    "original": s.original or tr("(unnamed)"),
                    "suggested": existing.proposed if existing else s.suggested,
                    "website": it.website,
                    "category": tr("Uncategorized") if cat.is_uncategorized else tr(cat.category),
                    "confidence": f"{s.confidence:.0%}",
                    "_sort:confidence": s.confidence,
                    "_filter:conf": level,
                    "_color:confidence": confidence_color(s.confidence),
                    "_tip:confidence": tr(s.reason),
                    "state": tr(existing.status.value if existing else "Not queued"),
                    "_color:state": theme.ACCENT if existing else theme.TEXT_2,
                }
            )
        self.model.set_rows(rows)
        self._filter()

    def on_review_changed(self) -> None:
        # keep user edits/checks; just refresh the review column
        for r in self.model.rows:
            ch = self.state.review.find(r["_key"], ChangeAction.RENAME)
            r["state"] = tr(ch.status.value if ch else "Not queued")
            r["_color:state"] = theme.ACCENT if ch else theme.TEXT_2
        if self.model.rows:
            self.model.dataChanged.emit(self.model.index(0, 0), self.model.index(len(self.model.rows) - 1, 5))

    def _filter(self) -> None:
        self.proxy.set_text(self.search.text())
        self.proxy.set_filter("conf", self.f_conf.currentData() or None)
        self._update_count()

    def _update_count(self) -> None:
        self.count.setText(
            tr("{n} selected · {m} shown").format(n=len(self.model.checked_rows()), m=self.proxy.rowCount())
        )

    def _check_visible(self, on: bool) -> None:
        for r in range(self.proxy.rowCount()):
            src = self.proxy.mapToSource(self.proxy.index(r, 0)).row()
            self.model.rows[src]["_checked"] = on
        if self.model.rows:
            self.model.dataChanged.emit(self.model.index(0, 0), self.model.index(len(self.model.rows) - 1, 0))
        self._update_count()

    def _on_edit(self, row: dict, key: str, text: str) -> bool:
        if key == "suggested" and not text:
            dialogs.info(self, tr("Invalid name"), tr("A name cannot be empty."))
            return False
        row["_checked"] = True
        return True

    def queue_selected(self) -> int:
        v = self.state.vault
        if v is None:
            return 0
        rows = self.model.checked_rows()
        if not rows:
            dialogs.info(self, tr("Nothing selected"), tr("Check one or more suggestions first."))
            return 0
        n = 0
        for r in rows:
            it = v.item_by_key(r["_key"])
            if it is None:
                continue
            try:
                self.state.review.propose(
                    it.key,
                    it.name,
                    ChangeAction.RENAME,
                    it.name,
                    r["suggested"],
                    tr("Smart rename ({p})").format(p=r["confidence"]),
                )
                r["_checked"] = False
                n += 1
            except ReviewError:
                continue
        self.state.review_updated()
        self.state.add_activity(tr("Renames queued"), tr("Rename proposals added: {n}").format(n=n), "info")
        self._update_count()
        return n
