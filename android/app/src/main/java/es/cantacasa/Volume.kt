package es.cantacasa

import android.content.Context
import androidx.media3.common.C
import androidx.media3.common.audio.AudioProcessor
import androidx.media3.common.audio.BaseAudioProcessor
import androidx.media3.exoplayer.DefaultRenderersFactory
import androidx.media3.exoplayer.audio.AudioSink
import androidx.media3.exoplayer.audio.DefaultAudioSink
import java.nio.ByteBuffer

/** Sube o baja el volumen los dB indicados; si un pico fuera a saturar, lo contiene y luego suelta poco a poco. */
class Leveller(db: Float, rate: Int) {
    private val gain = Math.pow(10.0, db / 20.0).toFloat()
    private val release = (1 - Math.exp(-1 / (0.2 * rate))).toFloat()
    private var reduction = 1f

    /** Factor para un instante cuyo canal más fuerte vale [peak]. */
    fun factor(peak: Int): Float {
        reduction += (1 - reduction) * release
        if (peak * gain * reduction > LIMIT) reduction = LIMIT / (peak * gain)
        return gain * reduction
    }

    private companion object { const val LIMIT = 32000f }
}

class VolumeProcessor : BaseAudioProcessor() {
    /** Ajuste de la canción, medido en el NAS. */
    @Volatile var db = 0f
    private var leveller: Leveller? = null
    private var applied = 0f
    private var rate = 44100
    private var channels = 2

    override fun onConfigure(format: AudioProcessor.AudioFormat) =
        if (format.encoding == C.ENCODING_PCM_16BIT) {
            rate = format.sampleRate
            channels = format.channelCount
            leveller = null
            format
        } else AudioProcessor.AudioFormat.NOT_SET

    override fun queueInput(input: ByteBuffer) {
        if (!input.hasRemaining()) return
        val out = replaceOutputBuffer(input.remaining())
        val wanted = db
        if (wanted == 0f) {
            out.put(input)
            out.flip()
            return
        }
        val current = leveller?.takeIf { applied == wanted } ?: Leveller(wanted, rate).also {
            leveller = it
            applied = wanted
        }
        val frame = ShortArray(channels)
        while (input.remaining() >= channels * 2) {
            var peak = 0
            for (i in frame.indices) {
                frame[i] = input.short
                peak = maxOf(peak, Math.abs(frame[i].toInt()))
            }
            val factor = current.factor(peak)
            for (sample in frame) out.putShort((sample * factor).toInt().coerceIn(-32768, 32767).toShort())
        }
        out.flip()
    }
}

/** Reproductor de audio que pasa el sonido por los filtros dados. */
fun renderers(context: Context, vararg processors: AudioProcessor) = object : DefaultRenderersFactory(context) {
    override fun buildAudioSink(context: Context, float: Boolean, params: Boolean): AudioSink =
        DefaultAudioSink.Builder(context).setAudioProcessors(arrayOf(*processors)).build()
}

/** Ajuste anotado junto al audio de la canción; 0 si el NAS aún no lo ha medido. */
fun readGain(context: Context, folder: String, files: List<String>, audio: String): Float {
    val name = files.firstOrNull { it.equals("$audio.gain", ignoreCase = true) } ?: return 0f
    return runCatching { String(Nas.read(context, join(folder, name))).trim().toFloat() }.getOrNull()
        ?.takeIf { it.isFinite() }?.coerceIn(-15f, 15f) ?: 0f
}
