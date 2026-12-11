"""Graphite Dark theme: palette constants and the application stylesheet."""

from __future__ import annotations

import sys

BG = "#17191D"
SIDEBAR = "#1C1F24"
CARD = "#22252B"
PANEL = "#292D34"
BORDER = "#343942"
TEXT = "#F0EEE8"
TEXT_2 = "#9299A3"
ACCENT = "#FF914D"
ACCENT_HOVER = "#FFA266"
ACCENT_PRESSED = "#E87D3A"
SUCCESS = "#48C78E"
WARNING = "#F5B942"
ERROR = "#E45D5D"
BLUE = "#4F8CFF"
PURPLE = "#B47CFF"
TEAL = "#3FC1C9"

_FONT_CANDIDATES = ["Segoe UI Variable Text", "Segoe UI", "Inter", "Noto Sans", "DejaVu Sans"]


def font_family() -> str:
    """Pick the best available UI font (Segoe UI on Windows)."""
    from PySide6.QtGui import QFontDatabase

    families = set(QFontDatabase.families())
    for fam in _FONT_CANDIDATES:
        if fam in families:
            return fam
    return "Segoe UI" if sys.platform == "win32" else ""


TYPE_COLORS = {
    "Login": BLUE,
    "Secure Note": PURPLE,
    "Card": SUCCESS,
    "Identity": TEAL,
    "SSH Key": WARNING,
    "Unknown": TEXT_2,
}


