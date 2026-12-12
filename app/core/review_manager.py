"""Review & approval workflow for proposed vault changes.

Nothing proposed here touches the raw vault. The exporter applies only changes
whose status is APPROVED.
"""

from __future__ import annotations

import itertools
from dataclasses import dataclass, replace
from enum import Enum

from app.i18n import tr


class ChangeAction(str, Enum):
    RENAME = "Rename"
    MOVE_FOLDER = "Move to Folder"
    CHANGE_CATEGORY = "Change Category"
    DELETE = "Delete"
    MERGE = "Merge"


class ChangeStatus(str, Enum):
    PENDING = "Pending"
    APPROVED = "Approved"
    REJECTED = "Rejected"


EDITABLE_ACTIONS = {ChangeAction.RENAME, ChangeAction.MOVE_FOLDER, ChangeAction.CHANGE_CATEGORY}


@dataclass
class ProposedChange:
    change_id: int
    item_key: str
    item_name: str
    action: ChangeAction
    original: str
    proposed: str
    status: ChangeStatus = ChangeStatus.PENDING
    source: str = ""
    target_key: str = ""  # MERGE: the item that receives the passkey


class ReviewError(Exception):
    pass


class ReviewManager:
    """Holds proposed changes and an undo history of review actions."""

    def __init__(self) -> None:
        self._changes: dict[int, ProposedChange] = {}
        self._ids = itertools.count(1)
        # Each undo entry is a list of (change_id, previous snapshot or None)
        self._history: list[list[tuple[int, ProposedChange | None]]] = []

    # ------------------------------------------------------------------ query
    @property
    def changes(self) -> list[ProposedChange]:
        return list(self._changes.values())

    def get(self, change_id: int) -> ProposedChange:
        try:
            return self._changes[change_id]
        except KeyError:
            raise ReviewError(tr("Unknown change #{id}").format(id=change_id)) from None

    def by_status(self, status: ChangeStatus) -> list[ProposedChange]:
        return [c for c in self._changes.values() if c.status is status]

    def approved(self) -> list[ProposedChange]:
        return self.by_status(ChangeStatus.APPROVED)

    def pending_count(self) -> int:
        return len(self.by_status(ChangeStatus.PENDING))

    def find(self, item_key: str, action: ChangeAction) -> ProposedChange | None:
        for c in self._changes.values():
            if c.item_key == item_key and c.action is action:
                return c
        return None

    def keys_with_pending(self) -> set[str]:
        return {c.item_key for c in self._changes.values() if c.status is not ChangeStatus.REJECTED}

    @property
    def can_undo(self) -> bool:
        return bool(self._history)

    # ---------------------------------------------------------------- mutate
    def propose(
        self,
        item_key: str,
        item_name: str,
        action: ChangeAction,
        original: str,
        proposed: str,
        source: str = "",
        target_key: str = "",
    ) -> ProposedChange:
        """Add a proposal; replaces an existing one for the same item+action."""
        if action is ChangeAction.MERGE:
            if not target_key or target_key == item_key:
                raise ReviewError(tr("A merge needs a different target item."))
        elif action is not ChangeAction.DELETE and proposed == original:
            raise ReviewError(tr("The proposed value is identical to the original value."))
        if action is ChangeAction.RENAME and not proposed.strip():
            raise ReviewError(tr("A name cannot be empty."))
        existing = self.find(item_key, action)
        entry: list[tuple[int, ProposedChange | None]] = []
        if existing is not None:
            entry.append((existing.change_id, replace(existing)))
            existing.proposed = proposed
            existing.status = ChangeStatus.PENDING
            existing.source = source or existing.source
            existing.target_key = target_key or existing.target_key
            self._history.append(entry)
            return existing
        change = ProposedChange(
            next(self._ids),
            item_key,
            item_name,
            action,
            original,
            proposed,
            ChangeStatus.PENDING,
            source,
            target_key,
        )
        self._changes[change.change_id] = change
        entry.append((change.change_id, None))
        self._history.append(entry)
        return change

    def _set_status(self, ids: list[int], status: ChangeStatus) -> int:
        entry = []
        for cid in ids:
            c = self.get(cid)
            if c.status is not status:
                entry.append((cid, replace(c)))
                c.status = status
        if entry:
            self._history.append(entry)
        return len(entry)

    def approve(self, ids: list[int]) -> int:
        return self._set_status(list(ids), ChangeStatus.APPROVED)

    def reject(self, ids: list[int]) -> int:
        return self._set_status(list(ids), ChangeStatus.REJECTED)

    def reset_to_pending(self, ids: list[int]) -> int:
        return self._set_status(list(ids), ChangeStatus.PENDING)

    def approve_all_pending(self) -> int:
        return self.approve([c.change_id for c in self.by_status(ChangeStatus.PENDING)])

    def edit(self, change_id: int, new_proposed: str) -> ProposedChange:
        c = self.get(change_id)
        if c.action not in EDITABLE_ACTIONS:
            raise ReviewError(tr("'{action}' changes cannot be edited.").format(action=tr(c.action.value)))
        new_proposed = new_proposed.strip()
        if not new_proposed and c.action is ChangeAction.RENAME:
            raise ReviewError(tr("A name cannot be empty."))
        if new_proposed == c.original:
            raise ReviewError(tr("The proposed value is identical to the original value."))
        self._history.append([(change_id, replace(c))])
        c.proposed = new_proposed
        c.status = ChangeStatus.PENDING  # edited proposals need re-approval
        return c

    def remove(self, ids: list[int]) -> int:
        entry = []
        for cid in ids:
            c = self._changes.pop(cid, None)
            if c is not None:
                entry.append((cid, c))
        if entry:
            # Removal undo restores the snapshot (marker: negative id not used).
            self._history.append([(cid, snap) for cid, snap in entry] + [(-1, None)])
        return len(entry)

    def undo(self) -> bool:
        """Undo the most recent review action. Returns False if nothing to undo."""
        if not self._history:
            return False
        entry = self._history.pop()
        is_removal = bool(entry) and entry[-1] == (-1, None)
        for cid, snap in entry:
            if cid == -1:
                continue
            if is_removal:
                if snap is not None:
                    self._changes[cid] = snap
            elif snap is None:
                self._changes.pop(cid, None)
            else:
                self._changes[cid] = snap
        # keep insertion order stable by id
        self._changes = dict(sorted(self._changes.items()))
        return True

    def clear(self) -> None:
        self._changes.clear()
        self._history.clear()
