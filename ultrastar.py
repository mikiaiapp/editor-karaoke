"""Lectura y escritura de ficheros UltraStar (.txt) y utilidades de edición. Solo librería estándar.

Modelo: {"cabeceras": [[clave, valor]], "bpm": "300", "gap": 11640, "cantantes": [p1, p2] | None,
         "lineas": [{"voz": 1|2|3, "notas": [{"t": ":", "ini": 0, "dur": 3, "tono": 5, "txt": "te "}], "corte": 34|None}]}
voz 1 = primer cantante, 2 = segundo, 3 = los dos a la vez (en el fichero va en los dos bloques P1 y P2).
"""
import re

_NOTA = re.compile(r"^([:*FRG]) +(-?\d+) +(-?\d+) +(-?\d+) ?(.*)$")
PROPIAS = ("BPM", "GAP", "DUETSINGERP1", "DUETSINGERP2")


def _num(valor, defecto):
    try:
        return float(str(valor).replace(",", "."))
    except ValueError:
        return defecto


def segundos(m, beat):
    """Segundo del vídeo en el que cae un pulso (UltraStar: 1 pulso = 15/BPM s)."""
    return m["gap"] / 1000 + beat * 15 / _num(m["bpm"], 300)


def leer(texto):
    texto = texto.lstrip("﻿")
    cab, bpm, gap, cant = [], "300", 0, [None, None]
    bloques = {None: []}          # voz → líneas
    voz, actual = None, None

    def cerrar(corte=None):
        nonlocal actual
        if actual and actual["notas"]:
            actual["corte"] = corte
            bloques.setdefault(voz, []).append(actual)
        actual = None

    duo = False
    for crudo in texto.splitlines():
        s = crudo.rstrip("\r\n")
        if not s.strip():
            continue
        if s.startswith("#"):
            k, _, v = s[1:].partition(":")
            k = k.strip().upper()
            if k == "BPM":
                bpm = v.strip()
            elif k == "GAP":
                gap = int(_num(v, 0))
            elif k == "DUETSINGERP1":
                cant[0] = v.strip()
            elif k == "DUETSINGERP2":
                cant[1] = v.strip()
            else:
                cab.append([k, v])
            continue
        if s == "E":
            break
        if s in ("P1", "P2"):
            cerrar()
            duo = True
            voz = int(s[1])
            continue
        if s[0] == "-":
            p = s[1:].split()
            cerrar(int(p[1]) if len(p) > 1 and p[1].lstrip("-").isdigit() else (int(p[0]) if p and p[0].lstrip("-").isdigit() else None))
            continue
        m = _NOTA.match(s)
        if m:
            if actual is None:
                actual = {"voz": 1, "notas": [], "corte": None}
            actual["notas"].append({"t": m.group(1), "ini": int(m.group(2)), "dur": int(m.group(3)), "tono": int(m.group(4)),
                                    "txt": m.group(5)})
    cerrar()
    lineas = []
    if not duo:
        for l in bloques.get(None, []):
            l["voz"] = 1
            lineas.append(l)
    else:
        uno, dos = bloques.get(1, []), bloques.get(2, [])
        clave = lambda l: [(n["ini"], n["dur"], n["txt"]) for n in l["notas"]]
        en_dos = {tuple(map(tuple, clave(l))): l for l in dos}
        usados = set()
        for l in uno:
            k = tuple(map(tuple, clave(l)))
            if k in en_dos:
                l["voz"] = 3
                usados.add(k)
            else:
                l["voz"] = 1
            lineas.append(l)
        for l in dos:
            if tuple(map(tuple, clave(l))) not in usados:
                l["voz"] = 2
                lineas.append(l)
        lineas.sort(key=lambda l: l["notas"][0]["ini"])
    relativo = any(k == "RELATIVE" and v.strip().lower() == "yes" for k, v in cab)
    return {"cabeceras": cab, "bpm": bpm, "gap": gap, "cantantes": cant if duo else None, "lineas": lineas, "relativo": relativo}


