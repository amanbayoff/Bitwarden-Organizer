package app.bworganizer.core

import kotlin.math.roundToInt

data class Settings(
    val confidenceThreshold: Double = 0.7,
    val similarityThreshold: Double = 0.88,
    val maxImportMb: Int = 512,
    val language: String = I18n.RUSSIAN,
    val categoriesAsFolders: Boolean = true,
    val categoryFolderPrefix: String = "",
    val writeReport: Boolean = true,
    val blockScreenshots: Boolean = true,
    val autoUpdateCheck: Boolean = true,
) {
    fun validated() = copy(
        confidenceThreshold = confidenceThreshold.coerceIn(0.0, 1.0),
        similarityThreshold = similarityThreshold.coerceIn(0.5, 1.0),
        maxImportMb = maxImportMb.coerceIn(1, 2048),
        language = if (language == I18n.ENGLISH) I18n.ENGLISH else I18n.RUSSIAN,
        categoryFolderPrefix = categoryFolderPrefix.trim(),
    )
}

enum class ActivityKind { INFO, SUCCESS, WARNING, ERROR }

data class Activity(val title: String, val detail: String, val kind: ActivityKind, val time: Long = System.currentTimeMillis())

/** Outcome of a bulk proposal: number added plus per-item refusals (already translated). */
data class ProposeOutcome(val added: Int, val errors: List<String> = emptyList())

fun pct(x: Double): String = "${(x * 100).roundToInt()}%"

/**
 * Application state without any Android dependency (mirrors app/services/app_state.py),
 * so that every UI action can be unit-tested on the JVM.
 */
class Session(settings: Settings = Settings()) {
    var settings: Settings = settings.validated()
        private set
    var vault: Vault? = null
        private set
    var analysis: AnalysisResult? = null
        private set
    var sourceName: String? = null
        private set
    val review = ReviewManager()
    val activity = ArrayList<Activity>()

    var categorizer = Categorizer()
        private set

    val hasVault: Boolean get() = vault != null

    fun stats(): VaultStats = Analysis.stats(vault, analysis)

    fun addActivity(title: String, detail: String = "", kind: ActivityKind = ActivityKind.INFO) {
        activity.add(0, Activity(title, detail, kind))
        while (activity.size > 200) activity.removeAt(activity.size - 1)
    }

    /** Parse and analyse (no state change) - safe to run on a background thread. */
    fun prepare(data: ByteArray): Pair<Vault, AnalysisResult> {
        val v = Importer.parseBytes(data, settings.maxImportMb.toLong() * 1024 * 1024)
        return v to Analysis.analyze(v, categorizer, settings.similarityThreshold)
    }

    fun setVault(v: Vault, a: AnalysisResult, name: String?) {
        vault = v
        analysis = a
        sourceName = name
        review.clear()
        val s = stats()
        v.warnings.take(5).forEach { addActivity(tr("Import warning"), it, ActivityKind.WARNING) }
        addActivity(tr("Passkey scan completed"), tr("Passkeys detected: {n}").fmt("n" to s.passkeys))
        addActivity(tr("Duplicate scan completed"), tr("Potential duplicate groups found: {n}").fmt("n" to s.duplicateGroups))
        val cats = a.categoryCounts().count { it.value > 0 }
        addActivity(
            tr("Categorization finished"),
            tr("Categories used: {c}, uncategorized: {u}").fmt("c" to cats, "u" to s.uncategorized),
            ActivityKind.SUCCESS,
        )
        addActivity(tr("Import completed"), tr("Items loaded successfully: {n}").fmt("n" to s.total), ActivityKind.SUCCESS)
    }

    fun reanalyze() {
        val v = vault ?: return
        analysis = Analysis.analyze(v, categorizer, settings.similarityThreshold)
        addActivity(tr("Analysis refreshed"), tr("Rules and thresholds re-applied"))
    }

    fun updateSettings(s: Settings) {
        settings = s.validated()
        I18n.language = settings.language
        addActivity(tr("Settings saved"), "", ActivityKind.SUCCESS)
        reanalyze()
    }

