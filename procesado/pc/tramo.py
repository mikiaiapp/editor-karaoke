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
import letra as LETRA                   # noqa: E402
import afinar as AFI                    # noqa: E402

RELLENO = 2.0        # segundos de más a cada lado del tramo (contexto para Whisper)
# calidad → (haz de búsqueda, candidatos, temperaturas de reintento): «rapida» es unas 2-3 veces más rápida que «fondo»
CALIDADES = {"rapida": (3, 1, (0.0, 0.4)), "normal": (5, 3, (0.0, 0.3, 0.6)), "fondo": (10, 5, (0.0, 0.2, 0.4, 0.6))}
VENTANA = 8.0        # ventanas con voz sin letra que se revisan por separado


def progreso(pct, fase, texto):
    """Línea de progreso para la app: «porcentaje|fase|texto» (la interfaz dibuja la barra y los pasos con ella)."""
    print("##PROGRESO %d|%s|%s" % (pct, fase, texto), flush=True)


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


def escuchar(tools, voz16, muestras, idioma, prompt, calidad, avance=None, **extra):
    haz, candidatos, temperaturas = CALIDADES[calidad]
    seg, info = tools.whisper.transcribe(str(voz16), language=idioma, word_timestamps=True, beam_size=haz, best_of=candidatos,
                                          temperature=temperaturas, condition_on_previous_text=False, vad_filter=False,
                                          no_speech_threshold=0.2, log_prob_threshold=-2.0, compression_ratio_threshold=3.0,
                                          initial_prompt=prompt or None, **extra)
    palabras = []
    for s in seg:
        if avance:
            avance(s.end)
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
    p.add_argument("--txt", default=None)
    p.add_argument("--letra", type=Path, default=None, help="letra pegada (una frase por línea): se alinea con lo que se oye en lugar de usar lo que reconoce Whisper")
    p.add_argument("--lrc", type=Path, default=None, help="letra sincronizada (LRC) de la misma canción: sus tiempos colocan las frases que casi no se oyen")
    p.add_argument("--con-coros", action="store_true", help="conserva los coros entre paréntesis de la letra pegada (por defecto se quitan)")
    p.add_argument("--calidad", default="normal", choices=sorted(CALIDADES))
    a = p.parse_args()
    if a.fin - a.ini < 2 or a.fin - a.ini > (1500 if a.letra else 180):
        raise SystemExit("El tramo es demasiado corto (mínimo 2 segundos).")
    txt = (a.cancion / a.txt) if a.txt else sorted(f for f in a.cancion.glob("*.txt"))[0]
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
        progreso(3, "cortar", "cortando el tramo")
        tools.ff("-ss", "%.2f" % ini0, "-t", "%.2f" % largo, "-i", audio, "-vn", "-ac", "2", "-ar", "44100", tmp / "tramo.wav")
        instr = a.cancion / cab["INSTRUMENTAL"] if cab.get("INSTRUMENTAL") and (a.cancion / cab["INSTRUMENTAL"]).exists() else None
        if instr:
            # la canción y su instrumental salen con la misma ganancia: restándolas queda la voz, sin la espera de separarla
            progreso(8, "voz", "sacando la voz (canción menos instrumental)")
            tools.ff("-ss", "%.2f" % ini0, "-t", "%.2f" % largo, "-i", instr, "-vn", "-ac", "2", "-ar", "44100", tmp / "instr.wav")
            import soundfile as sf
            mezcla, r1 = sf.read(tmp / "tramo.wav", dtype="float32", always_2d=True)
            resto, _ = sf.read(tmp / "instr.wav", dtype="float32", always_2d=True)
            n = min(len(mezcla), len(resto))
            sf.write(tmp / "voz.wav", (mezcla[:n] - resto[:n]).clip(-1, 1), r1)
        else:
            progreso(8, "voz", "separando la voz (puede tardar bastante sin GPU)")
            tools.separate(tmp / "tramo.wav", tmp / "voz.wav", tmp / "resto.wav")
        tools.ff("-i", tmp / "voz.wav", "-ac", "1", "-ar", E.RATE, tmp / "voz16.wav")
        import soundfile
        muestras = soundfile.read(tmp / "voz16.wav", dtype="float32")[0]
        progreso(15, "modelo", "cargando Whisper %s" % tools.model_name)
        from faster_whisper import WhisperModel
        import ctranslate2
        tipos = ctranslate2.get_supported_compute_types(tools.device)
        tipo = next((k for k in ("int8_float16", "int8_float32", "int8") if k in tipos), "default")
        tools.whisper = WhisperModel(tools.model_name, device=tools.device, download_root=str(tools.models / "whisper"), compute_type=tipo)
        idioma = None if a.idioma == "auto" else a.idioma
        prompt = pista(modelo, a.ini, a.fin)
        if a.letra:                       # la letra pegada es la mejor pista de vocabulario y nombres propios
            prompt = " ".join(" ".join(ws) for _, ws in LETRA.lineas_de(a.letra.read_text(encoding="utf-8-sig", errors="replace"), a.con_coros)[0])[:400]
        total = max(1.0, len(muestras) / E.RATE)
        progreso(25, "transcribir", "transcribiendo la letra")
        palabras, info = escuchar(tools, tmp / "voz16.wav", muestras, idioma, prompt, a.calidad,
                                  lambda fin: progreso(25 + int(55 * min(1.0, fin / total)), "transcribir", "transcribiendo la letra (%d de %d s)" % (fin, total)))
        idioma = idioma or info.language
        # ventanas con voz donde no ha salido nada: se vuelven a escuchar solas
        t = 0.0
        while t < total:
            b = min(total, t + VENTANA)
            if b - t > 2 and E.loudness(muestras, t, b) > -42 and not any(w[0] < b and w[1] > t for w in palabras):
                progreso(80 + int(12 * t / total), "revisar", "revisando un hueco con voz (%.0f–%.0f s)" % (t, b))
                otra, _ = escuchar(tools, tmp / "voz16.wav", muestras, idioma, prompt, a.calidad, clip_timestamps=[t, b])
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
            progreso(100, "hecho", "sin letra en ese tramo")
            return 0
        progreso(95, "tono", "sacando el tono de cada sílaba")
        acierto, coincide, informe_letra, cantantes_letra, voces = None, [], {}, [], []
        if a.letra:
            # letra buena pegada: los tiempos salen de lo que se oye y el texto es el escrito (las palabras no oídas se reparten en el hueco)
            texto_letra = a.letra.read_text(encoding="utf-8-sig", errors="replace")
            informe_letra = LETRA.limpiar(texto_letra, a.con_coros)[1]
            lineas_letra, cantantes_letra = LETRA.lineas_de(texto_letra, a.con_coros)
            if not lineas_letra:
                raise SystemExit("La letra pegada está vacía.")

            def con_voz(x, y):          # tramos con voz (en la voz separada) entre x e y: ahí se reparten las palabras que Whisper no oyó
                cortes, t = [], x
                while t < y:
                    fin = min(y, t + 0.1)
                    if E.loudness(muestras, t, fin) > -45:
                        if cortes and abs(cortes[-1][1] - t) < 1e-6:
                            cortes[-1] = (cortes[-1][0], fin)
                        else:
                            cortes.append((t, fin))
                    t = fin
                return cortes
            frases, acierto = LETRA.alinear(lineas_letra, palabras, con_voz)
            voces = [f["who"] for f in frases]                 # voz de cada frase según la letra ([Nombre] o encabezados con cantantes)
            if a.lrc:
                # letra sincronizada: las frases mal oídas se colocan en el instante del LRC (más el desfase global medido con las bien oídas)
                anclas = LETRA.anclas_de(lineas_letra, [(t - ini0, x) for t, x in LETRA.leer_lrc(a.lrc.read_text(encoding="utf-8-sig", errors="replace"))], a.con_coros)
                recolocadas, desfase = LETRA.ajustar_con_lrc(frases, anclas, palabras)
                informe_letra["lrc"] = {"recolocadas": recolocadas, "ancladas": sum(1 for x in anclas if x is not None), "desfase": round(desfase, 2)}
            # cada frase se pega a donde empieza y acaba de verdad la voz, ANTES de medir el tono (si no, se mediría sobre la sílaba equivocada)
            n10 = len(muestras) // 160
            rms = np.sqrt((muestras[:n10 * 160].reshape(n10, 160) ** 2).mean(axis=1))
            tramos_voz, _ = AFI.tramos(0.0, (20 * np.log10(rms + 1e-9)).tolist())
            orden = sorted(range(len(frases)), key=lambda i: frases[i]["words"][0][0] if frases[i]["words"] else 0)
            nuevos = AFI.afinar([(frases[i]["words"][0][0], frases[i]["words"][-1][1]) for i in orden], tramos_voz)
            movidas = 0
            for i, (na, nb, cambio) in zip(orden, nuevos):
                f = frases[i]
                if not cambio or not f["words"]:
                    continue
                a0, b0 = f["words"][0][0], f["words"][-1][1]
                k = (nb - na) / (b0 - a0) if b0 > a0 else 1.0
                f["words"] = [[na + (s0 - a0) * k, na + (e0 - a0) * k, w] for s0, e0, w in f["words"]]
                movidas += 1
            informe_letra["afinadas"] = movidas
            # por frase: qué parte de sus palabras se oyó de verdad cerca del instante asignado (las demás se repartieron en el hueco)
            for f in frases:
                ok = sum(1 for s0, _e, w in f["words"] if any(E.normal(h[2]) == E.normal(w) and abs(h[0] - s0) < 0.8 for h in palabras))
                f["coincide"] = round(100 * ok / max(1, len(f["words"])))
            coincide = [f["coincide"] for f in frases]
        else:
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
    if coincide:
        for (idx, _ns), l in zip(sorted(lineas.items()), res):
            l["coincide"] = coincide[idx] if idx < len(coincide) else None
    duo = len(cantantes_letra) == 2 and any(v for v in voces)
    if duo:                                                   # dúo: cada frase con su voz (sin dato, la de la frase anterior)
        anterior = 1
        for (idx, _ns), l in zip(sorted(lineas.items()), res):
            v = voces[idx] if idx < len(voces) and voces[idx] in (1, 2, 3) else anterior
            l["voz"] = anterior = v
    a.salida.write_text(json.dumps({"lineas": res, "palabras": len(palabras), "ini": a.ini, "fin": a.fin, "idioma": idioma, "acierto": None if acierto is None else round(acierto), "informe_letra": informe_letra, "cantantes": cantantes_letra if duo else None}, ensure_ascii=False), encoding="utf-8")
    progreso(100, "hecho", "hecho: %d frases" % len(res) + ("" if acierto is None else " (%d %% de la letra coincide con lo que se oye)" % acierto))
    return 0


if __name__ == "__main__":
    sys.exit(main())
