package app.bworganizer.ui.screens

import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.CheckCircle
import androidx.compose.material.icons.filled.Info
import androidx.compose.material.icons.filled.Lock
import androidx.compose.material.icons.filled.Warning
import androidx.compose.material3.Icon
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import app.bworganizer.core.ActivityKind
import app.bworganizer.core.ChangeStatus
import app.bworganizer.core.fmt
import app.bworganizer.core.tr
import app.bworganizer.ui.ActionButton
import app.bworganizer.ui.BwoCard
import app.bworganizer.ui.BwoIcons
import app.bworganizer.ui.Controller
import app.bworganizer.ui.Meter
import app.bworganizer.ui.Page
import app.bworganizer.ui.PageColumn
import app.bworganizer.ui.Palette
import app.bworganizer.ui.SectionHeader
import app.bworganizer.ui.Tone
import app.bworganizer.ui.pageIcon

@Composable
fun DashboardScreen(c: Controller) {
    c.revision
    val s = c.session.stats()
    val review = c.session.review
    PageColumn("Dashboard", "Organize. Clean. Stay Secure.") {
        item {
            Row(horizontalArrangement = Arrangement.spacedBy(10.dp)) {
                ActionButton(tr("Import JSON"), BwoIcons.Upload, Tone.OUTLINE, modifier = Modifier.weight(1f).testTag("import")) {
                    c.platform.requestImport()
                }
                ActionButton(
                    tr("Export Results"), BwoIcons.Download, Tone.PRIMARY, enabled = c.session.hasVault,
                    modifier = Modifier.weight(1f).testTag("export"),
                ) { c.navigate(Page.REVIEW) }
            }
        }
        item {
            val pending = review.pendingCount()
            val approved = review.approved().size
            when {
                !c.session.hasVault -> Banner(BwoIcons.Upload, Palette.ACCENT, tr("Import a vault to begin"),
                    tr("Load an unencrypted Bitwarden JSON export. Nothing leaves this device."))
                pending > 0 -> Banner(Icons.Filled.Warning, Palette.WARNING, tr("Changes awaiting review: {n}").fmt("n" to pending),
                    tr("Approve or reject proposed changes before exporting."))
                else -> Banner(Icons.Filled.CheckCircle, Palette.SUCCESS, tr("Ready to organize!"),
                    if (approved > 0) tr("Approved changes ready to export: {n}.").fmt("n" to approved)
                    else tr("Review the suggested changes and export your organized vault."))
            }
        }
        val tiles = listOf(
            Triple(tr("Total Items"), s.total, Palette.ACCENT),
            Triple(tr("Login Items"), s.logins, Palette.BLUE),
            Triple(tr("Secure Notes"), s.notes, Palette.PURPLE),
            Triple(tr("Cards"), s.cards, Palette.SUCCESS),
            Triple(tr("Identities"), s.identities, Palette.TEAL),
            Triple(tr("Passkeys"), s.passkeys, Palette.ACCENT),
            Triple(tr("Duplicates"), s.duplicateItems, Palette.WARNING),
            Triple(tr("Uncategorized"), s.uncategorized, Palette.WARNING),
        )
        items(tiles.chunked(2).size) { row ->
            Row(horizontalArrangement = Arrangement.spacedBy(10.dp)) {
                tiles.chunked(2)[row].forEachIndexed { i, (label, n, color) ->
                    StatTile(label, n, color, if (row == 0 && i == 0) null else s.pct(n), Modifier.weight(1f))
                }
            }
        }
        item {
            BwoCard {
                SectionHeader(Icons.Filled.Info, tr("Quick Actions"), Palette.WARNING)
                listOf(
                    Triple(Page.CATEGORIES, tr("View Categories"), tr("Organize by category")),
                    Triple(Page.DUPLICATES, tr("Check Duplicates"), tr("Find duplicate entries")),
                    Triple(Page.PASSKEYS, tr("Manage Passkeys"), tr("View passkeys")),
                    Triple(Page.REVIEW, tr("Review"), tr("Approve suggestions")),
                    Triple(Page.SETTINGS, tr("Open Settings"), tr("Customize options")),
                ).forEach { (p, t, sub) ->
                    Row(
                        Modifier.fillMaxWidth().clickable { c.navigate(p) }.padding(vertical = 8.dp).testTag("qa_${p.name}"),
                        verticalAlignment = Alignment.CenterVertically,
                    ) {
                        Icon(pageIcon(p), contentDescription = null, tint = Palette.ACCENT, modifier = Modifier.size(22.dp))
                        Spacer(Modifier.width(12.dp))
                        Column {
                            Text(t, fontWeight = FontWeight.Medium)
                            Text(sub, color = Palette.TEXT_2, fontSize = 12.sp)
                        }
                    }
                }
            }
        }
        item {
            BwoCard {
                SectionHeader(BwoIcons.Shield, tr("Local Security Status"), Palette.SUCCESS)
                listOf(
                    tr("Local processing") to tr("Vault data never leaves this device; no telemetry"),
                    tr("Read-only source") to tr("The original export file is never modified"),
                    tr("No secret logging") to tr("Passwords, TOTP and keys are never logged"),
                    tr("Approval required") to tr("Only approved changes are exported"),
                ).forEach { (t, sub) ->
                    Row(Modifier.padding(vertical = 6.dp), verticalAlignment = Alignment.CenterVertically) {
                        Icon(Icons.Filled.Lock, contentDescription = null, tint = Palette.SUCCESS, modifier = Modifier.size(18.dp))
                        Spacer(Modifier.width(10.dp))
                        Column {
                            Text(t, fontSize = 14.sp)
                            Text(sub, color = Palette.TEXT_2, fontSize = 12.sp)
                        }
                    }
                }
            }
        }
        item {
            BwoCard {
                SectionHeader(Icons.Filled.Info, tr("Recent Activity"))
                val acts = c.session.activity.take(8)
                if (acts.isEmpty()) Text(tr("No activity yet. Import a Bitwarden JSON export to begin."), color = Palette.TEXT_2)
                acts.forEach { a ->
                    val color = when (a.kind) {
                        ActivityKind.SUCCESS -> Palette.SUCCESS
                        ActivityKind.WARNING -> Palette.WARNING
                        ActivityKind.ERROR -> Palette.ERROR
                        ActivityKind.INFO -> Palette.BLUE
                    }
                    Row(Modifier.padding(vertical = 5.dp)) {
                        app.bworganizer.ui.Dot(color)
                        Spacer(Modifier.width(10.dp))
                        Column {
                            Text(a.title, fontSize = 14.sp)
                            if (a.detail.isNotEmpty()) Text(a.detail, color = Palette.TEXT_2, fontSize = 12.sp)
                        }
                    }
                }
            }
        }
        item {
            val counts = ChangeStatus.entries.associateWith { st -> review.byStatus(st).size }
            if (counts.values.sum() > 0) {
                BwoCard {
                    SectionHeader(Icons.Filled.CheckCircle, tr("Review Changes"))
                    counts.forEach { (st, n) -> app.bworganizer.ui.KeyValue(tr(st.value), "$n") }
                }
            }
        }
    }
}

