package es.cantacasa

import android.app.Activity
import android.app.AlertDialog
import android.app.PendingIntent
import android.content.Intent
import android.content.pm.PackageInstaller
import android.os.Build
import android.widget.Toast
import kotlin.concurrent.thread

private val APK = Regex("KaraokeMiki-(\\d+(?:\\.\\d+)*)\\.apk", RegexOption.IGNORE_CASE)

/** Nombre y versión del APK más reciente que supere la versión instalada, o null. */
fun newerApk(files: List<String>, installed: String): Pair<String, String>? {
    fun parts(v: String) = v.split('.').map { it.toIntOrNull() ?: 0 }
    fun compare(a: String, b: String): Int {
        val x = parts(a)
        val y = parts(b)
        return (0 until maxOf(x.size, y.size)).map { x.getOrElse(it) { 0 }.compareTo(y.getOrElse(it) { 0 }) }
            .firstOrNull { it != 0 } ?: 0
    }
    return files.mapNotNull { name -> APK.matchEntire(name)?.let { name to it.groupValues[1] } }
        .filter { compare(it.second, installed) > 0 }
        .maxWithOrNull { a, b -> compare(a.second, b.second) }
}

/** Actualización desde la carpeta de canciones. Android solo acepta un APK firmado con la misma clave. */
object Updater {
    private const val ACTION = "es.cantacasa.INSTALL"
    private var offered = ""

    fun check(activity: Activity) = thread {
        val found = runCatching {
            val installed = activity.packageManager.getPackageInfo(activity.packageName, 0).versionName!!
            newerApk(Nas.list(activity, "").filter { !it.isDir }.map { it.name }, installed)
        }.getOrNull() ?: return@thread
        activity.runOnUiThread {
            // Cada versión se ofrece una sola vez mientras la app siga abierta
            if (activity.isFinishing || offered == found.second) return@runOnUiThread
            offered = found.second
            AlertDialog.Builder(activity)
                .setTitle("Hay una versión nueva: ${found.second}")
                .setPositiveButton("Actualizar") { _, _ -> install(activity, found.first) }
                .setNegativeButton("Más tarde", null)
                .showWithKeys()
        }
    }

    private fun toast(activity: Activity, text: String) =
        activity.runOnUiThread { Toast.makeText(activity, text, Toast.LENGTH_LONG).show() }

    private fun install(activity: Activity, name: String) {
        toast(activity, "Descargando la actualización...")
        thread {
            runCatching {
                val installer = activity.packageManager.packageInstaller
                val params = PackageInstaller.SessionParams(PackageInstaller.SessionParams.MODE_FULL_INSTALL)
                params.setAppPackageName(activity.packageName)
                if (Build.VERSION.SDK_INT >= 31)
                    params.setRequireUserAction(PackageInstaller.SessionParams.USER_ACTION_NOT_REQUIRED)
                val id = installer.createSession(params)
                installer.openSession(id).use { session ->
                    session.openWrite("app", 0, -1).use { output ->
                        Nas.open(activity, name).use { f -> f.inputStream.use { it.copyTo(output, 1 shl 20) } }
                        session.fsync(output)
                    }
                    val flags = PendingIntent.FLAG_UPDATE_CURRENT or
                        (if (Build.VERSION.SDK_INT >= 31) PendingIntent.FLAG_MUTABLE else 0)
                    val reply = Intent(activity, MainActivity::class.java).setAction(ACTION)
                    session.commit(PendingIntent.getActivity(activity, id, reply, flags).intentSender)
                }
            }.onFailure { toast(activity, "No se pudo actualizar: ${it.message}") }
        }
    }

    @Suppress("DEPRECATION")
    fun onResult(activity: Activity, intent: Intent) {
        if (intent.action != ACTION) return
        when (intent.getIntExtra(PackageInstaller.EXTRA_STATUS, PackageInstaller.STATUS_FAILURE)) {
            PackageInstaller.STATUS_PENDING_USER_ACTION ->
                intent.getParcelableExtra<Intent>(Intent.EXTRA_INTENT)?.let(activity::startActivity)
            PackageInstaller.STATUS_SUCCESS -> {}
            else -> toast(activity, "No se instaló: ${intent.getStringExtra(PackageInstaller.EXTRA_STATUS_MESSAGE)}")
        }
    }
}
