import hashlib
import json
from pathlib import Path

import pytest

from app.core.exporter import (
    ExportError,
    ExportOptions,
    build_export,
    validate_export,
    write_export,
)
from app.core.importer import load_file
from app.core.review_manager import ChangeAction, ReviewManager
from tests.conftest import FIXTURES


def _sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def _item(vault, name):
    return next(i for i in vault.items if i.name == name)


def test_no_changes_is_identical(vault, raw_vault):
    res = build_export(vault, [])
    assert res.document == raw_vault
    assert res.applied == 0


def test_pending_and_rejected_not_applied(vault, raw_vault):
    rm = ReviewManager()
    it = _item(vault, "fb personal")
    rm.propose(it.key, it.name, ChangeAction.RENAME, it.name, "Facebook Personal")
    c2 = rm.propose(it.key, it.name, ChangeAction.DELETE, it.name, "Delete item")
    rm.reject([c2.change_id])
    res = build_export(vault, rm.changes)
    assert res.document == raw_vault


def test_rename_applied_only_to_target(vault, raw_vault):
    rm = ReviewManager()
    it = _item(vault, "fb personal")
    c = rm.propose(it.key, it.name, ChangeAction.RENAME, it.name, "Facebook Personal")
    rm.approve([c.change_id])
    res = build_export(vault, rm.changes)
    expected = json.loads(json.dumps(raw_vault))
    expected["items"][it.index]["name"] = "Facebook Personal"
    assert res.document == expected
    assert res.renamed == 1


def test_move_to_existing_and_new_folder(vault):
    rm = ReviewManager()
    a, b = _item(vault, "Netflix"), _item(vault, "Spotify")
    rm.approve(
        [
            rm.propose(a.key, a.name, ChangeAction.MOVE_FOLDER, "", "Work").change_id,
            rm.propose(b.key, b.name, ChangeAction.MOVE_FOLDER, "", "Media").change_id,
        ]
    )
    res = build_export(vault, rm.changes)
    folders = {f["name"]: f["id"] for f in res.document["folders"]}
    assert res.document["items"][a.index]["folderId"] == folders["Work"]
    assert res.document["items"][b.index]["folderId"] == folders["Media"]
    assert res.folders_created == ["Media"]
    assert len(res.document["folders"]) == 4


def test_category_as_folder_and_precedence(vault):
    rm = ReviewManager()
    a, b = _item(vault, "Coursera"), _item(vault, "Amazon")
    ids = [
        rm.propose(a.key, a.name, ChangeAction.CHANGE_CATEGORY, "No Folder", "Education").change_id,
        rm.propose(b.key, b.name, ChangeAction.CHANGE_CATEGORY, "No Folder", "Shopping").change_id,
        rm.propose(b.key, b.name, ChangeAction.MOVE_FOLDER, "", "Banking").change_id,
    ]
    rm.approve(ids)
    res = build_export(vault, rm.changes, ExportOptions(category_folder_prefix="Cat/"))
    folders = {f["id"]: f["name"] for f in res.document["folders"]}
    assert folders[res.document["items"][a.index]["folderId"]] == "Cat/Education"
    assert folders[res.document["items"][b.index]["folderId"]] == "Banking"
    assert res.categorized == 1 and res.moved == 1
    assert any("precedence" in s for s in res.skipped)


def test_category_as_metadata_only(vault, raw_vault):
    rm = ReviewManager()
    a = _item(vault, "Coursera")
    rm.approve([rm.propose(a.key, a.name, ChangeAction.CHANGE_CATEGORY, "", "Education").change_id])
    res = build_export(vault, rm.changes, ExportOptions(categories_as_folders=False))
    assert res.document == raw_vault
    assert res.skipped


def test_delete_removes_only_target(vault, raw_vault):
    rm = ReviewManager()
    dupes = [i for i in vault.items if i.name == "Netflix"]
    rm.approve([rm.propose(dupes[1].key, "Netflix", ChangeAction.DELETE, "Netflix", "Delete").change_id])
    res = build_export(vault, rm.changes)
    assert len(res.document["items"]) == len(raw_vault["items"]) - 1
    ids = [i.get("id") for i in res.document["items"]]
    assert dupes[1].id not in ids and dupes[0].id in ids
    assert res.deleted == 1


def test_secrets_preserved_after_changes(vault, raw_vault):
    rm = ReviewManager()
    ids = []
    for it in vault.items[:10]:
        ids.append(rm.propose(it.key, it.name, ChangeAction.RENAME, it.name, it.name + " X").change_id)
    rm.approve(ids)
    res = build_export(vault, rm.changes)
    for orig, new in zip(raw_vault["items"], res.document["items"], strict=True):
        for k in set(orig) | set(new):
            if k != "name":
                assert orig.get(k) == new.get(k), k


def test_write_export_atomic_and_report(vault, vault_file, tmp_path):
    before = _sha(vault_file)
    out = tmp_path / "out" / "export.json"
    res = write_export(vault, [], out)
    assert out.exists()
    assert json.loads(out.read_text(encoding="utf-8")) == json.loads(vault_file.read_text())
    assert res.report_path and "Export Summary" in Path(res.report_path).read_text(encoding="utf-8")
    assert _sha(vault_file) == before
    assert not list(out.parent.glob(".bwo-*.tmp"))


def test_refuses_to_overwrite_source(vault, vault_file):
    before = _sha(vault_file)
    with pytest.raises(ExportError, match="original"):
        write_export(vault, [], vault_file)
    with pytest.raises(ExportError, match="original"):
        write_export(vault, [], vault_file.parent / "." / vault_file.name)
    assert _sha(vault_file) == before


def test_reimport_exported_json(vault, tmp_path):
    rm = ReviewManager()
    it = _item(vault, "INSTAGRAM ACCOUNT")
    rm.approve([rm.propose(it.key, it.name, ChangeAction.RENAME, it.name, "Instagram").change_id])
    out = tmp_path / "re.json"
    write_export(vault, rm.changes, out, ExportOptions(write_report=False))
    v2 = load_file(out)
    assert len(v2.items) == len(vault.items)
    assert v2.item_by_key(it.key).name == "Instagram"


def test_org_export_folder_moves_skipped(tmp_path):
    v = load_file(FIXTURES / "synthetic_org_vault.json")
    rm = ReviewManager()
    it = v.items[0]
    rm.approve([rm.propose(it.key, it.name, ChangeAction.MOVE_FOLDER, "", "X").change_id])
    res = build_export(v, rm.changes)
    assert "folders" not in res.document
    assert res.skipped


def test_validate_export_detects_missing_folder(raw_vault):
    raw_vault["items"][0]["folderId"] = "missing"
    with pytest.raises(ExportError):
        validate_export(raw_vault)


def test_unknown_change_item_skipped(vault):
    rm = ReviewManager()
    rm.approve([rm.propose("nope", "x", ChangeAction.RENAME, "x", "y").change_id])
    res = build_export(vault, rm.changes)
    assert res.skipped and res.applied == 0


@pytest.mark.skipif(not hasattr(__import__("os"), "symlink"), reason="no symlink support")
def test_refuses_symlink_to_source(vault, vault_file, tmp_path):
    link = tmp_path / "link.json"
    try:
        link.symlink_to(vault_file)
    except OSError:
        pytest.skip("symlinks not permitted")
    before = _sha(vault_file)
    with pytest.raises(ExportError, match="original"):
        write_export(vault, [], link)
    assert _sha(vault_file) == before
