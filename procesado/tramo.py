#!/usr/bin/env python3
"""Vuelve a reconocer, más a fondo, la letra de un tramo de una canción UltraStar.

Uso: tramo.py --cancion <carpeta> --ini <s> --fin <s> --local <datos> --salida <json> [--idioma es] [--modelo large-v3] [--cpu]
Recorta el tramo del audio, separa la voz del acompañamiento, la transcribe con parámetros más permisivos (haz de 10, sin
filtro de silencio, letra de las frases vecinas como pista) y revisa por separado las ventanas con voz donde no salió nada.
Escribe en --salida las frases nuevas (con pulsos en la referencia #GAP/#BPM de la canción) para sustituir las de ese tramo."""
import argparse, json, os, subprocess, sys, tempfile
from pathlib import Path

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))
sys.path.insert(0, str(AQUI.parent))
import numpy as np                      # noqa: E402
import extraer as E                     # noqa: E402
import ultrastar as U                   # noqa: E402

RELLENO = 3.0        # segundos de más a cada lado del tramo (la voz se separa mejor con contexto)
VENTANA = 8.0        # ventanas con voz sin letra que se revisan por separado


def progreso(texto):
    print("##PROGRESO " + texto, flush=True)


def pista(modelo, ini, fin):
    """Texto de las frases de alrededor: ayuda a Whisper con el vocabulario y los nombres propios."""
    previas, siguientes = [], []
    for l in modelo["lineas"]:
        a, b = U.segundos(modelo, l["notas"][0]["ini"]), U.segundos(modelo, l["notas"][-1]["ini"] + l["notas"][-1]["dur"])
        t = "".join(n["txt"] for n in l["notas"]).strip()
        if b <= ini:
            previas.append(t)
        elif a >= fin:
            siguientes.append(t)
    return " ".join(previas[-3:] + siguientes[:2])[:400]


