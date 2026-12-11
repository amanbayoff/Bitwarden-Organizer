"""Minimal UI translation layer (English source strings -> Russian).

``tr("English text")`` returns the translation for the active language.
Format placeholders are applied by the caller: ``tr("{n} items").format(n=3)``.
The language is chosen at start-up from the settings (default: Russian).
"""

from __future__ import annotations

from app.i18n_ru import RU

LANGUAGES = {"ru": "Русский", "en": "English"}
DEFAULT_LANGUAGE = "ru"
_current = "en"


def set_language(lang: str) -> None:
    global _current
    _current = lang if lang in LANGUAGES else DEFAULT_LANGUAGE


def language() -> str:
    return _current


def tr(text: str) -> str:
    if _current == "ru":
        return RU.get(text, text)
    return text


def plural_ru(n: int, one: str, few: str, many: str) -> str:
    """Russian plural form for ``n`` (1 файл, 2 файла, 5 файлов)."""
    n = abs(n) % 100
    if 11 <= n <= 19:
        return many
    n %= 10
    if n == 1:
        return one
    if 2 <= n <= 4:
        return few
    return many


def untr(text: str, candidates: list[str]) -> str:
    """Map a translated display string back to its source string (or return it)."""
    for c in candidates:
        if tr(c) == text:
            return c
    return text


def install_qt_translator(app) -> bool:
    """Load Qt's own Russian strings (standard dialogs, context menus) if bundled."""
    if _current != "ru":
        return False
    from PySide6.QtCore import QLibraryInfo, QLocale, QTranslator

    translator = QTranslator(app)
    path = QLibraryInfo.path(QLibraryInfo.LibraryPath.TranslationsPath)
    if translator.load(QLocale("ru"), "qtbase", "_", path):
        app.installTranslator(translator)
        app._bwo_translator = translator  # keep a reference
        return True
    return False
