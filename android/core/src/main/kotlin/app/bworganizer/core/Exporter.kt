package app.bworganizer.core

import kotlinx.serialization.json.JsonArray
import kotlinx.serialization.json.JsonElement
import kotlinx.serialization.json.JsonNull
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.JsonPrimitive
import java.time.LocalDateTime
import java.time.format.DateTimeFormatter
import java.util.UUID

class ExportException(message: String) : Exception(message)

data class ExportOptions(
    val categoriesAsFolders: Boolean = true,
    val categoryFolderPrefix: String = "",
    val writeReport: Boolean = true,
)

class ExportResult(val document: JsonObject) {
    var renamed = 0
    var moved = 0
    var categorized = 0
    var deleted = 0
    var merged = 0
    val foldersCreated = ArrayList<String>()
    val skipped = ArrayList<String>()
    var itemCountBefore = 0
    var itemCountAfter = 0
    val applied: Int get() = renamed + moved + categorized + deleted + merged
}

/**
 * Bitwarden-compatible exporter (port of app/core/exporter.py).
 * Works on the original raw JSON: every unrelated value (passwords, TOTP, notes,
 * custom fields, passkeys, unknown fields, ids) is carried over unchanged.
 * Applies ONLY approved changes. Writing is done by the caller (Android SAF).
 */
object Exporter {
    fun build(
        vault: Vault,
        changes: List<ProposedChange>,
        options: ExportOptions = ExportOptions(),
        newId: () -> String = { UUID.randomUUID().toString() },
    ): ExportResult {
        val raw = vault.raw
        val items: MutableList<JsonElement> = raw["items"].arr().toMutableList()
        val doc = LinkedHashMap<String, JsonElement>(raw)
        val created = ArrayList<String>()
        val skipped = ArrayList<String>()
        var renamed = 0
        var moved = 0
        var categorized = 0
        var merged = 0
        val approved = changes.filter { it.status == ChangeStatus.APPROVED }
        val keyToIndex = vault.items.associate { it.key to it.index }

        val folders: MutableList<JsonElement>? = (raw["folders"] as? JsonArray)?.toMutableList()
        var foldersList = folders
        val hasFolders = folders != null || !vault.isOrganizationExport
        val folderIds = LinkedHashMap<String, String>()
        folders?.forEach { f ->
            val o = f.obj() ?: return@forEach
            val n = o["name"]
            val id = o["id"]
            if (n is JsonPrimitive && n.isString && id is JsonPrimitive && id.isString) folderIds.putIfAbsent(n.content, id.content)
        }

        fun ensureFolder(name0: String): String? {
            val name = name0.trim()
            if (name.isEmpty()) return null
            folderIds[name]?.let { return it }
            val list = foldersList ?: mutableListOf<JsonElement>().also { foldersList = it }
            val fid = newId()
            list += JsonObject(linkedMapOf("id" to JsonPrimitive(fid), "name" to JsonPrimitive(name)))
            folderIds[name] = fid
            created += name
            return fid
        }

        fun set(idx: Int, key: String, value: JsonElement) {
            val m = LinkedHashMap((items[idx] as JsonObject))
            m[key] = value
            items[idx] = JsonObject(m)
        }

        fun folderValue(id: String?): JsonElement = if (id == null) JsonNull else JsonPrimitive(id)

        val explicitMoves = approved.filter { it.action == ChangeAction.MOVE_FOLDER }.map { it.itemKey }.toSet()
        val toDelete = HashSet<Int>()
        val deletedByUser = approved.filter { it.action == ChangeAction.DELETE }.mapNotNull { keyToIndex[it.itemKey] }.toSet()
        val mergedTargets = HashSet<String>()
        val mergedSources = HashSet<Int>()
        val orgSkip = tr("organization exports use collections, not folders")

        for (c in approved.sortedBy { it.changeId }) {
            val idx = keyToIndex[c.itemKey]
            if (idx == null || idx >= items.size || items[idx] !is JsonObject) {
                skipped += "#${c.changeId}: " + tr("item not found")
                continue
            }
            when (c.action) {
                ChangeAction.RENAME -> {
                    set(idx, "name", JsonPrimitive(c.proposed)); renamed++
                }
                ChangeAction.MOVE_FOLDER -> {
                    if (!hasFolders) {
                        skipped += "#${c.changeId}: $orgSkip"; continue
                    }
                    set(idx, "folderId", folderValue(ensureFolder(c.proposed))); moved++
                }
                ChangeAction.CHANGE_CATEGORY -> {
                    val why = when {
                        !options.categoriesAsFolders -> tr("category kept as app metadata (categories-as-folders off)")
                        c.itemKey in explicitMoves -> tr("explicit folder move takes precedence over category")
                        !hasFolders -> orgSkip
                        else -> null
                    }
                    if (why != null) {
                        skipped += "#${c.changeId}: $why"; continue
                    }
                    set(idx, "folderId", folderValue(ensureFolder(options.categoryFolderPrefix + tr(c.proposed)))); categorized++
                }
                ChangeAction.DELETE -> toDelete += idx
                ChangeAction.MERGE -> {
                    val reason = mergeSkipReason(vault, c, keyToIndex, deletedByUser, mergedTargets, items)
                    if (reason.isNotEmpty()) {
                        skipped += "#${c.changeId}: $reason"; continue
                    }
                    val t = keyToIndex.getValue(c.targetKey)
                    items[t] = Merger.apply(items[idx] as JsonObject, items[t] as JsonObject)
                    mergedTargets += c.targetKey
                    mergedSources += idx
                    merged++
                }
            }
        }

        val removed = toDelete + mergedSources
        val finalItems = items.filterIndexed { i, _ -> i !in removed }
        foldersList?.let { doc["folders"] = JsonArray(it) }
        doc["items"] = JsonArray(finalItems)
        val result = ExportResult(JsonObject(doc))
        result.renamed = renamed
        result.moved = moved
        result.categorized = categorized
        result.merged = merged
        result.deleted = (toDelete - mergedSources).size
        result.foldersCreated += created
        result.skipped += skipped
        result.itemCountBefore = items.size
        result.itemCountAfter = finalItems.size
        validate(result.document)
        return result
    }

