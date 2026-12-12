package app.bworganizer.core

import app.bworganizer.core.generated.ANDROID_CHANGELOG
import kotlinx.serialization.json.Json
import kotlinx.serialization.json.JsonArray
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.JsonPrimitive
import kotlinx.serialization.json.contentOrNull
import kotlinx.serialization.json.intOrNull
import kotlinx.serialization.json.longOrNull
import java.io.ByteArrayOutputStream
import java.io.InputStream
import java.net.URI
import java.security.MessageDigest
import java.util.zip.Inflater

/**
 * Update channel (mirrors app/services/updater.py). The only network access of the app:
 * a small JSON manifest and the update file, from GitHub releases only. No vault data is sent.
 */
class UpdateException(message: String) : Exception(message)

data class FileRef(val url: String, val sha256: String, val size: Long)

data class Delta(val fromVersion: String, val fromSha256: String, val file: FileRef)

data class UpdateInfo(
    val version: String,
    val date: String,
    val notes: Map<String, List<String>>,
    val full: FileRef,
    val deltas: List<Delta>,
) {
    fun notesFor(lang: String): List<String> = notes[lang] ?: notes["en"] ?: emptyList()
}

data class Download(val data: ByteArray, val usedDelta: Boolean, val downloaded: Long)

data class ChangelogEntry(val version: String, val date: String, val ru: List<String>, val en: List<String>) {
    fun notesFor(lang: String) = if (lang == I18n.RUSSIAN) ru else en
}

/** Downloads [url] (at most [maxBytes]); progress(done, total) is optional. */
typealias Fetch = (url: String, maxBytes: Long, progress: ((Long, Long) -> Unit)?) -> ByteArray

object Updates {
    const val REPO = "amanbayoff/Bitwarden-Organizer"
    const val MANIFEST_URL = "https://github.com/$REPO/releases/download/update-channel/android.json"
    const val RELEASES_PAGE = "https://github.com/$REPO/releases"
    const val USER_AGENT = "BitwardenOrganizer-Updater"
    const val PLATFORM = "android"
    val ALLOWED_HOSTS = setOf("github.com", "objects.githubusercontent.com", "release-assets.githubusercontent.com")
    const val MAX_MANIFEST = 256L * 1024
    const val MAX_FILE = 200L * 1024 * 1024
    private val SHA = Regex("^[0-9a-f]{64}$")
    private val VERSION = Regex("^(\\d+)\\.(\\d+)\\.(\\d+)$")

    fun checkUrl(url: String): String {
        val u = try {
            URI(url)
        } catch (e: Exception) {
            throw UpdateException("update address not allowed")
        }
        if (u.scheme != "https" || u.host?.lowercase() !in ALLOWED_HOSTS || u.userInfo != null) {
            throw UpdateException("update address not allowed")
        }
        return url
    }

    fun parseVersion(v: String): List<Int> =
        VERSION.matchEntire(v.trim())?.groupValues?.drop(1)?.map { it.toInt() }
            ?: throw UpdateException("invalid version: $v")

    fun isNewer(candidate: String, current: String): Boolean {
        val a = parseVersion(candidate)
        val b = parseVersion(current)
        for (i in 0..2) if (a[i] != b[i]) return a[i] > b[i]
        return false
    }

    private fun str(o: JsonObject, k: String) = (o[k] as? JsonPrimitive)?.contentOrNull ?: ""

    private fun fileRef(o: Any?): FileRef {
        val obj = o as? JsonObject ?: throw UpdateException("malformed manifest entry")
        val sha = str(obj, "sha256").lowercase()
        val size = (obj["size"] as? JsonPrimitive)?.longOrNull ?: 0L
        if (!SHA.matches(sha) || size <= 0 || size > MAX_FILE) throw UpdateException("malformed manifest entry")
        return FileRef(checkUrl(str(obj, "url")), sha, size)
    }

    fun parseManifest(text: String, platform: String = PLATFORM): UpdateInfo {
        val doc = try {
            Json.parseToJsonElement(text) as? JsonObject
        } catch (e: Exception) {
            null
        } ?: throw UpdateException("the update manifest is not valid JSON")
        if ((doc["schema"] as? JsonPrimitive)?.intOrNull != 1 || str(doc, "platform") != platform) {
            throw UpdateException("unexpected update manifest")
        }
        val version = str(doc, "version")
        parseVersion(version)
        val notes = (doc["notes"] as? JsonObject)?.mapNotNull { (k, v) ->
            (v as? JsonArray)?.let { arr -> k to arr.mapNotNull { (it as? JsonPrimitive)?.contentOrNull } }
        }?.toMap() ?: emptyMap()
        val deltas = (doc["deltas"] as? JsonArray ?: JsonArray(emptyList())).map { d ->
            val o = d as? JsonObject ?: throw UpdateException("malformed manifest entry")
            val from = str(o, "from")
            parseVersion(from)
            val fromSha = str(o, "from_sha256").lowercase()
            if (!SHA.matches(fromSha)) throw UpdateException("malformed manifest entry")
            Delta(from, fromSha, fileRef(o))
        }
        return UpdateInfo(version, str(doc, "date"), notes, fileRef(doc["full"]), deltas)
    }

    fun sha256(data: ByteArray): String =
        MessageDigest.getInstance("SHA-256").digest(data).joinToString("") { "%02x".format(it) }

    /** Returns the newer release, or null when [current] is up to date. */
    fun check(current: String, fetch: Fetch, url: String = MANIFEST_URL): UpdateInfo? {
        val info = parseManifest(fetch(url, MAX_MANIFEST, null).toString(Charsets.UTF_8))
        return if (isNewer(info.version, current)) info else null
    }

