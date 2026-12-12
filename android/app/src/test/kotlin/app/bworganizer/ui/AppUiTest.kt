package app.bworganizer.ui

import androidx.compose.ui.test.SemanticsNodeInteraction
import androidx.compose.ui.test.assertIsDisplayed
import androidx.compose.ui.test.assertIsEnabled
import androidx.compose.ui.test.assertIsNotEnabled
import androidx.compose.ui.test.hasTestTag
import androidx.compose.ui.test.junit4.createComposeRule
import androidx.compose.ui.test.onAllNodesWithText
import androidx.compose.ui.test.onNodeWithTag
import androidx.compose.ui.test.onNodeWithText
import androidx.compose.ui.test.performClick
import androidx.compose.ui.test.performScrollToNode
import androidx.test.ext.junit.runners.AndroidJUnit4
import app.bworganizer.core.ChangeAction
import app.bworganizer.core.ChangeStatus
import app.bworganizer.core.I18n
import app.bworganizer.core.Session
import app.bworganizer.core.Settings
import app.bworganizer.core.Updates
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.annotation.Config

class FakePlatform : Platform {
    var imports = 0
    val exports = ArrayList<String>()
    val reports = ArrayList<String>()
    var saved: Settings? = null
    override fun requestImport() { imports++ }
    override fun requestExport(suggestedName: String) { exports += suggestedName }
    override fun requestSaveReport(suggestedName: String) { reports += suggestedName }
    override fun saveSettings(settings: Settings) { saved = settings }
    var checks = ArrayList<Boolean>()
    val installs = ArrayList<String>()
    override fun checkForUpdates(manual: Boolean) { checks += manual }
    override fun installUpdate(info: app.bworganizer.core.UpdateInfo) { installs += info.version }
}

/** Real clicks on the Compose UI (Robolectric, JVM). Synthetic fixture data only. */
@RunWith(AndroidJUnit4::class)
@Config(sdk = [35], qualifiers = "w411dp-h891dp-xxhdpi")
class AppUiTest {
    @get:Rule
    val rule = createComposeRule()

    private val yandex = "811d75fb-5872-5915-b125-4ac3f40d336a"
    private val yandexPasskey = "f01783b6-6d0e-5475-8ba6-63daf0b4f022"
    private lateinit var platform: FakePlatform
    private lateinit var c: Controller

    private fun fixture(): ByteArray =
        javaClass.classLoader!!.getResourceAsStream("synthetic_vault.json")!!.readBytes()

    @Before
    fun setUp() {
        I18n.language = I18n.RUSSIAN
        platform = FakePlatform()
        c = Controller(Session(), platform, "test")
    }

    private fun start(load: Boolean = true) {
        if (load) {
            val (v, a) = c.session.prepare(fixture())
            c.loaded(v, a, "synthetic_vault.json")
        }
        rule.setContent { App(c) }
        rule.waitForIdle()
    }

    private fun go(p: Page) {
        rule.onNodeWithTag("menu").performClick()
        rule.onNodeWithTag("nav_${p.name}").performClick()
        rule.waitForIdle()
    }

    private fun node(tag: String): SemanticsNodeInteraction {
        rule.onNodeWithTag("page").performScrollToNode(hasTestTag(tag))
        return rule.onNodeWithTag(tag)
    }

    private fun click(tag: String) {
        node(tag).performClick()
        rule.waitForIdle()
    }

    private fun dialogConfirm() {
        rule.onNodeWithTag("confirm").performClick()
        rule.waitForIdle()
    }

    @Test
    fun russianDashboardWithoutVault() {
        start(load = false)
        rule.onNodeWithText("Импортируйте хранилище, чтобы начать").assertIsDisplayed()
        rule.onNodeWithTag("export").assertIsNotEnabled()
        rule.onNodeWithTag("import").performClick()
        assertEquals(1, platform.imports)
    }

    @Test
    fun dashboardShowsFixtureStats() {
        start()
        rule.onAllNodesWithText("33").fetchSemanticsNodes().isNotEmpty().let(::assertTrue)
        rule.onNodeWithTag("export").assertIsEnabled()
    }

