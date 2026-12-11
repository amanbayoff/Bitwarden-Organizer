import json
import time

import pytest

from app.core.importer import ImportErrorBW, load_file, parse_document, parse_text
from app.models.vault import ItemType
from tests.conftest import FIXTURES, make_large_raw


def test_load_synthetic_vault(vault):
    assert len(vault.items) == 31
    assert {f.name for f in vault.folders} == {"Social", "Work", "Banking"}
    counts = vault.count_by_type()
    assert counts[ItemType.LOGIN] == 26
    assert counts[ItemType.SECURE_NOTE] == 1
    assert counts[ItemType.CARD] == 1
    assert counts[ItemType.IDENTITY] == 1
    assert counts[ItemType.SSH_KEY] == 1
    assert counts[ItemType.UNKNOWN] == 1


def test_item_projection_has_no_secret_values(vault):
    for it in vault.items:
        for value in vars(it).values():
            assert "synthetic-pw" not in str(value)
            assert "synthetic-key" not in str(value) or isinstance(value, list)


def test_item_fields(vault):
    gh = next(i for i in vault.items if i.name == "GitHub")
    assert gh.username == "dev@example.net"
    assert gh.folder_name == "Work"
    assert gh.has_password and gh.has_totp
    assert gh.has_passkey
    assert gh.website == "github.com"
    assert gh.primary_domain == "github.com"
    ms = next(i for i in vault.items if i.name == "Microsoft acc 2")
    assert ms.custom_field_names == ["Recovery code", "Hint"]
    ident = next(i for i in vault.items if i.type is ItemType.IDENTITY)
    assert ident.attachment_count == 1


def test_unknown_type_warning(vault):
    assert any("unknown type" in w for w in vault.warnings)


def test_source_path_recorded(vault, vault_file):
    assert vault.source_path == str(vault_file.resolve())


def test_empty_file(tmp_path):
    p = tmp_path / "e.json"
    p.write_text("")
    with pytest.raises(ImportErrorBW, match="empty"):
        load_file(p)


def test_whitespace_only():
    with pytest.raises(ImportErrorBW, match="empty"):
        parse_text("   \n")


def test_invalid_json_fixture():
    with pytest.raises(ImportErrorBW, match="Invalid JSON"):
        load_file(FIXTURES / "invalid.json")


def test_empty_fixture():
    with pytest.raises(ImportErrorBW):
        load_file(FIXTURES / "empty.json")


def test_encrypted_export_rejected():
    with pytest.raises(ImportErrorBW, match="encrypted"):
        load_file(FIXTURES / "encrypted_export.json")


def test_missing_file(tmp_path):
    with pytest.raises(ImportErrorBW, match="not found"):
        load_file(tmp_path / "nope.json")


def test_directory_rejected(tmp_path):
    with pytest.raises(ImportErrorBW, match="Not a file"):
        load_file(tmp_path)


def test_size_limit(vault_file):
    with pytest.raises(ImportErrorBW, match="too large"):
        load_file(vault_file, max_bytes=10)


@pytest.mark.parametrize(
    "doc,msg",
    [
        ([], "object"),
        ({"encrypted": False}, "missing"),
        ({"items": {}}, "must be a list"),
        ({"items": [1]}, "not an object"),
        ({"items": [], "folders": "x"}, "must be a list"),
    ],
)
def test_structural_validation(doc, msg):
    with pytest.raises(ImportErrorBW, match=msg):
        parse_document(doc)


def test_non_utf8(tmp_path):
    p = tmp_path / "b.json"
    p.write_bytes(b"\xff\xfe\x00{")
    with pytest.raises(ImportErrorBW, match="UTF-8"):
        load_file(p)


def test_utf8_bom(tmp_path, raw_vault):
    p = tmp_path / "bom.json"
    p.write_bytes(b"\xef\xbb\xbf" + json.dumps(raw_vault).encode())
    assert len(load_file(p).items) == 31


def test_missing_optional_fields():
    v = parse_document({"items": [{"type": 1}, {"type": 2, "name": None}, {"type": 1, "login": None}]})
    assert [i.name for i in v.items] == ["", "", ""]
    assert all(i.key.startswith("__index_") for i in v.items)
    assert v.items[0].uris == []


def test_duplicate_ids_get_unique_keys():
    v = parse_document({"items": [{"id": "a", "type": 1}, {"id": "a", "type": 1}]})
    assert v.items[0].key == "a"
    assert v.items[1].key == "__index_1"
    assert any("Duplicate item id" in w for w in v.warnings)


def test_malformed_login_and_fido():
    v = parse_document(
        {
            "items": [
                {"type": 1, "login": "bad"},
                {"type": 1, "login": {"fido2Credentials": ["bad"], "uris": [{"uri": 5}, "x"]}},
            ]
        }
    )
    assert any("malformed" in w for w in v.warnings)
    assert v.items[1].fido2_credentials == [{"__malformed__": True}]
    assert v.items[1].uris == []


def test_raw_document_not_mutated(raw_vault):
    before = json.dumps(raw_vault, sort_keys=True)
    parse_document(raw_vault)
    assert json.dumps(raw_vault, sort_keys=True) == before


def test_organization_export():
    v = load_file(FIXTURES / "synthetic_org_vault.json")
    assert v.is_organization_export
    assert v.items[0].collection_ids


def test_large_vault_performance():
    raw = make_large_raw(5000)
    t0 = time.perf_counter()
    v = parse_document(raw)
    from app.services.analysis import analyze

    a = analyze(v)
    elapsed = time.perf_counter() - t0
    assert len(v.items) == 5000
    assert len(a.categories) == 5000
    assert elapsed < 60, f"large vault analysis too slow: {elapsed:.1f}s"
