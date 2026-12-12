"""Bitwarden-compatible JSON exporter.

* Works on a deep copy of the original raw export - unrelated data (passwords,
  TOTP, notes, URIs, custom fields, passkeys, unknown fields, ids) is carried
  over byte-for-byte at the JSON value level.
* Applies ONLY approved changes.
* Never writes to the source file; writes atomically via a temp file.
"""

from __future__ import annotations

import copy
import json
import logging
import os
import uuid
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any

from app.core.importer import parse_document
from app.core.merger import apply_merge, merge_blockers
from app.core.review_manager import ChangeAction, ChangeStatus, ProposedChange
from app.i18n import tr
from app.models.vault import Vault
from app.utils.safe_io import atomic_write_text, same_file

log = logging.getLogger(__name__)


class ExportError(Exception):
    pass


@dataclass
class ExportOptions:
    categories_as_folders: bool = True
    category_folder_prefix: str = ""
    write_report: bool = True


@dataclass
class ExportResult:
    document: dict[str, Any]
    renamed: int = 0
    moved: int = 0
    categorized: int = 0
    deleted: int = 0
    merged: int = 0
    folders_created: list[str] = field(default_factory=list)
    skipped: list[str] = field(default_factory=list)
    output_path: str | None = None
    report_path: str | None = None
    item_count_before: int = 0
    item_count_after: int = 0

    @property
    def applied(self) -> int:
        return self.renamed + self.moved + self.categorized + self.deleted + self.merged


def build_export(
    vault: Vault, changes: list[ProposedChange], options: ExportOptions | None = None
) -> ExportResult:
    """Return a new export document with approved changes applied."""
    options = options or ExportOptions()
    doc = copy.deepcopy(vault.raw)
    items: list[Any] = doc["items"]
    result = ExportResult(document=doc, item_count_before=len(items))
    approved = [c for c in changes if c.status is ChangeStatus.APPROVED]
    key_to_index = {it.key: it.index for it in vault.items}

    has_folders = isinstance(doc.get("folders"), list) or not vault.is_organization_export
    folder_ids: dict[str, str] = {}
    if isinstance(doc.get("folders"), list):
        for f in doc["folders"]:
            if isinstance(f, dict) and isinstance(f.get("name"), str) and isinstance(f.get("id"), str):
                folder_ids.setdefault(f["name"], f["id"])

    def ensure_folder(name: str) -> str | None:
        name = name.strip()
        if not name:
            return None
        if name in folder_ids:
            return folder_ids[name]
        if not isinstance(doc.get("folders"), list):
            doc["folders"] = []
        fid = str(uuid.uuid4())
        doc["folders"].append({"id": fid, "name": name})
        folder_ids[name] = fid
        result.folders_created.append(name)
        return fid

    explicit_moves = {c.item_key for c in approved if c.action is ChangeAction.MOVE_FOLDER}
    to_delete: set[int] = set()
    deleted_by_user = {
        key_to_index[c.item_key]
        for c in approved
        if c.action is ChangeAction.DELETE and c.item_key in key_to_index
    }
    merged_targets: set[str] = set()
    merged_sources: set[int] = set()

    for c in sorted(approved, key=lambda c: c.change_id):
        idx = key_to_index.get(c.item_key)
        if idx is None or idx >= len(items) or not isinstance(items[idx], dict):
            result.skipped.append(f"#{c.change_id}: " + tr("item not found"))
            continue
        item = items[idx]
        if c.action is ChangeAction.RENAME:
            item["name"] = c.proposed
            result.renamed += 1
        elif c.action is ChangeAction.MOVE_FOLDER:
            if not has_folders:
                result.skipped.append(
                    f"#{c.change_id}: " + tr("organization exports use collections, not folders")
                )
                continue
            item["folderId"] = ensure_folder(c.proposed)
            result.moved += 1
        elif c.action is ChangeAction.CHANGE_CATEGORY:
            if not options.categories_as_folders:
                result.skipped.append(
                    f"#{c.change_id}: " + tr("category kept as app metadata (categories-as-folders off)")
                )
                continue
            if c.item_key in explicit_moves:
                result.skipped.append(
                    f"#{c.change_id}: " + tr("explicit folder move takes precedence over category")
                )
                continue
            if not has_folders:
                result.skipped.append(
                    f"#{c.change_id}: " + tr("organization exports use collections, not folders")
                )
                continue
            item["folderId"] = ensure_folder(options.category_folder_prefix + tr(c.proposed))
            result.categorized += 1
        elif c.action is ChangeAction.DELETE:
            to_delete.add(idx)
        elif c.action is ChangeAction.MERGE:
            reason = _merge_skip_reason(vault, c, key_to_index, deleted_by_user, merged_targets, items)
            if reason:
                result.skipped.append(f"#{c.change_id}: " + reason)
                continue
            target_idx = key_to_index[c.target_key]
            apply_merge(item, items[target_idx])
            merged_targets.add(c.target_key)
            merged_sources.add(idx)
            result.merged += 1

    removed = to_delete | merged_sources
    if removed:
        doc["items"] = [it for i, it in enumerate(items) if i not in removed]
        result.deleted = len(to_delete - merged_sources)
    result.item_count_after = len(doc["items"])
    validate_export(doc)
    return result


