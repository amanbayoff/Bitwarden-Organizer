"""Categories page: smart category assignments, custom categories and rules."""

from __future__ import annotations

import copy

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QPixmap
from PySide6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QPlainTextEdit,
    QSplitter,
    QVBoxLayout,
    QWidget,
)

from app.core.categorizer import OTHER, Category
from app.core.review_manager import ChangeAction, ReviewError
from app.i18n import tr
from app.services.app_state import AppState
from app.ui import dialogs
from app.ui.base import BasePage
from app.ui.widgets import (
    Card,
    FilterProxy,
    RowsModel,
    button,
    confidence_color,
    make_table,
    selected_source_rows,
)

PALETTE = [
    "#4F8CFF",
    "#E45D5D",
    "#48C78E",
    "#F5B942",
    "#FF914D",
    "#3FC1C9",
    "#9B7BFF",
    "#E86FB8",
    "#6FCF97",
    "#56CCF2",
    "#F2994A",
]


class RuleDialog(QDialog):
    """Create or edit a category and its matching rules."""

    def __init__(self, parent: QWidget, cat: Category | None, existing: list[str]) -> None:
        super().__init__(parent)
        self.setWindowTitle(tr("Edit category rules") if cat else tr("New category"))
        self.setMinimumWidth(460)
        self.existing = existing
        self.original = cat.name if cat else None
        lay = QVBoxLayout(self)
        form = QFormLayout()
        self.name = QLineEdit(cat.name if cat else "")
        self.name.setEnabled(cat is None or not cat.builtin)
        self.domains = QPlainTextEdit("\n".join(cat.domains) if cat else "")
        self.domains.setPlaceholderText("example.com\nsub.example.org")
        self.keywords = QPlainTextEdit("\n".join(cat.keywords) if cat else "")
        self.keywords.setPlaceholderText(tr("keyword (matched in item and folder names)"))
        form.addRow(tr("Name"), self.name)
        form.addRow(tr("Website domains\n(one per line)"), self.domains)
        form.addRow(tr("Keywords\n(one per line)"), self.keywords)
        lay.addLayout(form)
        hint = QLabel(
            tr(
                "Rules use only domains, item names, usernames and folder names. "
                "Passwords are never used for categorisation."
            )
        )
        hint.setObjectName("Muted")
        hint.setWordWrap(True)
        lay.addWidget(hint)
        bb = QDialogButtonBox(QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel)
        bb.accepted.connect(self._accept)
        bb.rejected.connect(self.reject)
        lay.addWidget(bb)
        self.color = cat.color if cat else PALETTE[len(existing) % len(PALETTE)]
        self.builtin = cat.builtin if cat else False

    def _accept(self) -> None:
        name = self.name.text().strip()
        if not name:
            dialogs.info(self, tr("Name required"), tr("Please enter a category name."))
            return
        if name != self.original and name in self.existing:
            dialogs.info(
                self, tr("Duplicate name"), tr("A category named '{name}' already exists.").format(name=name)
            )
            return
        self.accept()

    def result_category(self) -> Category:
        def lines(w: QPlainTextEdit) -> list[str]:
            return [x.strip().lower() for x in w.toPlainText().splitlines() if x.strip()]

        return Category(
            self.name.text().strip(), lines(self.domains), lines(self.keywords), self.color, self.builtin
        )


def _dot(color: str) -> QPixmap:
    pm = QPixmap(12, 12)
    pm.fill(QColor(color))
    return pm


