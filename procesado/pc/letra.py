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


def limpiar(texto):
    """(texto limpio, informe): quita encabezados de sección («[Estribillo]», «Verso 2:», «(Intro)»), expande las repeticiones («(x2)», «bis»),
    junta espacios y elimina líneas vacías repetidas. El informe dice qué se ha tocado para poder enseñárselo al usuario."""
    salida, secciones, repeticiones = [], [], 0
    for crudo in texto.replace("\r", "").replace("﻿", "").split("\n"):
        linea = crudo.strip()
        if not linea:
            continue
        m = RE_REPITE.search(linea)
        if RE_SECCION.match(linea[:m.start()] if m else linea):
            secciones.append(linea[:40])
            continue
        veces = 1
        if m:
            n = next((g for g in m.groups() if g), None)
            veces = max(2, min(4, int(n))) if n else 2
            linea = linea[:m.start()].strip()
            if not linea:
                continue
            repeticiones += veces - 1
        salida.extend([re.sub(r"\s+", " ", linea)] * veces)
    return "\n".join(salida), {"secciones": secciones, "repeticiones": repeticiones}


def analizar(texto, letra_actual=""):
    """Informe de una letra antes de alinearla: líneas, palabras, lo que se ha limpiado, avisos y cuánto se parece a la letra que ya tiene la canción."""
    limpio, inf = limpiar(texto)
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
