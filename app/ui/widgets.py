"""Reusable themed widgets: cards, stat tiles, donut chart, headers, table model."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from PySide6.QtCore import (
    QAbstractTableModel,
    QModelIndex,
    QPersistentModelIndex,
    QRectF,
    QSize,
    QSortFilterProxyModel,
    Qt,
    Signal,
)
from PySide6.QtGui import QBrush, QColor, QFont, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import (
    QAbstractItemView,
    QFrame,
    QGraphicsDropShadowEffect,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QTableView,
    QVBoxLayout,
    QWidget,
)

from app.i18n import tr
from app.ui import icons, theme


def shadow(widget: QWidget, blur: int = 24, alpha: int = 90) -> None:
    eff = QGraphicsDropShadowEffect(widget)
    eff.setBlurRadius(blur)
    eff.setOffset(0, 4)
    eff.setColor(QColor(0, 0, 0, alpha))
    widget.setGraphicsEffect(eff)


class Card(QFrame):
    def __init__(
        self,
        parent: QWidget | None = None,
        name: str = "Card",
        margins: tuple[int, int, int, int] = (18, 16, 18, 16),
        spacing: int = 10,
    ) -> None:
        super().__init__(parent)
        self.setObjectName(name)
        self.lay = QVBoxLayout(self)
        self.lay.setContentsMargins(*margins)
        self.lay.setSpacing(spacing)


class IconLabel(QLabel):
    def __init__(self, name: str, color: str, size: int = 20, parent: QWidget | None = None):
        super().__init__(parent)
        self.setPixmap(icons.pixmap(name, color, size))
        self.setFixedSize(size, size)
        self.setStyleSheet("background: transparent;")


class SectionHeader(QWidget):
    def __init__(
        self, icon_name: str, title: str, color: str = theme.TEXT, parent: QWidget | None = None
    ) -> None:
        super().__init__(parent)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(10)
        lay.addWidget(IconLabel(icon_name, color, 20))
        t = QLabel(title)
        t.setObjectName("SectionTitle")
        lay.addWidget(t)
        lay.addStretch(1)
        self.trailing = lay


class StatCard(Card):
    """Dashboard KPI tile: icon, label, value, percent and a thin meter."""

    def __init__(
        self, icon_name: str, label: str, color: str, show_meter: bool = True, parent: QWidget | None = None
    ) -> None:
        super().__init__(parent, margins=(18, 16, 18, 14), spacing=6)
        self.setMinimumHeight(112)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        top = QHBoxLayout()
        top.setSpacing(12)
        top.addWidget(IconLabel(icon_name, color, 26), 0, Qt.AlignmentFlag.AlignTop)
        col = QVBoxLayout()
        col.setSpacing(2)
        self.label = QLabel(label)
        self.label.setObjectName("StatLabel")
        self.label.setWordWrap(True)  # long translated labels wrap instead of widening the row
        self.value = QLabel("0")
        self.value.setObjectName("StatValue")
        self.value.setAccessibleName(f"{label} value")
        col.addWidget(self.label)
        row = QHBoxLayout()
        row.addWidget(self.value)
        row.addStretch(1)
        self.pct = QLabel("")
        self.pct.setObjectName("StatPct")
        row.addWidget(self.pct, 0, Qt.AlignmentFlag.AlignBottom)
        col.addLayout(row)
        top.addLayout(col, 1)
        self.lay.addLayout(top)
        self.meter = QProgressBar()
        self.meter.setRange(0, 1000)
        self.meter.setFixedHeight(5)
        self.meter.setTextVisible(False)
        self.meter.setStyleSheet(
            f"QProgressBar {{ background: {theme.PANEL}; border-radius: 2px; }}"
            f"QProgressBar::chunk {{ background: {color}; border-radius: 2px; }}"
        )
        self.meter.setVisible(show_meter)
        self.lay.addWidget(self.meter)

    def set_value(self, value: int, pct: float | None = None) -> None:
        self.value.setText(f"{value:,}")
        if pct is None:
            self.pct.setText("")
            self.meter.setValue(0)
        else:
            self.pct.setText(f"{pct:.1f}%")
            self.meter.setValue(round(pct * 10))


class DonutChart(QWidget):
    """Category/type distribution donut with a centre total."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.segments: list[tuple[str, float, str]] = []
        self.center_value = "0"
        self.center_label = ""
        self.setMinimumSize(180, 180)
        self.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        self.setFixedSize(190, 190)

    def set_data(
        self, segments: list[tuple[str, float, str]], center_value: str, center_label: str = ""
    ) -> None:
        self.segments = [s for s in segments if s[1] > 0]
        self.center_value, self.center_label = center_value, center_label
        self.update()

    def paintEvent(self, _event) -> None:  # noqa: N802 - Qt API
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        side = min(self.width(), self.height()) - 16
        rect = QRectF((self.width() - side) / 2, (self.height() - side) / 2, side, side)
        width = side * 0.13
        inner = rect.adjusted(width / 2, width / 2, -width / 2, -width / 2)
        total = sum(v for _, v, _ in self.segments)
        pen = QPen(QColor(theme.PANEL), width)
        pen.setCapStyle(Qt.PenCapStyle.FlatCap)
        p.setPen(pen)
        p.drawArc(inner, 0, 360 * 16)
        if total > 0:
            start = 90 * 16
            gap = 2 * 16 if len(self.segments) > 1 else 0
            for _, value, color in self.segments:
                span = round(-360 * 16 * value / total)
                pen.setColor(QColor(color))
                p.setPen(pen)
                draw_span = span + gap if abs(span) > gap * 2 else span
                p.drawArc(inner, start, draw_span)
                start += span
        p.setPen(QColor(theme.TEXT))
        f = QFont(self.font())
        f.setPointSizeF(20)
        f.setWeight(QFont.Weight.DemiBold)
        p.setFont(f)
        p.drawText(
            QRectF(rect.x(), rect.center().y() - 26, rect.width(), 32),
            Qt.AlignmentFlag.AlignCenter,
            self.center_value,
        )
        f2 = QFont(self.font())
        f2.setPointSizeF(9.5)
        p.setFont(f2)
        p.setPen(QColor(theme.TEXT_2))
        p.drawText(
            QRectF(rect.x(), rect.center().y() + 6, rect.width(), 20),
            Qt.AlignmentFlag.AlignCenter,
            self.center_label,
        )
        p.end()


