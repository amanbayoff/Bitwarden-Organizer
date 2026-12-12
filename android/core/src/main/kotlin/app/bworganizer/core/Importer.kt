package app.bworganizer.core

import kotlinx.serialization.SerializationException
import kotlinx.serialization.json.Json
import kotlinx.serialization.json.JsonElement
import kotlinx.serialization.json.JsonNull
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.JsonPrimitive
import kotlinx.serialization.json.booleanOrNull

class ImportException(message: String) : Exception(message)

/** Reads unencrypted Bitwarden JSON exports. The input bytes are never modified. */
object Importer {
    const val DEFAULT_MAX_BYTES: Long = 512L * 1024 * 1024
    private val json = Json { isLenient = false }

    fun parseBytes(data: ByteArray, maxBytes: Long = DEFAULT_MAX_BYTES): Vault {
        if (data.isEmpty()) throw ImportException(tr("The selected file is empty."))
        if (data.size > maxBytes) {
            throw ImportException(
                tr("The file is too large ({size} MiB). Limit is {limit} MiB.")
                    .fmt("size" to data.size / (1024 * 1024), "limit" to maxBytes / (1024 * 1024)),
            )
        }
        val decoder = Charsets.UTF_8.newDecoder()
        val text = try {
            decoder.decode(java.nio.ByteBuffer.wrap(data)).toString()
        } catch (e: java.nio.charset.CharacterCodingException) {
            throw ImportException(tr("The file is not valid UTF-8 text."))
        }
        return parseText(text.removePrefix("﻿"))
    }

    fun parseText(text: String): Vault {
        if (text.isBlank()) throw ImportException(tr("The selected file is empty."))
        val raw = try {
            json.parseToJsonElement(text)
        } catch (e: SerializationException) {
            throw ImportException(tr("Invalid JSON (line {line}, column {col}).").fmt(*position(text, e)))
        } catch (e: IllegalArgumentException) {
            throw ImportException(tr("Invalid JSON (line {line}, column {col}).").fmt(*position(text, e)))
        }
        return parseDocument(raw)
    }

    private fun position(text: String, e: Exception): Array<Pair<String, Any?>> {
        val offset = Regex("offset (\\d+)").find(e.message ?: "")?.groupValues?.get(1)?.toIntOrNull()
            ?: return arrayOf("line" to "?", "col" to "?")
        val before = text.substring(0, minOf(offset, text.length))
        val line = before.count { it == '\n' } + 1
        val col = offset - (before.lastIndexOf('\n') + 1) + 1
        return arrayOf("line" to line, "col" to col)
    }

    fun validateDocument(raw: JsonElement): List<String> {
        if (raw !is JsonObject) throw ImportException(tr("Not a Bitwarden export: top-level JSON must be an object."))
        val enc = raw["encrypted"]
        if (enc is JsonPrimitive && enc !is JsonNull && enc.booleanOrNull == true && !enc.isString) {
            throw ImportException(
                tr(
                    "This is an encrypted Bitwarden export. Please export your vault " +
                        "as unencrypted JSON (File > Export vault > .json) and keep the " +
                        "file in a safe location.",
                ),
            )
        }
        if (!raw.containsKey("items")) throw ImportException(tr("Not a Bitwarden export: the 'items' list is missing."))
        val items = raw["items"] as? kotlinx.serialization.json.JsonArray
            ?: throw ImportException(tr("Not a Bitwarden export: 'items' must be a list."))
        val warnings = mutableListOf<String>()
        for (key in listOf("folders", "collections")) {
            val v = raw[key]
            if (v != null && v !is JsonNull && v !is kotlinx.serialization.json.JsonArray) {
                throw ImportException(tr("Invalid export: '{key}' must be a list.").fmt("key" to key))
            }
        }
        val seen = HashSet<String>()
        items.forEachIndexed { i, item ->
            if (item !is JsonObject) throw ImportException(tr("Invalid export: item #{n} is not an object.").fmt("n" to i + 1))
            val t = item["type"]
            if (ItemType.fromRaw(t) == ItemType.UNKNOWN) {
                warnings += tr("Item #{n} has an unknown type ({t}); it will be preserved.").fmt("n" to i + 1, "t" to pyRepr(t))
            }
            val iid = item["id"].str()
            if (iid.isNotEmpty()) {
                if (iid in seen) warnings += tr("Duplicate item id found at item #{n}.").fmt("n" to i + 1)
                seen += iid
            }
            val login = item["login"]
            if (login != null && login !is JsonNull && login !is JsonObject) {
                warnings += tr("Item #{n} has a malformed 'login' section.").fmt("n" to i + 1)
            }
        }
        return warnings
    }

    fun parseDocument(raw: JsonElement): Vault {
        val warnings = validateDocument(raw)
        raw as JsonObject
        val folders = raw["folders"].arr().mapNotNull { f ->
            val o = f.obj() ?: return@mapNotNull null
            val id = o["id"]
            if (id is JsonPrimitive && id.isString) Folder(id.content, o["name"].str()) else null
        }
        val folderMap = folders.associate { it.id to it.name }
        val isOrg = raw.containsKey("collections") && !raw.containsKey("folders")
        val used = HashSet<String>()
        val items = raw["items"].arr().mapIndexed { idx, it -> buildItem(it as JsonObject, idx, folderMap, used) }
        return Vault(raw, items, folders, isOrg, warnings)
    }

    private fun buildItem(it: JsonObject, idx: Int, folderMap: Map<String, String>, used: MutableSet<String>): VaultItem {
        val iid = it["id"].str().ifEmpty { null }
        val key = if (iid != null && iid !in used) iid else "__index_$idx"
        used += key
        val login = it["login"].obj() ?: JsonObject(emptyMap())
        val uris = login["uris"].arr().mapNotNull { u ->
            val s = u.obj()?.get("uri")
            if (s is JsonPrimitive && s.isString && s.content.isNotBlank()) s.content.trim() else null
        }
        val rawFido = login["fido2Credentials"].arr()
        val fido = rawFido.mapNotNull { it.obj() }.toMutableList<JsonObject?>()
        if (rawFido.any { it !is JsonObject }) fido += null // malformed marker
        val folderId = it["folderId"].str().ifEmpty { null }
            ?: (it["folderId"] as? JsonPrimitive)?.takeIf { p -> p.isString }?.content
        val fields = it["fields"].arr().mapNotNull { f -> f.obj() }
        val org = (it["organizationId"] as? JsonPrimitive)?.takeIf { p -> p.isString }?.content
        return VaultItem(
            key = key,
            index = idx,
            id = iid,
            name = it["name"].str(),
            type = ItemType.fromRaw(it["type"]),
            rawType = it["type"],
            username = login["username"].str(),
            uris = uris,
            folderId = folderId,
            folderName = folderMap[folderId ?: ""] ?: "",
            organizationId = org,
            collectionIds = it["collectionIds"].arr().mapNotNull { c -> (c as? JsonPrimitive)?.takeIf { p -> p.isString }?.content },
            favorite = pyTruthy(it["favorite"]),
            hasPassword = login["password"].str().isNotEmpty(),
            hasTotp = login["totp"].str().isNotEmpty(),
            hasNotes = it["notes"].str().isNotEmpty(),
            customFieldNames = fields.map { f -> f["name"].str() },
            attachmentCount = it["attachments"].arr().size,
            fido2Credentials = fido,
            revisionDate = it["revisionDate"].str(),
            creationDate = it["creationDate"].str(),
            deleted = pyTruthy(it["deletedDate"]),
        )
    }
}
