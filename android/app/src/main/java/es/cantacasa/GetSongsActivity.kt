package es.cantacasa

import android.graphics.Bitmap
import android.graphics.Color
import android.net.Uri
import android.os.Bundle
import android.text.Editable
import android.text.TextWatcher
import android.view.Gravity
import android.widget.Button
import android.widget.EditText
import android.widget.ImageView
import android.widget.LinearLayout
import android.widget.TextView
import com.google.zxing.BarcodeFormat
import com.google.zxing.qrcode.QRCodeWriter
import kotlin.concurrent.thread

private class Source(val name: String, val site: String, val url: String, val note: String)

private val SOURCES = listOf(
    Source("UltraStar España", "ultrastar-es.org", "https://ultrastar-es.org/en/canciones", "Mucho en español, con audio y vídeo."),
    Source("USDB", "usdb.animux.de", "https://usdb.animux.de", "El catálogo más grande. Pide registro y solo da letra y notas."),
    Source("USDB.eu", "usdb.eu", "https://usdb.eu", "Otra base de datos de canciones."),
    Source("Canciones libres", "github.com/UltraStar-Deluxe/songs", "https://github.com/UltraStar-Deluxe/songs", "De licencia libre; pocas, y casi ninguna en español.")
)

/** QR para abrir en el móvil un repositorio de canciones o buscar en él. */
class GetSongsActivity : KeyboardActivity() {
    private lateinit var search: EditText
    private lateinit var qr: ImageView
    private lateinit var info: TextView
    private var source = SOURCES.first()

    override fun onCreate(state: Bundle?) {
        super.onCreate(state)
        fun text(value: String, points: Float, color: Int = Color.WHITE) = TextView(this).apply {
            text = value
            textSize = points
            setTextColor(color)
            gravity = Gravity.CENTER
            setPadding(0, dp(4), 0, dp(4))
        }
        search = EditText(this).apply {
            hint = "🔍 Artista o título que buscas (vacío: ver el catálogo)"
            isSingleLine = true
            background = rounded(0x33FFFFFF)
            setPadding(dp(14), dp(8), dp(14), dp(8))
        }
        qr = ImageView(this)
        info = text("", 14f)
        val tabs = LinearLayout(this).apply { gravity = Gravity.CENTER }
        val buttons = mutableListOf<Button>()
        SOURCES.forEach { value ->
            val tab = button(value.name) {}
            tab.setOnClickListener {
                source = value
                buttons.forEach { it.setTextColor(if (it === tab) YELLOW else Color.WHITE) }
                update()
            }
            buttons.add(tab)
            tabs.addView(tab, LinearLayout.LayoutParams(-2, -2).apply { marginStart = dp(8) })
        }
        buttons.first().setTextColor(YELLOW)
        search.addTextChangedListener(object : TextWatcher {
            override fun afterTextChanged(s: Editable?) = update()
            override fun beforeTextChanged(s: CharSequence?, a: Int, b: Int, c: Int) {}
            override fun onTextChanged(s: CharSequence?, a: Int, b: Int, c: Int) {}
        })
        setContentView(LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            gravity = Gravity.CENTER_HORIZONTAL
            background = gradientBackground()
            setPadding(dp(32), dp(12), dp(32), dp(12))
            addView(text("Conseguir canciones", 22f, YELLOW))
            addView(search, LinearLayout.LayoutParams(-1, -2))
            addView(tabs, LinearLayout.LayoutParams(-1, -2).apply { topMargin = dp(8) })
            addView(qr, LinearLayout.LayoutParams(dp(180), dp(180)).apply { topMargin = dp(10) })
            addView(info)
            addView(text("Copia la canción descomprimida en la carpeta de canciones. Saldrá en «Novedades».", 14f))
            val pending = text("", 13f, 0xFFFFAB91.toInt())
            addView(pending)
            // Canciones nuevas en las que el NAS ha visto algún fallo
            thread {
                val problems = runCatching { String(Nas.read(context, "_revision.log")).trim() }.getOrDefault("")
                runOnUiThread {
                    if (problems.isNotEmpty()) pending.text = "Canciones con fallos:\n" + problems.lines().take(4).joinToString("\n")
                }
            }
            addView(button("← Volver") { finish() }, LinearLayout.LayoutParams(-2, -2))
        })
        buttons.first().requestFocus()
        update()
    }

    private fun update() {
        val words = search.text.toString().trim()
        // Con texto se busca dentro del sitio elegido; sin él se abre su catálogo
        val link = if (words.isEmpty()) source.url
        else "https://www.google.com/search?q=" + Uri.encode("$words site:${source.site}")
        val size = 400
        val bits = QRCodeWriter().encode(link, BarcodeFormat.QR_CODE, size, size)
        val pixels = IntArray(size * size) { if (bits.get(it % size, it / size)) Color.BLACK else Color.WHITE }
        qr.setImageBitmap(Bitmap.createBitmap(pixels, size, size, Bitmap.Config.RGB_565))
        info.text = source.note + "\nEscanea el código con el móvil" +
            if (words.isEmpty()) " para ver el catálogo." else " para buscar «$words»."
    }
}
