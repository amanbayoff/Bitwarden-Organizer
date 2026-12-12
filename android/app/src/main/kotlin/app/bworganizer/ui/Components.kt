package app.bworganizer.ui

import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ColumnScope
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.RowScope
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.LazyListScope
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.Checkbox
import androidx.compose.material3.CheckboxDefaults
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Icon
import androidx.compose.material3.LinearProgressIndicator
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.RadioButton
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import app.bworganizer.core.tr

/** Page body: header plus lazily rendered content. */
@Composable
fun PageColumn(title: String, subtitle: String, content: LazyListScope.() -> Unit) {
    LazyColumn(
        modifier = Modifier.fillMaxWidth().testTag("page"),
        contentPadding = androidx.compose.foundation.layout.PaddingValues(16.dp),
        verticalArrangement = Arrangement.spacedBy(12.dp),
    ) {
        item {
            Column {
                Text(tr(title), style = androidx.compose.material3.MaterialTheme.typography.headlineSmall)
                if (subtitle.isNotEmpty()) {
                    Spacer(Modifier.height(4.dp))
                    Text(tr(subtitle), color = Palette.TEXT_2, fontSize = 13.sp)
                }
            }
        }
        content()
    }
}

@Composable
fun BwoCard(modifier: Modifier = Modifier, padding: Int = 14, content: @Composable ColumnScope.() -> Unit) {
    Column(
        modifier
            .fillMaxWidth()
            .background(Palette.CARD, RoundedCornerShape(12.dp))
            .border(1.dp, Palette.BORDER, RoundedCornerShape(12.dp))
            .padding(padding.dp),
        content = content,
    )
}

@Composable
fun SectionHeader(icon: ImageVector?, title: String, color: Color = Palette.ACCENT, trailing: @Composable RowScope.() -> Unit = {}) {
    Row(verticalAlignment = Alignment.CenterVertically, modifier = Modifier.fillMaxWidth().padding(bottom = 8.dp)) {
        if (icon != null) {
            Icon(icon, contentDescription = null, tint = color, modifier = Modifier.size(20.dp))
            Spacer(Modifier.width(8.dp))
        }
        Text(title, fontWeight = FontWeight.SemiBold, fontSize = 15.sp, modifier = Modifier.weight(1f))
        trailing()
    }
}

@Composable
fun Badge(text: String, color: Color) {
    Box(
        Modifier
            .background(color.copy(alpha = 0.16f), RoundedCornerShape(6.dp))
            .padding(horizontal = 8.dp, vertical = 2.dp),
    ) {
        Text(text, color = color, fontSize = 11.sp, fontWeight = FontWeight.Medium, maxLines = 1)
    }
}

@Composable
fun Dot(color: Color) {
    Box(Modifier.size(10.dp).background(color, CircleShape))
}

enum class Tone { PRIMARY, OUTLINE, DANGER, SUCCESS }

@Composable
fun ActionButton(
    text: String,
    icon: ImageVector? = null,
    tone: Tone = Tone.OUTLINE,
    enabled: Boolean = true,
    modifier: Modifier = Modifier,
    onClick: () -> Unit,
) {
    val content: @Composable RowScope.() -> Unit = {
        if (icon != null) {
            Icon(icon, contentDescription = null, modifier = Modifier.size(18.dp))
            Spacer(Modifier.width(6.dp))
        }
        Text(text, maxLines = 1, overflow = TextOverflow.Ellipsis)
    }
    when (tone) {
        Tone.OUTLINE -> OutlinedButton(
            onClick = onClick,
            enabled = enabled,
            modifier = modifier,
            border = BorderStroke(1.dp, Palette.BORDER),
            colors = ButtonDefaults.outlinedButtonColors(contentColor = Palette.TEXT),
            content = content,
        )
        else -> Button(
            onClick = onClick,
            enabled = enabled,
            modifier = modifier,
            colors = ButtonDefaults.buttonColors(
                containerColor = when (tone) {
                    Tone.DANGER -> Palette.ERROR
                    Tone.SUCCESS -> Palette.SUCCESS
                    else -> Palette.ACCENT
                },
                contentColor = if (tone == Tone.PRIMARY) Color(0xFF1B1209) else Color.White,
                disabledContainerColor = Palette.PANEL,
                disabledContentColor = Palette.TEXT_2,
            ),
            content = content,
        )
    }
}

@Composable
fun CheckRow(
    checked: Boolean,
    onChecked: (Boolean) -> Unit,
    modifier: Modifier = Modifier,
    enabled: Boolean = true,
    content: @Composable ColumnScope.() -> Unit,
) {
    Row(
        modifier
            .fillMaxWidth()
            .clickable(enabled = enabled) { onChecked(!checked) }
            .padding(vertical = 6.dp),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        Checkbox(
            checked = checked,
            onCheckedChange = if (enabled) onChecked else null,
            enabled = enabled,
            colors = CheckboxDefaults.colors(checkedColor = Palette.ACCENT, uncheckedColor = Palette.TEXT_2, checkmarkColor = Color(0xFF1B1209)),
        )
        Column(Modifier.weight(1f).padding(start = 4.dp), content = content)
    }
}

