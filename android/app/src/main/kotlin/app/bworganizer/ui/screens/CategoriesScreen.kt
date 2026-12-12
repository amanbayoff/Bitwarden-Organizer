package app.bworganizer.ui.screens

import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.width
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.KeyboardArrowDown
import androidx.compose.material.icons.filled.KeyboardArrowUp
import androidx.compose.material3.Icon
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import app.bworganizer.core.fmt
import app.bworganizer.core.pct
import app.bworganizer.core.tr
import app.bworganizer.ui.ActionButton
import app.bworganizer.ui.BwoCard
import app.bworganizer.ui.BwoIcons
import app.bworganizer.ui.CheckRow
import app.bworganizer.ui.ChoiceDialog
import app.bworganizer.ui.Controller
import app.bworganizer.ui.Dot
import app.bworganizer.ui.EmptyState
import app.bworganizer.ui.InfoDialog
import app.bworganizer.ui.PageColumn
import app.bworganizer.ui.Palette
import app.bworganizer.ui.Tone

@Composable
fun CategoriesScreen(c: Controller) {
    c.revision
    val s = c.session
    val vault = s.vault
    var open by remember { mutableStateOf<String?>(null) }
    var selected by remember { mutableStateOf(setOf<String>()) }
    var choose by remember { mutableStateOf(false) }
    var info by remember { mutableStateOf<String?>(null) }

    PageColumn(
        "Categories",
        "Smart categories from domains, names and folders. Uncertain matches stay " +
            "suggestions until you queue and approve them.",
    ) {
        if (vault == null) {
            item { EmptyState(tr("Import a Bitwarden JSON export first.")) }
            return@PageColumn
        }
        item {
            ActionButton(tr("Queue Confident Suggestions"), BwoIcons.Label, Tone.PRIMARY, modifier = Modifier.fillMaxWidth().testTag("queue")) {
                val n = s.queueConfidentCategories()
                info = tr("Category proposals added to Review Changes: {n}.").fmt("n" to n)
                c.changed()
            }
        }
        if (selected.isNotEmpty()) {
            item {
                ActionButton(tr("Change Category of Selected…"), BwoIcons.Label, modifier = Modifier.fillMaxWidth()) { choose = true }
            }
        }
        val byCat = vault.items.groupBy { s.categoryOf(it).let { r -> if (r.isUncategorized) "Uncategorized" else r.category } }
        val names = s.categorizer.names + "Uncategorized"
        for (name in names) {
            val rows = byCat[name] ?: emptyList()
            if (rows.isEmpty() && name == "Uncategorized") continue
            item(key = "cat_$name") {
                BwoCard(padding = 10) {
                    Row(
                        Modifier.fillMaxWidth().clickable { open = if (open == name) null else name }.padding(4.dp).testTag("cat_$name"),
                        verticalAlignment = Alignment.CenterVertically,
                    ) {
                        Dot(if (name == "Uncategorized") Palette.TEXT_2 else Palette.hex(s.categorizer.colorOf(name)))
                        Spacer(Modifier.width(10.dp))
                        Text(tr(name), fontWeight = FontWeight.Medium, modifier = Modifier.weight(1f))
                        Text("${rows.size}", color = Palette.TEXT_2)
                        Icon(
                            if (open == name) Icons.Filled.KeyboardArrowUp else Icons.Filled.KeyboardArrowDown,
                            contentDescription = null, tint = Palette.TEXT_2,
                        )
                    }
                    if (open == name) {
                        if (rows.isEmpty()) Text(tr("No items"), color = Palette.TEXT_2, modifier = Modifier.padding(8.dp))
                        rows.forEach { it ->
                            val r = s.categoryOf(it)
                            CheckRow(it.key in selected, { on -> selected = if (on) selected + it.key else selected - it.key }) {
                                Text(it.name.ifEmpty { tr("(unnamed)") }, fontSize = 14.sp)
                                Text(
                                    "${s.folderDisplay(it)} · ${pct(r.confidence)} · ${r.reason}",
                                    color = Palette.TEXT_2, fontSize = 12.sp, maxLines = 2,
                                )
                            }
                        }
                    }
                }
            }
        }
    }
    if (choose) {
        ChoiceDialog(tr("Change category"), s.categorizer.names.map { it to tr(it) }, null, onDismiss = { choose = false }) { cat ->
            val n = s.changeCategory(selected, cat)
            c.toast(tr("{n} items → {c}").fmt("n" to n, "c" to tr(cat)))
            selected = emptySet()
            choose = false
            c.changed()
        }
    }
    info?.let { InfoDialog(tr("Suggestions queued"), it) { info = null } }
}
