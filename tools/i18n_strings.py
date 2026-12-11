"""List every UI string that needs a translation (used by tests/test_i18n.py).

Sources: literal ``tr("...")`` calls, page titles/subtitles, navigation labels,
enum values and other values that are translated when displayed.
"""

from __future__ import annotations

import ast
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def literal_tr_strings() -> set[str]:
    found: set[str] = set()
    for path in (ROOT / "app").rglob("*.py"):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if (
                isinstance(node, ast.Call)
                and isinstance(node.func, ast.Name)
                and node.func.id == "tr"
                and node.args
                and isinstance(node.args[0], ast.Constant)
                and isinstance(node.args[0].value, str)
            ):
                found.add(node.args[0].value)
            # column headers: RowsModel([("key", "Header"), ...]) are translated in headerData
            if (
                isinstance(node, ast.Call)
                and isinstance(node.func, ast.Name)
                and node.func.id == "RowsModel"
                and node.args
                and isinstance(node.args[0], ast.List)
            ):
                for el in node.args[0].elts:
                    if (
                        isinstance(el, ast.Tuple)
                        and len(el.elts) == 2
                        and isinstance(el.elts[1], ast.Constant)
                    ):
                        found.add(el.elts[1].value)
    return found


def dynamic_strings() -> set[str]:
    from app.core.categorizer import default_categories
    from app.core.duplicate_detector import DuplicateKind
    from app.core.passkey_detector import LIMITATION_NOTE
    from app.core.review_manager import ChangeAction, ChangeStatus
    from app.main_window import NAV
    from app.models.vault import ItemType
    from app.ui import all_items, categories, dashboard, duplicates, passkeys, rename, review, settings

    out: set[str] = {LIMITATION_NOTE, "Not queued", "Uncategorized"}
    out |= {c.name for c in default_categories()}
    out |= {k.value for k in DuplicateKind}
    out |= {a.value for a in ChangeAction} | {s.value for s in ChangeStatus}
    out |= {t.label for t in ItemType}
    out |= {text for _k, text, _i in NAV}
    out |= {
        "Marked for deletion",
        "Change proposed",
        "Passkey",
        "Duplicate",
        "Suggestion",
        "OK",
        "Complete",
        "Incomplete",
        # item detail labels (AllItemsPage._show_details → add(label, ...))
        "Type",
        "Username",
        "Websites",
        "Folder",
        "Category",
        "Password",
        "TOTP",
        "Notes",
        "Custom fields",
        "Passkeys",
        "Attachments",
        "Revised",
        "Status",
    }
    for mod in (all_items, categories, dashboard, duplicates, passkeys, rename, review, settings):
        for obj in vars(mod).values():
            if isinstance(obj, type) and hasattr(obj, "title") and obj.__module__ == mod.__name__:
                out.add(obj.title)
                out.add(obj.subtitle)
    return {s for s in out if s}


def all_strings() -> set[str]:
    return literal_tr_strings() | dynamic_strings()


if __name__ == "__main__":
    import json
    import sys

    sys.path.insert(0, str(ROOT))
    print(json.dumps(sorted(all_strings()), ensure_ascii=False, indent=0))
