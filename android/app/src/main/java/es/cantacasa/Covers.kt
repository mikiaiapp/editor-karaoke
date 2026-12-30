package es.cantacasa

import android.content.Context
import android.graphics.Bitmap
import android.graphics.BitmapFactory
import android.util.LruCache
import android.widget.ImageView
import java.io.File
import java.util.concurrent.LinkedBlockingDeque
import java.util.concurrent.ThreadPoolExecutor
import java.util.concurrent.TimeUnit

/** La imagen que mejor representa la canción entre los ficheros de su carpeta. */
fun pickCover(files: List<String>): String? {
    val images = files.filter { f -> listOf(".jpg", ".jpeg", ".png").any { f.endsWith(it, ignoreCase = true) } }
    return images.firstOrNull { it.contains("[CO]", true) || it.contains("cover", true) }
        ?: images.firstOrNull { !it.contains("[BG]", true) } ?: images.firstOrNull()
}

/** Carátulas bajo demanda, guardadas en el aparato para no pedirlas otra vez al NAS. */
object Covers {
    private val memory = object : LruCache<String, Bitmap>(24 shl 20) {
        override fun sizeOf(key: String, value: Bitmap) = value.byteCount
    }
    private val pool = ThreadPoolExecutor(3, 3, 0, TimeUnit.SECONDS, LinkedBlockingDeque())

    fun load(context: Context, folder: String, view: ImageView, artist: String? = null) {
        val key = if (artist == null) folder else "artist:" + artistKey(artist)
        view.tag = key
        val cached = memory.get(key)
        view.setImageBitmap(cached)
        if (cached != null) return
        pool.execute {
            // Si la tarjeta ya se ha reutilizado al desplazarse, no se pide la imagen
            if (view.tag != key) return@execute
            // Sin foto del artista se enseña la carátula de una de sus canciones
            val bitmap = artist?.let { runCatching { photo(context, it) }.getOrNull() }
                ?: runCatching { fetch(context, folder) }.getOrNull() ?: return@execute
            memory.put(key, bitmap)
            view.post { if (view.tag == key) view.setImageBitmap(bitmap) }
        }
    }

    private fun photo(context: Context, artist: String): Bitmap? {
        val local = File(context.filesDir, "artist-" + artistKey(artist).hashCode() + ".jpg")
        if (!local.exists()) local.writeBytes(ArtistPhoto.fetch(artist) ?: return null)
        return BitmapFactory.decodeFile(local.path)
    }

    private fun fetch(context: Context, folder: String): Bitmap? {
        val local = File(context.cacheDir, "cover-" + folder.hashCode() + ".jpg")
        if (local.exists()) return BitmapFactory.decodeFile(local.path)
        val name = pickCover(Nas.list(context, folder).filter { !it.isDir }.map { it.name }) ?: return null
        val bytes = Nas.read(context, join(folder, name))
        val size = BitmapFactory.Options().apply { inJustDecodeBounds = true }
        BitmapFactory.decodeByteArray(bytes, 0, bytes.size, size)
        val options = BitmapFactory.Options().apply { inSampleSize = maxOf(1, size.outWidth / 320) }
        val bitmap = BitmapFactory.decodeByteArray(bytes, 0, bytes.size, options) ?: return null
        local.outputStream().use { bitmap.compress(Bitmap.CompressFormat.JPEG, 85, it) }
        return bitmap
    }
}
