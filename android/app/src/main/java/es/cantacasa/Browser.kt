package es.cantacasa

import android.app.Activity
import android.app.AlertDialog
import android.widget.Toast
import kotlin.concurrent.thread

/** Explorador para elegir la carpeta compartida y la subcarpeta sin escribirlas. */
class Browser(
    private val activity: Activity,
    private val host: String,
    private val user: String,
    private val password: String,
    private val chosen: (share: String, folder: String) -> Unit
) {
    fun start(): Unit = load({ Nas.shares(host, user, password) }) { shares ->
        AlertDialog.Builder(activity)
            .setTitle("Carpetas compartidas de $host")
            .setItems(shares.map { "📁  $it" }.toTypedArray()) { _, i -> open(shares[i], emptyList()) }
            .showWithKeys()
    }

    private fun open(share: String, path: List<String>): Unit =
        load({ Nas.folders(host, user, password, share, path.joinToString("\\")) }) { folders ->
            val items = listOf("✔  Usar esta carpeta", "⬆  Subir un nivel") + folders.map { "📁  $it" }
            AlertDialog.Builder(activity)
                .setTitle((listOf(share) + path).joinToString(" / "))
                .setItems(items.toTypedArray()) { _, i ->
                    when {
                        i == 0 -> chosen(share, path.joinToString("/"))
                        i == 1 && path.isEmpty() -> start()
                        i == 1 -> open(share, path.dropLast(1))
                        else -> open(share, path + folders[i - 2])
                    }
                }.showWithKeys()
        }

    private fun load(read: () -> List<String>, show: (List<String>) -> Unit) {
        thread {
            val result = runCatching(read)
            activity.runOnUiThread {
                if (activity.isFinishing) return@runOnUiThread
                result.onSuccess(show).onFailure {
                    Toast.makeText(activity, "No se pudo leer el servidor: ${it.message}", Toast.LENGTH_LONG).show()
                }
            }
        }
    }
}
