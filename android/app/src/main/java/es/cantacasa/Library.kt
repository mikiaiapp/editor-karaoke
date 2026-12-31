package es.cantacasa

import android.content.Context
import org.json.JSONArray
import org.json.JSONObject
import java.io.File
import java.text.Normalizer
import java.util.concurrent.Callable
import java.util.concurrent.ConcurrentLinkedQueue
import java.util.concurrent.Executors
import java.util.concurrent.atomic.AtomicInteger

data class SongEntry(
    val title: String, val artist: String, val genre: String, val language: String,
    val year: String, val duet: Boolean, val folder: String, val txt: String, val stamp: String = "", val added: Long = 0,
    /** Tono medio de la canción (para sugerir las que van con la voz de cada uno); -1 si aún no se ha medido. */
    val pitch: Int = -1
) {
    val path get() = join(folder, txt)
    override fun toString() = "$artist - $title" + (if (duet) "  [dueto]" else "")
}

fun join(folder: String, name: String) = if (folder.isEmpty()) name else "$folder/$name"

/** Canciones agrupadas por artista, sin distinguir mayúsculas ni tildes, en orden alfabético. */
fun byArtist(songs: List<SongEntry>): List<Pair<String, List<SongEntry>>> =
    songs.groupBy { artistKey(it.artist) }.toSortedMap(compareBy<String> { sortKey(it) }).values
        .map { group -> group.first().artist.trim() to group.sortedBy { sortKey(it.title) } }

/** Clave de orden alfabético: sin mayúsculas, con las letras acentuadas (y la ñ) como letras normales y sin signos al principio. */
fun sortKey(text: String) = artistKey(text).trimStart { !it.isLetterOrDigit() }

fun artistKey(name: String) =
    Normalizer.normalize(name.trim().lowercase(), Normalizer.Form.NFD).replace(Regex("\\p{Mn}+"), "")

/** Letra del abecedario por la que se clasifica un nombre; "#" para números y símbolos. */
fun initial(name: String): String {
    val first = name.firstOrNull { it.isLetterOrDigit() }?.uppercaseChar() ?: return "#"
    // La Ñ tiene letra propia; al resto se le quita la tilde
    if (first == 'Ñ') return "Ñ"
    val plain = Normalizer.normalize(first.toString(), Normalizer.Form.NFD).first()
    return if (plain in 'A'..'Z') plain.toString() else "#"
}

/** Admite "music\\Karaoke" como carpeta compartida: la primera parte es el recurso y el resto, subcarpeta. */
fun sharePath(share: String, folder: String): Pair<String, String> {
    val parts = "$share/$folder".split('/', '\\').filter { it.isNotBlank() }
    return parts.firstOrNull().orEmpty() to parts.drop(1).joinToString("\\")
}

/** Índice de canciones, guardado en el aparato para no recorrer el NAS en cada arranque. */
object Library {
    private fun cache(context: Context) = File(context.filesDir, "songs.json")

    fun load(context: Context): List<SongEntry> = runCatching {
        val a = JSONArray(cache(context).readText())
        List(a.length()) { i ->
            val o = a.getJSONObject(i)
            SongEntry(
                o.getString("title"), o.getString("artist"), o.getString("genre"), o.getString("language"),
                o.getString("year"), o.getBoolean("duet"), o.getString("folder"), o.getString("txt"), o.optString("stamp"), o.optLong("added"), o.optInt("pitch", -1)
            )
        }
    }.getOrDefault(emptyList())

    fun sync(context: Context, progress: (Int, Int) -> Unit): SyncResult {
        val result = syncSongs(load(context), { Nas.list(context, it) }, { Nas.read(context, it) }, progress) { Nas.read(context, "_novedades.json") }
        save(context, result.songs)
        return result
    }

    /** Quita del índice local las canciones que ya no están (tras moverlas a la papelera). */
    fun remove(context: Context, gone: (SongEntry) -> Boolean) = save(context, load(context).filterNot(gone))

