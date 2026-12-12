package app.bworganizer.core

import kotlinx.serialization.json.Json
import kotlinx.serialization.json.jsonObject
import kotlinx.serialization.json.jsonPrimitive
import org.junit.jupiter.api.Test
import java.util.Base64
import kotlin.test.assertContentEquals
import kotlin.test.assertEquals
import kotlin.test.assertFailsWith
import kotlin.test.assertFalse
import kotlin.test.assertNull
import kotlin.test.assertTrue

/** Update channel and delta patches. The patch fixture is SYNTHETIC (tools/make_update.py). */
class UpdatesTest {
    private val fx = Json.parseToJsonElement(GoldenParityTest.resource("update_patch.json")).jsonObject
    private fun b(k: String): ByteArray = Base64.getDecoder().decode(fx[k]!!.jsonPrimitive.content)
    private val old = b("old")
    private val new = b("new")
    private val patch = b("patch")
    private val base = "https://github.com/${Updates.REPO}/releases/download/android-v9.0.0/"

    private fun manifest(version: String = "9.0.0", platform: String = "android", fullUrl: String = base + "BitwardenOrganizer.apk") = """
        {"schema":1,"platform":"$platform","version":"$version","date":"2026-12-12",
         "notes":{"ru":["Новое"],"en":["New"]},
         "full":{"url":"$fullUrl","sha256":"${fx["new_sha256"]!!.jsonPrimitive.content}","size":${new.size}},
         "deltas":[{"from":"1.0.0","from_sha256":"${fx["old_sha256"]!!.jsonPrimitive.content}",
                    "url":"${base}p.patch","sha256":"${fx["patch_sha256"]!!.jsonPrimitive.content}","size":${patch.size}}]}
    """.trimIndent()

    private class Net(val files: MutableMap<String, ByteArray>) {
        val calls = ArrayList<String>()
        val fetch: Fetch = { url, max, _ ->
            calls += url
            val d = files[url] ?: throw UpdateException("network error")
            if (d.size > max) throw UpdateException("too large")
            d
        }
    }

    private fun net() = Net(
        mutableMapOf(
            Updates.MANIFEST_URL to manifest().toByteArray(),
            base + "p.patch" to patch,
            base + "BitwardenOrganizer.apk" to new,
        ),
    )

    @Test
    fun patchFixtureMatchesPython() {
        assertContentEquals(new, BsPatch.apply(old, patch))
        assertEquals(fx["new_sha256"]!!.jsonPrimitive.content, Updates.sha256(new))
    }

    @Test
    fun corruptPatchesAreRejected() {
        assertFailsWith<UpdateException> { BsPatch.apply(old, patch.copyOf(30)) }
        assertFailsWith<UpdateException> { BsPatch.apply(old, "BSDIFF40".toByteArray() + patch.copyOfRange(8, patch.size)) }
        val cut = patch.copyOf(patch.size - 20)
        assertFailsWith<UpdateException> { BsPatch.apply(old, cut) }
        val bad = patch.copyOf().also { it[33] = 0x7f } // new size no longer matches
        assertFailsWith<UpdateException> { BsPatch.apply(old, bad) }
    }

    @Test
    fun versionsAndUrls() {
        assertTrue(Updates.isNewer("1.10.0", "1.9.9"))
        assertFalse(Updates.isNewer("1.0.0", "1.0.0"))
        assertFailsWith<UpdateException> { Updates.parseVersion("1.0") }
        listOf("http://github.com/a", "https://evil.example.com/a", "https://user@github.com/a", "file:///x", "nonsense")
            .forEach { assertFailsWith<UpdateException>(it) { Updates.checkUrl(it) } }
        assertEquals(Updates.MANIFEST_URL, Updates.checkUrl(Updates.MANIFEST_URL))
    }

    @Test
    fun manifestValidation() {
        val info = Updates.parseManifest(manifest())
        assertEquals("9.0.0", info.version)
        assertEquals(listOf("Новое"), info.notesFor("ru"))
        assertEquals(listOf("New"), info.notesFor("de"))
        assertEquals("1.0.0", info.deltas.single().fromVersion)
        assertFailsWith<UpdateException> { Updates.parseManifest(manifest(platform = "windows-x64")) }
        assertFailsWith<UpdateException> { Updates.parseManifest(manifest(version = "nine")) }
        assertFailsWith<UpdateException> { Updates.parseManifest(manifest(fullUrl = "https://evil.example.com/x.apk")) }
        assertFailsWith<UpdateException> { Updates.parseManifest("{nope") }
        assertFailsWith<UpdateException> { Updates.parseManifest(manifest().replace("\"schema\":1", "\"schema\":2")) }
    }

    @Test
    fun checkReportsOnlyNewerVersions() {
        assertEquals("9.0.0", Updates.check("1.0.0", net().fetch)!!.version)
        assertNull(Updates.check("9.0.0", net().fetch))
        assertFailsWith<UpdateException> { Updates.check("1.0.0", Net(mutableMapOf()).fetch) }
    }

    @Test
    fun deltaDownloadsOnlyThePatch() {
        val n = net()
        val info = Updates.parseManifest(manifest())
        val dl = Updates.buildNewFile(info, old, "1.0.0", n.fetch)
        assertContentEquals(new, dl.data)
        assertTrue(dl.usedDelta)
        assertEquals(patch.size.toLong(), dl.downloaded)
        assertFalse(base + "BitwardenOrganizer.apk" in n.calls)
    }

    @Test
    fun fallsBackToFullDownload() {
        val info = Updates.parseManifest(manifest())
        // installed APK differs from the delta base
        val n1 = net()
        val d1 = Updates.buildNewFile(info, old + byteArrayOf(1), "1.0.0", n1.fetch)
        assertFalse(d1.usedDelta)
        assertContentEquals(new, d1.data)
        // damaged patch
        val n2 = net().also { it.files[base + "p.patch"] = patch.copyOf().also { p -> p[60] = (p[60] + 1).toByte() } }
        val d2 = Updates.buildNewFile(info, old, "1.0.0", n2.fetch)
        assertFalse(d2.usedDelta)
        // damaged full file
        val n3 = net().also { it.files[base + "BitwardenOrganizer.apk"] = new.copyOf().also { f -> f[0] = 1 } }
        assertFailsWith<UpdateException> { Updates.buildNewFile(info, null, "1.0.0", n3.fetch) }
    }

    @Test
    fun readLimitedEnforcesTheLimit() {
        assertContentEquals(byteArrayOf(1, 2, 3), Updates.readLimited(byteArrayOf(1, 2, 3).inputStream(), 3, 3, null))
        assertFailsWith<UpdateException> { Updates.readLimited(ByteArray(10).inputStream(), 0, 5, null) }
        assertFailsWith<UpdateException> { Updates.readLimited(ByteArray(1).inputStream(), 10, 5, null) }
    }

    @Test
    fun changelog() {
        val log = listOf(
            ChangelogEntry("1.1.0", "", listOf("б"), listOf("b")),
            ChangelogEntry("1.0.0", "", listOf("а"), listOf("a")),
            ChangelogEntry("1.2.0", "", listOf("в"), listOf("c")),
        )
        assertEquals(listOf("1.2.0", "1.1.0"), Updates.changesSince("1.0.0", "1.2.0", log).map { it.version })
        assertEquals(emptyList(), Updates.changesSince("1.2.0", "1.2.0", log))
        assertEquals(emptyList(), Updates.changesSince("bad", "1.2.0", log))
        assertTrue(Updates.changesSince("0.0.1", "99.0.0").isNotEmpty())
    }
}
