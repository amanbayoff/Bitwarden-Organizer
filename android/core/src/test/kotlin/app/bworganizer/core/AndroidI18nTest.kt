package app.bworganizer.core

import org.junit.jupiter.api.Test
import java.io.File
import kotlin.test.assertTrue
import kotlin.test.fail

/**
 * Every user-visible literal of the Android app (and of :core) must have a Russian
 * translation, and every {placeholder} must survive translation.
 */
class AndroidI18nTest {
    private val roots = listOf(File("../app/src/main/kotlin"), File("src/main/kotlin"))

    /** A Kotlin string expression: "a" + "b" ... (no templates). */
    private val strExpr = Regex("""\s*("(?:[^"\\$]|\\.)*"(?:\s*\+\s*"(?:[^"\\$]|\\.)*")*)""")

    private fun unquote(expr: String): String =
        Regex(""""((?:[^"\\]|\\.)*)"""").findAll(expr).joinToString("") { m ->
            m.groupValues[1].replace("\\n", "\n").replace("\\\"", "\"").replace("\\\\", "\\").replace("\\$", "$")
        }

    private fun literals(): Map<String, String> {
        val out = LinkedHashMap<String, String>()
        val files = roots.flatMap { r -> r.walkTopDown().filter { it.extension == "kt" && "generated" !in it.path }.toList() }
        assertTrue(files.size > 10, "sources not found from ${File(".").absolutePath}")
        for (f in files) {
            val text = f.readText()
            // tr("..."), PageColumn("title", "subtitle")
            for (call in Regex("""\b(tr|PageColumn)\(""").findAll(text)) {
                var pos = call.range.last + 1
                val maxArgs = if (call.groupValues[1] == "tr") 1 else 2
                for (i in 0 until maxArgs) {
                    val m = strExpr.matchAt(text, pos) ?: break
                    out[unquote(m.groupValues[1])] = "${f.name}"
                    pos = m.range.last + 1
                    val comma = Regex("""\s*,""").matchAt(text, pos) ?: break
                    pos = comma.range.last + 1
                }
            }
            // enum Page(title, subtitle)
            if (f.name == "Controller.kt") {
                val body = text.substringAfter("enum class Page").substringAfter("{").substringBefore(";")
                for (m in Regex("""\(\s*("(?:[^"\\]|\\.)*"(?:\s*\+\s*"(?:[^"\\]|\\.)*")*)\s*,\s*("(?:[^"\\]|\\.)*"(?:\s*\+\s*"(?:[^"\\]|\\.)*")*)""").findAll(body)) {
                    out[unquote(m.groupValues[1])] = "Page"
                    out[unquote(m.groupValues[2])] = "Page"
                }
            }
        }
        return out
    }

    @Test
    fun everyAndroidStringIsTranslated() {
        val lits = literals()
        assertTrue(lits.size > 150, "scanner found only ${lits.size} strings")
        val missing = lits.filterKeys { it.isNotBlank() && !I18n.hasTranslation(it) && it != "TOTP" }
        if (missing.isNotEmpty()) fail("Missing Russian translations:\n" + missing.entries.joinToString("\n") { "  [${it.value}] ${it.key}" })
    }

    @Test
    fun placeholdersSurviveTranslation() {
        I18n.language = I18n.RUSSIAN
        val ph = Regex("""\{[a-z_]+\}""")
        val bad = literals().keys.filter { I18n.hasTranslation(it) }.filter { k ->
            ph.findAll(k).map { it.value }.toSet() != ph.findAll(tr(k)).map { it.value }.toSet()
        }
        assertTrue(bad.isEmpty(), "placeholder mismatch: $bad")
    }
}
