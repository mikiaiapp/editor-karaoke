package es.cantacasa

import android.app.AlertDialog
import android.content.Context

val AVATARS = listOf("🦁", "🐼", "🦊", "🐸", "🦄", "🐙", "🐯", "🐨", "🦉", "🐝", "🎸", "👑", "🚀", "🌟", "😎", "🤠")
val PLAYER_COLORS = listOf(
    "Azul" to 0xFF29B6F6.toInt(), "Verde" to 0xFF66BB6A.toInt(), "Naranja" to 0xFFFFA726.toInt(),
    "Morado" to 0xFFB388FF.toInt(), "Rosa" to 0xFFFF80AB.toInt(), "Turquesa" to 0xFF1DE9B6.toInt(), "Lima" to 0xFFC6FF00.toInt()
)

/** Mientras no se elija, cada nombre tiene siempre el mismo avatar y color. */
fun defaultIndex(name: String, size: Int) = Math.floorMod(name.hashCode(), size)

fun Context.avatar(name: String) = AVATARS[prefs().getInt("avatar:$name", defaultIndex(name, AVATARS.size))]

fun Context.playerColor(name: String) = PLAYER_COLORS[prefs().getInt("color:$name", defaultIndex(name, PLAYER_COLORS.size))].second

fun Context.editProfile(name: String, done: () -> Unit) {
    AlertDialog.Builder(this)
        .setTitle("Avatar de $name")
        .setItems(AVATARS.toTypedArray()) { _, avatar ->
            prefs().edit().putInt("avatar:$name", avatar).apply()
            AlertDialog.Builder(this)
                .setTitle("Color de $name")
                .setItems(PLAYER_COLORS.map { it.first }.toTypedArray()) { _, color ->
                    prefs().edit().putInt("color:$name", color).apply()
                    done()
                }.showWithKeys()
        }.showWithKeys()
}
