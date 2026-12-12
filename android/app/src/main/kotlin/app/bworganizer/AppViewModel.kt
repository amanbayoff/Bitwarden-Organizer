package app.bworganizer

import android.app.Application
import android.content.Context
import android.net.Uri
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
import app.bworganizer.core.fmt
import app.bworganizer.core.tr
import app.bworganizer.ui.Controller
import app.bworganizer.ui.Platform
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext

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
}
