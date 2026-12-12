package app.bworganizer.ui.screens

import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.foundation.lazy.items
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Delete
import androidx.compose.material.icons.filled.Search
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.Icon
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import app.bworganizer.core.Merger
import app.bworganizer.core.ReviewException
import app.bworganizer.core.VaultItem
import app.bworganizer.core.fmt
import app.bworganizer.core.pct
import app.bworganizer.core.tr
import app.bworganizer.ui.ActionButton
import app.bworganizer.ui.Badge
import app.bworganizer.ui.BwoCard
import app.bworganizer.ui.BwoIcons
import app.bworganizer.ui.ChoiceDialog
import app.bworganizer.ui.ConfirmDialog
import app.bworganizer.ui.Controller
import app.bworganizer.ui.EmptyState
import app.bworganizer.ui.InfoDialog
import app.bworganizer.ui.KeyValue
import app.bworganizer.ui.PageColumn
import app.bworganizer.ui.Palette
import app.bworganizer.ui.TextInputDialog
import app.bworganizer.ui.Tone

/** Shared confirmation wording for item deletion proposals (as on the desktop). */
fun deleteMessage(c: Controller, keys: Collection<String>): String {
    var msg = tr("Propose deleting items: {n}?").fmt("n" to keys.size) + "\n\n" +
        tr("They will be removed from the exported file only after you approve the proposals in Review Changes.")
    if (c.session.checkedContainPasskey(keys)) msg += "\n\n" + tr("Warning: at least one checked item contains a passkey.")
    return msg
}

private enum class ItemDialog { NONE, DETAILS, MERGE, CATEGORY, FOLDER, DELETE }

@OptIn(androidx.compose.foundation.ExperimentalFoundationApi::class)
@Composable
fun AllItemsScreen(c: Controller) {
    c.revision
    val s = c.session
    val vault = s.vault
    var selected by remember { mutableStateOf(setOf<String>()) }
    var dialog by remember { mutableStateOf(ItemDialog.NONE) }
    var detail by remember { mutableStateOf<VaultItem?>(null) }
    var info by remember { mutableStateOf<Pair<String, String>?>(null) }
    val q = c.allItemsFilter.trim().lowercase()
    val items = vault?.items?.filter { q.isEmpty() || matches(it, q) } ?: emptyList()

    PageColumn("All Items", "Search, filter and inspect every item. Passwords are never displayed.") {
        if (vault == null) {
            item { EmptyState(tr("Import a Bitwarden JSON export first.")) }
            return@PageColumn
        }
        item {
            OutlinedTextField(
                value = c.allItemsFilter,
                onValueChange = { c.allItemsFilter = it },
                leadingIcon = { Icon(Icons.Filled.Search, contentDescription = null) },
                placeholder = { Text(tr("Search name, username, website, folder…")) },
                singleLine = true,
                modifier = Modifier.fillMaxWidth().testTag("search"),
            )
        }
        // Sticky: the actions stay visible while the user scrolls through the list.
        stickyHeader {
          Column(Modifier.fillMaxWidth().background(Palette.BG).padding(vertical = 4.dp)) {
            Row(verticalAlignment = Alignment.CenterVertically) {
                Text(tr("Selected: {n}").fmt("n" to selected.size) + " · " + tr("Shown: {n}").fmt("n" to items.size),
                    color = Palette.TEXT_2, fontSize = 13.sp, modifier = Modifier.weight(1f))
                if (selected.isNotEmpty()) TextButton(onClick = { selected = emptySet() }) { Text(tr("Clear selection"), color = Palette.ACCENT) }
            }
            Row(Modifier.horizontalScroll(rememberScrollState()), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                ActionButton(tr("Merge…"), BwoIcons.Merge, Tone.PRIMARY, enabled = selected.size == 2, modifier = Modifier.testTag("merge")) {
                    dialog = ItemDialog.MERGE
                }
                ActionButton(tr("Change Category…"), BwoIcons.Label, enabled = selected.isNotEmpty()) { dialog = ItemDialog.CATEGORY }
                ActionButton(tr("Move to Folder…"), BwoIcons.Folder, enabled = selected.isNotEmpty()) { dialog = ItemDialog.FOLDER }
                ActionButton(tr("Delete…"), Icons.Filled.Delete, Tone.DANGER, enabled = selected.isNotEmpty(),
                    modifier = Modifier.testTag("delete")) { dialog = ItemDialog.DELETE }
            }
          }
        }
        if (items.isEmpty()) item { EmptyState(tr("No items")) }
        items(items, key = { it.key }) { it ->
            ItemRow(c, it, it.key in selected, onToggle = { on -> selected = if (on) selected + it.key else selected - it.key }) {
                detail = it
                dialog = ItemDialog.DETAILS
            }
        }
    }

    val chosen = vault?.items?.filter { it.key in selected } ?: emptyList()
    when (dialog) {
        ItemDialog.NONE -> {}
        ItemDialog.DETAILS -> detail?.let { DetailsDialog(c, it) { dialog = ItemDialog.NONE } }
        ItemDialog.MERGE -> {
            if (chosen.size == 2) {
                val (src, tgt) = Merger.orient(chosen[0], chosen[1])
                val blockers = Merger.blockers(src, tgt)
                if (blockers.isNotEmpty()) {
                    InfoDialog(tr("Cannot merge"), blockers.joinToString("\n") { "• $it" }) { dialog = ItemDialog.NONE }
                } else {
                    ConfirmDialog(
                        tr("Merge"),
                        tr(
                            "The passkey from '{src}' will be moved unchanged into '{dst}', and '{src}' " +
                                "will be removed from the exported file. This happens only after you approve " +
                                "the proposal in Review Changes. Continue?",
                        ).fmt("src" to src.name.ifEmpty { tr("(unnamed)") }, "dst" to tgt.name.ifEmpty { tr("(unnamed)") }),
                        tr("Propose merge"),
                        onDismiss = { dialog = ItemDialog.NONE },
                    ) {
                        try {
                            s.proposeMerge(src, tgt, tr("Manual"))
                            s.addActivity(tr("Merge proposed"), "${src.name} → ${tgt.name}")
                            c.toast(tr("Merge proposed"))
                            selected = emptySet()
                        } catch (e: ReviewException) {
                            info = tr("Cannot merge") to (e.message ?: "")
                        }
                        dialog = ItemDialog.NONE
                        c.changed()
                    }
                }
            } else dialog = ItemDialog.NONE
        }
        ItemDialog.CATEGORY -> ChoiceDialog(
            tr("Change category"),
            s.categorizer.names.map { it to tr(it) },
            null,
            onDismiss = { dialog = ItemDialog.NONE },
        ) { cat ->
            val n = s.changeCategory(selected, cat)
            c.toast(tr("{n} items → {c}").fmt("n" to n, "c" to tr(cat)))
            selected = emptySet()
            dialog = ItemDialog.NONE
            c.changed()
        }
        ItemDialog.FOLDER -> TextInputDialog(
            tr("Move to Folder…"),
            tr("Folder name"),
            "",
            vault?.folderNames ?: emptyList(),
            onDismiss = { dialog = ItemDialog.NONE },
        ) { f ->
            val n = s.moveToFolder(selected, f)
            c.toast(tr("{n} items → {c}").fmt("n" to n, "c" to f.trim()))
            selected = emptySet()
            dialog = ItemDialog.NONE
            c.changed()
        }
        ItemDialog.DELETE -> ConfirmDialog(
            tr("Confirm delete proposal"),
            deleteMessage(c, selected),
            tr("Propose deletion"),
            danger = true,
            onDismiss = { dialog = ItemDialog.NONE },
        ) {
            val n = s.markForDeletion(selected, tr("Manual"))
            c.toast(tr("Duplicate items marked: {n}").fmt("n" to n))
            selected = emptySet()
            dialog = ItemDialog.NONE
            c.changed()
        }
    }
    info?.let { (t, m) -> InfoDialog(t, m) { info = null } }
}

