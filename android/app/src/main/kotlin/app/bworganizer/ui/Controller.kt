package app.bworganizer.ui

import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import app.bworganizer.core.AnalysisResult
import app.bworganizer.core.I18n
import app.bworganizer.core.Session
import app.bworganizer.core.Settings
import app.bworganizer.core.Vault

enum class Page(val title: String, val subtitle: String) {
    DASHBOARD("Dashboard", "Organize. Clean. Stay Secure."),
    ALL_ITEMS("All Items", "Search, filter and inspect every item. Passwords are never displayed."),
    CATEGORIES(
        "Categories",
        "Smart categories from domains, names and folders. Uncertain matches stay " +
            "suggestions until you queue and approve them.",
    ),
    DUPLICATES(
        "Duplicates",
        "Exact, likely and similar entries compared by website, username and name. " +
            "Passwords are never compared or shown.",
    ),
    PASSKEYS("Passkeys", "Passkeys are listed separately from ordinary logins. Their data is never changed."),
    RENAME(
        "Smart Rename",
        "Standardised names generated from brands and websites. Tap a suggestion to edit it. " +
            "Nothing is renamed without approval.",
    ),
    REVIEW(
        "Review Changes",
        "Every proposal must be approved before it is written to the export. " +
            "Rejected and pending changes are never applied.",
    ),
    SETTINGS("Settings", "Analysis thresholds, export behaviour and privacy information."),
}

/** Platform services (implemented by the Android activity; fakes in tests). */
interface Platform {
    fun requestImport()
    fun requestExport(suggestedName: String)
    fun requestSaveReport(suggestedName: String)
    fun saveSettings(settings: Settings)
}

/**
 * UI state holder. All vault logic lives in [Session] (core module); this class only adds
 * observable state for Compose. Call [changed] after mutating the session.
 */
class Controller(val session: Session, val platform: Platform, val versionName: String = "") {
    var revision by mutableIntStateOf(0)
        private set
    var page by mutableStateOf(Page.DASHBOARD)
    var busy by mutableStateOf<String?>(null)
    var message by mutableStateOf<String?>(null)
    var language by mutableStateOf(session.settings.language)
        private set
    /** Report of the last export, kept until saved. */
    var pendingReport by mutableStateOf<String?>(null)
    var allItemsFilter by mutableStateOf("")

    init {
        I18n.language = session.settings.language
    }

    fun changed() {
        revision++
    }

    fun navigate(p: Page) {
        page = p
    }

    fun toast(text: String) {
        message = text
    }

    fun loaded(vault: Vault, analysis: AnalysisResult, name: String?) {
        session.setVault(vault, analysis, name)
        pendingReport = null
        busy = null
        changed()
    }

    fun failed(title: String, detail: String) {
        busy = null
        session.addActivity(title, detail, app.bworganizer.core.ActivityKind.ERROR)
        message = "$title: $detail"
        changed()
    }

    fun exportName(): String {
        val src = session.sourceName ?: "vault.json"
        val stem = src.substringBeforeLast('.', src)
        return stem + "_organized.json"
    }

    fun reportName(exportName: String?): String =
        (exportName ?: exportName()).let { it.substringBeforeLast('.', it) } + "_report.md"

    fun updateSettings(s: Settings) {
        session.updateSettings(s)
        platform.saveSettings(session.settings)
        language = session.settings.language
        changed()
    }
}
