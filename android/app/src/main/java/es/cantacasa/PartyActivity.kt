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
        party = null
        song = null
        action("← Volver") { finish() }.requestFocus()
    }

    @Deprecated("Deprecated in Java")
    override fun onActivityResult(requestCode: Int, resultCode: Int, data: Intent?) {
        super.onActivityResult(requestCode, resultCode, data)
        // Si se sale a media canción el turno no cuenta
        val score = data?.getIntArrayExtra("scores")?.firstOrNull() ?: return
        if (requestCode != SING || resultCode != Activity.RESULT_OK) return
        party?.score(score)
        draw()
        turn()
    }
}
