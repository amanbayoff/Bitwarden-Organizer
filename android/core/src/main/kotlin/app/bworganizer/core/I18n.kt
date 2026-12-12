package app.bworganizer.core

import app.bworganizer.core.generated.RU

/**
 * UI translation layer shared with the desktop app: English source strings -> Russian.
 * The dictionary is generated from the desktop's app/i18n_ru.py (tools/gen_android.py).
 */
object I18n {
    const val RUSSIAN = "ru"
    const val ENGLISH = "en"

    @Volatile
    var language: String = RUSSIAN
        set(value) {
            field = if (value == ENGLISH) ENGLISH else RUSSIAN
        }

    fun tr(text: String): String = if (language == RUSSIAN) RU[text] ?: RU_ANDROID[text] ?: text else text

    /** Map a translated display string back to its source string. */
    fun untr(text: String, candidates: Collection<String>): String =
        candidates.firstOrNull { tr(it) == text } ?: text

    fun hasTranslation(text: String): Boolean = RU.containsKey(text) || RU_ANDROID.containsKey(text)
}

fun tr(text: String): String = I18n.tr(text)

/** Python-style ``str.format`` with named placeholders: "{n} items".fmt("n" to 3). */
fun String.fmt(vararg args: Pair<String, Any?>): String {
    var out = this
    for ((k, v) in args) out = out.replace("{$k}", v.toString())
    return out
}
