"""Small reusable dialogs."""

from __future__ import annotations

from PySide6.QtWidgets import QInputDialog, QMessageBox, QWidget

from app.i18n import tr, untr


def _input_dialog(parent: QWidget, title: str, label: str) -> QInputDialog:
    dlg = QInputDialog(parent)
    dlg.setWindowTitle(title)
    dlg.setLabelText(label)
    dlg.setOkButtonText(tr("OK"))
    dlg.setCancelButtonText(tr("Cancel"))
    return dlg


def ask_text(parent: QWidget, title: str, label: str, value: str = "") -> str | None:
    dlg = _input_dialog(parent, title, label)
    dlg.setTextValue(value)
    if not dlg.exec():
        return None
    text = dlg.textValue().strip()
    return text or None


def ask_choice(
    parent: QWidget, title: str, label: str, options: list[str], current: str = "", editable: bool = True
) -> str | None:
    dlg = _input_dialog(parent, title, label)
    dlg.setComboBoxItems(options)
    dlg.setComboBoxEditable(editable)
    if current in options:
        dlg.setTextValue(current)
    if not dlg.exec():
        return None
    text = dlg.textValue().strip()
    return text or None


def confirm(parent: QWidget, title: str, text: str, danger: bool = False) -> bool:
    box = QMessageBox(parent)
    box.setWindowTitle(title)
    box.setText(text)
    box.setIcon(QMessageBox.Icon.Warning if danger else QMessageBox.Icon.Question)
    box.setStandardButtons(QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
    box.setDefaultButton(QMessageBox.StandardButton.No)
    box.button(QMessageBox.StandardButton.Yes).setText(tr("Yes"))
    box.button(QMessageBox.StandardButton.No).setText(tr("No"))
    return box.exec() == QMessageBox.StandardButton.Yes


def info(parent: QWidget, title: str, text: str) -> None:
    QMessageBox.information(parent, title, text)


def error(parent: QWidget, title: str, text: str) -> None:
    QMessageBox.critical(parent, title, text)


def ask_category(parent: QWidget, title: str, label: str, names: list[str], current: str = "") -> str | None:
    """Pick a category by its translated name; returns the internal category name."""
    shown = [tr(n) for n in names]
    picked = ask_choice(parent, title, label, shown, tr(current), False)
    return untr(picked, names) if picked else None