    private fun mergeSkipReason(
        vault: Vault,
        c: ProposedChange,
        keyToIndex: Map<String, Int>,
        deletedByUser: Set<Int>,
        mergedTargets: Set<String>,
        items: List<JsonElement>,
    ): String {
        val src = vault.itemByKey(c.itemKey)
        val tgt = vault.itemByKey(c.targetKey)
        val t = keyToIndex[c.targetKey]
        if (src == null || tgt == null || t == null || t >= items.size || items[t] !is JsonObject) return tr("merge target not found")
        if (t in deletedByUser) return tr("the merge target is marked for deletion")
        if (c.targetKey in mergedTargets) return tr("the merge target already received a passkey")
        return Merger.blockers(src, tgt).joinToString("; ")
    }

    /** Re-validate the produced document with the importer's validator. */
    fun validate(doc: JsonObject) {
        try {
            Importer.parseDocument(doc)
        } catch (e: Exception) {
            throw ExportException(tr("Export validation failed: {e}").fmt("e" to e.message))
        }
        if (doc.containsKey("folders")) {
            val ids = doc["folders"].arr().mapNotNull { it.obj()?.get("id") }.toSet()
            for (it in doc["items"].arr()) {
                val fid = it.obj()?.get("folderId")
                if (pyTruthy(fid) && fid !in ids) throw ExportException(tr("Export validation failed: item references a missing folder."))
            }
        }
    }

    /** Same layout as Python ``json.dumps(doc, indent=2, ensure_ascii=False) + "\n"``. */
    fun serialize(doc: JsonElement): String = StringBuilder().also { write(it, doc, 0) }.append('\n').toString()

