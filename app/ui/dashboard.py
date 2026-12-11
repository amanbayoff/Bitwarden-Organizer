"""Dashboard page - mirrors design/reference.png using real imported data only."""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from app.services.app_state import AppState
from app.ui import theme
from app.ui.base import BasePage
from app.ui.widgets import (
    Card,
    DonutChart,
    IconLabel,
    LegendRow,
    SectionHeader,
    ShieldLogo,
    StatCard,
    button,
    clear_layout,
    scroll_page,
    shadow,
)


class QuickAction(QPushButton):
    def __init__(self, icon_name: str, color: str, title: str, subtitle: str) -> None:
        super().__init__()
        self.setObjectName("QuickAction")
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setMinimumHeight(64)
        self.setAccessibleName(title)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(14, 8, 14, 8)
        lay.setSpacing(12)
        lay.addWidget(IconLabel(icon_name, color, 28))
        col = QVBoxLayout()
        col.setSpacing(0)
        t = QLabel(title)
        t.setStyleSheet("font-size: 14px; font-weight: 600; background: transparent;")
        s = QLabel(subtitle)
        s.setObjectName("Muted")
        s.setStyleSheet("font-size: 12px; background: transparent;")
        col.addWidget(t)
        col.addWidget(s)
        lay.addLayout(col, 1)
        for w in (t, s):
            w.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)


class ActivityRow(QWidget):
    def __init__(self, title: str, detail: str, when: str, color: str, last: bool) -> None:
        super().__init__()
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(14)
        rail = QVBoxLayout()
        rail.setSpacing(0)
        dot = QLabel()
        dot.setFixedSize(12, 12)
        dot.setStyleSheet(f"background: {color}; border-radius: 6px;")
        rail.addWidget(dot, 0, Qt.AlignmentFlag.AlignHCenter)
        line = QFrame()
        line.setFixedWidth(2)
        line.setStyleSheet(f"background: {theme.ACCENT if not last else 'transparent'};")
        rail.addWidget(line, 1, Qt.AlignmentFlag.AlignHCenter)
        lay.addLayout(rail)
        col = QVBoxLayout()
        col.setSpacing(1)
        t = QLabel(title)
        t.setStyleSheet("font-size: 14px;")
        col.addWidget(t)
        d = QLabel(f"{detail}  ·  {when}" if detail else when)
        d.setObjectName("Muted")
        d.setStyleSheet("font-size: 12px;")
        d.setWordWrap(True)
        col.addWidget(d)
        col.addSpacing(8)
        lay.addLayout(col, 1)