def escribir(m):
    m = normalizar(m)
    salida = ["#%s:%s" % (k, v) for k, v in m["cabeceras"]]
    duo = bool(m.get("cantantes")) or any(l["voz"] != 1 for l in m["lineas"])
    if duo:
        c = m.get("cantantes") or [None, None]
        salida += ["#DUETSINGERP1:%s" % (c[0] or "Voz 1"), "#DUETSINGERP2:%s" % (c[1] or "Voz 2")]
    salida += ["#BPM:%s" % m["bpm"], "#GAP:%d" % m["gap"]]
    for voz in ([1, 2] if duo else [None]):
        if voz:
            salida.append("P%d" % voz)
        propias = [l for l in m["lineas"] if l["notas"] and (voz is None or l["voz"] in (voz, 3))]
        propias.sort(key=lambda l: l["notas"][0]["ini"])
        for i, l in enumerate(propias):
            for n in l["notas"]:
                salida.append("%s %d %d %d %s" % (n["t"], n["ini"], n["dur"], n["tono"], n["txt"]))
            if i < len(propias) - 1:
                fin = l["notas"][-1]["ini"] + l["notas"][-1]["dur"]
                corte = l.get("corte")
                salida.append("- %d" % (corte if corte is not None and corte >= fin else fin))
    salida.append("E")
    return "\n".join(salida) + "\n"


# ---------- Reparto del texto corregido sobre las notas ----------
_FUERTES = "aeoáéóàèò"
_VOCALES = "aeiouáéíóúüàèìòùï"
_GRUPOS = ("pr", "br", "tr", "dr", "cr", "gr", "fr", "pl", "bl", "cl", "gl", "fl", "kr", "kl", "ch", "ll", "rr")


def _nucleos(p):
    """Posiciones (inicio, fin) de cada núcleo vocálico, separando hiatos (fuerte+fuerte o débil acentuada)."""
    res, i = [], 0
    while i < len(p):
        if p[i].lower() in _VOCALES:
            j = i + 1
            while j < len(p) and p[j].lower() in _VOCALES:
                a, b = p[j - 1].lower(), p[j].lower()
                if (a in _FUERTES and b in _FUERTES) or a in "íú" or b in "íú":
                    break
                j += 1
            res.append((i, j))
            i = j
        else:
            i += 1
    return res


def silabear(palabra):
    """Parte una palabra en sílabas (reglas simples del castellano; basta para repartir sobre notas)."""
    m = re.match(r"^([^\wáéíóúüñÁÉÍÓÚÜÑ]*)(.*?)([^\wáéíóúüñÁÉÍÓÚÜÑ]*)$", palabra, re.S)
    pre, nucleo, post = m.groups()
    nuc = _nucleos(nucleo)
    if len(nuc) <= 1:
        partes = [nucleo]
    else:
        cortes = []
        for (a1, b1), (a2, b2) in zip(nuc, nuc[1:]):
            c = nucleo[b1:a2]
            if len(c) <= 1:
                pos = b1
            elif len(c) == 2:
                pos = b1 if c.lower() in _GRUPOS else b1 + 1
            elif len(c) == 3:
                pos = b1 + 1 if c[1:].lower() in _GRUPOS else b1 + 2
            else:
                pos = b1 + 2
            cortes.append(pos)
        partes, ant = [], 0
        for c in cortes:
            partes.append(nucleo[ant:c])
            ant = c
        partes.append(nucleo[ant:])
    partes = [p for p in partes if p] or [nucleo]
    partes[0] = pre + partes[0]
    partes[-1] = partes[-1] + post
    return partes


def silabas_texto(texto):
    """Sílabas de una frase; la última de cada palabra lleva un espacio detrás (convención del fichero)."""
    out = []
    for palabra in texto.split():
        s = silabear(palabra)
        s[-1] += " "
        out += s
    return out


def _tono_en(notas, pulso):
    mejor = min(notas, key=lambda n: abs((n["ini"] + n["dur"] / 2) - pulso))
    return mejor["tono"]


