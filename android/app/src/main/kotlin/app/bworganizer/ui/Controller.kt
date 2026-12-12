package app.bworganizer.ui

import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import app.bworganizer.core.ActivityKind
import app.bworganizer.core.AnalysisResult
import app.bworganizer.core.ChangelogEntry
import app.bworganizer.core.Download
import app.bworganizer.core.I18n
import app.bworganizer.core.Session
import app.bworganizer.core.Settings
import app.bworganizer.core.UpdateInfo
import app.bworganizer.core.Updates
import app.bworganizer.core.Vault
import app.bworganizer.core.fmt
import app.bworganizer.core.tr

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

    /** Ask GitHub for a newer release (the app's only network request). */
    fun checkForUpdates(manual: Boolean)

    /** Download (delta when possible), verify and hand the APK to the system installer. */
    fun installUpdate(info: UpdateInfo)
}

/** Update dialogs shown over the app. */
sealed interface UpdatePrompt {
    data class Available(val info: UpdateInfo) : UpdatePrompt
    data class Changelog(val entries: List<ChangelogEntry>) : UpdatePrompt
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
    var updatePrompt by mutableStateOf<UpdatePrompt?>(null)
    var updateStatus by mutableStateOf("")
    var checkingUpdates by mutableStateOf(false)
    var downloadingUpdate by mutableStateOf(false)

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

    // ------------------------------------------------------------- updates
    /** After an update: show what changed since [previous] (nothing on a fresh install). */
    fun showChangelog(previous: String) {
        val entries = Updates.changesSince(previous, versionName)
        if (entries.isNotEmpty()) updatePrompt = UpdatePrompt.Changelog(entries)
    }

    fun updateCheckStarted() {
        checkingUpdates = true
        updateStatus = tr("Checking for updates…")
    }

    fun updateChecked(info: UpdateInfo?, manual: Boolean) {
        checkingUpdates = false
        if (info == null) {
            updateStatus = tr("You have the latest version ({v}).").fmt("v" to versionName)
            if (manual) toast(updateStatus)
        } else {
            updateStatus = tr("Version {v} is available.").fmt("v" to info.version)
            session.addActivity(tr("Update available"), updateStatus, ActivityKind.INFO)
            updatePrompt = UpdatePrompt.Available(info)
        }
        changed()
    }

    fun updateCheckFailed(error: String, manual: Boolean) {
        checkingUpdates = false
        updateStatus = tr("Could not check for updates: {e}").fmt("e" to error)
        if (manual) toast(updateStatus)
        changed()
    }

    fun updateDownloaded(info: UpdateInfo, dl: Download) {
        val kind = if (dl.usedDelta) tr("delta update") else tr("full download")
        val mb = "%.1f".format(java.util.Locale.ROOT, dl.downloaded / (1024.0 * 1024.0))
        updateStatus = tr("Update {v} downloaded ({kind}, {mb} MiB). Confirm the installation.")
            .fmt("v" to info.version, "kind" to kind, "mb" to mb)
        session.addActivity(tr("Update available"), updateStatus, ActivityKind.SUCCESS)
        changed()
    }

    fun updateFailed(error: String) {
        updateStatus = tr("The update could not be installed: {e}").fmt("e" to error)
        failed(tr("Update failed"), error)
    }
}
