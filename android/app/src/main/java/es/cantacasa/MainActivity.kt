package es.cantacasa

import android.app.Activity
import android.content.ActivityNotFoundException
import android.speech.RecognizerIntent
import android.app.AlertDialog
import android.content.Intent
import android.graphics.Color
import android.widget.Button
import android.widget.AdapterView
import android.view.View
import android.os.Bundle
import android.text.Editable
import android.text.TextWatcher
import android.graphics.drawable.ColorDrawable
import android.graphics.drawable.StateListDrawable
import android.view.Gravity
import android.view.KeyEvent
import android.widget.GridView
import android.widget.FrameLayout
import android.widget.EditText
import android.view.inputmethod.InputMethodManager
import android.widget.LinearLayout
import android.widget.TextView
import android.widget.Toast
import android.view.WindowManager
import kotlin.concurrent.thread

private const val DICTATE = 7

class MainActivity : Activity() {
    private var songs = emptyList<SongEntry>()
    /** 0 todas, 1 solo simples, 2 solo dúos. */
    private var kind = 0
    private var shown = emptyList<SongEntry>()
    private var scanning = false
    private var letter = ""
    private var byTitle = false
    private var artistView = false
    /** Artista abierto; null en la lista de artistas. */
    private var artist: String? = null
    private var artists = emptyList<Pair<String, List<SongEntry>>>()
    private var artistPosition = 0
    private val preview by lazy { Preview.of(this) }
    private var browsing = false
    /** Días que abarca el filtro de novedades; 0 si está quitado. */
    private var newDays = 0
    private var songList = 0
    private var theme0 = 0
    private var marked = emptySet<String>()
    private lateinit var search: EditText
    private lateinit var status: TextView
    private lateinit var list: GridView

