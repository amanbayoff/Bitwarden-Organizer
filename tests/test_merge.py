"""Merging a passkey-only item into the password item of the same account (synthetic data)."""

from __future__ import annotations

import copy
import json

import pytest

from app.core.exporter import build_export, summary_report, write_export
from app.core.importer import load_file, parse_document
from app.core.merger import apply_merge, merge_blockers, orient, suggest_merges
from app.core.review_manager import ChangeAction, ReviewError, ReviewManager


def _login(iid, name, user="", uris=(), pw=True, fido=None, **extra):
    item = {
        "id": iid,
        "organizationId": None,
        "folderId": None,
        "type": 1,
        "name": name,
        "notes": None,
        "favorite": False,
        "fields": [],
        "login": {
            "username": user or None,
            "password": f"synthetic-pw-{iid}" if pw else None,
            "totp": None,
            "uris": [{"match": None, "uri": u} for u in uris],
            "fido2Credentials": fido or [],
        },
        "collectionIds": None,
    }
    item.update(extra)
    return item


def _pk(rp, user="alice@example.com"):
    return {
        "credentialId": f"synthetic-cred-{rp}",
        "keyType": "public-key",
        "keyAlgorithm": "ECDSA",
        "keyCurve": "P-256",
        "keyValue": f"synthetic-key-{rp}",
        "rpId": rp,
        "userHandle": f"synthetic-handle-{rp}",
        "userName": user,
        "counter": "0",
        "rpName": rp,
        "userDisplayName": user,
        "discoverable": "true",
        "creationDate": "2025-01-15T12:00:00.000Z",
    }


def _vault(*items):
    return parse_document({"encrypted": False, "folders": [], "items": list(items)})


PW = _login("pw", "Yandex", "alice@example.com", ["https://passport.yandex.ru/auth"])
PK = _login("pk", "yandex.ru", "", [], pw=False, fido=[_pk("yandex.ru")])


# ------------------------------------------------------------------ detection
def test_fixture_suggests_the_yandex_pair(vault):
    sug = suggest_merges(vault)
    assert len(sug) == 1
    s = sug[0]
    assert vault.item_by_key(s.source_key).name == "yandex.ru"
    assert vault.item_by_key(s.target_key).name == "Yandex"
    assert s.domain == "yandex.ru" and s.confidence == 0.95


def test_items_with_password_and_passkey_are_not_suggested(vault):
    keys = {k for s in suggest_merges(vault) for k in (s.source_key, s.target_key)}
    google = next(i for i in vault.items if i.has_passkey and i.has_password)
    assert google.key not in keys


def test_empty_usernames_on_both_sides_lower_confidence():
    v = _vault(
        _login("pw", "Yandex", "", ["https://yandex.ru"]),
        _login("pk", "pk", "", pw=False, fido=[_pk("yandex.ru", "")]),
    )
    (s,) = suggest_merges(v)
    assert s.confidence == 0.8


def test_ambiguous_targets_are_not_suggested():
    v = _vault(
        PW,
        _login("pw2", "Yandex 2", "alice@example.com", ["https://mail.yandex.ru"]),
        PK,
    )
    assert suggest_merges(v) == []
    src, tgt = v.item_by_key("pk"), v.item_by_key("pw2")
    assert merge_blockers(src, tgt) == []  # still possible manually


@pytest.mark.parametrize(
    ("source", "target", "fragment"),
    [
        (
            _login("pk", "x", "bob@example.com", pw=False, fido=[_pk("yandex.ru", "bob@example.com")]),
            PW,
            "Different usernames",
        ),
        (_login("pk", "x", "", pw=True, fido=[_pk("yandex.ru")]), PW, "password"),
        (_login("pk", "x", "", pw=False, fido=[_pk("yandex.ru")], notes="synthetic-note"), PW, "notes"),
        (
            _login(
                "pk",
                "x",
                "",
                pw=False,
                fido=[_pk("yandex.ru")],
                fields=[{"name": "a", "value": "b", "type": 0}],
            ),
            PW,
            "custom fields",
        ),
        (_login("pk", "x", "", pw=False, fido=[_pk("example.org")]), PW, "no website in common"),
        (_login("pk", "x", "", pw=False, fido=[_pk("yandex.ru"), _pk("ya.ru")]), PW, "more than one passkey"),
        (_login("pk", "x", "", pw=False), PW, "has no passkey"),
        (
            PK,
            _login("pw", "Yandex", "alice@example.com", ["https://yandex.ru"], fido=[_pk("yandex.ru")]),
            "already has a passkey",
        ),
        (
            PK,
            _login("pw", "Yandex", "alice@example.com", ["https://yandex.ru"], organizationId="org-1"),
            "different owners",
        ),
        (
            PK,
            {**_login("pw", "Yandex", "alice@example.com", ["https://yandex.ru"]), "type": 2},
            "Only login items",
        ),
    ],
)
def test_merge_blockers(source, target, fragment):
    v = _vault(copy.deepcopy(source), copy.deepcopy(target))
    reasons = merge_blockers(v.items[0], v.items[1])
    assert any(fragment in r for r in reasons), reasons


