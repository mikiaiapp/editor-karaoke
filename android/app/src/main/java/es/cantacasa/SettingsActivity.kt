package es.cantacasa

import android.Manifest
import android.app.AlertDialog
import kotlin.concurrent.thread
import android.content.Intent
import android.content.pm.PackageManager
import android.os.Bundle
import android.text.InputType
import android.view.View
import android.widget.AdapterView
import android.widget.ArrayAdapter
import android.widget.CheckBox
import android.widget.EditText
import android.widget.LinearLayout
import android.widget.ProgressBar
import android.widget.ScrollView
import android.widget.Spinner
import android.widget.TextView

class SettingsActivity : KeyboardActivity() {
    private val fields = LinkedHashMap<String, EditText>()
    private lateinit var difficulty: Spinner
    private lateinit var monitor: CheckBox
    private lateinit var micStatus: TextView
    private val bars = ArrayList<ProgressBar>()
    private var mics: Mics? = null

    override fun onCreate(state: Bundle?) {
        super.onCreate(state)
        val root = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(dp(32), dp(16), dp(32), dp(16))
        }
        fun label(t: String) = TextView(this).apply { text = t }.also { root.addView(it) }
        fun section(t: String) = label(t).apply {
            textSize = 20f
            setTextColor(YELLOW)
            setPadding(0, dp(16), 0, dp(6))
        }
        fun field(key: String, title: String, default: String = "", type: Int = InputType.TYPE_CLASS_TEXT) {
            label(title)
            val e = EditText(this).apply {
                inputType = type
                setText(prefs().getString(key, default))
            }
            fields[key] = e
            root.addView(e)
        }
        section("UltraStar Miki (Android TV) · versión ${packageManager.getPackageInfo(packageName, 0).versionName}")
        section("🖥 Servidor")
        field("host", "Dirección del NAS (IP)")
        field("user", "Usuario del NAS (mejor uno de solo lectura)")
        field("password", "Contraseña", type = InputType.TYPE_CLASS_TEXT or InputType.TYPE_TEXT_VARIATION_PASSWORD)
        field("web_url", "Dirección web de UltraStar Miki, para editar y borrar canciones (opcional; si se deja vacía se usa http://<NAS>:8097)")
        section("📁 Carpeta de canciones")
        root.addView(button("Explorar el servidor…") {
            fun value(key: String) = fields.getValue(key).text.toString()
            Browser(this, value("host").trim(), value("user").trim(), value("password")) { share, folder ->
                fields.getValue("share").setText(share)
                fields.getValue("folder").setText(folder)
            }.start()
        })
        field("share", "Carpeta compartida")
        field("folder", "Subcarpeta")
        root.addView(button("🩺 Ver la revisión de la biblioteca") { showAudit() })
        label(prefs().getString("backup", "Copia de puntuaciones en el NAS: aún no se ha hecho")!!)
        section("🎯 Juego")
        field("latency", "Ajuste de puntuación: retardo del micrófono en milisegundos (no cambia el sonido)", "150", InputType.TYPE_CLASS_NUMBER)
        root.addView(button("⏱ Calibrar el retardo automáticamente") {
            startActivity(Intent(this, CalibrationActivity::class.java))
        })
        val previewBox = CheckBox(this).apply {
            text = "Oír el estribillo al detenerse sobre una canción"
            isChecked = prefs().getBoolean("preview", true)
            setOnCheckedChangeListener { _, checked -> prefs().edit().putBoolean("preview", checked).apply() }
        }
        root.addView(previewBox)
        root.addView(CheckBox(this).apply {
            text = "Descodificar siempre el vídeo con el chip del aparato (si no, solo los vídeos HD de más de 720 p; el chip puede tardar más en arrancar)"
            isChecked = prefs().getBoolean("video_hw", false)
            setOnCheckedChangeListener { _, checked -> prefs().edit().putBoolean("video_hw", checked).apply() }
        })
        label("Tema visual")
        root.addView(Spinner(this).apply {
            adapter = ArrayAdapter(context, android.R.layout.simple_spinner_dropdown_item, LOOK_NAMES)
            setSelection(prefs().getInt("look", 0))
            onItemSelectedListener = object : AdapterView.OnItemSelectedListener {
                override fun onItemSelected(parent: AdapterView<*>?, view: View?, position: Int, id: Long) {
                    if (position == prefs().getInt("look", 0)) return
                    prefs().edit().putInt("look", position).apply()
                    recreate()
                }
                override fun onNothingSelected(parent: AdapterView<*>?) {}
            }
        })
        label("Dificultad")
        difficulty = Spinner(this).apply {
            adapter = ArrayAdapter(context, android.R.layout.simple_spinner_dropdown_item, listOf("Fácil", "Media", "Difícil"))
            setSelection(prefs().getInt("difficulty", 0))
        }
        root.addView(difficulty)
        monitor = CheckBox(this).apply {
            text = "En «Nuestras voces», sacar los micros por la tele (desmarcar si se oyen dobles)"
            isChecked = prefs().getBoolean("monitor", true)
        }
        root.addView(monitor)
        section("🎤 Micrófonos")
        label("Sensibilidad de los micros (súbela si puntúa poco; bájala si hay pitidos o ruido)")
        val gains = listOf(1, 2, 4, 8)
        root.addView(Spinner(this).apply {
            adapter = ArrayAdapter(context, android.R.layout.simple_spinner_dropdown_item, gains.map { "×$it" })
            setSelection(gains.indexOf(prefs().getInt("gain", 2)).coerceAtLeast(0))
            onItemSelectedListener = object : AdapterView.OnItemSelectedListener {
                override fun onItemSelected(parent: AdapterView<*>?, view: View?, position: Int, id: Long) {
                    prefs().edit().putInt("gain", gains[position]).apply()
                    mics?.gain = gains[position]
                }
                override fun onNothingSelected(parent: AdapterView<*>?) {}
            }
        })
        micStatus = label("Prueba de micrófonos")
        repeat(2) {
            label("Micro ${"AB"[it]}")
            val bar = ProgressBar(this, null, android.R.attr.progressBarStyleHorizontal)
            bars.add(bar)
            root.addView(bar)
        }
        root.addView(button("← Guardar y volver") { finish() }, 0)
        setContentView(ScrollView(this).apply { background = gradientBackground(); addView(root) })
        if (checkSelfPermission(Manifest.permission.RECORD_AUDIO) != PackageManager.PERMISSION_GRANTED)
            requestPermissions(arrayOf(Manifest.permission.RECORD_AUDIO), 1)
    }

    // El informe lo genera el NAS una vez al día
    private fun showAudit() {
        thread {
            val report = runCatching { String(Nas.read(this, "_biblioteca.log")) }
                .getOrDefault("Todavía no hay informe en la carpeta de canciones.")
            runOnUiThread {
                if (!isFinishing) AlertDialog.Builder(this).setTitle("Revisión de la biblioteca")
                    .setMessage(report).setPositiveButton("Cerrar", null).showWithKeys()
            }
        }
    }

    override fun onResume() {
        super.onResume()
        // La calibración pudo cambiarlo; si no se refresca, al salir se guardaría el valor antiguo
        fields["latency"]?.setText(prefs().getString("latency", "150"))
        startTest()
    }

    override fun onRequestPermissionsResult(code: Int, permissions: Array<out String>, results: IntArray) = startTest()

    private fun startTest() {
        if (mics != null || checkSelfPermission(Manifest.permission.RECORD_AUDIO) != PackageManager.PERMISSION_GRANTED) return
        val m = Mics(this) { blocks: Array<FloatArray> ->
            val levels = blocks.map { (Mics.level(it) * 400).toInt().coerceAtMost(100) }
            val tones = blocks.map { Pitch.detect(it, Mics.RATE, 0.02f) }
            runOnUiThread {
                bars.forEachIndexed { i, bar -> bar.progress = levels[i] }
                val same = tones[0] != null && tones[0] == tones[1]
                if (same) micStatus.text = "Atención: los dos canales reciben la misma señal"
            }
        }
        if (m.start()) {
            mics = m
            micStatus.text = "Prueba de micrófonos: ${m.deviceName}. Canta en cada uno por separado."
        } else micStatus.text = "No se pudo abrir el micrófono"
    }

    override fun onPause() {
        mics?.stop()
        mics = null
        val edit = prefs().edit()
        fields.forEach { (key, e) -> edit.putString(key, if (key == "password") e.text.toString() else e.text.toString().trim()) }
        edit.putInt("difficulty", difficulty.selectedItemPosition).putBoolean("monitor", monitor.isChecked).apply()
        Nas.close()
        super.onPause()
    }
}
