"""Generate SYNTHETIC Bitwarden export fixtures (no real data).

Every secret-like value starts with ``synthetic-`` and every username uses
an ``example.*`` domain so test_security can verify fixtures are fake.

Usage: python tools/make_fixtures.py
"""

from __future__ import annotations

import json
import uuid
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
NS = uuid.UUID("6f1c1d1e-0000-4000-8000-000000000000")


def uid(name: str) -> str:
    return str(uuid.uuid5(NS, name))


def login(name, user, uris, folder=None, pw=True, totp=False, fido=None, fields=None, extra=None, notes=None):
    item = {
        "passwordHistory": [{"lastUsedDate": "2024-01-01T00:00:00.000Z", "password": f"synthetic-old-{name}"}]
        if pw
        else None,
        "revisionDate": "2025-03-01T10:00:00.000Z",
        "creationDate": "2024-02-01T10:00:00.000Z",
        "deletedDate": None,
        "id": uid(name + user + "".join(uris)),
        "organizationId": None,
        "folderId": folder,
        "type": 1,
        "reprompt": 0,
        "name": name,
        "notes": notes,
        "favorite": False,
        "fields": fields or [],
        "login": {
            "fido2Credentials": fido or [],
            "uris": [{"match": None, "uri": u} for u in uris],
            "username": user,
            "password": f"synthetic-pw-{zlib.crc32(name.encode()) % 10000:04d}" if pw else None,
            "totp": "otpauth://totp/Example:synthetic?secret=SYNTHETICSECRET" if totp else None,
        },
        "collectionIds": None,
    }
    if extra:
        item.update(extra)
    return item


def passkey(rp, user, complete=True):
    cred = {
        "credentialId": f"synthetic-cred-{rp}",
        "keyType": "public-key",
        "keyAlgorithm": "ECDSA",
        "keyCurve": "P-256",
        "keyValue": f"synthetic-key-{rp}" if complete else None,
        "rpId": rp,
        "userHandle": f"synthetic-handle-{rp}",
        "userName": user,
        "counter": "0",
        "rpName": rp.split(".")[0].title(),
        "userDisplayName": user,
        "discoverable": "true",
        "creationDate": "2025-01-15T12:00:00.000Z",
    }
    return cred


