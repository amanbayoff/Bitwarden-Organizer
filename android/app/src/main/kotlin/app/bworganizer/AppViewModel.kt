package app.bworganizer

import android.app.Application
import android.app.PendingIntent
import android.content.Context
import android.content.Intent
import android.content.pm.PackageInfo
import android.content.pm.PackageInstaller
import android.content.pm.PackageManager
import android.net.Uri
import android.os.Build
import android.os.Handler
import android.os.Looper
import android.provider.OpenableColumns
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import androidx.lifecycle.AndroidViewModel
import androidx.lifecycle.viewModelScope
import app.bworganizer.core.ExportException
import app.bworganizer.core.ImportException
import app.bworganizer.core.Session
import app.bworganizer.core.Settings
import app.bworganizer.core.UpdateException
import app.bworganizer.core.UpdateInfo
import app.bworganizer.core.Updates
import app.bworganizer.core.fmt
import app.bworganizer.core.tr
import app.bworganizer.ui.Controller
import app.bworganizer.ui.Platform
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import java.io.File
import java.net.HttpURLConnection
import java.net.URL

/** A file picker the activity has to show (Storage Access Framework). */
sealed interface FileRequest {
    data object Import : FileRequest
    data class Export(val name: String) : FileRequest
    data class Report(val name: String) : FileRequest
}

/**
 * Holds the session across configuration changes and does all file I/O.
 * Files are only accessed through URIs the user picked; nothing is written to app storage
 * except the settings, and the imported file is opened read-only.
 */
class AppViewModel(app: Application) : AndroidViewModel(app), Platform {
    private val prefs = app.getSharedPreferences("settings", Context.MODE_PRIVATE)
    val controller = Controller(Session(loadSettings()), this, BuildConfig.VERSION_NAME)
    var request by mutableStateOf<FileRequest?>(null)
    private var sourceUri: Uri? = null
    private var lastExportName: String? = null
    private val main = Handler(Looper.getMainLooper())

    init {
        val current = BuildConfig.VERSION_NAME
        val last = prefs.getString("last_seen_version", null)
        if (last != null && last != current) controller.showChangelog(last)
        if (last != current) prefs.edit().putString("last_seen_version", current).apply()
        if (autoCheck && controller.session.settings.autoUpdateCheck) {
            viewModelScope.launch {
                delay(1500)
                checkForUpdates(false)
            }
        }
    }

    override fun requestImport() {
        request = FileRequest.Import
    }

    override fun requestExport(suggestedName: String) {
        request = FileRequest.Export(suggestedName)
    }

    override fun requestSaveReport(suggestedName: String) {
        request = FileRequest.Report(controller.reportName(lastExportName))
    }

    override fun saveSettings(settings: Settings) {
        prefs.edit()
            .putFloat("confidence", settings.confidenceThreshold.toFloat())
            .putFloat("similarity", settings.similarityThreshold.toFloat())
            .putInt("max_mb", settings.maxImportMb)
            .putString("language", settings.language)
            .putBoolean("cat_folders", settings.categoriesAsFolders)
            .putString("prefix", settings.categoryFolderPrefix)
            .putBoolean("report", settings.writeReport)
            .putBoolean("secure", settings.blockScreenshots)
            .putBoolean("auto_update", settings.autoUpdateCheck)
            .apply()
    }

    private fun loadSettings(): Settings {
        val d = Settings()
        return Settings(
            confidenceThreshold = prefs.getFloat("confidence", d.confidenceThreshold.toFloat()).toDouble().round2(),
            similarityThreshold = prefs.getFloat("similarity", d.similarityThreshold.toFloat()).toDouble().round2(),
            maxImportMb = prefs.getInt("max_mb", d.maxImportMb),
            language = prefs.getString("language", d.language) ?: d.language,
            categoriesAsFolders = prefs.getBoolean("cat_folders", d.categoriesAsFolders),
            categoryFolderPrefix = prefs.getString("prefix", d.categoryFolderPrefix) ?: "",
            writeReport = prefs.getBoolean("report", d.writeReport),
            blockScreenshots = prefs.getBoolean("secure", d.blockScreenshots),
            autoUpdateCheck = prefs.getBoolean("auto_update", d.autoUpdateCheck),
        ).validated()
    }

    private fun Double.round2() = Math.round(this * 100) / 100.0

    private fun displayName(uri: Uri): String? = runCatching {
        getApplication<Application>().contentResolver.query(uri, arrayOf(OpenableColumns.DISPLAY_NAME), null, null, null)
            ?.use { c -> if (c.moveToFirst()) c.getString(0) else null }
    }.getOrNull()

