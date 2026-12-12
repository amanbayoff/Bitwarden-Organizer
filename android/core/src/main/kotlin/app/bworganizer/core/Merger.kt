package app.bworganizer.core

import kotlinx.serialization.json.JsonArray
import kotlinx.serialization.json.JsonElement
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.JsonPrimitive

data class MergeSuggestion(
    /** Passkey-only item (removed after merge). */
    val sourceKey: String,
    /** Password item (receives the passkey). */
    val targetKey: String,
    val domain: String,
    val confidence: Double,
    val reason: String,
)

/**
 * Merge a passkey-only login into the password login of the same account.
 * Same safety rules as the desktop (app/core/merger.py): refused, never "best effort".
 */
object Merger {
    fun passkeyDomains(item: VaultItem): List<String> {
        val out = item.domains.toMutableList()
        for (c in item.fido2Credentials) {
            val rp = c?.get("rpId").str().trim()
            if (rp.isNotEmpty()) {
                val d = Domains.registrableDomain(rp.lowercase())
                if (d.isNotEmpty() && d !in out) out += d
            }
        }
        return out
    }

    fun passkeyUsername(item: VaultItem): String {
        if (item.username.isNotBlank()) return item.username.trim()
        for (c in item.fido2Credentials) {
            val n = c?.get("userName").str().trim()
            if (n.isNotEmpty()) return n
        }
        return ""
    }

    fun blockers(source: VaultItem, target: VaultItem): List<String> {
        if (source.key == target.key) return listOf(tr("An item cannot be merged with itself."))
        val r = ArrayList<String>()
        if (source.type != ItemType.LOGIN || target.type != ItemType.LOGIN) r += tr("Only login items can be merged.")
        if (source.organizationId != target.organizationId) r += tr("The items belong to different owners (personal / organization).")
        when {
            !source.hasPasskey -> r += tr("The item to merge has no passkey.")
            source.fido2Credentials.any { it == null } -> r += tr("The passkey record is malformed.")
            source.fido2Credentials.size > 1 -> r += tr("The item contains more than one passkey.")
        }
        if (target.hasPasskey) r += tr("The target item already has a passkey (Bitwarden stores one per login).")
        val lost = ArrayList<String>()
        if (source.hasPassword) lost += tr("password")
        if (source.hasTotp) lost += "TOTP"
        if (source.hasNotes) lost += tr("notes")
        if (source.customFieldNames.isNotEmpty()) lost += tr("custom fields")
        if (source.attachmentCount > 0) lost += tr("attachments")
        if (lost.isNotEmpty()) r += tr("The passkey item also contains {what}; merging would lose it.").fmt("what" to lost.joinToString(", "))
        val su = passkeyUsername(source).lowercase()
        val tu = target.username.trim().lowercase()
        if (su.isNotEmpty() && tu.isNotEmpty() && su != tu) r += tr("Different usernames: these are different accounts.")
        if (passkeyDomains(source).toSet().intersect(passkeyDomains(target).toSet()).isEmpty()) {
            r += tr("The items have no website in common.")
        }
        return r
    }

    fun canMerge(source: VaultItem, target: VaultItem) = blockers(source, target).isEmpty()

    /** (source, target): the passkey item is merged into the other one. */
    fun orient(a: VaultItem, b: VaultItem): Pair<VaultItem, VaultItem> = when {
        a.hasPasskey && !b.hasPasskey -> a to b
        b.hasPasskey && !a.hasPasskey -> b to a
        else -> a to b
    }

    fun suggest(vault: Vault): List<MergeSuggestion> {
        val logins = vault.items.filter { it.type == ItemType.LOGIN && !it.deleted }
        val sources = logins.filter { it.hasPasskey && !it.hasPassword }
        val targets = logins.filter { it.hasPassword && !it.hasPasskey }
        val out = ArrayList<MergeSuggestion>()
        val used = HashSet<String>()
        for (src in sources) {
            val cands = ArrayList<Triple<Double, VaultItem, String>>()
            for (tgt in targets) {
                if (!canMerge(src, tgt)) continue
                val shared = passkeyDomains(src).toSet().intersect(passkeyDomains(tgt).toSet()).sorted()
                val su = passkeyUsername(src).lowercase()
                val tu = tgt.username.trim().lowercase()
                cands += Triple(if (su.isNotEmpty() && su == tu) 0.95 else 0.8, tgt, shared[0])
            }
            if (cands.isEmpty()) continue
            cands.sortByDescending { it.first } // stable, like Python's sort
            val best = cands[0]
            if (cands.size > 1 && cands[1].first == best.first) continue
            if (best.second.key in used) continue
            used += best.second.key
            val reason = if (best.first >= 0.95) tr("Same username on {dom}").fmt("dom" to best.third)
            else tr("Same website {dom}, one username is empty").fmt("dom" to best.third)
            out += MergeSuggestion(src.key, best.second.key, best.third, best.first, reason)
        }
        return out
    }

    /** Returns the new target: passkey (unchanged), missing URIs and missing username copied in. */
    fun apply(sourceRaw: JsonObject, targetRaw: JsonObject): JsonObject {
        val sLogin = sourceRaw["login"] as? JsonObject ?: JsonObject(emptyMap())
        val tLogin = (targetRaw["login"] as? JsonObject)?.toMutableMap() ?: LinkedHashMap()
        val creds = sLogin["fido2Credentials"].takeIf { pyTruthy(it) } ?: JsonArray(emptyList())
        tLogin["fido2Credentials"] = creds // JSON elements are immutable: no deep copy needed
        val tUris = ((tLogin["uris"] as? JsonArray)?.toMutableList() ?: mutableListOf())
        val have = tUris.mapNotNull { it.obj() }.map { Domains.normalizeUri(it["uri"].str()) }.toMutableSet()
        for (u in sLogin["uris"].arr()) {
            val o = u.obj() ?: continue
            val s = o["uri"]
            if (s is JsonPrimitive && s.isString) {
                val n = Domains.normalizeUri(s.content)
                if (n !in have) {
                    tUris += o
                    have += n
                }
            }
        }
        if (tUris.isNotEmpty()) tLogin["uris"] = JsonArray(tUris)
        if (tLogin["username"].str().isBlank()) {
            var name: String = sLogin["username"].str()
            if (name.isBlank()) name = creds.arr().firstOrNull().obj()?.get("userName").str()
            if (name.isNotBlank()) tLogin["username"] = JsonPrimitive(name.trim())
        }
        val out = targetRaw.toMutableMap()
        out["login"] = JsonObject(tLogin)
        return JsonObject(out)
    }
}

