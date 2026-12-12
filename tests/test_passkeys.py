from app.core.importer import parse_document
from app.core.passkey_detector import LIMITATION_NOTE, detect_passkeys


def test_detect_fixture(vault):
    rep = detect_passkeys(vault.items)
    assert len(rep.passkeys) == 4
    complete = [p for p in rep.passkeys if p.complete]
    assert {p.metadata["rpId"] for p in complete} == {"google.com", "github.com", "yandex.ru"}
    incomplete = [p for p in rep.passkeys if not p.complete]
    assert incomplete[0].missing_fields == ["keyValue"]
    assert "Incomplete" in incomplete[0].status
    assert not incomplete[0].has_key_material
    reasons = {u.item_name: u.reason for u in rep.unknown}
    assert "YubiKey passkey backup" in reasons
    assert "Future item type" in reasons


def test_key_material_never_exposed(vault):
    rep = detect_passkeys(vault.items)
    for p in rep.passkeys:
        assert "keyValue" not in p.metadata
        assert "userHandle" not in p.metadata
        assert all("synthetic-key" not in str(v) for v in p.metadata.values())


def test_no_fabrication():
    v = parse_document(
        {
            "items": [
                {
                    "type": 1,
                    "name": "x",
                    "login": {
                        "fido2Credentials": [{"credentialId": "c", "keyValue": "k", "rpId": "r.example"}]
                    },
                }
            ]
        }
    )
    rep = detect_passkeys(v.items)
    assert rep.passkeys[0].metadata == {"rpId": "r.example"}


def test_empty_and_malformed_credentials():
    v = parse_document(
        {
            "items": [
                {"type": 1, "name": "a", "login": {"fido2Credentials": [{}]}},
                {"type": 1, "name": "b", "login": {"fido2Credentials": ["junk"]}},
            ]
        }
    )
    rep = detect_passkeys(v.items)
    assert rep.passkeys == []
    assert len(rep.unknown) == 2


def test_separate_from_logins(vault):
    rep = detect_passkeys(vault.items)
    logins_without = [i for i in vault.items if i.type.value == 1 and not i.has_passkey]
    assert not rep.item_keys & {i.key for i in logins_without}


def test_limitation_note_mentions_keyvalue():
    assert "keyValue" in LIMITATION_NOTE and "never modifies" in LIMITATION_NOTE
