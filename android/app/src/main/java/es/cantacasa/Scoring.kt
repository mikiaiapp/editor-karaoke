package es.cantacasa

import kotlin.math.ln
import kotlin.math.roundToInt
import kotlin.math.sqrt

/** Detección del tono fundamental con el algoritmo YIN. */
object Pitch {
    /** Semitonos respecto a do4 (la escala del formato), o null si hay silencio o ruido. */
    fun detect(samples: FloatArray, rate: Int, minVolume: Float): Float? {
        var energy = 0f
        for (s in samples) energy += s * s
        if (sqrt(energy / samples.size) < minVolume) return null
        val maxLag = minOf(rate / 70, samples.size / 2)
        val minLag = rate / 1000
        val window = samples.size - maxLag
        val d = FloatArray(maxLag + 1)
        var sum = 0f
        d[0] = 1f
        for (lag in 1..maxLag) {
            var diff = 0f
            for (i in 0 until window) {
                val x = samples[i] - samples[i + lag]
                diff += x * x
            }
            sum += diff
            d[lag] = if (sum > 0) diff * lag / sum else 1f
        }
        var lag = minLag
        while (lag < maxLag) {
            if (d[lag] < 0.2f) {
                while (lag + 1 < maxLag && d[lag + 1] < d[lag]) lag++
                val a = d[lag - 1]
                val b = d[lag]
                val c = d[lag + 1]
                val den = a - 2 * b + c
                val exact = lag + if (den != 0f) 0.5f * (a - c) / den else 0f
                return (12 * ln(rate / exact / 261.6256) / ln(2.0)).toFloat()
            }
            lag++
        }
        return null
    }
}

data class Run(val from: Int, val to: Int, val pitch: Int, val hit: Boolean)

/** Une los pulsos seguidos con el mismo tono para dibujarlos como una sola barra. */
fun sungRuns(sung: Map<Int, Pair<Int, Boolean>>, start: Int, end: Int): List<Run> {
    val runs = mutableListOf<Run>()
    for (beat in start until end) {
        val (pitch, hit) = sung[beat] ?: continue
        val last = runs.lastOrNull()
        if (last != null && last.to == beat && last.pitch == pitch && last.hit == hit) runs[runs.lastIndex] = last.copy(to = beat + 1)
        else runs.add(Run(beat, beat + 1, pitch, hit))
    }
    return runs
}

data class Breakdown(
    val notes: Int, val golden: Int, val lines: Int, val accuracy: Int, val perfectLines: Int, val totalLines: Int
) {
    val score get() = notes + golden + lines
}

/** Puntuación sobre 10000 para una voz: 9000 por notas y 1000 por frases completas. */
class Scorer(private val lines: List<Line>, private val tolerance: Int) {
    private val notes = lines.flatMap { it.notes }.filter { it.weight > 0 }
    private val totalBeats = notes.sumOf { it.length * it.weight }.coerceAtLeast(1)
    private val scoringLines = lines.count { l -> l.notes.any { it.weight > 0 } }.coerceAtLeast(1)
    private val hits = HashSet<Int>()
    private var hitWeight = 0

    /** Tramos acertados o cantados, para dibujarlos: pulso y tono ajustado a la octava de la nota. */
    val sung = HashMap<Int, Pair<Int, Boolean>>()

    /** Parte acertada de una frase, o null si no puntúa. */
    fun lineRatio(line: Line): Float? {
        val scored = line.notes.filter { it.weight > 0 }
        val beats = scored.sumOf { it.length }
        return if (beats == 0) null else scored.sumOf { n -> (n.start until n.end).count { it in hits } } / beats.toFloat()
    }

    /** Último pulso con voz: hasta él llega la barra de lo cantado. */
    var lastBeat = -1000
        private set
    private var misses = 0
    private val recent = ArrayDeque<Int>()

    fun feed(beat: Int, pitch: Float?) {
        if (pitch == null) return
        val note = notes.firstOrNull { beat >= it.start && beat < it.end } ?: return
        var folded = pitch.roundToInt()
        while (folded - note.pitch > 6) folded -= 12
        while (note.pitch - folded > 6) folded += 12
        val rap = note.type == NoteType.RAP || note.type == NoteType.RAP_GOLDEN
        val hit = rap || kotlin.math.abs(folded - note.pitch) <= tolerance
        if (hit && hits.add(beat)) hitWeight += note.weight
        draw(beat, note, folded, hit)
    }

    // La barra no rectifica ni parpadea; la puntuación no depende de este suavizado
    private fun draw(beat: Int, note: Note, folded: Int, hit: Boolean) {
        val same = lastBeat >= note.start && beat - lastBeat in 0..3
        if (!same) recent.clear()
        recent.addLast(folded)
        if (recent.size > 3) recent.removeFirst()
        misses = if (hit) 0 else misses + 1
        val before = if (same) sung[lastBeat] else null
        val value = when {
            hit -> note.pitch to true
            // Un fallo suelto entre aciertos no corta la barra
            before?.second == true && misses < 3 -> before
            else -> {
                val middle = recent.sorted()[recent.size / 2]
                (if (before != null && !before.second && kotlin.math.abs(before.first - middle) <= 1) before.first else middle) to false
            }
        }
        // Lo ya pintado como acierto se queda
        if (sung[beat]?.second != true || value.second) sung[beat] = value
        // Los cortes muy breves (consonantes, respiración) se rellenan
        if (same) for (gap in lastBeat + 1 until beat) sung[gap] = value
        lastBeat = beat
    }

    /** La puntuación separada en notas, notas doradas y bonus de frases. */
    fun breakdown(): Breakdown {
        val golden = notes.filter { it.weight > 1 }
        val goldenHits = golden.sumOf { n -> (n.start until n.end).count { it in hits } }
        val goldenPoints = (9000.0 * goldenHits * 2 / totalBeats).roundToInt()
        val notePoints = (9000.0 * hitWeight / totalBeats).roundToInt() - goldenPoints
        val ratios = lines.mapNotNull(::lineRatio)
        val beats = notes.sumOf { it.length }.coerceAtLeast(1)
        val sungHits = notes.sumOf { n -> (n.start until n.end).count { it in hits } }
        val full = ratios.count { it >= 0.9f }
        return Breakdown(
            notePoints, goldenPoints, (1000.0 * full / scoringLines).roundToInt(),
            100 * sungHits / beats, full, ratios.size
        )
    }

    val score: Int get() = breakdown().score
}