@Composable
fun Divider() = HorizontalDivider(color = Palette.BORDER, thickness = 1.dp)

@Composable
fun EmptyState(text: String) {
    BwoCard { Text(text, color = Palette.TEXT_2) }
}

@Composable
fun Meter(fraction: Float, color: Color) {
    LinearProgressIndicator(
        progress = { fraction.coerceIn(0f, 1f) },
        modifier = Modifier.fillMaxWidth().height(4.dp),
        color = color,
        trackColor = Palette.PANEL,
        drawStopIndicator = {},
    )
}

@Composable
fun ConfirmDialog(
    title: String,
    text: String,
    confirm: String,
    danger: Boolean = false,
    onDismiss: () -> Unit,
    onConfirm: () -> Unit,
) {
    AlertDialog(
        onDismissRequest = onDismiss,
        containerColor = Palette.PANEL,
        title = { Text(title) },
        text = { Text(text, modifier = Modifier.verticalScroll(rememberScrollState())) },
        confirmButton = {
            TextButton(onClick = onConfirm, modifier = Modifier.testTag("confirm")) {
                Text(confirm, color = if (danger) Palette.ERROR else Palette.ACCENT, fontWeight = FontWeight.SemiBold)
            }
        },
        dismissButton = { TextButton(onClick = onDismiss, modifier = Modifier.testTag("cancel")) { Text(tr("Cancel"), color = Palette.TEXT_2) } },
    )
}

@Composable
fun InfoDialog(title: String, text: String, onDismiss: () -> Unit) {
    AlertDialog(
        onDismissRequest = onDismiss,
        containerColor = Palette.PANEL,
        title = { Text(title) },
        text = { Text(text, modifier = Modifier.verticalScroll(rememberScrollState())) },
        confirmButton = { TextButton(onClick = onDismiss, modifier = Modifier.testTag("ok")) { Text(tr("OK"), color = Palette.ACCENT) } },
    )
}

@Composable
fun TextInputDialog(
    title: String,
    label: String,
    initial: String,
    suggestions: List<String> = emptyList(),
    onDismiss: () -> Unit,
    onDone: (String) -> Unit,
) {
    var value by remember { mutableStateOf(initial) }
    AlertDialog(
        onDismissRequest = onDismiss,
        containerColor = Palette.PANEL,
        title = { Text(title) },
        text = {
            Column(Modifier.verticalScroll(rememberScrollState())) {
                OutlinedTextField(
                    value = value,
                    onValueChange = { value = it },
                    label = { Text(label) },
                    singleLine = true,
                    modifier = Modifier.fillMaxWidth().testTag("input"),
                )
                suggestions.forEach { s ->
                    Text(
                        s,
                        modifier = Modifier.fillMaxWidth().clickable { value = s }.padding(vertical = 8.dp),
                        color = if (s == value) Palette.ACCENT else Palette.TEXT,
                    )
                }
            }
        },
        confirmButton = {
            TextButton(onClick = { onDone(value) }, enabled = value.isNotBlank(), modifier = Modifier.testTag("confirm")) {
                Text(tr("OK"), color = Palette.ACCENT)
            }
        },
        dismissButton = { TextButton(onClick = onDismiss) { Text(tr("Cancel"), color = Palette.TEXT_2) } },
    )
}

@Composable
fun ChoiceDialog(
    title: String,
    options: List<Pair<String, String>>,
    selected: String?,
    onDismiss: () -> Unit,
    onPick: (String) -> Unit,
) {
    AlertDialog(
        onDismissRequest = onDismiss,
        containerColor = Palette.PANEL,
        title = { Text(title) },
        text = {
            Column(Modifier.verticalScroll(rememberScrollState())) {
                options.forEach { (key, label) ->
                    Row(
                        Modifier.fillMaxWidth().clickable { onPick(key) }.padding(vertical = 2.dp),
                        verticalAlignment = Alignment.CenterVertically,
                    ) {
                        RadioButton(selected = key == selected, onClick = { onPick(key) })
                        Text(label)
                    }
                }
            }
        },
        confirmButton = {},
        dismissButton = { TextButton(onClick = onDismiss) { Text(tr("Cancel"), color = Palette.TEXT_2) } },
    )
}

@Composable
fun KeyValue(key: String, value: String) {
    Row(Modifier.fillMaxWidth().padding(vertical = 3.dp)) {
        Text(key, color = Palette.TEXT_2, fontSize = 13.sp, modifier = Modifier.width(130.dp))
        Text(value.ifEmpty { "—" }, fontSize = 13.sp, modifier = Modifier.weight(1f))
    }
}