def build_vault() -> dict:
    f_social = uid("folder-social")
    f_work = uid("folder-work")
    f_bank = uid("folder-banking")
    items = [
        login(
            "google.com login",
            "alice@example.com",
            ["https://accounts.google.com"],
            totp=True,
            fido=[passkey("google.com", "alice@example.com")],
        ),
        login("Google", "alice@example.com", ["https://accounts.google.com/"]),
        login("INSTAGRAM ACCOUNT", "alice.example", ["https://www.instagram.com/"], f_social),
        login("fb personal", "alice@example.com", ["https://facebook.com"], f_social),
        login("Facebook personal", "alice@example.com", ["https://m.facebook.com/login"], f_social),
        login(
            "Microsoft acc 2",
            "bob@example.org",
            ["https://login.live.com"],
            fields=[
                {"name": "Recovery code", "value": "synthetic-recovery-1", "type": 1, "linkedId": None},
                {"name": "Hint", "value": "synthetic-hint", "type": 0, "linkedId": None},
            ],
        ),
        login(
            "GitHub",
            "dev@example.net",
            ["https://github.com/login"],
            f_work,
            totp=True,
            fido=[passkey("github.com", "dev@example.net")],
        ),
        login("github work", "dev@example.net", ["https://github.com"], f_work),
        login("Chase Bank", "alice@example.com", ["https://secure.chase.com"], f_bank),
        login(
            "PayPal",
            "alice@example.com",
            ["https://www.paypal.com/signin"],
            f_bank,
            extra={"customVendorField": {"nested": [1, 2, 3]}},
        ),
        login("Netflix", "family@example.com", ["https://www.netflix.com"]),
        login(
            "Netflix", "family@example.com", ["https://www.netflix.com"], extra={"id": uid("netflix-copy")}
        ),
        login("Spotify", "alice@example.com", ["https://open.spotify.com"], notes="synthetic-note-spotify"),
        login("Amazon", "alice@example.com", ["https://www.amazon.com"]),
        login("Coursera", "alice@example.com", ["https://www.coursera.org"]),
        login("Slack - Acme", "alice@example.com", ["https://acme-example.slack.com"], f_work),
        login("Dropbox", "alice@example.com", ["https://www.dropbox.com"]),
        login("Discord", "alice.example", ["https://discord.com/login"]),
        login("gov portal", "alice@example.com", ["https://www.gov.uk/sign-in"]),
        login("Gmail", "alice@example.com", ["https://mail.google.com"]),
        login("Proton Mail", "alice@example.com", ["https://account.proton.me"]),
        login(
            "Old passkey site",
            "alice@example.com",
            ["https://webauthn.example.com"],
            fido=[passkey("webauthn.example.com", "alice@example.com", complete=False)],
        ),
        login("my router", "admin", ["http://192.168.1.1"]),
        login("Random thing", "", [], pw=False),
        login("YubiKey passkey backup", "alice@example.com", []),
        login("android app", "alice@example.com", ["androidapp://com.example.synthetic"]),
        # One account stored twice: password item + separate passkey-only item (merge case)
        login("Yandex", "alice@example.com", ["https://passport.yandex.ru/auth"]),
        login("yandex.ru", "", [], pw=False, fido=[passkey("yandex.ru", "alice@example.com")]),
        {
            "id": uid("note-1"),
            "organizationId": None,
            "folderId": None,
            "type": 2,
            "reprompt": 0,
            "name": "Wi-Fi notes",
            "notes": "synthetic-note-wifi",
            "favorite": True,
            "secureNote": {"type": 0},
            "collectionIds": None,
            "revisionDate": "2025-03-01T10:00:00.000Z",
            "creationDate": "2024-02-01T10:00:00.000Z",
            "deletedDate": None,
            "passwordHistory": None,
            "fields": [],
        },
        {
            "id": uid("card-1"),
            "organizationId": None,
            "folderId": f_bank,
            "type": 3,
            "reprompt": 1,
            "name": "Visa Card",
            "notes": None,
            "favorite": False,
            "card": {
                "cardholderName": "Alice Example",
                "brand": "Visa",
                "number": "synthetic-4111111111111111",
                "expMonth": "1",
                "expYear": "2030",
                "code": "synthetic-123",
            },
            "collectionIds": None,
            "revisionDate": "2025-03-01T10:00:00.000Z",
            "creationDate": "2024-02-01T10:00:00.000Z",
            "deletedDate": None,
            "passwordHistory": None,
            "fields": [],
        },
        {
            "id": uid("identity-1"),
            "organizationId": None,
            "folderId": None,
            "type": 4,
            "reprompt": 0,
            "name": "Personal identity",
            "notes": None,
            "favorite": False,
            "identity": {
                "title": "Ms",
                "firstName": "Alice",
                "middleName": None,
                "lastName": "Example",
                "address1": "1 Example Street",
                "address2": None,
                "address3": None,
                "city": "Exampleville",
                "state": None,
                "postalCode": "00000",
                "country": "EX",
                "company": None,
                "email": "alice@example.com",
                "phone": "000-0000",
                "ssn": "synthetic-ssn",
                "username": "alice",
                "passportNumber": "synthetic-passport",
                "licenseNumber": "synthetic-license",
            },
            "collectionIds": None,
            "revisionDate": "2025-03-01T10:00:00.000Z",
            "creationDate": "2024-02-01T10:00:00.000Z",
            "deletedDate": None,
            "passwordHistory": None,
            "fields": [],
            "attachments": [
                {
                    "id": "synthetic-attachment",
                    "fileName": "scan.pdf",
                    "size": "1024",
                    "sizeName": "1 KB",
                    "url": None,
                }
            ],
        },
        {
            "id": uid("ssh-1"),
            "organizationId": None,
            "folderId": f_work,
            "type": 5,
            "reprompt": 0,
            "name": "Deploy SSH key",
            "notes": None,
            "favorite": False,
            "sshKey": {
                "privateKey": "synthetic-private-key",
                "publicKey": "synthetic-pub",
                "keyFingerprint": "SHA256:synthetic",
            },
            "collectionIds": None,
            "revisionDate": "2025-03-01T10:00:00.000Z",
            "creationDate": "2024-02-01T10:00:00.000Z",
            "deletedDate": None,
            "passwordHistory": None,
            "fields": [],
        },
        {
            "id": uid("future-1"),
            "type": 99,
            "name": "Future item type",
            "futureSection": {"someValue": "synthetic-future"},
        },
    ]
    return {
        "encrypted": False,
        "_fixture_notice": "SYNTHETIC TEST DATA - not a real vault",
        "folders": [
            {"id": f_social, "name": "Social"},
            {"id": f_work, "name": "Work"},
            {"id": f_bank, "name": "Banking"},
        ],
        "items": items,
    }


def build_org_vault() -> dict:
    col = uid("collection-1")
    item = login("Shared GitHub", "team@example.com", ["https://github.com"])
    item["organizationId"] = uid("org-1")
    item["collectionIds"] = [col]
    return {
        "encrypted": False,
        "_fixture_notice": "SYNTHETIC TEST DATA - not a real vault",
        "collections": [
            {"id": col, "organizationId": uid("org-1"), "name": "Engineering", "externalId": None}
        ],
        "items": [item],
    }


def main() -> None:
    fx = ROOT / "tests" / "fixtures"
    fx.mkdir(parents=True, exist_ok=True)
    vault = build_vault()
    text = json.dumps(vault, indent=2) + "\n"
    (fx / "synthetic_vault.json").write_text(text, encoding="utf-8")
    (ROOT / "app" / "resources" / "sample_vault.json").write_text(text, encoding="utf-8")
    (fx / "synthetic_org_vault.json").write_text(
        json.dumps(build_org_vault(), indent=2) + "\n", encoding="utf-8"
    )
    (fx / "encrypted_export.json").write_text(
        json.dumps(
            {
                "encrypted": True,
                "passwordProtected": True,
                "salt": "synthetic-salt",
                "kdfType": 0,
                "kdfIterations": 600000,
                "encKeyValidation_DO_NOT_EDIT": "synthetic-validation",
                "data": "synthetic-data",
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    (fx / "invalid.json").write_text(
        '{"_fixture_notice": "SYNTHETIC", "encrypted": false, "items": [\n', encoding="utf-8"
    )
    (fx / "empty.json").write_text("", encoding="utf-8")
    print("fixtures written")


if __name__ == "__main__":
    main()
