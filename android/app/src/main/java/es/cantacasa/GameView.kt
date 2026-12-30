package es.cantacasa

import android.content.Context
import android.graphics.Canvas
import android.graphics.Color
import android.graphics.Paint
import android.graphics.Path
import android.view.View

/** Dibuja las notas, la letra y los marcadores encima del vídeo. */
class GameView(context: Context) : View(context) {
    class Player(val name: String, val lines: List<Line>, val scorer: Scorer?, val color: Int, val avatar: String = "", val part: String = "") {
        /** Nombre y, en un dúo, la parte que le toca. */
        val title get() = if (part.isEmpty()) name else "$name ($part)"
        var rated = 0
        var streak = 0
        var comment = ""
        var ratio = 0f
        var average = 0f
        var count = 0
        var commentAt = -10000.0
        var wave = FloatArray(0)
        var head = 0f
    }


    var song: Song? = null
    var players = emptyList<Player>()
    var timeMs = 0.0
    var message = "Cargando..."
    /** Aviso breve: desfase de la letra o posibilidad de saltar. */
    var notice = ""
    private val star = Path()
    /** 0 letra completa, 1 con huecos, 2 sin letra. */
    var lyricMode = 0
    /** Tiempo que la frase sigue visible tras acabar: el retardo del micro y un margen. */
    var hold = 400.0
    private val round = (System.nanoTime() % 100000).toInt()

    private fun hidden(line: Line) = hiddenSyllables(line.notes.map { it.text }, lyricMode, round + line.start)
    var remainingMs: Long? = null
    /** Tramos cantados de la canción entera: inicio y fin en ms y número de voz. */
    var segments = emptyList<Triple<Double, Double, Int>>()
    private val paint = Paint(Paint.ANTI_ALIAS_FLAG)

    override fun onDraw(canvas: Canvas) {
        val s = song
        if (s == null || message.isNotEmpty()) {
            paint.textAlign = Paint.Align.CENTER
            text(canvas, message, width / 2f, height / 2f, height / 18f, Color.WHITE)
            return
        }
        val beat = s.msToBeat(timeMs)
        val area = height / players.size.toFloat()
        players.forEachIndexed { i, p -> drawPlayer(canvas, p, beat, i * area, area) }
        drawProgress(canvas)
        if (notice.isNotEmpty()) {
            paint.textAlign = Paint.Align.CENTER
            text(canvas, notice, width / 2f, height * 0.945f, height / 30f, YELLOW)
        }
        remainingMs?.let {
            val seconds = (it + 999) / 1000
            paint.textAlign = Paint.Align.LEFT
            text(canvas, "-%d:%02d".format(seconds / 60, seconds % 60), width * 0.06f, height * 0.08f, height / 22f, Color.WHITE)
        }
    }

