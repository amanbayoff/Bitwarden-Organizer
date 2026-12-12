package app.bworganizer.core

import app.bworganizer.core.generated.defaultCategories
import kotlin.math.round

const val OTHER = "Other"

data class Category(
    val name: String,
    val domains: List<String> = emptyList(),
    val keywords: List<String> = emptyList(),
    val color: String = "#9299A3",
    val builtin: Boolean = true,
)

data class CategoryResult(val category: String, val confidence: Double, val reason: String) {
    val isUncategorized: Boolean get() = confidence <= 0.0
}

internal fun round2(x: Double): Double = round(x * 100.0) / 100.0

/** Rule-based categories from domains, names, folders and e-mail domains - never passwords. */
class Categorizer(categories: List<Category>? = null) {
    val categories: List<Category> = (categories ?: defaultCategories()).let { cats ->
        if (cats.any { it.name == OTHER }) cats else cats + Category(OTHER)
    }

    val names: List<String> get() = categories.map { it.name }

    fun colorOf(name: String): String = categories.firstOrNull { it.name == name }?.color ?: "#7A818C"

    fun categorize(item: VaultItem): CategoryResult {
        var best = CategoryResult(OTHER, 0.0, "No matching rule")
        val hosts = item.hosts
        val nameTokens = tokens(item.name)
        val folderTokens = tokens(item.folderName)
        var emailDomain = ""
        if ("@" in item.username) {
            emailDomain = Domains.registrableDomain(item.username.substringAfterLast("@").lowercase())
        }
        for (cat in categories) {
            if (cat.name == OTHER) continue
            var score = 0.0
            var reason = ""
            for (d in cat.domains) {
                val specific = Domains.registrableDomain(d) != d
                for (h in hosts) {
                    if (h == d || h.endsWith(".$d")) {
                        val s = if (specific) 0.97 else 0.95
                        if (s > score) {
                            score = s
                            reason = tr("Website matches {d}").fmt("d" to d)
                        }
                    }
                }
            }
            if (score < 0.75) {
                for (kw in cat.keywords) {
                    if (containsKeyword(item.name, nameTokens, kw)) {
                        // Python: max((score, reason), (0.75, ...)) - tuple comparison
                        val cand = tr("Name contains '{kw}'").fmt("kw" to kw)
                        if (0.75 > score || (0.75 == score && cand > reason)) {
                            score = 0.75
                            reason = cand
                        }
                        break
                    }
                }
            }
            if (score < 0.6 && item.folderName.isNotEmpty()) {
                for (kw in cat.keywords + cat.name.lowercase()) {
                    if (containsKeyword(item.folderName, folderTokens, kw)) {
                        score = 0.6
                        reason = tr("Folder '{f}' suggests it").fmt("f" to item.folderName)
                        break
                    }
                }
            }
            if (score < 0.45 && emailDomain.isNotEmpty()) {
                for (d in cat.domains) {
                    if (Domains.registrableDomain(d) == emailDomain && cat.name == "Email") {
                        score = 0.45
                        reason = tr("Username e-mail domain")
                        break
                    }
                }
            }
            if (score > best.confidence) best = CategoryResult(cat.name, round2(score), reason)
        }
        if (item.type == ItemType.CARD && best.confidence < 0.95) {
            return CategoryResult("Finance", 0.8, tr("Payment card item"))
        }
        return best
    }

    fun categorizeAll(items: List<VaultItem>): Map<String, CategoryResult> =
        items.associate { it.key to categorize(it) }

    companion object {
        private val WORD_RE = Regex("[a-z0-9]+")

        internal fun tokens(text: String): Set<String> =
            WORD_RE.findAll(text.lowercase()).map { it.value }.toSet()

        internal fun containsKeyword(text: String, tokens: Set<String>, keyword: String): Boolean =
            if (" " in keyword || "-" in keyword) keyword in text.lowercase() else keyword in tokens
    }
}
