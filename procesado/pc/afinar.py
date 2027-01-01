"""Afinado de las entradas de cada frase con la voz real de la canción. Solo biblioteca estándar (audioop) + ffmpeg: lo usa el servidor.

La voz se saca restando el instrumental a la canción (salen con la misma ganancia); sin instrumental se usa la canción entera, que es menos
fiable. Sobre la energía de la voz (un valor cada 10 ms) se buscan los tramos cantados y cada frase se pega a la entrada real más cercana a
su inicio estimado y a la salida real más cercana a su final, sin pasarse de unos límites y sin pisar a las vecinas."""
import math
import subprocess

try:
    import audioop
except ImportError:                       # Python 3.13+: sin audioop no se afina (la interfaz lo avisa)
    audioop = None

RATE = 16000
HOP = 0.01                                # segundos por valor de energía


def disponible():
    return audioop is not None


def _decodificar(ffmpeg, ruta, ini, dur):
    cmd = [ffmpeg, "-v", "error", "-ss", "%.2f" % ini, "-t", "%.2f" % dur, "-i", ruta, "-vn", "-ac", "1", "-ar", str(RATE), "-f", "s16le", "-"]
    return subprocess.run(cmd, capture_output=True, timeout=180, check=True).stdout


def energia(ffmpeg, mp3, instrumental, ini, fin):
    """(inicio real, [dB cada 10 ms]) de la voz entre ini y fin (s)."""
    ini = max(0.0, ini)
    dur = max(1.0, fin - ini)
    a = _decodificar(ffmpeg, mp3, ini, dur)
    if instrumental:
        b = _decodificar(ffmpeg, instrumental, ini, dur)
        n = min(len(a), len(b)) // 2 * 2
        a = audioop.add(a[:n], audioop.mul(b[:n], 2, -1), 2)
    paso = int(RATE * HOP) * 2
    return ini, [20 * math.log10(audioop.rms(a[i:i + paso], 2) / 32768 + 1e-9) for i in range(0, len(a) - paso + 1, paso)]


def tramos(ini, db):
    """Tramos cantados [(inicio, fin)] en segundos: energía sobre un umbral que depende del volumen de la propia voz; se tapan huecos de menos de
    0,3 s (respiraciones, consonantes) y se descartan soplidos de menos de 0,08 s. Devuelve (tramos, fracción de tiempo con voz)."""
    if not db:
        return [], 0.0
    orden = sorted(db)
    p95, p10 = orden[int(len(orden) * 0.95)], orden[int(len(orden) * 0.10)]
    umbral = min(-35.0, max(-60.0, max(p95 - 24.0, p10 + 10.0)))
    activo = [x > umbral for x in db]
    res, k = [], 0
    while k < len(activo):
        if activo[k]:
            j = k
            while j < len(activo) and activo[j]:
                j += 1
            res.append([k, j])
            k = j
        else:
            k += 1
    unidos = []
    for a, b in res:
        if unidos and (a - unidos[-1][1]) * HOP < 0.3:
            unidos[-1][1] = b
        else:
            unidos.append([a, b])
    fin = [(ini + a * HOP, ini + b * HOP) for a, b in unidos if (b - a) * HOP >= 0.08]
    return fin, sum(b - a for a, b in fin) / max(HOP, len(db) * HOP)


ADELANTO = 0.05                            # la letra entra un poco antes que la voz, como en un karaoke


def afinar(frases, segmentos, max_entrada=1.5, max_salida=1.0):
    """frases: [(inicio, fin)] en s, ordenadas. Devuelve [(inicio', fin', cambio)] con la entrada pegada al tramo cantado más cercano (a menos de
    `max_entrada` s) y la salida al final del tramo donde acaba (a menos de `max_salida` s); nunca se solapan con la frase anterior."""
    res, anterior_fin = [], -1.0
    for n, (a, b) in enumerate(frases):
        sig = frases[n + 1][0] if n + 1 < len(frases) else float("inf")
        cand = [(abs(s - a), s, e) for s, e in segmentos if abs(s - a) <= max_entrada and s >= anterior_fin - 0.05]
        if not cand:
            na, nb = a, b
        else:
            _, s, e = min(cand)
            na = max(anterior_fin, s - ADELANTO)
            # final: el fin del tramo cantado más cercano a b (a partir de la entrada nueva)
            fines = [(abs(e2 - b), e2) for s2, e2 in segmentos if e2 > na + 0.3 and abs(e2 - b) <= max_salida]
            nb = min(fines)[1] if fines else na + (b - a)
            nb = max(nb, na + 0.3)
        if nb > sig - 0.02:
            nb = max(na + 0.3, sig - 0.02)
        res.append((na, nb, abs(na - a) > 0.03 or abs(nb - b) > 0.05))
        anterior_fin = nb
    return res
