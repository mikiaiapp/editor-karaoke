package es.cantacasa

import android.app.Activity
import android.app.AlertDialog
import android.content.Context
import android.graphics.Color
import android.graphics.drawable.GradientDrawable
import android.graphics.drawable.StateListDrawable
import android.view.KeyEvent
import android.widget.Button
import android.widget.EditText

const val YELLOW = 0xFFFFD600.toInt()

fun Context.dp(value: Int) = (value * resources.displayMetrics.density).toInt()

fun Context.rounded(color: Int, border: Int = 0) = GradientDrawable().apply {
    setColor(color)
    cornerRadius = dp(14).toFloat()
    if (border != 0) setStroke(dp(3), border)
}

/** Botón redondeado que se ilumina al recibir el foco del mando o del teclado. */
fun Context.button(label: String, action: () -> Unit) = Button(this).apply {
    text = label
    isAllCaps = false
    textSize = 16f
    setTextColor(Color.WHITE)
    background = StateListDrawable().apply {
        addState(intArrayOf(android.R.attr.state_focused), rounded(0xFFD81B60.toInt(), YELLOW).apply { setStroke(dp(5), YELLOW) })
        addState(intArrayOf(android.R.attr.state_pressed), rounded(0xFFD81B60.toInt()))
        addState(intArrayOf(android.R.attr.state_selected), rounded(0xFF7B1FA2.toInt(), 0xFFCE93D8.toInt()))
        addState(intArrayOf(), rounded(0x44FFFFFF))
    }
    setPadding(dp(18), dp(8), dp(18), dp(8))
    setOnClickListener { action() }
}

private fun isBack(event: KeyEvent, typing: Boolean) =
    event.keyCode == KeyEvent.KEYCODE_ESCAPE || (event.keyCode == KeyEvent.KEYCODE_DEL && !typing)

/** Esc y Retroceso vuelven atrás; escribiendo en un campo, Retroceso borra. */
open class KeyboardActivity : Activity() {
    @Suppress("DEPRECATION")
    override fun dispatchKeyEvent(event: KeyEvent): Boolean {
        if (!isBack(event, currentFocus is EditText)) return super.dispatchKeyEvent(event)
        if (event.action == KeyEvent.ACTION_UP) onBackPressed()
        return true
    }
}

fun AlertDialog.Builder.showWithKeys(): AlertDialog {
    val dialog = create()
    dialog.setOnKeyListener { d, _, event ->
        if (!isBack(event, dialog.currentFocus is EditText)) false
        else {
            if (event.action == KeyEvent.ACTION_UP) d.cancel()
            true
        }
    }
    dialog.show()
    return dialog
}
