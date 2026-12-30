package es.cantacasa

import android.content.Context
import android.graphics.Canvas
import android.graphics.Color
import android.graphics.Paint
import android.os.SystemClock
import android.view.View

class Outcome(val name: String, val color: Int, val points: Breakdown, val extra: List<String>)

private const val NOTES = 0xFF29B6F6.toInt()
private const val GOLDEN = 0xFFFFCA28.toInt()
private const val LINES = 0xFFAB47BC.toInt()

/** Resumen final: una columna por cantante con su barra, que se llena sumando cada concepto. */
class ResultsView(context: Context, private val heading: String, private val outcomes: List<Outcome>) : View(context) {
    private val paint = Paint(Paint.ANTI_ALIAS_FLAG)
    private val begun = SystemClock.elapsedRealtime()

    override fun onDraw(canvas: Canvas) {
        val h = height.toFloat()
        canvas.drawColor(0xD90D052D.toInt())
        text(canvas, heading, width / 2f, h * 0.1f, h * 0.065f, YELLOW)
        if (outcomes.isEmpty()) return
        // La barra tarda tres segundos en llenarse
        val progress = ((SystemClock.elapsedRealtime() - begun) / 3000f).coerceAtMost(1f)
        val best = outcomes.maxOf { it.points.score }
        val column = width / maxOf(2f, outcomes.size.toFloat())
        val offset = (width - column * outcomes.size) / 2
        outcomes.forEachIndexed { i, o ->
            val x = offset + column * i
            val winner = outcomes.size > 1 && o.points.score == best && progress >= 1f
            text(canvas, (if (winner) "👑 " else "") + o.name, x + column / 2, h * 0.19f, h * 0.055f, o.color)

            paint.color = 0x22FFFFFF
            canvas.drawRoundRect(x + column * 0.04f, h * 0.13f, x + column * 0.96f, h * 0.84f, 32f, 32f, paint)
            val top = h * 0.23f
            val bottom = h * 0.72f
            val left = x + column * 0.12f
            val right = left + column * 0.12f
            paint.color = 0x33FFFFFF
            canvas.drawRect(left, top, right, bottom, paint)
            val shown = o.points.score * progress
            var from = 0f
            for ((value, color) in listOf(o.points.notes to NOTES, o.points.golden to GOLDEN, o.points.lines to LINES)) {
                val part = minOf(value.toFloat(), shown - from).coerceAtLeast(0f)
                paint.color = color
                canvas.drawRect(left, bottom - (bottom - top) * (from + part) / 10000, right, bottom - (bottom - top) * from / 10000, paint)
                from += value
            }

            val textX = right + column * 0.05f
            var y = h * 0.29f
            fun row(label: String, size: Float = 0.036f, color: Int = Color.WHITE) {
                text(canvas, label, textX, y, h * size, color, Paint.Align.LEFT, x + column - textX - 12)
                y += h * size * 1.45f
            }
            row("${shown.toInt()}", 0.09f, o.color)
            row("Notas: ${o.points.notes}", color = NOTES)
            row("Notas doradas: ${o.points.golden}", color = GOLDEN)
            row("Bonus de frases: ${o.points.lines}", color = LINES)
            row("Afinación: ${o.points.accuracy} %")
            row("Frases perfectas: ${o.points.perfectLines} de ${o.points.totalLines}")
            if (progress >= 1f) {
                row(rank(o.points.score), 0.048f, YELLOW)
                o.extra.forEach { row(it, 0.03f) }
            }
        }
        if (progress < 1f) postInvalidateOnAnimation()
    }

    private fun text(
        canvas: Canvas, value: String, x: Float, y: Float, size: Float, color: Int,
        align: Paint.Align = Paint.Align.CENTER, max: Float = width.toFloat()
    ) {
        paint.textSize = size
        val wide = paint.measureText(value)
        if (wide > max) paint.textSize = size * max / wide
        paint.textAlign = align
        paint.color = color
        canvas.drawText(value, x, y, paint)
    }
}
