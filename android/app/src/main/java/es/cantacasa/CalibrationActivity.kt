package es.cantacasa

import android.net.Uri
import android.os.Bundle
import android.os.Handler
import android.os.Looper
import android.os.SystemClock
import android.view.Gravity
import android.widget.LinearLayout
import android.widget.TextView
import androidx.media3.common.MediaItem
import androidx.media3.common.Player
import androidx.media3.exoplayer.ExoPlayer
import java.io.File
import java.nio.ByteBuffer
import java.nio.ByteOrder
import java.util.Collections
import kotlin.math.PI
import kotlin.math.abs
import kotlin.math.sin

private val CLICKS = (1..6).map { it * 1000.0 }

/** Emite pitidos por la tele y mide cuánto tardan en llegar por el micro, con el mismo reloj que al cantar. */
class CalibrationActivity : KeyboardActivity() {
    private lateinit var status: TextView
    private var audio: ExoPlayer? = null
    private var mics: Mics? = null
    private val handler = Handler(Looper.getMainLooper())
    private val heard = Collections.synchronizedList(mutableListOf<Double>())
    @Volatile private var clockMs = 0L
    @Volatile private var clockAt = 0L
    @Volatile private var playing = false

    private val tick = object : Runnable {
        override fun run() {
            val a = audio ?: return
            clockMs = a.currentPosition
            clockAt = SystemClock.elapsedRealtime()
            playing = a.isPlaying
            handler.postDelayed(this, 10)
        }
    }

    override fun onCreate(state: Bundle?) {
        super.onCreate(state)
        status = TextView(this).apply {
            textSize = 20f
            gravity = Gravity.CENTER
            text = "Sube el volumen y acerca un micrófono al altavoz de la tele.\nSonarán 6 pitidos."
            setPadding(0, 0, 0, dp(24))
        }
        val start = button("▶ Empezar") { start() }
        setContentView(LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            gravity = Gravity.CENTER
            background = gradientBackground()
            addView(status)
            addView(start, LinearLayout.LayoutParams(-2, -2))
            addView(button("← Volver") { finish() }, LinearLayout.LayoutParams(-2, -2).apply { topMargin = dp(12) })
        })
        start.requestFocus()
    }

    private fun start() {
        if (audio != null) return
        heard.clear()
        var noise = 0f
        var quietUntil = 0.0
        val m = Mics(this) { blocks ->
            if (!playing) return@Mics
            val end = (clockMs + SystemClock.elapsedRealtime() - clockAt).toDouble()
            for (i in 0 until Mics.BLOCK) {
                val level = maxOf(abs(blocks[0][i]), abs(blocks[1][i]))
                val time = end - (Mics.BLOCK - i) * 1000.0 / Mics.RATE
                // El primer tramo, sin pitidos, sirve para medir el ruido de la sala
                if (time < 800) noise = maxOf(noise, level)
                else if (time > quietUntil && level > maxOf(0.05f, noise * 2)) {
                    heard.add(time)
                    quietUntil = time + 500
                }
            }
        }
        if (!m.start()) {
            status.text = "No se pudo abrir el micrófono"
            return
        }
        mics = m
        status.text = "Escuchando..."
        audio = ExoPlayer.Builder(this).build().apply {
            setMediaItem(MediaItem.fromUri(Uri.fromFile(clickFile())))
            addListener(object : Player.Listener {
                override fun onPlaybackStateChanged(state: Int) { if (state == Player.STATE_ENDED) done() }
            })
            prepare()
            play()
        }
        handler.post(tick)
    }

    private fun done() {
        stop()
        val latency = estimateLatency(heard.toList(), CLICKS)
        status.text = if (latency == null)
            "No he oído bien los pitidos.\nSube el volumen, acerca el micrófono al altavoz y repite."
        else {
            prefs().edit().putString("latency", latency.toString()).apply()
            "Retardo medido y guardado: $latency ms"
        }
    }

    /** Siete segundos de silencio con un pitido de 100 ms en cada segundo del 1 al 6. */
    private fun clickFile(): File {
        val rate = Mics.RATE
        val samples = rate * 7
        val data = ByteBuffer.allocate(44 + samples * 2).order(ByteOrder.LITTLE_ENDIAN)
        data.put("RIFF".toByteArray()).putInt(36 + samples * 2).put("WAVEfmt ".toByteArray())
        data.putInt(16).putShort(1).putShort(1).putInt(rate).putInt(rate * 2).putShort(2).putShort(16)
        data.put("data".toByteArray()).putInt(samples * 2)
        for (i in 0 until samples) {
            val second = i / rate
            val beep = second in 1..6 && i % rate < rate / 10
            data.putShort(if (beep) (24000 * sin(2 * PI * 1000 * i / rate)).toInt().toShort() else 0)
        }
        return File(cacheDir, "clicks.wav").apply { writeBytes(data.array()) }
    }

    private fun stop() {
        playing = false
        handler.removeCallbacks(tick)
        mics?.stop()
        mics = null
        audio?.release()
        audio = null
    }

    override fun onStop() {
        stop()
        super.onStop()
    }
}
