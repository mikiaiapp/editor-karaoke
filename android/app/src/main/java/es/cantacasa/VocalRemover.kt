package es.cantacasa

import androidx.media3.common.C
import androidx.media3.common.audio.AudioProcessor
import androidx.media3.common.audio.BaseAudioProcessor
import java.nio.ByteBuffer

/**
 * Atenúa la voz restando un canal del otro (la voz suele ir en el centro) y devuelve los graves,
 * que también van centrados y se perderían.
 */
class CenterCancel(rate: Int) {
    private val alpha = (1 - Math.exp(-2 * Math.PI * 150 / rate)).toFloat()
    private var low = 0f
    private var bass = 0f

    fun process(left: Short, right: Short): Short {
        low += alpha * ((left + right) / 2f - low)
        bass += alpha * (low - bass)
        return ((left - right) / 2f + bass).toInt().coerceIn(-32768, 32767).toShort()
    }
}

class VocalRemover : BaseAudioProcessor() {
    /** Se puede cambiar con la canción en marcha. */
    @Volatile var enabled = false
    private var filter = CenterCancel(44100)

    // Solo tiene sentido en estéreo de 16 bits; el resto pasa sin tocar
    override fun onConfigure(format: AudioProcessor.AudioFormat) =
        if (format.channelCount == 2 && format.encoding == C.ENCODING_PCM_16BIT) {
            filter = CenterCancel(format.sampleRate)
            format
        } else AudioProcessor.AudioFormat.NOT_SET

    override fun queueInput(input: ByteBuffer) {
        // Con un bloque vacío la salida es el propio búfer de entrada y copiarlo sobre sí mismo falla
        if (!input.hasRemaining()) return
        val out = replaceOutputBuffer(input.remaining())
        if (!enabled) {
            out.put(input)
            out.flip()
            return
        }
        while (input.remaining() >= 4) {
            val s = filter.process(input.short, input.short)
            out.putShort(s).putShort(s)
        }
        out.flip()
    }
}
