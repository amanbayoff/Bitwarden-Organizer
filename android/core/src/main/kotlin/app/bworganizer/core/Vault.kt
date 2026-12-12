package app.bworganizer.core

import kotlinx.serialization.json.JsonArray
import kotlinx.serialization.json.JsonElement
import kotlinx.serialization.json.JsonNull
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.JsonPrimitive
import kotlinx.serialization.json.booleanOrNull
import kotlinx.serialization.json.doubleOrNull

enum class ItemType(val code: Int, val label: String) {
    LOGIN(1, "Login"),
    SECURE_NOTE(2, "Secure Note"),
    CARD(3, "Card"),
    IDENTITY(4, "Identity"),
    SSH_KEY(5, "SSH Key"),
    UNKNOWN(0, "Unknown");

    companion object {
        /** Same semantics as Python ``ItemType(int(value))`` with UNKNOWN on failure. */
        fun fromRaw(value: JsonElement?): ItemType {
            val n = pyInt(value) ?: return UNKNOWN
            return entries.firstOrNull { it.code == n } ?: UNKNOWN
        }
    }
}

data class Folder(val id: String, val name: String)

/** Non-sensitive projection of one Bitwarden item (no password/TOTP/notes/key values). */
data class VaultItem(
    val key: String,
    val index: Int,
    val id: String?,
    val name: String,
    val type: ItemType,
    val rawType: JsonElement?,
    val username: String,
    val uris: List<String>,
    val folderId: String?,
    val folderName: String,
    val organizationId: String?,
    val collectionIds: List<String>,
    val favorite: Boolean,
    val hasPassword: Boolean,
    val hasTotp: Boolean,
    val hasNotes: Boolean,
    val customFieldNames: List<String>,
    val attachmentCount: Int,
    /** Raw credential objects; ``null`` entries mark malformed (non-object) records. */
    val fido2Credentials: List<JsonObject?>,
    val revisionDate: String = "",
    val creationDate: String = "",
    val deleted: Boolean = false,
) {
    val hosts: List<String> by lazy {
        val out = LinkedHashSet<String>()
        for (u in uris) Domains.extractHost(u).takeIf { it.isNotEmpty() }?.let { out.add(it) }
        out.toList()
    }
    val domains: List<String> by lazy {
        val out = LinkedHashSet<String>()
        for (h in hosts) Domains.registrableDomain(h).takeIf { it.isNotEmpty() }?.let { out.add(it) }
        out.toList()
    }
    val primaryDomain: String get() = domains.firstOrNull() ?: ""
    val website: String get() = hosts.firstOrNull() ?: ""
    val hasPasskey: Boolean get() = fido2Credentials.isNotEmpty()
}

class Vault(
    val raw: JsonObject,
    val items: List<VaultItem>,
    val folders: List<Folder>,
    val isOrganizationExport: Boolean = false,
    val warnings: List<String> = emptyList(),
    var sourceName: String? = null,
) {
    private val byKey: Map<String, VaultItem> by lazy { items.associateBy { it.key } }

    fun itemByKey(key: String): VaultItem? = byKey[key]

    fun countByType(): Map<ItemType, Int> {
        val m = ItemType.entries.associateWith { 0 }.toMutableMap()
        for (it in items) m[it.type] = m.getValue(it.type) + 1
        return m
    }

    val folderNames: List<String>
        get() = folders.map { it.name }.filter { it.isNotEmpty() }.toSortedSet(String.CASE_INSENSITIVE_ORDER).toList()
}

// ---------------------------------------------------------------- Python-compatible helpers

internal fun JsonElement?.str(): String =
    if (this is JsonPrimitive && this.isString) this.content else ""

internal fun JsonElement?.obj(): JsonObject? = this as? JsonObject

internal fun JsonElement?.arr(): List<JsonElement> = (this as? JsonArray) ?: emptyList()

/** Python truthiness of a JSON value. */
internal fun pyTruthy(v: JsonElement?): Boolean = when (v) {
    null, JsonNull -> false
    is JsonObject -> v.isNotEmpty()
    is JsonArray -> v.isNotEmpty()
    is JsonPrimitive -> when {
        v.isString -> v.content.isNotEmpty()
        v.booleanOrNull != null -> v.booleanOrNull!!
        else -> (v.doubleOrNull ?: 0.0) != 0.0
    }
}

/** Python ``int(value)`` for JSON values; null when Python would raise. */
internal fun pyInt(v: JsonElement?): Int? {
    if (v !is JsonPrimitive || v is JsonNull) return null
    if (v.isString) return v.content.trim().replace("_", "").toIntOrNull()
    v.booleanOrNull?.let { return if (it) 1 else 0 }
    v.content.toLongOrNull()?.let { return it.toInt() }
    return v.doubleOrNull?.takeIf { it.isFinite() }?.toInt()
}

/** Python ``repr()`` of a JSON value, as used in messages. */
internal fun pyRepr(v: JsonElement?): String = when (v) {
    null, JsonNull -> "None"
    is JsonPrimitive -> when {
        v.isString -> "'" + v.content.replace("\\", "\\\\").replace("'", "\\'") + "'"
        v.booleanOrNull != null -> if (v.booleanOrNull!!) "True" else "False"
        else -> v.content
    }
    else -> v.toString()
}
