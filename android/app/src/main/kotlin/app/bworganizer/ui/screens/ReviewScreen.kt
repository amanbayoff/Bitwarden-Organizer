package app.bworganizer.ui.screens

import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.rememberScrollState
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Check
import androidx.compose.material.icons.filled.Clear
import androidx.compose.material.icons.filled.Delete
import androidx.compose.material.icons.filled.Edit
import androidx.compose.material3.FilterChip
import androidx.compose.material3.FilterChipDefaults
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
import app.bworganizer.core.ChangeStatus
import app.bworganizer.core.EDITABLE_ACTIONS
import app.bworganizer.core.ProposedChange
import app.bworganizer.core.ReviewException
import app.bworganizer.core.fmt
import app.bworganizer.core.tr
import app.bworganizer.ui.ActionButton
import app.bworganizer.ui.Badge
import app.bworganizer.ui.BwoCard
import app.bworganizer.ui.BwoIcons
import app.bworganizer.ui.CheckRow
import app.bworganizer.ui.ChoiceDialog
import app.bworganizer.ui.ConfirmDialog
import app.bworganizer.ui.Controller
import app.bworganizer.ui.EmptyState
import app.bworganizer.ui.InfoDialog
import app.bworganizer.ui.PageColumn
import app.bworganizer.ui.Palette
import app.bworganizer.ui.TextInputDialog
import app.bworganizer.ui.Tone

private enum class ReviewDialog { NONE, APPROVE_DELETES, EDIT, PENDING_EXPORT }

fun actionColor(a: ChangeAction) = when (a) {
    ChangeAction.RENAME -> Palette.BLUE
    ChangeAction.MOVE_FOLDER -> Palette.TEAL
    ChangeAction.CHANGE_CATEGORY -> Palette.PURPLE
    ChangeAction.DELETE -> Palette.ERROR
    ChangeAction.MERGE -> Palette.ACCENT
}