def _merge_skip_reason(
    vault: Vault,
    c: ProposedChange,
    key_to_index: dict[str, int],
    deleted_by_user: set[int],
    merged_targets: set[str],
    items: list[Any],
) -> str:
    """Re-check a merge at export time; return why it must be skipped (or "")."""
    src, tgt = vault.item_by_key(c.item_key), vault.item_by_key(c.target_key)
    if src is None or tgt is None or c.target_key not in key_to_index:
        return tr("merge target not found")
    t_idx = key_to_index[c.target_key]
    if t_idx >= len(items) or not isinstance(items[t_idx], dict):
        return tr("merge target not found")
    if t_idx in deleted_by_user:
        return tr("the merge target is marked for deletion")
    if c.target_key in merged_targets:
        return tr("the merge target already received a passkey")
    blockers = merge_blockers(src, tgt)
    return "; ".join(blockers)


def validate_export(doc: dict[str, Any]) -> None:
    """Re-validate the produced document with the importer's validator."""
    try:
        parse_document(doc)
    except Exception as exc:
        raise ExportError(tr("Export validation failed: {e}").format(e=exc)) from exc
    folder_ids = {f.get("id") for f in doc.get("folders") or [] if isinstance(f, dict)}
    if "folders" in doc:
        for it in doc["items"]:
            fid = it.get("folderId")
            if fid and fid not in folder_ids:
                raise ExportError(tr("Export validation failed: item references a missing folder."))


def serialize(doc: dict[str, Any]) -> str:
    return json.dumps(doc, indent=2, ensure_ascii=False) + "\n"


def write_export(
    vault: Vault,
    changes: list[ProposedChange],
    output_path: str | os.PathLike[str],
    options: ExportOptions | None = None,
) -> ExportResult:
    options = options or ExportOptions()
    out = Path(output_path)
    if vault.source_path and same_file(vault.source_path, out):
        raise ExportError(tr("Refusing to overwrite the original vault file. Choose a new file name."))
    result = build_export(vault, changes, options)
    atomic_write_text(out, serialize(result.document))
    # Verify what landed on disk round-trips.
    with open(out, encoding="utf-8") as fh:
        if json.load(fh) != result.document:
            raise ExportError(tr("Export verification failed: written file differs."))
    result.output_path = str(out)
    if options.write_report:
        report = out.with_name(out.stem + "_report.md")
        if vault.source_path and same_file(vault.source_path, report):
            raise ExportError(tr("Refusing to overwrite the original vault file."))
        atomic_write_text(report, summary_report(vault, changes, result))
        result.report_path = str(report)
    log.info("Export written: %d items, %d changes applied", result.item_count_after, result.applied)
    return result


def summary_report(vault: Vault, changes: list[ProposedChange], result: ExportResult) -> str:
    """Markdown summary. Contains item names and change values only - no secrets."""
    lines = [
        "# Bitwarden Organizer - " + tr("Export Summary"),
        "",
        tr("Generated: {t}").format(t=datetime.now().isoformat(timespec="seconds")),
        tr("Source file: {name}").format(name=Path(vault.source_path).name if vault.source_path else "-"),
        tr("Output file: {name}").format(name=Path(result.output_path).name if result.output_path else "-"),
        "",
        f"| {tr('Metric')} | {tr('Value')} |",
        "|---|---|",
        f"| {tr('Items before')} | {result.item_count_before} |",
        f"| {tr('Items after')} | {result.item_count_after} |",
        f"| {tr('Renamed')} | {result.renamed} |",
        f"| {tr('Moved to folder')} | {result.moved} |",
        f"| {tr('Categorised (as folder)')} | {result.categorized} |",
        f"| {tr('Deleted')} | {result.deleted} |",
        f"| {tr('Merged (passkey moved)')} | {result.merged} |",
        f"| {tr('Folders created')} | {len(result.folders_created)} |",
        f"| {tr('Pending (not applied)')} | {sum(c.status is ChangeStatus.PENDING for c in changes)} |",
        f"| {tr('Rejected (not applied)')} | {sum(c.status is ChangeStatus.REJECTED for c in changes)} |",
        "",
        "## " + tr("Applied changes"),
        "",
    ]
    applied = [c for c in changes if c.status is ChangeStatus.APPROVED]
    if not applied:
        lines.append("_" + tr("No approved changes - the export is identical to the source data.") + "_")
    for c in sorted(applied, key=lambda c: c.change_id):
        lines.append(
            f"- **{tr(c.action.value)}** - {c.item_name or tr('(unnamed)')}: "
            f"`{c.original or '-'}` -> `{c.proposed or '-'}`"
        )
    if result.skipped:
        lines += ["", "## " + tr("Skipped"), ""] + [f"- {s}" for s in result.skipped]
    lines += [
        "",
        tr(
            "Passwords, TOTP secrets, notes, custom fields and passkeys were preserved "
            "unchanged and are not included in this report."
        ),
        "",
    ]
    return "\n".join(lines)
