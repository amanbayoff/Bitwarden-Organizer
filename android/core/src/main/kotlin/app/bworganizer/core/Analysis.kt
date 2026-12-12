package app.bworganizer.core

class AnalysisResult(
    val categories: Map<String, CategoryResult> = emptyMap(),
    val duplicates: List<DuplicateGroup> = emptyList(),
    val passkeys: PasskeyReport = PasskeyReport(),
    val renames: List<RenameSuggestion> = emptyList(),
    val merges: List<MergeSuggestion> = emptyList(),
    val timings: Map<String, Double> = emptyMap(),
) {
    val duplicateKeys: Set<String> by lazy { duplicates.flatMap { it.itemKeys }.toSet() }
    fun uncategorizedCount() = categories.values.count { it.isUncategorized }
    fun categoryCounts(): Map<String, Int> {
        val out = LinkedHashMap<String, Int>()
        for (r in categories.values) out[r.category] = (out[r.category] ?: 0) + 1
        return out
    }
}

data class VaultStats(
    val total: Int,
    val logins: Int,
    val notes: Int,
    val cards: Int,
    val identities: Int,
    val otherTypes: Int,
    val passkeys: Int,
    val passkeyItems: Int,
    val duplicateGroups: Int,
    val duplicateItems: Int,
    val uncategorized: Int,
) {
    fun pct(n: Int): Double = if (total > 0) 100.0 * n / total else 0.0

    companion object {
        val EMPTY = VaultStats(0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0)
    }
}

object Analysis {
    fun stats(vault: Vault?, analysis: AnalysisResult?): VaultStats {
        if (vault == null) return VaultStats.EMPTY
        val c = vault.countByType()
        val a = analysis ?: AnalysisResult()
        return VaultStats(
            total = vault.items.size,
            logins = c.getValue(ItemType.LOGIN),
            notes = c.getValue(ItemType.SECURE_NOTE),
            cards = c.getValue(ItemType.CARD),
            identities = c.getValue(ItemType.IDENTITY),
            otherTypes = c.getValue(ItemType.SSH_KEY) + c.getValue(ItemType.UNKNOWN),
            passkeys = a.passkeys.passkeys.size,
            passkeyItems = a.passkeys.itemKeys.size,
            duplicateGroups = a.duplicates.size,
            duplicateItems = a.duplicateKeys.size,
            uncategorized = a.uncategorizedCount(),
        )
    }

    fun analyze(
        vault: Vault,
        categorizer: Categorizer = Categorizer(),
        similarityThreshold: Double = 0.88,
        progress: ((Int, String) -> Unit)? = null,
    ): AnalysisResult {
        val timings = LinkedHashMap<String, Double>()
        fun <T> step(name: String, pct: Int, fn: () -> T): T {
            val t0 = System.nanoTime()
            progress?.invoke(pct, name)
            val out = fn()
            timings[name] = (System.nanoTime() - t0) / 1e9
            return out
        }
        val cats = step(tr("Categorizing"), 40) { categorizer.categorizeAll(vault.items) }
        val dups = step(tr("Scanning duplicates"), 60) { DuplicateDetector(similarityThreshold).detect(vault.items) }
        val pk = step(tr("Detecting passkeys"), 80) { PasskeyDetector.detect(vault.items) }
        val ren = step(tr("Suggesting names"), 90) { Renamer.suggestRenames(vault.items) }
        val mer = step(tr("Finding passkeys to merge"), 95) { Merger.suggest(vault) }
        progress?.invoke(100, tr("Done"))
        return AnalysisResult(cats, dups, pk, ren, mer, timings)
    }
}