@Composable
fun ReviewScreen(c: Controller) {
    c.revision
    val s = c.session
    val review = s.review
    var filter by remember { mutableStateOf<ChangeStatus?>(null) }
    var selected by remember { mutableStateOf(setOf<Int>()) }
    var dialog by remember { mutableStateOf(ReviewDialog.NONE) }
    var info by remember { mutableStateOf<Pair<String, String>?>(null) }
    val all = review.changes
    selected = selected.filter { id -> all.any { it.changeId == id } }.toSet()
    val shown = all.filter { filter == null || it.status == filter }

    fun after(msg: String) {
        s.addActivity(tr("Review updated"), msg)
        c.toast(msg)
        c.changed()
    }

    fun approve() {
        val n = review.approve(selected)
        after(tr("Changes approved: {n}").fmt("n" to n))
    }

    PageColumn(
        "Review Changes",
        "Every proposal must be approved before it is written to the export. " +
            "Rejected and pending changes are never applied.",
    ) {
        item {
            Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                Badge(tr("Pending") + ": ${review.byStatus(ChangeStatus.PENDING).size}", Palette.WARNING)
                Badge(tr("Approved") + ": ${review.byStatus(ChangeStatus.APPROVED).size}", Palette.SUCCESS)
                Badge(tr("Rejected") + ": ${review.byStatus(ChangeStatus.REJECTED).size}", Palette.ERROR)
            }
        }
        item {
            ActionButton(
                tr("Export Results"), BwoIcons.Download, Tone.PRIMARY, enabled = s.hasVault,
                modifier = Modifier.fillMaxWidth().testTag("export_results"),
            ) {
                if (review.pendingCount() > 0) dialog = ReviewDialog.PENDING_EXPORT else c.platform.requestExport(c.exportName())
            }
            if (c.pendingReport != null) {
                ActionButton(tr("Save report"), BwoIcons.Download, modifier = Modifier.fillMaxWidth().testTag("save_report")) {
                    c.platform.requestSaveReport(c.reportName(null))
                }
            }
        }
        item {
            Row(Modifier.horizontalScroll(rememberScrollState()), horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                (listOf<ChangeStatus?>(null) + ChangeStatus.entries).forEach { st ->
                    FilterChip(
                        selected = filter == st,
                        onClick = { filter = st },
                        label = { Text(if (st == null) tr("All statuses") else tr(st.value)) },
                        colors = FilterChipDefaults.filterChipColors(selectedContainerColor = Palette.ACCENT.copy(alpha = 0.2f)),
                    )
                }
            }
        }
        item {
            Text(tr("Selected: {n}").fmt("n" to selected.size), color = Palette.TEXT_2, fontSize = 13.sp)
            Row(Modifier.horizontalScroll(rememberScrollState()), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                ActionButton(tr("Select All"), Icons.Filled.Check) { selected = shown.map { it.changeId }.toSet() }
                ActionButton(tr("Approve Selected"), Icons.Filled.Check, Tone.SUCCESS, enabled = selected.isNotEmpty(),
                    modifier = Modifier.testTag("approve")) {
                    if (s.deletionsToConfirm(selected) > 0) dialog = ReviewDialog.APPROVE_DELETES else approve()
                }
                ActionButton(tr("Reject Selected"), Icons.Filled.Clear, Tone.DANGER, enabled = selected.isNotEmpty(),
                    modifier = Modifier.testTag("reject")) {
                    after(tr("Changes rejected: {n}").fmt("n" to review.reject(selected)))
                }
                ActionButton(tr("Edit…"), Icons.Filled.Edit, enabled = selected.size == 1, modifier = Modifier.testTag("edit")) {
                    val ch = review.get(selected.first())
                    if (ch.action !in EDITABLE_ACTIONS) {
                        info = tr("Not editable") to tr("Delete and merge proposals cannot be edited; reject or remove them instead.")
                    } else dialog = ReviewDialog.EDIT
                }
                ActionButton(tr("Undo"), BwoIcons.Undo, enabled = review.canUndo, modifier = Modifier.testTag("undo")) {
                    if (review.undo()) after(tr("Undid last review action"))
                }
                ActionButton(tr("Remove"), Icons.Filled.Delete, enabled = selected.isNotEmpty(), modifier = Modifier.testTag("remove")) {
                    after(tr("Proposals removed: {n}").fmt("n" to review.remove(selected)))
                    selected = emptySet()
                }
            }
        }
        if (shown.isEmpty()) {
            item { EmptyState(tr("No proposals yet. Use Categories, Duplicates, Rename or All Items to propose changes.")) }
        }
        items(shown.size) { i ->
            val ch = shown[i]
            ChangeRow(c, ch, ch.changeId in selected) { on -> selected = if (on) selected + ch.changeId else selected - ch.changeId }
        }
    }

    when (dialog) {
        ReviewDialog.NONE -> {}
        ReviewDialog.APPROVE_DELETES -> ConfirmDialog(
            tr("Approve deletions"),
            tr(
                "Deletions to approve: {n}. The items will be omitted from the " +
                    "exported file (the original file stays unchanged). Continue?",
            ).fmt("n" to s.deletionsToConfirm(selected)),
            tr("Approve Selected"),
            danger = true,
            onDismiss = { dialog = ReviewDialog.NONE },
        ) {
            dialog = ReviewDialog.NONE
            approve()
        }
        ReviewDialog.PENDING_EXPORT -> ConfirmDialog(
            tr("Pending changes"),
            tr("Pending changes: {pending}. They will NOT be applied. Export with approved changes: {approved}?")
                .fmt("pending" to review.pendingCount(), "approved" to review.approved().size),
            tr("Export Results"),
            onDismiss = { dialog = ReviewDialog.NONE },
        ) {
            dialog = ReviewDialog.NONE
            c.platform.requestExport(c.exportName())
        }
        ReviewDialog.EDIT -> {
            val ch = selected.firstOrNull()?.let { runCatching { review.get(it) }.getOrNull() }
            if (ch == null) {
                dialog = ReviewDialog.NONE
            } else {
                val done: (String) -> Unit = { v ->
                    try {
                        review.edit(ch.changeId, v)
                        after(tr("Edited proposal (needs approval again)"))
                    } catch (e: ReviewException) {
                        info = tr("Cannot edit") to (e.message ?: "")
                    }
                    dialog = ReviewDialog.NONE
                }
                when (ch.action) {
                    ChangeAction.CHANGE_CATEGORY -> ChoiceDialog(
                        tr("Edit category"), s.categorizer.names.map { it to tr(it) }, ch.proposed,
                        onDismiss = { dialog = ReviewDialog.NONE }, onPick = done,
                    )
                    ChangeAction.MOVE_FOLDER -> TextInputDialog(
                        tr("Edit folder"), tr("Folder:"), ch.proposed, s.vault?.folderNames ?: emptyList(),
                        onDismiss = { dialog = ReviewDialog.NONE }, onDone = done,
                    )
                    else -> TextInputDialog(tr("Edit proposal"), tr("Proposed value:"), ch.proposed, onDismiss = { dialog = ReviewDialog.NONE }, onDone = done)
                }
            }
        }
    }
    info?.let { (t, m) -> InfoDialog(t, m) { info = null } }
}

@Composable
private fun ChangeRow(c: Controller, ch: ProposedChange, checked: Boolean, onChecked: (Boolean) -> Unit) {
    val target = if (ch.action == ChangeAction.MERGE) c.session.vault?.itemByKey(ch.targetKey)?.name else null
    BwoCard(padding = 4) {
        CheckRow(checked, onChecked, Modifier.testTag("change_${ch.changeId}")) {
            Row(horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                Badge(tr(ch.action.value), actionColor(ch.action))
                Badge(tr(ch.status.value), Palette.status(ch.status.value))
            }
            Text(ch.itemName.ifEmpty { tr("(unnamed)") }, fontWeight = FontWeight.Medium)
            val proposed = when (ch.action) {
                ChangeAction.CHANGE_CATEGORY -> tr(ch.proposed)
                ChangeAction.MERGE -> target ?: ch.proposed
                else -> ch.proposed
            }
            Text("${ch.original.ifEmpty { "—" }} → ${proposed.ifEmpty { "—" }}", color = Palette.TEXT_2, fontSize = 13.sp)
            if (ch.source.isNotEmpty()) Text(ch.source, color = Palette.TEXT_2, fontSize = 11.sp)
        }
    }
}