def stylesheet() -> str:
    return f"""
* {{
    color: {TEXT};
    outline: none;
}}
QMainWindow, QWidget#Root, QStackedWidget, QScrollArea, QWidget#PageBody {{
    background: {BG};
}}
QWidget {{ font-size: 13px; }}
QToolTip {{
    background: {PANEL}; color: {TEXT}; border: 1px solid {BORDER};
    padding: 6px 8px; border-radius: 6px;
}}

/* ---------- sidebar ---------- */
QFrame#Sidebar {{ background: {SIDEBAR}; border-right: 1px solid {BORDER}; }}
QLabel#BrandTitle {{ font-size: 15px; font-weight: 600; }}
QPushButton#NavButton {{
    text-align: left; padding: 10px 14px 10px 16px; border: none;
    border-radius: 10px; background: transparent; color: {TEXT};
    font-size: 14px;
}}
QPushButton#NavButton:hover {{ background: {CARD}; }}
QPushButton#NavButton:checked {{
    background: rgba(255,145,77,0.13); color: {ACCENT}; font-weight: 600;
}}
QLabel#NavBadge {{
    background: {ACCENT}; color: #1B1D21; border-radius: 10px;
    font-size: 11px; font-weight: 700; padding: 0 6px;
}}
QFrame#PrivacyCard {{
    background: {CARD}; border: 1px solid {BORDER}; border-radius: 12px;
}}
QLabel#VersionLabel {{ color: {TEXT_2}; font-size: 12px; }}

/* ---------- typography ---------- */
QLabel#PageTitle {{ font-size: 24px; font-weight: 600; }}
QLabel#HeroTitle {{ font-size: 30px; font-weight: 600; }}
QLabel#HeroSubtitle {{ font-size: 16px; color: {TEXT_2}; }}
QLabel#PageSubtitle {{ font-size: 13px; color: {TEXT_2}; }}
QLabel#SectionTitle {{ font-size: 16px; font-weight: 600; }}
QLabel#Muted {{ color: {TEXT_2}; }}
QLabel#StatValue {{ font-size: 26px; font-weight: 600; }}
QLabel#StatLabel {{ color: {TEXT}; font-size: 14px; }}
QLabel#StatPct {{ color: {TEXT_2}; font-size: 12px; }}

/* ---------- cards ---------- */
QFrame#Card {{
    background: {CARD}; border: 1px solid {BORDER}; border-radius: 14px;
}}
QFrame#Panel {{
    background: {PANEL}; border: 1px solid {BORDER}; border-radius: 10px;
}}
QFrame#Banner {{
    background: rgba(72,199,142,0.12); border: 1px solid rgba(72,199,142,0.35);
    border-radius: 14px;
}}
QFrame#BannerNeutral {{
    background: rgba(255,145,77,0.10); border: 1px solid rgba(255,145,77,0.35);
    border-radius: 14px;
}}
QFrame#InfoBanner {{
    background: rgba(79,140,255,0.10); border: 1px solid rgba(79,140,255,0.35);
    border-radius: 10px;
}}
QPushButton#QuickAction {{
    background: {PANEL}; border: 1px solid {BORDER}; border-radius: 12px;
    text-align: left; padding: 10px 14px;
}}
QPushButton#QuickAction:hover {{ border-color: {ACCENT}; }}

/* ---------- buttons ---------- */
QPushButton {{
    background: {PANEL}; border: 1px solid {BORDER}; border-radius: 9px;
    padding: 8px 16px; font-size: 13px;
}}
QPushButton:hover {{ border-color: #4A505B; background: #2F343C; }}
QPushButton:pressed {{ background: {CARD}; }}
QPushButton:disabled {{ color: #5C626C; border-color: {BORDER}; background: {CARD}; }}
QPushButton#Primary {{
    background: {ACCENT}; color: #1B1D21; border: 1px solid {ACCENT}; font-weight: 600;
}}
QPushButton#Primary:hover {{ background: {ACCENT_HOVER}; }}
QPushButton#Primary:pressed {{ background: {ACCENT_PRESSED}; }}
QPushButton#Primary:disabled {{ background: #5A4335; color: #9C8C82; border-color: #5A4335; }}
QPushButton#Outline {{ background: transparent; border: 1px solid #4A505B; }}
QPushButton#Outline:hover {{ border-color: {ACCENT}; }}
QPushButton#Success {{ background: rgba(72,199,142,0.16); border: 1px solid rgba(72,199,142,0.5);
    color: {SUCCESS}; font-weight: 600; }}
QPushButton#Danger {{ background: rgba(228,93,93,0.14); border: 1px solid rgba(228,93,93,0.5);
    color: {ERROR}; font-weight: 600; }}
QPushButton#Link {{ background: transparent; border: none; color: {TEXT_2}; padding: 4px; }}
QPushButton#Link:hover {{ color: {ACCENT}; }}

/* ---------- inputs ---------- */
QLineEdit, QComboBox, QSpinBox, QDoubleSpinBox, QPlainTextEdit, QTextEdit {{
    background: {PANEL}; border: 1px solid {BORDER}; border-radius: 9px;
    padding: 7px 10px; selection-background-color: {ACCENT}; selection-color: #1B1D21;
}}
QLineEdit:focus, QComboBox:focus, QSpinBox:focus, QDoubleSpinBox:focus,
QPlainTextEdit:focus, QTextEdit:focus {{ border-color: {ACCENT}; }}
QComboBox::drop-down {{ border: none; width: 24px; }}
QComboBox QAbstractItemView {{
    background: {PANEL}; border: 1px solid {BORDER}; selection-background-color: #3A3F48;
    padding: 4px;
}}
QCheckBox {{ spacing: 8px; }}
QCheckBox::indicator {{
    width: 16px; height: 16px; border-radius: 4px; border: 1px solid #4A505B;
    background: {PANEL};
}}
QCheckBox::indicator:checked {{ background: {ACCENT}; border-color: {ACCENT}; }}

/* ---------- tables / trees / lists ---------- */
QTableView, QTreeView, QListView, QListWidget, QTreeWidget, QTableWidget {{
    background: {CARD}; alternate-background-color: #25292F; border: 1px solid {BORDER};
    border-radius: 12px; gridline-color: transparent;
    selection-background-color: rgba(255,145,77,0.18); selection-color: {TEXT};
}}
QTableView::item, QTreeView::item {{ padding: 6px 8px; border: none; }}
QListWidget::item {{ padding: 8px 10px; border-radius: 8px; margin: 1px 4px; }}
QListWidget::item:selected {{ background: rgba(255,145,77,0.16); color: {ACCENT}; }}
QListWidget::item:hover {{ background: {PANEL}; }}
QTableView::indicator, QTreeView::indicator {{
    width: 16px; height: 16px; border-radius: 4px; border: 1px solid #5A616C;
    background: {PANEL};
}}
QTableView::indicator:checked, QTreeView::indicator:checked {{
    background: {ACCENT}; border-color: {ACCENT};
}}
QHeaderView {{ background: transparent; }}
QHeaderView::section {{
    background: {PANEL}; color: {TEXT_2}; border: none; border-bottom: 1px solid {BORDER};
    padding: 8px 8px; font-weight: 600; font-size: 12px;
}}
QHeaderView::section:first {{ border-top-left-radius: 12px; }}
QHeaderView::section:last {{ border-top-right-radius: 12px; }}
QTableCornerButton::section {{ background: {PANEL}; border: none; }}

/* ---------- scrollbars ---------- */
QScrollBar:vertical {{ background: transparent; width: 10px; margin: 2px; }}
QScrollBar::handle:vertical {{ background: #3A3F48; border-radius: 4px; min-height: 28px; }}
QScrollBar::handle:vertical:hover {{ background: #4A505B; }}
QScrollBar:horizontal {{ background: transparent; height: 10px; margin: 2px; }}
QScrollBar::handle:horizontal {{ background: #3A3F48; border-radius: 4px; min-width: 28px; }}
QScrollBar::add-line, QScrollBar::sub-line {{ width: 0; height: 0; }}
QScrollBar::add-page, QScrollBar::sub-page {{ background: transparent; }}

/* ---------- misc ---------- */
QProgressBar {{
    background: {PANEL}; border: none; border-radius: 3px; height: 6px; text-align: center;
    color: transparent;
}}
QProgressBar::chunk {{ background: {ACCENT}; border-radius: 3px; }}
QSplitter::handle {{ background: transparent; }}
QDialog {{ background: {CARD}; }}
QMessageBox {{ background: {CARD}; }}
QMenu {{ background: {PANEL}; border: 1px solid {BORDER}; padding: 4px; border-radius: 8px; }}
QMenu::item {{ padding: 6px 18px; border-radius: 6px; }}
QMenu::item:selected {{ background: #3A3F48; }}
QStatusBar {{ background: {SIDEBAR}; color: {TEXT_2}; border-top: 1px solid {BORDER}; }}
QSlider::groove:horizontal {{ height: 4px; background: {PANEL}; border-radius: 2px; }}
QSlider::handle:horizontal {{ background: {ACCENT}; width: 14px; margin: -6px 0;
    border-radius: 7px; }}
QSlider::sub-page:horizontal {{ background: {ACCENT}; border-radius: 2px; }}
"""


def apply_theme(app) -> None:
    """Apply the Graphite Dark look to a QApplication."""
    from PySide6.QtGui import QFont

    app.setStyle("Fusion")
    font = QFont(font_family() or app.font().family())
    font.setPointSizeF(10)
    app.setFont(font)
    app.setStyleSheet(stylesheet())
