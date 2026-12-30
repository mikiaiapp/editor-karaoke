package es.cantacasa

import kotlin.math.abs

/**
 * Retardo en ms a partir de los momentos en que el micro oyó sonido y los de cada pitido.
 * Devuelve null si no hay al menos tres pitidos con un retardo parecido.
 */
fun estimateLatency(heard: List<Double>, clicks: List<Double>): Int? {
    val delays = clicks.mapNotNull { click -> heard.firstOrNull { it >= click && it < click + 800 }?.minus(click) }.sorted()
    if (delays.size < 3) return null
    val median = delays[delays.size / 2]
    return if (delays.count { abs(it - median) <= 60 } >= 3) median.toInt() else null
}
