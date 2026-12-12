"""Passkey (FIDO2 / WebAuthn) detection for Bitwarden exports.

Bitwarden stores passkeys inside login items at ``login.fido2Credentials``.
Each credential normally carries: credentialId, keyType, keyAlgorithm,
keyCurve, keyValue (private key, PKCS#8 base64url), rpId, rpName, userHandle,
userName, userDisplayName, counter, discoverable and creationDate.

The detector only reads metadata for display. Key material (``keyValue``) is
never shown, copied or modified - only its presence is reported. Nothing is
fabricated: missing fields are reported as missing.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any

from app.i18n import tr
from app.models.vault import ItemType, VaultItem

REQUIRED_FIELDS = ("credentialId", "keyValue", "rpId")
DISPLAY_FIELDS = (
    "rpId",
    "rpName",
    "userName",
    "userDisplayName",
    "keyType",
    "keyAlgorithm",
    "keyCurve",
    "discoverable",
    "counter",
    "creationDate",
)

LIMITATION_NOTE = (
    "Bitwarden includes passkeys in unencrypted JSON exports under "
    "login.fido2Credentials. A passkey can only be restored by re-importing "
    "into Bitwarden if its private key (keyValue) is present. Records without "
    "a key value, or created by other managers, cannot be restored from this "
    "file. Some websites may also require you to register a new passkey after "
    "migration. Bitwarden Organizer never modifies passkey data: a passkey is only moved to "
    "another item when you approve a merge, and deleting an item that contains a passkey "
    "always shows a warning."
)

_PASSKEY_NAME_RE = re.compile(r"\b(passkey|pass key|webauthn|fido2?|security key)\b", re.I)


@dataclass
class PasskeyRecord:
    item_key: str
    item_name: str
    credential_index: int
    metadata: dict[str, Any] = field(default_factory=dict)
    has_key_material: bool = False
    missing_fields: list[str] = field(default_factory=list)

    @property
    def complete(self) -> bool:
        return not self.missing_fields

    @property
    def status(self) -> str:
        if self.complete:
            return tr("Complete")
        return tr("Incomplete: missing {fields}").format(fields=", ".join(self.missing_fields))


@dataclass
class UnknownCredential:
    item_key: str
    item_name: str
    reason: str


@dataclass
class PasskeyReport:
    passkeys: list[PasskeyRecord] = field(default_factory=list)
    unknown: list[UnknownCredential] = field(default_factory=list)

    @property
    def item_keys(self) -> set[str]:
        cache = self.__dict__.get("_keys_cache")
        if cache is None or cache[0] != len(self.passkeys):
            cache = (len(self.passkeys), {p.item_key for p in self.passkeys})
            self.__dict__["_keys_cache"] = cache
        return cache[1]


def detect_passkeys(items: list[VaultItem]) -> PasskeyReport:
    report = PasskeyReport()
    for it in items:
        creds = it.fido2_credentials
        if creds:
            for idx, cred in enumerate(creds):
                if cred.get("__malformed__"):
                    report.unknown.append(
                        UnknownCredential(
                            it.key, it.name, tr("Malformed fido2Credentials entry (not an object)")
                        )
                    )
                    continue
                missing = [f for f in REQUIRED_FIELDS if not cred.get(f)]
                meta = {k: cred.get(k) for k in DISPLAY_FIELDS if k in cred}
                rec = PasskeyRecord(
                    item_key=it.key,
                    item_name=it.name,
                    credential_index=idx,
                    metadata=meta,
                    has_key_material=bool(cred.get("keyValue")),
                    missing_fields=missing,
                )
                if len(missing) == len(REQUIRED_FIELDS):
                    report.unknown.append(
                        UnknownCredential(
                            it.key,
                            it.name,
                            tr("fido2Credentials entry without credentialId, keyValue or rpId"),
                        )
                    )
                else:
                    report.passkeys.append(rec)
        elif it.type is ItemType.UNKNOWN:
            report.unknown.append(
                UnknownCredential(
                    it.key,
                    it.name,
                    tr("Unknown item type ({t}); preserved unchanged").format(t=repr(it.raw_type)),
                )
            )
        elif _PASSKEY_NAME_RE.search(it.name or ""):
            report.unknown.append(
                UnknownCredential(
                    it.key, it.name, tr("Name mentions a passkey but the export contains no passkey data")
                )
            )
    return report
