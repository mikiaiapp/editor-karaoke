package es.cantacasa

/** Turnos y clasificación de una noche: cada jugador canta por orden, sin repetir canción. */
class Party(val players: List<String>) {
    private val points = players.associateWith { 0 }.toMutableMap()
    private val sung = players.associateWith { 0 }.toMutableMap()
    private val used = HashSet<String>()
    private var turn = 0
    /** Cada canción cantada en la noche, para saber cuál fue la más aplaudida. */
    class Performance(val player: String, val song: String, val points: Int)
    val performances = mutableListOf<Performance>()
    val best get() = performances.maxByOrNull { it.points }

    val player get() = players[turn % players.size]
    val round get() = turn / players.size + 1

    /** Una canción al azar que no haya salido; si ya salieron todas, se empieza de nuevo. */
    fun <T> pick(songs: List<T>, id: (T) -> String): T? {
        var left = songs.filter { id(it) !in used }
        if (left.isEmpty()) {
            used.clear()
            left = songs
        }
        return left.randomOrNull()?.also { used.add(id(it)) }
    }

    fun score(points: Int, song: String = "") {
        performances.add(Performance(player, song, points))
        this.points[player] = this.points.getValue(player) + points
        sung[player] = sung.getValue(player) + 1
        turn++
    }

    fun skip() {
        turn++
    }

    /** Nombre, puntos y canciones cantadas, de más a menos puntos. */
    fun ranking() = players.map { Triple(it, points.getValue(it), sung.getValue(it)) }.sortedByDescending { it.second }
}