def escuchar(tools, voz16, muestras, idioma, prompt, **extra):
    seg, info = tools.whisper.transcribe(str(voz16), language=idioma, word_timestamps=True, beam_size=10, best_of=5,
                                          temperature=(0.0, 0.2, 0.4, 0.6), condition_on_previous_text=False, vad_filter=False,
                                          no_speech_threshold=0.2, log_prob_threshold=-2.0, compression_ratio_threshold=3.0,
                                          initial_prompt=prompt or None, **extra)
    palabras = []
    for s in seg:
        progreso("letra: %.0f s" % s.end)
        if E.INVENTED.search(s.text):
            continue
        for i, w in enumerate(s.words or []):
            if w.word.strip() and E.loudness(muestras, w.start, max(w.end, w.start + 0.1)) > -50:
                palabras.append((w.start, w.end, w.word.strip(), i == 0))
    return palabras, info


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--cancion", type=Path, required=True)
    p.add_argument("--ini", type=float, required=True)
    p.add_argument("--fin", type=float, required=True)
    p.add_argument("--local", type=Path, required=True)
    p.add_argument("--salida", type=Path, required=True)
    p.add_argument("--idioma", default="es")
    p.add_argument("--modelo", default=None)
    p.add_argument("--cpu", action="store_true")
    a = p.parse_args()
    if a.fin - a.ini < 2:
        raise SystemExit("El tramo es demasiado corto (mínimo 2 segundos).")
    txt = sorted(f for f in a.cancion.glob("*.txt"))[0]
    modelo, _ = U.leer_fichero(str(txt))
    cab = dict(modelo["cabeceras"])
    audio = a.cancion / cab["MP3"]
    a.local.mkdir(parents=True, exist_ok=True)
    args = argparse.Namespace(cpu=a.cpu, modelo=a.modelo, local=a.local)
    tools = E.Tools(args)
    ini0 = max(0.0, a.ini - RELLENO)
    largo = a.fin + RELLENO - ini0
    with tempfile.TemporaryDirectory(dir=str(a.local)) as tmp:
        tmp = Path(tmp)
        progreso("cortando el tramo")
        tools.ff("-ss", "%.2f" % ini0, "-t", "%.2f" % largo, "-i", audio, "-vn", "-ac", "2", "-ar", "44100", tmp / "tramo.wav")
        instr = a.cancion / cab["INSTRUMENTAL"] if cab.get("INSTRUMENTAL") and (a.cancion / cab["INSTRUMENTAL"]).exists() else None
        if instr:
            # la canción y su instrumental salen con la misma ganancia: restándolas queda la voz, sin la espera de separarla
            progreso("sacando la voz (canción menos instrumental)")
            tools.ff("-ss", "%.2f" % ini0, "-t", "%.2f" % largo, "-i", instr, "-vn", "-ac", "2", "-ar", "44100", tmp / "instr.wav")
            import soundfile as sf
            mezcla, r1 = sf.read(tmp / "tramo.wav", dtype="float32", always_2d=True)
            resto, _ = sf.read(tmp / "instr.wav", dtype="float32", always_2d=True)
            n = min(len(mezcla), len(resto))
            sf.write(tmp / "voz.wav", (mezcla[:n] - resto[:n]).clip(-1, 1), r1)
        else:
            progreso("separando la voz (puede tardar bastante sin GPU)")
            tools.separate(tmp / "tramo.wav", tmp / "voz.wav", tmp / "resto.wav")
        tools.ff("-i", tmp / "voz.wav", "-ac", "1", "-ar", E.RATE, tmp / "voz16.wav")
        import soundfile
        muestras = soundfile.read(tmp / "voz16.wav", dtype="float32")[0]
        progreso("cargando Whisper %s" % tools.model_name)
        from faster_whisper import WhisperModel
        import ctranslate2
        tipos = ctranslate2.get_supported_compute_types(tools.device)
        tipo = next((k for k in ("int8_float16", "int8_float32", "int8") if k in tipos), "default")
        tools.whisper = WhisperModel(tools.model_name, device=tools.device, download_root=str(tools.models / "whisper"), compute_type=tipo)
        idioma = None if a.idioma == "auto" else a.idioma
        prompt = pista(modelo, a.ini, a.fin)
        progreso("transcribiendo a fondo")
        palabras, info = escuchar(tools, tmp / "voz16.wav", muestras, idioma, prompt)
        idioma = idioma or info.language
        # ventanas con voz donde no ha salido nada: se vuelven a escuchar solas
        total = len(muestras) / E.RATE
        t = 0.0
        while t < total:
            b = min(total, t + VENTANA)
            if b - t > 2 and E.loudness(muestras, t, b) > -42 and not any(w[0] < b and w[1] > t for w in palabras):
                progreso("revisando %.0f–%.0f s" % (t, b))
                otra, _ = escuchar(tools, tmp / "voz16.wav", muestras, idioma, prompt, clip_timestamps=[t, b])
                palabras += [w for w in otra if w[0] >= t - 0.1 and w[1] <= b + 0.1 and not any(x[0] < w[1] and x[1] > w[0] for x in palabras)]
            t = b
        palabras.sort()
        palabras = E.trim(palabras, muestras) if palabras else []
        # solo lo que cae dentro del tramo pedido (el relleno era contexto)
        # y que no pisen frases que se conservan fuera del tramo
        fuera = []
        for l in modelo["lineas"]:
            x, y = U.segundos(modelo, l["notas"][0]["ini"]), U.segundos(modelo, l["notas"][-1]["ini"] + l["notas"][-1]["dur"])
            if not (a.ini <= (x + y) / 2 <= a.fin):          # se conservan las frases cuyo punto medio cae fuera del tramo
                fuera.append((x, y))
        palabras = [w for w in palabras if a.ini <= ini0 + (w[0] + w[1]) / 2 <= a.fin
                    and not any(x < ini0 + w[1] and ini0 + w[0] < y for x, y in fuera)]
        if not palabras:
            a.salida.write_text(json.dumps({"lineas": [], "palabras": 0, "ini": a.ini, "fin": a.fin}), encoding="utf-8")
            progreso("sin letra en ese tramo")
            return 0
        progreso("sacando el tono")
        frases = E.split_phrases(palabras, 0.7)
        for f in frases:
            f["who"] = None
        notas = E.build_notes(frases, muestras, idioma)
    beat = 15000.0 / (float(str(modelo["bpm"]).replace(",", ".")) or 300)
    lineas = {}
    for n in notas:
        ini = int(round(((ini0 + n["a"]) * 1000 - modelo["gap"]) / beat))
        dur = max(1, int(round(((ini0 + n["b"]) * 1000 - modelo["gap"]) / beat)) - ini - 1)
        lineas.setdefault(n["line"], []).append({"t": ":", "ini": ini, "dur": dur, "tono": int(n["tone"]), "txt": n["text"]})
    res = [{"voz": 1, "notas": ns, "corte": None} for _, ns in sorted(lineas.items())]
    a.salida.write_text(json.dumps({"lineas": res, "palabras": len(palabras), "ini": a.ini, "fin": a.fin, "idioma": idioma}, ensure_ascii=False), encoding="utf-8")
    progreso("hecho: %d frases" % len(res))
    return 0


if __name__ == "__main__":
    sys.exit(main())