def test_self_merge_and_orientation():
    v = _vault(PW, PK)
    pw, pk = v.items
    assert merge_blockers(pk, pk)
    assert orient(pw, pk) == (pk, pw)
    assert orient(pk, pw) == (pk, pw)


# ------------------------------------------------------------------ review
def test_review_merge_requires_target_and_is_not_editable():
    rm = ReviewManager()
    with pytest.raises(ReviewError):
        rm.propose("pk", "yandex.ru", ChangeAction.MERGE, "yandex.ru", "Yandex")
    with pytest.raises(ReviewError):
        rm.propose("pk", "yandex.ru", ChangeAction.MERGE, "yandex.ru", "Yandex", target_key="pk")
    c = rm.propose("pk", "yandex.ru", ChangeAction.MERGE, "yandex.ru", "Yandex", target_key="pw")
    assert c.target_key == "pw"
    with pytest.raises(ReviewError):
        rm.edit(c.change_id, "Other")
    assert rm.undo() and rm.changes == []


# ------------------------------------------------------------------ export
def _approved_merge(rm, src="pk", tgt="pw"):
    c = rm.propose(src, "yandex.ru", ChangeAction.MERGE, "yandex.ru", "Yandex", target_key=tgt)
    rm.approve([c.change_id])
    return c


def test_export_applies_approved_merge_only():
    v = _vault(copy.deepcopy(PW), copy.deepcopy(PK))
    original = copy.deepcopy(v.raw)
    rm = ReviewManager()
    c = rm.propose("pk", "yandex.ru", ChangeAction.MERGE, "yandex.ru", "Yandex", target_key="pw")
    assert build_export(v, rm.changes).document == original  # pending -> unchanged
    rm.reject([c.change_id])
    assert build_export(v, rm.changes).document == original  # rejected -> unchanged
    rm.approve([c.change_id])
    res = build_export(v, rm.changes)
    items = res.document["items"]
    assert res.merged == 1 and res.deleted == 0 and res.item_count_after == 1
    (merged,) = items
    assert merged["id"] == "pw"
    assert merged["login"]["fido2Credentials"] == PK["login"]["fido2Credentials"]  # byte-for-byte
    assert merged["login"]["password"] == PW["login"]["password"]
    assert merged["login"]["username"] == "alice@example.com"
    assert v.raw == original  # source document untouched


def test_apply_merge_adds_missing_uris_and_username():
    src = _login(
        "pk",
        "x",
        "",
        ["https://yandex.ru", "https://passport.yandex.ru/auth"],
        pw=False,
        fido=[_pk("yandex.ru")],
    )
    tgt = _login("pw", "Yandex", "", ["https://passport.yandex.ru/auth"])
    apply_merge(src, tgt)
    assert [u["uri"] for u in tgt["login"]["uris"]] == [
        "https://passport.yandex.ru/auth",
        "https://yandex.ru",
    ]
    assert tgt["login"]["username"] == "alice@example.com"  # taken from the passkey userName


def test_merge_skipped_when_target_deleted_or_already_merged():
    v = _vault(
        copy.deepcopy(PW),
        copy.deepcopy(PK),
        _login("pk2", "Yandex key 2", "", pw=False, fido=[_pk("yandex.ru")]),
    )
    rm = ReviewManager()
    d = rm.propose("pw", "Yandex", ChangeAction.DELETE, "Yandex", "Delete item")
    rm.approve([d.change_id])
    _approved_merge(rm)
    res = build_export(v, rm.changes)
    assert res.merged == 0 and any("marked for deletion" in s for s in res.skipped)
    assert len(res.document["items"]) == 2  # pw deleted, pk kept (merge skipped)

    rm2 = ReviewManager()
    _approved_merge(rm2, "pk")
    _approved_merge(rm2, "pk2")
    res2 = build_export(v, rm2.changes)
    assert res2.merged == 1 and any("already received" in s for s in res2.skipped)


def test_merge_write_reimport_and_report(tmp_path):
    src_path = tmp_path / "vault.json"
    src_path.write_text(json.dumps({"encrypted": False, "folders": [], "items": [PW, PK]}), encoding="utf-8")
    before = src_path.read_bytes()
    v = load_file(src_path)
    rm = ReviewManager()
    _approved_merge(rm)
    res = write_export(v, rm.changes, tmp_path / "out.json")
    assert src_path.read_bytes() == before
    again = load_file(tmp_path / "out.json")
    assert len(again.items) == 1 and again.items[0].has_passkey and again.items[0].has_password
    report = summary_report(v, rm.changes, res)
    assert "Merged (passkey moved)" in report and "| 1 |" in report
    assert "synthetic-key" not in report and "synthetic-pw" not in report
