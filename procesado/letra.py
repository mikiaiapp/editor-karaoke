"""Limpieza y análisis de una letra pegada o subida como .txt (una frase por línea). Solo biblioteca estándar: la usan el extractor, `tramo.py`
(también en el PC, copia en `pc/`) y el servidor."""
import difflib
import re
import unicodedata

SECCION = (r"(?:intro(?:ducci[oó]n)?|verso|estrofa|estribillo|coro|pre-?\s?coro|pre-?\s?estribillo|puente|outro|final|solo|instrumental|interludio|"
           r"verse|chorus|pre-?\s?chorus|post-?\s?chorus|bridge|hook|refrain|break)")
RE_SECCION = re.compile(r"^\s*[\[(]?\s*" + SECCION + r"\s*\d*\s*(?:[:\-–].*?)?(?:\s*(?:x\s*\d+|\d+\s*x))?\s*[\])]?\s*:?\s*$", re.I)
RE_REPITE = re.compile(r"\s*[\[(]\s*(?:x\s*(\d+)|(\d+)\s*x|bis)\s*[\])]\s*$|\s+(?:x\s*(\d+)|(\d+)\s*x)\s*$", re.I)


def normal(palabra):
    t = unicodedata.normalize("NFD", palabra.lower())
    return "".join(c for c in t if c.isalnum())


# letras cirílicas que parecen latinas (se cuelan al copiar letras de internet: «shе» con una «е» rusa) → la latina
_PARECIDAS = dict(zip("аеорсхуіѕјАВЕКМНОРСТХ", "aeopcxyisjABEKMHOPCTX"))
RE_COROS = re.compile(r"\s*\([^()]*\)")


def _arreglar_palabras(linea):
    def una(m):
        w = m.group(0)
        return "".join(_PARECIDAS.get(c, c) for c in w) if re.search(r"[A-Za-z]", w) else w
    return re.sub(r"\S+", una, linea).replace("’", "'").replace("‘", "'").replace("“", '"').replace("”", '"')


def limpiar(texto, conservar_coros=False, cabeceras=False):
    """(texto limpio, informe): quita encabezados de sección («[Estribillo]», «Verso 2:», «(Intro)»), expande las repeticiones («(x2)», «bis»),
    quita los coros entre paréntesis («(Uh-huh)») salvo que se pida conservarlos, arregla letras cirílicas coladas y junta espacios.
    El informe dice qué se ha tocado para poder enseñárselo al usuario."""
    salida, secciones, repeticiones, coros = [], [], 0, 0
    for crudo in texto.replace("\r", "").replace("﻿", "").split("\n"):
        linea = _arreglar_palabras(crudo.strip())
        if not linea:
            continue
        m = RE_REPITE.search(linea)
        if RE_SECCION.match(linea[:m.start()] if m else linea):
            secciones.append(linea[:40])
            if cabeceras:                      # se deja una marca para saber qué cantantes dice el encabezado de cada parte
                salida.append("\x01" + linea)
            continue
        if not conservar_coros:
            sin = RE_COROS.sub("", linea).strip()
            if sin != linea:
                coros += len(RE_COROS.findall(linea))
                linea = sin
                if not linea:
                    continue
                m = RE_REPITE.search(linea)
        veces = 1
        if m:
            n = next((g for g in m.groups() if g), None)
            veces = max(2, min(4, int(n))) if n else 2
            linea = linea[:m.start()].strip()
            if not linea:
                continue
            repeticiones += veces - 1
        salida.extend([re.sub(r"\s+", " ", linea)] * veces)
    return "\n".join(salida), {"secciones": secciones, "repeticiones": repeticiones, "coros": coros}


def _grupos_de(cabecera):
    """Grupos de nombres de un encabezado: «[Chorus: The Weeknd & Madonna, The Weeknd]» → [["the weeknd", "madonna"], ["the weeknd"]]. Las comas
    separan partes consecutivas de la sección; «&», «y», «and» o «+», cantantes que cantan a la vez."""
    t = re.sub(r"^[\[(\s]+|[\])\s:]+$", "", cabecera)
    if ":" not in t:
        return []
    nombres = t.split(":", 1)[1]
    nombres = re.sub(r"\s*(?:x\s*\d+|\d+\s*x)\s*$", "", nombres, flags=re.I)
    return [[n.strip().lower() for n in re.split(r"\s*(?:&|\+|\band\b|\by\b|\bwith\b)\s*", g) if n.strip()] for g in nombres.split(",") if g.strip()]


