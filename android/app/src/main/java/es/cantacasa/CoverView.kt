package es.cantacasa

import android.content.Context
import android.graphics.Canvas
import android.graphics.Color
import android.graphics.Paint
import android.widget.ImageView

/** Carátula con una banda en la esquina para las canciones a dúo. */
class CoverView(context: Context) : ImageView(context) {
    var duet = false
        set(value) {
            field = value
            invalidate()
        }
    private val paint = Paint(Paint.ANTI_ALIAS_FLAG)

    override fun onDraw(canvas: Canvas) {
        super.onDraw(canvas)
        if (!duet) return
        val size = minOf(width, height).toFloat()
        canvas.save()
        // La banda cruza en diagonal la esquina superior derecha
        canvas.translate(width - size * 0.22f, size * 0.22f)
        canvas.rotate(45f)
        paint.color = 0xF2D81B60.toInt()
        canvas.drawRect(-size * 0.5f, -size * 0.085f, size * 0.5f, size * 0.085f, paint)
        paint.color = Color.WHITE
        paint.textSize = size * 0.13f
        paint.textAlign = Paint.Align.CENTER
        paint.isFakeBoldText = true
        canvas.drawText("DÚO", 0f, size * 0.047f, paint)
        canvas.restore()
    }
}
