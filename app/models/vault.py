"""Read-only view models over a raw Bitwarden JSON export.

The raw export dictionary is kept untouched. ``VaultItem`` exposes only the
non-secret attributes the UI and analysis engines need. Password, TOTP,
card numbers, notes content and passkey key material are intentionally NOT
copied into model attributes.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import IntEnum
from typing import Any

from app.core.domains import extract_host, registrable_domain


class ItemType(IntEnum):
    LOGIN = 1
    SECURE_NOTE = 2
    CARD = 3
    IDENTITY = 4
    SSH_KEY = 5
    UNKNOWN = 0

    @classmethod
    def from_raw(cls, value: Any) -> ItemType:
        try:
            return cls(int(value))
        except (TypeError, ValueError):
            return cls.UNKNOWN

    @property
    def label(self) -> str:
        return {
            ItemType.LOGIN: "Login",
            ItemType.SECURE_NOTE: "Secure Note",
            ItemType.CARD: "Card",
            ItemType.IDENTITY: "Identity",
            ItemType.SSH_KEY: "SSH Key",
            ItemType.UNKNOWN: "Unknown",
        }[self]


@dataclass
class Folder:
    id: str
    name: str


@dataclass
class VaultItem:
    """Non-sensitive projection of one Bitwarden item."""

    key: str  # stable internal key (Bitwarden id, or index-based fallback)
    index: int  # position in the raw ``items`` array
    id: str | None
    name: str
    type: ItemType
    raw_type: Any
    username: str
    uris: list[str]
    folder_id: str | None
    folder_name: str
    organization_id: str | None
    collection_ids: list[str]
    favorite: bool
    has_password: bool
    has_totp: bool
    has_notes: bool
    custom_field_names: list[str]
    attachment_count: int
    fido2_credentials: list[dict[str, Any]] = field(default_factory=list)
    revision_date: str = ""
    creation_date: str = ""
    deleted: bool = False

    @property
    def hosts(self) -> list[str]:
        out: list[str] = []
        for uri in self.uris:
            host = extract_host(uri)
            if host and host not in out:
                out.append(host)
        return out

    @property
    def domains(self) -> list[str]:
        out: list[str] = []
        for host in self.hosts:
            dom = registrable_domain(host)
            if dom and dom not in out:
                out.append(dom)
        return out

    @property
    def primary_domain(self) -> str:
        doms = self.domains
        return doms[0] if doms else ""

    @property
    def website(self) -> str:
        hosts = self.hosts
        return hosts[0] if hosts else ""

    @property
    def has_passkey(self) -> bool:
        return bool(self.fido2_credentials)


@dataclass
class Vault:
    """A parsed Bitwarden export together with its untouched raw data."""

    raw: dict[str, Any]
    items: list[VaultItem]
    folders: list[Folder]
    source_path: str | None = None
    is_organization_export: bool = False
    warnings: list[str] = field(default_factory=list)

    def folder_name(self, folder_id: str | None) -> str:
        if not folder_id:
            return ""
        for f in self.folders:
            if f.id == folder_id:
                return f.name
        return ""

    def item_by_key(self, key: str) -> VaultItem | None:
        return self._index().get(key)

    def _index(self) -> dict[str, VaultItem]:
        cache = getattr(self, "_key_cache", None)
        if cache is None or len(cache) != len(self.items):
            cache = {it.key: it for it in self.items}
            object.__setattr__(self, "_key_cache", cache)
        return cache

    def count_by_type(self) -> dict[ItemType, int]:
        counts = dict.fromkeys(ItemType, 0)
        for it in self.items:
            counts[it.type] += 1
        return counts

    @property
    def folder_names(self) -> list[str]:
        return sorted({f.name for f in self.folders if f.name}, key=str.lower)
