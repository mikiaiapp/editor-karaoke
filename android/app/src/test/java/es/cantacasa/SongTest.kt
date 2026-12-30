package es.cantacasa

import org.junit.Assert.*
import org.junit.Test
import kotlin.math.PI
import kotlin.math.pow
import kotlin.math.sin

class SongTest {
    private val txt = "#TITLE:Prueba\n#ARTIST:Yo\n#BPM:300,0\n#GAP:1000\n: 0 4 0 Ho\n* 4 4 2  la\n- 10\n: 12 4 4 fin\nE\n"

    @Test fun rutaCompartida() {
        assertEquals("music" to "Karaoke", sharePath("music\\Karaoke", ""))
        assertEquals("music" to "Karaoke\\ES", sharePath("\\music/", "Karaoke/ES"))
    }

    @Test fun sincronizaSoloCambios() {
        val files = mutableMapOf("a.txt" to "1", "b.txt" to "1")
        var reads = 0
        val list = { f: String ->
            if (f.isEmpty()) listOf(Entry("x", true)) else files.map { Entry(it.key, false, it.value) }
        }
        val read = { _: String -> reads++; txt.toByteArray() }
        val first = syncSongs(emptyList(), list, read)
        assertEquals(2, first.added)
        assertTrue(first.songs.all { it.added == 0L })
        val more = syncSongs(first.songs.drop(1), list, read)
        assertEquals(1, more.songs.count { it.added > 0 })
        reads = 0
        assertEquals(0, syncSongs(first.songs, list, read).added)
        assertEquals(0, reads)
        files["a.txt"] = "2"; files.remove("b.txt"); files["c.txt"] = "1"
        val next = syncSongs(first.songs, list, read)
        assertEquals(listOf(1, 1, 1), listOf(next.added, next.changed, next.removed))
        assertEquals(2, reads)
        // Un índice antiguo, sin marcas, no se vuelve a leer
        reads = 0
        syncSongs(next.songs.map { it.copy(stamp = "") }, list, read)
        assertEquals(0, reads)
    }

    @Test fun versionCorta() {
        assertNull(Song.parse(txt)!!.shortCut())
        // 40 frases de 4 s con una pausa mayor tras la vigésimo cuarta (hacia los 96 s)
        val body = (0 until 40).joinToString("") { i ->
            val start = i * 80 + if (i >= 24) 40 else 0
            ": $start 70 0 a\n- ${start + 75}\n"
        }
        assertEquals(23 * 80 + 70, Song.parse("#TITLE:L\n#BPM:300\n${body}E")!!.shortCut())
    }

    @Test fun quitaLoCentradoYDejaLoLateral() {
        val filter = CenterCancel(44100)
        var center = 0
        var side = 0
        for (i in 0 until 4410) {
            val v = (10000 * sin(2 * PI * 1000 * i / 44100)).toInt().toShort()
            center = maxOf(center, Math.abs(filter.process(v, v).toInt()))
        }
        val other = CenterCancel(44100)
        for (i in 0 until 4410) {
            val v = (10000 * sin(2 * PI * 1000 * i / 44100)).toInt()
            side = maxOf(side, Math.abs(other.process(v.toShort(), (-v).toShort()).toInt()))
        }
        assertTrue("centro $center", center < 2000)
        assertTrue("lados $side", side > 9000)
    }

    @Test fun eligeElApkMasNuevo() {
        val files = listOf("KaraokeMiki-0.7.apk", "KaraokeMiki-0.10.apk", "KaraokeMiki-0.9.apk", "otro.apk")
        assertEquals("KaraokeMiki-0.10.apk" to "0.10", newerApk(files, "0.7"))
        assertNull(newerApk(files, "0.10"))
    }

    @Test fun eligeCaratula() {
        assertEquals("x [CO].jpg", pickCover(listOf("a.mp3", "x [BG].jpg", "x [CO].jpg")))
        assertEquals("foto.png", pickCover(listOf("x [BG].jpg", "foto.png")))
        assertNull(pickCover(listOf("a.txt")))
    }

    @Test fun inicialDelAbecedario() {
        assertEquals(listOf("A", "E", "Ñ", "#", "#", "B"), listOf("abba", "Élan", "ñu", "3 Doors", "", "¿Bailas?").map(::initial))
    }

