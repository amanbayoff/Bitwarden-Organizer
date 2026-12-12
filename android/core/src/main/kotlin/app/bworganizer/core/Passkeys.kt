package app.bworganizer.core

import kotlinx.serialization.json.JsonElement
import kotlinx.serialization.json.JsonPrimitive

val REQUIRED_FIELDS = listOf("credentialId", "keyValue", "rpId")
val DISPLAY_FIELDS = listOf("rpId", "rpName", "userName", "userDisplayName", "keyType", "keyAlgorithm", "keyCurve")

/** Shared with the desktop (generated dictionary key). */
const val LIMITATION_NOTE =
    "Bitwarden includes passkeys in unencrypted JSON exports under " +
        "login.fido2Credentials. A passkey can only be restored by re-importing " +
        "into Bitwarden if its private key (keyValue) is present. Records without " +
        "a key value, or created by other managers, cannot be restored from this " +
        "file. Some websites may also require you to register a new passkey after " +
        "migration. Bitwarden Organizer never modifies passkey data: a passkey is only moved to " +
        "another item when you approve a merge, and deleting an item that contains a passkey " +
        "always shows a warning."

data class PasskeyRecord(
    val itemKey: String,
    val itemName: String,
    val credentialIndex: Int,
    /** Display metadata only - never keyValue or userHandle. */
    val metadata: Map<String, String>,
    val hasKeyMaterial: Boolean,
    val missingFields: List<String>,
) {
    val complete: Boolean get() = missingFields.isEmpty()
    val status: String
        get() = if (complete) tr("Complete") else tr("Incomplete: missing {fields}").fmt("fields" to missingFields.joinToString(", "))
}

data class UnknownCredential(val itemKey: String, val itemName: String, val reason: String)

class PasskeyReport(val passkeys: List<PasskeyRecord> = emptyList(), val unknown: List<UnknownCredential> = emptyList()) {
    val itemKeys: Set<String> by lazy { passkeys.map { it.itemKey }.toSet() }
}

object PasskeyDetector {
    private val NAME_RE = Regex("\\b(passkey|pass key|webauthn|fido2?|security key)\\b", RegexOption.IGNORE_CASE)

    private fun display(v: JsonElement?): String =
        if (v is JsonPrimitive) v.content else v?.toString() ?: ""

    fun detect(items: List<VaultItem>): PasskeyReport {
        val passkeys = mutableListOf<PasskeyRecord>()
        val unknown = mutableListOf<UnknownCredential>()
        for (it in items) {
            val creds = it.fido2Credentials
            if (creds.isNotEmpty()) {
                creds.forEachIndexed { idx, cred ->
                    if (cred == null) {
                        unknown += UnknownCredential(it.key, it.name, tr("Malformed fido2Credentials entry (not an object)"))
                        return@forEachIndexed
                    }
                    val missing = REQUIRED_FIELDS.filter { f -> !pyTruthy(cred[f]) }
                    val meta = DISPLAY_FIELDS.filter { f -> cred.containsKey(f) }.associateWith { f -> display(cred[f]) }
                    if (missing.size == REQUIRED_FIELDS.size) {
                        unknown += UnknownCredential(it.key, it.name, tr("fido2Credentials entry without credentialId, keyValue or rpId"))
                    } else {
                        passkeys += PasskeyRecord(it.key, it.name, idx, meta, pyTruthy(cred["keyValue"]), missing)
                    }
                }
            } else if (it.type == ItemType.UNKNOWN) {
                unknown += UnknownCredential(it.key, it.name, tr("Unknown item type ({t}); preserved unchanged").fmt("t" to pyRepr(it.rawType)))
            } else if (NAME_RE.containsMatchIn(it.name)) {
                unknown += UnknownCredential(it.key, it.name, tr("Name mentions a passkey but the export contains no passkey data"))
            }
        }
        return PasskeyReport(passkeys, unknown)
    }
}
