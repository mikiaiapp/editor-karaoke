package es.cantacasa

import android.content.Context

val SONG_LISTS = listOf(
    "Todas", "★ Favoritas", "Más cantadas", "Aún sin probar", "Navidad", "Infantiles", "Años 80", "Años 90", "Años 2000"
)

private val CHRISTMAS = Regex("navidad|christmas|villancico|xmas")
private val CHILDREN = Regex("infantil|disney|niños|children|kids")

fun Context.favorites(): Set<String> = prefs().getStringSet("favorites", emptySet())!!.toSet()

fun Context.toggleFavorite(path: String): Boolean {
    val now = favorites()
    val added = path !in now
    prefs().edit().putStringSet("favorites", if (added) now + path else now - path).apply()
    return added
}

/** Filtra por la lista elegida (índice de SONG_LISTS). */
fun songList(songs: List<SongEntry>, list: Int, favorites: Set<String>, times: Map<String, Int>): List<SongEntry> {
    fun tagged(words: Regex) = songs.filter { words.containsMatchIn("${it.genre} ${it.title} ${it.folder}".lowercase()) }
    fun decade(prefix: String) = songs.filter { it.year.startsWith(prefix) }
    return when (list) {
        1 -> songs.filter { it.path in favorites }
        2 -> songs.filter { it.path in times }.sortedByDescending { times[it.path] }
        3 -> songs.filter { it.path !in times }
        4 -> tagged(CHRISTMAS)
        5 -> tagged(CHILDREN)
        6 -> decade("198")
        7 -> decade("199")
        8 -> decade("200")
        else -> songs
    }
}