    @Test
    fun everyPageOpensFromTheDrawer() {
        start()
        for (p in Page.entries) {
            go(p)
            assertEquals(p, c.page)
            rule.onNodeWithTag("page").assertIsDisplayed()
        }
    }

    @Test
    fun duplicateDeleteButtonProposesDeletion() {
        start()
        go(Page.DUPLICATES)
        val g = c.session.analysis!!.duplicates.first()
        rule.onNodeWithTag("mark_delete").assertIsNotEnabled()
        click("dup_${g.itemKeys.last()}")
        rule.onNodeWithTag("mark_delete").assertIsEnabled()
        click("mark_delete")
        dialogConfirm()
        val ch = c.session.review.find(g.itemKeys.last(), ChangeAction.DELETE)
        assertTrue("delete proposal must exist", ch != null)
        assertEquals(ChangeStatus.PENDING, ch!!.status)
    }

    @Test
    fun duplicateDeleteCancelledAndKeepOneRule() {
        start()
        go(Page.DUPLICATES)
        val g = c.session.analysis!!.duplicates.first()
        click("dup_${g.itemKeys.first()}")
        click("mark_delete")
        rule.onNodeWithTag("cancel").performClick()
        rule.waitForIdle()
        assertTrue(c.session.review.changes.isEmpty())
        // checking every member of a group is refused
        g.itemKeys.drop(1).forEach { click("dup_$it") }
        click("mark_delete")
        rule.onNodeWithText("Оставьте хотя бы одну").assertIsDisplayed()
        rule.onNodeWithTag("ok").performClick()
        assertTrue(c.session.review.changes.isEmpty())
    }

    @Test
    fun mergeFromPasskeysPageApproveAndExport() {
        start()
        go(Page.PASSKEYS)
        click("propose_merges")
        val ch = c.session.review.find(yandexPasskey, ChangeAction.MERGE)!!
        assertEquals(yandex, ch.targetKey)
        go(Page.REVIEW)
        click("change_${ch.changeId}")
        click("approve")
        assertEquals(ChangeStatus.APPROVED, c.session.review.get(ch.changeId).status)
        click("export_results")
        assertEquals(listOf("synthetic_vault_organized.json"), platform.exports)
        val out = c.session.export("out.json")
        assertEquals(1, out.result.merged)
        assertEquals(32, out.result.itemCountAfter)
    }

    @Test
    fun mergeTwoSelectedItemsInAllItems() {
        start()
        go(Page.ALL_ITEMS)
        rule.onNodeWithTag("merge").assertIsNotEnabled()
        click("check_$yandex")
        click("check_$yandexPasskey")
        node("merge").assertIsEnabled()
        click("merge")
        dialogConfirm()
        assertEquals(yandex, c.session.review.find(yandexPasskey, ChangeAction.MERGE)?.targetKey)
    }

    @Test
    fun mergeRefusedWithReason() {
        start()
        go(Page.ALL_ITEMS)
        val google = c.session.vault!!.items.first { it.name == "Google" }
        click("check_${google.key}")
        click("check_$yandexPasskey")
        click("merge")
        rule.onNodeWithText("Объединение невозможно").assertIsDisplayed()
        rule.onNodeWithTag("ok").performClick()
        assertTrue(c.session.review.changes.isEmpty())
    }

    @Test
    fun reviewApproveDeletionNeedsConfirmationRejectAndUndo() {
        start()
        val g = c.session.analysis!!.duplicates.first()
        c.session.markForDeletion(listOf(g.itemKeys.last()))
        c.changed()
        go(Page.REVIEW)
        val id = c.session.review.changes.single().changeId
        click("change_$id")
        click("approve")
        rule.onNodeWithTag("cancel").performClick()
        rule.waitForIdle()
        assertEquals(ChangeStatus.PENDING, c.session.review.get(id).status)
        click("approve")
        dialogConfirm()
        assertEquals(ChangeStatus.APPROVED, c.session.review.get(id).status)
        click("reject")
        assertEquals(ChangeStatus.REJECTED, c.session.review.get(id).status)
        click("undo")
        assertEquals(ChangeStatus.APPROVED, c.session.review.get(id).status)
    }

