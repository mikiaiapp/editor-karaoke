package es.cantacasa

import java.util.Calendar
import java.util.TimeZone

/** Frase que se muestra: cambia [hold] ms después de acabar, o antes si ya empieza la siguiente. */
fun visibleLine(ends: List<Double>, starts: List<Double>, time: Double, hold: Double): Int {
    val i = ends.indices.firstOrNull { time < minOf(ends[it] + hold, maxOf(ends[it], starts.getOrElse(it + 1) { Double.MAX_VALUE })) }
    return i ?: ends.lastIndex
}

/**
 * Adónde saltar en una pausa larga: 3 s antes de la siguiente frase, -1 para acabar la canción
 * o null si no merece la pena. Las frases son pares (inicio, fin) en ms.
 */
fun skipTarget(phrases: List<Pair<Double, Double>>, time: Double, end: Double?): Long? {
    if (phrases.any { time >= it.first && time < it.second }) return null
    val next = phrases.filter { it.first > time }.minByOrNull { it.first }
    if (next != null) return if (next.first - time > 8000) (next.first - 3000).toLong() else null
    return if (end != null && end - time > 8000 && phrases.isNotEmpty()) -1L else null
}

/** En canciones sin dueto, las frases se alternan de dos en dos entre los dos micros. */
fun splitForDuet(lines: List<Line>): List<List<Line>> =
    lines.withIndex().partition { (it.index / 2) % 2 == 0 }.toList().map { part -> part.map { it.value } }

/** Días seguidos, como máximo, en los que se ha cantado. */
fun dayStreak(times: List<Long>, zone: TimeZone = TimeZone.getDefault()): Int {
    val days = times.map { (it + zone.getOffset(it)) / 86_400_000 }.distinct().sorted()
    var best = 0
    var run = 0
    for ((i, day) in days.withIndex()) {
        run = if (i > 0 && day == days[i - 1] + 1) run + 1 else 1
        best = maxOf(best, run)
    }
    return best
}

/** Logros conseguidos con las puntuaciones de un jugador. */
fun badges(results: List<Result>): List<String> {
    val songs = results.map { it.path }.distinct().size
    val best = results.maxOfOrNull { it.score } ?: 0
    val streak = dayStreak(results.map { it.time })
    val improved = results.groupBy { it.path }.values.any { r ->
        r.sortedBy { it.time }.zipWithNext().any { (a, b) -> b.score > a.score }
    }
    return listOfNotNull(
        "🎤 Debut".takeIf { results.isNotEmpty() },
        "🎵 10 canciones distintas".takeIf { songs >= 10 },
        "💿 50 canciones distintas".takeIf { songs >= 50 },
        "⭐ Más de 5000 puntos".takeIf { best >= 5000 },
        "🌟 Más de 8000 puntos".takeIf { best >= 8000 },
        "📈 Superación".takeIf { improved },
        "🔥 3 días seguidos".takeIf { streak >= 3 },
        "🏆 7 días seguidos".takeIf { streak >= 7 }
    )
}

/** Desde cuándo cuenta cada filtro: 0 siempre, 1 año, 2 mes, 3 semana (desde el lunes), 4 hoy. */
fun periodStart(period: Int, now: Long, zone: TimeZone = TimeZone.getDefault()): Long {
    if (period == 0) return 0
    val day = Calendar.getInstance(zone).apply {
        timeInMillis = now
        set(Calendar.HOUR_OF_DAY, 0)
        set(Calendar.MINUTE, 0)
        set(Calendar.SECOND, 0)
        set(Calendar.MILLISECOND, 0)
    }
    when (period) {
        1 -> day.set(Calendar.DAY_OF_YEAR, 1)
        2 -> day.set(Calendar.DAY_OF_MONTH, 1)
        3 -> day.add(Calendar.DAY_OF_MONTH, -((day.get(Calendar.DAY_OF_WEEK) + 5) % 7))
    }
    return day.timeInMillis
}

data class PlayerStats(
    val name: String, val total: Int, val count: Int, val songs: Int, val best: Int, val average: Int, val streak: Int
)

fun playerStats(results: List<Result>, zone: TimeZone = TimeZone.getDefault()): List<PlayerStats> =
    results.groupBy { it.player }.map { (name, r) ->
        val total = r.sumOf { it.score }
        PlayerStats(name, total, r.size, r.map { it.path }.distinct().size, r.maxOf { it.score }, total / r.size,
            dayStreak(r.map { it.time }, zone))
    }

/** La mejor puntuación de cada canción, de mayor a menor. */
fun bestPerSong(results: List<Result>): List<Result> =
    results.groupBy { it.path }.map { e -> e.value.maxByOrNull { it.score }!! }.sortedByDescending { it.score }

/** La mejor puntuación de cada jugador en una canción: la clasificación de esa canción. */
fun standings(results: List<Result>, path: String): List<Result> =
    results.filter { it.path == path }.groupBy { it.player }.map { e -> e.value.maxByOrNull { it.score }!! }
        .sortedByDescending { it.score }

/** Ordena por último uso; quien nunca ha cantado conserva su sitio, al final. */
fun byRecent(players: List<String>, lastUse: (String) -> Long) = players.sortedByDescending(lastUse)

/** Tono medio con el que canta un jugador: media de los tonos de las canciones que ha cantado, ponderada por la puntuación. Null si aún ha cantado poco. */
fun voiceCenter(results: List<Result>, songs: List<SongEntry>, player: String): Int? {
    val pitch = songs.filter { it.pitch >= 0 }.associate { it.path to it.pitch }
    val mine = bestPerSong(results.filter { it.player == player && !it.short }).filter { it.path in pitch && it.score > 0 }
    if (mine.size < 2) return null
    return Math.round(mine.sumOf { pitch.getValue(it.path).toDouble() * it.score } / mine.sumOf { it.score }).toInt()
}

/** Cómo le queda una canción a su voz: -1 grave, 0 a su medida, 1 aguda (a partir de 4 semitonos de diferencia). */
fun voiceFit(center: Int, pitch: Int): Int = when {
    pitch < 0 -> 0
    pitch - center >= 4 -> 1
    pitch - center <= -4 -> -1
    else -> 0
}
