package es.cantacasa

import android.graphics.Typeface
import android.graphics.drawable.StateListDrawable
import android.os.Bundle
import android.view.Gravity
import android.view.View
import android.view.ViewGroup
import android.widget.ImageView
import android.widget.LinearLayout
import android.widget.ScrollView
import android.widget.TextView
import java.text.SimpleDateFormat
import java.util.Date
import java.util.Locale

private val PERIODS = listOf("Siempre", "Este año", "Este mes", "Esta semana", "Hoy")
private val METRICS = listOf<Pair<String, (PlayerStats) -> Int>>(
    "Media" to { it.average }, "Mejor marca" to { it.best }, "Puntos totales" to { it.total },
    "Canciones" to { it.songs }
)
private val DIFFICULTIES = listOf("Fácil", "Media", "Difícil")

/** Panel de puntuaciones: comparativa general, ficha de cada cantante y clasificación de cada canción. */
class HistoryActivity : KeyboardActivity() {
    private class Screen(val player: String? = null, val song: String? = null) {
        /** Dónde estaba la selección, para volver al mismo sitio. */
        var focus: String? = null
    }

    private var all = listOf<Result>()
    private val screens = mutableListOf(Screen())
    private var period = 0
    private var metric = 0
    private lateinit var content: LinearLayout

    override fun onCreate(state: Bundle?) {
        super.onCreate(state)
        all = History.all(this).sortedByDescending { it.time }
        render()
    }

    @Deprecated("Deprecated in Java")
    @Suppress("DEPRECATION")
    override fun onBackPressed() {
        if (screens.size == 1) return super.onBackPressed()
        screens.removeAt(screens.lastIndex)
        render()
    }

    private fun open(screen: Screen) {
        screens.add(screen)
        render()
    }

    private fun shown(): List<Result> {
        val since = periodStart(period, System.currentTimeMillis())
        return all.filter { it.time >= since }
    }

