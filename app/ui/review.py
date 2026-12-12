"""Review Changes page: approve / reject / edit / undo proposed changes."""

from __future__ import annotations

from PySide6.QtCore import QItemSelectionModel, Signal
from PySide6.QtWidgets import QComboBox, QHBoxLayout, QWidget

from app.core.review_manager import (
    EDITABLE_ACTIONS,
    ChangeAction,
    ChangeStatus,
    ReviewError,
)
from app.i18n import tr
from app.services.app_state import AppState
from app.ui import dialogs, theme
from app.ui.base import BasePage
from app.ui.widgets import (
    Banner,
    FilterProxy,
    RowsModel,
    StatCard,
    button,
    make_table,
    selected_source_rows,
    status_color,
)

ACTION_COLORS = {
    ChangeAction.RENAME: theme.BLUE,
    ChangeAction.MOVE_FOLDER: theme.TEAL,
    ChangeAction.CHANGE_CATEGORY: theme.PURPLE,
    ChangeAction.DELETE: theme.ERROR,
    ChangeAction.MERGE: theme.ACCENT,
}


class ReviewPage(BasePage):
    title = "Review Changes"
    subtitle = (
        "Every proposal must be approved before it is written to the export. "
        "Rejected and pending changes are never applied."
    )
    request_export = Signal()

    def __init__(self, state: AppState, parent: QWidget | None = None) -> None:
        super().__init__(state, parent)
        self.b_export = self.header.add_action(button(tr("Export Results"), "download", "Primary"))
        self.b_export.clicked.connect(self.request_export)
        stats = QHBoxLayout()
        stats.setSpacing(14)
        self.c_pending = StatCard("clock", tr("Pending"), theme.WARNING, show_meter=False)
        self.c_approved = StatCard("check-circle", tr("Approved"), theme.SUCCESS, show_meter=False)
        self.c_rejected = StatCard("x", tr("Rejected"), theme.ERROR, show_meter=False)
        for c in (self.c_pending, self.c_approved, self.c_rejected):
            c.setMinimumHeight(84)
            stats.addWidget(c)
        self.body.addLayout(stats)

        bar = QHBoxLayout()
        bar.setSpacing(8)
        self.f_status = QComboBox()
        self.f_status.setAccessibleName("Status filter")
        self.f_status.addItem(tr("All statuses"), "")
        for s in ChangeStatus:
            self.f_status.addItem(tr(s.value), s.value)
        self.f_action = QComboBox()
        self.f_action.setAccessibleName("Action filter")
        self.f_action.addItem(tr("All actions"), "")
        for a in ChangeAction:
            self.f_action.addItem(tr(a.value), a.value)
        bar.addWidget(self.f_status)
        bar.addWidget(self.f_action)
        bar.addStretch(1)
        filter_bar = bar
        bar = QHBoxLayout()
        bar.setSpacing(8)
        self.b_select_all = button(tr("Select All"), "check", on_click=self.select_all)
        self.b_approve = button(tr("Approve Selected"), "check", "Success", on_click=self.approve_selected)
        self.b_reject = button(tr("Reject Selected"), "x", "Danger", on_click=self.reject_selected)
        self.b_edit = button(tr("Edit…"), "edit", on_click=self.edit_current)
        self.b_undo = button(
            tr("Undo"), "undo", tooltip=tr("Undo the last review action"), on_click=self.undo
        )
        self.b_remove = button(
            tr("Remove"), "trash", tooltip=tr("Remove selected proposals"), on_click=self.remove_selected
        )
        # Two rows so the page fits 1100 px wide windows with longer (Russian) labels.
        filter_bar.addWidget(self.b_select_all)
        filter_bar.addWidget(self.b_undo)
        for b in (self.b_approve, self.b_reject, self.b_edit, self.b_remove):
            bar.addWidget(b)
        bar.addStretch(1)
        self.body.addLayout(filter_bar)
        self.body.addLayout(bar)

        self.model = RowsModel(
            [
                ("item", tr("Item")),
                ("action", tr("Action")),
                ("original", tr("Original Value")),
                ("proposed", tr("Proposed Value")),
                ("status", tr("Status")),
                ("source", tr("Source")),
            ],
            checkable=True,
        )
        self.proxy = FilterProxy()
        self.proxy.setSourceModel(self.model)
        self.table = make_table(self.model, self.proxy, 3)
        self.table.setEditTriggers(self.table.EditTrigger.NoEditTriggers)
        self.table.setColumnWidth(0, 200)
        self.table.doubleClicked.connect(lambda _i: self.edit_current())
        self.body.addWidget(self.table, 1)
        self.empty_hint = Banner(
            "info",
            tr("No proposals yet. Use Categories, Duplicates, Rename or All Items to propose changes."),
        )
        self.body.addWidget(self.empty_hint)
        self.f_status.currentIndexChanged.connect(self._filter)
        self.f_action.currentIndexChanged.connect(self._filter)
        self.table.selectionModel().selectionChanged.connect(self._update_buttons)
        self.model.checked_changed.connect(self._update_buttons)

    # ------------------------------------------------------------------
    def refresh(self) -> None:
        checked = {r["_id"] for r in self.model.checked_rows()}
        selected = {self.model.rows[i]["_id"] for i in selected_source_rows(self.table)}
        rows = []
        for c in self.state.review.changes:
            is_cat = c.action is ChangeAction.CHANGE_CATEGORY
            rows.append(
                {
                    "_id": c.change_id,
                    "_key": c.item_key,
                    "_checked": c.change_id in checked,
                    "item": c.item_name or tr("(unnamed)"),
                    "action": tr(c.action.value),
                    "_filter:action": c.action.value,
                    "original": (tr(c.original) if is_cat else c.original) or "—",
                    "proposed": (tr(c.proposed) if is_cat else c.proposed) or "—",
                    "status": tr(c.status.value),
                    "_filter:status": c.status.value,
                    "source": c.source,
                    "_color:status": status_color(c.status.value),
                    "_color:action": ACTION_COLORS[c.action],
                    "_sort:item": f"{c.item_name.lower()}",
                }
            )
        self.model.set_rows(rows)
        r = self.state.review
        self.c_pending.set_value(len(r.by_status(ChangeStatus.PENDING)))
        self.c_approved.set_value(len(r.by_status(ChangeStatus.APPROVED)))
        self.c_rejected.set_value(len(r.by_status(ChangeStatus.REJECTED)))
        self.empty_hint.setVisible(not rows)
        self._filter()
        self._reselect(selected)

    def _reselect(self, ids: set[int]) -> None:
        """Keep the row selection across refreshes (e.g. after Edit or Approve)."""
        if not ids:
            return
        sel = self.table.selectionModel()
        flags = QItemSelectionModel.SelectionFlag.Select | QItemSelectionModel.SelectionFlag.Rows
        for i, r in enumerate(self.model.rows):
            if r["_id"] in ids:
                idx = self.proxy.mapFromSource(self.model.index(i, 0))
                if idx.isValid():
                    sel.select(idx, flags)
        self._update_buttons()

    def _filter(self) -> None:
        self.proxy.set_filter("status", self.f_status.currentData() or None)
        self.proxy.set_filter("action", self.f_action.currentData() or None)
        self._update_buttons()

    def _target_ids(self) -> list[int]:
        """Checked rows if any are checked, otherwise the selected rows."""
        ids = [r["_id"] for r in self.model.checked_rows()]
        if ids:
            return ids
        return [self.model.rows[i]["_id"] for i in selected_source_rows(self.table)]

    def _update_buttons(self, *_a) -> None:
        has = bool(self._target_ids())
        for b in (self.b_approve, self.b_reject, self.b_remove):
            b.setEnabled(has)
        self.b_edit.setEnabled(
            len(selected_source_rows(self.table)) == 1 or len(self.model.checked_rows()) == 1
        )
        self.b_undo.setEnabled(self.state.review.can_undo)
        self.b_export.setEnabled(self.state.has_vault)
        self.b_select_all.setEnabled(self.proxy.rowCount() > 0)

    def select_all(self) -> None:
        visible = {self.proxy.mapToSource(self.proxy.index(i, 0)).row() for i in range(self.proxy.rowCount())}
        all_on = all(self.model.rows[i].get("_checked") for i in visible) if visible else False
        for i in visible:
            self.model.rows[i]["_checked"] = not all_on
        self.model.set_rows(self.model.rows)
        self._update_buttons()

    def approve_selected(self, confirmed: bool | None = None) -> int:
        ids = self._target_ids()
        if not ids:
            return 0
        deletes = [
            i
            for i in ids
            if self.state.review.get(i).action is ChangeAction.DELETE
            and self.state.review.get(i).status is not ChangeStatus.APPROVED
        ]
        if deletes:
            if confirmed is None:
                confirmed = dialogs.confirm(
                    self,
                    tr("Approve deletions"),
                    tr(
                        "Deletions to approve: {n}. The items will be omitted from the "
                        "exported file (the original file stays unchanged). Continue?"
                    ).format(n=len(deletes)),
                    danger=True,
                )
            if not confirmed:
                return 0
        n = self.state.review.approve(ids)
        self._after(tr("Changes approved: {n}").format(n=n))
        return n

    def reject_selected(self) -> int:
        ids = self._target_ids()
        n = self.state.review.reject(ids)
        self._after(tr("Changes rejected: {n}").format(n=n))
        return n

    def remove_selected(self) -> int:
        ids = self._target_ids()
        n = self.state.review.remove(ids)
        self._after(tr("Proposals removed: {n}").format(n=n))
        return n

    def edit_current(self, new_value: str | None = None) -> bool:
        rows = selected_source_rows(self.table)
        ids = (
            [self.model.rows[rows[0]]["_id"]]
            if len(rows) == 1
            else [r["_id"] for r in self.model.checked_rows()]
        )
        if len(ids) != 1:
            return False
        c = self.state.review.get(ids[0])
        if c.action not in EDITABLE_ACTIONS:
            dialogs.info(
                self,
                tr("Not editable"),
                tr("Delete and merge proposals cannot be edited; reject or remove them instead."),
            )
            return False
        if new_value is None:
            if c.action is ChangeAction.CHANGE_CATEGORY:
                new_value = dialogs.ask_category(
                    self, tr("Edit category"), tr("Category:"), self.state.categorizer().names, c.proposed
                )
            elif c.action is ChangeAction.MOVE_FOLDER and self.state.vault:
                new_value = dialogs.ask_choice(
                    self, tr("Edit folder"), tr("Folder:"), self.state.vault.folder_names, c.proposed
                )
            else:
                new_value = dialogs.ask_text(self, tr("Edit proposal"), tr("Proposed value:"), c.proposed)
        if not new_value:
            return False
        try:
            self.state.review.edit(c.change_id, new_value)
        except ReviewError as exc:
            dialogs.info(self, tr("Cannot edit"), tr(str(exc)))
            return False
        self._after(tr("Edited proposal (needs approval again)"))
        return True

    def undo(self) -> bool:
        ok = self.state.review.undo()
        if ok:
            self._after(tr("Undid last review action"))
        return ok

    def _after(self, msg: str) -> None:
        self.state.add_activity(tr("Review updated"), msg, "info")
        self.state.review_updated()
