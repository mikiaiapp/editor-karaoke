package es.cantacasa

import android.content.Context
import kotlin.concurrent.thread

private const val COPY = "_puntuaciones.jsonl"

fun mergeLines(local: List<String>, remote: List<String>) = (local + remote).filter { it.isNotBlank() }.distinct()

/** Copia de las puntuaciones en la carpeta de canciones; al reinstalar se recuperan de ahí. */
object ScoresBackup {
    private val lock = Any()

    fun sync(context: Context) = thread {
        synchronized(lock) {
            val status = runCatching {
                // Si la copia existe y no se puede leer, falla aquí y no se sobrescribe
                val remote = if (Nas.list(context, "").any { it.name == COPY }) String(Nas.read(context, COPY)).lines()
                else emptyList()
                val merged = History.merge(context, remote)
                if (merged.isNotEmpty() && merged.toSet() != remote.filter { it.isNotBlank() }.toSet())
                    Nas.write(context, COPY, merged.joinToString("") { it + "\n" }.toByteArray())
                "Copia de puntuaciones en el NAS: al día (${merged.size})"
            }.getOrElse { "Copia de puntuaciones en el NAS: no se pudo (¿el usuario puede escribir en la carpeta?)" }
            context.prefs().edit().putString("backup", status).apply()
        }
    }
}
