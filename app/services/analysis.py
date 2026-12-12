"""Runs every analysis engine over a vault and bundles the results."""

from __future__ import annotations

import time
from dataclasses import dataclass, field

from app.core.categorizer import Categorizer, CategoryResult
from app.core.duplicate_detector import DuplicateDetector, DuplicateGroup
from app.core.merger import MergeSuggestion, suggest_merges
from app.core.passkey_detector import PasskeyReport, detect_passkeys
from app.core.renamer import RenameSuggestion, suggest_renames
from app.i18n import tr
from app.models.vault import ItemType, Vault


@dataclass
class AnalysisResult:
    categories: dict[str, CategoryResult] = field(default_factory=dict)
    duplicates: list[DuplicateGroup] = field(default_factory=list)
    passkeys: PasskeyReport = field(default_factory=PasskeyReport)
    renames: list[RenameSuggestion] = field(default_factory=list)
    merges: list[MergeSuggestion] = field(default_factory=list)
    timings: dict[str, float] = field(default_factory=dict)

    def duplicate_keys(self) -> set[str]:
        cache = self.__dict__.get("_dup_cache")
        if cache is None or cache[0] is not self.duplicates:
            cache = (self.duplicates, {k for g in self.duplicates for k in g.item_keys})
            self.__dict__["_dup_cache"] = cache
        return cache[1]

    def uncategorized_count(self) -> int:
        return sum(1 for r in self.categories.values() if r.is_uncategorized)

    def category_counts(self) -> dict[str, int]:
        out: dict[str, int] = {}
        for r in self.categories.values():
            out[r.category] = out.get(r.category, 0) + 1
        return out


@dataclass
class VaultStats:
    total: int
    logins: int
    notes: int
    cards: int
    identities: int
    other_types: int
    passkeys: int
    passkey_items: int
    duplicate_groups: int
    duplicate_items: int
    uncategorized: int

    def pct(self, n: int) -> float:
        return (100.0 * n / self.total) if self.total else 0.0


def compute_stats(vault: Vault | None, analysis: AnalysisResult | None) -> VaultStats:
    if vault is None:
        return VaultStats(0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0)
    c = vault.count_by_type()
    a = analysis or AnalysisResult()
    return VaultStats(
        total=len(vault.items),
        logins=c[ItemType.LOGIN],
        notes=c[ItemType.SECURE_NOTE],
        cards=c[ItemType.CARD],
        identities=c[ItemType.IDENTITY],
        other_types=c[ItemType.SSH_KEY] + c[ItemType.UNKNOWN],
        passkeys=len(a.passkeys.passkeys),
        passkey_items=len(a.passkeys.item_keys),
        duplicate_groups=len(a.duplicates),
        duplicate_items=len(a.duplicate_keys()),
        uncategorized=a.uncategorized_count(),
    )


def analyze(
    vault: Vault, categorizer: Categorizer | None = None, similarity_threshold: float = 0.88, progress=None
) -> AnalysisResult:
    categorizer = categorizer or Categorizer()
    res = AnalysisResult()

    def step(name: str, pct: int, fn):
        t0 = time.perf_counter()
        if progress:
            progress(pct, name)
        out = fn()
        res.timings[name] = round(time.perf_counter() - t0, 4)
        return out

    res.categories = step(tr("Categorizing"), 40, lambda: categorizer.categorize_all(vault.items))
    res.duplicates = step(
        tr("Scanning duplicates"), 60, lambda: DuplicateDetector(similarity_threshold).detect(vault.items)
    )
    res.passkeys = step(tr("Detecting passkeys"), 80, lambda: detect_passkeys(vault.items))
    res.renames = step(tr("Suggesting names"), 90, lambda: suggest_renames(vault.items))
    res.merges = step(tr("Finding passkeys to merge"), 95, lambda: suggest_merges(vault))
    if progress:
        progress(100, tr("Done"))
    return res