    fun setCategories(categories: List<Category>?) {
        categorizer = Categorizer(categories)
        reanalyze()
    }

    // ------------------------------------------------------------ queries
    fun categoryOf(item: VaultItem): CategoryResult {
        val ch = review.find(item.key, ChangeAction.CHANGE_CATEGORY)
        if (ch != null && ch.status != ChangeStatus.REJECTED) {
            return CategoryResult(ch.proposed, 1.0, tr("Manual ({status})").fmt("status" to tr(ch.status.value).lowercase()))
        }
        return analysis?.categories?.get(item.key) ?: CategoryResult(OTHER, 0.0, tr("Not analysed"))
    }

    /** Untranslated status key (as on the desktop). */
    fun itemStatus(item: VaultItem): String {
        val del = review.find(item.key, ChangeAction.DELETE)
        if (del != null && del.status != ChangeStatus.REJECTED) return "Marked for deletion"
        if (item.key in review.keysWithPending()) return "Change proposed"
        val a = analysis
        if (a != null && item.key in a.passkeys.itemKeys) return "Passkey"
        if (a != null && item.key in a.duplicateKeys) return "Duplicate"
        val c = categoryOf(item)
        if (c.isUncategorized) return "Uncategorized"
        if (c.confidence < settings.confidenceThreshold) return "Suggestion"
        return "OK"
    }

    fun folderDisplay(item: VaultItem) = item.folderName.ifEmpty { tr("No Folder") }

    // ----------------------------------------------------------- proposals
    fun propose(item: VaultItem, action: ChangeAction, original: String, proposed: String, source: String) =
        review.propose(item.key, item.name, action, original, proposed, source)

    fun proposeMerge(source: VaultItem, target: VaultItem, origin: String): ProposedChange {
        val b = Merger.blockers(source, target)
        if (b.isNotEmpty()) throw ReviewException(b.joinToString("\n"))
        return review.propose(
            source.key, source.name, ChangeAction.MERGE,
            source.name.ifEmpty { tr("(unnamed)") }, target.name.ifEmpty { tr("(unnamed)") }, origin, targetKey = target.key,
        )
    }

    fun proposeMerges(pairs: List<Pair<String, String>>, origin: String = tr("Merge detector")): ProposeOutcome {
        val v = vault ?: return ProposeOutcome(0)
        var n = 0
        val errors = ArrayList<String>()
        for ((s, t) in pairs) {
            val src = v.itemByKey(s) ?: continue
            val tgt = v.itemByKey(t) ?: continue
            try {
                proposeMerge(src, tgt, origin); n++
            } catch (e: ReviewException) {
                errors += "${src.name}: ${e.message}"
            }
        }
        if (n > 0) addActivity(tr("Merge proposed"), tr("Merge proposals added: {n}").fmt("n" to n))
        return ProposeOutcome(n, errors)
    }

    fun queueConfidentCategories(): Int {
        val v = vault ?: return 0
        val thr = settings.confidenceThreshold
        var n = 0
        for (it in v.items) {
            val r = analysis?.categories?.get(it.key) ?: continue
            if (r.isUncategorized || r.confidence < thr) continue
            if (it.folderName == r.category || review.find(it.key, ChangeAction.CHANGE_CATEGORY) != null) continue
            try {
                propose(it, ChangeAction.CHANGE_CATEGORY, it.folderName.ifEmpty { tr("No Folder") }, r.category,
                    tr("Smart category ({p})").fmt("p" to pct(r.confidence)))
                n++
            } catch (_: ReviewException) {
            }
        }
        addActivity(tr("Category suggestions queued"), tr("Proposals added: {n}").fmt("n" to n))
        return n
    }

    fun changeCategory(keys: Collection<String>, category: String): Int {
        val v = vault ?: return 0
        var n = 0
        for (k in keys) {
            val it = v.itemByKey(k) ?: continue
            try {
                propose(it, ChangeAction.CHANGE_CATEGORY, it.folderName.ifEmpty { tr("No Folder") }, category, tr("Manual")); n++
            } catch (_: ReviewException) {
            }
        }
        if (n > 0) addActivity(tr("Category change proposed"), tr("{n} items → {c}").fmt("n" to n, "c" to tr(category)))
        return n
    }