class DashboardPage(BasePage):
    title = "Dashboard"
    needs_vault = False
    request_import = Signal()
    request_export = Signal()

    def __init__(self, state: AppState, parent: QWidget | None = None) -> None:
        super().__init__(state, parent)
        self.header.hide()
        self.layout().setContentsMargins(0, 0, 0, 0)
        self.body.setContentsMargins(0, 0, 0, 0)
        inner = QWidget()
        root = QVBoxLayout(inner)
        root.setContentsMargins(28, 22, 28, 24)
        root.setSpacing(16)
        self.body.addWidget(scroll_page(inner))

        # ---------------- hero
        hero = QHBoxLayout()
        hero.setSpacing(18)
        hero.addWidget(ShieldLogo(68))
        col = QVBoxLayout()
        col.setSpacing(0)
        t = QLabel("Bitwarden Organizer")
        t.setObjectName("HeroTitle")
        s = QLabel("Organize. Clean. Stay Secure.")
        s.setObjectName("HeroSubtitle")
        col.addWidget(t)
        col.addWidget(s)
        hero.addLayout(col, 1)
        self.btn_import = button("Import JSON", "upload", "Outline")
        self.btn_import.setMinimumHeight(44)
        self.btn_export = button("Export Results", "download", "Primary")
        self.btn_export.setMinimumHeight(44)
        self.btn_import.clicked.connect(self.request_import)
        self.btn_export.clicked.connect(self.request_export)
        hero.addWidget(self.btn_import, 0, Qt.AlignmentFlag.AlignVCenter)
        hero.addWidget(self.btn_export, 0, Qt.AlignmentFlag.AlignVCenter)
        root.addLayout(hero)

        # ---------------- KPI grid
        grid = QGridLayout()
        grid.setHorizontalSpacing(14)
        grid.setVerticalSpacing(14)
        self.cards = {
            "total": StatCard("layers", "Total Items", theme.ACCENT, show_meter=False),
            "logins": StatCard("users", "Login Items", theme.BLUE),
            "notes": StatCard("note", "Secure Notes", theme.PURPLE),
            "cards": StatCard("card", "Cards", theme.SUCCESS),
            "identities": StatCard("fingerprint", "Identities", theme.TEAL),
            "passkeys": StatCard("key", "Passkeys", theme.ACCENT),
            "duplicates": StatCard("copy", "Duplicates", theme.WARNING),
            "uncategorized": StatCard("folder", "Uncategorized", theme.WARNING),
        }
        order = ["total", "logins", "notes", "cards", "identities"]
        for i, k in enumerate(order):
            grid.addWidget(self.cards[k], 0, i)
        for i, k in enumerate(["passkeys", "duplicates", "uncategorized"]):
            grid.addWidget(self.cards[k], 1, i)
        for c in self.cards.values():
            shadow(c, 18, 60)
        self.banner = QFrame()
        self.banner.setObjectName("BannerNeutral")
        bl = QHBoxLayout(self.banner)
        bl.setContentsMargins(20, 12, 20, 12)
        bl.setSpacing(16)
        self.banner_icon = IconLabel("upload", theme.ACCENT, 40)
        bl.addWidget(self.banner_icon)
        bcol = QVBoxLayout()
        bcol.setSpacing(2)
        self.banner_title = QLabel()
        self.banner_title.setStyleSheet("font-size: 15px; font-weight: 600; background: transparent;")
        self.banner_text = QLabel()
        self.banner_text.setWordWrap(True)
        self.banner_text.setStyleSheet("background: transparent;")
        bcol.addWidget(self.banner_title)
        bcol.addWidget(self.banner_text)
        bl.addLayout(bcol, 1)
        grid.addWidget(self.banner, 1, 3, 1, 2)
        for i in range(5):
            grid.setColumnStretch(i, 1)
        root.addLayout(grid)

        # ---------------- overview + activity
        mid = QHBoxLayout()
        mid.setSpacing(14)
        ov = Card()
        ov.setMinimumHeight(260)
        ov.lay.addWidget(SectionHeader("chart", "Processing Overview"))
        ovb = QHBoxLayout()
        ovb.setSpacing(28)
        self.donut = DonutChart()
        ovb.addWidget(self.donut, 0, Qt.AlignmentFlag.AlignVCenter)
        self.legend = QVBoxLayout()
        self.legend.setSpacing(2)
        legend_w = QWidget()
        legend_w.setLayout(self.legend)
        ovb.addWidget(legend_w, 1, Qt.AlignmentFlag.AlignVCenter)
        ov.lay.addLayout(ovb, 1)
        mid.addWidget(ov, 3)

        act = Card()
        hdr = SectionHeader("clock", "Recent Activity")
        self.view_all = button("View all", "arrow-right", "Link")
        self.view_all.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        self.view_all.clicked.connect(self._toggle_all)
        hdr.trailing.addWidget(self.view_all)
        act.lay.addWidget(hdr)
        self.activity_box = QVBoxLayout()
        self.activity_box.setSpacing(0)
        act.lay.addLayout(self.activity_box)
        act.lay.addStretch(1)
        mid.addWidget(act, 2)
        root.addLayout(mid)

        # ---------------- quick actions
        qa = Card()
        qa.lay.addWidget(SectionHeader("zap", "Quick Actions", theme.WARNING))
        qrow = QGridLayout()
        qrow.setHorizontalSpacing(12)
        qrow.setVerticalSpacing(12)
        self.quick = {
            "categories": QuickAction("folder", theme.BLUE, "View Categories", "Organize by category"),
            "duplicates": QuickAction("copy", theme.PURPLE, "Check Duplicates", "Find duplicate entries"),
            "passkeys": QuickAction("key", theme.PURPLE, "Manage Passkeys", "View passkeys"),
            "review": QuickAction("pencil", theme.SUCCESS, "Review Changes", "Approve suggestions"),
            "settings": QuickAction("settings", theme.ACCENT, "Open Settings", "Customize options"),
        }
        for i, (key, w) in enumerate(self.quick.items()):
            w.clicked.connect(lambda _=False, k=key: self.state.navigate.emit(k))
            qrow.addWidget(w, 0, i)
            qrow.setColumnStretch(i, 1)
        qa.lay.addLayout(qrow)
        root.addWidget(qa)

        # ---------------- local security status
        sec = Card()
        sec.lay.addWidget(SectionHeader("shield-check", "Local Security Status", theme.SUCCESS))
        srow = QGridLayout()
        srow.setHorizontalSpacing(24)
        srow.setVerticalSpacing(12)
        checks = [
            ("wifi-off", "Offline processing", "No network calls, telemetry or analytics"),
            ("lock", "Read-only source", "The original export file is never modified"),
            ("shield", "No secret logging", "Passwords, TOTP and keys are never logged"),
            ("check-circle", "Approval required", "Only approved changes are exported"),
        ]
        for i, (ic, t1, t2) in enumerate(checks):
            cell = QHBoxLayout()
            cell.setSpacing(12)
            cell.addWidget(IconLabel(ic, theme.SUCCESS, 22), 0, Qt.AlignmentFlag.AlignTop)
            c2 = QVBoxLayout()
            c2.setSpacing(0)
            a = QLabel(t1)
            a.setStyleSheet("font-weight: 600;")
            b = QLabel(t2)
            b.setObjectName("Muted")
            b.setWordWrap(True)
            c2.addWidget(a)
            c2.addWidget(b)
            cell.addLayout(c2, 1)
            srow.addLayout(cell, i // 2, i % 2)
        sec.lay.addLayout(srow)
        self.sec_source = QLabel()
        self.sec_source.setObjectName("Muted")
        self.sec_source.setWordWrap(True)
        sec.lay.addWidget(self.sec_source)
        root.addWidget(sec)
        root.addStretch(1)

        self.show_all_activity = False
        state.activity_changed.connect(self._render_activity)
        self._render_activity()

    # ------------------------------------------------------------------
    def _toggle_all(self) -> None:
        self.show_all_activity = not self.show_all_activity
        self.view_all.setText("Show less" if self.show_all_activity else "View all")
        self._render_activity()

    def _render_activity(self) -> None:
        clear_layout(self.activity_box)
        acts = self.state.activities
        if not acts:
            lbl = QLabel("No activity yet. Import a Bitwarden JSON export to begin.")
            lbl.setObjectName("Muted")
            lbl.setWordWrap(True)
            self.activity_box.addWidget(lbl)
            return
        shown = acts if self.show_all_activity else acts[:4]
        colors = {
            "success": theme.ACCENT,
            "info": theme.ACCENT,
            "warning": theme.WARNING,
            "error": theme.ERROR,
        }
        for i, a in enumerate(shown):
            self.activity_box.addWidget(
                ActivityRow(
                    a.title,
                    a.detail,
                    _ago(a.when),
                    colors.get(a.kind, theme.ACCENT),
                    last=i == len(shown) - 1,
                )
            )

    def refresh(self) -> None:
        s = self.state.stats()
        c = self.cards
        c["total"].set_value(s.total)
        c["logins"].set_value(s.logins, s.pct(s.logins))
        c["notes"].set_value(s.notes, s.pct(s.notes))
        c["cards"].set_value(s.cards, s.pct(s.cards))
        c["identities"].set_value(s.identities, s.pct(s.identities))
        c["passkeys"].set_value(s.passkeys, s.pct(s.passkey_items))
        c["duplicates"].set_value(s.duplicate_items, s.pct(s.duplicate_items))
        c["uncategorized"].set_value(s.uncategorized, s.pct(s.uncategorized))
        c["passkeys"].setToolTip(f"{s.passkeys} passkeys in {s.passkey_items} items")
        c["duplicates"].setToolTip(f"{s.duplicate_items} items in {s.duplicate_groups} groups")

        pending = self.state.review.pending_count()
        approved = len(self.state.review.approved())
        if not self.state.has_vault:
            self._banner(
                "BannerNeutral",
                "upload",
                theme.ACCENT,
                "Import a vault to begin",
                "Load an unencrypted Bitwarden JSON export. Nothing leaves this device.",
            )
        elif pending:
            self._banner(
                "BannerNeutral",
                "review",
                theme.ACCENT,
                f"{pending} change{'s' if pending != 1 else ''} awaiting review",
                "Approve or reject proposed changes before exporting.",
            )
        else:
            done = (
                f"{approved} approved change{'s' if approved != 1 else ''} ready to export."
                if approved
                else "Review the suggested changes and export your organized vault."
            )
            self._banner("Banner", "check-circle", theme.SUCCESS, "Ready to organize!", done)
        self.btn_export.setEnabled(self.state.has_vault)

        # donut by item type (+ passkeys share of logins shown in legend)
        segs = [
            ("Login", s.logins, theme.BLUE),
            ("Secure Notes", s.notes, theme.PURPLE),
            ("Cards", s.cards, theme.SUCCESS),
            ("Identities", s.identities, theme.TEAL),
            ("Others", s.other_types, "#D9A066"),
        ]
        self.donut.set_data(segs, f"{s.total:,}")
        clear_layout(self.legend)
        for name, n, color in segs[:4] + [("Passkeys", s.passkey_items, "#9B7BFF"), segs[4]]:
            self.legend.addWidget(LegendRow(name, f"{s.pct(n):.1f}%", color))
        src = self.state.vault.source_path if self.state.vault else None
        self.sec_source.setText(f"Source file opened read-only: {src}" if src else "No source file opened.")

    def _banner(self, obj: str, icon_name: str, color: str, title: str, text: str) -> None:
        self.banner.setObjectName(obj)
        self.banner.style().unpolish(self.banner)
        self.banner.style().polish(self.banner)
        from app.ui import icons

        self.banner_icon.setPixmap(icons.pixmap(icon_name, color, 40))
        self.banner_title.setText(title)
        self.banner_title.setStyleSheet(
            f"font-size: 15px; font-weight: 600; color: {color}; background: transparent;"
        )
        self.banner_text.setText(text)


def _ago(when) -> str:
    from datetime import datetime

    secs = int((datetime.now() - when).total_seconds())
    if secs < 60:
        return "just now"
    if secs < 3600:
        return f"{secs // 60} min ago"
    if secs < 86400:
        return f"{secs // 3600} h ago"
    return when.strftime("%Y-%m-%d %H:%M")