    fun importFrom(uri: Uri) {
        val c = controller
        c.busy = tr("Importing {name}…").fmt("name" to (displayName(uri) ?: ""))
        viewModelScope.launch {
            try {
                val name = withContext(Dispatchers.IO) { displayName(uri) }
                val (vault, analysis) = withContext(Dispatchers.IO) {
                    val max = c.session.settings.maxImportMb.toLong() * 1024 * 1024
                    val bytes = getApplication<Application>().contentResolver.openInputStream(uri)?.use { input ->
                        readLimited(input, max)
                    } ?: throw ImportException(tr("Could not read the file."))
                    c.session.prepare(bytes)
                }
                sourceUri = uri
                c.loaded(vault, analysis, name)
            } catch (e: ImportException) {
                c.failed(tr("Import failed"), e.message ?: "")
            } catch (e: java.io.IOException) {
                c.failed(tr("Import failed"), tr("Could not read the file."))
            } catch (e: SecurityException) {
                c.failed(tr("Import failed"), tr("Could not read the file."))
            }
        }
    }

    /** Reads at most ``max + 1`` bytes so oversized files are rejected without loading them fully. */
    private fun readLimited(input: java.io.InputStream, max: Long): ByteArray {
        val out = java.io.ByteArrayOutputStream()
        val buf = ByteArray(64 * 1024)
        var total = 0L
        while (true) {
            val n = input.read(buf)
            if (n < 0) break
            total += n
            if (total > max) {
                throw ImportException(
                    tr("The file is too large ({size} MiB). Limit is {limit} MiB.")
                        .fmt("size" to "> ${max / (1024 * 1024)}", "limit" to max / (1024 * 1024)),
                )
            }
            out.write(buf, 0, n)
        }
        return out.toByteArray()
    }

    fun exportTo(uri: Uri) {
        val c = controller
        if (uri == sourceUri) {
            c.failed(tr("Export failed"), tr("Choose a new file name: the export must not replace the imported file."))
            return
        }
        c.busy = tr("Exporting…")
        viewModelScope.launch {
            try {
                val name = withContext(Dispatchers.IO) { displayName(uri) }
                val out = withContext(Dispatchers.Default) { c.session.export(name) }
                withContext(Dispatchers.IO) { writeVerified(uri, out.json) }
                lastExportName = name
                c.pendingReport = out.report
                c.busy = null
                c.toast(
                    tr("Export completed") + ": " +
                        tr("Items: {n}, changes applied: {a}").fmt("n" to out.result.itemCountAfter, "a" to out.result.applied),
                )
                c.changed()
            } catch (e: ExportException) {
                c.failed(tr("Export failed"), e.message ?: "")
            } catch (e: java.io.IOException) {
                c.failed(tr("Export failed"), tr("Could not write the file."))
            } catch (e: SecurityException) {
                c.failed(tr("Export failed"), tr("Could not write the file."))
            }
        }
    }

    fun saveReportTo(uri: Uri) {
        val c = controller
        val report = c.pendingReport ?: return
        if (uri == sourceUri) {
            c.failed(tr("Export failed"), tr("Choose a new file name: the export must not replace the imported file."))
            return
        }
        viewModelScope.launch {
            try {
                withContext(Dispatchers.IO) { writeVerified(uri, report) }
                c.pendingReport = null
                c.toast(tr("Report saved"))
                c.changed()
            } catch (e: Exception) {
                c.failed(tr("Export failed"), tr("Could not write the file."))
            }
        }
    }

    /** Write the text, then read it back and compare byte-for-byte. */
    private fun writeVerified(uri: Uri, text: String) {
        val resolver = getApplication<Application>().contentResolver
        val bytes = text.toByteArray(Charsets.UTF_8)
        resolver.openOutputStream(uri, "wt")?.use { it.write(bytes) } ?: throw java.io.IOException("no stream")
        val back = resolver.openInputStream(uri)?.use { it.readBytes() } ?: throw java.io.IOException("no stream")
        if (!back.contentEquals(bytes)) throw ExportException(tr("Export verification failed: written file differs."))
    }

    // ------------------------------------------------------------- updates
    override fun checkForUpdates(manual: Boolean) {
        val c = controller
        if (c.checkingUpdates || c.downloadingUpdate) return
        c.updateCheckStarted()
        viewModelScope.launch {
            try {
                val info = withContext(Dispatchers.IO) { Updates.check(BuildConfig.VERSION_NAME, this@AppViewModel::fetch) }
                c.updateChecked(info, manual)
            } catch (e: UpdateException) {
                c.updateCheckFailed(e.message ?: "", manual)
            } catch (e: java.io.IOException) {
                c.updateCheckFailed("network error: ${e.javaClass.simpleName}", manual)
            } catch (e: SecurityException) {
                c.updateCheckFailed("network error: ${e.javaClass.simpleName}", manual)
            }
        }
    }

