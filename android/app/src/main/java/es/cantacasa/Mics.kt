package es.cantacasa

import android.annotation.SuppressLint
import android.content.Context
import android.media.AudioAttributes
import android.media.AudioDeviceInfo
import android.media.AudioFormat
import android.media.AudioManager
import android.media.AudioRecord
import android.media.AudioTrack
import android.media.MediaRecorder
import android.os.Build
import android.os.Process
import java.util.concurrent.ArrayBlockingQueue
import java.util.concurrent.ThreadPoolExecutor
import java.util.concurrent.TimeUnit
import kotlin.math.sqrt

/** Captura el receptor USB en estéreo: canal izquierdo micro 1, canal derecho micro 2. */
class Mics(
    private val context: Context,
    monitor: Boolean = false,
    private val onBlock: (Array<FloatArray>) -> Unit
) {
    @Volatile private var running = false
    @Volatile var monitor = monitor
    /** Volumen con el que salen los micros por la tele. */
    @Volatile var volume = context.prefs().getFloat("micVolume", 1f)
    /** Amplificación por programa: sube la señal que se puntúa, se dibuja y se oye. */
    @Volatile var gain = context.prefs().getInt("gain", 2)
    private var thread: Thread? = null
    var deviceName = "ninguno"
        private set

    @SuppressLint("MissingPermission")
    fun start(): Boolean {
        val usb = context.getSystemService(AudioManager::class.java).getDevices(AudioManager.GET_DEVICES_INPUTS)
            .firstOrNull { it.type == AudioDeviceInfo.TYPE_USB_DEVICE || it.type == AudioDeviceInfo.TYPE_USB_HEADSET }
        val format = AudioFormat.Builder().setSampleRate(RATE).setEncoding(AudioFormat.ENCODING_PCM_16BIT)
            .setChannelMask(AudioFormat.CHANNEL_IN_STEREO).build()
        val min = AudioRecord.getMinBufferSize(RATE, AudioFormat.CHANNEL_IN_STEREO, AudioFormat.ENCODING_PCM_16BIT)
        val record = runCatching {
            AudioRecord.Builder().setAudioSource(
                    if (monitor && Build.VERSION.SDK_INT >= 29) MediaRecorder.AudioSource.VOICE_PERFORMANCE
                    else MediaRecorder.AudioSource.VOICE_RECOGNITION
                )
                .setAudioFormat(format).setBufferSizeInBytes(maxOf(min, BLOCK * 8)).build()
        }.getOrNull() ?: return false
        if (record.state != AudioRecord.STATE_INITIALIZED) {
            record.release()
            return false
        }
        if (usb != null) {
            record.preferredDevice = usb
            deviceName = usb.productName.toString()
        } else deviceName = "micrófono por defecto"
        running = true
        record.startRecording()
        val analysis = ThreadPoolExecutor(1, 1, 0, TimeUnit.SECONDS, ArrayBlockingQueue(1), ThreadPoolExecutor.DiscardOldestPolicy())
        thread = Thread {
            Process.setThreadPriority(Process.THREAD_PRIORITY_URGENT_AUDIO)
            val raw = ShortArray(CHUNK * 2)
            val block = Array(2) { FloatArray(BLOCK) }
            var filled = 0
            val mix = ShortArray(CHUNK * 2)
            var speaker: AudioTrack? = null
            while (running) {
                if (monitor && speaker == null) speaker = runCatching { speaker() }.getOrNull()
                if (record.read(raw, 0, raw.size) != raw.size) break
                val g = gain
                for (i in raw.indices) raw[i] = (raw[i] * g).coerceIn(-32768, 32767).toShort()
                if (speaker != null && monitor) {
                    speaker.setVolume(volume)
                    for (i in 0 until CHUNK) {
                        val s = (raw[i * 2] + raw[i * 2 + 1]).coerceIn(-32768, 32767).toShort()
                        mix[i * 2] = s
                        mix[i * 2 + 1] = s
                    }
                    // Sin bloquear: si la salida va retrasada se descarta en vez de acumular retardo
                    speaker.write(mix, 0, mix.size, AudioTrack.WRITE_NON_BLOCKING)
                }
                for (i in 0 until CHUNK) for (c in 0..1) block[c][filled + i] = raw[i * 2 + c] / 32768f
                filled += CHUNK
                if (filled == BLOCK) {
                    val copy = Array(2) { block[it].copyOf() }
                    analysis.execute { onBlock(copy) }
                    // Ventanas solapadas a la mitad: la voz llega antes a la pantalla
                    for (c in 0..1) block[c].copyInto(block[c], 0, BLOCK / 2, BLOCK)
                    filled = BLOCK / 2
                }
            }
            analysis.shutdown()
            speaker?.release()
            record.stop()
            record.release()
        }.also { it.start() }
        return true
    }

    private fun speaker(): AudioTrack {
        val format = AudioFormat.Builder().setSampleRate(RATE).setEncoding(AudioFormat.ENCODING_PCM_16BIT)
            .setChannelMask(AudioFormat.CHANNEL_OUT_STEREO).build()
        val min = AudioTrack.getMinBufferSize(RATE, AudioFormat.CHANNEL_OUT_STEREO, AudioFormat.ENCODING_PCM_16BIT)
        return AudioTrack.Builder()
            .setAudioAttributes(AudioAttributes.Builder().setUsage(AudioAttributes.USAGE_MEDIA).build())
            .setAudioFormat(format).setBufferSizeInBytes(min)
            .setPerformanceMode(AudioTrack.PERFORMANCE_MODE_LOW_LATENCY).build()
            .apply {
                // Cola de salida mínima: cada muestra en espera es retardo que se oye
                setBufferSizeInFrames(CHUNK * 4)
                play()
            }
    }

    fun stop() {
        running = false
        thread?.join(500)
        thread = null
    }

    companion object {
        const val RATE = 48000
        const val BLOCK = 2048
        const val CHUNK = 128
        fun level(samples: FloatArray) = sqrt(samples.fold(0f) { a, s -> a + s * s } / samples.size)
    }
}
