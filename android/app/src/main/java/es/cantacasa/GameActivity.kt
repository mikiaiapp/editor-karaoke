package es.cantacasa

import android.Manifest
import android.content.Context
import android.content.Intent
import android.content.pm.PackageManager
import android.graphics.Color
import android.widget.Button
import android.widget.TextView
import android.graphics.BitmapFactory
import android.os.Bundle
import android.os.SystemClock
import android.view.Choreographer
import android.view.KeyEvent
import android.view.View
import android.view.WindowManager
import android.widget.FrameLayout
import android.widget.ImageView
import android.widget.LinearLayout
import android.view.Gravity
import androidx.media3.common.MediaItem
import androidx.media3.common.PlaybackException
import org.videolan.libvlc.util.VLCVideoLayout
import java.io.File
import androidx.media3.common.Player
import androidx.media3.exoplayer.ExoPlayer
import androidx.media3.exoplayer.source.DefaultMediaSourceFactory
import kotlin.concurrent.thread
import kotlin.math.abs

class GameActivity : KeyboardActivity(), Choreographer.FrameCallback {
    private lateinit var view: GameView
    private lateinit var backdrop: ImageView
    private lateinit var videoSurface: VLCVideoLayout
    private lateinit var beat: BeatView
    private var audio: ExoPlayer? = null
    private var video: Video? = null
    private var mics: Mics? = null
    private var videoGapMs = 0L
    private var endMs = Long.MAX_VALUE
    private var finished = false
    private var shortVersion = false
    private var song: Song? = null
    private val remover = VocalRemover()
    private val leveller = VolumeProcessor()
    private var menu: View? = null
    private var ownNow = false
    private var originalSound = ""
    private var instrumentalSound: String? = null
    private var phrases = emptyList<Pair<Double, Double>>()
    /** Milisegundos que se adelanta la letra respecto al audio en esta canción. */
    @Volatile private var offsetMs = 0L
    private var noticeUntil = 0L
    // Reloj de la canción para el hilo del micrófono
    @Volatile private var clockMs = 0L
    @Volatile private var clockAt = 0L
    @Volatile private var playing = false