class CategoriesPage(BasePage):
    title = tr("Categories")
    subtitle = (
        "Smart categories from domains, names and folders. Uncertain matches stay "
        "suggestions until you queue and approve them."
    )

    def __init__(self, state: AppState, parent: QWidget | None = None) -> None:
        super().__init__(state, parent)
        self.b_queue = self.header.add_action(
            button(
                tr("Queue Confident Suggestions"),
                "sparkles",
                "Primary",
                on_click=self.queue_confident,
                tooltip=tr("Create review proposals for matches at or above the confidence threshold"),
            )
        )
        split = QSplitter(Qt.Orientation.Horizontal)
        split.setChildrenCollapsible(False)

        left = Card()
        left.setMinimumWidth(300)
        left.setMaximumWidth(360)
        t = QLabel(tr("Categories"))
        t.setObjectName("SectionTitle")
        left.lay.addWidget(t)
        self.list = QListWidget()
        self.list.setStyleSheet("QListWidget { border: none; background: transparent; }")
        left.lay.addWidget(self.list, 1)
        row = QHBoxLayout()
        row.addWidget(button(tr("Add"), "plus", on_click=self.add_category))
        row.addWidget(button(tr("Edit Rules"), "edit", on_click=self.edit_category))
        self.b_delete = button(
            "", "trash", "Danger", tr("Delete custom category"), on_click=self.delete_category
        )
        row.addWidget(self.b_delete)
        left.lay.addLayout(row)
        split.addWidget(left)

        right = Card()
        self.cat_title = QLabel("")
        self.cat_title.setObjectName("SectionTitle")
        self.cat_title.setWordWrap(True)  # long (translated) titles must not widen the page
        right.lay.addWidget(self.cat_title)
        hdr = QHBoxLayout()
        self.b_change = button(tr("Change Category of Selected…"), "tag", on_click=self.change_selected)
        hdr.addWidget(self.b_change)
        self.b_view = button(tr("Show in All Items"), "list", on_click=self.show_in_all)
        hdr.addWidget(self.b_view)
        hdr.addStretch(1)
        right.lay.addLayout(hdr)
        self.rules_label = QLabel()
        self.rules_label.setObjectName("Muted")
        self.rules_label.setWordWrap(True)
        right.lay.addWidget(self.rules_label)
        self.model = RowsModel(
            [
                ("name", tr("Name")),
                ("website", "Website"),
                ("folder", "Folder"),
                ("confidence", "Confidence"),
                ("reason", "Reason"),
                ("state", "State"),
            ]
        )
        self.proxy = FilterProxy()
        self.proxy.setSourceModel(self.model)
        self.table = make_table(self.model, self.proxy, 0)
        self.table.setEditTriggers(self.table.EditTrigger.NoEditTriggers)
        right.lay.addWidget(self.table, 1)
        split.addWidget(right)
        split.setStretchFactor(1, 1)
        self.body.addWidget(split, 1)
        self.list.currentItemChanged.connect(self._show_category)

    # ------------------------------------------------------------------
    def _categories(self) -> list[Category]:
        return self.state.settings.category_objects()

    def refresh(self) -> None:
        if self.state.vault is None:
            return
        counts: dict[str, int] = {}
        for it in self.state.vault.items:
            c = self.state.category_of(it)
            counts[c.category] = counts.get(c.category, 0) + 1
        current = self.list.currentItem().data(Qt.ItemDataRole.UserRole) if self.list.currentItem() else None
        self.list.blockSignals(True)
        self.list.clear()
        for cat in self._categories():
            li = QListWidgetItem(f"{tr(cat.name)}   ({counts.get(cat.name, 0)})")
            li.setData(Qt.ItemDataRole.UserRole, cat.name)
            li.setIcon(_dot(cat.color))
            self.list.addItem(li)
        self.list.blockSignals(False)
        names = [self.list.item(i).data(Qt.ItemDataRole.UserRole) for i in range(self.list.count())]
        idx = names.index(current) if current in names else 0
        self.list.setCurrentRow(idx)
        self._show_category()

    def selected_category(self) -> str:
        li = self.list.currentItem()
        return li.data(Qt.ItemDataRole.UserRole) if li else OTHER

    def _show_category(self, *_a) -> None:
        name = self.selected_category()
        cat = next((c for c in self._categories() if c.name == name), None)
        self.b_delete.setEnabled(bool(cat and not cat.builtin))
        rows = []
        thr = self.state.settings.confidence_threshold
        for it in self.state.vault.items if self.state.vault else []:
            r = self.state.category_of(it)
            if r.category != name:
                continue
            manual = self.state.review.find(it.key, ChangeAction.CHANGE_CATEGORY)
            state = (
                "Uncategorized"
                if r.is_uncategorized
                else "Manual"
                if manual is not None and r.confidence == 1.0
                else "Confident"
                if r.confidence >= thr
                else "Suggestion"
            )
            rows.append(
                {
                    "_key": it.key,
                    "name": it.name or tr("(unnamed)"),
                    "website": it.website,
                    "folder": self.state.folder_display(it),
                    "confidence": f"{r.confidence:.0%}",
                    "_sort:confidence": r.confidence,
                    "_color:confidence": confidence_color(r.confidence),
                    "reason": r.reason,
                    "state": tr(state),
                }
            )
        self.model.set_rows(rows)
        self.cat_title.setText(tr("{name} — items: {n}").format(name=tr(name), n=len(rows)))
        if cat:
            dom = ", ".join(cat.domains[:8]) + ("…" if len(cat.domains) > 8 else "")
            kw = ", ".join(cat.keywords[:10]) + ("…" if len(cat.keywords) > 10 else "")
            self.rules_label.setText(
                tr("Domains: {d}\nKeywords: {k}").format(d=dom or "—", k=kw or "—")
                + ("" if not cat.builtin else "\n" + tr("Built-in category"))
            )

    # ------------------------------------------------------------ actions
    def queue_confident(self) -> None:
        if not self.state.vault:
            return
        thr = self.state.settings.confidence_threshold
        n = 0
        for it in self.state.vault.items:
            r = self.state.analysis.categories.get(it.key) if self.state.analysis else None
            if not r or r.is_uncategorized or r.confidence < thr:
                continue
            if it.folder_name == r.category or self.state.review.find(it.key, ChangeAction.CHANGE_CATEGORY):
                continue
            try:
                self.state.review.propose(
                    it.key,
                    it.name,
                    ChangeAction.CHANGE_CATEGORY,
                    it.folder_name or tr("No Folder"),
                    r.category,
                    tr("Smart category ({p})").format(p=f"{r.confidence:.0%}"),
                )
                n += 1
            except ReviewError:
                continue
        self.state.review_updated()
        self.state.add_activity(
            tr("Category suggestions queued"), tr("Proposals added: {n}").format(n=n), "info"
        )
        dialogs.info(
            self,
            tr("Suggestions queued"),
            tr("Category proposals added to Review Changes: {n}.").format(n=n),
        )

    def change_selected(self) -> None:
        rows = selected_source_rows(self.table)
        if not rows or not self.state.vault:
            dialogs.info(self, tr("No selection"), tr("Select one or more items first."))
            return
        names = [c.name for c in self._categories()]
        new = dialogs.ask_category(
            self, tr("Change category"), tr("New category:"), names, self.selected_category()
        )
        if not new:
            return
        n = 0
        for r in rows:
            it = self.state.vault.item_by_key(self.model.rows[r]["_key"])
            if it is None:
                continue
            try:
                self.state.review.propose(
                    it.key,
                    it.name,
                    ChangeAction.CHANGE_CATEGORY,
                    it.folder_name or tr("No Folder"),
                    new,
                    tr("Manual"),
                )
                n += 1
            except ReviewError:
                pass
        self.state.review_updated()
        self.state.add_activity(
            tr("Category change proposed"), tr("{n} items → {c}").format(n=n, c=tr(new)), "info"
        )

    def show_in_all(self) -> None:
        self.state.navigate.emit("all_items:" + self.selected_category())

    def _save_categories(self, cats: list[Category]) -> None:
        s = copy.deepcopy(self.state.settings)
        s.set_categories(cats)
        self.state.update_settings(s)

    def add_category(self) -> None:
        cats = self._categories()
        dlg = RuleDialog(self, None, [c.name for c in cats])
        if dlg.exec():
            new = dlg.result_category()
            others = [c for c in cats if c.name != OTHER]
            other = [c for c in cats if c.name == OTHER]
            self._save_categories(others + [new] + other)

    def edit_category(self) -> None:
        cats = self._categories()
        name = self.selected_category()
        cat = next((c for c in cats if c.name == name), None)
        if cat is None:
            return
        dlg = RuleDialog(self, cat, [c.name for c in cats])
        if dlg.exec():
            new = dlg.result_category()
            self._save_categories([new if c.name == name else c for c in cats])

    def delete_category(self) -> None:
        name = self.selected_category()
        cats = self._categories()
        cat = next((c for c in cats if c.name == name), None)
        if cat is None or cat.builtin:
            return
        if dialogs.confirm(
            self,
            tr("Delete category"),
            tr(
                "Delete the custom category '{name}'? Its rules will be removed. "
                "Vault items are not affected."
            ).format(name=name),
            danger=True,
        ):
            self._save_categories([c for c in cats if c.name != name])
