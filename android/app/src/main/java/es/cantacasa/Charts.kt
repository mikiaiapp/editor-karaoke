package es.cantacasa

import android.animation.ValueAnimator
import android.content.Context
import android.graphics.Canvas
import android.graphics.Paint
import android.view.View

/** Barra horizontal que crece hasta su valor (de 0 a 1). */
class BarView(context: Context, private val fraction: Float, color: Int) : View(context) {
    private val track = Paint(Paint.ANTI_ALIAS_FLAG).apply { this.color = 0x33FFFFFF }
    private val fill = Paint(Paint.ANTI_ALIAS_FLAG).apply { this.color = color }
    private var grown = 0f

    override fun onAttachedToWindow() {
        super.onAttachedToWindow()
        ValueAnimator.ofFloat(0f, 1f).apply {
            duration = 600
            addUpdateListener { grown = it.animatedValue as Float; invalidate() }
        }.start()
    }

    override fun onDraw(canvas: Canvas) {
        val h = height.toFloat()
        canvas.drawRoundRect(0f, 0f, width.toFloat(), h, h / 2, h / 2, track)
        if (fraction > 0) canvas.drawRoundRect(0f, 0f, maxOf(h, width * fraction * grown), h, h / 2, h / 2, fill)
    }
}

/** Columnas con las últimas puntuaciones, de la más antigua a la más reciente. */
class ColumnsView(context: Context, private val values: List<Int>, color: Int) : View(context) {
    private val bar = Paint(Paint.ANTI_ALIAS_FLAG).apply { this.color = color }
    private val label = Paint(Paint.ANTI_ALIAS_FLAG).apply {
        this.color = -1
        textSize = context.dp(11).toFloat()
        textAlign = Paint.Align.CENTER
    }

    override fun onDraw(canvas: Canvas) {
        val top = maxOf(values.maxOrNull() ?: 0, 1)
        // Con pocas partidas las columnas no se ensanchan de más
        val slot = width.toFloat() / maxOf(values.size, 12)
        val room = height - label.textSize * 1.5f
        values.forEachIndexed { i, value ->
            val x = i * slot
            val y = height - room * value / top
            canvas.drawRoundRect(x + slot * 0.15f, y, x + slot * 0.85f, height.toFloat(), 8f, 8f, bar)
            canvas.drawText(value.toString(), x + slot / 2, y - label.textSize * 0.4f, label)
        }
    }
}