    fun chooseDelta(info: UpdateInfo, currentVersion: String, currentSha: String): Delta? =
        info.deltas.firstOrNull { it.fromVersion == currentVersion && it.fromSha256 == currentSha }

    /**
     * Rebuilds the new APK from a delta when one fits the installed file, otherwise downloads
     * the full file. The result always matches the manifest's SHA-256, or an error is thrown.
     */
    fun buildNewFile(
        info: UpdateInfo,
        current: ByteArray?,
        currentVersion: String,
        fetch: Fetch,
        progress: ((Long, Long) -> Unit)? = null,
    ): Download {
        val delta = current?.let { chooseDelta(info, currentVersion, sha256(it)) }
        if (delta != null && current != null) {
            try {
                val patch = fetch(delta.file.url, delta.file.size, progress)
                if (sha256(patch) == delta.file.sha256) {
                    val rebuilt = BsPatch.apply(current, patch)
                    if (sha256(rebuilt) == info.full.sha256) return Download(rebuilt, true, patch.size.toLong())
                }
            } catch (e: UpdateException) {
                // fall back to the full download below
            } catch (e: java.io.IOException) {
                // fall back to the full download below
            }
        }
        val data = fetch(info.full.url, info.full.size, progress)
        if (sha256(data) != info.full.sha256) throw UpdateException("checksum mismatch: the download is damaged")
        return Download(data, false, data.size.toLong())
    }

    /** Reads at most [maxBytes] from [input] (used by the Android HTTP client). */
    fun readLimited(input: InputStream, total: Long, maxBytes: Long, progress: ((Long, Long) -> Unit)?): ByteArray {
        if (total > maxBytes) throw UpdateException("download is larger than expected")
        val out = ByteArrayOutputStream()
        val buf = ByteArray(256 * 1024)
        var done = 0L
        while (true) {
            val n = input.read(buf)
            if (n < 0) break
            done += n
            if (done > maxBytes) throw UpdateException("download is larger than expected")
            out.write(buf, 0, n)
            progress?.invoke(done, total)
        }
        return out.toByteArray()
    }

    /** Release notes newer than [previous] up to [current], newest first. */
    fun changesSince(previous: String, current: String, log: List<ChangelogEntry> = ANDROID_CHANGELOG): List<ChangelogEntry> =
        try {
            log.filter { isNewer(it.version, previous) && !isNewer(it.version, current) }
                .sortedByDescending { parseVersion(it.version).let { v -> v[0] * 1_000_000 + v[1] * 1000 + v[2] } }
        } catch (e: UpdateException) {
            emptyList()
        }
}

/**
 * Applies a "BWODIFF1" patch: the bsdiff algorithm with zlib instead of bzip2
 * (written by tools/make_update.py). Every length is checked before use.
 */
object BsPatch {
    private val MAGIC = "BWODIFF1".toByteArray()

    private fun int64(b: ByteArray, at: Int): Long {
        var y = 0L
        for (i in 7 downTo 0) y = (y shl 8) or (b[at + i].toLong() and 0xff)
        val neg = y < 0
        y = y and Long.MAX_VALUE
        return if (neg) -y else y
    }

    fun apply(old: ByteArray, patch: ByteArray): ByteArray {
        if (patch.size < 40 || !patch.copyOfRange(0, 8).contentEquals(MAGIC)) throw UpdateException("not an update patch")
        val lc = int64(patch, 8)
        val ld = int64(patch, 16)
        val le = int64(patch, 24)
        val size = int64(patch, 32)
        val limit = Updates.MAX_FILE
        if (lc < 0 || ld < 0 || le < 0 || lc % 24 != 0L || size != ld + le || size > limit || lc > limit) {
            throw UpdateException("corrupt patch")
        }
        val body = inflate(patch, 40, lc + ld + le)
        val ctrlEnd = lc.toInt()
        var diffAt = ctrlEnd
        var extraAt = (lc + ld).toInt()
        val out = ByteArray(size.toInt())
        var newPos = 0
        var oldPos = 0L
        var c = 0
        while (c < ctrlEnd) {
            val add = int64(body, c)
            val copy = int64(body, c + 8)
            val seek = int64(body, c + 16)
            c += 24
            if (add < 0 || copy < 0 || newPos + add + copy > size) throw UpdateException("corrupt patch")
            if (diffAt + add > lc + ld) throw UpdateException("corrupt patch")
            for (i in 0 until add.toInt()) {
                val o = oldPos + i
                val base = if (o in 0 until old.size) old[o.toInt()].toInt() else 0
                out[newPos + i] = (body[diffAt + i].toInt() + base).toByte()
            }
            diffAt += add.toInt()
            newPos += add.toInt()
            oldPos += add
            if (extraAt + copy > lc + ld + le) throw UpdateException("corrupt patch")
            System.arraycopy(body, extraAt, out, newPos, copy.toInt())
            extraAt += copy.toInt()
            newPos += copy.toInt()
            oldPos += seek
        }
        if (newPos.toLong() != size) throw UpdateException("corrupt patch")
        return out
    }

    private fun inflate(src: ByteArray, offset: Int, expected: Long): ByteArray {
        val inf = Inflater()
        try {
            inf.setInput(src, offset, src.size - offset)
            val out = ByteArray(expected.toInt())
            var n = 0
            while (n < out.size) {
                val r = inf.inflate(out, n, out.size - n)
                if (r == 0 && (inf.finished() || inf.needsInput() || inf.needsDictionary())) break
                n += r
            }
            if (n != out.size || inf.inflate(ByteArray(1)) != 0 || !inf.finished()) throw UpdateException("corrupt patch")
            return out
        } catch (e: java.util.zip.DataFormatException) {
            throw UpdateException("corrupt patch")
        } finally {
            inf.end()
        }
    }
}
