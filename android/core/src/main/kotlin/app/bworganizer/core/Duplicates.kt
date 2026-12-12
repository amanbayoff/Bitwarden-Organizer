package app.bworganizer.core

enum class DuplicateKind(val value: String, val rank: Int) {
    EXACT("Exact", 3),
    LIKELY("Likely", 2),
    SIMILAR("Similar name", 1),
}

data class DuplicateGroup(
    var groupId: Int,
    var kind: DuplicateKind,
    var confidence: Double,
    var reason: String,
    val itemKeys: MutableList<String> = mutableListOf(),
)

/** Port of Python's difflib.SequenceMatcher(None, a, b).ratio() (no junk, autojunk only >= 200). */
internal object SequenceMatcher {
    fun ratio(a: String, b: String): Double {
        val total = a.length + b.length
        if (total == 0) return 1.0
        return 2.0 * matches(a, b) / total
    }

    private fun matches(a: String, b: String): Int {
        val n = b.length
        val b2j = HashMap<Char, MutableList<Int>>()
        b.forEachIndexed { i, c -> b2j.getOrPut(c) { mutableListOf() }.add(i) }
        if (n >= 200) {
            val ntest = n / 100 + 1
            val popular = b2j.filterValues { it.size > ntest }.keys
            popular.forEach { b2j.remove(it) }
        }
        var total = 0
        val queue = ArrayDeque<IntArray>()
        queue.add(intArrayOf(0, a.length, 0, n))
        while (queue.isNotEmpty()) {
            val (alo, ahi, blo, bhi) = queue.removeLast()
            val m = longest(a, b, b2j, alo, ahi, blo, bhi)
            val (i, j, k) = m
            if (k > 0) {
                total += k
                if (alo < i && blo < j) queue.add(intArrayOf(alo, i, blo, j))
                if (i + k < ahi && j + k < bhi) queue.add(intArrayOf(i + k, ahi, j + k, bhi))
            }
        }
        return total
    }

    private fun longest(
        a: String, b: String, b2j: Map<Char, List<Int>>, alo: Int, ahi: Int, blo: Int, bhi: Int,
    ): IntArray {
        var besti = alo
        var bestj = blo
        var bestsize = 0
        var j2len = HashMap<Int, Int>()
        for (i in alo until ahi) {
            val newj2len = HashMap<Int, Int>()
            for (j in b2j[a[i]] ?: emptyList()) {
                if (j < blo) continue
                if (j >= bhi) break
                val k = (j2len[j - 1] ?: 0) + 1
                newj2len[j] = k
                if (k > bestsize) {
                    besti = i - k + 1
                    bestj = j - k + 1
                    bestsize = k
                }
            }
            j2len = newj2len
        }
        // difflib extends the match over equal non-junk neighbours. There is no junk here,
        // so this only matters for "popular" characters dropped by autojunk (len(b) >= 200).
        while (besti > alo && bestj > blo && a[besti - 1] == b[bestj - 1]) {
            besti--; bestj--; bestsize++
        }
        while (besti + bestsize < ahi && bestj + bestsize < bhi && a[besti + bestsize] == b[bestj + bestsize]) {
            bestsize++
        }
        return intArrayOf(besti, bestj, bestsize)
    }
}

private class UnionFind {
    val parent = HashMap<String, String>()
    fun find(x0: String): String {
        var x = x0
        parent.putIfAbsent(x, x)
        while (parent[x] != x) {
            parent[x] = parent[parent[x]!!]!!
            x = parent[x]!!
        }
        return x
    }

    fun union(a: String, b: String) {
        val ra = find(a)
        val rb = find(b)
        if (ra != rb) parent[rb] = ra
    }
}

/** Duplicate detection on non-secret attributes only. Passwords are never compared. */
class DuplicateDetector(private val similarityThreshold: Double = 0.88, private val maxBlock: Int = 400) {
    private data class Edge(val a: String, val b: String, val kind: DuplicateKind, val conf: Double, val reason: String)

