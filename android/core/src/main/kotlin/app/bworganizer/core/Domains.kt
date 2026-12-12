package app.bworganizer.core

import app.bworganizer.core.generated.MULTI_SUFFIXES

/**
 * Offline URI / domain helpers - a faithful port of the desktop's app/core/domains.py
 * (including the URL parsing behaviour of Python's urllib.parse.urlsplit that matters here).
 * No network lookups.
 */
object Domains {
    private val ANDROID_RE = Regex("^androidapp://([\\w.]+)", RegexOption.IGNORE_CASE)
    private val IP_RE = Regex("^\\d{1,3}(\\.\\d{1,3}){3}$")

    private data class Parts(val host: String, val path: String)

    /** Minimal urlsplit: returns lower-case hostname and path, or null when Python would raise. */
    private fun split(text: String): Parts? {
        val schemeEnd = text.indexOf("://")
        if (schemeEnd < 0) return Parts("", "")
        val rest = text.substring(schemeEnd + 3)
        val authEnd = rest.indexOfAny(charArrayOf('/', '?', '#')).let { if (it < 0) rest.length else it }
        val authority = rest.substring(0, authEnd)
        var path = rest.substring(authEnd)
        val q = path.indexOfAny(charArrayOf('?', '#'))
        if (q >= 0) path = path.substring(0, q)
        val hostPort = authority.substringAfterLast('@')
        val host: String
        if (hostPort.startsWith("[")) {
            val close = hostPort.indexOf(']')
            if (close < 0) return null // Python: ValueError (invalid IPv6 URL)
            host = hostPort.substring(1, close)
        } else {
            if (hostPort.contains(']')) return null
            host = hostPort.substringBefore(':')
        }
        return Parts(host.lowercase(), path)
    }

    fun extractHost(uri: String?): String {
        if (uri == null) return ""
        var text = uri.trim()
        if (text.isEmpty()) return ""
        ANDROID_RE.find(text)?.let { m ->
            val parts = m.groupValues[1].lowercase().split(".")
            return if (parts.size >= 2) "${parts[1]}.${parts[0]}" else parts[0]
        }
        if (!text.contains("://")) text = "http://$text"
        val parts = split(text) ?: return ""
        var host = parts.host.trim('.').lowercase()
        if (host.startsWith("www.")) host = host.substring(4)
        return host
    }

    fun registrableDomain(host: String?): String {
        val h = (host ?: "").trim('.').lowercase()
        if (h.isEmpty() || IP_RE.matches(h) || !h.contains('.')) return h
        val labels = h.split(".")
        if (labels.size >= 3 && labels.takeLast(2).joinToString(".") in MULTI_SUFFIXES) {
            return labels.takeLast(3).joinToString(".")
        }
        return labels.takeLast(2).joinToString(".")
    }

    fun domainLabel(domain: String): String {
        val d = registrableDomain(domain)
        if (d.isEmpty()) return ""
        val labels = d.split(".")
        if (labels.size >= 3 && labels.takeLast(2).joinToString(".") in MULTI_SUFFIXES) {
            return labels[labels.size - 3]
        }
        return labels[0]
    }

    fun normalizeUri(uri: String?): String {
        if (uri == null) return ""
        var text = uri.trim()
        if (text.isEmpty()) return ""
        if (!text.contains("://")) text = "http://$text"
        val parts = split(text) ?: return text.lowercase()
        var host = parts.host
        if (host.startsWith("www.")) host = host.substring(4)
        return host + parts.path.trimEnd('/').lowercase()
    }
}
