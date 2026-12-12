package app.bworganizer.core

import org.junit.jupiter.api.BeforeEach
import org.junit.jupiter.api.Test
import kotlin.test.assertEquals
import kotlin.test.assertFailsWith
import kotlin.test.assertNotNull
import kotlin.test.assertNull
import kotlin.test.assertTrue

class SessionTest {
    private lateinit var s: Session

    @BeforeEach
    fun load() {
        I18n.language = I18n.ENGLISH
        s = Session(Settings(language = I18n.ENGLISH))
        val (v, a) = s.prepare(GoldenParityTest.resource("synthetic_vault.json").toByteArray())
        s.setVault(v, a, "synthetic_vault.json")
    }

    @Test
    fun importLimitFromSettings() {
        val small = Session(Settings(maxImportMb = 1))
        assertFailsWith<ImportException> { small.prepare(ByteArray(2 * 1024 * 1024) { ' '.code.toByte() }) }
    }

    @Test
    fun keepAtLeastOnePerDuplicateGroup() {
        val g = s.analysis!!.duplicates.first()
        assertNotNull(s.duplicateDeletionProblem(g.itemKeys.toSet()))
        assertNull(s.duplicateDeletionProblem(g.itemKeys.drop(1).toSet()))
        assertEquals(g.itemKeys.size - 1, s.markForDeletion(g.itemKeys.drop(1)))
        assertEquals("Marked for deletion", s.itemStatus(s.vault!!.itemByKey(g.itemKeys.last())!!))
        assertEquals(g.itemKeys.size - 1, s.deletionsToConfirm(s.review.changes.map { it.changeId }))
    }

    @Test
    fun queueCategoriesIsIdempotent() {
        val n = s.queueConfidentCategories()
        assertTrue(n > 0)
        assertEquals(0, s.queueConfidentCategories())
        val ch = s.review.changes.first()
        assertEquals(1.0, s.categoryOf(s.vault!!.itemByKey(ch.itemKey)!!).confidence)
    }

    @Test
    fun mergeAndExportThroughSession() {
        val m = s.analysis!!.merges.single()
        val out = s.proposeMerges(listOf(m.sourceKey to m.targetKey))
        assertEquals(1, out.added)
        val again = s.proposeMerges(listOf(m.sourceKey to "missing"))
        assertEquals(0, again.added)
        val bad = s.proposeMerges(listOf(m.targetKey to m.sourceKey))
        assertTrue(bad.errors.isNotEmpty())
        s.review.approveAllPending()
        val res = s.export("out.json")
        assertEquals(1, res.result.merged)
        assertTrue(res.report!!.contains("out.json"))
        assertTrue(res.report.contains("synthetic_vault.json"))
        assertEquals(res.result.document, Importer.parseText(res.json).raw)
    }

    @Test
    fun renamesWithEditedNames() {
        val r = s.analysis!!.renames.take(2)
        val out = s.queueRenames(mapOf(r[0].itemKey to "  Custom  ", r[1].itemKey to "   "))
        assertEquals(1, out.added)
        assertEquals(1, out.errors.size)
        assertEquals("Custom", s.review.find(r[0].itemKey, ChangeAction.RENAME)!!.proposed)
    }

    @Test
    fun settingsValidatedAndLanguageApplied() {
        s.updateSettings(Settings(confidenceThreshold = 5.0, similarityThreshold = 0.1, language = "de"))
        assertEquals(1.0, s.settings.confidenceThreshold)
        assertEquals(0.5, s.settings.similarityThreshold)
        assertEquals(I18n.RUSSIAN, s.settings.language)
        assertEquals(I18n.RUSSIAN, I18n.language)
        I18n.language = I18n.ENGLISH
    }

    @Test
    fun moveToFolderAndExportCreatesFolder() {
        val it = s.vault!!.items.first()
        assertEquals(1, s.moveToFolder(listOf(it.key), "  Archive "))
        s.review.approveAllPending()
        val res = s.export(null)
        assertTrue("Archive" in res.result.foldersCreated)
    }
}
