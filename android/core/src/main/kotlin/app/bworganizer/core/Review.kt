package app.bworganizer.core

enum class ChangeAction(val value: String) {
    RENAME("Rename"),
    MOVE_FOLDER("Move to Folder"),
    CHANGE_CATEGORY("Change Category"),
    DELETE("Delete"),
    MERGE("Merge"),
}

enum class ChangeStatus(val value: String) {
    PENDING("Pending"),
    APPROVED("Approved"),
    REJECTED("Rejected"),
}

val EDITABLE_ACTIONS = setOf(ChangeAction.RENAME, ChangeAction.MOVE_FOLDER, ChangeAction.CHANGE_CATEGORY)

data class ProposedChange(
    val changeId: Int,
    val itemKey: String,
    val itemName: String,
    val action: ChangeAction,
    val original: String,
    var proposed: String,
    var status: ChangeStatus = ChangeStatus.PENDING,
    var source: String = "",
    /** MERGE: the item that receives the passkey. */
    var targetKey: String = "",
)

class ReviewException(message: String) : Exception(message)

/** Proposed changes plus an undo history. Nothing here touches the raw vault. */
class ReviewManager {
    private val changesMap = sortedMapOf<Int, ProposedChange>()
    private var nextId = 1

    /** One undo entry: (id, snapshot before or null if newly created), removal flag. */
    private data class Entry(val snaps: List<Pair<Int, ProposedChange?>>, val removal: Boolean = false)

    private val history = ArrayList<Entry>()

    val changes: List<ProposedChange> get() = changesMap.values.toList()

    fun get(id: Int): ProposedChange = changesMap[id] ?: throw ReviewException(tr("Unknown change #{id}").fmt("id" to id))

    fun byStatus(status: ChangeStatus) = changesMap.values.filter { it.status == status }
    fun approved() = byStatus(ChangeStatus.APPROVED)
    fun pendingCount() = byStatus(ChangeStatus.PENDING).size
    fun find(itemKey: String, action: ChangeAction) = changesMap.values.firstOrNull { it.itemKey == itemKey && it.action == action }
    fun keysWithPending(): Set<String> = changesMap.values.filter { it.status != ChangeStatus.REJECTED }.map { it.itemKey }.toSet()
    val canUndo: Boolean get() = history.isNotEmpty()

    fun propose(
        itemKey: String,
        itemName: String,
        action: ChangeAction,
        original: String,
        proposed: String,
        source: String = "",
        targetKey: String = "",
    ): ProposedChange {
        if (action == ChangeAction.MERGE) {
            if (targetKey.isEmpty() || targetKey == itemKey) throw ReviewException(tr("A merge needs a different target item."))
        } else if (action != ChangeAction.DELETE && proposed == original) {
            throw ReviewException(tr("The proposed value is identical to the original value."))
        }
        if (action == ChangeAction.RENAME && proposed.isBlank()) throw ReviewException(tr("A name cannot be empty."))
        val existing = find(itemKey, action)
        if (existing != null) {
            history += Entry(listOf(existing.changeId to existing.copy()))
            existing.proposed = proposed
            existing.status = ChangeStatus.PENDING
            existing.source = source.ifEmpty { existing.source }
            existing.targetKey = targetKey.ifEmpty { existing.targetKey }
            return existing
        }
        val c = ProposedChange(nextId++, itemKey, itemName, action, original, proposed, ChangeStatus.PENDING, source, targetKey)
        changesMap[c.changeId] = c
        history += Entry(listOf(c.changeId to null))
        return c
    }

    private fun setStatus(ids: Collection<Int>, status: ChangeStatus): Int {
        val snaps = ArrayList<Pair<Int, ProposedChange?>>()
        for (id in ids) {
            val c = get(id)
            if (c.status != status) {
                snaps += id to c.copy()
                c.status = status
            }
        }
        if (snaps.isNotEmpty()) history += Entry(snaps)
        return snaps.size
    }

    fun approve(ids: Collection<Int>) = setStatus(ids, ChangeStatus.APPROVED)
    fun reject(ids: Collection<Int>) = setStatus(ids, ChangeStatus.REJECTED)
    fun resetToPending(ids: Collection<Int>) = setStatus(ids, ChangeStatus.PENDING)
    fun approveAllPending() = approve(byStatus(ChangeStatus.PENDING).map { it.changeId })

    fun edit(id: Int, newProposed: String): ProposedChange {
        val c = get(id)
        if (c.action !in EDITABLE_ACTIONS) {
            throw ReviewException(tr("'{action}' changes cannot be edited.").fmt("action" to tr(c.action.value)))
        }
        val v = newProposed.trim()
        if (v.isEmpty() && c.action == ChangeAction.RENAME) throw ReviewException(tr("A name cannot be empty."))
        if (v == c.original) throw ReviewException(tr("The proposed value is identical to the original value."))
        history += Entry(listOf(id to c.copy()))
        c.proposed = v
        c.status = ChangeStatus.PENDING
        return c
    }

    fun remove(ids: Collection<Int>): Int {
        val snaps = ids.mapNotNull { id -> changesMap.remove(id)?.let { id to it } }
        if (snaps.isNotEmpty()) history += Entry(snaps, removal = true)
        return snaps.size
    }

    fun undo(): Boolean {
        if (history.isEmpty()) return false
        val e = history.removeAt(history.size - 1)
        for ((id, snap) in e.snaps) {
            if (snap == null) changesMap.remove(id) else changesMap[id] = snap
        }
        return true
    }

    fun clear() {
        changesMap.clear()
        history.clear()
    }
}
