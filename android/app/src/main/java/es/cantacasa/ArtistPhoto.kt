package es.cantacasa

import org.json.JSONObject
import java.net.HttpURLConnection
import java.net.URL
import java.net.URLEncoder

private val FEATURING = Regex("\\s+\\(?(feat|ft)\\b.*", RegexOption.IGNORE_CASE)

/** El nombre por el que se busca: sin los colaboradores. */
fun mainArtist(name: String) = name.replace(FEATURING, "").trim()

/** Foto del artista en el buscador público de Deezer, solo si el nombre coincide; si no, null. */
object ArtistPhoto {
    private fun get(url: String): ByteArray {
        val connection = URL(url).openConnection() as HttpURLConnection
        connection.connectTimeout = 5000
        connection.readTimeout = 8000
        try {
            return connection.inputStream.use { it.readBytes() }
        } finally {
            connection.disconnect()
        }
    }

    fun fetch(artist: String): ByteArray? {
        val name = mainArtist(artist)
        val answer = String(get("https://api.deezer.com/search/artist?limit=5&q=" + URLEncoder.encode(name, "UTF-8")))
        val data = JSONObject(answer).getJSONArray("data")
        val found = (0 until data.length()).map { data.getJSONObject(it) }
            .firstOrNull { artistKey(it.getString("name")) == artistKey(name) } ?: return null
        val picture = found.getString("picture_medium")
        // Sin foto propia Deezer da un muñeco genérico, con la ruta vacía
        return if ("/artist//" in picture) null else get(picture)
    }
}
