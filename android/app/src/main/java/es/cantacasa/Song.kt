package es.cantacasa

import java.nio.ByteBuffer
import java.nio.charset.Charset
import java.nio.charset.CodingErrorAction

enum class NoteType { NORMAL, GOLDEN, FREE, RAP, RAP_GOLDEN }

data class Note(val type: NoteType, val start: Int, val length: Int, val pitch: Int, val text: String) {
    val end get() = start + length
    val weight get() = when (type) {
        NoteType.FREE -> 0
        NoteType.GOLDEN, NoteType.RAP_GOLDEN -> 2
        else -> 1
    }
}

data class Line(val notes: List<Note>) {
    val start get() = notes.first().start
    val end get() = notes.last().end
}

class Song(val headers: Map<String, String>, val voices: List<List<Line>>) {
    /** Tono medio de las notas cantadas (sin libres ni habladas). */
    fun averagePitch(): Int = voices.flatten().flatMap { it.notes }.filter { it.type == NoteType.NORMAL || it.type == NoteType.GOLDEN }
        .map { it.pitch }.average().let { if (it.isNaN()) 0 else Math.round(it).toInt() }

    val title get() = headers["TITLE"].orEmpty()
    val artist get() = headers["ARTIST"].orEmpty()
    val isDuet get() = voices.size > 1

    /** Quién canta cada voz de un dúo en la grabación original. */
    fun singer(voice: Int) = listOf("DUETSINGERP${voice + 1}", "P${voice + 1}")
        .firstNotNullOfOrNull { headers[it]?.trim()?.ifEmpty { null } } ?: "Voz ${voice + 1}"
    private val bpm = number("BPM") ?: 0.0
    private val gap = number("GAP") ?: 0.0

    fun number(key: String) = headers[key]?.trim()?.replace(',', '.')?.toDoubleOrNull()

    /**
     * Pulso donde cortar la versión corta: la pausa más larga entre frases a los 75-120 s de empezar a cantar.
     * Devuelve null si la canción ya es corta.
     */
    fun shortCut(): Int? {
        val lines = voices.flatten().sortedBy { it.start }
        val first = beatToMs(lines.first().start.toDouble())
        var sung = lines.first().end
        var best: Int? = null
        var bestPause = -1
        for (next in lines.drop(1)) {
            val at = (beatToMs(sung.toDouble()) - first) / 1000
            if (at > 120 && best != null) break
            val pause = next.start - sung
            if (at >= 75 && pause >= 0 && pause > bestPause) {
                best = sung
                bestPause = pause
                if (at > 120) break
            }
            sung = maxOf(sung, next.end)
        }
        return best
    }

    /** Dónde empieza el estribillo: lo que diga el fichero o la primera frase que más adelante se repite. */
    fun previewStartMs(): Double {
        number("PREVIEWSTART")?.let { return it * 1000 }
        number("MEDLEYSTARTBEAT")?.let { return beatToMs(it) }
        val lines = voices.first()
        val words = lines.map { line -> line.notes.joinToString("") { it.text }.lowercase().filter { it.isLetter() } }
        val chorus = (0 until lines.size - 1).firstOrNull { i ->
            words[i].length > 5 && (i + 2 until lines.size - 1).any { words[it] == words[i] && words[it + 1] == words[i + 1] }
        }
        return beatToMs(lines[chorus ?: (lines.size / 3)].start.toDouble())
    }

    // Los ficheros UltraStar cuentan en cuartos de pulso
    fun beatToMs(beat: Double) = gap + beat * 15000.0 / bpm
    fun msToBeat(ms: Double) = (ms - gap) * bpm / 15000.0

    companion object {
        fun decode(bytes: ByteArray): String {
            val text = try {
                Charsets.UTF_8.newDecoder().onMalformedInput(CodingErrorAction.REPORT)
                    .decode(ByteBuffer.wrap(bytes)).toString()
            } catch (e: CharacterCodingException) {
                String(bytes, Charset.forName("windows-1252"))
            }
            return text.removePrefix("﻿")
        }

        /** Devuelve null si el fichero no es una canción UltraStar válida. */
        fun parse(text: String): Song? {
            val headers = HashMap<String, String>()
            val voices = sortedMapOf<Int, MutableList<Line>>()
            var voice = 1
            val pending = HashMap<Int, MutableList<Note>>()
            val offset = HashMap<Int, Int>()
            var relative = false

            fun flush(v: Int) {
                val notes = pending.remove(v) ?: return
                voices.getOrPut(v) { mutableListOf() }.add(Line(notes))
            }

            for (raw in text.lineSequence()) {
                val line = raw.trimEnd('\r', '\n')
                if (line.isBlank()) continue
                when (line[0]) {
                    '#' -> {
                        val i = line.indexOf(':')
                        if (i > 1) headers[line.substring(1, i).trim().uppercase()] = line.substring(i + 1).trim()
                        relative = headers["RELATIVE"].equals("yes", ignoreCase = true)
                    }
                    'P' -> line.drop(1).trim().toIntOrNull()?.let { voice = it }
                    'E' -> break
                    '-' -> {
                        val parts = line.drop(1).trim().split(Regex("\\s+"))
                        flush(voice)
                        if (relative) {
                            val step = (parts.getOrNull(1) ?: parts[0]).toIntOrNull() ?: 0
                            offset[voice] = (offset[voice] ?: 0) + step
                        }
                    }
                    ':', '*', 'F', 'R', 'G' -> {
                        val m = NOTE.matchEntire(line) ?: return null
                        val (start, length, pitch, syllable) = m.destructured
                        val type = when (line[0]) {
                            '*' -> NoteType.GOLDEN
                            'F' -> NoteType.FREE
                            'R' -> NoteType.RAP
                            'G' -> NoteType.RAP_GOLDEN
                            else -> NoteType.NORMAL
                        }
                        val from = (start.toIntOrNull() ?: return null) + (offset[voice] ?: 0)
                        pending.getOrPut(voice) { mutableListOf() }.add(
                            Note(type, from, length.toIntOrNull() ?: return null, pitch.toIntOrNull() ?: return null, syllable)
                        )
                    }
                }
            }
            pending.keys.toList().forEach(::flush)
            val song = Song(headers, voices.values.toList())
            return if (song.title.isNotEmpty() && song.bpm > 0 && voices.isNotEmpty()) song else null
        }

        private val NOTE = Regex("^.\\s*(-?\\d+)\\s+(\\d+)\\s+(-?\\d+) ?(.*)$")
    }
}