    @Test
    fun pendingChangesWarnBeforeExport() {
        start()
        c.session.queueConfidentCategories()
        c.changed()
        go(Page.REVIEW)
        click("export_results")
        assertTrue(platform.exports.isEmpty())
        dialogConfirm()
        assertEquals(1, platform.exports.size)
    }

    @Test
    fun renameAndCategoryQueues() {
        start()
        go(Page.RENAME)
        val r = c.session.analysis!!.renames.first()
        click("ren_${r.itemKey}")
        click("queue_renames")
        assertEquals(r.suggested, c.session.review.find(r.itemKey, ChangeAction.RENAME)?.proposed)
        go(Page.CATEGORIES)
        click("queue")
        rule.onNodeWithTag("ok").performClick()
        assertTrue(c.session.review.changes.any { it.action == ChangeAction.CHANGE_CATEGORY })
    }

    @Test
    fun switchToEnglishAndSaveSettings() {
        start()
        go(Page.SETTINGS)
        click("lang_en")
        click("save_settings")
        assertEquals("en", platform.saved?.language)
        assertEquals("en", I18n.language)
        rule.onAllNodesWithText("Settings").fetchSemanticsNodes().isNotEmpty().let(::assertTrue)
    }

    // ------------------------------------------------------------- updates
    private val manifest = """
        {"schema":1,"platform":"android","version":"9.0.0","date":"2026-12-12",
         "notes":{"ru":["Новая функция"],"en":["New feature"]},
         "full":{"url":"https://github.com/${Updates.REPO}/releases/download/android-v9.0.0/BitwardenOrganizer.apk",
                 "sha256":"${"a".repeat(64)}","size":100},"deltas":[]}
    """.trimIndent()

    @Test
    fun settingsCheckButtonAndAutoUpdateToggle() {
        start(load = false)
        go(Page.SETTINGS)
        click("check_updates")
        assertEquals(listOf(true), platform.checks)
        click("auto_update")
        click("save_settings")
        assertEquals(false, platform.saved?.autoUpdateCheck)
    }

    @Test
    fun updateAvailableDialogInstallsOrPostpones() {
        start(load = false)
        val info = Updates.parseManifest(manifest)
        c.updateChecked(info, manual = false)
        rule.waitForIdle()
        rule.onNodeWithText("Новая функция", substring = true).assertIsDisplayed()
        rule.onNodeWithTag("later").performClick()
        rule.waitForIdle()
        assertEquals(emptyList<String>(), platform.installs)
        c.updateChecked(info, manual = true)
        rule.waitForIdle()
        rule.onNodeWithTag("update_now").performClick()
        rule.waitForIdle()
        assertEquals(listOf("9.0.0"), platform.installs)
        assertEquals(null, c.updatePrompt)
    }

    @Test
    fun changelogShownAfterUpdateOnly() {
        c = Controller(Session(), platform, "1.0.0")
        c.showChangelog("1.0.0")
        assertEquals(null, c.updatePrompt)
        c.showChangelog("0.9.0")
        start(load = false)
        rule.onNodeWithText("Что нового").assertIsDisplayed()
        rule.onNodeWithTag("update_notes").assertIsDisplayed()
        rule.onNodeWithTag("ok").performClick()
        rule.waitForIdle()
        assertEquals(null, c.updatePrompt)
    }

    @Test
    fun updateStatusMessages() {
        c = Controller(Session(), platform, "1.0.0")
        c.updateCheckStarted()
        assertTrue(c.checkingUpdates)
        c.updateChecked(null, manual = true)
        assertTrue(c.updateStatus.contains("1.0.0"))
        assertEquals(c.updateStatus, c.message)
        c.updateCheckFailed("network error: HTTP 404", manual = false)
        assertTrue(c.updateStatus.contains("HTTP 404"))
        start(load = false)
        go(Page.SETTINGS)
        node("update_status").assertIsDisplayed()
    }
}
