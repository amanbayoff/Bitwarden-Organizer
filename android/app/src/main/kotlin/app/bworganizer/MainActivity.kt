package app.bworganizer

import android.os.Bundle
import android.view.WindowManager
import androidx.activity.ComponentActivity
import androidx.activity.compose.BackHandler
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.activity.result.contract.ActivityResultContracts
import androidx.activity.viewModels
import androidx.compose.runtime.LaunchedEffect
import app.bworganizer.ui.App
import app.bworganizer.ui.Page

class MainActivity : ComponentActivity() {
    private val vm: AppViewModel by viewModels()

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        enableEdgeToEdge()
        applySecureFlag(vm.controller.session.settings.blockScreenshots)
        setContent {
            val c = vm.controller
            val open = rememberLauncherForActivityResult(ActivityResultContracts.OpenDocument()) { uri ->
                if (uri != null) vm.importFrom(uri)
            }
            val createJson = rememberLauncherForActivityResult(ActivityResultContracts.CreateDocument("application/json")) { uri ->
                if (uri != null) vm.exportTo(uri)
            }
            val createReport = rememberLauncherForActivityResult(ActivityResultContracts.CreateDocument("text/markdown")) { uri ->
                if (uri != null) vm.saveReportTo(uri)
            }
            LaunchedEffect(vm.request) {
                when (val r = vm.request) {
                    null -> {}
                    FileRequest.Import -> open.launch(arrayOf("application/json", "text/plain", "application/octet-stream"))
                    is FileRequest.Export -> createJson.launch(r.name)
                    is FileRequest.Report -> createReport.launch(r.name)
                }
                vm.request = null
            }
            LaunchedEffect(c.revision) { applySecureFlag(c.session.settings.blockScreenshots) }
            BackHandler(enabled = c.page != Page.DASHBOARD) { c.navigate(Page.DASHBOARD) }
            App(c)
        }
    }

    private fun applySecureFlag(on: Boolean) {
        if (on) {
            window.setFlags(WindowManager.LayoutParams.FLAG_SECURE, WindowManager.LayoutParams.FLAG_SECURE)
        } else {
            window.clearFlags(WindowManager.LayoutParams.FLAG_SECURE)
        }
    }
}
