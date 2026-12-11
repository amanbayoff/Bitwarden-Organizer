"""Duplicates page: grouped duplicate candidates with confidence indicators."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QBrush, QColor, QFont
from PySide6.QtWidgets import (
    QAbstractItemView,
    QComboBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QTreeWidget,
    QTreeWidgetItem,
    QWidget,
)

from app.core.duplicate_detector import DuplicateKind
from app.core.review_manager import ChangeAction, ChangeStatus, ReviewError
from app.i18n import tr
from app.services.app_state import AppState
from app.ui import dialogs, theme
from app.ui.base import BasePage
from app.ui.widgets import Banner, button

KIND_COLORS = {
    DuplicateKind.EXACT: theme.ERROR,
    DuplicateKind.LIKELY: theme.WARNING,
    DuplicateKind.SIMILAR: theme.BLUE,
}
KEY_ROLE = Qt.ItemDataRole.UserRole + 5


class DuplicatesPage(BasePage):
    title = "Duplicates"
    subtitle = (
        "Exact, likely and similar entries compared by website, username and name. "
        "Passwords are never compared or shown."
    )

    def __init__(self, state: AppState, parent: QWidget | None = None) -> None:
        super().__init__(state, parent)
        self.b_mark = self.header.add_action(
            button(tr("Mark Checked for Deletion…"), "trash", "Danger", on_click=self.mark_checked)
        )
        self.body.addWidget(
            Banner(
                "info",
                tr(
                    "Nothing is ever deleted automatically. Checked items become Delete "
                    "proposals that you must approve in Review Changes before export. The original "
                    "file is never modified."
                ),
            )
        )
        bar = QHBoxLayout()
        self.f_kind = QComboBox()
        self.f_kind.addItem(tr("All groups"), None)
        for k in DuplicateKind:
            self.f_kind.addItem(tr(k.value), k.value)
        self.f_kind.setAccessibleName("Duplicate kind filter")
        self.f_kind.currentIndexChanged.connect(self.refresh)
        bar.addWidget(self.f_kind)
        bar.addWidget(button(tr("Expand All"), on_click=lambda: self.tree.expandAll()))
        bar.addWidget(button(tr("Collapse All"), on_click=lambda: self.tree.collapseAll()))
        bar.addStretch(1)
        self.summary = QLabel()
        self.summary.setObjectName("Muted")
        bar.addWidget(self.summary)
        self.body.addLayout(bar)

        self.tree = QTreeWidget()
        self.tree.setColumnCount(6)
        self.tree.setHeaderLabels(
            [tr(h) for h in ("Item", "Username", "Website", "Folder", "Revised", "Notes")]
        )
        self.tree.setAlternatingRowColors(True)
        self.tree.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.tree.setUniformRowHeights(True)
        self.tree.header().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self.tree.header().setStretchLastSection(False)
        for c, w in ((1, 190), (2, 170), (3, 120), (4, 100), (5, 150)):
            self.tree.setColumnWidth(c, w)
        self.body.addWidget(self.tree, 1)
        self.tree.itemChanged.connect(self._update_mark_button)

    def refresh(self) -> None:
        a, v = self.state.analysis, self.state.vault
        if a is None or v is None:
            return
        kind = self.f_kind.currentData()
        self.tree.blockSignals(True)
        self.tree.clear()
        bold = QFont(self.font())
        bold.setWeight(QFont.Weight.DemiBold)
        shown = 0
        for g in a.duplicates:
            if kind and g.kind.value != kind:
                continue
            shown += 1
            top = QTreeWidgetItem(
                [
                    tr("Group {id}  ·  {kind}  ·  {conf} confidence  ·  {reason}  ·  items: {n}").format(
                        id=g.group_id,
                        kind=tr(g.kind.value),
                        conf=f"{g.confidence:.0%}",
                        reason=g.reason,
                        n=len(g.item_keys),
                    )
                ]
            )
            top.setFont(0, bold)
            top.setForeground(0, QBrush(QColor(KIND_COLORS[g.kind])))
            top.setFirstColumnSpanned(True)
            top.setFlags(top.flags() & ~Qt.ItemFlag.ItemIsUserCheckable)
            self.tree.addTopLevelItem(top)
            for key in g.item_keys:
                it = v.item_by_key(key)
                if it is None:
                    continue
                pending = self.state.review.find(key, ChangeAction.DELETE)
                notes = []
                if it.has_passkey:
                    notes.append(tr("Has passkey"))
                if pending and pending.status is not ChangeStatus.REJECTED:
                    notes.append(tr("Delete: {status}").format(status=tr(pending.status.value).lower()))
                child = QTreeWidgetItem(
                    [
                        it.name or tr("(unnamed)"),
                        it.username,
                        it.website,
                        self.state.folder_display(it),
                        it.revision_date[:10],
                        ", ".join(notes),
                    ]
                )
                child.setData(0, KEY_ROLE, key)
                child.setFlags(child.flags() | Qt.ItemFlag.ItemIsUserCheckable)
                child.setCheckState(0, Qt.CheckState.Unchecked)
                if it.has_passkey:
                    child.setForeground(5, QBrush(QColor(theme.PURPLE)))
                elif notes:
                    child.setForeground(5, QBrush(QColor(theme.ERROR)))
                top.addChild(child)
            top.setExpanded(True)
            top.setFirstColumnSpanned(True)
        self.tree.blockSignals(False)
        items = len(a.duplicate_keys())
        self.summary.setText(
            tr("{shown} of {total} groups · {items} items involved").format(
                shown=shown, total=len(a.duplicates), items=items
            )
        )
        self._update_mark_button()

    def _checked(self) -> list[tuple[QTreeWidgetItem, str]]:
        out = []
        for i in range(self.tree.topLevelItemCount()):
            top = self.tree.topLevelItem(i)
            for j in range(top.childCount()):
                ch = top.child(j)
                if ch.checkState(0) == Qt.CheckState.Checked:
                    out.append((ch, ch.data(0, KEY_ROLE)))
        return out

    def _update_mark_button(self, *_a) -> None:
        self.b_mark.setEnabled(bool(self._checked()))

    def set_checked(self, keys: set[str]) -> None:
        """Programmatic selection helper (used by tests and keyboard workflows)."""
        for i in range(self.tree.topLevelItemCount()):
            top = self.tree.topLevelItem(i)
            for j in range(top.childCount()):
                ch = top.child(j)
                ch.setCheckState(
                    0, Qt.CheckState.Checked if ch.data(0, KEY_ROLE) in keys else Qt.CheckState.Unchecked
                )

    def mark_checked(self, confirmed: bool | None = None) -> int:
        checked = self._checked()
        if not checked or self.state.vault is None:
            return 0
        # Never allow removing every member of a group.
        for i in range(self.tree.topLevelItemCount()):
            top = self.tree.topLevelItem(i)
            if top.childCount() and all(
                top.child(j).checkState(0) == Qt.CheckState.Checked for j in range(top.childCount())
            ):
                dialogs.info(
                    self,
                    tr("Keep at least one"),
                    tr("{group}: leave at least one item unchecked to keep it.").format(group=top.text(0)),
                )
                return 0
        has_pk = any(
            self.state.vault.item_by_key(k).has_passkey for _, k in checked if self.state.vault.item_by_key(k)
        )
        msg = (
            tr("Propose deleting items: {n}?").format(n=len(checked))
            + "\n\n"
            + tr(
                "They will be removed from the exported file only after you approve the "
                "proposals in Review Changes."
            )
        )
        if has_pk:
            msg += "\n\n" + tr("Warning: at least one checked item contains a passkey.")
        if confirmed is None:
            confirmed = dialogs.confirm(self, tr("Confirm delete proposal"), msg, danger=True)
        if not confirmed:
            return 0
        n = 0
        for _, key in checked:
            it = self.state.vault.item_by_key(key)
            if it is None:
                continue
            try:
                self.state.review.propose(
                    key,
                    it.name,
                    ChangeAction.DELETE,
                    it.name or tr("(item)"),
                    tr("Delete item"),
                    tr("Duplicate detector"),
                )
                n += 1
            except ReviewError:
                pass
        self.state.review_updated()
        self.state.add_activity(
            tr("Deletion proposed"), tr("Duplicate items marked: {n}").format(n=n), "warning"
        )
        return n
