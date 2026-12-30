package es.cantacasa

import android.content.Context
import android.graphics.Canvas
import android.graphics.Paint
import android.os.SystemClock
import android.view.View

/** Fondo animado: luces suaves y notas musicales que suben despacio. */
class NotesView(context: Context) : View(context) {
    private val items = List(22) { FloatArray(4) { Math.random().toFloat() } }
    private val paint = Paint(Paint.ANTI_ALIAS_FLAG)
    private val look = context.look()
    private val colors = look.colors

    override fun onDraw(canvas: Canvas) {
        val t = SystemClock.elapsedRealtime() % 3_600_000 / 1000f
        items.forEachIndexed { i, n ->
            val travel = (n[1] + t * (0.02f + n[2] * 0.04f)) % 1.2f
            // La nieve y el confeti caen; las notas suben
            val y = height * (if (look.falling) travel - 0.1f else 1.1f - travel)
            val x = n[0] * width + kotlin.math.sin(t * 0.6f + n[3] * 6) * 40
            paint.color = colors[i % colors.size]
            if (i % 3 == 0) {
                paint.alpha = 22
                canvas.drawCircle(x, y, height * (0.03f + n[3] * 0.08f), paint)
            } else {
                paint.alpha = 70
                paint.textSize = height * (0.03f + n[3] * 0.05f)
                canvas.drawText(look.symbols[i % look.symbols.size], x, y, paint)
            }
        }
        // 25 imágenes por segundo bastan y no cargan el aparato
        postInvalidateDelayed(40)
    }
}
