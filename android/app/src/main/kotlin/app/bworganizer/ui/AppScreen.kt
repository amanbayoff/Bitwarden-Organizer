package app.bworganizer.ui

import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.List
import androidx.compose.material.icons.filled.CheckCircle
import androidx.compose.material.icons.filled.Edit
import androidx.compose.material.icons.filled.Home
import androidx.compose.material.icons.filled.Menu
import androidx.compose.material.icons.filled.Settings
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.DrawerValue
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.ModalDrawerSheet
import androidx.compose.material3.ModalNavigationDrawer
import androidx.compose.material3.NavigationDrawerItem
import androidx.compose.material3.NavigationDrawerItemDefaults
import androidx.compose.material3.Scaffold
import androidx.compose.material3.SnackbarHost
import androidx.compose.material3.SnackbarHostState
import androidx.compose.material3.Text
import androidx.compose.material3.TopAppBar
import androidx.compose.material3.TopAppBarDefaults
import androidx.compose.material3.rememberDrawerState
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.key
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import app.bworganizer.core.tr
import app.bworganizer.ui.screens.AllItemsScreen
import app.bworganizer.ui.screens.CategoriesScreen
import app.bworganizer.ui.screens.DashboardScreen
import app.bworganizer.ui.screens.DuplicatesScreen
import app.bworganizer.ui.screens.PasskeysScreen
import app.bworganizer.ui.screens.RenameScreen
import app.bworganizer.ui.screens.ReviewScreen
import app.bworganizer.ui.screens.SettingsScreen
import kotlinx.coroutines.launch

fun pageIcon(p: Page): ImageVector = when (p) {
    Page.DASHBOARD -> Icons.Filled.Home
    Page.ALL_ITEMS -> Icons.AutoMirrored.Filled.List
    Page.CATEGORIES -> BwoIcons.Folder
    Page.DUPLICATES -> BwoIcons.Copy
    Page.PASSKEYS -> BwoIcons.Key
    Page.RENAME -> Icons.Filled.Edit
    Page.REVIEW -> Icons.Filled.CheckCircle
    Page.SETTINGS -> Icons.Filled.Settings
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun App(c: Controller) {
    // Changing the language recreates the whole tree so every tr() is evaluated again.
    key(c.language) {
        BwoTheme {
            val drawer = rememberDrawerState(DrawerValue.Closed)
            val scope = rememberCoroutineScope()
            val snack = remember { SnackbarHostState() }
            LaunchedEffect(c.message) {
                val m = c.message
                if (m != null) {
                    snack.showSnackbar(m)
                    c.message = null
                }
            }
            ModalNavigationDrawer(
                drawerState = drawer,
                drawerContent = {
                    ModalDrawerSheet(drawerContainerColor = Palette.SIDEBAR, modifier = Modifier.width(290.dp)) {
                        DrawerContent(c) { p ->
                            c.navigate(p)
                            scope.launch { drawer.close() }
                        }
                    }
                },
            ) {
                Scaffold(
                    containerColor = Palette.BG,
                    snackbarHost = { SnackbarHost(snack) },
                    topBar = {
                        TopAppBar(
                            title = { Text(tr(c.page.title), maxLines = 1) },
                            navigationIcon = {
                                IconButton(onClick = { scope.launch { drawer.open() } }, modifier = Modifier.testTag("menu")) {
                                    Icon(Icons.Filled.Menu, contentDescription = tr("Open menu"))
                                }
                            },
                            actions = {
                                val pending = c.revision.let { c.session.review.pendingCount() }
                                if (pending > 0) {
                                    Box(Modifier.padding(end = 12.dp)) { Badge("$pending", Palette.ACCENT) }
                                }
                            },
                            colors = TopAppBarDefaults.topAppBarColors(
                                containerColor = Palette.BG,
                                titleContentColor = Palette.TEXT,
                                navigationIconContentColor = Palette.TEXT,
                            ),
                        )
                    },
                ) { pad ->
                    Box(Modifier.fillMaxSize().padding(pad)) {
                        when (c.page) {
                            Page.DASHBOARD -> DashboardScreen(c)
                            Page.ALL_ITEMS -> AllItemsScreen(c)
                            Page.CATEGORIES -> CategoriesScreen(c)
                            Page.DUPLICATES -> DuplicatesScreen(c)
                            Page.PASSKEYS -> PasskeysScreen(c)
                            Page.RENAME -> RenameScreen(c)
                            Page.REVIEW -> ReviewScreen(c)
                            Page.SETTINGS -> SettingsScreen(c)
                        }
                        UpdateDialogs(c)
                        val busy = c.busy
                        if (busy != null) {
                            Box(
                                Modifier.fillMaxSize().background(Color(0x99000000)).testTag("busy"),
                                contentAlignment = Alignment.Center,
                            ) {
                                BwoCard(Modifier.padding(32.dp)) {
                                    Row(verticalAlignment = Alignment.CenterVertically) {
                                        CircularProgressIndicator(color = Palette.ACCENT, modifier = Modifier.size(28.dp))
                                        Spacer(Modifier.width(14.dp))
                                        Text(busy)
                                    }
                                }
                            }
                        }
                    }
                }
            }
        }
    }
}

@Composable
private fun DrawerContent(c: Controller, onPick: (Page) -> Unit) {
    Column(Modifier.fillMaxSize().padding(12.dp)) {
        Row(verticalAlignment = Alignment.CenterVertically, modifier = Modifier.padding(8.dp)) {
            Icon(BwoIcons.Shield, contentDescription = null, tint = Palette.ACCENT, modifier = Modifier.size(28.dp))
            Spacer(Modifier.width(10.dp))
            Text("Bitwarden Organizer", fontWeight = FontWeight.SemiBold, fontSize = 17.sp)
        }
        Spacer(Modifier.height(16.dp))
        val pending = c.revision.let { c.session.review.pendingCount() }
        Page.entries.forEach { p ->
            NavigationDrawerItem(
                label = { Text(tr(p.title)) },
                icon = { Icon(pageIcon(p), contentDescription = null) },
                selected = c.page == p,
                onClick = { onPick(p) },
                badge = if (p == Page.REVIEW && pending > 0) ({ Badge("$pending", Palette.ACCENT) }) else null,
                shape = RoundedCornerShape(10.dp),
                colors = NavigationDrawerItemDefaults.colors(
                    selectedContainerColor = Palette.ACCENT.copy(alpha = 0.16f),
                    selectedTextColor = Palette.ACCENT,
                    selectedIconColor = Palette.ACCENT,
                    unselectedContainerColor = Color.Transparent,
                    unselectedTextColor = Palette.TEXT,
                    unselectedIconColor = Palette.TEXT_2,
                ),
                modifier = Modifier.testTag("nav_${p.name}"),
            )
        }
        Spacer(Modifier.weight(1f))
        Row(
            Modifier.fillMaxWidth().background(Palette.CARD, RoundedCornerShape(12.dp)).padding(12.dp),
            verticalAlignment = Alignment.CenterVertically,
        ) {
            Icon(BwoIcons.Shield, contentDescription = null, tint = Palette.SUCCESS, modifier = Modifier.size(26.dp))
            Spacer(Modifier.width(10.dp))
            Column {
                Text(tr("Your data stays\non your device"), fontSize = 13.sp)
                Text(tr("No internet required"), color = Palette.SUCCESS, fontSize = 12.sp)
            }
        }
    }
}