    override fun onCreate(state: Bundle?) {
        super.onCreate(state)
        theme0 = prefs().getInt("look", 0)
        val root = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(dp(24), dp(16), dp(24), dp(16))
            clipChildren = false
        }
        val bar = LinearLayout(this).apply { gravity = Gravity.CENTER_VERTICAL }
        // Logo y nombre completo, como en la web: «UltraStar» en blanco y «Miki» en amarillo
        bar.addView(android.widget.ImageView(this).apply {
            setImageResource(R.drawable.icon)
            scaleType = android.widget.ImageView.ScaleType.FIT_CENTER
        }, LinearLayout.LayoutParams(dp(44), dp(44)).apply { marginEnd = dp(10) })
        bar.addView(TextView(this).apply {
            text = android.text.SpannableString("UltraStar Miki").apply {
                setSpan(android.text.style.ForegroundColorSpan(Color.WHITE), 0, 9, 0)
                setSpan(android.text.style.ForegroundColorSpan(YELLOW), 10, 14, 0)
                setSpan(android.text.style.StyleSpan(android.graphics.Typeface.BOLD), 0, 14, 0)
            }
            textSize = 24f
            setPadding(0, 0, dp(16), 0)
        })
        search = EditText(this).apply {
            hint = "Artista, título, género, idioma o año"
            isSingleLine = true
            background = null
            showSoftInputOnFocus = false
            setPadding(dp(8), dp(4), dp(14), dp(4))
            setOnClickListener { askInput() }
        }
        bar.addView(View(this), LinearLayout.LayoutParams(0, 1, 1f))
        fun add(label: String, action: () -> Unit) = bar.addView(
            button(label, action), LinearLayout.LayoutParams(-2, -2).apply { marginStart = dp(8) }
        )
        add("🎲 Al azar") { shown.randomOrNull()?.let(::choose) }
        add("🎉 Fiesta") { startActivity(Intent(this, PartyActivity::class.java)) }
        add("🏆 Puntos") { startActivity(Intent(this, HistoryActivity::class.java)) }
        add("🔄") { scan() }
        add("⚙ Ajustes") { startActivity(Intent(this, SettingsActivity::class.java)) }
        status = TextView(this).apply { setPadding(0, dp(6), 0, dp(6)) }
        list = GridView(this).apply {
            numColumns = 5
            // con margen interior la cuadrícula recorta y no pinta sobre la línea del total
            setPadding(dp(6), dp(8), dp(6), dp(8))
            horizontalSpacing = dp(12)
            verticalSpacing = dp(12)
            selector = StateListDrawable().apply {
                addState(intArrayOf(android.R.attr.state_focused), rounded(0, YELLOW))
                addState(intArrayOf(), ColorDrawable(0))
            }
            setDrawSelectorOnTop(true)
        }
        val letters = LinearLayout(this)
        val buttons = mutableListOf<Button>()
        for (value in listOf("Todas", "#") + ('A'..'N').map { it.toString() } + "Ñ" + ('O'..'Z').map { it.toString() }) {
            val key = button(value) {}.apply {
                textSize = 14f
                minWidth = 0
                minimumWidth = 0
                setPadding(0, 0, 0, 0)
            }
            key.setOnClickListener {
                letter = if (value == "Todas") "" else value
                artist = null
                buttons.forEach { it.setTextColor(if (it === key) YELLOW else Color.WHITE) }
                filter()
            }
            buttons.add(key)
            letters.addView(key, LinearLayout.LayoutParams(0, dp(36), if (value == "Todas") 2.5f else 1f).apply { marginStart = dp(2) })
        }
        val filters = LinearLayout(this)
        val order = button("Orden: artista") {}
        order.setOnClickListener {
            byTitle = !byTitle
            order.text = if (byTitle) "Orden: título" else "Orden: artista"
            artist = null
            filter()
        }
        filters.addView(order, LinearLayout.LayoutParams(-2, dp(36)).apply { marginEnd = dp(8) })
        val performers = button("👤 Artistas") {}
        performers.setOnClickListener {
            artistView = !artistView
            performers.setTextColor(if (artistView) YELLOW else Color.WHITE)
            artist = null
            filter()
        }
        filters.addView(performers, LinearLayout.LayoutParams(-2, dp(36)).apply { marginEnd = dp(8) })
        val news = button("Novedades") {}
        news.setOnClickListener {
            val options = arrayOf("Todas las canciones", "Último día", "Última semana", "Último mes")
            AlertDialog.Builder(this)
                .setTitle("Novedades")
                .setItems(options) { _, i ->
                    newDays = intArrayOf(0, 1, 7, 30)[i]
                    news.text = if (i == 0) "Novedades" else options[i]
                    news.setTextColor(if (i == 0) Color.WHITE else YELLOW)
                    artist = null
                    filter()
                }.showWithKeys()
        }
        filters.addView(news, LinearLayout.LayoutParams(-2, dp(36)).apply { marginEnd = dp(8) })
        val kindButton = button("Simples y dúos") {}
        kindButton.setOnClickListener {
            val options = arrayOf("Todas (simples y dúos)", "🎤 Solo simples", "👥 Solo dúos")
            AlertDialog.Builder(this)
                .setTitle("Tipo de canción")
                .setItems(options) { _, i ->
                    kind = i
                    kindButton.text = if (i == 0) "Simples y dúos" else options[i]
                    kindButton.setTextColor(if (i == 0) Color.WHITE else YELLOW)
                    artist = null
                    filter()
                }.showWithKeys()
        }
        filters.addView(kindButton, LinearLayout.LayoutParams(-2, dp(36)).apply { marginEnd = dp(8) })
        val lists = button("📋 Listas") {}
        lists.setOnClickListener {
            AlertDialog.Builder(this)
                .setTitle("Listas (para marcar favoritas, mantén pulsado OK sobre una canción)")
                .setItems(SONG_LISTS.toTypedArray()) { _, i ->
                    songList = i
                    lists.text = if (i == 0) "📋 Listas" else SONG_LISTS[i]
                    lists.setTextColor(if (i == 0) Color.WHITE else YELLOW)
                    artist = null
                    filter()
                }.showWithKeys()
        }
        filters.addView(lists, LinearLayout.LayoutParams(-2, dp(36)))
        // El icono 🎤 también recibe el foco del mando (es pulsable): el marco se pinta con el foco en cualquiera de los dos
        val mic = TextView(this).apply {
            text = "🎤"
            textSize = 18f
            setPadding(dp(12), 0, dp(4), 0)
            gravity = Gravity.CENTER_VERTICAL
            isFocusable = true
            setOnClickListener { askInput() }
        }
        val box = LinearLayout(this).apply {
            gravity = Gravity.CENTER_VERTICAL
            background = rounded(0x33FFFFFF)
            addView(mic)
            addView(search, LinearLayout.LayoutParams(0, -1, 1f))
        }
        val ring = { focused: Boolean ->
            // Con el foco, el mismo marco amarillo y fondo que el resto de botones
            box.background = if (focused) rounded(0xFFD81B60.toInt(), YELLOW).apply { setStroke(dp(5), YELLOW) } else rounded(0x33FFFFFF)
        }
        search.setOnFocusChangeListener { _, focused -> ring(focused || mic.isFocused) }
        mic.setOnFocusChangeListener { _, focused -> ring(focused || search.isFocused) }
        filters.addView(box, LinearLayout.LayoutParams(0, dp(36), 1f).apply { marginStart = dp(8) })
        root.addView(bar)
        root.addView(letters, LinearLayout.LayoutParams(-1, -2).apply { topMargin = dp(8) })
        root.addView(filters, LinearLayout.LayoutParams(-1, -2).apply { topMargin = dp(6) })
        root.addView(status)
        root.addView(list, LinearLayout.LayoutParams(-1, 0, 1f))
        setContentView(FrameLayout(this).apply {
            background = gradientBackground()
            addView(NotesView(context))
            addView(root)
        })
        list.setOnItemClickListener { _, _, i, _ ->
            if (showingArtists()) open(artists[i].first) else choose(shown[i])
        }
        list.setOnItemLongClickListener { _, _, i, _ ->
            if (showingArtists()) false
            else {
                preview.stop()
                songMenu(shown[i])
                true
            }
        }
        list.onItemSelectedListener = object : AdapterView.OnItemSelectedListener {
            override fun onItemSelected(parent: AdapterView<*>?, view: View?, position: Int, id: Long) {
                // Solo cuando se navega a propósito, no al abrir la app o al redibujar la lista
                if (browsing && list.hasFocus() && !showingArtists() && prefs().getBoolean("preview", true))
                    shown.getOrNull(position)?.let(preview::schedule)
                else preview.stop()
                enlarge(view.takeIf { list.hasFocus() })
            }
            override fun onNothingSelected(parent: AdapterView<*>?) = preview.stop()
        }
        list.onFocusChangeListener = View.OnFocusChangeListener { _, focused ->
            if (!focused) preview.stop()
            enlarge(list.selectedView.takeIf { focused })
        }
        search.addTextChangedListener(object : TextWatcher {
            override fun afterTextChanged(s: Editable?) {
                artist = null
                filter()
            }
            override fun beforeTextChanged(s: CharSequence?, a: Int, b: Int, c: Int) {}
            override fun onTextChanged(s: CharSequence?, a: Int, b: Int, c: Int) {}
        })
        songs = Library.load(this)
        filter()
        list.requestFocus()
        if (prefs().getString("host", "").isNullOrEmpty()) startActivity(Intent(this, SettingsActivity::class.java))
        else {
            scan()
            ScoresBackup.sync(applicationContext)
        }
    }

    /** Pulsación larga en una carátula: favorita, editar o borrar. Editar y borrar se hacen en la web UltraStar Miki (la app nunca escribe en las canciones). */
    private fun songMenu(song: SongEntry) {
        val star = if (song.path in favorites()) "☆ Quitar de favoritas" else "★ Marcar como favorita"
        AlertDialog.Builder(this)
            .setTitle("${song.artist} - ${song.title}")
            .setItems(arrayOf(star, "✏️ Editar (se añade a la cola del PC)", "🗑️ Borrar…")) { _, i ->
                when (i) {
                    0 -> favorite(song)
                    1 -> queueEdit(song)
                    else -> confirmDelete(song)
                }
            }.showWithKeys()
    }

    /** Manda la canción a la cola de edición de la web (se hace luego desde un PC): deja un pequeño fichero en la biblioteca que la web recoge en un par de minutos. */
    private fun queueEdit(song: SongEntry) {
        thread {
            val result = runCatching {
                val note = org.json.JSONObject().put("time", System.currentTimeMillis()).put("player", History.recentPlayers(this).firstOrNull() ?: "Android TV")
                    .put("path", song.path).put("title", song.title).put("artist", song.artist)
                Nas.write(this, "_cola_edicion_${System.currentTimeMillis()}-${(1000..9999).random()}.json", note.toString().toByteArray(Charsets.UTF_8))
            }
            runOnUiThread {
                Toast.makeText(
                    this,
                    if (result.isSuccess) "Enviada a la cola de edición: aparecerá en la web en un par de minutos"
                    else "No se pudo enviar (¿el usuario del NAS tiene permiso de escritura?)",
                    Toast.LENGTH_LONG
                ).show()
            }
        }
    }

    /** Borrar con confirmación: la canción se mueve a la carpeta .papelera de la biblioteca (se puede recuperar a mano). */
    private fun confirmDelete(song: SongEntry) {
        AlertDialog.Builder(this)
            .setTitle("¿Borrar «${song.artist} - ${song.title}»?")
            .setMessage("Se mueve a la carpeta .papelera de la biblioteca; no se pierde y se puede recuperar desde un ordenador.")
            .setPositiveButton("Borrar") { _, _ ->
                thread {
                    val versions = songs.count { it.folder == song.folder }
                    val result = runCatching {
                        Nas.moveToTrash(this, song.folder, if (versions > 1) song.txt else null, java.text.SimpleDateFormat("yyyyMMdd-HHmmss", java.util.Locale.US).format(java.util.Date()))
                        Library.remove(this) { if (versions > 1) it.path == song.path else it.folder == song.folder }
                    }
                    runOnUiThread {
                        if (result.isSuccess) {
                            songs = Library.load(this)
                            filter()
                            status.text = "${song.title} movida a la papelera"
                        } else Toast.makeText(this, "No se pudo borrar: ${result.exceptionOrNull()?.message ?: "sin permiso de escritura"}", Toast.LENGTH_LONG).show()
                    }
                }
            }
            .setNegativeButton("Cancelar", null)
            .showWithKeys()
    }

    private fun openWeb(action: String, folder: String) {
        val base = prefs().getString("web_url", "").orEmpty().trim().ifEmpty { "http://" + prefs().getString("host", "").orEmpty().trim() + ":8097" }.trimEnd('/')
        val uri = android.net.Uri.parse("$base/").buildUpon().appendQueryParameter(action, folder).build()
        try {
            startActivity(Intent(Intent.ACTION_VIEW, uri))
        } catch (e: ActivityNotFoundException) {
            Toast.makeText(this, "No hay navegador en este aparato. Abre $base desde el móvil o el PC", Toast.LENGTH_LONG).show()
        }
    }

    private fun askInput() {
        AlertDialog.Builder(this)
            .setTitle("Buscar")
            .setItems(arrayOf("🎤 Reconocimiento de voz", "⌨ Teclado en pantalla")) { _, i ->
                if (i == 0) dictate() else {
                    search.requestFocus()
                    // La ventana tarda un momento en recuperar el foco al cerrarse el diálogo
                    search.postDelayed({
                        (getSystemService(INPUT_METHOD_SERVICE) as InputMethodManager).showSoftInput(search, 0)
                    }, 250)
                }
            }.showWithKeys()
    }

    // Usa el reconocimiento de voz del aparato (el micrófono del mando)
    private fun dictate() {
        preview.stop()
        val intent = Intent(RecognizerIntent.ACTION_RECOGNIZE_SPEECH)
            .putExtra(RecognizerIntent.EXTRA_LANGUAGE_MODEL, RecognizerIntent.LANGUAGE_MODEL_FREE_FORM)
            .putExtra(RecognizerIntent.EXTRA_LANGUAGE, "es-ES")
            .putExtra(RecognizerIntent.EXTRA_PROMPT, "Di el artista o la canción")
        try {
            startActivityForResult(intent, DICTATE)
        } catch (e: ActivityNotFoundException) {
            Toast.makeText(this, "Este aparato no tiene dictado", Toast.LENGTH_LONG).show()
        }
    }

    override fun onActivityResult(request: Int, result: Int, data: Intent?) {
        super.onActivityResult(request, result, data)
        if (request != DICTATE || result != RESULT_OK) return
        val said = data?.getStringArrayListExtra(RecognizerIntent.EXTRA_RESULTS)?.firstOrNull() ?: return
        search.setText(said.trim().trimEnd('.'))
        list.requestFocus()
    }

    // Con teclado USB se puede escribir desde cualquier punto para buscar
    override fun dispatchKeyEvent(event: KeyEvent): Boolean {
        val typing = currentFocus === search
        val down = event.action == KeyEvent.ACTION_DOWN
        val text = search.text
        if (down && event.keyCode in KeyEvent.KEYCODE_DPAD_UP..KeyEvent.KEYCODE_DPAD_RIGHT) browsing = true
        when {
            // Intro en un teclado USB pasa a los resultados; el OK del mando abre la elección
            typing && event.keyCode == KeyEvent.KEYCODE_ENTER -> if (!down) list.requestFocus()
            event.keyCode == KeyEvent.KEYCODE_ESCAPE && text.isNotEmpty() -> if (down) search.setText("")
            event.keyCode == KeyEvent.KEYCODE_ESCAPE && artist != null -> if (down) closeArtist()
            event.keyCode == KeyEvent.KEYCODE_ESCAPE -> return super.dispatchKeyEvent(event)
            !typing && event.keyCode == KeyEvent.KEYCODE_DEL && text.isEmpty() && artist != null -> if (down) closeArtist()
            !typing && event.keyCode == KeyEvent.KEYCODE_DEL -> if (down && text.isNotEmpty()) text.delete(text.length - 1, text.length)
            !typing && event.unicodeChar > 32 -> if (down) text.append(event.unicodeChar.toChar())
            else -> return super.dispatchKeyEvent(event)
        }
        return true
    }

    // También al volver a la app, no solo al arrancarla
    override fun onResume() {
        super.onResume()
        // Si se cambió el tema en Ajustes se vuelve a pintar todo
        if (theme0 != prefs().getInt("look", 0)) return recreate()
        if (marked != favorites()) {
            val position = list.firstVisiblePosition
            filter()
            list.setSelection(position)
        }
        if (!prefs().getString("host", "").isNullOrEmpty()) Updater.check(this)
    }

    override fun onNewIntent(intent: Intent) {
        super.onNewIntent(intent)
        Updater.onResult(this, intent)
    }

    override fun onPause() {
        preview.stopSoon()
        browsing = false
        super.onPause()
    }

    private fun filter() {
        preview.stop()
        val words = search.text.toString().trim().split(" ")
        shown = songs.filter { s ->
            val text = "${s.artist} ${s.title} ${s.genre} ${s.language} ${s.year}"
            words.all { text.contains(it, ignoreCase = true) } &&
                (letter.isEmpty() || initial(if (byTitle && !artistView) s.title else s.artist) == letter)
        }
        if (byTitle) shown = shown.sortedBy { sortKey(it.title) }
        if (newDays > 0) {
            val since = System.currentTimeMillis() - newDays * 24L * 3600 * 1000
            shown = shown.filter { it.added > since }.sortedByDescending { it.added }
        }
        if (kind == 1) shown = shown.filter { !it.duet }
        if (kind == 2) shown = shown.filter { it.duet }
        if (songList > 0)
            shown = songList(shown, songList, favorites(), History.all(this).groupingBy { it.path }.eachCount(),
                if (songList == 9) voiceCenter(History.all(this), songs, History.recentPlayers(this).firstOrNull().orEmpty()) else null)
        artist?.let { name -> shown = shown.filter { artistKey(it.artist) == artistKey(name) }.sortedBy { sortKey(it.title) } }
        if (showingArtists()) {
            artists = byArtist(shown)
            list.adapter = SongGrid(this, artists.map { (name, songs) ->
                Tile(name, if (songs.size == 1) "1 canción" else "${songs.size} canciones", songs.first().folder, name)
            })
            status.text = "${artists.size} artistas · ${shown.size} canciones"
        } else {
            val mine = favorites()
            marked = mine
            list.adapter = SongGrid(this, shown.map {
                Tile((if (it.path in mine) "★ " else "") + it.title, it.artist, it.folder, duet = it.duet)
            })
            status.text = artist?.let { "← $it · ${shown.size} canciones (Atrás para volver a los artistas)" }
                ?: "${shown.size} canciones"
        }
    }

    // Las novedades se ven siempre como canciones sueltas
    private fun showingArtists() = artistView && newDays == 0 && artist == null

    private fun open(name: String) {
        artistPosition = list.firstVisiblePosition
        artist = name
        filter()
        list.requestFocus()
        list.setSelection(0)
    }

    private fun closeArtist() {
        artist = null
        filter()
        list.requestFocus()
        list.setSelection(artistPosition)
    }

    @Suppress("DEPRECATION")
    override fun onBackPressed() {
        if (artist != null) closeArtist() else super.onBackPressed()
    }

    private fun scan() {
        if (scanning) return
        scanning = true
        status.text = "Buscando cambios en el NAS..."
        window.addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON)
        thread {
            val result = runCatching {
                Library.sync(this) { n, read ->
                    runOnUiThread { status.text = "Buscando cambios en el NAS... $n canciones revisadas, $read leídas" }
                }
            }
            runOnUiThread {
                scanning = false
                window.clearFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON)
                result.onSuccess {
                    // Sin cambios no se redibuja, para no perder la posición en la lista
                    if (it.added + it.changed + it.removed > 0) {
                        songs = it.songs
                        filter()
                    }
                    status.text = "${shown.size} canciones · ${it.added} nuevas, ${it.changed} modificadas, ${it.removed} quitadas"
                }
                    .onFailure { Nas.close(); status.text = "No se pudo leer el NAS: ${it.message}" }
            }
        }
    }

    /** Destaca la carátula elegida haciéndola crecer. */
    private fun enlarge(card: View?) {
        for (i in 0 until list.childCount) {
            val child = list.getChildAt(i)
            val size = if (child === card) 1.08f else 1f
            child.animate().scaleX(size).scaleY(size).setDuration(150).start()
        }
    }

    private fun favorite(song: SongEntry) {
        val added = toggleFavorite(song.path)
        val position = list.firstVisiblePosition
        filter()
        list.setSelection(position)
        status.text = if (added) "★ ${song.title} añadida a favoritas" else "${song.title} quitada de favoritas"
    }

    private fun choose(song: SongEntry) {
        startActivity(Intent(this, SetupActivity::class.java).putExtra("path", song.path))
    }
}
