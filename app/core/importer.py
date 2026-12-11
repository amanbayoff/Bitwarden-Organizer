"""Bitwarden JSON export importer and validator.

Supports the unencrypted Bitwarden JSON export format (individual vault and
organization exports)::

    {
      "encrypted": false,
      "folders": [{"id": "...", "name": "..."}],          # individual export
      "collections": [{"id": "...", "name": "..."}],      # organization export
      "items": [
        {"id": "...", "type": 1, "name": "...", "folderId": "...",
         "login": {"username": "...", "password": "...", "totp": "...",
                   "uris": [{"match": null, "uri": "..."}],
                   "fido2Credentials": [...]},
         "secureNote": {"type": 0}, "card": {...}, "identity": {...},
         "fields": [...], "attachments": [...], ...}
      ]
    }

The raw dictionary is never mutated. Unknown fields are preserved because the
exporter works from a deep copy of the original raw document.
"""

from __future__ import annotations

import json
import logging
import os
from pathlib import Path
from typing import Any

from app.i18n import tr
from app.models.vault import Folder, ItemType, Vault, VaultItem

log = logging.getLogger(__name__)

DEFAULT_MAX_BYTES = 512 * 1024 * 1024  # 512 MiB safety limit


class ImportErrorBW(Exception):
    """Raised when a file cannot be imported as a Bitwarden JSON export."""


def load_file(path: str | os.PathLike[str], max_bytes: int = DEFAULT_MAX_BYTES) -> Vault:
    """Read and parse a Bitwarden JSON export from disk (read-only)."""
    p = Path(path)
    if not p.exists():
        raise ImportErrorBW(tr("File not found: {name}").format(name=p.name))
    if not p.is_file():
        raise ImportErrorBW(tr("Not a file: {name}").format(name=p.name))
    size = p.stat().st_size
    if size == 0:
        raise ImportErrorBW(tr("The selected file is empty."))
    if size > max_bytes:
        raise ImportErrorBW(
            tr("The file is too large ({size} MiB). Limit is {limit} MiB.").format(
                size=size // (1024 * 1024), limit=max_bytes // (1024 * 1024)
            )
        )
    with open(p, "rb") as fh:  # read-only; the source file is never written
        data = fh.read()
    vault = parse_bytes(data)
    vault.source_path = str(p.resolve())
    log.info("Imported vault: %d items, %d folders", len(vault.items), len(vault.folders))
    return vault


def parse_bytes(data: bytes) -> Vault:
    try:
        text = data.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise ImportErrorBW(tr("The file is not valid UTF-8 text.")) from exc
    return parse_text(text)


def parse_text(text: str) -> Vault:
    if not text or not text.strip():
        raise ImportErrorBW(tr("The selected file is empty."))
    try:
        raw = json.loads(text)
    except json.JSONDecodeError as exc:
        raise ImportErrorBW(
            tr("Invalid JSON (line {line}, column {col}).").format(line=exc.lineno, col=exc.colno)
        ) from None
    return parse_document(raw)