    private fun drawPlayer(canvas: Canvas, player: Player, beat: Double, top: Float, area: Float) {
        if (player.lines.isEmpty()) return
        rate(player)
        val index = visibleLine(
            player.lines.map { song!!.beatToMs(it.end.toDouble()) },
            player.lines.map { song!!.beatToMs(it.start.toDouble()) }, timeMs, hold
        )
        val line = player.lines[index]
        val left = width * 0.12f
        val span = width * 0.84f
        val beats = (line.end - line.start).coerceAtLeast(1)
        val step = area * 0.022f
        val center = top + area * 0.38f
        val mid = line.notes.map { it.pitch }.average().toFloat()
        fun x(b: Float) = left + span * (b - line.start) / beats
        fun y(pitch: Float) = center - (pitch - mid).coerceIn(-12f, 12f) * step

        paint.color = 0x99000000.toInt()
        canvas.drawRect(0f, top + area * 0.04f, width.toFloat(), top + area * 0.98f, paint)
        drawWave(canvas, player, top + area * 0.28f, area * 0.16f)
        for (n in line.notes) {
            paint.color = when (n.type) {
                NoteType.GOLDEN, NoteType.RAP_GOLDEN -> 0xFFFFCA28.toInt()
                NoteType.FREE -> 0x55FFFFFF
                else -> 0x99FFFFFF.toInt()
            }
            canvas.drawRoundRect(x(n.start.toFloat()), y(n.pitch.toFloat()) - step,
                x(n.end.toFloat()) - 3, y(n.pitch.toFloat()) + step, step, step, paint)
        }
        player.scorer?.let { scorer ->
            // El extremo avanza suave hacia lo último cantado en vez de ir a saltos
            val target = scorer.lastBeat + 1f
            player.head = if (player.head > target || target - player.head > 8) target
            else player.head + (target - player.head) * 0.25f
            for (run in sungRuns(scorer.sung, line.start, line.end)) {
                val end = if (run.to == scorer.lastBeat + 1) maxOf(run.from + 0.5f, minOf(run.to.toFloat(), player.head)) else run.to.toFloat()
                paint.color = if (run.hit) player.color else 0xDDEF5350.toInt()
                canvas.drawRoundRect(x(run.from.toFloat()), y(run.pitch.toFloat()) - step,
                    x(end) - 3, y(run.pitch.toFloat()) + step, step, step, paint)
            }
        }
        drawGold(canvas, player, line, beat, step, ::x, ::y)
        // Letra: sílaba a sílaba, coloreando lo ya cantado
        var size = area * 0.11f
        paint.textSize = size
        paint.textAlign = Paint.Align.LEFT
        val secret = hidden(line)
        // Lo oculto se descubre al pasar su momento, para comprobar si se acertó
        val words = line.notes.mapIndexed { i, n -> if (i in secret && beat < n.end) mask(n.text) else n.text }
        val full = words.joinToString("")
        val total = paint.measureText(full)
        if (total > span) size *= span / total
        paint.textSize = size
        var cursor = (width - paint.measureText(full)) / 2
        for ((i, n) in line.notes.withIndex()) {
            val color = if (beat >= n.end) player.color else if (beat >= n.start) 0xFFFFEE58.toInt() else Color.WHITE
            text(canvas, words[i], cursor, top + area * 0.80f, size, color)
            cursor += paint.measureText(words[i])
        }
        paint.textAlign = Paint.Align.CENTER
        player.lines.getOrNull(index + 1)?.let { next ->
            val later = hidden(next)
            text(canvas, next.notes.mapIndexed { i, n -> if (i in later) mask(n.text) else n.text }.joinToString(""), width / 2f, top + area * 0.93f, area * 0.065f, 0xFFB0BEC5.toInt())
        }
        // Cuenta atrás en las pausas largas
        val wait = (song!!.beatToMs(line.start.toDouble()) - timeMs) / 1000
        if (wait > 3) text(canvas, "%.0f".format(wait), width / 2f, top + area * 0.20f, area * 0.10f, player.color)
        player.scorer?.let {
            paint.textAlign = Paint.Align.RIGHT
            text(canvas, "${player.avatar} ${player.title}  ${it.score}", width - left, top + area * 0.14f, area * 0.08f, player.color)
            // Medidor: cómo van saliendo las frases
            val w = width * 0.18f
            val y = top + area * 0.17f
            paint.color = 0x66000000
            canvas.drawRoundRect(width - left - w, y, width - left, y + area * 0.025f, 8f, 8f, paint)
            paint.color = ratingColor(player.average)
            canvas.drawRoundRect(width - left - w, y, width - left - w + w * player.average, y + area * 0.025f, 8f, 8f, paint)
        }
        val age = (timeMs - player.commentAt) / 1600
        if (age in 0.0..1.0) {
            val size = area * 0.085f * (1f + 0.35f * (1 - minOf(1f, age.toFloat() * 6)))
            paint.textSize = size
            paint.textAlign = Paint.Align.CENTER
            val half = paint.measureText(player.comment) / 2 + size * 0.6f
            val cx = width / 2f
            val cy = top + area * 0.13f
            paint.color = ratingColor(player.ratio)
            canvas.drawRoundRect(cx - half, cy - size, cx + half, cy + size * 0.5f, size, size, paint)
            text(canvas, player.comment, cx, cy, size, Color.WHITE)
        }
    }

    private fun drawStar(canvas: Canvas, cx: Float, cy: Float, radius: Float, color: Int) {
        star.rewind()
        for (i in 0 until 10) {
            val r = if (i % 2 == 0) radius else radius * 0.45f
            val angle = Math.PI * i / 5
            val px = cx + r * kotlin.math.sin(angle).toFloat()
            val py = cy - r * kotlin.math.cos(angle).toFloat()
            if (i == 0) star.moveTo(px, py) else star.lineTo(px, py)
        }
        star.close()
        paint.color = color
        canvas.drawPath(star, paint)
    }