def _repartir_en(notas, silabas):
    """Sílabas nuevas sobre el tramo de tiempo que ocupaban las notas viejas (repartido a partes iguales)."""
    ini = notas[0]["ini"]
    fin = notas[-1]["ini"] + notas[-1]["dur"]
    span = max(len(silabas), fin - ini)
    res = []
    for i, s in enumerate(silabas):
        a = ini + (span * i) // len(silabas)
        b = ini + (span * (i + 1)) // len(silabas)
        res.append({"t": notas[0]["t"] if notas[0]["t"] != "F" else ":", "ini": a, "dur": max(1, b - a - 1),
                    "tono": _tono_en(notas, (a + b) / 2), "txt": s})
    return res


def repartir(notas, texto):
    """Devuelve las notas con el texto corregido. Si el número de sílabas coincide, solo cambia el texto; si coincide el
    de palabras, se reparte palabra a palabra (conserva mejor los tiempos); si no, sobre toda la línea."""
    nuevas = silabas_texto(texto)
    if not notas or not nuevas:
        return notas
    if len(nuevas) == len(notas):
        return [dict(n, txt=s) for n, s in zip(notas, nuevas)]
    viejas, grupo = [], []
    for n in notas:
        grupo.append(n)
        if n["txt"].endswith(" "):
            viejas.append(grupo)
            grupo = []
    if grupo:
        viejas.append(grupo)
    palabras = texto.split()
    if len(palabras) == len(viejas):
        res = []
        for g, p in zip(viejas, palabras):
            sil = silabear(p)
            sil[-1] += " "
            res += [dict(n, txt=s) for n, s in zip(g, sil)] if len(sil) == len(g) else _repartir_en(g, sil)
        return res
    return _repartir_en(notas, nuevas)


# ---------- Ficheros (algunas canciones antiguas están en Windows-1252) ----------
def leer_fichero(ruta):
    """(modelo, codificación) del .txt."""
    crudo = open(ruta, "rb").read()
    for cod in ("utf-8-sig", "cp1252", "latin-1"):
        try:
            return leer(crudo.decode(cod)), cod
        except UnicodeDecodeError:
            continue


def escribir_fichero(ruta, modelo, codificacion="utf-8-sig"):
    cod = "utf-8" if codificacion == "utf-8-sig" and not open(ruta, "rb").read(3) == b"\xef\xbb\xbf" else codificacion
    with open(ruta, "w", encoding=cod, newline="\n") as f:
        f.write(escribir(modelo))


def normalizar(m):
    """Si alguna nota cae antes del #GAP (pulso negativo, p. ej. tras reconocer de nuevo un tramo), adelanta el GAP y desplaza todo."""
    minimo = min((n["ini"] for l in m["lineas"] for n in l["notas"]), default=0)
    if minimo < 0:
        beat = 15000.0 / (_num(m["bpm"], 300) or 300)
        m["gap"] = max(0, int(round(m["gap"] + minimo * beat)))
        for l in m["lineas"]:
            for n in l["notas"]:
                n["ini"] -= minimo
            if l.get("corte") is not None:
                l["corte"] -= minimo
    return m


def recortar_modelo(m, ini, fin=None):
    """Quita de la canción lo anterior a `ini` y lo posterior a `fin` (segundos del vídeo original) y reajusta el #GAP
    para que lo que queda coincida con el vídeo y el audio recortados. Devuelve (modelo, frases_quitadas)."""
    beat_ms = 15000.0 / (_num(m["bpm"], 300) or 300)
    quedan = []
    for l in m["lineas"]:
        a = segundos(m, l["notas"][0]["ini"])
        b = segundos(m, l["notas"][-1]["ini"] + l["notas"][-1]["dur"])
        if a >= ini - 0.5 and (fin is None or b <= fin + 0.5):
            quedan.append(l)
    quitadas = len(m["lineas"]) - len(quedan)
    m["lineas"] = quedan
    gap = m["gap"] - int(round(ini * 1000))
    if gap < 0:               # el pulso 0 cae antes del nuevo inicio: se desplazan los pulsos en lugar de usar un GAP negativo
        desp = int(round(-gap / beat_ms))
        for l in quedan:
            for n in l["notas"]:
                n["ini"] = max(0, n["ini"] - desp)
            if l.get("corte") is not None:
                l["corte"] = max(0, l["corte"] - desp)
        gap = int(round(gap + desp * beat_ms))
    m["gap"] = max(0, gap)
    return m, quitadas
