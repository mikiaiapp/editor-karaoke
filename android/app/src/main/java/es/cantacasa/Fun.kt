package es.cantacasa

/** Comentario al acabar una frase, según la parte acertada (0 a 1). */
fun lineComment(ratio: Float) = when {
    ratio >= 0.95f -> "¡PERFECTO!"
    ratio >= 0.85f -> "¡Impresionante!"
    ratio >= 0.72f -> "¡Genial!"
    ratio >= 0.58f -> "¡Bien!"
    ratio >= 0.42f -> "No está mal"
    ratio >= 0.25f -> "Regular..."
    ratio >= 0.1f -> "Flojo"
    else -> "¡Ánimo!"
}

/** De rojo a verde según lo bien que haya salido. */
fun ratingColor(ratio: Float) = when {
    ratio >= 0.85f -> 0xFF00E676.toInt()
    ratio >= 0.58f -> 0xFF9CCC65.toInt()
    ratio >= 0.42f -> 0xFFFFCA28.toInt()
    ratio >= 0.25f -> 0xFFFF9800.toInt()
    else -> 0xFFEF5350.toInt()
}

fun rank(score: Int) = when {
    score >= 9500 -> "Leyenda del escenario"
    score >= 8500 -> "Superestrella"
    score >= 7500 -> "Estrella del pop"
    score >= 6000 -> "Voz principal"
    score >= 5000 -> "Promesa del karaoke"
    score >= 3500 -> "Aspirante"
    score >= 2000 -> "Cantante de ducha"
    else -> "Mejor que bailes"
}
