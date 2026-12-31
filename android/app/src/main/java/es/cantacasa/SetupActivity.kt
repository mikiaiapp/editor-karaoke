package es.cantacasa

import android.app.AlertDialog
import android.content.Intent
import android.graphics.Color
import android.os.Bundle
import android.view.Gravity
import android.widget.Button
import android.widget.EditText
import android.widget.FrameLayout
import android.widget.HorizontalScrollView
import android.widget.ImageView
import android.widget.LinearLayout
import android.widget.ScrollView
import android.widget.TextView
import android.widget.Toast

/** Todo lo que se elige antes de cantar, en una pantalla y recordando lo último. */
class SetupActivity : KeyboardActivity() {
    private lateinit var song: SongEntry
    private lateinit var options: LinearLayout
    private var count = 1
    private var short = false
    private var own = false
    private var lyrics = 0
    private var duet = false
    private var swap = false
    /** Dúo con un solo micro: cantar las dos voces. */
    private var both = false
    private var parts = listOf("Voz 1", "Voz 2")
    private val names = arrayOf("", "")
    /** Adónde debe saltar el foco tras la elección que se está haciendo. */
    private var next: String? = null
    private val preview by lazy { Preview.of(this) }

    override fun onCreate(state: Bundle?) {
        super.onCreate(state)
        val path = intent.getStringExtra("path")
        song = Library.load(this).firstOrNull { it.path == path } ?: return finish()
        val p = prefs()
        count = p.getInt("last.count", 1)
        short = p.getBoolean("last.short", false)
        own = p.getBoolean("last.own", false)
        lyrics = p.getInt("last.lyrics", 0)
        names[0] = p.getString("last.a", "")!!
        names[1] = p.getString("last.b", "")!!
        val known = History.recentPlayers(this)
        if (names[0] !in known) names[0] = known.firstOrNull().orEmpty()
        if (names[1] !in known || names[1] == names[0]) names[1] = known.firstOrNull { it != names[0] }.orEmpty()

        val card = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            gravity = Gravity.CENTER
            background = rounded(0x33FFFFFF)
            setPadding(dp(16), dp(16), dp(16), dp(16))
        }
        val cover = CoverView(this).apply {
            duet = song.duet
            scaleType = ImageView.ScaleType.CENTER_CROP
            background = rounded(0xFF6A1B9A.toInt())
        }
        card.addView(cover, LinearLayout.LayoutParams(dp(220), dp(220)))
        Covers.load(applicationContext, song.folder, cover)
        card.addView(text(song.title, 22f, Color.WHITE))
        card.addView(text(song.artist, 16f, 0xFFCE93D8.toInt()))
        card.addView(text(listOf(song.year, song.genre, if (song.duet) "dueto" else "").filter { it.isNotEmpty() }.joinToString(" · "), 13f, Color.LTGRAY))
        // ¿Cómo le queda la canción a la voz del primer jugador? (según lo que ya ha cantado)
        voiceCenter(History.all(this), Library.load(this), names[0])?.let { c ->
            when (voiceFit(c, song.pitch)) {
                1 -> card.addView(text("⚠️ Aguda para ${names[0]}", 14f, 0xFFFFB74D.toInt()))
                -1 -> card.addView(text("⚠️ Grave para ${names[0]}", 14f, 0xFFFFB74D.toInt()))
                else -> if (song.pitch >= 0) card.addView(text("🎯 A la medida de ${names[0]}", 14f, 0xFF81C784.toInt()))
            }
        }
        for ((isShort, label) in listOf(false to "🏆 Récord", true to "🏆 Récord corta")) {
            History.best(this, song.path, isShort)?.let { card.addView(text("$label: ${it.score} (${it.player})", 14f, YELLOW)) }
        }

