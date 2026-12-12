package app.bworganizer.ui.screens

import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Delete
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import app.bworganizer.core.ChangeAction
import app.bworganizer.core.DuplicateKind
import app.bworganizer.core.fmt
import app.bworganizer.core.pct
import app.bworganizer.core.tr
import app.bworganizer.ui.ActionButton
import app.bworganizer.ui.Badge
import app.bworganizer.ui.BwoCard
import app.bworganizer.ui.CheckRow
import app.bworganizer.ui.ConfirmDialog
import app.bworganizer.ui.Controller
import app.bworganizer.ui.EmptyState
import app.bworganizer.ui.InfoDialog
import app.bworganizer.ui.PageColumn
import app.bworganizer.ui.Palette
import app.bworganizer.ui.Tone

@Composable
fun DuplicatesScreen(c: Controller) {
    c.revision
    val s = c.session
    val a = s.analysis
    var checked by remember { mutableStateOf(setOf<String>()) }
    var confirm by remember { mutableStateOf(false) }
    var info by remember { mutableStateOf<Pair<String, String>?>(null) }

    PageColumn(
        "Duplicates",
        "Exact, likely and similar entries compared by website, username and name. " +
            "Passwords are never compared or shown.",
    ) {
        val vault = s.vault
        if (vault == null || a == null) {
            item { EmptyState(tr("Import a Bitwarden JSON export first.")) }
            return@PageColumn
        }
        item {
            Text(
                tr("{shown} of {total} groups · {items} items involved")
                    .fmt("shown" to a.duplicates.size, "total" to a.duplicates.size, "items" to a.duplicateKeys.size),
                color = Palette.TEXT_2, fontSize = 13.sp,
            )
        }
        item {
            ActionButton(
                tr("Mark Checked for Deletion…"), Icons.Filled.Delete, Tone.DANGER, enabled = checked.isNotEmpty(),
                modifier = Modifier.fillMaxWidth().testTag("mark_delete"),
            ) {
                val problem = s.duplicateDeletionProblem(checked)
                if (problem != null) info = tr("Keep at least one") to problem else confirm = true
            }
        }
        if (a.duplicates.isEmpty()) item { EmptyState(tr("No duplicates found.")) }
        for (g in a.duplicates) {
            item(key = "grp_${g.groupId}") {
                BwoCard(padding = 10) {
                    Row(Modifier.padding(4.dp)) {
                        Text(tr("Group #{id}").fmt("id" to g.groupId), fontWeight = FontWeight.SemiBold, modifier = Modifier.weight(1f))
                        Badge(tr(g.kind.value), kindColor(g.kind))
                    }
                    Text("${pct(g.confidence)} · ${g.reason}", color = Palette.TEXT_2, fontSize = 12.sp, modifier = Modifier.padding(horizontal = 4.dp))
                    for (key in g.itemKeys) {
                        val it = vault.itemByKey(key) ?: continue
                        val del = s.review.find(key, ChangeAction.DELETE)
                        CheckRow(key in checked, { on -> checked = if (on) checked + key else checked - key }, Modifier.testTag("dup_$key")) {
                            Text(it.name.ifEmpty { tr("(unnamed)") }, fontSize = 14.sp)
                            Text(
                                listOf(it.username, it.website, s.folderDisplay(it)).filter { x -> x.isNotEmpty() }.joinToString(" · "),
                                color = Palette.TEXT_2, fontSize = 12.sp,
                            )
                            Row(Modifier.padding(top = 2.dp)) {
                                if (it.hasPasskey) Badge(tr("Has passkey"), Palette.PURPLE)
                                if (del != null) Badge(tr("Delete: {status}").fmt("status" to tr(del.status.value).lowercase()), Palette.ERROR)
                            }
                        }
                    }
                }
            }
        }
    }
    if (confirm) {
        ConfirmDialog(tr("Confirm delete proposal"), deleteMessage(c, checked), tr("Propose deletion"), danger = true, onDismiss = { confirm = false }) {
            val n = s.markForDeletion(checked)
            c.toast(tr("Duplicate items marked: {n}").fmt("n" to n))
            checked = emptySet()
            confirm = false
            c.changed()
        }
    }
    info?.let { (t, m) -> InfoDialog(t, m) { info = null } }
}

fun kindColor(k: DuplicateKind) = when (k) {
    DuplicateKind.EXACT -> Palette.ERROR
    DuplicateKind.LIKELY -> Palette.WARNING
    DuplicateKind.SIMILAR -> Palette.BLUE
}