    fun moveToFolder(keys: Collection<String>, folder: String): Int {
        val v = vault ?: return 0
        val name = folder.trim()
        if (name.isEmpty()) return 0
        var n = 0
        for (k in keys) {
            val it = v.itemByKey(k) ?: continue
            try {
                propose(it, ChangeAction.MOVE_FOLDER, it.folderName.ifEmpty { tr("No Folder") }, name, tr("Manual")); n++
            } catch (_: ReviewException) {
            }
        }
        if (n > 0) addActivity(tr("Change proposed"), tr("{n} items → {c}").fmt("n" to n, "c" to name))
        return n
    }

    /** Rename proposals; ``names`` maps item key -> (possibly edited) suggested name. */
    fun queueRenames(names: Map<String, String>): ProposeOutcome {
        val v = vault ?: return ProposeOutcome(0)
        val conf = analysis?.renames?.associate { it.itemKey to it.confidence } ?: emptyMap()
        var n = 0
        val errors = ArrayList<String>()
        for ((k, name) in names) {
            val it = v.itemByKey(k) ?: continue
            try {
                propose(it, ChangeAction.RENAME, it.name, name.trim(), tr("Smart rename ({p})").fmt("p" to pct(conf[k] ?: 1.0))); n++
            } catch (e: ReviewException) {
                errors += "${it.name}: ${e.message}"
            }
        }
        addActivity(tr("Renames queued"), tr("Rename proposals added: {n}").fmt("n" to n))
        return ProposeOutcome(n, errors)
    }

    /** Null when allowed; otherwise the (translated) reason why deletion is refused. */
    fun duplicateDeletionProblem(checked: Set<String>): String? {
        val a = analysis ?: return null
        for (g in a.duplicates) {
            if (g.itemKeys.isNotEmpty() && g.itemKeys.all { it in checked }) {
                return tr("{group}: leave at least one item unchecked to keep it.").fmt("group" to "#${g.groupId}")
            }
        }
        return null
    }

    fun checkedContainPasskey(keys: Collection<String>) = keys.any { vault?.itemByKey(it)?.hasPasskey == true }

    fun markForDeletion(keys: Collection<String>, origin: String = tr("Duplicate detector")): Int {
        val v = vault ?: return 0
        var n = 0
        for (k in keys) {
            val it = v.itemByKey(k) ?: continue
            try {
                propose(it, ChangeAction.DELETE, it.name.ifEmpty { tr("(item)") }, tr("Delete item"), origin); n++
            } catch (_: ReviewException) {
            }
        }
        addActivity(tr("Deletion proposed"), tr("Duplicate items marked: {n}").fmt("n" to n), ActivityKind.WARNING)
        return n
    }

    /** Deletions among ``ids`` that still need explicit confirmation before approval. */
    fun deletionsToConfirm(ids: Collection<Int>) = ids.count {
        val c = review.get(it)
        c.action == ChangeAction.DELETE && c.status != ChangeStatus.APPROVED
    }

    // -------------------------------------------------------------- export
    data class ExportOutput(val result: ExportResult, val json: String, val report: String?)

    fun export(outputName: String?): ExportOutput {
        val v = vault ?: throw ExportException(tr("Import a Bitwarden JSON export first."))
        val opts = ExportOptions(settings.categoriesAsFolders, settings.categoryFolderPrefix, settings.writeReport)
        val res = Exporter.build(v, review.changes, opts)
        val text = Exporter.serialize(res.document)
        // Verify the serialized text round-trips before anything is written.
        if (kotlinx.serialization.json.Json.parseToJsonElement(text) != res.document) {
            throw ExportException(tr("Export verification failed: written file differs."))
        }
        val report = if (settings.writeReport) Exporter.summaryReport(review.changes, res, sourceName, outputName) else null
        addActivity(
            tr("Export completed"),
            tr("Items: {n}, changes applied: {a}").fmt("n" to res.itemCountAfter, "a" to res.applied),
            ActivityKind.SUCCESS,
        )
        return ExportOutput(res, text, report)
    }
}