class LegendRow(QWidget):
    def __init__(self, label: str, value: str, color: str, parent: QWidget | None = None):
        super().__init__(parent)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 2, 0, 2)
        dot = QLabel()
        dot.setFixedSize(10, 10)
        dot.setStyleSheet(f"background: {color}; border-radius: 5px;")
        lay.addWidget(dot)
        lay.addSpacing(8)
        lay.addWidget(QLabel(label), 1)
        v = QLabel(value)
        v.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        lay.addWidget(v)


class ShieldLogo(QWidget):
    """Painted orange shield brand mark (no bitmap needed)."""

    def __init__(self, size: int = 64, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setFixedSize(size, size)

    def sizeHint(self) -> QSize:  # noqa: N802
        return self.size()

    def paintEvent(self, _e) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        paint_shield(p, QRectF(0, 0, self.width(), self.height()))
        p.end()


def shield_path(r: QRectF) -> QPainterPath:
    w, h = r.width(), r.height()
    x, y = r.x(), r.y()
    path = QPainterPath()
    path.moveTo(x + w * 0.5, y + h * 0.04)
    path.lineTo(x + w * 0.88, y + h * 0.18)
    path.cubicTo(x + w * 0.88, y + h * 0.55, x + w * 0.80, y + h * 0.80, x + w * 0.5, y + h * 0.96)
    path.cubicTo(x + w * 0.20, y + h * 0.80, x + w * 0.12, y + h * 0.55, x + w * 0.12, y + h * 0.18)
    path.closeSubpath()
    return path


def paint_shield(p: QPainter, r: QRectF) -> None:
    outer = shield_path(r)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QBrush(QColor(theme.ACCENT)))
    p.drawPath(outer)
    inset = r.width() * 0.12
    inner = shield_path(r.adjusted(inset, inset * 1.05, -inset, -inset * 0.9))
    p.setBrush(QBrush(QColor("#1C1F24")))
    p.drawPath(inner)
    inset2 = r.width() * 0.2
    core = shield_path(r.adjusted(inset2, inset2 * 1.1, -inset2, -inset2))
    p.setBrush(QBrush(QColor(theme.ACCENT)))
    p.drawPath(core)
    # highlight half
    half = QPainterPath()
    cr = core.boundingRect()
    half.addRect(QRectF(cr.center().x(), cr.top(), cr.width() / 2, cr.height()))
    p.setBrush(QBrush(QColor(255, 255, 255, 38)))
    p.drawPath(core.intersected(half))


