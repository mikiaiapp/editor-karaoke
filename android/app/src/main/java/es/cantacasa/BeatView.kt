package es.cantacasa

import android.content.Context
import android.graphics.Canvas
import android.graphics.Paint
import android.view.View
import kotlin.math.abs
import kotlin.math.sin

/** Pulso musical en ms a partir del BPM del fichero, llevado a un ritmo que se vea bien (70-150 por minuto). */
fun pulseMs(bpm: Double): Double {
    var period = 60000 / bpm
    while (period < 400) period *= 2
    while (period > 857) period /= 2
    return period
}

/** Fondo para canciones sin vídeo: laten al ritmo unos anillos, luces y barras. */
class BeatView(context: Context) : View(context) {
    private val paint = Paint(Paint.ANTI_ALIAS_FLAG)
    private val colors = context.look().colors
    private var time = 0.0
    private var gap = 0.0
    private var period = 500.0

    fun tempo(bpm: Double, gapMs: Double) {
        period = pulseMs(bpm)
        gap = gapMs
    }

    fun move(timeMs: Double) {
        time = timeMs
        invalidate()
    }

    override fun onDraw(canvas: Canvas) {
        val beats = (time - gap) / period
        val count = Math.floor(beats).toInt()
        val phase = (beats - count).toFloat()
        // Golpe fuerte al empezar el pulso y caída suave
        val kick = (1 - phase) * (1 - phase)
        val w = width.toFloat()
        val h = height.toFloat()
        val color = colors[Math.floorMod(count / 4, colors.size)]

        paint.style = Paint.Style.STROKE
        paint.strokeWidth = h * 0.008f
        for (i in 0..2) {
            val grow = (phase + i) / 3f
            paint.color = color
            paint.alpha = (110 * (1 - grow)).toInt()
            canvas.drawCircle(w / 2, h * 0.45f, h * (0.08f + grow * 0.55f), paint)
        }
        paint.style = Paint.Style.FILL
        for (i in 0 until 8) {
            paint.color = colors[(i + Math.floorMod(count, 4)) % colors.size]
            paint.alpha = (25 + 45 * kick).toInt()
            val x = w * ((i * 0.137f + 0.07f + sin(beats.toFloat() * 0.12f + i) * 0.06f) % 1f)
            val y = h * (0.45f + 0.32f * sin(beats.toFloat() * 0.09f + i * 2.1f))
            canvas.drawCircle(x, y, h * (0.035f + 0.025f * kick + (i % 3) * 0.012f), paint)
        }
        val bars = 40
        val step = w / bars
        for (i in 0 until bars) {
            val wave = abs(sin(i * 0.55f + count * 1.7f)) * 0.7f + abs(sin(i * 0.21f + beats.toFloat())) * 0.3f
            val tall = h * 0.2f * wave * (0.25f + 0.75f * kick)
            paint.color = colors[i * colors.size / bars]
            paint.alpha = 110
            canvas.drawRoundRect(i * step + 3, h - tall, (i + 1) * step - 3, h, 8f, 8f, paint)
        }
    }
}
