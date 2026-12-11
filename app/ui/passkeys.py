"""Passkeys page: read-only view of detected FIDO2 credentials."""

from __future__ import annotations

from PySide6.QtWidgets import QHBoxLayout, QLabel, QWidget

from app.core.passkey_detector import LIMITATION_NOTE
from app.i18n import tr
from app.services.app_state import AppState
from app.ui import theme
from app.ui.base import BasePage
from app.ui.widgets import Banner, Card, RowsModel, StatCard, make_table, status_color


def _fmt(v) -> str:
    if v is None or v == "":
        return "—"
    return str(v)


class PasskeysPage(BasePage):
    title = "Passkeys"
    subtitle = "Passkeys are listed separately from ordinary logins. They are never modified."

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
        self.c_total.set_value(len(rep.passkeys))
        self.c_items.set_value(len(rep.item_keys))
        self.c_incomplete.set_value(sum(1 for p in rep.passkeys if not p.complete))
        self.c_unknown.set_value(len(rep.unknown))

    def on_review_changed(self) -> None:
        pass  # passkeys are read-only; review changes don't affect this page
