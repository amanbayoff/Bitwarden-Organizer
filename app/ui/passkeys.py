"""Passkeys page: read-only view of detected FIDO2 credentials."""

from __future__ import annotations

from PySide6.QtWidgets import QHBoxLayout, QLabel, QWidget

from app.core.passkey_detector import LIMITATION_NOTE
from app.core.review_manager import ChangeAction, ReviewError
from app.i18n import tr
from app.services.app_state import AppState
from app.ui import dialogs, theme
from app.ui.base import BasePage
from app.ui.widgets import (
    Banner,
    Card,
    RowsModel,
    StatCard,
    button,
    confidence_color,
    make_table,
    status_color,
)


def _fmt(v) -> str:
    if v is None or v == "":
        return "—"
    return str(v)


class PasskeysPage(BasePage):
    title = "Passkeys"
    subtitle = "Passkeys are listed separately from ordinary logins. Their data is never changed."

    def __init__(self, state: AppState, parent: QWidget | None = None) -> None:
        super().__init__(state, parent)
        stats = QHBoxLayout()
        stats.setSpacing(14)
        self.c_total = StatCard("key", tr("Passkeys"), theme.ACCENT, show_meter=False)
        self.c_items = StatCard("users", tr("Items"), theme.BLUE, show_meter=False)
        self.c_incomplete = StatCard("alert", tr("Incomplete"), theme.WARNING, show_meter=False)
        self.c_unknown = StatCard("info", tr("Unknown"), theme.TEXT_2, show_meter=False)
        self.c_items.setToolTip(tr("Vault items that contain at least one passkey"))
        self.c_unknown.setToolTip(tr("Credential records that could not be identified as passkeys"))
        for c in (self.c_total, self.c_items, self.c_incomplete, self.c_unknown):
            c.setMinimumHeight(84)
            stats.addWidget(c)
        self.body.addLayout(stats)
        self.body.addWidget(Banner("info", tr(LIMITATION_NOTE)))

        mcard = Card()
        mh = QHBoxLayout()
        mt = QLabel(tr("Passkeys to merge"))
        mt.setObjectName("SectionTitle")
        mh.addWidget(mt, 1)
        self.b_merge = button(
            tr("Propose Merge for Checked"), "merge", "Primary", on_click=self.propose_checked_merges
        )
        mh.addWidget(self.b_merge)
        mcard.lay.addLayout(mh)
        self.merge_hint = QLabel(
            tr(
                "A password and a passkey of the same account are stored as separate items. "
                "Merging moves the passkey unchanged into the password item; the empty passkey "
                "item is removed from the export. Applied only after approval."
            )
        )
        self.merge_hint.setObjectName("Muted")
        self.merge_hint.setWordWrap(True)
        mcard.lay.addWidget(self.merge_hint)
        self.merge_model = RowsModel(
            [
                ("source", "Passkey item"),
                ("target", "Password item"),
                ("domain", "Website"),
                ("user", "Username"),
                ("confidence", "Confidence"),
                ("state", "Review"),
            ],
            checkable=True,
        )
        self.merge_table = make_table(self.merge_model, None, 1)
        self.merge_table.setEditTriggers(self.merge_table.EditTrigger.NoEditTriggers)
        self.merge_table.setMinimumHeight(110)
        self.merge_table.setColumnWidth(0, 230)
        self.merge_table.setColumnWidth(1, 200)
        mcard.lay.addWidget(self.merge_table, 1)
        self.merge_model.checked_changed.connect(self._update_merge_button)
        self.body.addWidget(mcard, 2)

        card = Card()
        t = QLabel(tr("Detected passkeys"))
        t.setObjectName("SectionTitle")
        card.lay.addWidget(t)
        self.model = RowsModel(
            [
                ("item", "Item"),
                ("rpId", "Relying party"),
                ("rpName", "RP name"),
                ("userName", "User"),
                ("algo", "Algorithm"),
                ("created", "Created"),
                ("discoverable", "Discoverable"),
                ("status", "Status"),
            ]
        )
        self.table = make_table(self.model, None, 0)
        self.table.setEditTriggers(self.table.EditTrigger.NoEditTriggers)
        self.table.setMinimumHeight(120)
        card.lay.addWidget(self.table, 1)
        self.body.addWidget(card, 3)

        card2 = Card()
        t2 = QLabel(tr("Unknown credential records"))
        t2.setObjectName("SectionTitle")
        card2.lay.addWidget(t2)
        self.unknown_model = RowsModel([("item", "Item"), ("reason", "Reason")])
        self.unknown_table = make_table(self.unknown_model, None, 1)
        self.unknown_table.setEditTriggers(self.unknown_table.EditTrigger.NoEditTriggers)
        self.unknown_table.setMinimumHeight(80)
        card2.lay.addWidget(self.unknown_table, 1)
        self.body.addWidget(card2, 2)

    def refresh(self) -> None:
        a = self.state.analysis
        if a is None:
            return
        rep = a.passkeys
        rows = []
        for p in rep.passkeys:
            m = p.metadata
            algo = "/".join(x for x in (m.get("keyAlgorithm"), m.get("keyCurve")) if x) or "—"
            rows.append(
                {
                    "item": p.item_name or tr("(unnamed)"),
                    "rpId": _fmt(m.get("rpId")),
                    "rpName": _fmt(m.get("rpName")),
                    "userName": _fmt(m.get("userName") or m.get("userDisplayName")),
                    "algo": algo,
                    "created": _fmt(m.get("creationDate"))[:10],
                    "discoverable": _fmt(m.get("discoverable")),
                    "status": p.status,
                    "_color:status": status_color("Complete" if p.complete else "Incomplete"),
                    "_key": p.item_key,
                }
            )
        self.model.set_rows(rows)
        self.unknown_model.set_rows(
            [
                {"item": u.item_name or tr("(unnamed)"), "reason": u.reason, "_key": u.item_key}
                for u in rep.unknown
            ]
        )
        self._refresh_merges()
        self.c_total.set_value(len(rep.passkeys))
        self.c_items.set_value(len(rep.item_keys))
        self.c_incomplete.set_value(sum(1 for p in rep.passkeys if not p.complete))
        self.c_unknown.set_value(len(rep.unknown))

    def _refresh_merges(self) -> None:
        a, v = self.state.analysis, self.state.vault
        rows = []
        if a is not None and v is not None:
            for m in a.merges:
                src, tgt = v.item_by_key(m.source_key), v.item_by_key(m.target_key)
                if src is None or tgt is None:
                    continue
                existing = self.state.review.find(m.source_key, ChangeAction.MERGE)
                rows.append(
                    {
                        "_key": m.source_key,
                        "_target": m.target_key,
                        "_checked": existing is None,
                        "source": src.name or tr("(unnamed)"),
                        "target": tgt.name or tr("(unnamed)"),
                        "domain": m.domain,
                        "user": tgt.username or src.username,
                        "confidence": f"{m.confidence:.0%}",
                        "_sort:confidence": m.confidence,
                        "_color:confidence": confidence_color(m.confidence),
                        "_tip:confidence": m.reason,
                        "state": tr(existing.status.value if existing else "Not queued"),
                        "_color:state": theme.ACCENT if existing else theme.TEXT_2,
                    }
                )
        self.merge_model.set_rows(rows)
        self._update_merge_button()

    def _update_merge_button(self, *_a) -> None:
        self.b_merge.setEnabled(bool(self.merge_model.checked_rows()))

    def propose_checked_merges(self) -> int:
        v = self.state.vault
        rows = self.merge_model.checked_rows()
        if v is None or not rows:
            return 0
        n, errors = 0, []
        for r in rows:
            src, tgt = v.item_by_key(r["_key"]), v.item_by_key(r["_target"])
            if src is None or tgt is None:
                continue
            try:
                self.state.propose_merge(src, tgt, tr("Merge detector"))
                n += 1
            except ReviewError as exc:
                errors.append(f"{src.name}: {exc}")
        if n:
            self.state.add_activity(
                tr("Merge proposed"), tr("Merge proposals added: {n}").format(n=n), "info"
            )
        if errors:
            dialogs.info(self, tr("Cannot merge"), "\n".join(errors))
        return n

    def on_review_changed(self) -> None:
        self._refresh_merges()