class PageHeader(QWidget):
    def __init__(self, title: str, subtitle: str = "", parent: QWidget | None = None) -> None:
        super().__init__(parent)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        col = QVBoxLayout()
        col.setSpacing(2)
        self.title = QLabel(title)
        self.title.setObjectName("PageTitle")
        col.addWidget(self.title)
        if subtitle:
            st = QLabel(subtitle)
            st.setObjectName("PageSubtitle")
            st.setWordWrap(True)
            col.addWidget(st)
        lay.addLayout(col, 1)
        self.actions = QHBoxLayout()
        self.actions.setSpacing(10)
        lay.addLayout(self.actions)

    def add_action(self, btn: QPushButton) -> QPushButton:
        self.actions.addWidget(btn)
        return btn


def button(
    text: str,
    icon_name: str | None = None,
    kind: str = "",
    tooltip: str = "",
    on_click: Callable[[], Any] | None = None,
) -> QPushButton:
    b = QPushButton(text)
    if kind:
        b.setObjectName(kind)
    if icon_name:
        color = (
            "#1B1D21"
            if kind == "Primary"
            else {"Success": theme.SUCCESS, "Danger": theme.ERROR}.get(kind, theme.TEXT)
        )
        b.setIcon(icons.icon(icon_name, color, 18))
        b.setIconSize(QSize(18, 18))
    if tooltip:
        b.setToolTip(tooltip)
    b.setCursor(Qt.CursorShape.PointingHandCursor)
    if on_click:
        # clicked(bool) must not be forwarded: handlers such as mark_checked(confirmed=None)
        # would receive checked=False and silently do nothing.
        b.clicked.connect(lambda _checked=False, f=on_click: f())
    return b