@Composable
private fun Banner(icon: ImageVector, color: Color, title: String, text: String) {
    BwoCard {
        Row(verticalAlignment = Alignment.CenterVertically) {
            Icon(icon, contentDescription = null, tint = color, modifier = Modifier.size(28.dp))
            Spacer(Modifier.width(12.dp))
            Column {
                Text(title, fontWeight = FontWeight.SemiBold, modifier = Modifier.testTag("banner"))
                Text(text, color = Palette.TEXT_2, fontSize = 13.sp)
            }
        }
    }
}

@Composable
private fun StatTile(label: String, n: Int, color: Color, pct: Double?, modifier: Modifier) {
    BwoCard(modifier) {
        Text(label, color = Palette.TEXT_2, fontSize = 12.sp, maxLines = 1)
        Spacer(Modifier.height(4.dp))
        Text("%,d".format(n).replace(',', ' '), fontSize = 24.sp, fontWeight = FontWeight.SemiBold, color = Palette.TEXT,
            modifier = Modifier.testTag("stat_$label"))
        if (pct != null) {
            Spacer(Modifier.height(6.dp))
            Meter((pct / 100).toFloat(), color)
            Spacer(Modifier.height(2.dp))
            Text("%.1f%%".format(pct), color = Palette.TEXT_2, fontSize = 11.sp)
        }
    }
}
