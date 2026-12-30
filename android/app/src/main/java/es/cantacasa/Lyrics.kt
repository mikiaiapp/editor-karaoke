package es.cantacasa

import kotlin.random.Random

val LYRIC_MODES = listOf("Letra completa", "Letra con huecos", "Sin letra")

/** Índices de las sílabas que se ocultan. Con huecos (modo 1) se esconden palabras enteras, una de cada tres más o menos. */
fun hiddenSyllables(texts: List<String>, mode: Int, seed: Int): Set<Int> {
    if (mode == 0) return emptySet()
    if (mode >= 2) return texts.indices.toSet()
    val words = mutableListOf<MutableList<Int>>()
    texts.forEachIndexed { i, text ->
        if (words.isEmpty() || text.startsWith(" ") || texts[i - 1].endsWith(" ")) words.add(mutableListOf())
        words.last().add(i)
    }
    val count = maxOf(1, words.size / 3)
    return words.shuffled(Random(seed)).take(count).flatten().toSet()
}

fun mask(text: String) = text.map { if (it.isLetterOrDigit()) '_' else it }.joinToString("")
