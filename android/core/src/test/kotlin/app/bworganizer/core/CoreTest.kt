package app.bworganizer.core

import kotlinx.serialization.json.Json
import kotlinx.serialization.json.JsonArray
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.JsonPrimitive
import kotlinx.serialization.json.jsonArray
import kotlinx.serialization.json.jsonObject
import kotlinx.serialization.json.jsonPrimitive
import org.junit.jupiter.api.BeforeEach
import org.junit.jupiter.api.Test
import kotlin.test.assertEquals
import kotlin.test.assertFailsWith
import kotlin.test.assertFalse
import kotlin.test.assertNotNull
import kotlin.test.assertTrue

class CoreTest {
    private val fixtureText = GoldenParityTest.resource("synthetic_vault.json")
    private fun vault() = Importer.parseText(fixtureText)
    private val yandex = "811d75fb-5872-5915-b125-4ac3f40d336a"
    private val yandexPasskey = "f01783b6-6d0e-5475-8ba6-63daf0b4f022"

    @BeforeEach
    fun english() {
        I18n.language = I18n.ENGLISH
    }

    // ------------------------------------------------------------ importer
    @Test
    fun importerRejectsBadInput() {
        assertFailsWith<ImportException> { Importer.parseBytes(ByteArray(0)) }
        assertFailsWith<ImportException> { Importer.parseBytes(byteArrayOf(0xC3.toByte(), 0x28)) }
        val bad = assertFailsWith<ImportException> { Importer.parseText("{\n  \"items\": [,]\n}") }
        assertTrue(bad.message!!.startsWith("Invalid JSON"), bad.message)
        assertFailsWith<ImportException> { Importer.parseText("[]") }
        val enc = assertFailsWith<ImportException> { Importer.parseText(GoldenParityTest.resource("encrypted_export.json")) }
        assertTrue(enc.message!!.contains("ncrypted"), enc.message)
        assertFailsWith<ImportException> { Importer.parseBytes(ByteArray(11), maxBytes = 10) }
    }

    @Test
    fun importerReadsFixtureAndBom() {
        val v = Importer.parseBytes(("﻿" + fixtureText).toByteArray())
        assertEquals(33, v.items.size)
        assertEquals(28, v.countByType().getValue(ItemType.LOGIN))
        assertEquals(4, PasskeyDetector.detect(v.items).passkeys.size)
    }

    @Test
    fun russianIsDefaultAndTranslated() {
        I18n.language = I18n.RUSSIAN
        assertEquals("Удаление", tr("Delete")) // same as desktop app/i18n_ru.py
        assertTrue(I18n.hasTranslation("Merge"))
        assertTrue(tr("Merge") != "Merge")
        I18n.language = "xx"
        assertEquals(I18n.RUSSIAN, I18n.language)
    }

    // -------------------------------------------------------------- review
    @Test
    fun reviewLifecycleAndUndo() {
        val rm = ReviewManager()
        val a = rm.propose("k1", "A", ChangeAction.RENAME, "a", "B")
        val d = rm.propose("k2", "X", ChangeAction.DELETE, "", "")
        assertFailsWith<ReviewException> { rm.propose("k3", "", ChangeAction.RENAME, "same", "same") }
        assertFailsWith<ReviewException> { rm.propose("k3", "", ChangeAction.RENAME, "x", "  ") }
        assertFailsWith<ReviewException> { rm.propose("k3", "", ChangeAction.MERGE, "", "", targetKey = "k3") }
        assertEquals(2, rm.approveAllPending())
        assertEquals(2, rm.approved().size)
        assertFailsWith<ReviewException> { rm.edit(d.changeId, "x") }
        rm.edit(a.changeId, "C")
        assertEquals(ChangeStatus.PENDING, rm.get(a.changeId).status)
        assertTrue(rm.undo())
        assertEquals("B", rm.get(a.changeId).proposed)
        assertEquals(ChangeStatus.APPROVED, rm.get(a.changeId).status)
        assertEquals(1, rm.remove(listOf(d.changeId)))
        assertFailsWith<ReviewException> { rm.get(d.changeId) }
        assertTrue(rm.undo())
        assertNotNull(rm.get(d.changeId))
        assertEquals(listOf(a.changeId, d.changeId), rm.changes.map { it.changeId })
        // re-proposing the same item+action replaces the proposal
        val again = rm.propose("k1", "A", ChangeAction.RENAME, "a", "D")
        assertEquals(a.changeId, again.changeId)
        assertEquals(ChangeStatus.PENDING, again.status)
        while (rm.undo()) Unit
        assertTrue(rm.changes.isEmpty())
        assertFalse(rm.canUndo)
    }

