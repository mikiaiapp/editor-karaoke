package es.cantacasa

import android.app.Activity
import android.app.AlertDialog
import android.content.Intent
import android.graphics.Color
import android.os.Bundle
import android.view.Gravity
import android.widget.CheckBox
import android.widget.EditText
import android.widget.FrameLayout
import android.widget.LinearLayout
import android.widget.ScrollView
import android.widget.TextView
import android.widget.Toast

private const val SING = 1

/** Modo fiesta: se apuntan los jugadores y la app reparte turnos y canciones. */
class PartyActivity : KeyboardActivity() {
    // Fuera de la pantalla para que la fiesta siga si se sale y se vuelve a entrar
    private companion object {
        var party: Party? = null
        var song: SongEntry? = null
        var short = true
        var own = false
        var lyrics = 0
    }

    private lateinit var root: LinearLayout
    private val joined = LinkedHashSet<String>()
    private var songs = emptyList<SongEntry>()

    override fun onCreate(state: Bundle?) {
        super.onCreate(state)
        songs = Library.load(this)
        root = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            gravity = Gravity.CENTER_HORIZONTAL
            setPadding(dp(32), dp(16), dp(32), dp(16))
        }
        val scroll = ScrollView(this).apply {
            isFillViewport = true
            addView(root)
        }
        setContentView(FrameLayout(this).apply {
            background = gradientBackground()
            addView(NotesView(context))
            addView(scroll)
        })
        if (party == null) signUp() else turn()
    }

    private fun text(value: String, size: Float, color: Int = Color.WHITE) {
        root.addView(TextView(this).apply {
            text = value
            textSize = size
            setTextColor(color)
            gravity = Gravity.CENTER
            setPadding(0, dp(4), 0, dp(4))
        })
    }

    private fun action(label: String, run: () -> Unit) = button(label, run).also {
        root.addView(it, LinearLayout.LayoutParams(dp(320), -2).apply { topMargin = dp(8) })
    }

    private fun check(label: String, value: Boolean, changed: (Boolean) -> Unit) = root.addView(CheckBox(this).apply {
        text = label
        isChecked = value
        setOnCheckedChangeListener { _, checked -> changed(checked) }
    }, LinearLayout.LayoutParams(-2, -2))

    private fun signUp() {
        root.removeAllViews()
        text("🎉 Modo fiesta", 26f, YELLOW)
        text("Marcad quién juega esta noche (mínimo dos)", 16f)
        History.players(this).forEach { name ->
            check(name, name in joined) { if (it) joined.add(name) else joined.remove(name) }
        }
        action("+ Nuevo jugador") { newPlayer() }
        check("Canciones en versión corta", short) { short = it }
        check("Sin el cantante original (nuestras voces)", own) { own = it }
        lateinit var mode: android.widget.Button
        mode = action(LYRIC_MODES[lyrics]) {
            lyrics = (lyrics + 1) % LYRIC_MODES.size
            mode.text = LYRIC_MODES[lyrics]
        }
        action("▶ Empezar la fiesta") {
            if (joined.size < 2 || songs.isEmpty())
                Toast.makeText(this, "Hacen falta dos jugadores y canciones", Toast.LENGTH_LONG).show()
            else {
                party = Party(joined.shuffled())
                draw()
                turn()
            }
        }.requestFocus()
        action("← Volver") { finish() }
    }

    private fun newPlayer() {
        val input = EditText(this).apply { isSingleLine = true }
        AlertDialog.Builder(this)
            .setTitle("Nombre del jugador")
            .setView(input)
            .setPositiveButton("Guardar") { _, _ ->
                val name = input.text.toString().trim()
                if (name.isNotEmpty()) {
                    History.addPlayer(this, name)
                    joined.add(name)
                    signUp()
                }
            }.showWithKeys()
    }

    private fun draw() {
        song = party?.pick(songs) { it.path }
    }

    private fun turn() {
        val game = party ?: return signUp()
        val next = song ?: return signUp()
        root.removeAllViews()
        text("Ronda ${game.round}", 16f)
        text("Le toca a ${avatar(game.player)} ${game.player}  (micro A)", 28f, playerColor(game.player))
        text("${next.artist} - ${next.title}", 22f)
        action("▶ Cantar") {
            startActivityForResult(
                Intent(this, GameActivity::class.java).putExtra("path", next.path).putExtra("folder", next.folder)
                    .putExtra("title", "${next.artist} - ${next.title}").putExtra("names", arrayOf(game.player))
                    .putExtra("short", short).putExtra("own", own).putExtra("lyrics", lyrics).putExtra("party", true), SING
            )
        }.requestFocus()
        action("🎲 Otra canción") { draw(); turn() }
        action("⏭ Saltar turno") { game.skip(); draw(); turn() }
        text("Clasificación", 20f, YELLOW)
        standings(game)
        action("🏁 Terminar la fiesta") { end(game) }
        action("← Volver") { finish() }
    }

    private fun standings(game: Party) = game.ranking().forEachIndexed { i, (name, points, sung) ->
        text("${i + 1}. ${avatar(name)} $name — $points puntos ($sung canciones)", 16f, playerColor(name))
    }

    private fun end(game: Party) {
        val ranking = game.ranking()
        root.removeAllViews()
        val winners = ranking.filter { it.second == ranking.first().second }.joinToString(" y ") { it.first }
        text("🏆 ${if (ranking.first().second > 0) "Gana $winners" else "Fin de la fiesta"}", 30f, YELLOW)
        standings(game)
        // Podio con las tres primeras posiciones y la canción más aplaudida de la noche
        game.best?.let { text("👏 Canción más aplaudida: ${it.song} — ${it.player}, ${it.points} puntos", 16f, YELLOW) }
        val picture = nightPicture(ranking, game.best)
        action("📸 Guardar la foto-recuerdo en la carpeta de canciones") {
            kotlin.concurrent.thread {
                val result = runCatching {
                    val bytes = java.io.ByteArrayOutputStream().also { picture.compress(android.graphics.Bitmap.CompressFormat.PNG, 100, it) }.toByteArray()
                    Nas.write(this, "_fiesta_${java.text.SimpleDateFormat("yyyyMMdd-HHmm", java.util.Locale.US).format(java.util.Date())}.png", bytes)
                }
                runOnUiThread {
                    Toast.makeText(
                        this,
                        if (result.isSuccess) "Guardada como _fiesta_….png en la carpeta de canciones: se ve desde el PC para compartirla"
                        else "No se pudo guardar (¿el usuario del NAS tiene permiso de escritura?)",
                        Toast.LENGTH_LONG
                    ).show()
                }
            }
        }
        party = null
        song = null
        action("← Volver") { finish() }.requestFocus()
    }

    /** Imagen cuadrada con el podio, la clasificación y la canción más aplaudida, para guardar y compartir. */
    private fun nightPicture(ranking: List<Triple<String, Int, Int>>, best: Party.Performance?): android.graphics.Bitmap {
        val size = 1080
        val bitmap = android.graphics.Bitmap.createBitmap(size, size, android.graphics.Bitmap.Config.ARGB_8888)
        val c = android.graphics.Canvas(bitmap)
        val p = android.graphics.Paint(android.graphics.Paint.ANTI_ALIAS_FLAG)
        p.shader = android.graphics.LinearGradient(0f, 0f, 0f, size.toFloat(), 0xFF4A148C.toInt(), 0xFF12002B.toInt(), android.graphics.Shader.TileMode.CLAMP)
        c.drawRect(0f, 0f, size.toFloat(), size.toFloat(), p)
        p.shader = null
        p.textAlign = android.graphics.Paint.Align.CENTER
        p.typeface = android.graphics.Typeface.DEFAULT_BOLD
        fun write(t: String, y: Float, px: Float, color: Int) { p.textSize = px; p.color = color; c.drawText(t, size / 2f, y, p) }
        write("🎉 UltraStar Miki · Fiesta", 100f, 56f, YELLOW)
        write(java.text.SimpleDateFormat("d 'de' MMMM 'de' yyyy", java.util.Locale("es")).format(java.util.Date()), 150f, 32f, Color.WHITE)
        // Podio: 2.º, 1.º, 3.º
        val order = listOf(1, 0, 2).filter { it < ranking.size }
        val heights = mapOf(0 to 360f, 1 to 270f, 2 to 200f)
        val medals = listOf("🥇", "🥈", "🥉")
        val baseY = 720f
        for ((slot, i) in order.withIndex()) {
            val x = 190f + (if (order.size == 1) 350f else slot * 350f)
            val h = heights.getValue(i)
            p.color = playerColor(ranking[i].first)
            c.drawRoundRect(x, baseY - h, x + 300f, baseY, 24f, 24f, p)
            p.textSize = 80f; p.color = Color.WHITE
            c.drawText(medals[i], x + 150f, baseY - h - 90f + 60f, p)
            p.textSize = 40f; c.drawText(ranking[i].first.take(14), x + 150f, baseY - h - 100f, p)
            p.textSize = 48f; p.color = 0xFF12002B.toInt()
            c.drawText("${ranking[i].second}", x + 150f, baseY - h / 2, p)
        }
        // Resto de la clasificación
        ranking.drop(3).take(4).forEachIndexed { k, r -> write("${k + 4}. ${r.first} — ${r.second} puntos", 790f + k * 44f, 34f, Color.WHITE) }
        best?.let { write("👏 Más aplaudida: ${it.song.take(40)} (${it.player}, ${it.points})", 1010f, 32f, YELLOW) }
        return bitmap
    }

    @Deprecated("Deprecated in Java")
    override fun onActivityResult(requestCode: Int, resultCode: Int, data: Intent?) {
        super.onActivityResult(requestCode, resultCode, data)
        // Si se sale a media canción el turno no cuenta
        val score = data?.getIntArrayExtra("scores")?.firstOrNull() ?: return
        if (requestCode != SING || resultCode != Activity.RESULT_OK) return
        party?.score(score, song?.let { "${it.artist} - ${it.title}" }.orEmpty())
        draw()
        turn()
    }
}