def validate_document(raw: Any) -> list[str]:
    """Validate structure; return non-fatal warnings or raise ImportErrorBW."""
    if not isinstance(raw, dict):
        raise ImportErrorBW(tr("Not a Bitwarden export: top-level JSON must be an object."))
    if raw.get("encrypted") is True:
        raise ImportErrorBW(
            tr(
                "This is an encrypted Bitwarden export. Please export your vault "
                "as unencrypted JSON (File > Export vault > .json) and keep the "
                "file in a safe location."
            )
        )
    if "items" not in raw:
        raise ImportErrorBW(tr("Not a Bitwarden export: the 'items' list is missing."))
    if not isinstance(raw["items"], list):
        raise ImportErrorBW(tr("Not a Bitwarden export: 'items' must be a list."))
    warnings: list[str] = []
    for key in ("folders", "collections"):
        if key in raw and raw[key] is not None and not isinstance(raw[key], list):
            raise ImportErrorBW(tr("Invalid export: '{key}' must be a list.").format(key=key))
    seen: set[str] = set()
    for i, item in enumerate(raw["items"]):
        if not isinstance(item, dict):
            raise ImportErrorBW(tr("Invalid export: item #{n} is not an object.").format(n=i + 1))
        t = item.get("type")
        if ItemType.from_raw(t) is ItemType.UNKNOWN:
            warnings.append(
                tr("Item #{n} has an unknown type ({t}); it will be preserved.").format(n=i + 1, t=repr(t))
            )
        iid = item.get("id")
        if isinstance(iid, str) and iid:
            if iid in seen:
                warnings.append(tr("Duplicate item id found at item #{n}.").format(n=i + 1))
            seen.add(iid)
        login = item.get("login")
        if login is not None and not isinstance(login, dict):
            warnings.append(tr("Item #{n} has a malformed 'login' section.").format(n=i + 1))
    return warnings


def _str(value: Any) -> str:
    return value if isinstance(value, str) else ""


def _list(value: Any) -> list[Any]:
    return value if isinstance(value, list) else []


def parse_document(raw: Any) -> Vault:
    warnings = validate_document(raw)
    folders: list[Folder] = []
    for f in _list(raw.get("folders")):
        if isinstance(f, dict) and isinstance(f.get("id"), str):
            folders.append(Folder(id=f["id"], name=_str(f.get("name"))))
    folder_map = {f.id: f.name for f in folders}
    is_org = "collections" in raw and "folders" not in raw

    items: list[VaultItem] = []
    used_keys: set[str] = set()
    for idx, it in enumerate(raw["items"]):
        items.append(_build_item(it, idx, folder_map, used_keys))
    return Vault(raw=raw, items=items, folders=folders, is_organization_export=is_org, warnings=warnings)


def _build_item(it: dict[str, Any], idx: int, folder_map: dict[str, str], used_keys: set[str]) -> VaultItem:
    iid = it.get("id") if isinstance(it.get("id"), str) and it.get("id") else None
    key = iid if iid and iid not in used_keys else f"__index_{idx}"
    used_keys.add(key)
    itype = ItemType.from_raw(it.get("type"))
    login = it.get("login") if isinstance(it.get("login"), dict) else {}
    uris = []
    for u in _list(login.get("uris")):
        if isinstance(u, dict) and isinstance(u.get("uri"), str) and u["uri"].strip():
            uris.append(u["uri"].strip())
    fido = [c for c in _list(login.get("fido2Credentials")) if isinstance(c, dict)]
    # Keep raw fido2 entries that are not dicts visible to the passkey detector.
    if any(not isinstance(c, dict) for c in _list(login.get("fido2Credentials"))):
        fido.append({"__malformed__": True})
    folder_id = it.get("folderId") if isinstance(it.get("folderId"), str) else None
    fields = [f for f in _list(it.get("fields")) if isinstance(f, dict)]
    return VaultItem(
        key=key,
        index=idx,
        id=iid,
        name=_str(it.get("name")),
        type=itype,
        raw_type=it.get("type"),
        username=_str(login.get("username")),
        uris=uris,
        folder_id=folder_id,
        folder_name=folder_map.get(folder_id or "", ""),
        organization_id=it.get("organizationId") if isinstance(it.get("organizationId"), str) else None,
        collection_ids=[c for c in _list(it.get("collectionIds")) if isinstance(c, str)],
        favorite=bool(it.get("favorite")),
        has_password=bool(_str(login.get("password"))),
        has_totp=bool(_str(login.get("totp"))),
        has_notes=bool(_str(it.get("notes"))),
        custom_field_names=[_str(f.get("name")) for f in fields],
        attachment_count=len(_list(it.get("attachments"))),
        fido2_credentials=fido,
        revision_date=_str(it.get("revisionDate")),
        creation_date=_str(it.get("creationDate")),
        deleted=bool(it.get("deletedDate")),
    )