    @Test fun unePulsosSeguidos() {
        val sung = mapOf(0 to (2 to true), 1 to (2 to true), 2 to (5 to false), 4 to (5 to false))
        assertEquals(listOf(Run(0, 2, 2, true), Run(2, 3, 5, false), Run(4, 5, 5, false)), sungRuns(sung, 0, 8))
    }

    @Test fun calibraElRetardo() {
        val clicks = listOf(1000.0, 2000.0, 3000.0, 4000.0)
        assertEquals(220, estimateLatency(listOf(1200.0, 2210.0, 3220.0, 4700.0), clicks))
        assertNull(estimateLatency(listOf(1200.0, 2600.0), clicks))
        assertNull(estimateLatency(listOf(1050.0, 2300.0, 3600.0), clicks))
    }

    @Test fun agrupaPorArtista() {
        fun song(artist: String, title: String) = SongEntry(title, artist, "", "", "", false, title, "$title.txt")
        val groups = byArtist(listOf(song("Mecano", "b"), song("Álex", "z"), song("mecano ", "a")))
        assertEquals(listOf("Álex", "mecano"), groups.map { it.first.lowercase().replaceFirstChar(Char::uppercase) }.map { if (it == "Mecano") "mecano" else it })
        assertEquals(listOf("a", "b"), groups[1].second.map { it.title })
    }

    @Test fun artistaSinColaboradores() {
        assertEquals("Quevedo", mainArtist("Quevedo feat. Bizarrap"))
        assertEquals("Shakira", mainArtist("Shakira (ft Wyclef)"))
        assertEquals("Alaska y Dinarama", mainArtist("Alaska y Dinarama"))
    }

    @Test fun turnosDeFiesta() {
        val party = Party(listOf("Ana", "Luis"))
        assertEquals("Ana", party.player)
        party.score(100)
        assertEquals("Luis", party.player)
        party.score(300)
        assertEquals(2, party.round)
        party.skip()
        assertEquals("Luis", party.player)
        assertEquals(listOf("Luis", "Ana"), party.ranking().map { it.first })
        val first = party.pick(listOf("a", "b")) { it }
        assertNotEquals(first, party.pick(listOf("a", "b")) { it })
        assertNotNull(party.pick(listOf("a", "b")) { it })
    }

    @Test fun empiezaPorElEstribillo() {
        assertEquals(12000.0, Song.parse("#TITLE:P\n#BPM:300\n#PREVIEWSTART:12\n: 0 1 0 a\nE")!!.previewStartMs(), 0.1)
        val verses = listOf("primera frase", "el estribillo uno", "el estribillo dos", "otra cosa", "el estribillo uno", "el estribillo dos")
        val body = verses.mapIndexed { i, t -> ": ${i * 20} 4 0 $t\n- ${i * 20 + 10}\n" }.joinToString("")
        val song = Song.parse("#TITLE:E\n#BPM:300\n${body}E")!!
        assertEquals(song.beatToMs(20.0), song.previewStartMs(), 0.1)
    }

    @Test fun ocultaPalabrasEnteras() {
        val texts = listOf("Qui", "ero ", "es", "tar", " a", " tu")
        assertTrue(hiddenSyllables(texts, 0, 1).isEmpty())
        assertEquals(6, hiddenSyllables(texts, 2, 1).size)
        val words = listOf(setOf(0, 1), setOf(2, 3), setOf(4), setOf(5))
        val hidden = hiddenSyllables(texts, 1, 7)
        assertTrue(hidden.isNotEmpty() && words.all { hidden.containsAll(it) || it.none(hidden::contains) })
        assertEquals(" __~,", mask(" es~,"))
    }

    @Test fun duetoAutomaticoAlternaDeDosEnDos() {
        val lines = (0 until 6).map { Line(listOf(Note(NoteType.NORMAL, it * 10, 2, 0, "a"))) }
        val parts = splitForDuet(lines)
        assertEquals(listOf(0, 10, 40, 50), parts[0].map { it.start })
        assertEquals(listOf(20, 30), parts[1].map { it.start })
    }

    @Test fun rachasYLogros() {
        val day = 86_400_000L
        val utc = java.util.TimeZone.getTimeZone("UTC")
        assertEquals(3, dayStreak(listOf(0, day, 2 * day, 2 * day + 5, 9 * day), utc))
        val results = listOf(Result(0, "A", "x", "x", 4000, 0), Result(1, "A", "x", "x", 8100, 0))
        assertTrue(badges(results).containsAll(listOf("📈 Superación", "🌟 Más de 8000 puntos")))
        assertTrue(badges(emptyList()).isEmpty())
    }

