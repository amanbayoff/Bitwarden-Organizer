package app.bworganizer.core

import kotlinx.serialization.json.Json
import kotlinx.serialization.json.JsonArray
import kotlinx.serialization.json.JsonElement
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.JsonPrimitive
import kotlinx.serialization.json.double
import kotlinx.serialization.json.int
import kotlinx.serialization.json.jsonArray
import kotlinx.serialization.json.jsonObject
import kotlinx.serialization.json.jsonPrimitive
import org.junit.jupiter.api.BeforeEach
import org.junit.jupiter.api.Test
import kotlin.test.assertEquals

/** The Kotlin engine must give exactly the results of the desktop Python engine. */
class GoldenParityTest {
    companion object {
        val golden: JsonObject by lazy { Json.parseToJsonElement(resource("golden_analysis.json")).jsonObject }
        fun resource(name: String): String =
            GoldenParityTest::class.java.classLoader.getResourceAsStream(name)!!.readBytes().toString(Charsets.UTF_8)
    }

    @BeforeEach
    fun english() {
        I18n.language = I18n.ENGLISH
    }

    private fun JsonElement.s() = jsonPrimitive.content
    private fun JsonElement.strings() = jsonArray.map { it.s() }

    @Test
    fun uris() {
        for (c in golden["uris"]!!.jsonArray.map { it.jsonObject }) {
            val u = c["uri"]!!.s()
            val host = Domains.extractHost(u)
            assertEquals(c["host"]!!.s(), host, "host of '$u'")
            assertEquals(c["registrable"]!!.s(), Domains.registrableDomain(host), "registrable of '$u'")
            assertEquals(c["label"]!!.s(), Domains.domainLabel(host), "label of '$u'")
            assertEquals(c["normalized"]!!.s(), Domains.normalizeUri(u), "normalized '$u'")
        }
    }

    @Test
    fun names() {
        for (c in golden["names"]!!.jsonArray.map { it.jsonObject }) {
            val r = c["result"]!!.jsonArray
            val got = Renamer.suggestName(c["name"]!!.s(), c["domain"]!!.s())
            assertEquals(Triple(r[0].s(), r[1].jsonPrimitive.double, r[2].s()), got, "name '${c["name"]}'")
        }
    }

    private fun check(case: String, raw: JsonElement) {
        val vault = Importer.parseDocument(raw)
        val a = Analysis.analyze(vault)
        val g = golden[case]!!.jsonObject
        val items = g["items"]!!.jsonArray.map { it.jsonObject }
        assertEquals(items.size, vault.items.size, "$case item count")
        for ((exp, it) in items.zip(vault.items)) {
            assertEquals(exp["key"]!!.s(), it.key)
            assertEquals(exp["hosts"]!!.strings(), it.hosts, "$case hosts ${it.key}")
            assertEquals(exp["domains"]!!.strings(), it.domains, "$case domains ${it.key}")
            val cr = a.categories.getValue(it.key)
            assertEquals(exp["category"]!!.s(), cr.category, "$case category ${it.key} '${it.name}'")
            assertEquals(exp["confidence"]!!.jsonPrimitive.double, cr.confidence, "$case confidence ${it.key}")
            assertEquals(exp["reason"]!!.s(), cr.reason, "$case reason ${it.key}")
        }
        val dups = g["duplicates"]!!.jsonArray.map { it.jsonObject }
        assertEquals(
            dups.map { listOf(it["kind"]!!.s(), it["confidence"]!!.jsonPrimitive.double, it["reason"]!!.s(), it["keys"]!!.strings()) },
            a.duplicates.map { listOf(it.kind.value, it.confidence, it.reason, it.itemKeys.toList()) },
            "$case duplicates",
        )
        assertEquals(
            g["passkeys"]!!.jsonArray.map { it.jsonObject }.map {
                listOf(it["key"]!!.s(), it["index"]!!.jsonPrimitive.int, it["missing"]!!.strings(), it["status"]!!.s())
            },
            a.passkeys.passkeys.map { listOf(it.itemKey, it.credentialIndex, it.missingFields, it.status) },
            "$case passkeys",
        )
        assertEquals(
            g["unknown"]!!.jsonArray.map { it.jsonObject }.map { listOf(it["key"]!!.s(), it["reason"]!!.s()) },
            a.passkeys.unknown.map { listOf(it.itemKey, it.reason) },
            "$case unknown credentials",
        )
        assertEquals(
            g["renames"]!!.jsonArray.map { it.jsonObject }.map {
                listOf(it["key"]!!.s(), it["suggested"]!!.s(), it["confidence"]!!.jsonPrimitive.double, it["reason"]!!.s())
            },
            a.renames.map { listOf(it.itemKey, it.suggested, it.confidence, it.reason) },
            "$case renames",
        )
        assertEquals(
            g["merges"]!!.jsonArray.map { it.jsonObject }.map {
                listOf(it["source"]!!.s(), it["target"]!!.s(), it["domain"]!!.s(), it["confidence"]!!.jsonPrimitive.double)
            },
            a.merges.map { listOf(it.sourceKey, it.targetKey, it.domain, it.confidence) },
            "$case merges",
        )
    }

    @Test
    fun fixtureAnalysis() = check("fixture", Json.parseToJsonElement(resource("synthetic_vault.json")))

    @Test
    fun largeAnalysis() = check("large", golden["large_raw"]!!)

    @Test
    fun mixedAnalysis() = check("mixed", golden["mixed_raw"]!!)

    @Test
    fun exportMatchesPythonByteForByte() {
        val vault = Importer.parseBytes(resource("synthetic_vault.json").toByteArray())
        val e = golden["export"]!!.jsonObject
        val changes = e["changes"]!!.jsonArray.map { it.jsonObject }.map {
            ProposedChange(
                it["id"]!!.jsonPrimitive.int, it["key"]!!.s(), "", ChangeAction.valueOf(it["action"]!!.s()), "",
                it["proposed"]!!.s(), ChangeStatus.APPROVED, "", it["target"]!!.s(),
            )
        }
        var n = 0
        val res = Exporter.build(vault, changes, ExportOptions(categoryFolderPrefix = "Cat/")) {
            n++
            "00000000-0000-4000-8000-%012d".format(n)
        }
        assertEquals(e["counts"]!!.jsonArray.map { it.jsonPrimitive.int }, listOf(res.renamed, res.moved, res.categorized, res.deleted, res.merged))
        assertEquals(e["skipped"]!!.strings(), res.skipped)
        assertEquals(e["folders_created"]!!.strings(), res.foldersCreated)
        assertEquals(e["text"]!!.s(), Exporter.serialize(res.document))
    }

}