class Banner(QFrame):
    def __init__(
        self,
        icon_name: str,
        text: str,
        kind: str = "InfoBanner",
        color: str = theme.BLUE,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setObjectName(kind)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(14, 10, 14, 10)
        lay.setSpacing(12)
        lay.addWidget(IconLabel(icon_name, color, 20), 0, Qt.AlignmentFlag.AlignTop)
        self.label = QLabel(text)
        self.label.setWordWrap(True)
        self.label.setStyleSheet("background: transparent;")
        lay.addWidget(self.label, 1)


class EmptyState(QWidget):
    action_clicked = Signal()

    def __init__(
        self, title: str, text: str, action: str | None = None, parent: QWidget | None = None
    ) -> None:
        super().__init__(parent)
        lay = QVBoxLayout(self)
        lay.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lay.setSpacing(10)
        ic = IconLabel("shield-check", theme.ACCENT, 48)
        lay.addWidget(ic, 0, Qt.AlignmentFlag.AlignHCenter)
        t = QLabel(title)
        t.setObjectName("SectionTitle")
        t.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lay.addWidget(t)
        s = QLabel(text)
        s.setObjectName("Muted")
        s.setAlignment(Qt.AlignmentFlag.AlignCenter)
        s.setWordWrap(True)
        lay.addWidget(s)
        if action is None:
            action = tr("Import JSON")
        if action:
            b = button(action, "upload", "Primary")
            b.clicked.connect(self.action_clicked)
            lay.addWidget(b, 0, Qt.AlignmentFlag.AlignHCenter)


def clear_layout(layout) -> None:
    """Remove and delete every widget in a layout immediately (no stale painting)."""
    while layout.count():
        item = layout.takeAt(0)
        w = item.widget()
        if w is not None:
            w.hide()
            w.setParent(None)
            w.deleteLater()
        elif item.layout() is not None:
            clear_layout(item.layout())


def scroll_page(body: QWidget) -> QScrollArea:
    sa = QScrollArea()
    sa.setWidgetResizable(True)
    sa.setFrameShape(QFrame.Shape.NoFrame)
    sa.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
    body.setObjectName("PageBody")
    sa.setWidget(body)
    return sa


# --------------------------------------------------------------------------
# Generic table model
# --------------------------------------------------------------------------
SORT_ROLE = Qt.ItemDataRole.UserRole + 1
KEY_ROLE = Qt.ItemDataRole.UserRole + 2


class RowsModel(QAbstractTableModel):
    """Simple table model over a list of row dicts.

    ``columns`` is a list of (key, header). Row dicts may contain
    ``_key`` (identifier), ``_color:<col>`` (foreground) and ``_sort:<col>``.
    If ``checkable`` is set, column 0 shows a check box bound to ``_checked``.
    """

    checked_changed = Signal()

    def __init__(
        self,
        columns: list[tuple[str, str]],
        checkable: bool = False,
        editable: set[str] | None = None,
        parent=None,
    ) -> None:
        super().__init__(parent)
        self.columns = columns
        self.rows: list[dict[str, Any]] = []
        self.checkable = checkable
        self.editable = editable or set()
        self.on_edit: Callable[[dict[str, Any], str, str], bool] | None = None

    def set_rows(self, rows: list[dict[str, Any]]) -> None:
        self.beginResetModel()
        self.rows = rows
        self.endResetModel()

    def rowCount(self, parent: QModelIndex | QPersistentModelIndex = QModelIndex()) -> int:  # noqa: B008,N802
        return 0 if parent.isValid() else len(self.rows)

    def columnCount(self, parent: QModelIndex | QPersistentModelIndex = QModelIndex()) -> int:  # noqa: B008,N802
        return 0 if parent.isValid() else len(self.columns)

    def headerData(self, section, orientation, role=Qt.ItemDataRole.DisplayRole):  # noqa: N802
        if orientation == Qt.Orientation.Horizontal and role == Qt.ItemDataRole.DisplayRole:
            return tr(self.columns[section][1])
        return None

    def flags(self, index):
        f = Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable
        if self.checkable and index.column() == 0:
            f |= Qt.ItemFlag.ItemIsUserCheckable
        if self.columns[index.column()][0] in self.editable:
            f |= Qt.ItemFlag.ItemIsEditable
        return f

    def data(self, index, role=Qt.ItemDataRole.DisplayRole):
        if not index.isValid():
            return None
        row = self.rows[index.row()]
        key = self.columns[index.column()][0]
        if role in (Qt.ItemDataRole.DisplayRole, Qt.ItemDataRole.EditRole):
            v = row.get(key, "")
            return "" if v is None else str(v)
        if role == SORT_ROLE:
            v = row.get("_sort:" + key, row.get(key, ""))
            return v.lower() if isinstance(v, str) else v
        if role == KEY_ROLE:
            return row.get("_key")
        if role == Qt.ItemDataRole.ForegroundRole:
            c = row.get("_color:" + key)
            return QColor(c) if c else None
        if role == Qt.ItemDataRole.ToolTipRole:
            return row.get("_tip:" + key) or None
        if role == Qt.ItemDataRole.CheckStateRole and self.checkable and index.column() == 0:
            return Qt.CheckState.Checked if row.get("_checked") else Qt.CheckState.Unchecked
        return None

    def setData(self, index, value, role=Qt.ItemDataRole.EditRole):  # noqa: N802
        if not index.isValid():
            return False
        row = self.rows[index.row()]
        if role == Qt.ItemDataRole.CheckStateRole and self.checkable and index.column() == 0:
            row["_checked"] = Qt.CheckState(value) == Qt.CheckState.Checked
            self.dataChanged.emit(index, index, [role])
            self.checked_changed.emit()
            return True
        if role == Qt.ItemDataRole.EditRole:
            key = self.columns[index.column()][0]
            text = str(value).strip()
            if self.on_edit is not None and not self.on_edit(row, key, text):
                return False
            row[key] = text
            self.dataChanged.emit(index, index, [role])
            return True
        return False

    def set_all_checked(self, checked: bool) -> None:
        for r in self.rows:
            r["_checked"] = checked
        if self.rows:
            self.dataChanged.emit(self.index(0, 0), self.index(len(self.rows) - 1, 0))
        self.checked_changed.emit()

    def checked_rows(self) -> list[dict[str, Any]]:
        return [r for r in self.rows if r.get("_checked")]


class FilterProxy(QSortFilterProxyModel):
    """Text search across columns plus exact-match column filters."""

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.text = ""
        self.filters: dict[str, str] = {}
        self.setSortRole(SORT_ROLE)
        self.setSortCaseSensitivity(Qt.CaseSensitivity.CaseInsensitive)

    def _update(self, apply: Callable[[], None]) -> None:
        # Qt >= 6.9 deprecates invalidateFilter() in favour of begin/endFilterChange().
        if hasattr(self, "beginFilterChange"):
            self.beginFilterChange()
            apply()
            self.endFilterChange()
        else:  # pragma: no cover - older Qt
            apply()
            self.invalidateFilter()

    def set_text(self, text: str) -> None:
        def apply() -> None:
            self.text = text.strip().lower()

        self._update(apply)

    def set_filter(self, key: str, value: str | None) -> None:
        def apply() -> None:
            if value:
                self.filters[key] = value
            else:
                self.filters.pop(key, None)

        self._update(apply)

    def filterAcceptsRow(self, source_row, source_parent):  # noqa: N802
        model: RowsModel = self.sourceModel()  # type: ignore[assignment]
        row = model.rows[source_row]
        for k, v in self.filters.items():
            if str(row.get("_filter:" + k, row.get(k, ""))) != v:
                return False
        if not self.text:
            return True
        hay = " ".join(str(row.get(k, "")) for k, _ in model.columns).lower()
        return self.text in hay


def make_table(model: RowsModel, proxy: FilterProxy | None = None, stretch_col: int = 0) -> QTableView:
    view = QTableView()
    view.setModel(proxy or model)
    view.setSortingEnabled(True)
    view.setAlternatingRowColors(True)
    view.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
    view.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
    view.setShowGrid(False)
    view.verticalHeader().setVisible(False)
    view.verticalHeader().setDefaultSectionSize(38)
    view.setWordWrap(False)
    view.setEditTriggers(
        QAbstractItemView.EditTrigger.DoubleClicked | QAbstractItemView.EditTrigger.EditKeyPressed
    )
    hh = view.horizontalHeader()
    hh.setHighlightSections(False)
    hh.setSectionResizeMode(QHeaderView.ResizeMode.Interactive)
    hh.setStretchLastSection(True)
    hh.setMinimumSectionSize(60)
    hh.setDefaultSectionSize(135)
    if stretch_col >= 0 and model.columnCount() > stretch_col:
        view.setColumnWidth(stretch_col, 230)
    view.setHorizontalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
    view.setVerticalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
    return view


def selected_source_rows(view: QTableView) -> list[int]:
    model = view.model()
    rows = sorted({i.row() for i in view.selectionModel().selectedRows()})
    if isinstance(model, QSortFilterProxyModel):
        return [model.mapToSource(model.index(r, 0)).row() for r in rows]
    return rows


def confidence_color(conf: float) -> str:
    if conf >= 0.9:
        return theme.SUCCESS
    if conf >= 0.7:
        return theme.WARNING
    return theme.ERROR if conf > 0 else theme.TEXT_2


def status_color(status: str) -> str:
    return {
        "Approved": theme.SUCCESS,
        "Rejected": theme.ERROR,
        "Pending": theme.WARNING,
        "OK": theme.SUCCESS,
        "Duplicate": theme.WARNING,
        "Passkey": theme.PURPLE,
        "Uncategorized": theme.TEXT_2,
        "Suggestion": theme.WARNING,
        "Change proposed": theme.ACCENT,
        "Marked for deletion": theme.ERROR,
        "Complete": theme.SUCCESS,
    }.get(status, theme.TEXT_2 if not status.startswith("Incomplete") else theme.WARNING)