    @Test fun estadisticasDelPanel() {
        val results = listOf(
            Result(0, "A", "x", "x", 4000, 0), Result(1, "A", "x", "x", 8000, 0),
            Result(2, "A", "y", "y", 9000, 0), Result(3, "B", "x", "x", 8500, 0)
        )
        val a = playerStats(results).first { it.name == "A" }
        assertEquals(listOf(21000, 3, 2, 9000, 7000), listOf(a.total, a.count, a.songs, a.best, a.average))
        assertEquals(listOf("y" to 9000, "x" to 8000), bestPerSong(results.filter { it.player == "A" }).map { it.path to it.score })
        assertEquals(listOf("B", "A"), standings(results, "x").map { it.player })
    }

    @Test fun inicioDeCadaPeriodo() {
        val utc = java.util.TimeZone.getTimeZone("UTC")
        val day = 86_400_000L
        // Domingo 27/12/2026 a las 15:00 UTC
        val midnight = 20_814 * day
        val now = midnight + 15 * 3_600_000L
        assertEquals(0L, periodStart(0, now, utc))
        assertEquals(midnight - 360 * day, periodStart(1, now, utc))
        assertEquals(midnight - 26 * day, periodStart(2, now, utc))
        assertEquals(midnight - 6 * day, periodStart(3, now, utc))
        assertEquals(midnight, periodStart(4, now, utc))
    }

    @Test fun listasDeCanciones() {
        fun song(t: String, year: String, genre: String = "") = SongEntry(t, "a", genre, "", year, false, t, "$t.txt")
        val all = listOf(song("Villancico", "1985"), song("Otra", "1999", "Disney"), song("Tres", "2001"))
        assertEquals(listOf("Villancico"), songList(all, 4, emptySet(), emptyMap()).map { it.title })
        assertEquals(listOf("Otra"), songList(all, 5, emptySet(), emptyMap()).map { it.title })
        assertEquals(listOf("Villancico"), songList(all, 6, emptySet(), emptyMap()).map { it.title })
        assertEquals(listOf("Tres", "Otra"), songList(all, 2, emptySet(), mapOf("Otra/Otra.txt" to 1, "Tres/Tres.txt" to 4)).map { it.title })
        assertEquals(listOf("a", "b"), mergeLines(listOf("a"), listOf("b", "a", "")))
    }

    @Test fun desgloseDeLaPuntuacion() {
        val song = Song.parse(txt)!!
        val scorer = Scorer(song.voices[0], 1)
        song.voices[0].flatMap { it.notes }.forEach { n -> (n.start until n.end).forEach { scorer.feed(it, n.pitch.toFloat()) } }
        val b = scorer.breakdown()
        assertEquals(10000, b.notes + b.golden + b.lines)
        assertEquals(4500, b.golden)
        assertEquals(listOf(100, 2, 2), listOf(b.accuracy, b.perfectLines, b.totalLines))
    }

    @Test fun laFraseEsperaAlRetardo() {
        val ends = listOf(1000.0, 3000.0)
        val starts = listOf(0.0, 2000.0)
        assertEquals(0, visibleLine(ends, starts, 1300.0, 400.0))
        assertEquals(1, visibleLine(ends, starts, 1500.0, 400.0))
        // Si la siguiente empieza enseguida no se retrasa
        assertEquals(1, visibleLine(ends, listOf(0.0, 1100.0), 1100.0, 400.0))
    }

    @Test fun laBarraNoParpadeaNiDejaHuecos() {
        val scorer = Scorer(listOf(Line(listOf(Note(NoteType.NORMAL, 0, 12, 0, "a")))), 1)
        scorer.feed(0, 0f)
        scorer.feed(1, 5f)
        scorer.feed(1, 0f)
        scorer.feed(1, 5f)
        scorer.feed(4, 0f)
        assertEquals(listOf(Run(0, 5, 0, true)), sungRuns(scorer.sung, 0, 12))
        // Un fallo mantenido sí se ve
        for (beat in 5..8) scorer.feed(beat, 5f)
        assertEquals(false, scorer.sung[8]?.second)
    }

