"""Settings page."""

from __future__ import annotations

import copy

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QCheckBox,
    QDoubleSpinBox,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from app.core.categorizer import default_categories
from app.services.app_state import AppState
from app.services.settings_store import Settings
from app.ui import dialogs, theme
from app.ui.base import BasePage
from app.ui.widgets import Card, IconLabel, button, scroll_page
from app.version import APP_NAME, __version__


class SettingsPage(BasePage):
    title = "Settings"
    subtitle = "Analysis thresholds, export behaviour and privacy information."
    needs_vault = False

    def __init__(self, state: AppState, parent: QWidget | None = None) -> None:
        super().__init__(state, parent)
        self.b_save = self.header.add_action(button("Save Settings", "check", "Primary", on_click=self.save))
        inner = QWidget()
        col = QVBoxLayout(inner)
        col.setContentsMargins(0, 0, 8, 0)
        col.setSpacing(14)

        an = Card()
        t = QLabel("Analysis")
        t.setObjectName("SectionTitle")
        an.lay.addWidget(t)
        f = QFormLayout()
        f.setLabelAlignment(Qt.AlignmentFlag.AlignLeft)
        f.setHorizontalSpacing(24)
        f.setVerticalSpacing(10)
        self.conf = QDoubleSpinBox()
        self.conf.setRange(0.0, 1.0)
        self.conf.setSingleStep(0.05)
        self.conf.setDecimals(2)
        self.conf.setToolTip("Category matches below this value stay suggestions")
        self.sim = QDoubleSpinBox()
        self.sim.setRange(0.5, 1.0)
        self.sim.setSingleStep(0.01)
        self.sim.setDecimals(2)
        self.sim.setToolTip("Name similarity required for 'Similar name' duplicates")
        self.max_mb = QSpinBox()
        self.max_mb.setRange(1, 4096)
        self.max_mb.setSuffix(" MiB")
        for w in (self.conf, self.sim, self.max_mb):
            w.setMaximumWidth(180)
        f.addRow("Category confidence threshold", self.conf)
        f.addRow("Duplicate name similarity", self.sim)
        f.addRow("Maximum import size", self.max_mb)
        an.lay.addLayout(f)
        col.addWidget(an)

        ex = Card()
        t = QLabel("Export")
        t.setObjectName("SectionTitle")
        ex.lay.addWidget(t)
        self.cat_folders = QCheckBox("Apply approved category changes as Bitwarden folders")
        self.cat_folders.setToolTip("Bitwarden has no category field; folders are used instead.")
        self.prefix = QLineEdit()
        self.prefix.setPlaceholderText("Optional, e.g. 'Categories/' for nested folders")
        self.report = QCheckBox("Write a summary report next to the export (_report.md)")
        ex.lay.addWidget(self.cat_folders)
        pf = QFormLayout()
        pf.addRow("Category folder prefix", self.prefix)
        ex.lay.addLayout(pf)
        ex.lay.addWidget(self.report)
        col.addWidget(ex)

        cats = Card()
        t = QLabel("Categories")
        t.setObjectName("SectionTitle")
        cats.lay.addWidget(t)
        lbl = QLabel("Custom categories and rules are edited on the Categories page.")
        lbl.setObjectName("Muted")
        cats.lay.addWidget(lbl)
        row = QHBoxLayout()
        row.addWidget(button("Open Categories", "folder", on_click=lambda: state.navigate.emit("categories")))
        row.addWidget(button("Restore Default Categories", "refresh", on_click=self.restore_categories))
        row.addStretch(1)
        cats.lay.addLayout(row)
        col.addWidget(cats)

        sec = Card()
        t = QLabel("Privacy & Security")
        t.setObjectName("SectionTitle")
        sec.lay.addWidget(t)
        for ic, text in (
            ("wifi-off", "Fully offline: no network requests, telemetry, analytics or updates."),
            ("lock", "The imported file is opened read-only and is never overwritten."),
            (
                "shield",
                "Passwords, TOTP secrets, notes and passkey keys are never displayed, "
                "logged or copied to the clipboard.",
            ),
            ("check-circle", "Exports are written atomically and contain only approved changes."),
        ):
            r = QHBoxLayout()
            r.addWidget(IconLabel(ic, theme.SUCCESS, 18))
            lab = QLabel(text)
            lab.setWordWrap(True)
            r.addWidget(lab, 1)
            sec.lay.addLayout(r)
        self.paths = QLabel()
        self.paths.setObjectName("Muted")
        self.paths.setWordWrap(True)
        self.paths.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        sec.lay.addWidget(self.paths)
        col.addWidget(sec)

        about = Card()
        t = QLabel("About")
        t.setObjectName("SectionTitle")
        about.lay.addWidget(t)
        self.about = QLabel(
            f"{APP_NAME} v{__version__}\nLocal-first organizer for Bitwarden "
            "JSON exports. Not affiliated with Bitwarden, Inc."
        )
        self.about.setObjectName("Muted")
        about.lay.addWidget(self.about)
        rr = QHBoxLayout()
        rr.addWidget(button("Reset to Defaults", "undo", on_click=self.reset_defaults))
        rr.addStretch(1)
        about.lay.addLayout(rr)
        col.addWidget(about)
        col.addStretch(1)
        self.body.addWidget(scroll_page(inner), 1)
        state.settings_changed.connect(self.refresh)

    def refresh(self) -> None:
        s = self.state.settings
        self.conf.setValue(s.confidence_threshold)
        self.sim.setValue(s.similarity_threshold)
        self.max_mb.setValue(s.max_file_mb)
        self.cat_folders.setChecked(s.categories_as_folders)
        self.prefix.setText(s.category_folder_prefix)
        self.report.setChecked(s.write_report)
        self.paths.setText(f"Settings file: {self.state.store.path}")

    def on_review_changed(self) -> None:
        pass

    def collect(self) -> Settings:
        s = copy.deepcopy(self.state.settings)
        s.confidence_threshold = round(self.conf.value(), 2)
        s.similarity_threshold = round(self.sim.value(), 2)
        s.max_file_mb = self.max_mb.value()
        s.categories_as_folders = self.cat_folders.isChecked()
        s.category_folder_prefix = self.prefix.text()
        s.write_report = self.report.isChecked()
        return s

    def save(self) -> None:
        self.state.update_settings(self.collect())

    def restore_categories(self, confirmed: bool | None = None) -> None:
        if confirmed is None:
            confirmed = dialogs.confirm(
                self,
                "Restore categories",
                "Replace all categories and rules with the defaults? Custom categories will be removed.",
            )
        if confirmed:
            s = copy.deepcopy(self.state.settings)
            s.set_categories(default_categories())
            self.state.update_settings(s)

    def reset_defaults(self, confirmed: bool | None = None) -> None:
        if confirmed is None:
            confirmed = dialogs.confirm(
                self, "Reset settings", "Reset all settings, including categories, to defaults?"
            )
        if confirmed:
            self.state.update_settings(Settings())
