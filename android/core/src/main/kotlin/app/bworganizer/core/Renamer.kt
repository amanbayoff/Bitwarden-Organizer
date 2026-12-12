package app.bworganizer.core

import app.bworganizer.core.generated.ABBREVIATIONS
import app.bworganizer.core.generated.BRANDS
import app.bworganizer.core.generated.FILLER

data class RenameSuggestion(
    val itemKey: String,
    val original: String,
    val suggested: String,
    val confidence: Double,
    val reason: String,
)

/** Smart rename suggestions - port of the desktop's app/core/renamer.py. Never applied automatically. */
object Renamer {
    private val SEPARATORS = setOf("-", "–", "—", "/", "·")
    private val SPLIT_RE = Regex("[\\s_|]+")
    private val DOMAIN_TOKEN_RE = Regex("^(https?://)?([a-z0-9-]+\\.)+[a-z]{2,}(/.*)?$", RegexOption.IGNORE_CASE)
    private const val CLEAN_CHARS = " .,;:!?()[]{}\"'-"

    private fun clean(tok: String) = tok.trim { it in CLEAN_CHARS }

    // Python str predicates (Unicode aware)
    private fun isUpper(s: String) = s.any { it.isLetter() && (it.isUpperCase() || it.isTitleCase()) } &&
        s.none { it.isLowerCase() }
    private fun isLower(s: String) = s.any { it.isLowerCase() } && s.none { it.isUpperCase() || it.isTitleCase() }
    private fun isAlpha(s: String) = s.isNotEmpty() && s.all { it.isLetter() }

    private fun caseWord(tok: String): String {
        if (tok.isEmpty()) return tok
        if ("@" in tok || tok.any { it.isDigit() }) return tok
        if (isUpper(tok) && tok.length <= 4 && isAlpha(tok)) return tok
        if (!isLower(tok) && !isUpper(tok)) return tok
        return tok.substring(0, 1).uppercase() + tok.substring(1).lowercase()
    }

    private fun brandForDomain(domain: String): Pair<String, Boolean> {
        val label = Domains.domainLabel(domain)
        val key = label.replace("-", "")
        BRANDS[key]?.let { return it to true }
        return (if (label.isNotEmpty()) label.substring(0, 1).uppercase() + label.substring(1) else "") to false
    }

    /** Returns (suggested name, confidence, reason). */
    fun suggestName(name: String, websiteDomain: String = ""): Triple<String, Double, String> {
        val raw = name.trim()
        val tokens = SPLIT_RE.split(raw).map { if (it in SEPARATORS) it else clean(it) }.filter { it.isNotEmpty() }
        var out = mutableListOf<Pair<String, String>>()
        var knownBrand = false
        var domainBrand = false
        for (tok in tokens) {
            val low = tok.lowercase()
            if (tok in SEPARATORS) {
                out += tok to "sep"; continue
            }
            if (DOMAIN_TOKEN_RE.matches(tok) && "@" !in tok) {
                val (brand, known) = brandForDomain(Domains.extractHost(tok))
                if (brand.isNotEmpty()) {
                    out += brand to "brand"
                    knownBrand = knownBrand || known
                    domainBrand = true
                    continue
                }
            }
            val key = low.replace("-", "").replace(".", "")
            when {
                key in BRANDS -> { out += BRANDS.getValue(key) to "brand"; knownBrand = true }
                low in FILLER -> out += tok to "filler"
                else -> out += tok to "word"
            }
        }
        var hasBrand = out.any { it.second == "brand" }
        if (!hasBrand && websiteDomain.isNotEmpty() && out.all { it.second == "filler" || it.second == "sep" }) {
            val (brand, known) = brandForDomain(websiteDomain)
            if (brand.isNotEmpty()) {
                out = (listOf(brand to "brand") + out).toMutableList()
                hasBrand = true; knownBrand = known; domainBrand = true
            }
        }
        if (out.isEmpty()) return Triple(raw, 0.0, "Nothing to suggest")
        val wordsPresent = out.any { it.second == "word" }
        val result = mutableListOf<String>()
        val seenBrands = HashSet<String>()
        for ((text, kind) in out) {
            when (kind) {
                "brand" -> if (seenBrands.add(text.lowercase())) result += text
                "sep" -> result += text
                "filler" -> if (!(hasBrand && !wordsPresent)) result += ABBREVIATIONS[text.lowercase()] ?: caseWord(text)
                else -> result += ABBREVIATIONS[text.lowercase()] ?: caseWord(text)
            }
        }
        while (result.isNotEmpty() && result.last() in SEPARATORS) result.removeAt(result.size - 1)
        while (result.isNotEmpty() && result.first() in SEPARATORS) result.removeAt(0)
        val suggested = result.joinToString(" ").trim().ifEmpty { raw }
        return when {
            knownBrand -> Triple(suggested, 0.95, tr("Recognised brand name"))
            domainBrand -> Triple(suggested, 0.85, tr("Derived from website domain"))
            else -> Triple(suggested, 0.6, tr("Standardised capitalisation"))
        }
    }

    fun suggestRenames(items: List<VaultItem>): List<RenameSuggestion> = items.mapNotNull { it ->
        val (s, c, r) = suggestName(it.name, it.primaryDomain)
        if (s.isNotEmpty() && s != it.name && c > 0) RenameSuggestion(it.key, it.name, s, c, r) else null
    }
}