    private fun render() {
        val screen = screens.last()
        content = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(dp(32), dp(16), dp(32), dp(32))
        }
        val top = row()
        top.addView(tagged(button("← Volver") { onBackPressed() }, "back"), wrap(16))
        PERIODS.forEachIndexed { i, name -> top.addView(choice(name, period == i, "period$i") { period = i }, wrap(8)) }
        content.addView(top)
        val results = shown()
        when {
            results.isEmpty() -> content.addView(text("Todavía no hay puntuaciones en este periodo", 20f))
            screen.song != null -> songScreen(results, screen.song)
            screen.player != null -> playerScreen(results, screen.player)
            else -> generalScreen(results)
        }
        setContentView(ScrollView(this).apply {
            background = gradientBackground()
            isFillViewport = true
            addView(content)
        })
        val target = screen.focus?.let { content.findViewWithTag<View>(it) } ?: content.findViewWithTag("back")
        target.post { target.requestFocus() }
    }

    private fun generalScreen(results: List<Result>) {
        heading("🏆 Comparativa")
        val metrics = row()
        METRICS.forEachIndexed { i, m -> metrics.addView(choice(m.first, metric == i, "metric$i") { metric = i }, wrap(8)) }
        content.addView(metrics)
        val value = METRICS[metric].second
        val players = playerStats(results).sortedByDescending(value)
        val top = maxOf(1, value(players.first()))
        players.forEachIndexed { i, p ->
            val medal = listOf("🥇", "🥈", "🥉").getOrElse(i) { "${i + 1}." }
            content.addView(barRow("p:${p.name}", "$medal  ${avatar(p.name)} ${p.name}", value(p).toFloat() / top,
                playerColor(p.name), value(p).toString()) { open(Screen(player = p.name)) })
        }
        heading("🎵 Últimas canciones cantadas")
        cards(results.distinctBy { it.path }.take(20).map { last ->
            val leader = standings(results, last.path).first()
            leader to "👑 ${avatar(leader.player)} ${leader.player} · ${leader.score}"
        })
    }

    private fun playerScreen(results: List<Result>, name: String) {
        val mine = results.filter { it.player == name }
        heading("${avatar(name)}  $name")
        val stats = playerStats(mine).firstOrNull() ?: run {
            content.addView(text("Sin puntuaciones en este periodo", 18f))
            return
        }
        val color = playerColor(name)
        val tiles = row()
        listOf(
            "Puntos" to stats.total, "Mejor" to stats.best, "Media" to stats.average, "Partidas" to stats.count,
            "Canciones" to stats.songs, "Racha (días)" to stats.streak
        ).forEach { (label, number) -> tiles.addView(tile(label, number.toString(), color), share()) }
        content.addView(tiles)
        val earned = badges(all.filter { it.player == name })
        content.addView(text(earned.joinToString("   "), 15f))

        heading("📈 Evolución (últimas ${minOf(mine.size, 20)} partidas)")
        content.addView(ColumnsView(this, mine.take(20).reversed().map { it.score }, color),
            LinearLayout.LayoutParams(-1, dp(140)))

        val best = bestPerSong(mine)
        heading("⭐ Las que mejor se le dan")
        cards(best.take(8).map { r ->
            val crown = if (standings(results, r.path).first().player == name) "👑 " else ""
            r to "$crown${r.score}"
        })
        // Las más difíciles: la media más baja de las canciones que ha cantado (a partir de 3 canciones)
        if (best.size >= 3) {
            heading("💪 Tus 5 canciones más difíciles")
            val hard = mine.groupBy { it.path }.map { (_, r) -> r.maxByOrNull { it.time }!! to r.sumOf { it.score } / r.size }.sortedBy { it.second }.take(5)
            cards(hard.map { (r, average) -> r to "media $average" })
        }
    }

    private fun songScreen(results: List<Result>, path: String) {
        val played = results.filter { it.path == path }
        if (played.isEmpty()) {
            content.addView(text("Nadie la ha cantado en este periodo", 18f))
            return
        }
        val head = row().apply { setPadding(0, dp(12), 0, dp(4)) }
        head.addView(cover(path), LinearLayout.LayoutParams(dp(130), dp(130)))
        head.addView(LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(dp(20), 0, 0, 0)
            addView(text(played.first().title, 26f, bold = true))
            addView(text("${played.size} partidas · récord ${played.maxOf { it.score }} · media ${played.sumOf { it.score } / played.size}", 16f))
        }, share())
        content.addView(head)

        heading("🏁 Clasificación")
        val table = standings(results, path)
        val top = maxOf(1, table.first().score)
        table.forEachIndexed { i, r ->
            val medal = listOf("🥇", "🥈", "🥉").getOrElse(i) { "${i + 1}." }
            val times = played.count { it.player == r.player }
            content.addView(barRow("p:${r.player}", "$medal  ${avatar(r.player)} ${r.player}", r.score.toFloat() / top,
                playerColor(r.player), "${r.score}  (×$times)") { open(Screen(player = r.player)) })
        }

        heading("🕒 Todas las partidas")
        val date = SimpleDateFormat("dd/MM/yy HH:mm", Locale("es"))
        played.take(30).forEachIndexed { i, r ->
            val detail = DIFFICULTIES.getOrElse(r.difficulty) { "" } + if (r.short) ", corta" else ""
            content.addView(barRow("g:$i", "${avatar(r.player)} ${r.player}", r.score.toFloat() / top,
                playerColor(r.player), "${r.score}  ·  ${date.format(Date(r.time))}  ·  $detail", null))
        }
    }

    private fun row() = LinearLayout(this).apply {
        orientation = LinearLayout.HORIZONTAL
        gravity = Gravity.CENTER_VERTICAL
    }

    private fun wrap(gap: Int) = LinearLayout.LayoutParams(-2, -2).apply { setMargins(0, dp(4), dp(gap), dp(4)) }

    private fun share() = LinearLayout.LayoutParams(0, -2, 1f).apply { setMargins(dp(4), dp(4), dp(4), dp(4)) }

    private fun text(value: String, size: Float, bold: Boolean = false) = TextView(this).apply {
        text = value
        textSize = size
        setTextColor(-1)
        if (bold) typeface = Typeface.DEFAULT_BOLD
    }

    private fun heading(value: String) = content.addView(text(value, 21f, bold = true).apply { setPadding(0, dp(14), 0, dp(6)) })

    private fun tagged(view: View, key: String) = view.apply { tag = key }

    private fun choice(label: String, chosen: Boolean, key: String, pick: () -> Unit) = tagged(button(label) {
        pick()
        screens.last().focus = key
        render()
    }, key).apply { isSelected = chosen }

    /** Hace que un bloque se pueda seleccionar con el mando y abra algo. */
    private fun clickable(view: ViewGroup, key: String, action: () -> Unit) {
        view.tag = key
        view.isFocusable = true
        view.isClickable = true
        view.background = StateListDrawable().apply {
            addState(intArrayOf(android.R.attr.state_focused), rounded(0x66D81B60, YELLOW))
            addState(intArrayOf(android.R.attr.state_pressed), rounded(0x66D81B60))
            addState(intArrayOf(), rounded(0x33000000))
        }
        view.setOnClickListener {
            screens.last().focus = key
            action()
        }
    }

    private fun barRow(key: String, label: String, fraction: Float, color: Int, value: String, action: (() -> Unit)?) =
        row().apply {
            setPadding(dp(14), dp(8), dp(14), dp(8))
            addView(text(label, 17f, bold = true).apply { maxLines = 1 }, LinearLayout.LayoutParams(dp(190), -2))
            addView(BarView(context, fraction, color), LinearLayout.LayoutParams(0, dp(18), 1f))
            addView(text(value, 16f).apply { setPadding(dp(12), 0, 0, 0) }, LinearLayout.LayoutParams(dp(250), -2))
            // Las filas sin acción también reciben el foco, para poder desplazarse hasta ellas
            clickable(this, key, action ?: {})
            layoutParams = LinearLayout.LayoutParams(-1, -2).apply { setMargins(0, dp(3), 0, dp(3)) }
        }

    private fun tile(label: String, number: String, color: Int) = LinearLayout(this).apply {
        orientation = LinearLayout.VERTICAL
        gravity = Gravity.CENTER
        background = rounded(0x44000000)
        setPadding(dp(8), dp(10), dp(8), dp(10))
        addView(text(number, 24f, bold = true).apply { setTextColor(color); gravity = Gravity.CENTER })
        addView(text(label, 12f).apply { gravity = Gravity.CENTER })
    }

    private fun cover(path: String) = ImageView(this).apply {
        scaleType = ImageView.ScaleType.CENTER_CROP
        setBackgroundColor(0x33FFFFFF)
        Covers.load(context, path.substringBeforeLast('/', ""), this)
    }

    /** Canciones en tarjetas con carátula, cuatro por fila. */
    private fun cards(items: List<Pair<Result, String>>) {
        items.chunked(4).forEach { chunk ->
            val line = row().apply { gravity = Gravity.TOP }
            chunk.forEach { (result, note) ->
                val card = LinearLayout(this).apply {
                    orientation = LinearLayout.VERTICAL
                    setPadding(dp(8), dp(8), dp(8), dp(8))
                    addView(cover(result.path), LinearLayout.LayoutParams(-1, dp(110)))
                    addView(text(result.title, 14f, bold = true).apply { setLines(2) })
                    addView(text(note, 14f).apply { setTextColor(YELLOW); maxLines = 1 })
                }
                clickable(card, "s:${result.path}") { open(Screen(song = result.path)) }
                line.addView(card, share())
            }
            repeat(4 - chunk.size) { line.addView(View(this), share()) }
            content.addView(line)
        }
    }
}