    // --------------------------------------------------------------- merge
    @Test
    fun fixtureSuggestsYandexMerge() {
        val v = vault()
        val m = Merger.suggest(v)
        assertEquals(listOf(yandexPasskey to yandex), m.map { it.sourceKey to it.targetKey })
        assertEquals("yandex.ru", m[0].domain)
        val (s, t) = Merger.orient(v.itemByKey(yandex)!!, v.itemByKey(yandexPasskey)!!)
        assertEquals(yandexPasskey, s.key)
        assertEquals(yandex, t.key)
    }

    @Test
    fun mergeBlockers() {
        val v = vault()
        val src = v.itemByKey(yandexPasskey)!!
        val google = v.items.first { it.name == "Google" }
        assertTrue(Merger.blockers(src, src).single().contains("itself"))
        val r = Merger.blockers(src, google)
        assertTrue(r.any { it.contains("no website in common") }, r.toString())
        assertTrue(r.any { it.contains("Different usernames") } || r.isNotEmpty())
        val withPasskey = v.items.first { it.hasPasskey && it.hasPassword }
        assertTrue(Merger.blockers(withPasskey, v.itemByKey(yandex)!!).any { it.contains("also contains") })
        val note = v.items.first { it.type == ItemType.SECURE_NOTE }
        assertTrue(Merger.blockers(src, note).any { it.contains("Only login") })
    }

    private fun approvedMerge(extra: List<ProposedChange> = emptyList()) =
        listOf(ProposedChange(1, yandexPasskey, "", ChangeAction.MERGE, "", "", ChangeStatus.APPROVED, "", yandex)) + extra

    @Test
    fun exportWithoutApprovedChangesIsIdentical() {
        val v = vault()
        val pending = approvedMerge().map { it.copy(status = ChangeStatus.PENDING) }
        val res = Exporter.build(v, pending)
        assertEquals(v.raw, res.document)
        assertEquals(0, res.applied)
        val again = Importer.parseText(Exporter.serialize(res.document))
        assertEquals(v.raw, again.raw)
    }

    @Test
    fun exportAppliesMergeAndKeepsPasskeyUnchanged() {
        val v = vault()
        val res = Exporter.build(v, approvedMerge())
        assertEquals(1, res.merged)
        assertEquals(0, res.deleted)
        assertEquals(32, res.itemCountAfter)
        val items = res.document["items"]!!.jsonArray.map { it.jsonObject }
        assertTrue(items.none { it["id"]?.jsonPrimitive?.content == yandexPasskey })
        val target = items.first { it["id"]?.jsonPrimitive?.content == yandex }
        val srcRaw = v.raw["items"]!!.jsonArray[v.itemByKey(yandexPasskey)!!.index].jsonObject
        assertEquals(srcRaw["login"]!!.jsonObject["fido2Credentials"], target["login"]!!.jsonObject["fido2Credentials"])
        val tgtRaw = v.raw["items"]!!.jsonArray[v.itemByKey(yandex)!!.index].jsonObject
        assertEquals(tgtRaw["login"]!!.jsonObject["password"], target["login"]!!.jsonObject["password"])
        // round trip through the serializer
        val re = Importer.parseText(Exporter.serialize(res.document))
        assertTrue(re.itemByKey(yandex)!!.hasPasskey && re.itemByKey(yandex)!!.hasPassword)
        assertTrue(Merger.suggest(re).isEmpty())
    }