    @Test fun pulsoVisible() {
        for (bpm in listOf(80.0, 200.0, 320.0, 700.0)) assertTrue(pulseMs(bpm) in 400.0..857.0)
        assertEquals(400.0, pulseMs(300.0), 0.1)
    }

    @Test fun saltaSoloPausasLargas() {
        val phrases = listOf(20000.0 to 25000.0, 27000.0 to 30000.0, 60000.0 to 65000.0)
        assertEquals(17000L, skipTarget(phrases, 0.0, 100000.0))
        assertNull(skipTarget(phrases, 22000.0, 100000.0))
        assertNull(skipTarget(phrases, 26000.0, 100000.0))
        assertEquals(57000L, skipTarget(phrases, 31000.0, 100000.0))
        assertEquals(-1L, skipTarget(phrases, 66000.0, 100000.0))
        assertNull(skipTarget(phrases, 66000.0, null))
    }

    @Test fun temaYPerfil() {
        assertEquals(1, lookIndex(0, 11, 25))
        assertEquals(1, lookIndex(0, 0, 6))
        assertEquals(0, lookIndex(0, 5, 1))
        assertEquals(2, lookIndex(3, 11, 25))
        assertTrue(defaultIndex("Judit", 7) in 0..6)
    }

    @Test fun parsea() {
        val s = Song.parse(txt)!!
        assertEquals(1, s.voices.size)
        assertEquals(2, s.voices[0].size)
        assertEquals(" la", s.voices[0][0].notes[1].text)
        assertEquals(1200.0, s.beatToMs(4.0), 0.001)
        assertEquals(4.0, s.msToBeat(1200.0), 0.001)
    }

    @Test fun dueto() {
        val s = Song.parse("#TITLE:D\n#BPM:200\nP1\n: 0 2 0 a\nP2\n: 4 2 0 b\nE")!!
        assertTrue(s.isDuet)
    }

    @Test fun relativo() {
        val s = Song.parse("#TITLE:R\n#BPM:200\n#RELATIVE:yes\n: 0 2 0 a\n- 4 8\n: 0 2 0 b\nE")!!
        assertEquals(8, s.voices[0][1].notes[0].start)
    }

    @Test fun rechazaTextoCualquiera() = assertNull(Song.parse("hola\nadios"))

    @Test fun codificacionWindows() = assertEquals("canción", Song.decode("canción".toByteArray(charset("windows-1252"))))

    @Test fun tono() {
        for (semitone in listOf(-12, 0, 4, 9)) {
            val f = 261.6256 * 2.0.pow(semitone / 12.0)
            val wave = FloatArray(2048) { (0.5 * sin(2 * PI * f * it / 44100)).toFloat() }
            assertEquals(semitone.toFloat(), Pitch.detect(wave, 44100, 0.02f)!!, 0.3f)
        }
        assertNull(Pitch.detect(FloatArray(2048), 44100, 0.02f))
    }

    @Test fun puntuacionPerfectaYOctava() {
        val s = Song.parse(txt)!!
        val scorer = Scorer(s.voices[0], 1)
        s.voices[0].flatMap { it.notes }.forEach { n -> (n.start until n.end).forEach { scorer.feed(it, n.pitch - 12f) } }
        assertEquals(10000, scorer.score)
    }

    @Test fun puntuacionFallada() {
        val scorer = Scorer(Song.parse(txt)!!.voices[0], 1)
        (0 until 16).forEach { scorer.feed(it, 7f) }
        assertEquals(0, scorer.score)
    }

    @Test
    fun jugadoresPorUltimoUso() {
        val used = mapOf("Ana" to 5L, "Luis" to 9L)
        assertEquals(listOf("Luis", "Ana", "Eva", "Sol"), byRecent(listOf("Eva", "Ana", "Sol", "Luis")) { used[it] ?: 0L })
    }

    @Test
    fun filtroDeVozAdmiteBloquesVacios() {
        VocalRemover().queueInput(androidx.media3.common.audio.AudioProcessor.EMPTY_BUFFER)
    }

    @Test
    fun nombresDeLasVocesDeUnDuo() {
        val song = Song(mapOf("DUETSINGERP1" to "Alex", "P2" to "Amaia"), emptyList())
        assertEquals(listOf("Alex", "Amaia"), listOf(song.singer(0), song.singer(1)))
        assertEquals("Voz 1", Song(emptyMap(), emptyList()).singer(0))
    }
}