    private fun write(sb: StringBuilder, e: JsonElement, level: Int) {
        when (e) {
            is JsonObject -> {
                if (e.isEmpty()) { sb.append("{}"); return }
                sb.append("{\n")
                var first = true
                for ((k, v) in e) {
                    if (!first) sb.append(",\n")
                    first = false
                    indent(sb, level + 1); quote(sb, k); sb.append(": "); write(sb, v, level + 1)
                }
                sb.append('\n'); indent(sb, level); sb.append('}')
            }
            is JsonArray -> {
                if (e.isEmpty()) { sb.append("[]"); return }
                sb.append("[\n")
                e.forEachIndexed { i, v ->
                    if (i > 0) sb.append(",\n")
                    indent(sb, level + 1); write(sb, v, level + 1)
                }
                sb.append('\n'); indent(sb, level); sb.append(']')
            }
            is JsonNull -> sb.append("null")
            is JsonPrimitive -> if (e.isString) quote(sb, e.content) else sb.append(e.content)
        }
    }

    private fun indent(sb: StringBuilder, level: Int) { repeat(level) { sb.append("  ") } }

    private fun quote(sb: StringBuilder, s: String) {
        sb.append('"')
        for (ch in s) {
            when (ch) {
                '"' -> sb.append("\\\"")
                '\\' -> sb.append("\\\\")
                '\n' -> sb.append("\\n")
                '\r' -> sb.append("\\r")
                '\t' -> sb.append("\\t")
                '\b' -> sb.append("\\b")
                '\u000C' -> sb.append("\\f")
                else -> if (ch < ' ' || ch == '\u007F') sb.append("\\u%04x".format(ch.code)) else sb.append(ch)
            }
        }
        sb.append('"')
    }

    /** Markdown summary. Contains item names and change values only - no secrets. */
    fun summaryReport(
        changes: List<ProposedChange>,
        result: ExportResult,
        sourceName: String?,
        outputName: String?,
        now: LocalDateTime = LocalDateTime.now(),
    ): String {
        val l = ArrayList<String>()
        l += "# Bitwarden Organizer - " + tr("Export Summary")
        l += ""
        l += tr("Generated: {t}").fmt("t" to now.format(DateTimeFormatter.ofPattern("yyyy-MM-dd'T'HH:mm:ss")))
        l += tr("Source file: {name}").fmt("name" to (sourceName ?: "-"))
        l += tr("Output file: {name}").fmt("name" to (outputName ?: "-"))
        l += ""
        l += "| ${tr("Metric")} | ${tr("Value")} |"
        l += "|---|---|"
        fun row(k: String, v: Int) { l += "| ${tr(k)} | $v |" }
        row("Items before", result.itemCountBefore)
        row("Items after", result.itemCountAfter)
        row("Renamed", result.renamed)
        row("Moved to folder", result.moved)
        row("Categorised (as folder)", result.categorized)
        row("Deleted", result.deleted)
        row("Merged (passkey moved)", result.merged)
        row("Folders created", result.foldersCreated.size)
        row("Pending (not applied)", changes.count { it.status == ChangeStatus.PENDING })
        row("Rejected (not applied)", changes.count { it.status == ChangeStatus.REJECTED })
        l += ""
        l += "## " + tr("Applied changes")
        l += ""
        val applied = changes.filter { it.status == ChangeStatus.APPROVED }.sortedBy { it.changeId }
        if (applied.isEmpty()) l += "_" + tr("No approved changes - the export is identical to the source data.") + "_"
        for (c in applied) {
            l += "- **${tr(c.action.value)}** - ${c.itemName.ifEmpty { tr("(unnamed)") }}: " +
                "`${c.original.ifEmpty { "-" }}` -> `${c.proposed.ifEmpty { "-" }}`"
        }
        if (result.skipped.isNotEmpty()) {
            l += ""; l += "## " + tr("Skipped"); l += ""
            result.skipped.forEach { l += "- $it" }
        }
        l += ""
        l += tr(
            "Passwords, TOTP secrets, notes, custom fields and passkeys were preserved " +
                "unchanged and are not included in this report.",
        )
        l += ""
        return l.joinToString("\n")
    }
}