    private fun save(context: Context, songs: List<SongEntry>) {
        val a = JSONArray()
        songs.forEach {
            a.put(
                JSONObject().put("title", it.title).put("artist", it.artist).put("genre", it.genre)
                    .put("language", it.language).put("year", it.year).put("duet", it.duet)
                    .put("folder", it.folder).put("txt", it.txt).put("stamp", it.stamp).put("added", it.added).put("pitch", it.pitch)
            )
        }
        cache(context).writeText(a.toString())
    }
}

class SyncResult(val songs: List<SongEntry>, val added: Int, val changed: Int, val removed: Int)

/** Solo lee los .txt nuevos o cuyo tamaño o fecha han cambiado desde la última sincronización. */
fun syncSongs(
    previous: List<SongEntry>,
    list: (String) -> List<Entry>,
    read: (String) -> ByteArray,
    progress: (Int, Int) -> Unit = { _, _ -> },
    sharedNews: () -> ByteArray? = { null }
): SyncResult {
    val known = previous.associateBy { it.path }
    val songs = ConcurrentLinkedQueue<SongEntry>()
    val added = AtomicInteger()
    val changed = AtomicInteger()
    val reads = AtomicInteger()

    fun visit(folder: String): List<String> {
        val entries = try {
            list(folder)
        } catch (e: Exception) {
            // La raíz debe fallar a la vista; si falla una subcarpeta se conserva lo que ya había
            if (folder.isEmpty()) throw e
            songs.addAll(previous.filter { it.folder == folder || it.folder.startsWith("$folder/") })
            return emptyList()
        }
        for (e in entries) {
            if (e.isDir || !e.name.endsWith(".txt", ignoreCase = true)) continue
            val path = join(folder, e.name)
            val old = known[path]
            // Los índices de versiones anteriores no guardaban la marca: se dan por buenos
            if (old != null && old.pitch >= 0 && (old.stamp.isEmpty() || old.stamp == e.stamp)) {
                songs.add(old.copy(stamp = e.stamp))
                continue
            }
            val bytes = runCatching { read(path) }.getOrNull()
            if (bytes == null) {
                old?.let { songs.add(it) }
                continue
            }
            val song = Song.parse(Song.decode(bytes)) ?: continue
            val h = song.headers
            songs.add(
                SongEntry(
                    song.title, song.artist, h["GENRE"].orEmpty(), h["LANGUAGE"].orEmpty(),
                    h["YEAR"].orEmpty(), song.isDuet, folder, e.name, e.stamp,
                    // En la primera lectura no hay novedades: todo estaba ya
                    old?.added ?: if (previous.isEmpty()) 0 else System.currentTimeMillis(),
                    song.averagePitch()
                )
            )
            if (old == null) added.incrementAndGet() else changed.incrementAndGet()
            reads.incrementAndGet()
        }
        // Las carpetas que empiezan por punto (la papelera de la web UltraStar Miki) no son canciones
        return entries.filter { it.isDir && !it.name.startsWith(".") }.map { join(folder, it.name) }
    }

    val pool = Executors.newFixedThreadPool(6)
    try {
        var level = visit("")
        while (level.isNotEmpty()) {
            level = level.chunked(24).flatMap { group ->
                val found = pool.invokeAll(group.map { f -> Callable { visit(f) } }).flatMap { it.get() }
                progress(songs.size, reads.get())
                found
            }
        }
    } finally {
        pool.shutdown()
    }
    // Las fechas de alta se comparten con la web UltraStar Miki (_novedades.json en la carpeta de canciones): así «Novedades» es igual en las dos
    val shared = runCatching {
        val o = JSONObject(String(sharedNews() ?: return@runCatching emptyMap<String, Long>(), Charsets.UTF_8)).getJSONObject("canciones")
        o.keys().asSequence().associateWith { o.getLong(it) }
    }.getOrDefault(emptyMap())
    val sorted = songs.map { s -> shared[s.path]?.let { s.copy(added = it) } ?: s }
        .sortedWith(compareBy<SongEntry> { sortKey(it.toString()) })
    val paths = sorted.mapTo(HashSet()) { it.path }
    return SyncResult(sorted, added.get(), changed.get(), previous.count { it.path !in paths })
}
