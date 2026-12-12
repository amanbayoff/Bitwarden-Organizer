package app.bworganizer.ui.screens

import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Check
import androidx.compose.material.icons.filled.Lock
import androidx.compose.material.icons.filled.Settings
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.RadioButton
import androidx.compose.material3.Slider
import androidx.compose.material3.SliderDefaults
import androidx.compose.material3.Switch
import androidx.compose.material3.SwitchDefaults
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import app.bworganizer.core.I18n
import app.bworganizer.core.Settings
import app.bworganizer.core.fmt
import app.bworganizer.core.pct
import app.bworganizer.core.tr
import app.bworganizer.ui.ActionButton
import app.bworganizer.ui.BwoCard
import app.bworganizer.ui.BwoIcons
import app.bworganizer.ui.ConfirmDialog
import app.bworganizer.ui.Controller
import app.bworganizer.ui.PageColumn
import app.bworganizer.ui.Palette
import app.bworganizer.ui.SectionHeader
import app.bworganizer.ui.Tone


@Composable
fun SettingsScreen(c: Controller, version: String = c.versionName) {
    c.revision
    var draft by remember(c.revision) { mutableStateOf(c.session.settings) }
    var reset by remember { mutableStateOf(false) }

    PageColumn("Settings", "Analysis thresholds, export behaviour and privacy information.") {
        item {
            BwoCard {
                SectionHeader(Icons.Filled.Settings, tr("Analysis"))
                Text(tr("Category confidence threshold") + ": " + pct(draft.confidenceThreshold))
                Slider(
                    value = draft.confidenceThreshold.toFloat(),
                    onValueChange = { draft = draft.copy(confidenceThreshold = Math.round(it * 20) / 20.0) },
                    valueRange = 0f..1f,
                    colors = SliderDefaults.colors(thumbColor = Palette.ACCENT, activeTrackColor = Palette.ACCENT),
                    modifier = Modifier.testTag("conf"),
                )
                Text(tr("Category matches below this value stay suggestions"), color = Palette.TEXT_2, fontSize = 12.sp)
                Spacer(Modifier.height(10.dp))
                Text(tr("Duplicate name similarity") + ": " + pct(draft.similarityThreshold))
                Slider(
                    value = draft.similarityThreshold.toFloat(),
                    onValueChange = { draft = draft.copy(similarityThreshold = Math.round(it * 100) / 100.0) },
                    valueRange = 0.5f..1f,
                    colors = SliderDefaults.colors(thumbColor = Palette.ACCENT, activeTrackColor = Palette.ACCENT),
                )
                Text(tr("Name similarity required for 'Similar name' duplicates"), color = Palette.TEXT_2, fontSize = 12.sp)
                Spacer(Modifier.height(10.dp))
                Text(tr("Interface language"))
                listOf(I18n.RUSSIAN to "Русский", I18n.ENGLISH to "English").forEach { (code, label) ->
                    Row(verticalAlignment = Alignment.CenterVertically) {
                        RadioButton(
                            selected = draft.language == code,
                            onClick = { draft = draft.copy(language = code) },
                            modifier = Modifier.testTag("lang_$code"),
                        )
                        Text(label)
                    }
                }
            }
        }
        item {
            BwoCard {
                SectionHeader(BwoIcons.Download, tr("Export"))
                SwitchRow(tr("Apply approved category changes as Bitwarden folders"), draft.categoriesAsFolders) {
                    draft = draft.copy(categoriesAsFolders = it)
                }
                Text(tr("Bitwarden has no category field; folders are used instead."), color = Palette.TEXT_2, fontSize = 12.sp)
                OutlinedTextField(
                    value = draft.categoryFolderPrefix,
                    onValueChange = { draft = draft.copy(categoryFolderPrefix = it) },
                    label = { Text(tr("Category folder prefix")) },
                    placeholder = { Text(tr("Optional, e.g. 'Categories/' for nested folders")) },
                    singleLine = true,
                    modifier = Modifier.fillMaxWidth().padding(vertical = 6.dp),
                )
                SwitchRow(tr("Save report"), draft.writeReport) { draft = draft.copy(writeReport = it) }
            }
        }
        item {
            BwoCard {
                SectionHeader(Icons.Filled.Lock, tr("Privacy & Security"), Palette.SUCCESS)
                SwitchRow(tr("Block screenshots and screen recording"), draft.blockScreenshots, Modifier.testTag("secure")) {
                    draft = draft.copy(blockScreenshots = it)
                }
                Text(tr("Protects passwords from appearing in the app switcher and screenshots."), color = Palette.TEXT_2, fontSize = 12.sp)
                Spacer(Modifier.height(8.dp))
                listOf(
                    tr(
                        "Vault data never leaves this device: no telemetry or analytics. " +
                            "The only network request is the optional update check.",
                    ),
                    tr("The imported file is opened read-only and is never overwritten."),
                    tr("Exports are checked after writing and contain only approved changes."),
                ).forEach { Text("• $it", fontSize = 13.sp, modifier = Modifier.padding(vertical = 2.dp)) }
            }
        }
        item {
            BwoCard {
                SectionHeader(BwoIcons.Download, tr("Updates"))
                Text(tr("Current version: {v}").fmt("v" to version), fontSize = 14.sp)
                SwitchRow(
                    tr("Check for updates automatically when the program starts"),
                    draft.autoUpdateCheck,
                    Modifier.testTag("auto_update"),
                ) { draft = draft.copy(autoUpdateCheck = it) }
                Text(
                    tr(
                        "Updates are delta updates: only the changed part is downloaded. " +
                            "The result is verified with SHA-256 before it replaces the program.",
                    ),
                    color = Palette.TEXT_2, fontSize = 12.sp,
                )
                Text(
                    tr("Only a small update file is requested from GitHub. Vault data is never sent."),
                    color = Palette.TEXT_2, fontSize = 12.sp,
                )
                if (c.updateStatus.isNotEmpty()) {
                    Text(c.updateStatus, fontSize = 13.sp, modifier = Modifier.padding(top = 6.dp).testTag("update_status"))
                }
                Spacer(Modifier.height(8.dp))
                ActionButton(
                    tr("Check for Updates"), BwoIcons.Download, Tone.PRIMARY,
                    enabled = !c.checkingUpdates && !c.downloadingUpdate,
                    modifier = Modifier.fillMaxWidth().testTag("check_updates"),
                ) { c.platform.checkForUpdates(true) }
            }
        }
        item {
            Row {
                ActionButton(tr("Save Settings"), Icons.Filled.Check, Tone.PRIMARY, modifier = Modifier.weight(1f).testTag("save_settings")) {
                    c.updateSettings(draft)
                    c.toast(tr("Settings saved"))
                }
                Spacer(Modifier.padding(4.dp))
                ActionButton(tr("Reset to Defaults"), BwoIcons.Undo, modifier = Modifier.weight(1f)) { reset = true }
            }
        }
        item {
            BwoCard {
                SectionHeader(BwoIcons.Shield, tr("About"))
                Text("Bitwarden Organizer $version", fontSize = 14.sp)
                Text(
                    tr("Local-first organizer for Bitwarden JSON exports. Not affiliated with Bitwarden, Inc."),
                    color = Palette.TEXT_2, fontSize = 12.sp,
                )
            }
        }
    }
    if (reset) {
        ConfirmDialog(
            tr("Reset settings"), tr("Reset all settings, including categories, to defaults?"), tr("Reset to Defaults"),
            onDismiss = { reset = false },
        ) {
            reset = false
            c.updateSettings(Settings())
            c.toast(tr("Settings saved"))
        }
    }
}

@Composable
private fun SwitchRow(label: String, value: Boolean, modifier: Modifier = Modifier, onChange: (Boolean) -> Unit) {
    Row(Modifier.fillMaxWidth().padding(vertical = 4.dp), verticalAlignment = Alignment.CenterVertically) {
        Text(label, modifier = Modifier.weight(1f), fontSize = 14.sp)
        Switch(
            checked = value,
            onCheckedChange = onChange,
            modifier = modifier,
            colors = SwitchDefaults.colors(checkedThumbColor = Palette.BG, checkedTrackColor = Palette.ACCENT),
        )
    }
}