def _voces_por_encabezados(bloques):
    """De los encabezados con nombres saca los dos cantantes principales (los que más salen) y, para cada línea, su voz: 1 o 2 si canta uno
    solo, 3 si cantan los dos, None si el encabezado no lo dice. bloques: [(grupos, nº de líneas)]. Devuelve (voz por línea, nombres)."""
    cuenta, primera = {}, {}
    for grupos, _ in bloques:
        for g in grupos:
            for n in g:
                cuenta[n] = cuenta.get(n, 0) + 1
                primera.setdefault(n, len(primera))
    principales = sorted(cuenta, key=lambda n: (-cuenta[n], primera[n]))[:2]          # voz 1 = el que más canta
    if len(principales) < 2:
        return None, []
    voces = []
    for grupos, n in bloques:
        for k in range(n):
            if not grupos:
                voces.append(None)
                continue
            g = grupos[min(len(grupos) - 1, k * len(grupos) // max(1, n))]
            dentro = [p for p in principales if p in g]
            voces.append(3 if len(dentro) == 2 else (principales.index(dentro[0]) + 1 if dentro else None))
    return voces, principales


def lineas_de(texto, conservar_coros=False):
    """([(quién, [palabras])], cantantes) de una letra: «quién» es 1 o 2 si la línea empieza por [Nombre] (cantante de un dúo) o si el encabezado de
    su parte nombra a un cantante («[Verse 1: The Weeknd]»), 3 = ambos, None si no hay marca. Las marcas [Nombre] de la propia línea mandan."""
    limpio, _ = limpiar(texto, conservar_coros, cabeceras=True)
    bloques, actual = [], None
    for linea in limpio.split("\n"):
        if linea.startswith("\x01"):
            actual = [_grupos_de(linea[1:]), 0]
            bloques.append(actual)
        elif actual is not None:
            actual[1] += 1
        else:
            actual = [[], 1]
            bloques.append(actual)
    por_linea, nombres_enc = _voces_por_encabezados([(g, n) for g, n in bloques])
    limpio = "\n".join(l for l in limpio.split("\n") if not l.startswith("\x01"))
    res, singers, quien, idx = [], [], None, 0
    for linea in limpio.split("\n"):
        m = re.match(r"\[([^\]]+)\]\s*:?", linea)
        if m:
            etiqueta = m.group(1).strip()
            linea = linea[m.end():].strip()
            if etiqueta.lower() in ("ambos", "los dos", "todos"):
                quien = 3
            else:
                if etiqueta not in singers:
                    singers.append(etiqueta)
                quien = min(singers.index(etiqueta) + 1, 2)
        palabras = [w for w in linea.split() if normal(w)]
        if palabras:
            if por_linea and idx < len(por_linea) and not m:
                quien = por_linea[idx]
            res.append((quien, palabras))
        idx += 1
    if por_linea and not singers:
        singers = [n.title() if n.islower() else n for n in nombres_enc]
    return res, singers[:2]


def _hueco(run, antes, despues, actividad):
    """Tiempos (ini, fin) de las palabras no oídas `run` = [(línea, palabra)] entre dos palabras oídas. Con `actividad(a, b)` (tramos con voz
    entre a y b) se reparten por el tiempo con voz; sin ella, por frases con pausas entre ellas."""
    n = len(run)
    if antes is None:
        antes = max(0.0, (despues or 0.0) - 0.45 * n)
    if despues is None:
        despues = antes + 0.45 * n
    despues = max(despues, antes + 0.05 * n)
    t = [None] * n
    if actividad:
        tramos = [(a, b) for a, b in actividad(antes, despues) if b - a > 0.02]
        total = sum(b - a for a, b in tramos)
        if total >= 0.12 * n:
            def real(v):
                for a, b in tramos:
                    if v <= b - a:
                        return a + v
                    v -= b - a
                return tramos[-1][1]
            paso = total / n
            return [(real(k * paso), real((k + 1) * paso)) for k in range(n)]
    grupos = []
    for k, (li, _) in enumerate(run):
        if grupos and grupos[-1][0] == li:
            grupos[-1][1].append(k)
        else:
            grupos.append((li, [k]))
    dur = [len(idx) * 0.4 for _, idx in grupos]
    suma, T = sum(dur), despues - antes
    if suma > T:
        dur = [d * T / suma for d in dur]
        pausa = 0.0
    else:
        pausa = (T - suma) / (len(grupos) + 1)
    x = antes + pausa
    for (li, idx), d in zip(grupos, dur):
        paso = d / len(idx)
        for q, k in enumerate(idx):
            t[k] = (x + q * paso, x + (q + 1) * paso)
        x += d + pausa
    return t


def alinear(lineas, oidas, actividad=None):
    """Pone tiempos a la letra escrita usando las palabras reconocidas en el audio [(ini, fin, palabra, …)]. Devuelve las frases
    [{"who", "words": [[ini, fin, palabra]]}] y el % de palabras que coinciden con lo oído. Lo que Whisper no oyó se reparte en los
    huecos entre palabras oídas (por el tiempo con voz si se da `actividad`), así la letra sale siempre entera."""
    escritas = [(w, i) for i, (_, ws) in enumerate(lineas) for w in ws]
    m = difflib.SequenceMatcher(None, [normal(w) for w, _ in escritas], [normal(h[2]) for h in oidas], autojunk=False)
    tiempos = [None] * len(escritas)
    acierto = 0
    for op, a, b, c, d in m.get_opcodes():
        if op == "equal":
            acierto += b - a
            for k in range(b - a):
                tiempos[a + k] = tuple(oidas[c + k][:2])
        elif op == "replace" and (b - a) <= 2 * (d - c):          # trozo parecido en tamaño: se reparte sobre lo oído (palabras mal oídas)
            ini, fin = oidas[c][0], oidas[d - 1][1]
            paso = (fin - ini) / (b - a)
            for k in range(b - a):
                tiempos[a + k] = (ini + k * paso, ini + (k + 1) * paso)
    i = 0
    while i < len(tiempos):
        if tiempos[i] is not None:
            i += 1
            continue
        j = i
        while j < len(tiempos) and tiempos[j] is None:
            j += 1
        antes = tiempos[i - 1][1] if i else None
        despues = tiempos[j][0] if j < len(tiempos) else None
        for k, tt in enumerate(_hueco(escritas[i:j], antes, despues, actividad)):
            tiempos[i + k] = tt
        i = j
    frases = [{"who": quien, "words": []} for quien, _ in lineas]
    for (palabra, linea), (a, b) in zip(escritas, tiempos):
        frases[linea]["words"].append([a, b, palabra])
    return frases, 100 * acierto / max(1, len(escritas))


RE_LRC = re.compile(r"\[(\d+):(\d{1,2}(?:[.,]\d+)?)\]")


def leer_lrc(texto):
    """[(segundos, texto)] de una letra sincronizada (LRC: «[01:23.45] frase»), ordenada por tiempo; admite varias marcas en una línea."""
    res = []
    for linea in texto.replace("\r", "").split("\n"):
        marcas = list(RE_LRC.finditer(linea))
        if not marcas:
            continue
        frase = linea[marcas[-1].end():].strip()
        for m in marcas:
            res.append((int(m.group(1)) * 60 + float(m.group(2).replace(",", ".")), frase))
    return sorted(res, key=lambda x: x[0])


def anclas_de(lineas, lrc, conservar_coros=False):
    """Para cada línea de la letra ([(quién, palabras)]) el instante del LRC en que empieza, o None. Se casan las líneas por su texto (sin tildes ni
    signos, tras la misma limpieza), así que vale aunque la letra pegada traiga encabezados o coros de más o de menos."""
    mias = [normal(" ".join(ws)) for _, ws in lineas]
    theirs, tiempos = [], []
    for t, txt in lrc:
        limpio, _ = limpiar(txt, conservar_coros)
        clave = normal(limpio.replace("\n", " "))
        if clave:
            theirs.append(clave)
            tiempos.append(t)
    anclas = [None] * len(mias)
    m = difflib.SequenceMatcher(None, mias, theirs, autojunk=False)
    for op, a, b, c, d in m.get_opcodes():
        if op == "equal" or (op == "replace" and b - a == d - c):        # mismo texto, o líneas parecidas en el mismo sitio
            for k in range(b - a):
                anclas[a + k] = tiempos[c + k]
    return anclas


def ajustar_con_lrc(frases, anclas, oidas):
    """Las frases que casi no se han oído (menos del 60 %% de sus palabras localizadas) se colocan donde dice el LRC, más el desfase global
    (mediana de lo que se separan del LRC las frases bien oídas). Dentro de la frase, las palabras se reparten por sus letras hasta la siguiente
    ancla como mucho. Devuelve (frases recolocadas, desfase en s). Modifica `frases`."""
    buenas = []
    for f in frases:
        ok = sum(1 for s0, _e, w in f["words"] if any(normal(h[2]) == normal(w) and abs(h[0] - s0) < 0.8 for h in oidas))
        buenas.append(ok / max(1, len(f["words"])))
    difs = sorted(f["words"][0][0] - a for f, a, c in zip(frases, anclas, buenas) if a is not None and c >= 0.6 and f["words"])
    delta = max(-8.0, min(8.0, difs[len(difs) // 2])) if len(difs) >= 3 else 0.0
    cambiadas = 0
    for i, (f, a, c) in enumerate(zip(frases, anclas, buenas)):
        if a is None or c >= 0.6 or not f["words"]:
            continue
        ini = a + delta
        siguiente = next((anclas[k] + delta for k in range(i + 1, len(anclas)) if anclas[k] is not None), None)
        largo = len(" ".join(w for _, _, w in f["words"]))
        fin = ini + max(2.0, 0.12 * largo + 1.0)
        if siguiente is not None:
            fin = min(fin, siguiente - 0.1)
        fin = max(fin, ini + 0.3 * len(f["words"]))
        pesos = [len(w) + 1 for _, _, w in f["words"]]
        total, x, nuevas = sum(pesos), ini, []
        for (_s, _e, w), p in zip(f["words"], pesos):
            d = (fin - ini) * p / total
            nuevas.append([x, x + d, w])
            x += d
        f["words"] = nuevas
        cambiadas += 1
    return cambiadas, delta


def analizar(texto, letra_actual="", conservar_coros=False):
    """Informe de una letra antes de alinearla: líneas, palabras, lo que se ha limpiado, avisos y cuánto se parece a la letra que ya tiene la canción."""
    limpio, inf = limpiar(texto, conservar_coros)
    lineas = [l for l in limpio.split("\n") if l.strip()]
    palabras = [w for l in lineas for w in l.split() if normal(w)]
    avisos = []
    if not lineas:
        return {"lineas": 0, "palabras": 0, "avisos": ["La letra está vacía."], "ok": False, **inf, "parecido": None}
    largas = [i + 1 for i, l in enumerate(lineas) if len(l.split()) > 22]
    if largas:
        avisos.append("Frases muy largas (%s): ¿faltan saltos de línea? Una frase por línea se alinea mejor." % ", ".join(map(str, largas[:5])))
    if len(lineas) == 1 and len(palabras) > 30:
        avisos.append("Toda la letra está en una sola línea: pon una frase por línea.")
    acordes = [i + 1 for i, l in enumerate(lineas) if re.fullmatch(r"(?:[A-G][#b]?(?:m|maj|min|dim|aug|sus)?\d*(?:/[A-G][#b]?)?\s*)+", l.strip())]
    if len(acordes) >= 2:
        avisos.append("Parece que hay líneas de acordes (%s): quítalas para que no se tomen por letra." % ", ".join(map(str, acordes[:5])))
    seguidas = 1
    for a, b in zip(lineas, lineas[1:]):
        seguidas = seguidas + 1 if normal(a) == normal(b) else 1
        if seguidas == 5:
            avisos.append("Hay una frase repetida 5 veces seguidas; ¿es correcto?")
            break
    if inf["secciones"]:
        avisos.append("Se han quitado %d encabezados de sección (%s)." % (len(inf["secciones"]), ", ".join(dict.fromkeys(inf["secciones"]))[:80]))
    voces_det, cant = lineas_de(texto, conservar_coros)
    if len(cant) == 2 and any(q for q, _ in voces_det):
        reparto = [sum(1 for q, _ in voces_det if q == v) for v in (1, 2, 3)]
        avisos.append("🎤 Dúo detectado por los encabezados: voz 1 = %s (%d frases), voz 2 = %s (%d) y ambos (%d). Se repartirán las voces al aplicar." % (cant[0], reparto[0], cant[1], reparto[1], reparto[2]))
    if inf.get("coros"):
        avisos.append("Se han quitado %d coros entre paréntesis («(Uh-huh)»…): no se cantan en el karaoke." % inf["coros"])
    if inf["repeticiones"]:
        avisos.append("Se han repetido %d frases marcadas con «x2» / «bis»." % inf["repeticiones"])
    parecido = None
    actual = [normal(w) for w in letra_actual.split() if normal(w)]
    if len(actual) >= 20:
        mias = [normal(w) for w in palabras]
        m = difflib.SequenceMatcher(None, mias, actual, autojunk=False)
        coinciden = sum(b.size for b in m.get_matching_blocks())
        parecido = round(100 * coinciden / max(1, min(len(mias), len(actual))))
        if parecido < 30:
            avisos.append("Solo coincide un %d %% con la letra reconocida ahora en la canción: comprueba que es la letra de ESTA versión (o que lo reconocido no estaba muy mal)." % parecido)
    return {"lineas": len(lineas), "palabras": len(palabras), "avisos": avisos, "ok": True, "parecido": parecido, **inf}