private fun matches(it: VaultItem, q: String) =
    it.name.lowercase().contains(q) || it.username.lowercase().contains(q) ||
        it.hosts.any { h -> h.contains(q) } || it.folderName.lowercase().contains(q)

@Composable
fun ItemRow(c: Controller, it: VaultItem, checked: Boolean, onToggle: (Boolean) -> Unit, onOpen: () -> Unit) {
    val status = c.session.itemStatus(it)
    BwoCard(padding = 4) {
        Row(verticalAlignment = Alignment.CenterVertically) {
            androidx.compose.material3.Checkbox(
                checked = checked,
                onCheckedChange = onToggle,
                modifier = Modifier.testTag("check_${it.key}"),
                colors = androidx.compose.material3.CheckboxDefaults.colors(checkedColor = Palette.ACCENT),
            )
            Column(Modifier.weight(1f).clickable { onOpen() }.padding(vertical = 8.dp).testTag("item_${it.key}")) {
                Text(it.name.ifEmpty { tr("(unnamed)") }, fontWeight = FontWeight.Medium, maxLines = 1, overflow = TextOverflow.Ellipsis)
                Text(
                    listOf(it.username, it.website).filter { s -> s.isNotEmpty() }.joinToString(" · ").ifEmpty { tr(it.type.label) },
                    color = Palette.TEXT_2, fontSize = 12.sp, maxLines = 1, overflow = TextOverflow.Ellipsis,
                )
                Spacer(Modifier.width(4.dp))
                Row(horizontalArrangement = Arrangement.spacedBy(6.dp), modifier = Modifier.padding(top = 4.dp)) {
                    Badge(tr(it.type.label), Palette.type(it.type.label))
                    Badge(tr(status), Palette.status(status))
                    if (it.hasPasskey) Badge(tr("Passkey"), Palette.PURPLE)
                }
            }
        }
    }
}

@Composable
private fun DetailsDialog(c: Controller, it: VaultItem, onDismiss: () -> Unit) {
    val s = c.session
    val cat = s.categoryOf(it)
    AlertDialog(
        onDismissRequest = onDismiss,
        containerColor = Palette.PANEL,
        title = { Text(it.name.ifEmpty { tr("(unnamed)") }) },
        text = {
            Column(Modifier.verticalScroll(rememberScrollState())) {
                KeyValue(tr("Type"), tr(it.type.label))
                KeyValue(tr("Username"), it.username)
                KeyValue(tr("Website"), it.website)
                KeyValue(tr("Folder"), s.folderDisplay(it))
                KeyValue(tr("Category"), if (cat.isUncategorized) tr("Uncategorized") else "${tr(cat.category)} (${pct(cat.confidence)})")
                KeyValue(tr("Status"), tr(s.itemStatus(it)))
                KeyValue(tr("Passkeys"), "${it.fido2Credentials.size}")
                KeyValue(tr("Password"), if (it.hasPassword) tr("Present (hidden)") else "—")
                KeyValue(tr("TOTP"), if (it.hasTotp) tr("Present (hidden)") else "—")
                Spacer(Modifier.width(4.dp))
                Text(cat.reason, color = Palette.TEXT_2, fontSize = 12.sp)
            }
        },
        confirmButton = { TextButton(onClick = onDismiss) { Text(tr("Close"), color = Palette.ACCENT) } },
    )
}
