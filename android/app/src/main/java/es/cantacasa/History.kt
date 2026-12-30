package es.cantacasa

import android.content.Context
import org.json.JSONObject
import java.io.File
import java.text.SimpleDateFormat
import java.util.Date
import java.util.Locale

data class Result(val time: Long, val player: String, val title: String, val path: String, val score: Int, val difficulty: Int, val short: Boolean = false) {
    override fun toString() = "${SimpleDateFormat("dd/MM/yyyy HH:mm", Locale("es")).format(Date(time))}  ·  $player  ·  " +
        "$score  ·  $title  (${listOf("Fácil", "Media", "Difícil")[difficulty]}${if (short) ", corta" else ""})"
}

/** Jugadores y puntuaciones, guardados en el aparato (una puntuación por línea). */
object History {
    private fun file(context: Context) = File(context.filesDir, "history.jsonl")

    /** Une las puntuaciones de la copia con las del aparato y devuelve el conjunto. */
    @Synchronized
    fun merge(context: Context, remote: List<String>): List<String> {
        val local = runCatching { file(context).readLines() }.getOrDefault(emptyList())
        val merged = mergeLines(local, remote)
        if (merged.size != local.size) file(context).writeText(merged.joinToString("") { it + "\n" })
        all(context).map { it.player }.distinct().forEach { addPlayer(context, it) }
        return merged
    }

    @Synchronized
    fun add(context: Context, results: List<Result>) = file(context).appendText(results.joinToString("") {
        JSONObject().put("time", it.time).put("player", it.player).put("title", it.title).put("path", it.path)
            .put("score", it.score).put("difficulty", it.difficulty).put("short", it.short).toString() + "\n"
    })

    fun all(context: Context): List<Result> = runCatching { file(context).readLines() }.getOrDefault(emptyList())
        .mapNotNull { line ->
            runCatching {
                val o = JSONObject(line)
                Result(o.getLong("time"), o.getString("player"), o.getString("title"), o.getString("path"),
                    o.getInt("score"), o.getInt("difficulty"), o.optBoolean("short"))
            }.getOrNull()
        }

    fun best(context: Context, path: String, short: Boolean) =
        all(context).filter { it.path == path && it.short == short }.maxByOrNull { it.score }

    fun players(context: Context): List<String> =
        context.prefs().getString("players", "")!!.split("\n").filter { it.isNotEmpty() }

    /** Los jugadores, primero el que ha usado un micro más recientemente. */
    fun recentPlayers(context: Context): List<String> {
        val sung = all(context).groupBy { it.player }.mapValues { e -> e.value.maxOf { it.time } }
        return byRecent(players(context)) { maxOf(sung[it] ?: 0L, context.prefs().getLong("used:$it", 0L)) }
    }

    /** Anota quién entra a cantar (en orden de micro), aunque no llegue a puntuar. */
    fun used(context: Context, names: List<String>) {
        val now = System.currentTimeMillis()
        val edit = context.prefs().edit()
        names.forEachIndexed { i, name -> edit.putLong("used:$name", now - i) }
        edit.apply()
    }

    fun addPlayer(context: Context, name: String) =
        context.prefs().edit().putString("players", (players(context) + name).distinct().joinToString("\n")).apply()
}