    /** Las notas doradas centellean; al cantarlas saltan chispas y al clavarlas estalla una estrella. */
    private fun drawGold(
        canvas: Canvas, player: Player, line: Line, beat: Double, step: Float, x: (Float) -> Float, y: (Float) -> Float
    ) {
        val t = timeMs / 1000.0
        for (n in line.notes) {
            if (n.type != NoteType.GOLDEN && n.type != NoteType.RAP_GOLDEN) continue
            val left = x(n.start.toFloat())
            val right = x(n.end.toFloat())
            val top = y(n.pitch.toFloat())
            for (i in 0 until 3) {
                val pulse = kotlin.math.abs(kotlin.math.sin(t * 4 + i * 2.1 + n.start)).toFloat()
                val px = left + (right - left) * ((i * 0.37f + 0.12f + n.start * 0.13f) % 1f)
                drawStar(canvas, px, top + (if (i % 2 == 0) -step else step), step * 0.9f * pulse, 0xFFFFF59D.toInt())
            }
            val scorer = player.scorer ?: continue
            // Chispas mientras se está acertando
            if (beat >= n.start && beat < n.end + 2 && scorer.lastBeat >= n.start && scorer.sung[scorer.lastBeat]?.second == true) {
                val cx = x(minOf(beat.toFloat(), n.end.toFloat()))
                for (i in 0 until 12) {
                    val life = ((t * 2.2 + i / 12.0) % 1.0).toFloat()
                    val angle = i * 0.524 + n.start
                    val far = step * (0.8f + life * 4f)
                    drawStar(canvas, cx + far * kotlin.math.cos(angle).toFloat(), top + far * kotlin.math.sin(angle).toFloat(),
                        step * 0.7f * (1 - life), if (i % 2 == 0) YELLOW else Color.WHITE)
                }
            }
            // Estrella grande si se clavó entera
            val since = timeMs - song!!.beatToMs(n.end.toDouble())
            if (since in 0.0..700.0 && (n.start until n.end).all { scorer.sung[it]?.second == true }) {
                val grow = (since / 700).toFloat()
                paint.alpha = 255
                drawStar(canvas, (left + right) / 2, top, step * (2 + grow * 5),
                    Color.argb((255 * (1 - grow)).toInt(), 255, 214, 0))
            }
        }
    }

    // Se valora cada frase 400 ms después de acabar, para que llegue lo último que recoge el micro
    private fun rate(player: Player) {
        val scorer = player.scorer ?: return
        while (player.rated < player.lines.size && timeMs > song!!.beatToMs(player.lines[player.rated].end.toDouble()) + 400) {
            val ratio = scorer.lineRatio(player.lines[player.rated++]) ?: continue
            player.streak = if (ratio >= 0.7f) player.streak + 1 else 0
            player.comment = lineComment(ratio) + if (player.streak >= 3) "  ¡Racha x${player.streak}!" else ""
            player.commentAt = timeMs
            player.ratio = ratio
            player.average = (player.average * player.count + ratio) / (player.count + 1)
            player.count++
        }
    }

    private fun drawWave(canvas: Canvas, player: Player, top: Float, height: Float) {
        val left = width * 0.03f
        val w = width * 0.075f
        val middle = top + height / 2
        paint.color = 0x99000000.toInt()
        canvas.drawRoundRect(left, top, left + w, top + height, 16f, 16f, paint)
        paint.color = player.color
        paint.strokeWidth = 3f
        val wave = player.wave
        if (wave.size < 2) canvas.drawLine(left, middle, left + w, middle, paint)
        else for (i in 1 until wave.size) {
            fun y(v: Float) = middle - (v * 4).coerceIn(-1f, 1f) * height * 0.45f
            canvas.drawLine(left + w * (i - 1) / (wave.size - 1), y(wave[i - 1]), left + w * i / (wave.size - 1), y(wave[i]), paint)
        }
        paint.textAlign = Paint.Align.CENTER
        // En dos líneas y reducido hasta caber en el ancho del recuadro
        listOf("Micro ${"AB"[players.indexOf(player)]}", "${player.avatar} ${player.title}").forEachIndexed { i, label ->
            var size = height * 0.28f
            paint.textSize = size
            val wide = paint.measureText(label)
            if (wide > w) size *= w / wide
            text(canvas, label, left + w / 2, top + height * (1.35f + i * 0.32f), size, player.color)
        }
    }

    private fun drawProgress(canvas: Canvas) {
        val total = timeMs + (remainingMs ?: return)
        if (total <= 0) return
        val left = width * 0.04f
        val span = width * 0.92f
        val top = height * 0.958f
        val bar = height * 0.022f
        fun x(ms: Double) = left + span * (ms / total).coerceIn(0.0, 1.0).toFloat()
        paint.color = 0xAA000000.toInt()
        canvas.drawRect(left, top, left + span, top + bar, paint)
        // En los duetos la primera voz va en la mitad de arriba y la segunda en la de abajo
        val voices = if (segments.any { it.third > 0 }) 2 else 1
        for ((from, to, voice) in segments) {
            paint.color = if (voice == 0) 0xFF2196F3.toInt() else 0xFFF44336.toInt()
            val y = top + voice.coerceAtMost(1) * bar / voices
            canvas.drawRect(x(from), y, x(to), y + bar / voices, paint)
        }
        // Lo ya recorrido queda atenuado
        paint.color = 0xBB000000.toInt()
        canvas.drawRect(left, top, x(timeMs), top + bar, paint)
        paint.color = Color.WHITE
        canvas.drawRect(x(timeMs) - 3, top - bar * 0.4f, x(timeMs) + 3, top + bar * 1.4f, paint)
    }

    private fun text(canvas: Canvas, value: String, x: Float, y: Float, size: Float, color: Int) {
        paint.textSize = size
        paint.color = color
        paint.setShadowLayer(6f, 2f, 2f, Color.BLACK)
        canvas.drawText(value, x, y, paint)
        paint.clearShadowLayer()
    }
}