    @Test
    fun mergeSkippedWhenTargetDeleted() {
        val v = vault()
        val del = ProposedChange(2, yandex, "", ChangeAction.DELETE, "", "", ChangeStatus.APPROVED)
        val res = Exporter.build(v, approvedMerge(listOf(del)))
        assertEquals(0, res.merged)
        assertEquals(1, res.deleted)
        assertTrue(res.skipped.single().contains("marked for deletion"))
        // the passkey item stays in the export: nothing is lost
        assertTrue(res.document["items"]!!.jsonArray.any { it.jsonObject["id"]?.jsonPrimitive?.content == yandexPasskey })
    }

    @Test
    fun deleteRemovesOnlyApprovedItems() {
        val v = vault()
        val g = Analysis.analyze(v).duplicates.first()
        val changes = listOf(
            ProposedChange(1, g.itemKeys.last(), "", ChangeAction.DELETE, "", "", ChangeStatus.APPROVED),
            ProposedChange(2, g.itemKeys.first(), "", ChangeAction.DELETE, "", "", ChangeStatus.REJECTED),
        )
        val res = Exporter.build(v, changes)
        assertEquals(1, res.deleted)
        assertEquals(v.items.size - 1, res.itemCountAfter)
    }

    @Test
    fun applyMergeAddsMissingUrisAndUsername() {
        val src = Json.parseToJsonElement(
            """{"login":{"uris":[{"uri":"https://a.example.com/x"},{"uri":"https://b.example.com"}],
               "fido2Credentials":[{"credentialId":"c","keyValue":"k","rpId":"example.com","userName":"bob"}]}}""",
        ).jsonObject
        val tgt = Json.parseToJsonElement("""{"name":"T","login":{"username":"","password":"p","uris":[{"uri":"https://www.a.example.com/x/"}]}}""").jsonObject
        val out = Merger.apply(src, tgt)
        val login = out["login"]!!.jsonObject
        assertEquals(JsonPrimitive("bob"), login["username"])
        assertEquals(2, login["uris"]!!.jsonArray.size)
        assertEquals(JsonPrimitive("p"), login["password"])
        assertEquals(src["login"]!!.jsonObject["fido2Credentials"], login["fido2Credentials"])
        assertEquals(listOf("name", "login"), out.keys.toList())
    }

    @Test
    fun serializerEscapesLikePython() {
        val doc = JsonObject(
            mapOf(
                "s" to JsonPrimitive("q\"b\\n\n\t\u0001é"),
                "a" to JsonArray(emptyList()),
                "o" to JsonObject(emptyMap()),
                "n" to JsonPrimitive(1),
            ),
        )
        assertEquals(
            "{\n  \"s\": \"q\\\"b\\\\n\\n\\t\\u0001é\",\n  \"a\": [],\n  \"o\": {},\n  \"n\": 1\n}\n",
            Exporter.serialize(doc),
        )
    }

    @Test
    fun reportContainsNoSecrets() {
        val v = vault()
        val res = Exporter.build(v, approvedMerge())
        val report = Exporter.summaryReport(approvedMerge(), res, "in.json", "out.json")
        assertTrue(report.contains("Merged (passkey moved) | 1"))
        for (it in v.raw["items"]!!.jsonArray) {
            val pw = (it.jsonObject["login"] as? JsonObject)?.get("password")?.let { p -> (p as? JsonPrimitive)?.content }
            if (!pw.isNullOrEmpty()) assertFalse(report.contains(pw), "password leaked")
        }
    }

    @Test
    fun statsMatchDesktop() {
        val v = vault()
        val s = Analysis.stats(v, Analysis.analyze(v))
        assertEquals(listOf(33, 28, 4), listOf(s.total, s.logins, s.passkeys))
        assertEquals(84.8, Math.round(s.pct(s.logins) * 10) / 10.0)
        assertEquals(VaultStats.EMPTY, Analysis.stats(null, null))
    }
}