    override fun onCreate(state: Bundle?) {
        super.onCreate(state)
        window.addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON)
        backdrop = ImageView(this).apply { scaleType = ImageView.ScaleType.CENTER_CROP }
        videoSurface = VLCVideoLayout(this)
        beat = BeatView(this).apply { visibility = View.GONE }
        view = GameView(this)
        setContentView(FrameLayout(this).apply {
            setBackgroundColor(0xFF1A0933.toInt())
            addView(backdrop)
            addView(videoSurface)
            addView(beat)
            addView(view)
        })
        val path = intent.getStringExtra("path")!!
        val folder = intent.getStringExtra("folder")!!
        thread {
            runCatching {
                val song = Song.parse(Song.decode(Nas.read(this, path))) ?: error("Fichero de canción no válido")
                val files = Nas.list(this, folder).filter { !it.isDir }.map { it.name }
                // Los nombres del .txt no siempre respetan mayúsculas
                fun find(vararg keys: String) = keys.firstNotNullOfOrNull { k ->
                    song.headers[k]?.let { n -> files.firstOrNull { it.equals(n, ignoreCase = true) } }
                }
                val ownVoices = intent.getBooleanExtra("own", false)
                // Si la canción trae pista instrumental se usa; si no, se filtra la voz del audio normal
                val instrumental = find("INSTRUMENTAL")
                val original = find("AUDIO", "MP3") ?: error("No se encuentra el audio")
                val image = find("BACKGROUND", "COVER")?.let { name ->
                    runCatching {
                        val bytes = Nas.read(this, join(folder, name))
                        val size = BitmapFactory.Options().apply { inJustDecodeBounds = true }
                        BitmapFactory.decodeByteArray(bytes, 0, bytes.size, size)
                        val opts = BitmapFactory.Options().apply { inSampleSize = maxOf(1, size.outWidth / 1920) }
                        BitmapFactory.decodeByteArray(bytes, 0, bytes.size, opts)
                    }.getOrNull()
                }
                // Ampliación para las franjas negras grabadas en algunos vídeos, medida en el NAS
                val zoom = find("VIDEO")?.let { name -> files.firstOrNull { it.equals("$name.zoom", ignoreCase = true) } }
                    ?.let { name -> runCatching { String(Nas.read(this, join(folder, name))).trim().toFloat() }.getOrNull() }
                    ?.coerceIn(1f, 2f) ?: 1f
                // Vale también para la pista instrumental, que sale del mismo audio
                val gain = readGain(this, folder, files, original)
                val clip = find("VIDEO")?.let { name ->
                    runCatching {
                        runOnUiThread { view.message = "Cargando vídeo..."; view.invalidate() }
                        VideoCache.get(this, join(folder, name))
                    }.getOrNull()
                }
                runOnUiThread {
                    if (!isDestroyed) {
                        backdrop.setImageBitmap(image)
                        videoSurface.scaleX = zoom
                        videoSurface.scaleY = zoom
                        leveller.db = gain
                        originalSound = join(folder, original)
                        instrumentalSound = instrumental?.let { join(folder, it) }
                        start(song, clip, ownVoices)
                    }
                }
            }.onFailure { e -> runOnUiThread { view.message = e.message ?: "Error"; view.invalidate() } }
        }
    }

    private fun player(path: String): ExoPlayer {
        // El filtro de voz está siempre puesto para poder activarlo a media canción
        return ExoPlayer.Builder(this, renderers(this, remover, leveller))
            .setMediaSourceFactory(DefaultMediaSourceFactory(NasDataSource.Factory(applicationContext)))
            .build().apply {
                setMediaItem(MediaItem.fromUri(Nas.uri(path)))
                volume = prefs().getFloat("musicVolume", 1f)
                prepare()
            }
    }

    private var retries = 0

    // Un corte de red no debe estropear la canción: se reconecta y sigue por donde iba
    private fun recover(error: PlaybackException) {
        if (retries++ >= 3) {
            view.message = "No se puede reproducir el audio (${error.errorCodeName})"
            return
        }
        view.message = "Reconectando..."
        thread {
            Nas.close()
            Thread.sleep(1000)
            runOnUiThread {
                if (!isDestroyed) audio?.let {
                    view.message = ""
                    it.prepare()
                    it.play()
                }
            }
        }
    }

    private fun sound() = instrumentalSound?.takeIf { ownNow } ?: originalSound

    private fun start(song: Song, clip: File?, own: Boolean) {
        this.song = song
        ownNow = own
        remover.enabled = own && instrumentalSound == null
        offsetMs = prefs().getInt("offset:" + intent.getStringExtra("path"), 0).toLong()
        val names = intent.getStringArrayExtra("names")!!
        val count = names.size
        val tolerance = 2 - prefs().getInt("difficulty", 0)
        val canRecord = checkSelfPermission(Manifest.permission.RECORD_AUDIO) == PackageManager.PERMISSION_GRANTED
        // Cada uno con su color; si coinciden, el segundo toma otro
        val colors = names.map { playerColor(it) }.toMutableList()
        if (colors.size == 2 && colors[0] == colors[1]) colors[1] = PLAYER_COLORS.first { it.second != colors[0] }.second
        val cut = if (intent.getBooleanExtra("short", false)) song.shortCut() else null
        val voices = if (count == 2 && !song.isDuet && intent.getBooleanExtra("duet", false)) splitForDuet(song.voices[0])
        else song.voices
        val shift = if (intent.getBooleanExtra("swap", false)) 1 else 0
        val both = song.isDuet && voices.size > 1 && intent.getBooleanExtra("both", false)
        val players = List(count) { i ->
            val voice = (i + shift) % voices.size
            // «Las dos voces»: cada cantante con las frases de las dos partes juntas (las comunes, una vez)
            val lines = (if (both) voices.flatten().distinctBy { it.start }.sortedBy { it.start } else voices[voice]).filter { cut == null || it.end <= cut }
            GameView.Player(names[i], lines, if (canRecord) Scorer(lines, tolerance) else null, colors[i], avatar(names[i]),
                if (song.isDuet && !both) song.singer(voice) else "")
        }
        view.song = song
        view.hold = (prefs().getString("latency", "150")!!.toDoubleOrNull() ?: 150.0) + 250
        view.lyricMode = intent.getIntExtra("lyrics", 0)
        view.segments = voices.flatMapIndexed { voice, lines ->
            lines.map { Triple(song.beatToMs(it.start.toDouble()), song.beatToMs(it.end.toDouble()), voice) }
        }
        view.players = players
        phrases = players.flatMap { it.lines }.map { song.beatToMs(it.start.toDouble()) to song.beatToMs(it.end.toDouble()) }
        view.message = ""

        val startMs = ((song.number("START") ?: 0.0) * 1000).toLong()
        endMs = minOf(
            song.number("END")?.toLong() ?: Long.MAX_VALUE,
            cut?.let { song.beatToMs(it.toDouble()).toLong() + 1500 } ?: Long.MAX_VALUE
        )
        shortVersion = cut != null
        videoGapMs = ((song.number("VIDEOGAP") ?: 0.0) * 1000).toLong()
        audio = player(sound()).apply {
            seekTo(startMs)
            addListener(object : Player.Listener {
                override fun onPlaybackStateChanged(state: Int) { if (state == Player.STATE_ENDED) finishSong() }
                override fun onPlayerError(error: PlaybackException) = recover(error)
            })
            play()
        }
        beat.tempo(song.number("BPM") ?: 120.0, song.number("GAP") ?: 0.0)
        beat.visibility = if (clip == null) View.VISIBLE else View.GONE
        video = clip?.let { file ->
            Video(this, videoSurface, file, maxOf(0, startMs + videoGapMs),
                onPicture = { backdrop.visibility = View.GONE },
                // Si no se puede reproducir se queda la imagen de fondo
                onError = {
                    videoSurface.visibility = View.GONE
                    backdrop.visibility = View.VISIBLE
                    beat.visibility = View.VISIBLE
                })
        }

        if (canRecord) {
            val latency = prefs().getString("latency", "150")!!.toLongOrNull() ?: 150
            val monitor = own && prefs().getBoolean("monitor", true)
            val voiced = BooleanArray(players.size)
            mics = Mics(this, monitor) { blocks ->
                if (!playing) return@Mics
                // Centro del bloque grabado, descontando el retardo del micrófono
                val now = clockMs + offsetMs + SystemClock.elapsedRealtime() - clockAt
                val beat = Math.floor(song.msToBeat(now - latency - Mics.BLOCK * 500.0 / Mics.RATE)).toInt()
                val tones = players.indices.map { Pitch.detect(blocks[it], Mics.RATE, if (voiced[it]) 0.012f else 0.02f) }
                tones.forEachIndexed { i, tone -> voiced[i] = tone != null }
                val waves = players.indices.map { i -> FloatArray(128) { blocks[i][it * (Mics.BLOCK / 128)] } }
                runOnUiThread {
                    players.forEachIndexed { i, p ->
                        p.wave = waves[i]
                        p.scorer?.feed(beat, tones[i])
                    }
                }
            }.takeIf { it.start() }
        }
        Choreographer.getInstance().postFrameCallback(this)
    }

    override fun doFrame(frameTimeNanos: Long) {
        val a = audio ?: return
        clockMs = a.currentPosition
        clockAt = SystemClock.elapsedRealtime()
        playing = a.isPlaying
        video?.follow(clockMs + videoGapMs, a.isPlaying)
        view.timeMs = (clockMs + offsetMs).toDouble()
        if (beat.visibility == View.VISIBLE) beat.move(clockMs.toDouble())
        // La duración del audio no se conoce hasta que carga
        val end = if (a.duration > 0) minOf(endMs, a.duration) else endMs
        view.remainingMs = if (end == Long.MAX_VALUE) null else (end - clockMs).coerceAtLeast(0)
        view.notice = when {
            SystemClock.elapsedRealtime() < noticeUntil -> "Letra %+.1f s".format(offsetMs / 1000.0)
            menu == null && skip() != null -> if (skip() == -1L) "Pulsa ▶ para terminar" else "Pulsa ▶ para saltar el instrumental"
            else -> ""
        }
        view.invalidate()
        if (clockMs >= endMs) finishSong()
        if (!finished) Choreographer.getInstance().postFrameCallback(this)
    }

    private fun finishSong() {
        if (finished) return
        finished = true
        release()
        val scores = view.players.mapNotNull { p -> p.scorer?.let { p.name to it.score } }
        val party = intent.getBooleanExtra("party", false)
        val outcomes = mutableListOf<Outcome>()
        var heading = "Fin de la canción"
        if (scores.isNotEmpty()) {
            val title = intent.getStringExtra("title")!!
            val path = intent.getStringExtra("path")!!
            val before = History.all(this)
            val previous = History.best(this, path, shortVersion)?.score ?: 0
            val now = System.currentTimeMillis()
            val difficulty = prefs().getInt("difficulty", 0)
            val results = scores.map { Result(now, it.first, title, path, it.second, difficulty, shortVersion) }
            History.add(this, results)
            ScoresBackup.sync(applicationContext)
            heading = (if (scores.maxOf { it.second } > previous) "¡Nuevo récord!  " else "") + title
            for (player in view.players) {
                val points = player.scorer?.breakdown() ?: continue
                val mine = before.filter { it.player == player.name }
                val last = mine.filter { it.path == path && it.short == shortVersion }.maxByOrNull { it.time }
                val extra = mutableListOf<String>()
                last?.let { extra.add("${"%+d".format(points.score - it.score)} que la última vez") }
                val result = results.first { it.player == player.name }
                (badges(mine + result) - badges(mine).toSet()).take(3).forEach { extra.add("Logro: $it") }
                outcomes.add(Outcome("${player.avatar} ${player.title}", player.color, points, extra))
            }
            setResult(RESULT_OK, Intent().putExtra("scores", scores.map { it.second }.toIntArray()))
        }
        showResults(heading, outcomes, party)
    }

    private fun showResults(heading: String, outcomes: List<Outcome>, party: Boolean) {
        val buttons = LinearLayout(this).apply { gravity = Gravity.CENTER }
        fun add(label: String, action: () -> Unit) = button(label, action).also {
            buttons.addView(it, LinearLayout.LayoutParams(-2, -2).apply { marginStart = dp(12) })
        }
        if (!party) {
            add("🔁 Repetir") { recreate() }
            add("🎲 Siguiente al azar") { nextSong() }
        }
        // El foco empieza en salir: un OK que llegue tarde no reinicia la canción
        val leave = add(if (party) "Continuar" else "Volver") { finish() }
        val root = view.parent as FrameLayout
        root.addView(ResultsView(this, heading, outcomes))
        root.addView(buttons, FrameLayout.LayoutParams(-1, -2, Gravity.BOTTOM).apply { bottomMargin = dp(24) })
        // Los confetis siguen por encima del resumen
        root.addView(ConfettiView(this))
        leave.requestFocus()
    }

    private fun nextSong() {
        val song = Library.load(this).filter { it.path != intent.getStringExtra("path") }.randomOrNull() ?: return finish()
        startActivity(Intent(intent).putExtra("path", song.path).putExtra("folder", song.folder)
            .putExtra("title", "${song.artist} - ${song.title}"))
        finish()
    }

    private fun skip(): Long? {
        val a = audio ?: return null
        val end = if (a.duration > 0) minOf(endMs, a.duration) else endMs.takeIf { it != Long.MAX_VALUE }
        return skipTarget(phrases, (clockMs + offsetMs).toDouble(), end?.let { (it + offsetMs).toDouble() })
    }

    private fun jump() {
        val target = skip() ?: return
        if (target < 0) return finishSong()
        val position = maxOf(0, target - offsetMs)
        audio?.seekTo(position)
        video?.seek(position + videoGapMs)
    }

    private fun shift(step: Int) {
        offsetMs = (offsetMs + step).coerceIn(-10000, 10000)
        prefs().edit().putInt("offset:" + intent.getStringExtra("path"), offsetMs.toInt()).apply()
        noticeUntil = SystemClock.elapsedRealtime() + 2000
    }

    private fun changeVoice() {
        val a = audio ?: return
        ownNow = !ownNow
        val instrumental = instrumentalSound
        if (instrumental != null) a.setMediaItem(MediaItem.fromUri(Nas.uri(sound())), a.currentPosition)
        else remover.enabled = ownNow
        mics?.monitor = ownNow && prefs().getBoolean("monitor", true)
    }

    private fun openMenu() {
        val a = audio ?: return
        if (menu != null || finished) return
        a.pause()
        val panel = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            gravity = Gravity.CENTER
            setBackgroundColor(0xE60D052D.toInt())
        }
        fun row() = LinearLayout(this).apply { gravity = Gravity.CENTER }.also {
            panel.addView(it, LinearLayout.LayoutParams(-1, -2).apply { topMargin = dp(10) })
        }
        fun LinearLayout.key(label: String, action: () -> Unit) = button(label, action).also {
            addView(it, LinearLayout.LayoutParams(-2, -2).apply { marginStart = dp(10) })
        }
        fun LinearLayout.caption(value: String) = TextView(this@GameActivity).apply {
            text = value
            textSize = 18f
            setTextColor(Color.WHITE)
            minWidth = dp(170)
            gravity = Gravity.CENTER
        }.also { addView(it) }

        val first = row()
        val resume = first.key("▶ Continuar") { closeMenu() }
        first.key("🔁 Reiniciar") { recreate() }
        fun voiceLabel() = if (ownNow) "🎤 Se oyen: nuestras voces" else "🎤 Se oye: voz original"
        lateinit var voice: Button
        voice = row().key(voiceLabel()) {
            changeVoice()
            voice.text = voiceLabel()
        }
        // Volúmenes en pasos del 10 %
        fun volume(name: String, key: String, apply: (Float) -> Unit) {
            val line = row()
            var level = Math.round(prefs().getFloat(key, 1f) * 10)
            lateinit var value: TextView
            fun change(step: Int) {
                level = (level + step).coerceIn(0, 10)
                prefs().edit().putFloat(key, level / 10f).apply()
                apply(level / 10f)
                value.text = "$name: ${level * 10} %"
            }
            line.key("−") { change(-1) }
            value = line.caption("$name: ${level * 10} %")
            line.key("+") { change(1) }
        }
        volume("Música", "musicVolume") { audio?.volume = it }
        volume("Micros", "micVolume") { mics?.volume = it }
        val sync = row()
        lateinit var shifted: TextView
        fun shiftLabel() = "Letra %+.1f s".format(offsetMs / 1000.0)
        sync.key("◀ Más tarde") { shift(-100); shifted.text = shiftLabel() }
        shifted = sync.caption(shiftLabel())
        sync.key("Antes ▶") { shift(100); shifted.text = shiftLabel() }
        val last = row()
        if (skip() != null) last.key("⏭ Saltar") { closeMenu(); jump() }
        last.key("✏️ Letra mala") { badLyrics() }
        last.key("🏁 Terminar y puntuar") { closeMenu(); finishSong() }
        last.key("✖ Salir") { finish() }

        menu = panel
        (view.parent as FrameLayout).addView(panel)
        resume.requestFocus()
    }

    /** «Letra mala»: manda la canción a la cola de edición de la web (lista «por revisar») sin interrumpir la fiesta. */
    private fun badLyrics() {
        val path = intent.getStringExtra("path") ?: return
        val title = intent.getStringExtra("title").orEmpty()
        val player = intent.getStringArrayExtra("names")?.firstOrNull().orEmpty()
        kotlin.concurrent.thread {
            val result = runCatching {
                val note = org.json.JSONObject().put("time", System.currentTimeMillis()).put("player", player).put("path", path)
                    .put("title", title.substringAfter(" - ", title)).put("artist", title.substringBefore(" - ", "")).put("note", "letra mala (marcada cantando)")
                Nas.write(this, "_cola_edicion_${System.currentTimeMillis()}-${(1000..9999).random()}.json", note.toString().toByteArray(Charsets.UTF_8))
            }
            runOnUiThread {
                android.widget.Toast.makeText(this, if (result.isSuccess) "Letra mala anotada: irá a la cola de edición" else "No se pudo anotar (¿permiso de escritura en el NAS?)", android.widget.Toast.LENGTH_LONG).show()
            }
        }
    }

    private fun closeMenu() {
        val panel = menu ?: return
        (view.parent as FrameLayout).removeView(panel)
        menu = null
        audio?.play()
    }

    @Deprecated("Deprecated in Java")
    override fun onBackPressed() {
        if (menu != null) closeMenu() else {
            @Suppress("DEPRECATION")
            super.onBackPressed()
        }
    }

    override fun onKeyDown(code: Int, event: KeyEvent): Boolean {
        if (finished || audio == null) return super.onKeyDown(code, event)
        if (code == KeyEvent.KEYCODE_MEDIA_PLAY_PAUSE) {
            if (menu == null) openMenu() else closeMenu()
            return true
        }
        if (menu != null) return super.onKeyDown(code, event)
        when (code) {
            KeyEvent.KEYCODE_DPAD_CENTER, KeyEvent.KEYCODE_ENTER, KeyEvent.KEYCODE_SPACE, KeyEvent.KEYCODE_MENU -> openMenu()
            KeyEvent.KEYCODE_DPAD_RIGHT, KeyEvent.KEYCODE_MEDIA_NEXT -> jump()
            KeyEvent.KEYCODE_DPAD_UP -> shift(100)
            KeyEvent.KEYCODE_DPAD_DOWN -> shift(-100)
            else -> return super.onKeyDown(code, event)
        }
        return true
    }

    private fun release() {
        playing = false
        Choreographer.getInstance().removeFrameCallback(this)
        mics?.stop()
        mics = null
        audio?.release()
        audio = null
        video?.release()
        video = null
    }

    override fun onStop() {
        super.onStop()
        // Al volver se encuentra el menú, con «Continuar»
        openMenu()
        audio?.pause()
        video?.pause()
    }

    override fun onDestroy() {
        release()
        super.onDestroy()
    }
}
