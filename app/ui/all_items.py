"""All Items page: searchable, sortable, filterable item table with details."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QComboBox,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QSplitter,
    QVBoxLayout,
    QWidget,
)

from app.core.merger import merge_blockers, orient
from app.core.review_manager import ChangeAction, ReviewError
from app.i18n import tr
from app.models.vault import VaultItem
from app.services.app_state import AppState
from app.ui import dialogs, icons, theme
from app.ui.base import BasePage
from app.ui.widgets import (
    Card,
    FilterProxy,
    RowsModel,
    button,
    confidence_color,
    make_table,
    selected_source_rows,
    status_color,
)

ALL = "All"
COLUMNS = [  # headers are translated by RowsModel
    ("name", "Name"),
    ("username", "Username"),
    ("website", "Website"),
    ("type", "Type"),
    ("folder", "Folder"),
    ("category", "Category"),
    ("status", "Status"),
]


class AllItemsPage(BasePage):
    title = "All Items"
    subtitle = "Search, filter and inspect every item. Passwords are never displayed."

    def __init__(self, state: AppState, parent: QWidget | None = None) -> None:
        super().__init__(state, parent)
        bar = QHBoxLayout()
        bar.setSpacing(10)
        self.search = QLineEdit()
        self.search.setPlaceholderText(tr("Search name, username, website, folder…"))
        self.search.addAction(
            icons.icon("search", theme.TEXT_2, 16), QLineEdit.ActionPosition.LeadingPosition
        )
        self.search.setClearButtonEnabled(True)
        bar.addWidget(self.search, 2)
        self.f_type = QComboBox()
        self.f_folder = QComboBox()
        self.f_cat = QComboBox()
        self.f_status = QComboBox()
        for label, combo in (
            ("Type", self.f_type),
            ("Folder", self.f_folder),
            ("Category", self.f_cat),
            ("Status", self.f_status),
        ):
            combo.setAccessibleName(f"{label} filter")
            combo.setMinimumWidth(130)
            combo.setToolTip(tr("Filter by {what}").format(what=tr(label).lower()))
            bar.addWidget(combo, 1)
        self.count = QLabel()
        self.count.setObjectName("Muted")
        bar.addWidget(self.count)
        self.body.addLayout(bar)

        split = QSplitter(Qt.Orientation.Horizontal)
        split.setChildrenCollapsible(False)
        self.model = RowsModel(COLUMNS)
        self.proxy = FilterProxy()
        self.proxy.setSourceModel(self.model)
        self.table = make_table(self.model, self.proxy, 0)
        self.table.setEditTriggers(self.table.EditTrigger.NoEditTriggers)
        self.table.setMinimumWidth(480)
        split.addWidget(self.table)

        self.details = Card()
        self.details.setMinimumWidth(270)
        self.details.setMaximumWidth(380)
        self.d_title = QLabel(tr("Select an item"))
        self.d_title.setObjectName("SectionTitle")
        self.d_title.setWordWrap(True)
        self.details.lay.addWidget(self.d_title)
        self.form = QFormLayout()
        self.form.setVerticalSpacing(8)
        self.form.setLabelAlignment(Qt.AlignmentFlag.AlignLeft)
        self.details.lay.addLayout(self.form)
        self.details.lay.addStretch(1)
        acts = QVBoxLayout()
        acts.setSpacing(8)
        self.b_rename = button(tr("Propose Rename…"), "pencil", on_click=self.propose_rename)
        self.b_move = button(tr("Move to Folder…"), "folder", on_click=self.propose_move)
        self.b_cat = button(tr("Change Category…"), "tag", on_click=self.propose_category)
        self.b_merge = button(
            tr("Merge…"),
            "merge",
            tooltip=tr("Select two items of one account: a password item and a passkey item"),
            on_click=self.propose_merge,
        )
        for b in (self.b_rename, self.b_move, self.b_cat, self.b_merge):
            acts.addWidget(b)
        note = QLabel(tr("Proposals go to Review Changes and are applied only after approval."))
        note.setObjectName("Muted")
        note.setWordWrap(True)
        acts.addWidget(note)
        self.details.lay.addLayout(acts)
        split.addWidget(self.details)
        split.setStretchFactor(0, 3)
        split.setStretchFactor(1, 1)
        self.body.addWidget(split, 1)

        self.search.textChanged.connect(self._apply_filters)
        for combo in (self.f_type, self.f_folder, self.f_cat, self.f_status):
            combo.currentTextChanged.connect(self._apply_filters)
        self.table.selectionModel().selectionChanged.connect(self._show_details)
        self._set_actions_enabled(False)

    # ------------------------------------------------------------------
    def refresh(self) -> None:
        st = self.state
        vault = st.vault
        if vault is None:
            return
        rows = []
        for it in vault.items:
            cat = st.category_of(it)
            status = st.item_status(it)
            rows.append(
                {
                    "_key": it.key,
                    "name": it.name or tr("(unnamed)"),
                    "username": it.username,
                    "website": it.website,
                    "type": tr(it.type.label),
                    "folder": st.folder_display(it),
                    "category": tr("Uncategorized") if cat.is_uncategorized else tr(cat.category),
                    "status": tr(status),
                    "_color:status": status_color(status),
                    "_color:type": theme.TYPE_COLORS.get(it.type.label),
                    "_color:category": confidence_color(cat.confidence),
                    "_tip:category": f"{cat.reason} ({cat.confidence:.0%})",
                }
            )
        self.model.set_rows(rows)
        self._fill_combo(self.f_type, tr("All types"), sorted({r["type"] for r in rows}))
        self._fill_combo(self.f_folder, tr("All folders"), sorted({r["folder"] for r in rows}, key=str.lower))
        self._fill_combo(self.f_cat, tr("All categories"), sorted({r["category"] for r in rows}))
        self._fill_combo(self.f_status, tr("All statuses"), sorted({r["status"] for r in rows}))
        self._apply_filters()
        self._show_details()

    def on_review_changed(self) -> None:
        """Update status/category cells in place so the selection is preserved."""
        v = self.state.vault
        if v is None or not self.model.rows:
            return
        for r in self.model.rows:
            it = v.item_by_key(r["_key"])
            if it is None:
                continue
            cat = self.state.category_of(it)
            status = self.state.item_status(it)
            r.update(
                {
                    "category": tr("Uncategorized") if cat.is_uncategorized else tr(cat.category),
                    "status": tr(status),
                    "_color:status": status_color(status),
                    "_color:category": confidence_color(cat.confidence),
                    "_tip:category": f"{cat.reason} ({cat.confidence:.0%})",
                }
            )
        self.model.dataChanged.emit(
            self.model.index(0, 0), self.model.index(len(self.model.rows) - 1, len(COLUMNS) - 1)
        )
        self._show_details()

    def _fill_combo(self, combo: QComboBox, all_label: str, values: list[str]) -> None:
        current = combo.currentText()
        combo.blockSignals(True)
        combo.clear()
        combo.addItem(all_label, ALL)
        for v in values:
            combo.addItem(v, v)
        i = combo.findText(current)
        combo.setCurrentIndex(i if i >= 0 else 0)
        combo.blockSignals(False)

    def _apply_filters(self) -> None:
        self.proxy.set_text(self.search.text())
        for key, combo in (
            ("type", self.f_type),
            ("folder", self.f_folder),
            ("category", self.f_cat),
            ("status", self.f_status),
        ):
            val = combo.currentData()
            self.proxy.set_filter(key, None if val in (None, ALL) else val)
        self.count.setText(
            tr("{shown} of {total} items").format(shown=self.proxy.rowCount(), total=self.model.rowCount())
        )

    def set_category_filter(self, category: str) -> None:
        i = self.f_cat.findText(category)
        self.f_cat.setCurrentIndex(max(0, i))

    def _current(self) -> VaultItem | None:
        rows = selected_source_rows(self.table)
        if not rows or self.state.vault is None:
            return None
        return self.state.vault.item_by_key(self.model.rows[rows[0]]["_key"])

    def _set_actions_enabled(self, on: bool) -> None:
        for b in (self.b_rename, self.b_move, self.b_cat):
            b.setEnabled(on)

    def _show_details(self, *_args) -> None:
        while self.form.rowCount():
            self.form.removeRow(0)
        it = self._current()
        self._set_actions_enabled(it is not None)
        self.b_merge.setEnabled(len(selected_source_rows(self.table)) == 2)
        if it is None:
            self.d_title.setText(tr("Select an item"))
            return
        cat = self.state.category_of(it)
        self.d_title.setText(it.name or tr("(unnamed)"))

        def add(label: str, value: str) -> None:
            v = QLabel(value or "—")
            v.setWordWrap(True)
            v.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
            lab = QLabel(tr(label))
            lab.setObjectName("Muted")
            self.form.addRow(lab, v)

        add("Type", tr(it.type.label))
        add("Username", it.username)
        add("Websites", "\n".join(it.uris[:6]) + ("\n…" if len(it.uris) > 6 else ""))
        add("Folder", self.state.folder_display(it))
        add("Category", f"{tr(cat.category)} ({cat.confidence:.0%})\n{cat.reason}")
        add("Password", tr("•••••••• (hidden)") if it.has_password else tr("None"))
        add("TOTP", tr("Configured (hidden)") if it.has_totp else tr("None"))
        add("Notes", tr("Present (hidden)") if it.has_notes else tr("None"))
        add(
            "Custom fields",
            ", ".join(n or tr("(unnamed)") for n in it.custom_field_names)
            if it.custom_field_names
            else tr("None"),
        )
        add("Passkeys", str(len(it.fido2_credentials)) if it.fido2_credentials else tr("None"))
        add("Attachments", str(it.attachment_count) if it.attachment_count else tr("None"))
        add("Revised", it.revision_date[:10])
        add("Status", tr(self.state.item_status(it)))

    # ------------------------------------------------------------ proposals
    def propose_rename(self) -> None:
        it = self._current()
        if not it:
            return
        new = dialogs.ask_text(self, tr("Propose rename"), tr("New name:"), it.name)
        if new:
            self._propose(it, ChangeAction.RENAME, it.name, new)

    def propose_move(self) -> None:
        it = self._current()
        if not it or not self.state.vault:
            return
        if self.state.vault.is_organization_export:
            dialogs.info(self, tr("Not available"), tr("Organization exports use collections, not folders."))
            return
        new = dialogs.ask_choice(
            self,
            tr("Move to folder"),
            tr("Folder (choose or type a new one):"),
            self.state.vault.folder_names,
            it.folder_name,
        )
        if new:
            self._propose(it, ChangeAction.MOVE_FOLDER, it.folder_name, new)

    def propose_category(self) -> None:
        it = self._current()
        if not it:
            return
        cur = self.state.category_of(it).category
        names = self.state.categorizer().names
        new = dialogs.ask_category(self, tr("Change category"), tr("Category:"), names, cur)
        if new:
            self._propose(it, ChangeAction.CHANGE_CATEGORY, it.folder_name or tr("No Folder"), new)

    def _selected_items(self) -> list[VaultItem]:
        v = self.state.vault
        if v is None:
            return []
        items = [v.item_by_key(self.model.rows[r]["_key"]) for r in selected_source_rows(self.table)]
        return [i for i in items if i is not None]

    def propose_merge(self, confirmed: bool | None = None) -> bool:
        items = self._selected_items()
        if len(items) != 2:
            dialogs.info(
                self,
                tr("Merge"),
                tr("Select exactly two items: the password item and the passkey item of one account."),
            )
            return False
        source, target = orient(*items)
        blockers = merge_blockers(source, target)
        if blockers:
            dialogs.info(self, tr("Cannot merge"), "\n".join("• " + b for b in blockers))
            return False
        if confirmed is None:
            confirmed = dialogs.confirm(
                self,
                tr("Merge"),
                tr(
                    "The passkey from '{src}' will be moved unchanged into '{dst}', and '{src}' "
                    "will be removed from the exported file. This happens only after you approve "
                    "the proposal in Review Changes. Continue?"
                ).format(src=source.name or tr("(unnamed)"), dst=target.name or tr("(unnamed)")),
            )
        if not confirmed:
            return False
        try:
            self.state.propose_merge(source, target, tr("Manual"))
        except ReviewError as exc:
            dialogs.info(self, tr("Cannot merge"), tr(str(exc)))
            return False
        self.state.add_activity(tr("Merge proposed"), f"{source.name} → {target.name}", "info")
        return True

    def _propose(self, it: VaultItem, action: ChangeAction, orig: str, new: str) -> None:
        try:
            self.state.propose(it, action, orig, new, tr("Manual"))
        except ReviewError as exc:
            dialogs.info(self, tr("Nothing to propose"), tr(str(exc)))
            return
        self.state.add_activity(tr("Change proposed"), f"{tr(action.value)}: {it.name}", "info")
