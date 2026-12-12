package app.bworganizer.ui

import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import app.bworganizer.core.I18n
import app.bworganizer.core.fmt
import app.bworganizer.core.tr

/** "Update available" and "What's new" dialogs. */
@Composable
fun UpdateDialogs(c: Controller) {
    when (val p = c.updatePrompt) {
        null -> {}
        is UpdatePrompt.Available -> AlertDialog(
            onDismissRequest = { c.updatePrompt = null },
            containerColor = Palette.PANEL,
            title = { Text(tr("Update available")) },
            text = {
                Notes(
                    tr("A new version {v} is available (you have {cur}).").fmt("v" to p.info.version, "cur" to c.versionName),
                    listOf(tr("Version {v}").fmt("v" to p.info.version) to p.info.notesFor(I18n.language)),
                )
            },
            confirmButton = {
                TextButton(
                    onClick = {
                        c.updatePrompt = null
                        c.platform.installUpdate(p.info)
                    },
                    modifier = Modifier.testTag("update_now"),
                ) { Text(tr("Update now"), color = Palette.ACCENT, fontWeight = FontWeight.SemiBold) }
            },
            dismissButton = {
                TextButton(onClick = { c.updatePrompt = null }, modifier = Modifier.testTag("later")) {
                    Text(tr("Later"), color = Palette.TEXT_2)
                }
            },
        )
        is UpdatePrompt.Changelog -> AlertDialog(
            onDismissRequest = { c.updatePrompt = null },
            containerColor = Palette.PANEL,
            title = { Text(tr("What's new")) },
            text = {
                Notes(
                    tr("Bitwarden Organizer was updated to version {v}.").fmt("v" to c.versionName),
                    p.entries.map { tr("Version {v}").fmt("v" to it.version) to it.notesFor(I18n.language) },
                )
            },
            confirmButton = {
                TextButton(onClick = { c.updatePrompt = null }, modifier = Modifier.testTag("ok")) {
                    Text(tr("OK"), color = Palette.ACCENT)
                }
            },
        )
    }
}

@Composable
private fun Notes(intro: String, sections: List<Pair<String, List<String>>>) {
    Column(Modifier.verticalScroll(rememberScrollState()).testTag("update_notes")) {
        Text(intro)
        sections.forEach { (title, lines) ->
            Spacer(Modifier.height(10.dp))
            Text(title, fontWeight = FontWeight.SemiBold, color = Palette.ACCENT)
            lines.forEach { Text("• $it", fontSize = 13.sp, modifier = Modifier.padding(top = 3.dp)) }
        }
    }
}