    fun detect(items: List<VaultItem>): List<DuplicateGroup> {
        val edges = mutableListOf<Edge>()
        val active = items.filter { !it.deleted }

        val byId = LinkedHashMap<String, MutableList<VaultItem>>()
        for (it in active) it.id?.let { id -> byId.getOrPut(id) { mutableListOf() }.add(it) }
        for (group in byId.values) for (other in group.drop(1)) {
            edges += Edge(group[0].key, other.key, DuplicateKind.EXACT, 1.0, tr("Same item id"))
        }

        val exact = LinkedHashMap<List<Any>, MutableList<VaultItem>>()
        for (it in active) {
            val uris = it.uris.map { u -> Domains.normalizeUri(u) }.toSortedSet().toList()
            exact.getOrPut(listOf(it.type.code, normName(it.name), normUser(it.username), uris)) { mutableListOf() }.add(it)
        }
        for ((k, group) in exact) {
            @Suppress("UNCHECKED_CAST")
            val nonEmpty = (k[1] as String).isNotEmpty() || (k[2] as String).isNotEmpty() || (k[3] as List<String>).isNotEmpty()
            if (group.size > 1 && nonEmpty) for (other in group.drop(1)) {
                edges += Edge(group[0].key, other.key, DuplicateKind.EXACT, 1.0, tr("Same name, username and website"))
            }
        }

        val likely = LinkedHashMap<Pair<String, String>, MutableList<VaultItem>>()
        for (it in active) {
            val user = normUser(it.username)
            if (user.isEmpty()) continue
            for (dom in it.domains) likely.getOrPut(user to dom) { mutableListOf() }.add(it)
        }
        for ((k, group) in likely) {
            val uniq = LinkedHashMap<String, VaultItem>()
            for (g in group) uniq[g.key] = g
            val u = uniq.values.toList()
            if (u.size > 1) for (other in u.drop(1)) {
                edges += Edge(u[0].key, other.key, DuplicateKind.LIKELY, 0.85, tr("Same username on {dom}").fmt("dom" to k.second))
            }
        }

        val blocks = LinkedHashMap<String, MutableList<VaultItem>>()
        for (it in active) {
            val n = normName(it.name).replace(" ", "")
            if (n.length >= 3) blocks.getOrPut(n.substring(0, 3)) { mutableListOf() }.add(it)
        }
        for (block0 in blocks.values) {
            if (block0.size < 2) continue
            val block = block0.take(maxBlock)
            for (i in block.indices) {
                val a = block[i]
                val na = normName(a.name)
                for (j in i + 1 until block.size) {
                    val b = block[j]
                    if (a.type != b.type) continue
                    val ua = normUser(a.username)
                    val ub = normUser(b.username)
                    if (ua.isNotEmpty() && ub.isNotEmpty() && ua != ub) continue
                    if (a.domains.isNotEmpty() && b.domains.isNotEmpty() && a.domains.intersect(b.domains.toSet()).isEmpty()) continue
                    val nb = normName(b.name)
                    val ratio = if (na == nb) 1.0 else SequenceMatcher.ratio(na, nb)
                    if (ratio >= similarityThreshold) {
                        edges += Edge(a.key, b.key, DuplicateKind.SIMILAR, round2(0.5 + 0.2 * ratio), tr("Similar item names"))
                    }
                }
            }
        }

        val uf = UnionFind()
        for (e in edges) uf.union(e.a, e.b)
        val groups = LinkedHashMap<String, DuplicateGroup>()
        val order = HashMap<String, Int>()
        items.forEachIndexed { i, it -> order.putIfAbsent(it.key, i) }
        for (e in edges) {
            val root = uf.find(e.a)
            var g = groups[root]
            if (g == null) {
                g = DuplicateGroup(0, e.kind, e.conf, e.reason)
                groups[root] = g
            } else if (e.kind.rank > g.kind.rank || (e.kind.rank == g.kind.rank && e.conf > g.confidence)) {
                g.kind = e.kind; g.confidence = e.conf; g.reason = e.reason
            }
            for (k in listOf(e.a, e.b)) if (k !in g.itemKeys) g.itemKeys += k
        }
        val result = groups.values.sortedWith(
            compareBy<DuplicateGroup>({ -it.kind.rank }, { -it.confidence }, { g -> g.itemKeys.minOf { order[it] ?: 0 } }),
        )
        result.forEachIndexed { i, g ->
            g.groupId = i + 1
            g.itemKeys.sortBy { order[it] ?: 0 }
        }
        return result
    }

    companion object {
        private val NON_ALNUM = Regex("[^a-z0-9]+")
        internal fun normName(name: String): String = NON_ALNUM.replace(name.lowercase(), " ").trim()
        internal fun normUser(u: String): String = u.trim().lowercase()
    }
}
