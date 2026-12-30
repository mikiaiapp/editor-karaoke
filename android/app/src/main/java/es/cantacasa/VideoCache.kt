package es.cantacasa

import android.content.Context
import java.io.File
import java.io.IOException

/** Copia local del vídeo, que se empieza a bajar mientras se eligen las opciones. */
object VideoCache {
    @Volatile private var wanted = ""

    fun get(context: Context, path: String): File {
        wanted = path
        return copy(context.applicationContext, path)
    }

    // Una sola descarga a la vez; la que deja de interesar se abandona
    @Synchronized
    private fun copy(context: Context, path: String): File {
        val local = File(context.cacheDir, "video-${path.hashCode()}." + path.substringAfterLast('.'))
        Nas.open(context, path).use { f ->
            val size = f.fileInformation.standardInformation.endOfFile
            if (local.length() == size) return local
            context.cacheDir.listFiles { c -> c.name.startsWith("video") }?.forEach { it.delete() }
            val part = File(context.cacheDir, "video.part")
            f.inputStream.use { input ->
                part.outputStream().use { out ->
                    val buffer = ByteArray(1 shl 20)
                    while (true) {
                        if (wanted != path) throw IOException("Descarga sustituida")
                        val n = input.read(buffer)
                        if (n < 0) break
                        out.write(buffer, 0, n)
                    }
                }
            }
            if (!part.renameTo(local)) throw IOException("No se puede guardar el vídeo")
        }
        return local
    }
}
