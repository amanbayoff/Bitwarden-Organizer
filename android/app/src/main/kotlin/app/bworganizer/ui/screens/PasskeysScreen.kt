package app.bworganizer.ui.screens

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Info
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
import app.bworganizer.core.LIMITATION_NOTE
import app.bworganizer.core.fmt
import app.bworganizer.core.pct
import app.bworganizer.core.tr
import app.bworganizer.ui.ActionButton
import app.bworganizer.ui.Badge
import app.bworganizer.ui.BwoCard
import app.bworganizer.ui.BwoIcons
import app.bworganizer.ui.CheckRow
import app.bworganizer.ui.Controller
import app.bworganizer.ui.EmptyState
import app.bworganizer.ui.InfoDialog
import app.bworganizer.ui.KeyValue
import app.bworganizer.ui.PageColumn
import app.bworganizer.ui.Palette
import app.bworganizer.ui.SectionHeader
import app.bworganizer.ui.Tone

@Composable
fun PasskeysScreen(c: Controller) {
    c.revision
    val s = c.session
    val a = s.analysis
    val vault = s.vault
    // Unchecked keys are remembered; suggestions that are not queued yet start checked (as on the desktop).
    var unchecked by remember { mutableStateOf(setOf<String>()) }
    var info by remember { mutableStateOf<String?>(null) }

    PageColumn("Passkeys", "Passkeys are listed separately from ordinary logins. Their data is never changed.") {
        if (vault == null || a == null) {
            item { EmptyState(tr("Import a Bitwarden JSON export first.")) }
            return@PageColumn
        }
        val report = a.passkeys
        item {
            Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                Badge(tr("Passkeys") + ": ${report.passkeys.size}", Palette.ACCENT)
                Badge(tr("Items") + ": ${report.itemKeys.size}", Palette.BLUE)
                Badge(tr("Incomplete") + ": ${report.passkeys.count { !it.complete }}", Palette.WARNING)
                Badge(tr("Unknown") + ": ${report.unknown.size}", Palette.TEXT_2)
            }
        }
        item {
            BwoCard {
                SectionHeader(BwoIcons.Merge, tr("Passkeys to merge"))
                Text(
                    tr(
                        "A password and a passkey of the same account are stored as separate items. " +
                            "Merging moves the passkey unchanged into the password item; the empty passkey " +
                            "item is removed from the export. Applied only after approval.",
                    ),
                    color = Palette.TEXT_2, fontSize = 13.sp,
                )
                Spacer(Modifier.height(8.dp))
                if (a.merges.isEmpty()) Text(tr("No items"), color = Palette.TEXT_2)
                val rows = a.merges.mapNotNull { m ->
                    val src = vault.itemByKey(m.sourceKey) ?: return@mapNotNull null
                    val tgt = vault.itemByKey(m.targetKey) ?: return@mapNotNull null
                    Triple(m, src, tgt)
                }
                for ((m, src, tgt) in rows) {
                    val existing = s.review.find(m.sourceKey, ChangeAction.MERGE)
                    val checked = existing == null && m.sourceKey !in unchecked
                    CheckRow(
                        checked,
                        { on -> unchecked = if (on) unchecked - m.sourceKey else unchecked + m.sourceKey },
                        Modifier.testTag("mergerow_${m.sourceKey}"),
                        enabled = existing == null,
                    ) {
                        Text("${src.name.ifEmpty { tr("(unnamed)") }} → ${tgt.name.ifEmpty { tr("(unnamed)") }}", fontWeight = FontWeight.Medium)
                        Text(
                            "${m.domain} · ${tgt.username.ifEmpty { src.username }} · ${pct(m.confidence)} · ${m.reason}",
                            color = Palette.TEXT_2, fontSize = 12.sp,
                        )
                        Badge(tr(existing?.status?.value ?: "Not queued"), if (existing != null) Palette.ACCENT else Palette.TEXT_2)
                    }
                }
                val toQueue = rows.filter { (m, _, _) -> s.review.find(m.sourceKey, ChangeAction.MERGE) == null && m.sourceKey !in unchecked }
                Spacer(Modifier.height(8.dp))
                ActionButton(
                    tr("Propose Merge for Checked"), BwoIcons.Merge, Tone.PRIMARY, enabled = toQueue.isNotEmpty(),
                    modifier = Modifier.fillMaxWidth().testTag("propose_merges"),
                ) {
                    val out = s.proposeMerges(toQueue.map { (m, _, _) -> m.sourceKey to m.targetKey })
                    if (out.errors.isNotEmpty()) info = out.errors.joinToString("\n")
                    c.toast(tr("Merge proposals added: {n}").fmt("n" to out.added))
                    c.changed()
                }
            }
        }
        item {
            BwoCard {
                SectionHeader(BwoIcons.Key, tr("Detected passkeys"))
                if (report.passkeys.isEmpty()) Text(tr("No items"), color = Palette.TEXT_2)
                report.passkeys.forEach { p ->
                    Text(p.itemName.ifEmpty { tr("(unnamed)") }, fontWeight = FontWeight.Medium, modifier = Modifier.padding(top = 8.dp))
                    KeyValue(tr("Website"), p.metadata["rpId"] ?: "")
                    KeyValue(tr("Username"), p.metadata["userName"] ?: "")
                    Badge(p.status, if (p.complete) Palette.SUCCESS else Palette.WARNING)
                }
            }
        }
        if (report.unknown.isNotEmpty()) {
            item {
                BwoCard {
                    SectionHeader(Icons.Filled.Info, tr("Unknown credential records"), Palette.TEXT_2)
                    report.unknown.forEach { u ->
                        Text(u.itemName.ifEmpty { tr("(unnamed)") }, fontWeight = FontWeight.Medium)
                        Text(u.reason, color = Palette.TEXT_2, fontSize = 12.sp, modifier = Modifier.padding(bottom = 6.dp))
                    }
                }
            }
        }
        item { BwoCard { Text(tr(LIMITATION_NOTE), color = Palette.TEXT_2, fontSize = 12.sp) } }
    }
    info?.let { InfoDialog(tr("Cannot merge"), it) { info = null } }
}