    override fun installUpdate(info: UpdateInfo) {
        val c = controller
        val app = getApplication<Application>()
        if (c.downloadingUpdate) return
        if (Build.VERSION.SDK_INT >= 26 && !app.packageManager.canRequestPackageInstalls()) {
            c.toast(tr("Allow installing apps from this source, then check for updates again."))
            val i = Intent(android.provider.Settings.ACTION_MANAGE_UNKNOWN_APP_SOURCES, Uri.parse("package:" + app.packageName))
                .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
            runCatching { app.startActivity(i) }
            return
        }
        c.downloadingUpdate = true
        val label = tr("Downloading update {v}…").fmt("v" to info.version)
        c.busy = label
        viewModelScope.launch {
            try {
                val dl = withContext(Dispatchers.IO) {
                    val current = runCatching { File(app.applicationInfo.sourceDir).readBytes() }.getOrNull()
                    var shown = -1L
                    val dl = Updates.buildNewFile(info, current, BuildConfig.VERSION_NAME, this@AppViewModel::fetch) { done, total ->
                        val pct = if (total > 0) 100 * done / total else -1
                        if (pct != shown) {
                            shown = pct
                            main.post { if (c.downloadingUpdate) c.busy = if (pct >= 0) "$label $pct%" else label }
                        }
                    }
                    val dir = File(app.noBackupFilesDir, "update").apply { mkdirs() }
                    val apk = File(dir, "update.apk")
                    try {
                        apk.writeBytes(dl.data)
                        verifyApk(apk, info.version)
                        installApk(apk)
                    } finally {
                        apk.delete()
                    }
                    dl
                }
                c.busy = null
                c.updateDownloaded(info, dl)
            } catch (e: UpdateException) {
                c.updateFailed(e.message ?: "")
            } catch (e: java.io.IOException) {
                c.updateFailed("network error: ${e.javaClass.simpleName}")
            } catch (e: SecurityException) {
                c.updateFailed(e.javaClass.simpleName)
            } finally {
                c.downloadingUpdate = false
                c.busy = null
            }
        }
    }

    /** HTTPS GET from the allow-listed GitHub hosts only; every redirect is checked. */
    private fun fetch(url: String, maxBytes: Long, progress: ((Long, Long) -> Unit)?): ByteArray {
        var current = Updates.checkUrl(url)
        repeat(6) {
            val conn = URL(current).openConnection() as HttpURLConnection
            conn.instanceFollowRedirects = false
            conn.connectTimeout = 15_000
            conn.readTimeout = 30_000
            conn.setRequestProperty("User-Agent", Updates.USER_AGENT)
            try {
                val code = conn.responseCode
                if (code in 300..399) {
                    val location = conn.getHeaderField("Location") ?: throw UpdateException("network error: redirect")
                    current = Updates.checkUrl(URL(URL(current), location).toString())
                    return@repeat
                }
                if (code != 200) throw UpdateException("network error: HTTP $code")
                return conn.inputStream.use { Updates.readLimited(it, conn.contentLengthLong, maxBytes, progress) }
            } finally {
                conn.disconnect()
            }
        }
        throw UpdateException("network error: too many redirects")
    }

    /** Same package, the announced version and (where Android reports it) the same signing key. */
    private fun verifyApk(apk: File, version: String) {
        val app = getApplication<Application>()
        val pm = app.packageManager
        val flags = if (Build.VERSION.SDK_INT >= 28) {
            PackageManager.GET_SIGNING_CERTIFICATES
        } else {
            @Suppress("DEPRECATION")
            PackageManager.GET_SIGNATURES
        }
        val archive = pm.getPackageArchiveInfo(apk.path, flags) ?: throw UpdateException("the downloaded file is not a valid APK")
        if (archive.packageName != app.packageName || archive.versionName != version) {
            throw UpdateException("the downloaded APK does not match the announced update")
        }
        val installed = signers(pm.getPackageInfo(app.packageName, flags))
        val incoming = signers(archive)
        if (installed.isNotEmpty() && incoming.isNotEmpty() && installed != incoming) {
            throw UpdateException("the update is not signed with the app's key")
        }
    }

    private fun signers(p: PackageInfo): Set<String> {
        val sigs = if (Build.VERSION.SDK_INT >= 28) {
            p.signingInfo?.apkContentsSigners
        } else {
            @Suppress("DEPRECATION")
            p.signatures
        }
        return sigs?.map { Updates.sha256(it.toByteArray()) }?.toSet() ?: emptySet()
    }

    /** Hands the APK to the system installer; Android asks the user to confirm. */
    private fun installApk(apk: File) {
        val app = getApplication<Application>()
        val installer = app.packageManager.packageInstaller
        val params = PackageInstaller.SessionParams(PackageInstaller.SessionParams.MODE_FULL_INSTALL)
        params.setAppPackageName(app.packageName)
        val id = installer.createSession(params)
        installer.openSession(id).use { session ->
            apk.inputStream().use { input ->
                session.openWrite("update.apk", 0, apk.length()).use { out ->
                    input.copyTo(out)
                    session.fsync(out)
                }
            }
            val flags = PendingIntent.FLAG_UPDATE_CURRENT or (if (Build.VERSION.SDK_INT >= 31) PendingIntent.FLAG_MUTABLE else 0)
            val intent = Intent(app, InstallReceiver::class.java).setPackage(app.packageName)
            session.commit(PendingIntent.getBroadcast(app, id, intent, flags).intentSender)
        }
    }

    companion object {
        /** Tests switch the automatic start-up check off (no network in unit tests). */
        @Volatile
        var autoCheck = true
    }
}
