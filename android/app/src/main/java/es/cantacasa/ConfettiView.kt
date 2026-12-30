package es.cantacasa

import android.content.Context
import android.graphics.Canvas
import android.graphics.Paint
import android.os.SystemClock
import android.view.View

class ConfettiView(context: Context) : View(context) {
    private val pieces = List(120) { FloatArray(4) { Math.random().toFloat() } }
    private val paint = Paint()
    private val look = context.look()
    private val begun = SystemClock.elapsedRealtime()

    override fun onDraw(canvas: Canvas) {
        val t = (SystemClock.elapsedRealtime() - begun) / 1000f
        // Una sola lluvia, para que después se lea el resumen
        if (t > 6) return
        val colors = look.colors
        pieces.forEachIndexed { i, c ->
            val y = (t * (0.25f + c[2] * 0.35f) - c[1]) * height
            val x = c[0] * width + kotlin.math.sin(t * 3 + c[3] * 6) * 30
            paint.color = colors[i % colors.size]
            canvas.drawRect(x, y, x + 8 + c[3] * 10, y + 14, paint)
        }
        postInvalidateOnAnimation()
    }
}
