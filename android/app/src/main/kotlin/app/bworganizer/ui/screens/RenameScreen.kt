package app.bworganizer.ui.screens

import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Check
import androidx.compose.material.icons.filled.Clear
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import app.bworganizer.core.ChangeAction
import app.bworganizer.core.fmt
import app.bworganizer.core.pct
import app.bworganizer.core.tr
import app.bworganizer.ui.ActionButton
import app.bworganizer.ui.Badge
import app.bworganizer.ui.BwoCard
import app.bworganizer.ui.CheckRow
import app.bworganizer.ui.Controller
import app.bworganizer.ui.EmptyState
import app.bworganizer.ui.InfoDialog
import app.bworganizer.ui.PageColumn
import app.bworganizer.ui.Palette
import app.bworganizer.ui.TextInputDialog
import app.bworganizer.ui.Tone

@Composable
fun RenameScreen(c: Controller) {
    c.revision
    val s = c.session
    val a = s.analysis
    var checked by remember { mutableStateOf(setOf<String>()) }
    var edited by remember { mutableStateOf(mapOf<String, String>()) }
    var editing by remember { mutableStateOf<String?>(null) }
    var info by remember { mutableStateOf<String?>(null) }

    PageColumn(
        "Smart Rename",
        "Standardised names generated from brands and websites. Tap a suggestion to edit it. " +
            "Nothing is renamed without approval.",
    ) {
        if (a == null || s.vault == null) {
            item { EmptyState(tr("Import a Bitwarden JSON export first.")) }
            return@PageColumn
        }
        val rows = a.renames
        item {
            Text(tr("{n} selected · {m} shown").fmt("n" to checked.size, "m" to rows.size), color = Palette.TEXT_2, fontSize = 13.sp)
            Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                ActionButton(tr("Select All"), Icons.Filled.Check) { checked = rows.map { it.itemKey }.toSet() }
                ActionButton(tr("Select None"), Icons.Filled.Clear) { checked = emptySet() }
            }
            ActionButton(
                tr("Queue Selected for Review"), Icons.Filled.Check, Tone.PRIMARY, enabled = checked.isNotEmpty(),
                modifier = Modifier.fillMaxWidth().testTag("queue_renames"),
            ) {
                val names = rows.filter { it.itemKey in checked }.associate { it.itemKey to (edited[it.itemKey] ?: it.suggested) }
                val out = s.queueRenames(names)
                if (out.errors.isNotEmpty()) info = out.errors.joinToString("\n")
                c.toast(tr("Rename proposals added: {n}").fmt("n" to out.added))
                checked = emptySet()
                c.changed()
            }
        }
        if (rows.isEmpty()) item { EmptyState(tr("No items")) }
        items(rows.size) { i ->
            val r = rows[i]
            val existing = s.review.find(r.itemKey, ChangeAction.RENAME)
            BwoCard(padding = 4) {
                CheckRow(r.itemKey in checked, { on -> checked = if (on) checked + r.itemKey else checked - r.itemKey }, Modifier.testTag("ren_${r.itemKey}")) {
                    Text(r.original.ifEmpty { tr("(unnamed)") }, color = Palette.TEXT_2, fontSize = 13.sp)
                    Text(
                        "→ " + (edited[r.itemKey] ?: r.suggested),
                        color = Palette.ACCENT,
                        modifier = Modifier.clickable { editing = r.itemKey }.testTag("edit_${r.itemKey}"),
                    )
                    Row(horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                        Badge(pct(r.confidence), if (r.confidence >= 0.9) Palette.SUCCESS else if (r.confidence >= 0.7) Palette.WARNING else Palette.ERROR)
                        if (existing != null) Badge(tr(existing.status.value), Palette.status(existing.status.value))
                    }
                    Text(r.reason, color = Palette.TEXT_2, fontSize = 12.sp)
                }
            }
        }
    }
    editing?.let { key ->
        val r = a?.renames?.firstOrNull { it.itemKey == key }
        if (r != null) {
            TextInputDialog(tr("Suggested Name"), tr("Name"), edited[key] ?: r.suggested, onDismiss = { editing = null }) { v ->
                if (v.isBlank()) {
                    info = tr("A name cannot be empty.")
                } else {
                    edited = edited + (key to v.trim())
                    checked = checked + key
                }
                editing = null
            }
        } else editing = null
    }
    info?.let { InfoDialog(tr("Invalid name"), it) { info = null } }
}
