package es.cantacasa

import android.content.Context
import android.os.Handler
import android.os.Looper
import androidx.media3.common.MediaItem
import androidx.media3.exoplayer.DefaultLoadControl
import androidx.media3.exoplayer.ExoPlayer
import androidx.media3.exoplayer.source.DefaultMediaSourceFactory
import kotlin.concurrent.thread

/** Hace sonar 20 segundos del estribillo de la canción sobre la que se detiene la selección. */
class Preview private constructor(private val context: Context) {
    companion object {
        private var shared: Preview? = null
        /** Uno solo para toda la app: así no se corta al pasar de la lista a la canción. */
        fun of(context: Context) = shared ?: Preview(context.applicationContext).also { shared = it }
    }

    private var playing = ""
    private val stopper = Runnable { stop() }

    private val handler = Handler(Looper.getMainLooper())
    private var player: ExoPlayer? = null
    // Cambia en cada selección, para descartar lo que llegue tarde
    @Volatile private var current = 0

    fun schedule(song: SongEntry, delay: Long = 350) {
        handler.removeCallbacks(stopper)
        if (playing == song.path) return
        stop()
        playing = song.path
        val id = current
        // Solo si la selección se queda quieta un momento
        handler.postDelayed({ load(song, id) }, delay)
    }

    private fun load(song: SongEntry, id: Int) {
        thread {
            runCatching {
                val parsed = Song.parse(Song.decode(Nas.read(context, song.path))) ?: return@thread
                val wanted = parsed.headers["AUDIO"] ?: parsed.headers["MP3"] ?: return@thread
                val files = Nas.list(context, song.folder).map { it.name }
                val file = files.firstOrNull { it.equals(wanted, ignoreCase = true) } ?: return@thread
                val gain = readGain(context, song.folder, files, file)
                // Unos segundos antes, para oír cómo se entra en el estribillo
                val start = (parsed.previewStartMs().toLong() - 5000).coerceAtLeast(0)
                handler.post { if (id == current) play(join(song.folder, file), start, gain) }
            }
        }
    }

    private fun play(path: String, start: Long, gain: Float) {
        // Suena en cuanto hay un cuarto de segundo cargado
        val quick = DefaultLoadControl.Builder().setBufferDurationsMs(5000, 20000, 250, 500).build()
        val leveller = VolumeProcessor().apply { db = gain }
        player = ExoPlayer.Builder(context, renderers(context, leveller))
            .setLoadControl(quick)
            .setMediaSourceFactory(DefaultMediaSourceFactory(NasDataSource.Factory(context)))
            .build().apply {
                setMediaItem(MediaItem.fromUri(Nas.uri(path)), start)
                volume = 0.7f
                prepare()
                play()
            }
        val id = current
        handler.postDelayed({ if (id == current) stop() }, 30000)
    }

    /** Para dentro de un momento, salvo que otra pantalla pida seguir con la misma canción. */
    fun stopSoon() {
        handler.postDelayed(stopper, 700)
    }

    fun stop() {
        playing = ""
        current++
        handler.removeCallbacksAndMessages(null)
        player?.release()
        player = null
    }
}
