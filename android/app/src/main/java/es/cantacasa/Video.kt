package es.cantacasa

import android.content.Context
import android.net.Uri
import android.os.SystemClock
import org.videolan.libvlc.LibVLC
import org.videolan.libvlc.Media
import org.videolan.libvlc.MediaPlayer
import org.videolan.libvlc.util.VLCVideoLayout
import java.io.File
import kotlin.math.abs

/** Vídeo mudo con el motor de VLC, que sí reproduce los XviD antiguos, siguiendo al audio. */
class Video(
    context: Context,
    layout: VLCVideoLayout,
    file: File,
    startMs: Long,
    onPicture: () -> Unit,
    onError: () -> Unit
) {
    private val vlc = LibVLC(context, arrayListOf("--no-audio", "--no-spu"))
    private val player = MediaPlayer(vlc)
    private var seekedAt = 0L
    private var started = false

    init {
        player.attachViews(layout, null, false, false)
        // Ocupa todo lo posible sin recortar ni deformar; si no es 16:9 quedan franjas
        player.videoScale = MediaPlayer.ScaleType.SURFACE_BEST_FIT
        player.setEventListener { event ->
            if (event.type == MediaPlayer.Event.Vout && event.voutCount > 0) {
                // Se repite al conocerse el tamaño del vídeo
                player.videoScale = MediaPlayer.ScaleType.SURFACE_BEST_FIT
                onPicture()
            }
            if (event.type == MediaPlayer.Event.EncounteredError) onError()
        }
        val media = Media(vlc, Uri.fromFile(file))
        // Por programa hasta 720 p (arranca antes que con el chip del aparato); en HD (p. ej. 1080 p de YouTube) solo el chip va fluido. Los AVI antiguos, siempre por programa
        val height = runCatching {
            media.parse()
            (0 until media.trackCount).map { media.getTrack(it) }.filterIsInstance<org.videolan.libvlc.interfaces.IMedia.VideoTrack>().maxOfOrNull { it.height } ?: 0
        }.getOrDefault(0)
        val hardware = context.prefs().getBoolean("video_hw", false) || height > 720
        media.setHWDecoderEnabled(hardware && !file.name.endsWith(".avi", ignoreCase = true), false)
        media.addOption(":start-time=${startMs / 1000.0}")
        player.media = media
        media.release()
    }

    /** Llamar en cada fotograma con el instante de vídeo que toca. */
    fun follow(target: Long, playing: Boolean) {
        if (target < 0 || !playing) {
            if (player.isPlaying) player.pause()
            return
        }
        if (!player.isPlaying) {
            val now = SystemClock.elapsedRealtime()
            // play() tarda en surtir efecto; no se repite en cada fotograma
            if (!started || now - seekedAt > 500) {
                started = true
                seekedAt = now
                player.play()
            }
            return
        }
        val drift = target - player.time
        val now = SystemClock.elapsedRealtime()
        if (abs(drift) > 3000 && now - seekedAt > 10000) {
            seekedAt = now
            player.time = target
            return
        }
        val wanted = if (drift > 400) 1.05f else if (drift < -400) 0.95f else if (abs(drift) < 120) 1f else player.rate
        if (wanted != player.rate) player.rate = wanted
    }

    fun seek(target: Long) {
        seekedAt = SystemClock.elapsedRealtime()
        player.time = maxOf(0, target)
    }

    fun pause() {
        if (player.isPlaying) player.pause()
    }

    fun release() {
        player.setEventListener(null)
        player.stop()
        player.detachViews()
        player.release()
        vlc.release()
    }
}
