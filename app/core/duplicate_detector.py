"""Duplicate detection based on non-secret attributes only.

Compared signals: normalised URIs, username, item name, username + domain and
Bitwarden item ids. Passwords are never read or compared.
"""

from __future__ import annotations

import re
from collections import defaultdict
from dataclasses import dataclass, field
from difflib import SequenceMatcher
from enum import Enum

from app.core.domains import normalize_uri
from app.i18n import tr
from app.models.vault import VaultItem


class DuplicateKind(str, Enum):
    EXACT = "Exact"
    LIKELY = "Likely"
    SIMILAR = "Similar name"


_KIND_RANK = {DuplicateKind.EXACT: 3, DuplicateKind.LIKELY: 2, DuplicateKind.SIMILAR: 1}


@dataclass
class DuplicateGroup:
    group_id: int
    kind: DuplicateKind
    confidence: float
    reason: str
    item_keys: list[str] = field(default_factory=list)


def _norm_name(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", (name or "").lower()).strip()


def _norm_user(username: str) -> str:
    return (username or "").strip().lower()


class _UnionFind:
    def __init__(self) -> None:
        self.parent: dict[str, str] = {}

    def find(self, x: str) -> str:
        self.parent.setdefault(x, x)
        while self.parent[x] != x:
            self.parent[x] = self.parent[self.parent[x]]
            x = self.parent[x]
        return x

    def union(self, a: str, b: str) -> None:
        ra, rb = self.find(a), self.find(b)
        if ra != rb:
            self.parent[rb] = ra


class DuplicateDetector:
    def __init__(self, similarity_threshold: float = 0.88, max_block: int = 400) -> None:
        self.similarity_threshold = similarity_threshold
        self.max_block = max_block

    def detect(self, items: list[VaultItem]) -> list[DuplicateGroup]:
        uf = _UnionFind()
        # best (kind, confidence, reason) per pair-root is tracked per edge
        edges: list[tuple[str, str, DuplicateKind, float, str]] = []
        active = [it for it in items if not it.deleted]

        # 1) Duplicate Bitwarden ids (corrupt/merged exports)
        by_id: dict[str, list[VaultItem]] = defaultdict(list)
        for it in active:
            if it.id:
                by_id[it.id].append(it)
        for group in by_id.values():
            for other in group[1:]:
                edges.append((group[0].key, other.key, DuplicateKind.EXACT, 1.0, tr("Same item id")))

        # 2) Exact: same type + name + username + URI set
        exact: dict[tuple, list[VaultItem]] = defaultdict(list)
        for it in active:
            uris = tuple(sorted({normalize_uri(u) for u in it.uris}))
            exact[(int(it.type), _norm_name(it.name), _norm_user(it.username), uris)].append(it)
        for (_, name, user, uris), group in exact.items():
            if len(group) > 1 and (name or user or uris):
                for other in group[1:]:
                    edges.append(
                        (
                            group[0].key,
                            other.key,
                            DuplicateKind.EXACT,
                            1.0,
                            tr("Same name, username and website"),
                        )
                    )

        # 3) Likely: same username + same registrable domain, or same username + URI
        likely: dict[tuple[str, str], list[VaultItem]] = defaultdict(list)
        for it in active:
            user = _norm_user(it.username)
            if not user:
                continue
            for dom in it.domains:
                likely[(user, dom)].append(it)
        for (_, dom), group in likely.items():
            uniq = list({g.key: g for g in group}.values())
            if len(uniq) > 1:
                for other in uniq[1:]:
                    edges.append(
                        (
                            uniq[0].key,
                            other.key,
                            DuplicateKind.LIKELY,
                            0.85,
                            tr("Same username on {dom}").format(dom=dom),
                        )
                    )

        # 4) Similar names (blocked by first 3 chars to stay O(n * block))
        blocks: dict[str, list[VaultItem]] = defaultdict(list)
        for it in active:
            n = _norm_name(it.name).replace(" ", "")
            if len(n) >= 3:
                blocks[n[:3]].append(it)
        for block in blocks.values():
            if len(block) < 2:
                continue
            block = block[: self.max_block]
            for i in range(len(block)):
                a = block[i]
                na = _norm_name(a.name)
                for j in range(i + 1, len(block)):
                    b = block[j]
                    if a.type != b.type:
                        continue
                    ua, ub = _norm_user(a.username), _norm_user(b.username)
                    if ua and ub and ua != ub:
                        continue  # different accounts on purpose
                    if a.domains and b.domains and not set(a.domains) & set(b.domains):
                        continue
                    nb = _norm_name(b.name)
                    ratio = 1.0 if na == nb else SequenceMatcher(None, na, nb).ratio()
                    if ratio >= self.similarity_threshold:
                        edges.append(
                            (
                                a.key,
                                b.key,
                                DuplicateKind.SIMILAR,
                                round(0.5 + 0.2 * ratio, 2),
                                tr("Similar item names"),
                            )
                        )

        for a, b, *_ in edges:
            uf.union(a, b)

        groups: dict[str, DuplicateGroup] = {}
        order = {it.key: i for i, it in enumerate(items)}
        for a, b, kind, conf, reason in edges:
            root = uf.find(a)
            g = groups.get(root)
            if g is None:
                g = groups[root] = DuplicateGroup(0, kind, conf, reason)
            elif (_KIND_RANK[kind], conf) > (_KIND_RANK[g.kind], g.confidence):
                g.kind, g.confidence, g.reason = kind, conf, reason
            for k in (a, b):
                if k not in g.item_keys:
                    g.item_keys.append(k)

        result = sorted(
            groups.values(),
            key=lambda g: (-_KIND_RANK[g.kind], -g.confidence, min(order.get(k, 0) for k in g.item_keys)),
        )
        for i, g in enumerate(result, start=1):
            g.group_id = i
            g.item_keys.sort(key=lambda k: order.get(k, 0))
        return result
