package es.cantacasa

import android.content.Context
import android.graphics.drawable.GradientDrawable
import java.util.Calendar

class Look(val background: IntArray, val symbols: List<String>, val colors: IntArray, val falling: Boolean)

val LOOK_NAMES = listOf("Automático (Navidad en diciembre)", "Clásico", "Navidad", "Fiesta", "Infantil")

private val LOOKS = listOf(
    Look(intArrayOf(0xFF4A148C.toInt(), 0xFF1A0933.toInt(), 0xFF0D052D.toInt()), listOf("♪", "♫"),
        intArrayOf(0xFF00E5FF.toInt(), 0xFFFF4081.toInt(), 0xFFFFD600.toInt(), 0xFFE1BEE7.toInt()), false),
    Look(intArrayOf(0xFF8E0E1E.toInt(), 0xFF0F3D22.toInt(), 0xFF06210F.toInt()), listOf("❄", "★", "❅", "♪"),
        intArrayOf(0xFFFFFFFF.toInt(), 0xFFFFD54F.toInt(), 0xFFB3E5FC.toInt(), 0xFFFF8A80.toInt()), true),
    Look(intArrayOf(0xFFC2185B.toInt(), 0xFF4527A0.toInt(), 0xFF01579B.toInt()), listOf("●", "■", "▲", "♫"),
        intArrayOf(0xFFFFEA00.toInt(), 0xFF00E676.toInt(), 0xFF00E5FF.toInt(), 0xFFFF9100.toInt()), true),
    Look(intArrayOf(0xFF0277BD.toInt(), 0xFF00897B.toInt(), 0xFF4A148C.toInt()), listOf("★", "♥", "♪", "☻"),
        intArrayOf(0xFFFFEB3B.toInt(), 0xFFFF80AB.toInt(), 0xFFB2FF59.toInt(), 0xFF80D8FF.toInt()), false)
)

/** Qué tema toca: el elegido o, en automático, Navidad del 1 de diciembre al 6 de enero. */
fun lookIndex(choice: Int, month: Int, day: Int): Int =
    if (choice > 0) choice - 1 else if (month == 11 || (month == 0 && day <= 6)) 1 else 0

fun Context.look(): Look {
    val today = Calendar.getInstance()
    return LOOKS[lookIndex(prefs().getInt("look", 0), today.get(Calendar.MONTH), today.get(Calendar.DAY_OF_MONTH))]
}

fun Context.gradientBackground() = GradientDrawable(GradientDrawable.Orientation.TL_BR, look().background)
