"""Merge a passkey-only login into the password login of the same account.

Typical case: Bitwarden holds ``Yandex`` (username + password) and a separate
``yandex.ru`` item that only contains a passkey. Both belong to one account.
Merging moves the passkey record, byte-for-byte unchanged, into the password
item and removes the now-empty passkey item from the export.

Safety rules (a merge is refused, never "best effort"):

* both items are logins, in the same organization (or both personal);
* the source holds passkey data and nothing that would be lost: no password,
  TOTP, notes, custom fields or attachments;
* the target holds no passkey yet (Bitwarden stores one passkey per login);
* usernames are equal or one of them is empty (different usernames are
  different accounts);
* the items share a website domain (passkey ``rpId`` counts as a domain).

Passwords are never read for comparison: only the presence flags are used.
"""

from __future__ import annotations

import copy
from dataclasses import dataclass
from typing import Any

from app.core.domains import normalize_uri, registrable_domain
from app.i18n import tr
from app.models.vault import ItemType, Vault, VaultItem


@dataclass
class MergeSuggestion:
    source_key: str  # passkey-only item (removed after merge)
    target_key: str  # password item (receives the passkey)
    domain: str
    confidence: float
    reason: str


def passkey_domains(item: VaultItem) -> list[str]:
    """Website domains of an item, including the passkey relying-party ids."""
    out = list(item.domains)
    for cred in item.fido2_credentials:
        rp = cred.get("rpId")
        if isinstance(rp, str) and rp.strip():
            dom = registrable_domain(rp.strip().lower())
            if dom and dom not in out:
                out.append(dom)
    return out


def passkey_username(item: VaultItem) -> str:
    """Login username, or the passkey's userName when the login has none."""
    if item.username.strip():
        return item.username.strip()
    for cred in item.fido2_credentials:
        name = cred.get("userName")
        if isinstance(name, str) and name.strip():
            return name.strip()
    return ""


def merge_blockers(source: VaultItem, target: VaultItem) -> list[str]:
    """Reasons why ``source`` (passkey item) cannot be merged into ``target``."""
    reasons: list[str] = []
    if source.key == target.key:
        return [tr("An item cannot be merged with itself.")]
    if source.type is not ItemType.LOGIN or target.type is not ItemType.LOGIN:
        reasons.append(tr("Only login items can be merged."))
    if source.organization_id != target.organization_id:
        reasons.append(tr("The items belong to different owners (personal / organization)."))
    if not source.has_passkey:
        reasons.append(tr("The item to merge has no passkey."))
    elif any(c.get("__malformed__") for c in source.fido2_credentials):
        reasons.append(tr("The passkey record is malformed."))
    elif len(source.fido2_credentials) > 1:
        reasons.append(tr("The item contains more than one passkey."))
    if target.has_passkey:
        reasons.append(tr("The target item already has a passkey (Bitwarden stores one per login)."))
    lost = []
    if source.has_password:
        lost.append(tr("password"))
    if source.has_totp:
        lost.append("TOTP")
    if source.has_notes:
        lost.append(tr("notes"))
    if source.custom_field_names:
        lost.append(tr("custom fields"))
    if source.attachment_count:
        lost.append(tr("attachments"))
    if lost:
        reasons.append(
            tr("The passkey item also contains {what}; merging would lose it.").format(what=", ".join(lost))
        )
    su, tu = passkey_username(source).lower(), target.username.strip().lower()
    if su and tu and su != tu:
        reasons.append(tr("Different usernames: these are different accounts."))
    sd, td = set(passkey_domains(source)), set(passkey_domains(target))
    if not (sd & td):
        reasons.append(tr("The items have no website in common."))
    return reasons


def can_merge(source: VaultItem, target: VaultItem) -> bool:
    return not merge_blockers(source, target)


def orient(a: VaultItem, b: VaultItem) -> tuple[VaultItem, VaultItem]:
    """Return (source, target): the passkey item is merged into the other one."""
    if a.has_passkey and not b.has_passkey:
        return a, b
    if b.has_passkey and not a.has_passkey:
        return b, a
    return a, b


def suggest_merges(vault: Vault) -> list[MergeSuggestion]:
    """Unambiguous passkey-item -> password-item pairs."""
    logins = [i for i in vault.items if i.type is ItemType.LOGIN and not i.deleted]
    sources = [i for i in logins if i.has_passkey and not i.has_password]
    targets = [i for i in logins if i.has_password and not i.has_passkey]
    out: list[MergeSuggestion] = []
    used_targets: set[str] = set()
    for src in sources:
        candidates: list[tuple[float, VaultItem, str]] = []
        for tgt in targets:
            if not can_merge(src, tgt):
                continue
            shared = sorted(set(passkey_domains(src)) & set(passkey_domains(tgt)))
            su, tu = passkey_username(src).lower(), tgt.username.strip().lower()
            conf = 0.95 if su and su == tu else 0.8
            candidates.append((conf, tgt, shared[0]))
        if not candidates:
            continue
        candidates.sort(key=lambda c: -c[0])
        best = candidates[0]
        if len(candidates) > 1 and candidates[1][0] == best[0]:
            continue  # ambiguous: leave it to a manual merge
        if best[1].key in used_targets:
            continue
        used_targets.add(best[1].key)
        reason = (
            tr("Same username on {dom}").format(dom=best[2])
            if best[0] >= 0.95
            else tr("Same website {dom}, one username is empty").format(dom=best[2])
        )
        out.append(MergeSuggestion(src.key, best[1].key, best[2], best[0], reason))
    return out


def apply_merge(source_raw: dict[str, Any], target_raw: dict[str, Any]) -> None:
    """Copy the passkey (unchanged), missing URIs and a missing username into the target."""
    s_login = source_raw.get("login") if isinstance(source_raw.get("login"), dict) else {}
    t_login = target_raw.get("login")
    if not isinstance(t_login, dict):
        t_login = {}
        target_raw["login"] = t_login
    t_login["fido2Credentials"] = copy.deepcopy(s_login.get("fido2Credentials") or [])
    t_uris = t_login.get("uris") if isinstance(t_login.get("uris"), list) else []
    have = {normalize_uri(u.get("uri", "")) for u in t_uris if isinstance(u, dict)}
    for u in s_login.get("uris") or []:
        if isinstance(u, dict) and isinstance(u.get("uri"), str) and normalize_uri(u["uri"]) not in have:
            t_uris.append(copy.deepcopy(u))
            have.add(normalize_uri(u["uri"]))
    if t_uris:
        t_login["uris"] = t_uris
    if not (isinstance(t_login.get("username"), str) and t_login["username"].strip()):
        name = s_login.get("username")
        if not (isinstance(name, str) and name.strip()):
            creds = s_login.get("fido2Credentials") or []
            name = creds[0].get("userName") if creds and isinstance(creds[0], dict) else None
        if isinstance(name, str) and name.strip():
            t_login["username"] = name.strip()
