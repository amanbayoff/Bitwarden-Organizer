"""Central application state shared by all pages."""

from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import datetime

from PySide6.QtCore import QObject, Signal

from app.core.categorizer import Categorizer, CategoryResult
from app.core.exporter import ExportOptions, ExportResult, write_export
from app.core.importer import load_file
from app.core.merger import merge_blockers
from app.core.review_manager import ChangeAction, ChangeStatus, ProposedChange, ReviewError, ReviewManager
from app.i18n import tr
from app.models.vault import Vault, VaultItem
from app.services.analysis import AnalysisResult, analyze, compute_stats
from app.services.settings_store import Settings, SettingsStore

log = logging.getLogger(__name__)


@dataclass
class Activity:
    when: datetime
    title: str
    detail: str
    kind: str = "info"  # info | success | warning | error


class AppState(QObject):
    vault_changed = Signal()
    review_changed = Signal()
    activity_changed = Signal()
    settings_changed = Signal()
    navigate = Signal(str)

    def __init__(self, store: SettingsStore | None = None) -> None:
        super().__init__()
        self.store = store or SettingsStore()
        self.settings: Settings = self.store.load()
        self.vault: Vault | None = None
        self.analysis: AnalysisResult | None = None
        self.review = ReviewManager()
        self.activities: list[Activity] = []
        self.last_export: ExportResult | None = None

    # ------------------------------------------------------------ helpers
    def categorizer(self) -> Categorizer:
        return Categorizer(self.settings.category_objects())

    def stats(self):
        return compute_stats(self.vault, self.analysis)

    def add_activity(self, title: str, detail: str = "", kind: str = "info") -> None:
        self.activities.insert(0, Activity(datetime.now(), title, detail, kind))
        del self.activities[200:]
        self.activity_changed.emit()

    @property
    def has_vault(self) -> bool:
        return self.vault is not None

    # -------------------------------------------------------- background jobs
    def import_job(self, path: str, progress=None) -> tuple[Vault, AnalysisResult]:
        """Pure function run in a worker thread: load + analyse."""
        if progress:
            progress(10, tr("Reading file"))
        vault = load_file(path, max_bytes=self.settings.max_file_mb * 1024 * 1024)
        if progress:
            progress(30, tr("Validating"))
        analysis = analyze(vault, self.categorizer(), self.settings.similarity_threshold, progress)
        return vault, analysis

    def export_job(self, path: str, progress=None) -> ExportResult:
        if self.vault is None:
            raise RuntimeError(tr("No vault loaded"))
        if progress:
            progress(30, tr("Applying approved changes"))
        opts = ExportOptions(
            self.settings.categories_as_folders,
            self.settings.category_folder_prefix,
            self.settings.write_report,
        )
        result = write_export(self.vault, self.review.changes, path, opts)
        if progress:
            progress(100, tr("Done"))
        return result

    # ------------------------------------------------------------- mutations
    def set_vault(self, vault: Vault, analysis: AnalysisResult) -> None:
        self.vault, self.analysis = vault, analysis
        self.review.clear()
        s = self.stats()
        # Added oldest-first so the newest entry ("Import completed") is on top.
        for w in vault.warnings[:5]:
            self.add_activity(tr("Import warning"), w, "warning")
        self.add_activity(
            tr("Passkey scan completed"), tr("Passkeys detected: {n}").format(n=s.passkeys), "info"
        )
        self.add_activity(
            tr("Duplicate scan completed"),
            tr("Potential duplicate groups found: {n}").format(n=s.duplicate_groups),
            "info",
        )
        cats = len([c for c, n in analysis.category_counts().items() if n])
        self.add_activity(
            tr("Categorization finished"),
            tr("Categories used: {c}, uncategorized: {u}").format(c=cats, u=s.uncategorized),
            "success",
        )
        self.add_activity(
            tr("Import completed"), tr("Items loaded successfully: {n}").format(n=s.total), "success"
        )
        self.vault_changed.emit()
        self.review_changed.emit()

    def reanalyze(self) -> None:
        if self.vault is None:
            return
        self.analysis = analyze(self.vault, self.categorizer(), self.settings.similarity_threshold)
        self.add_activity(tr("Analysis refreshed"), tr("Rules and thresholds re-applied"), "info")
        self.vault_changed.emit()

    def update_settings(self, settings: Settings) -> None:
        self.settings = settings.validated()
        self.store.save(self.settings)
        self.add_activity(tr("Settings saved"), "", "success")
        self.settings_changed.emit()
        self.reanalyze()

    def propose(
        self, item: VaultItem, action: ChangeAction, original: str, proposed: str, source: str
    ) -> ProposedChange:
        change = self.review.propose(item.key, item.name, action, original, proposed, source)
        self.review_changed.emit()
        return change

    def propose_merge(self, source: VaultItem, target: VaultItem, origin: str) -> ProposedChange:
        """Propose moving the passkey of ``source`` into ``target`` (source is then removed)."""
        blockers = merge_blockers(source, target)
        if blockers:
            raise ReviewError("\n".join(blockers))
        change = self.review.propose(
            source.key,
            source.name,
            ChangeAction.MERGE,
            source.name or tr("(unnamed)"),
            target.name or tr("(unnamed)"),
            origin,
            target_key=target.key,
        )
        self.review_changed.emit()
        return change

    def review_updated(self) -> None:
        self.review_changed.emit()

    # --------------------------------------------------------------- queries
    def category_of(self, item: VaultItem) -> CategoryResult:
        ch = self.review.find(item.key, ChangeAction.CHANGE_CATEGORY)
        if ch is not None and ch.status is not ChangeStatus.REJECTED:
            return CategoryResult(
                ch.proposed, 1.0, tr("Manual ({status})").format(status=tr(ch.status.value).lower())
            )
        if self.analysis and item.key in self.analysis.categories:
            return self.analysis.categories[item.key]
        return CategoryResult("Other", 0.0, tr("Not analysed"))

    def item_status(self, item: VaultItem) -> str:
        if (
            self.review.find(item.key, ChangeAction.DELETE)
            and self.review.find(item.key, ChangeAction.DELETE).status is not ChangeStatus.REJECTED
        ):
            return "Marked for deletion"
        if item.key in self.review.keys_with_pending():
            return "Change proposed"
        a = self.analysis
        if a and item.key in a.passkeys.item_keys:
            return "Passkey"
        if a and item.key in a.duplicate_keys():
            return "Duplicate"
        cat = self.category_of(item)
        if cat.is_uncategorized:
            return "Uncategorized"
        if cat.confidence < self.settings.confidence_threshold:
            return "Suggestion"
        return "OK"

    def folder_display(self, item: VaultItem) -> str:
        return item.folder_name or tr("No Folder")