        options = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            gravity = Gravity.CENTER_VERTICAL
            clipChildren = false
            setPadding(dp(28), dp(8), dp(28), dp(8))
        }
        val content = LinearLayout(this).apply {
            setPadding(dp(24), dp(20), dp(24), dp(20))
            clipChildren = false
            addView(card, LinearLayout.LayoutParams(dp(270), -1))
            addView(ScrollView(context).apply { isFillViewport = true; addView(options) }, LinearLayout.LayoutParams(0, -1, 1f).apply { marginStart = dp(24) })
        }
        // La carátula, muy tenue, llena el fondo
        val backdrop = ImageView(this).apply {
            scaleType = ImageView.ScaleType.CENTER_CROP
            alpha = 0.18f
        }
        Covers.load(applicationContext, song.folder, backdrop)
        setContentView(FrameLayout(this).apply {
            background = gradientBackground()
            addView(backdrop)
            addView(NotesView(context))
            addView(content)
        })
        // Entrada: la ficha aparece creciendo y las opciones se deslizan desde la derecha
        card.alpha = 0f
        card.scaleX = 0.85f
        card.scaleY = 0.85f
        card.animate().alpha(1f).scaleX(1f).scaleY(1f).setDuration(350).start()
        options.alpha = 0f
        options.translationX = dp(80).toFloat()
        options.animate().alpha(1f).translationX(0f).setDuration(350).start()
        // El vídeo se va bajando mientras se elige, para que al cantar no haya que esperar
        val context = applicationContext
        kotlin.concurrent.thread {
            runCatching {
                val parsed = Song.parse(Song.decode(Nas.read(context, song.path)))!!
                if (parsed.isDuet) runOnUiThread {
                    parts = listOf(parsed.singer(0), parsed.singer(1))
                    // Se repinta con los nombres sin mover el foco
                    if (!isDestroyed) draw(options.findFocus()?.tag as? String ?: "")
                }
                val name = Nas.list(context, song.folder).first { it.name.equals(parsed.headers["VIDEO"], ignoreCase = true) }.name
                VideoCache.get(context, join(song.folder, name))
            }
        }
        draw("mic0" + History.recentPlayers(this).indexOf(names[0]).coerceAtLeast(0))
    }

    // El estribillo sigue sonando mientras se elige
    override fun onResume() {
        super.onResume()
        if (prefs().getBoolean("preview", true)) preview.schedule(song, 0)
    }

    override fun onPause() {
        preview.stop()
        super.onPause()
    }

    private fun text(value: String, size: Float, color: Int) = TextView(this).apply {
        text = value
        textSize = size
        setTextColor(color)
        gravity = Gravity.CENTER
        setPadding(0, dp(4), 0, 0)
    }

    /** Una fila con título y botones; el elegido queda resaltado. */
    private fun row(
        title: String, key: String, labels: List<String>, selected: Int, focus: String,
        colors: List<Int> = emptyList(), hold: ((Int) -> Unit)? = null, pick: (Int) -> Unit
    ) {
        val line = LinearLayout(this).apply { gravity = Gravity.CENTER_VERTICAL }
        val buttons = LinearLayout(this).apply {
            setPadding(dp(10), dp(6), dp(10), dp(6))
        }
        labels.forEachIndexed { i, label ->
            val choice: Button = button(label) {
                next = null
                pick(i)
                draw(next ?: "$key$i")
            }
            choice.tag = "$key$i"
            choice.isSelected = i == selected
            choice.setTextColor(colors.getOrElse(i) { if (i == selected) YELLOW else Color.WHITE })
            if (hold != null) choice.setOnLongClickListener {
                hold(i)
                true
            }
            buttons.addView(choice, LinearLayout.LayoutParams(-2, -2).apply { marginEnd = dp(8) })
            if (focus == "$key$i") choice.post { choice.requestFocus() }
        }
        line.addView(TextView(this).apply {
            text = title
            textSize = 16f
            setTextColor(0xFFCE93D8.toInt())
        }, LinearLayout.LayoutParams(dp(110), -2))
        line.addView(HorizontalScrollView(this).apply { addView(buttons) }, LinearLayout.LayoutParams(0, -2, 1f))
        options.addView(line, LinearLayout.LayoutParams(-1, -2).apply { bottomMargin = dp(8) })
    }

    private fun draw(focus: String) {
        options.removeAllViews()
        val players = History.recentPlayers(this)
        row("Cantantes", "count", listOf("🎤 1", "🎤🎤 2"), count - 1, focus) { count = it + 1 }
        repeat(count) { mic ->
            row("Micro ${"AB"[mic]}", "mic$mic", players.map { "${avatar(it)} $it" } + "+ Nuevo", players.indexOf(names[mic]), focus,
                players.map { playerColor(it) },
                { i -> if (i < players.size) editProfile(players[i]) { draw("mic$mic$i") } }) {
                if (it < players.size) {
                    names[mic] = players[it]
                    remember()
                    next = after(mic)
                } else newPlayer(mic)
            }
        }
        val turn = if (swap) 1 else 0
        if (song.duet) {
            val choices = if (count == 1) parts + "Las dos voces" else listOf(0, 1).map { "${names[0]}: ${parts[it]}  ·  ${names[1]}: ${parts[1 - it]}" } + "Los dos cantan las dos voces"
            row(if (count == 1) "Parte" else "Reparto", "swap", choices, if (both) 2 else turn, focus) { swap = it == 1; both = it == 2 }
        }
        options.addView(text("Mantén OK sobre un nombre para cambiar su avatar y color", 12f, Color.LTGRAY))
        row("Canción", "short", listOf("Completa", "Corta"), if (short) 1 else 0, focus) { short = it == 1 }
        row("Se oye", "own", listOf("Voz original", "Nuestras voces"), if (own) 1 else 0, focus) { own = it == 1 }
        row("Letra", "lyrics", listOf("Completa", "Con huecos", "Sin letra"), lyrics, focus) { lyrics = it }
        if (count == 2 && !song.duet) row("Dueto", "duet", listOf("Cantar a la vez", "Frases alternas"), if (duet) 1 else 0, focus) { duet = it == 1 }
        if (count == 2 && !song.duet && duet) row("Empieza", "swap", listOf(names[0], names[1]), turn, focus) { swap = it == 1 }
        val favorite = button(if (song.path in favorites()) "★ Favorita" else "☆ Marcar favorita") {
            toggleFavorite(song.path)
            draw("favorite")
        }
        val sing = button("▶  ¡A cantar!") { sing() }.apply {
            textSize = 24f
            setPadding(dp(40), dp(14), dp(40), dp(14))
        }
        options.addView(LinearLayout(this).apply {
            gravity = Gravity.CENTER_VERTICAL
            addView(sing)
            addView(favorite, LinearLayout.LayoutParams(-2, -2).apply { marginStart = dp(16) })
            addView(button("← Volver") { finish() }, LinearLayout.LayoutParams(-2, -2).apply { marginStart = dp(8) })
        }, LinearLayout.LayoutParams(-1, -2).apply { topMargin = dp(8) })
        sing.tag = "sing"
        favorite.tag = "favorite"
        if (focus == "sing") sing.post { sing.requestFocus() }
        if (focus == "favorite") favorite.post { favorite.requestFocus() }
    }

    // Del micro A se pasa al B si lo hay; del último, al botón de cantar
    private fun after(mic: Int) =
        if (mic + 1 < count) "mic${mic + 1}${History.recentPlayers(this).indexOf(names[mic + 1]).coerceAtLeast(0)}" else if (song.duet) "swap${if (both) 2 else if (swap) 1 else 0}" else "sing"

    // Se guarda al elegir, aunque luego no se cante
    private fun remember() = prefs().edit().putString("last.a", names[0]).putString("last.b", names[1]).apply()

    private fun newPlayer(mic: Int) {
        val input = EditText(this).apply { isSingleLine = true }
        AlertDialog.Builder(this)
            .setTitle("Nombre del jugador")
            .setView(input)
            .setPositiveButton("Guardar") { _, _ ->
                val name = input.text.toString().trim()
                if (name.isNotEmpty()) {
                    History.addPlayer(this, name)
                    names[mic] = name
                    remember()
                    draw(after(mic))
                }
            }.showWithKeys()
    }

    private fun sing() {
        val players = History.players(this)
        val chosen = names.take(count)
        if (chosen.any { it !in players } || chosen.distinct().size != count) {
            Toast.makeText(this, "Elige quién canta con cada micro", Toast.LENGTH_LONG).show()
            return
        }
        prefs().edit().putInt("last.count", count).putBoolean("last.short", short).putBoolean("last.own", own)
            .putInt("last.lyrics", lyrics).putString("last.a", names[0]).putString("last.b", names[1]).apply()
        History.used(this, chosen)
        startActivity(
            Intent(this, GameActivity::class.java).putExtra("path", song.path).putExtra("folder", song.folder)
                .putExtra("title", "${song.artist} - ${song.title}").putExtra("names", chosen.toTypedArray())
                .putExtra("short", short).putExtra("own", own).putExtra("lyrics", lyrics).putExtra("duet", duet).putExtra("swap", swap).putExtra("both", both && song.duet)
        )
        finish()
    }
}
