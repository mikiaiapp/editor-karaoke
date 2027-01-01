#!/usr/bin/env python3
"""UltraStar Editor Karaoke: servidor web. Sirve la interfaz, los medios de cada canción (con Range) y la API: usuarios, ajustes,
edición de canciones UltraStar, descargas de YouTube y trabajos de procesado. Dependencias: bcrypt y qrcode (+ yt-dlp)."""
import base64
import json
import mimetypes
import os
import re
import shutil
import subprocess
import sys
import threading
import time
import urllib.parse
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import auth
import db
import herramientas
import ortografia
import passkeys
import trabajos
import ultrastar as u
import youtube
from procesado import afinar as afinar_mod
from procesado import letra as letra_mod

DATOS = os.environ.get("DATA_DIR", "/data")
PUERTO = int(os.environ.get("PORT", "8097"))
mimetypes.add_type("application/manifest+json", ".webmanifest")
ESTATICOS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "static")
IGNORAR = {"Nuevas", "@eaDir", "#recycle"}
BIBLIOTECA = os.path.realpath(os.environ.get("BIBLIOTECA_DIR", "/biblioteca"))     # única carpeta montada: de aquí se eligen las demás en Ajustes
_cache_lista = {}


# ---------- Canciones (la carpeta es la de cada usuario) ----------
def raiz(uid):
    c = db.ajustes_get(uid)["canciones"]
    return os.path.realpath(c) if c else ""


def partir(nombre):
    """El id de una canción es su carpeta; si la carpeta tiene varios .txt (versiones [MULTI], dúos…), las demás son «carpeta::fichero» (sin .txt)."""
    c, _, v = (nombre or "").partition("::")
    return c, (v or None)


def carpeta_segura(uid, nombre):
    r = raiz(uid)
    nombre = partir(nombre)[0]
    if not r or not nombre or "/" in nombre or "\\" in nombre or nombre in IGNORAR or nombre.startswith("."):
        return None
    ruta = os.path.realpath(os.path.join(r, nombre))
    return ruta if os.path.dirname(ruta) == r and os.path.isdir(ruta) else None


def fichero_real(carpeta, nombre):
    """Nombre real de un fichero de la carpeta aunque difiera en mayúsculas o acentos (la app de Android lee por Windows/SMB, que no distingue)."""
    import unicodedata
    if not nombre:
        return None
    if os.path.isfile(os.path.join(carpeta, nombre)):
        return nombre
    clave = unicodedata.normalize("NFC", nombre).casefold()
    try:
        for f in os.listdir(carpeta):
            if unicodedata.normalize("NFC", f).casefold() == clave:
                return f
    except OSError:
        pass
    return None


def imagen_de_portada(carpeta, cab, txt):
    """Carátula de la canción: la de #COVER; si falta o no existe, [CO].jpg o el jpg/png con el nombre del .txt; nunca el fondo [BG]."""
    real = fichero_real(carpeta, cab.get("COVER"))
    if real:
        return real
    base = os.path.splitext(os.path.basename(txt))[0]
    for ext in (" [CO].jpg", " [CO].png", ".jpg", ".jpeg", ".png", ".webp"):
        real = fichero_real(carpeta, base + ext)
        if real:
            return real
    try:
        for f in sorted(os.listdir(carpeta)):
            b = f.lower()
            if b.endswith((".jpg", ".jpeg", ".png", ".webp")) and "[bg]" not in b and "background" not in b and not f.startswith("."):
                return f
    except OSError:
        pass
    return None


def cabeceras_rapidas(ruta):
    """Líneas #CLAVE:valor del principio de un .txt (con BOM, líneas en blanco y Windows-1252)."""
    try:
        crudo = open(ruta, "rb").read(6000)
    except OSError:
        return {}
    for cod in ("utf-8-sig", "cp1252"):
        try:
            texto = crudo.decode(cod)
            break
        except UnicodeDecodeError:
            continue
    cab = {}
    for linea in texto.replace("\r", "").split("\n"):
        if not linea.strip():
            continue
        if not linea.startswith("#"):
            break
        k, _, v = linea[1:].partition(":")
        cab[k.strip().upper()] = v.strip()
    return cab


def txts_de(carpeta):
    return sorted((f for f in os.listdir(carpeta) if f.lower().endswith(".txt") and not f.startswith(".")), key=lambda f: ("[" in f, f))     # primero la versión normal, luego las [MULTI], etc.


def fichero_txt(carpeta, variante=None):
    t = txts_de(carpeta)
    if variante:
        return next((os.path.join(carpeta, f) for f in t[1:] if os.path.splitext(f)[0] == variante), None)
    return os.path.join(carpeta, t[0]) if t else None


def txt_de(uid, nombre):
    c = carpeta_segura(uid, nombre)
    return c and fichero_txt(c, partir(nombre)[1])


def id_cancion(uid, ruta):
    """«carpeta/fichero.txt» (así guarda las puntuaciones la app de Android) → id de la canción en la web."""
    carp, _, fich = str(ruta).partition("/")
    c = carpeta_segura(uid, carp)
    t = txts_de(c) if c else []
    return carp if (not t or fich == t[0] or "/" in fich) else carp + "::" + os.path.splitext(fich)[0]


_novedades_hash = {}


def _publicar_novedades(raiz_, res):
    """Escribe _novedades.json («carpeta/fichero.txt» → fecha de alta en ms) en la carpeta de canciones: la app de Android TV usa las mismas fechas, así «Novedades» es igual en las dos."""
    try:
        datos = {}
        for c in res:
            carp, var = partir(c["nombre"])
            txt = os.path.basename(fichero_txt(os.path.join(raiz_, carp), var) or "")
            if txt:
                datos[carp + "/" + txt] = int(c["anadida"] * 1000)
        cuerpo = json.dumps({"version": 1, "canciones": datos}, ensure_ascii=False, sort_keys=True)
        if _novedades_hash.get(raiz_) == hash(cuerpo):
            return
        destino = os.path.join(raiz_, "_novedades.json")
        tmp = destino + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            f.write(cuerpo)
        os.replace(tmp, destino)
        _novedades_hash[raiz_] = hash(cuerpo)
    except OSError:
        pass


def importar_cola_android(uid, raiz_):
    """La app de Android TV deja un fichero por canción en <canciones>/_cola_edicion/ («Marcar para editar»); se pasan a la cola de edición y se quitan."""
    pendientes = [os.path.join(raiz_, f) for f in os.listdir(raiz_) if f.startswith("_cola_edicion_") and f.endswith(".json")]
    carpeta = os.path.join(raiz_, "_cola_edicion")
    if os.path.isdir(carpeta):
        pendientes += [os.path.join(carpeta, f) for f in sorted(os.listdir(carpeta)) if f.endswith(".json")]
    for ruta in pendientes:
        try:
            d = json.load(open(ruta, encoding="utf-8"))
            nombre = id_cancion(uid, d.get("path", ""))
            if carpeta_segura(uid, nombre):
                quien = str(d.get("player") or "Android TV")[:40]
                ya = db.uno("SELECT id FROM cola_edicion WHERE usuario_id=? AND cancion=? AND estado='pendiente'", (uid, nombre))
                if not ya:
                    db.ejecutar("INSERT INTO cola_edicion(usuario_id,cancion,titulo,artista,marcada_por,nota,fecha) VALUES(?,?,?,?,?,?,?)",
                                (uid, nombre, str(d.get("title", ""))[:120], str(d.get("artist", ""))[:120], quien, quien + ": " + (str(d.get("note") or "marcada desde Android TV")[:200]), time.time()))
            os.remove(ruta)
        except (OSError, ValueError):
            pass


def _tono_medio(lineas):
    t = [n["tono"] for l in lineas for n in l["notas"] if n["t"] in (":", "*")]
    return round(sum(t) / len(t)) if t else -1


def tonos_cancion(modelo):
    """Tono medio de la canción y, en un dúo, el de cada voz (y quién la canta si el fichero lo dice): para aconsejar qué voz le va a cada uno."""
    ls = modelo["lineas"]
    duo = bool(modelo.get("cantantes")) or any(l["voz"] == 2 for l in ls)
    cant = modelo.get("cantantes") or [None, None]
    return {"pitch": _tono_medio(ls), "pitchA": _tono_medio([l for l in ls if l["voz"] in (1, 3)]) if duo else -1,
            "pitchB": _tono_medio([l for l in ls if l["voz"] in (2, 3)]) if duo else -1, "singerA": cant[0] or "", "singerB": cant[1] or ""}


def listar(uid):
    r = raiz(uid)
    if not r or not os.path.isdir(r):
        return []
    res = []
    for n in sorted(os.listdir(r), key=str.lower):
        c = carpeta_segura(uid, n)
        for k, fichero in enumerate(txts_de(c) if c else []):
            txt = os.path.join(c, fichero)
            nid = n if k == 0 else n + "::" + os.path.splitext(fichero)[0]
            mt = int(os.path.getmtime(txt))
            clave = (txt, mt, os.path.getsize(txt))
            if clave not in _cache_lista:
                try:
                    crudo = open(txt, "rb").read().replace(b"\r", b"")
                except OSError:
                    crudo = b""
                cab = cabeceras_rapidas(txt)
                try:
                    tonos = tonos_cancion(u.leer_fichero(txt)[0])
                except Exception:
                    tonos = {"pitch": -1, "pitchA": -1, "pitchB": -1, "singerA": "", "singerB": ""}
                _cache_lista[clave] = dict(tonos, **{"duo": b"\nP2" in crudo, "titulo": cab.get("TITLE", n), "artista": cab.get("ARTIST", ""),
                                       "genero": cab.get("GENRE", ""), "idioma": cab.get("LANGUAGE", ""), "anio": cab.get("YEAR", ""),
                                       "cover": imagen_de_portada(c, cab, txt), "video": fichero_real(c, cab.get("VIDEO"))})
            e = dict(_cache_lista[clave], nombre=nid, mtime=mt)
            m = re.search(r"\[([^\]]+)\]\s*$", os.path.splitext(fichero)[0])
            if k and m:
                e["titulo"] = "%s [%s]" % (e["titulo"], m.group(1))        # p. ej. «Felicidad [MULTI]»
            res.append(e)
    # «añadida»: igual que la app de karaoke: la primera vez que la biblioteca ve una canción; en la primera lectura de la biblioteca
    # no hay novedades (todo estaba ya) y después cada canción nueva cuenta desde el momento en que aparece.
    vistas = {x["nombre"]: x["visto"] for x in db.q("SELECT nombre, visto FROM vistas WHERE usuario_id=?", (uid,))}
    primera = not vistas
    favs = {x["nombre"] for x in db.q("SELECT nombre FROM favoritas WHERE usuario_id=?", (uid,))}
    ahora = time.time()
    veces = {}
    for p in puntuaciones_todas(uid):
        veces[p["cancion"]] = veces.get(p["cancion"], 0) + 1
    for c in res:
        c.pop("video", None)
        c["veces"] = veces.get(c["nombre"], 0)
        if c["nombre"] not in vistas:
            base = partir(c["nombre"])[0]
            vistas[c["nombre"]] = vistas[base] if base in vistas else (0 if primera else ahora)      # una versión más de una canción que ya estaba no es una novedad
            db.ejecutar("INSERT OR IGNORE INTO vistas(usuario_id,nombre,visto) VALUES(?,?,?)", (uid, c["nombre"], vistas[c["nombre"]]))
        c["anadida"] = vistas[c["nombre"]]
        c["fav"] = c["nombre"] in favs
    _publicar_novedades(r, res)
    importar_cola_android(uid, r)
    return res


def cancion(uid, nombre):
    c = carpeta_segura(uid, nombre)
    txt = txt_de(uid, nombre)
    if not txt:
        return None
    modelo, cod = u.leer_fichero(txt)
    cab = dict((k, v) for k, v in modelo["cabeceras"])
    medios = {k: fichero_real(c, cab.get(k.upper())) for k in ("video", "mp3", "instrumental")}
    medios["cover"] = imagen_de_portada(c, cab, txt)
    medios = {k: v for k, v in medios.items() if v}
    return {"nombre": nombre, "fichero": os.path.basename(txt), "codificacion": cod, "medios": medios, "modelo": modelo}


def guardar(uid, nombre, modelo):
    c = carpeta_segura(uid, nombre)
    txt = txt_de(uid, nombre)
    if not txt:
        raise ValueError("canción no encontrada")
    for l in modelo["lineas"]:
        for n in l["notas"]:
            n["ini"], n["dur"], n["tono"] = int(n["ini"]), max(1, int(n["dur"])), int(n["tono"])
            n["txt"] = str(n["txt"]).replace("\n", " ").replace("\r", "")
            if n["t"] not in (":", "*", "F", "R", "G"):
                n["t"] = ":"
    actual, cod = u.leer_fichero(txt)
    if actual.get("relativo"):
        raise ValueError("esta canción usa tiempos relativos (#RELATIVE): no se puede editar aquí")
    copias = os.path.join(DATOS, "copias", str(uid), nombre)
    os.makedirs(copias, exist_ok=True)
    copia = os.path.join(copias, time.strftime("%Y%m%d-%H%M%S") + ".txt")
    shutil.copy2(txt, copia)
    antes = os.stat(txt)
    u.escribir_fichero(txt, modelo, cod)
    os.utime(txt, (antes.st_atime, antes.st_mtime))          # editar no convierte una canción en «novedad»
    _cache_lista.clear()                                       # título, artista, género… pueden haber cambiado
    return {"ok": True}


# ---------- Cola de revisión automática: qué canciones necesitan más repaso ----------
_INVENTADA = re.compile(r"amara\.org|subt[ií]tul|suscr[ií]b|gracias por ver|^\W*(muchas )?gracias\W*$", re.I)     # lo mismo que el extractor descarta de Whisper
_cache_revision = {}


def analizar_revision(modelo):
    """Puntos de «necesidad de repaso» de una canción y sus motivos: huecos largos sin letra, frases muy cortas, frases inventadas por
    Whisper («gracias por ver»…), frases repetidas en bucle y dúos con las voces sin repartir."""
    ls = sorted((l for l in modelo["lineas"] if l["notas"]), key=lambda l: l["notas"][0]["ini"])
    if not ls:
        return 100, ["sin letra"]
    puntos, motivos = 0.0, []
    tiempo = lambda l: (u.segundos(modelo, l["notas"][0]["ini"]), u.segundos(modelo, l["notas"][-1]["ini"] + l["notas"][-1]["dur"]))
    texto = lambda l: "".join(n["txt"] for n in l["notas"]).strip()
    huecos = [tiempo(b)[0] - tiempo(a)[1] for a, b in zip(ls, ls[1:])]
    largos = [h for h in huecos if h >= 12]
    if largos:
        puntos += sum((min(h, 60) - 10) / 2 for h in largos)
        motivos.append("%d hueco%s largo%s sin letra (el mayor, %d s)" % (len(largos), "" if len(largos) == 1 else "s", "" if len(largos) == 1 else "s", max(largos)))
    cortas = [l for l in ls if len(l["notas"]) <= 1 or len(re.sub(r"\W", "", texto(l))) <= 2]
    if len(cortas) >= 3 or (len(ls) > 5 and len(cortas) / len(ls) > 0.15):
        puntos += min(30, 3 * len(cortas))
        motivos.append("%d frases muy cortas" % len(cortas))
    inventadas = [l for l in ls if _INVENTADA.search(texto(l))]
    if inventadas:
        puntos += 40 * len(inventadas)
        motivos.append("%d frase%s típica%s inventada%s por Whisper («%s»)" % ((len(inventadas),) + (("", "", "") if len(inventadas) == 1 else ("s", "s", "s")) + (texto(inventadas[0])[:30],)))
    seguidas = mayor = 1
    for a, b in zip(ls, ls[1:]):
        seguidas = seguidas + 1 if texto(a).lower() == texto(b).lower() and texto(a) else 1
        mayor = max(mayor, seguidas)
    if mayor >= 4:
        puntos += 25
        motivos.append("una frase repetida %d veces seguidas" % mayor)
    voces = [l["voz"] for l in ls if l["voz"] in (1, 2)]
    if modelo.get("cantantes") or 2 in voces:
        menor = min(voces.count(1), voces.count(2)) if voces else 0
        if len(voces) >= 6 and menor / len(voces) < 0.1:
            puntos += 35
            motivos.append("dúo con casi todas las frases de una sola voz")
    return round(puntos), motivos


def cola_revision(uid):
    r = raiz(uid)
    hechas = {f["cancion"] for f in db.q("SELECT cancion FROM revisadas WHERE usuario_id=?", (uid,))}
    marcadas = {f["cancion"] for f in db.q("SELECT cancion FROM cola_edicion WHERE usuario_id=? AND estado='pendiente'", (uid,))}
    res, total = [], 0
    for c in listar(uid):
        total += 1
        if c["nombre"] in hechas:
            continue
        txt = txt_de(uid, c["nombre"])
        if not txt:
            continue
        clave = (txt, os.path.getmtime(txt), os.path.getsize(txt))
        if clave not in _cache_revision:
            try:
                _cache_revision[clave] = analizar_revision(u.leer_fichero(txt)[0])
            except Exception:
                _cache_revision[clave] = (0, [])
        puntos, motivos = _cache_revision[clave]
        if c["nombre"] in marcadas:
            puntos, motivos = puntos + 50, ["marcada «A editar» desde el karaoke"] + motivos
        if puntos > 0:
            res.append({"nombre": c["nombre"], "titulo": c["titulo"], "artista": c["artista"], "cover": c.get("cover"), "puntos": puntos, "motivos": motivos})
    res.sort(key=lambda x: -x["puntos"])
    return {"total": total, "revisadas": len(hechas), "con_problemas": len(res), "pendientes": res[:60]}


# ---------- Buscador de letras (LRCLIB, base abierta y gratuita) ----------
def buscar_letras(texto, duracion=None):
    """Letras de LRCLIB para «artista título»: hasta 12 resultados con su letra, ordenados por lo cerca que esté su duración de la de la canción."""
    texto = (texto or "").strip()[:150]
    if not texto:
        return []
    url = "https://lrclib.net/api/search?" + urllib.parse.urlencode({"q": texto})
    with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "UltraStarMiki (editor de karaoke)"}), timeout=20) as r:
        datos = json.loads(r.read().decode("utf-8", "replace"))
    res = []
    for x in datos:
        letra = (x.get("plainLyrics") or "").strip()
        if not letra or x.get("instrumental"):
            continue
        res.append({"id": x.get("id"), "titulo": x.get("trackName", ""), "artista": x.get("artistName", ""), "album": x.get("albumName", ""),
                    "duracion": round(x.get("duration") or 0), "sincronizada": bool(x.get("syncedLyrics")), "letra": letra[:20000], "lrc": (x.get("syncedLyrics") or "")[:40000]})
    if duracion:
        res.sort(key=lambda x: abs((x["duracion"] or 0) - duracion))
    return res[:12]


# ---------- Afinado de las entradas de las frases con la voz real ----------
def afinar_cancion(uid, nombre, frases):
    """frases: [[inicio, fin], …] en segundos. Devuelve para cada una su inicio y fin ajustados a la voz de la canción (canción − instrumental)."""
    if not afinar_mod.disponible():
        return {"fiable": False, "mensaje": "Este servidor no puede analizar el audio (falta audioop)."}
    c, d = carpeta_segura(uid, nombre), cancion(uid, nombre)
    if not c or not d or "mp3" not in d["medios"]:
        return {"fiable": False, "mensaje": "La canción no tiene audio para analizar."}
    lista = [(float(a), float(b)) for a, b in frases[:1500]]
    if not lista:
        return {"fiable": False, "mensaje": "No hay frases que afinar."}
    orden = sorted(range(len(lista)), key=lambda i: lista[i][0])
    mp3 = os.path.join(c, d["medios"]["mp3"])
    instr = os.path.join(c, d["medios"]["instrumental"]) if d["medios"].get("instrumental") else None
    try:
        ini, db = afinar_mod.energia(herramientas.ffmpeg(), mp3, instr, lista[orden[0]][0] - 3, lista[orden[-1]][1] + 3)
    except (OSError, subprocess.SubprocessError) as e:
        return {"fiable": False, "mensaje": "No se ha podido leer el audio: %s" % e}
    segmentos, fraccion = afinar_mod.tramos(ini, db)
    if not instr and fraccion > 0.85:
        return {"fiable": False, "con_instrumental": False, "voz": round(fraccion, 2),
                "mensaje": "Sin versión instrumental no se distingue bien la voz de la música en esta canción: no se ha tocado nada."}
    res = afinar_mod.afinar([lista[i] for i in orden], segmentos)
    salida = [None] * len(lista)
    for pos, i in enumerate(orden):
        a, b, cambio = res[pos]
        salida[i] = {"a": round(a, 3), "b": round(b, 3), "cambio": cambio}
    return {"fiable": True, "con_instrumental": bool(instr), "voz": round(fraccion, 2), "frases": salida}


# ---------- Carátula: buscar en Deezer o subir una imagen ----------
def _tipo_imagen(b):
    if b[:3] == b"\xff\xd8\xff":
        return "jpg"
    if b[:8] == b"\x89PNG\r\n\x1a\n":
        return "png"
    if b[:4] == b"RIFF" and b[8:12] == b"WEBP":
        return "webp"
    return None


def caratulas_buscar(texto):
    """Carátulas de Deezer para «artista título»: una por álbum, con miniatura y la imagen grande."""
    if not texto.strip():
        return []
    url = "https://api.deezer.com/search?" + urllib.parse.urlencode({"q": texto[:150], "limit": 25})
    with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "UltraStarMiki"}), timeout=15) as r:
        datos = json.loads(r.read().decode("utf-8", "replace"))
    vistos, res = set(), []
    for t in datos.get("data", []):
        al = t.get("album") or {}
        grande = al.get("cover_xl") or al.get("cover_big")
        if not grande or al.get("id") in vistos:
            continue
        vistos.add(al.get("id"))
        res.append({"album": al.get("title", ""), "artista": (t.get("artist") or {}).get("name", ""), "mini": al.get("cover_medium") or grande, "url": grande})
    return res[:12]


def guardar_caratula(uid, nombre, url=None, imagen_b64=None):
    c = carpeta_segura(uid, nombre)
    txt = txt_de(uid, nombre)
    if not c or not txt:
        raise ValueError("canción no encontrada")
    if url:
        h = urllib.parse.urlparse(url)
        if h.scheme != "https" or not (h.hostname or "").endswith(".dzcdn.net"):
            raise ValueError("Solo se admiten carátulas de Deezer")
        with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "UltraStarMiki"}), timeout=20) as r:
            datos = r.read(6_000_001)
    else:
        datos = base64.b64decode((imagen_b64 or "").split(",")[-1] or "")
    if not 1000 < len(datos) <= 6_000_000:
        raise ValueError("La imagen está vacía o pesa más de 6 MB")
    ext = _tipo_imagen(datos)
    if not ext:
        raise ValueError("Formato no admitido (usa JPG, PNG o WebP)")
    modelo, cod = u.leer_fichero(txt)
    if modelo.get("relativo"):
        raise ValueError("esta canción usa tiempos relativos (#RELATIVE): no se puede editar aquí")
    base = os.path.splitext(os.path.basename(txt))[0]
    fichero = base + " [CO]." + ext
    destino = os.path.join(c, fichero)
    copias = os.path.join(DATOS, "copias", str(uid), nombre)
    os.makedirs(copias, exist_ok=True)
    sello = time.strftime("%Y%m%d-%H%M%S")
    shutil.copy2(txt, os.path.join(copias, sello + ".txt"))
    previa = imagen_de_portada(c, dict(modelo["cabeceras"]), txt)
    if previa:                                                  # la carátula anterior se guarda aparte: nunca se pierde
        shutil.copy2(os.path.join(c, previa), os.path.join(copias, sello + "_" + os.path.basename(previa)))
    with open(destino, "wb") as f:
        f.write(datos)
    cab = [list(x) for x in modelo["cabeceras"]]
    for x in cab:
        if x[0] == "COVER":
            x[1] = fichero
            break
    else:
        cab.append(["COVER", fichero])
    modelo["cabeceras"] = cab
    antes = os.stat(txt)
    u.escribir_fichero(txt, modelo, cod)
    os.utime(txt, (antes.st_atime, antes.st_mtime))
    _cache_lista.clear()
    return {"ok": True, "cover": fichero}


def dentro_de_biblioteca(ruta):
    r = os.path.realpath(ruta)
    return r == BIBLIOTECA or r.startswith(BIBLIOTECA + os.sep)


def explorar(ruta):
    """Subcarpetas de una carpeta de la biblioteca (para el selector de carpetas de Ajustes)."""
    ruta = os.path.realpath(ruta or BIBLIOTECA)
    if not dentro_de_biblioteca(ruta) or not os.path.isdir(ruta):
        ruta = BIBLIOTECA
    try:
        nombres = sorted((n for n in os.listdir(ruta) if os.path.isdir(os.path.join(ruta, n)) and not n.startswith((".", "@", "#"))), key=str.lower)
    except OSError:
        nombres = []
    padre = os.path.dirname(ruta) if ruta != BIBLIOTECA else None
    return {"ruta": ruta, "raiz": BIBLIOTECA, "padre": padre, "carpetas": nombres, "escribible": os.access(ruta, os.W_OK),
            "canciones": sum(1 for n in nombres if any(f.lower().endswith(".txt") for f in os.listdir(os.path.join(ruta, n))) ) if len(nombres) < 400 else None}


def validar_carpeta(ruta):
    if not ruta or not os.path.isabs(ruta) or not dentro_de_biblioteca(ruta):
        raise ValueError("Elige una carpeta dentro de la biblioteca (%s)." % BIBLIOTECA)
    os.makedirs(ruta, exist_ok=True)
    prueba = os.path.join(ruta, ".escritura_ek")
    try:
        open(prueba, "w").close()
        os.remove(prueba)
    except OSError:
        raise ValueError("No puedo escribir en %s (revisa los permisos o que esté montada en el docker-compose)." % ruta)
    return os.path.realpath(ruta)


# ---------- Vídeo: los navegadores solo reproducen H.264/VP8/VP9/AV1 en mp4/webm; el resto (AVI antiguos…) se convierte una vez y se guarda en caché ----------
VIDEO_DIRECTO = (".mp4", ".m4v", ".webm", ".mov")
_codecs = {}


def codec_de(ruta):
    import re as _re
    import subprocess
    clave = (ruta, os.path.getmtime(ruta), os.path.getsize(ruta))
    if clave not in _codecs:
        try:
            out = subprocess.run([herramientas.ffmpeg(), "-i", ruta], capture_output=True, timeout=30).stderr.decode("utf-8", "replace")
            m = _re.search(r"Video: (\w+)", out)
            _codecs[clave] = m.group(1).lower() if m else ""
        except Exception:
            return ""                                    # no se recuerda un fallo
    return _codecs[clave]


def video_reproducible(ruta):
    # si no se puede saber el códec de un .mp4/.webm, se da por bueno: solo se convierte lo que se sabe que no vale
    return ruta.lower().endswith(VIDEO_DIRECTO) and codec_de(ruta) in ("h264", "vp8", "vp9", "av1", "")


def hash_video(ruta):
    import hashlib
    return hashlib.sha1(("%s|%d|%d" % (ruta, os.path.getsize(ruta), int(os.path.getmtime(ruta)))).encode()).hexdigest()[:24]


def sidecar_web(carpeta, video):
    """Vídeo ya preparado para el navegador junto al original («<vídeo>.web.mp4», lo deja el PC), o None."""
    return fichero_real(carpeta, os.path.splitext(video)[0] + ".web.mp4")


def estado_video(uid, nombre):
    d = cancion(uid, nombre)
    if not d or "video" not in d["medios"]:
        return {"estado": "no"}
    c = carpeta_segura(uid, nombre)
    video = d["medios"]["video"]
    ruta = os.path.join(c, video)
    if video_reproducible(ruta):
        return {"estado": "listo", "url": "/medio/%s/%s" % (urllib.parse.quote(nombre), urllib.parse.quote(video))}
    web = sidecar_web(c, video)
    if web:
        return {"estado": "listo", "url": "/medio/%s/%s" % (urllib.parse.quote(nombre), urllib.parse.quote(web))}
    h = hash_video(ruta)
    destino = os.path.join(DATOS, "video", h + ".mp4")
    if os.path.isfile(destino):
        return {"estado": "listo", "url": "/convertido/" + h + ".mp4"}
    aj = db.ajustes_get(uid)
    tipo = "video_pc" if aj["remoto"] and aj["descargas"] else "video"          # con el PC activado, la conversión es cosa suya (más rápido que el NAS)
    for t in db.q("SELECT id,tipo,estado,progreso,datos FROM trabajos WHERE usuario_id=? AND tipo IN ('video','video_pc','videos_pc') AND estado IN ('en cola','en curso') ORDER BY id DESC", (uid,)):
        dt = json.loads(t["datos"] or "{}")
        if dt.get("hash") == h or (t["tipo"] == "video_pc" and not dt.get("cancion")):         # este vídeo, o una conversión de toda la biblioteca en curso
            return {"estado": "convirtiendo", "progreso": t["progreso"], "cola": t["estado"] == "en cola", "pc": t["tipo"] == "video_pc"}
    trabajos.encolar(uid, tipo, "Preparar el vídeo de %s%s" % (nombre[:50], " (en el PC)" if tipo == "video_pc" else ""),
                     {"origen": ruta, "destino": destino, "hash": h, "cancion": nombre})
    return {"estado": "convirtiendo", "progreso": "", "cola": True, "pc": tipo == "video_pc"}


def videos_pendientes(uid):
    """(con vídeo, que el navegador no reproduce y sin preparar): se decide por la extensión; los mp4 con códec raro se detectan al abrirlos."""
    total = pend = 0
    r = raiz(uid)
    for n in (os.listdir(r) if r and os.path.isdir(r) else []):
        c = carpeta_segura(uid, n)
        txt = c and fichero_txt(c)
        if not txt:
            continue
        v = fichero_real(c, cabeceras_rapidas(txt).get("VIDEO"))
        if not v:
            continue
        total += 1
        if not v.lower().endswith(VIDEO_DIRECTO) and not sidecar_web(c, v):
            pend += 1
    return {"pendientes": pend, "total": total}


# ---------- Puntuaciones compartidas con la app de karaoke de Android (_puntuaciones.jsonl en la carpeta de canciones) ----------
def _jsonl_ruta(uid):
    r = raiz(uid)
    return os.path.join(r, "_puntuaciones.jsonl") if r else None


def jsonl_leer(uid):
    f, filas = _jsonl_ruta(uid), []
    if not f or not os.path.isfile(f):
        return filas
    try:
        for linea in open(f, encoding="utf-8", errors="replace"):
            try:
                d = json.loads(linea)
            except ValueError:
                continue
            if isinstance(d, dict) and "player" in d and "score" in d:
                filas.append(d)
    except OSError:
        pass
    return filas


def jsonl_anadir(uid, c, carpeta, titulo, artista, jugadores, tolerancia_idx, corta=False):
    """Añade una línea por jugador con el mismo formato que la app de Android; ella la fusionará en su próxima sincronización."""
    f = _jsonl_ruta(uid)
    txt = fichero_txt(carpeta, partir(c)[1])
    if not f or not txt:
        return False
    ahora = int(time.time() * 1000)
    try:
        with open(f, "a", encoding="utf-8") as fh:
            for j in jugadores:
                fh.write(json.dumps({"time": ahora, "player": str(j.get("nombre", ""))[:40] or "Jugador", "title": ("%s - %s" % (artista, titulo)) if artista and titulo else (titulo or c),
                                     "path": partir(c)[0] + "/" + os.path.basename(txt), "score": int(j.get("puntos", 0)), "difficulty": tolerancia_idx, "short": corta, **({"singer": str(j["cantante"])} if j.get("cantante") else {})}, ensure_ascii=False) + "\n")
        return True
    except OSError:
        return False


def clave_actuacion(jugador, cancion, fecha, puntos):
    """Identifica una actuación (de la web o de Android) para poder anularla: jugador, canción, segundo y puntos."""
    return "%s|%s|%d|%d" % (jugador, cancion, int(fecha), int(puntos))


def puntuaciones_todas(uid, todas=False):
    """Todas las puntuaciones del usuario: las de la web (base de datos) y las de la app de Android (_puntuaciones.jsonl), sin duplicar
    las que la web ya copió al fichero y sin las versiones cortas de Android. Cada una: fecha (s), jugador, puntos, cancion (carpeta), titulo, clave.
    Por defecto NO entran las de 0 puntos ni las anuladas a mano (no cuentan en medias, récords, rachas ni consejos); con `todas` salen
    todas, marcadas con `cero` y `anulada`."""
    filas = [{"fecha": f["fecha"], "jugador": f["jugador"], "puntos": f["puntos"], "cancion": f["cancion"], "cantante": f["cantante"] or "",
              "titulo": ("%s - %s" % (f["artista"], f["titulo"])) if f["artista"] and f["titulo"] else (f["titulo"] or f["cancion"])}
             for f in (dict(x) for x in db.q("SELECT fecha,jugador,puntos,cancion,titulo,artista,cantante FROM puntuaciones WHERE usuario_id=? AND IFNULL(voces,'') NOT LIKE '%+corta'", (uid,)))]
    propias = [(f["jugador"], f["puntos"], f["fecha"]) for f in filas]
    for d in jsonl_leer(uid):
        t = d.get("time", 0) / 1000
        if d.get("short") or any(j == d["player"] and p == int(d["score"]) and abs(x - t) < 5 for j, p, x in propias):
            continue
        ruta = str(d.get("path", ""))
        filas.append({"fecha": t, "jugador": d["player"], "puntos": int(d["score"]), "cancion": id_cancion(uid, ruta), "titulo": d.get("title") or ruta, "cantante": str(d.get("singer") or "")})
    anuladas = {f["clave"] for f in db.q("SELECT clave FROM puntos_anulados WHERE usuario_id=?", (uid,))}
    for f in filas:
        f["clave"] = clave_actuacion(f["jugador"], f["cancion"], f["fecha"], f["puntos"])
        f["cero"], f["anulada"] = f["puntos"] <= 0, f["clave"] in anuladas
    return filas if todas else [f for f in filas if not f["cero"] and not f["anulada"]]


def dias_seguidos(tiempos):
    """(mejor racha, racha actual) de días naturales seguidos con alguna actuación; la actual sigue viva si se cantó hoy o ayer."""
    off = time.localtime().tm_gmtoff
    dias = sorted({int((t + off) // 86400) for t in tiempos})
    mejor = corrida = 0
    for i, d in enumerate(dias):
        corrida = corrida + 1 if i and d == dias[i - 1] + 1 else 1
        mejor = max(mejor, corrida)
    hoy = int((time.time() + off) // 86400)
    actual = corrida if dias and dias[-1] >= hoy - 1 else 0
    return mejor, actual


def logros_de(filas):
    """Logros de un jugador (los mismos que la app de Android) con sus puntuaciones: fecha, puntos, cancion."""
    canciones = {f["cancion"] for f in filas}
    mejor = max((f["puntos"] for f in filas), default=0)
    racha = dias_seguidos([f["fecha"] for f in filas])[0]
    por = {}
    for f in sorted(filas, key=lambda x: x["fecha"]):
        por.setdefault(f["cancion"], []).append(f["puntos"])
    supera = any(b > a for v in por.values() for a, b in zip(v, v[1:]))
    cond = [("🎤 Debut", bool(filas)), ("🎵 10 canciones distintas", len(canciones) >= 10), ("💿 50 canciones distintas", len(canciones) >= 50),
            ("⭐ Más de 5000 puntos", mejor >= 5000), ("🌟 Más de 8000 puntos", mejor >= 8000), ("📈 Superación", supera),
            ("🔥 3 días seguidos", racha >= 3), ("🏆 7 días seguidos", racha >= 7)]
    return [n for n, ok in cond if ok]


def perfil_jugador(todas, nombre):
    filas = [p for p in todas if p["jugador"] == nombre]
    mejor, actual = dias_seguidos([p["fecha"] for p in filas])
    return {"logros": logros_de(filas), "racha": mejor, "racha_actual": actual}


# ---------- Consejos según el tono de voz (mismos criterios que la app de Android) ----------
def ajuste_voz(centro, pitch):
    """-1 grave, 0 a su medida, 1 aguda (a partir de 4 semitonos de diferencia)."""
    return 0 if pitch < 0 else (1 if pitch - centro >= 4 else (-1 if pitch - centro <= -4 else 0))


def centros_voz(uid, lista=None):
    """{jugador: tono medio que suele cantar}: media de los tonos de las canciones cantadas (la mejor puntuación de cada una), ponderada por la
    puntuación. Solo con 2 canciones distintas o más."""
    tono = {c["nombre"]: c["pitch"] for c in (lista if lista is not None else listar(uid)) if c.get("pitch", -1) >= 0}
    mejor = {}
    for p in puntuaciones_todas(uid):
        if p["cancion"] in tono and p["puntos"] > 0:
            k = (p["jugador"], p["cancion"])
            mejor[k] = max(mejor.get(k, 0), p["puntos"])
    por = {}
    for (j, c), pts in mejor.items():
        por.setdefault(j, []).append((tono[c], pts))
    return {j: round(sum(t * p for t, p in v) / sum(p for _, p in v)) for j, v in por.items() if len(v) >= 2}


def consejo_voz(centros, pitch):
    """Quién debería cantar una voz de tono medio `pitch`: {"texto", "bien"} o None."""
    if pitch < 0 or not centros:
        return None
    ajustan = sorted((j for j, c in centros.items() if ajuste_voz(c, pitch) == 0), key=lambda j: abs(centros[j] - pitch))
    if ajustan:
        return {"texto": "Va con la voz de " + ", ".join(ajustan[:3]), "bien": True}
    j = min(centros, key=lambda k: abs(centros[k] - pitch))
    return {"texto": "Demasiado %s para las voces de casa (la que más se acerca: %s)" % ("aguda" if pitch > centros[j] else "grave", j), "bien": False}


def consejos_cancion(uid, nombre):
    """Consejos para la pantalla de preparar una canción: uno, o dos (uno por voz) si es un dúo."""
    lista = listar(uid)
    c = next((x for x in lista if x["nombre"] == nombre), None)
    if not c:
        return []
    centros = centros_voz(uid, lista)
    recientes = {}
    for p in puntuaciones_todas(uid):
        recientes[p["jugador"]] = max(recientes.get(p["jugador"], 0), p["fecha"])
    top = sorted(centros, key=lambda j: -recientes.get(j, 0))[:8]
    centros = {j: centros[j] for j in top}
    if c.get("duo") and c.get("pitchA", -1) >= 0 and c.get("pitchB", -1) >= 0:
        res = []
        for i, (pitch, quien) in enumerate(((c["pitchA"], c["singerA"]), (c["pitchB"], c["singerB"]))):
            x = consejo_voz(centros, pitch)
            if x:
                x["texto"] = "Voz %d%s: %s" % (i + 1, " (%s)" % quien if quien else "", x["texto"])
                res.append(x)
        return res
    x = consejo_voz(centros, c["pitch"])
    return [x] if x else []


def canciones_aconsejadas(uid, jugador):
    """Canciones que van con la voz de un jugador (a menos de 4 semitonos de su tono medio), de más a menos cercanas; en un dúo cuenta la voz que mejor le va."""
    lista = listar(uid)
    centro = centros_voz(uid, lista).get(jugador)
    if centro is None:
        return {"centro": None, "canciones": []}
    cantadas = {p["cancion"] for p in puntuaciones_todas(uid) if p["jugador"] == jugador}
    res = []
    for c in lista:
        if c.get("pitch", -1) < 0:
            continue
        opciones = [(1, c["pitchA"]), (2, c["pitchB"])] if c.get("duo") and c.get("pitchA", -1) >= 0 and c.get("pitchB", -1) >= 0 else [(0, c["pitch"])]
        voz, p = min(opciones, key=lambda o: abs(o[1] - centro))
        if ajuste_voz(centro, p) == 0:
            res.append({"nombre": c["nombre"], "titulo": c["titulo"], "artista": c["artista"], "cover": c.get("cover"), "duo": bool(c.get("duo")),
                        "voz": voz, "dif": p - centro, "cantada": c["nombre"] in cantadas})
    res.sort(key=lambda x: (abs(x["dif"]), x["cantada"]))
    return {"centro": centro, "canciones": res[:80], "total": len(res)}


# ---------- HTTP ----------
class Manejador(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    server_version = "UltraStarEditorKaraoke"

    def log_message(self, fmt, *a):
        sys.stderr.write("%s %s\n" % (self.address_string(), fmt % a))

    def _json(self, datos, codigo=200, cookies=()):
        cuerpo = json.dumps(datos, ensure_ascii=False).encode()
        self.send_response(codigo)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(cuerpo)))
        self.send_header("Cache-Control", "no-store")
        for c in cookies:
            self.send_header("Set-Cookie", c)
        self.end_headers()
        self.wfile.write(cuerpo)

    def _cookie(self, valor, segundos):
        # Secure solo cuando la petición llega por HTTPS (directa o a través de un proxy inverso que lo indique), para que también
        # funcione entrar por la dirección http de la red local
        https = (self.headers.get("X-Forwarded-Proto", "").split(",")[0].strip().lower() == "https") or (auth.APP_URL.startswith("https") and not self.headers.get("X-Forwarded-Proto"))
        seguro = "; Secure" if https else ""
        return "%s=%s; Path=/; HttpOnly; SameSite=Lax; Max-Age=%d%s" % (auth.COOKIE, valor, segundos, seguro)

    def _fichero(self, ruta, cache="no-cache"):
        tam = os.path.getsize(ruta)
        tipo = mimetypes.guess_type(ruta)[0] or "application/octet-stream"
        ini, fin, codigo = 0, tam - 1, 200
        rango = self.headers.get("Range")
        if rango:
            m = re.match(r"bytes=(\d*)-(\d*)$", rango.strip())
            if m and (m.group(1) or m.group(2)):
                if m.group(1):
                    ini = int(m.group(1))
                    fin = int(m.group(2)) if m.group(2) else tam - 1
                else:
                    ini = max(0, tam - int(m.group(2)))
                fin = min(fin, tam - 1)
                if ini > fin:
                    self.send_response(416)
                    self.send_header("Content-Range", "bytes */%d" % tam)
                    self.send_header("Content-Length", "0")
                    self.end_headers()
                    return
                codigo = 206
        self.send_response(codigo)
        self.send_header("Content-Type", tipo)
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Cache-Control", cache)
        if codigo == 206:
            self.send_header("Content-Range", "bytes %d-%d/%d" % (ini, fin, tam))
        self.send_header("Content-Length", str(fin - ini + 1))
        self.end_headers()
        if self.command == "HEAD":
            return
        with open(ruta, "rb") as f:
            f.seek(ini)
            resto = fin - ini + 1
            while resto > 0:
                trozo = f.read(min(1 << 20, resto))
                if not trozo:
                    break
                try:
                    self.wfile.write(trozo)
                except (BrokenPipeError, ConnectionResetError):
                    return
                resto -= len(trozo)

    def usuario(self):
        return auth.usuario_de_cookie(self.headers.get("Cookie"))

    def do_HEAD(self):
        self.do_GET()

    # ----- GET -----
    def do_GET(self):
        p = urllib.parse.urlparse(self.path)
        ruta = urllib.parse.unquote(p.path)
        q = urllib.parse.parse_qs(p.query)
        try:
            if ruta == "/api/auth/info":
                return self._json({"registro_abierto": auth.registro_abierto(), "hay_usuarios": db.uno("SELECT id FROM usuarios LIMIT 1") is not None})
            if ruta.startswith("/api/") or ruta.startswith("/medio/") or ruta.startswith("/convertido/"):
                us = self.usuario()
                if not us:
                    return self._json({"error": "Sesión no iniciada"}, 401)
                return self._get_privado(us, ruta, q)
            if ruta == "/":
                ruta = "/index.html"
            f = os.path.realpath(os.path.join(ESTATICOS, ruta.lstrip("/")))
            if f.startswith(os.path.realpath(ESTATICOS) + os.sep) and os.path.isfile(f):
                return self._fichero(f)
            return self._json({"error": "no encontrado"}, 404)
        except Exception as e:
            sys.stderr.write("error GET %s: %s %s\n" % (ruta, type(e).__name__, e))
            return self._json({"error": "error interno"}, 500)

    def _get_privado(self, us, ruta, q):
        uid = us["id"]
        if ruta == "/api/yo":
            return self._json({"id": uid, "correo": us["correo"], "admin": bool(us["admin"]), "totp": bool(us["totp_activo"])})
        if ruta == "/api/ajustes":
            a = db.ajustes_get(uid)
            r = {"ajustes": a, "biblioteca": BIBLIOTECA, "youtube": youtube.estado(DATOS, uid), "herramientas": herramientas.estado()}
            if us["admin"]:
                r["admin"] = {"registro_abierto": auth.registro_abierto(),
                              "usuarios": [x["correo"] for x in db.q("SELECT correo FROM usuarios ORDER BY id")]}
            return self._json(r)
        if ruta == "/api/canciones":
            return self._json(listar(uid))
        if ruta == "/api/passkeys":
            return self._json(passkeys.listar(uid))
        if ruta == "/api/video":
            return self._json(estado_video(uid, q.get("c", [""])[0]))
        if ruta == "/api/video/pendientes":
            return self._json(videos_pendientes(uid))
        if ruta.startswith("/convertido/"):
            nombre = os.path.basename(ruta)
            f = os.path.realpath(os.path.join(DATOS, "video", nombre))
            if f.startswith(os.path.realpath(os.path.join(DATOS, "video")) + os.sep) and os.path.isfile(f):
                return self._fichero(f)
            return self._json({"error": "no encontrado"}, 404)
        if ruta == "/api/revision":
            return self._json(cola_revision(uid))
        if ruta == "/api/letra/buscar":
            try:
                dur = float(q.get("t", ["0"])[0] or 0) or None
                return self._json({"resultados": buscar_letras(q.get("q", [""])[0], dur)})
            except (OSError, ValueError) as e:
                return self._json({"error": "No se ha podido buscar la letra: %s" % e}, 502)
        if ruta == "/api/caratulas/buscar":
            try:
                return self._json({"resultados": caratulas_buscar(q.get("q", [""])[0])})
            except (OSError, ValueError) as e:
                return self._json({"error": "No se ha podido buscar en Deezer: %s" % e}, 502)
        if ruta == "/api/karaoke/partidas":
            j = q.get("j", [""])[0]
            filas = sorted((f for f in puntuaciones_todas(uid, True) if f["jugador"] == j), key=lambda f: -f["fecha"])[:150]
            return self._json({"partidas": [{"clave": f["clave"], "titulo": f["titulo"], "cancion": f["cancion"], "puntos": f["puntos"], "fecha": f["fecha"],
                                             "cero": f["cero"], "anulada": f["anulada"], "cantante": f.get("cantante", "")} for f in filas]})
        if ruta == "/api/karaoke/consejo":
            return self._json({"consejos": consejos_cancion(uid, q.get("c", [""])[0])})
        if ruta == "/api/karaoke/aconsejadas":
            return self._json(canciones_aconsejadas(uid, q.get("j", [""])[0]))
        if ruta == "/api/karaoke/jugadores":
            ultimo = {f["jugador"]: f["f"] for f in db.q("SELECT jugador, MAX(fecha) AS f FROM puntuaciones WHERE usuario_id=? GROUP BY jugador", (uid,))}
            for d in jsonl_leer(uid):                      # también los jugadores de la app de Android
                ultimo[d["player"]] = max(ultimo.get(d["player"], 0), d.get("time", 0) / 1000)
            return self._json({"jugadores": [n for n, _ in sorted(ultimo.items(), key=lambda x: -x[1])][:30]})
        if ruta == "/api/cola":
            pend = db.q("SELECT id,cancion,titulo,artista,marcada_por,nota,fecha FROM cola_edicion WHERE usuario_id=? AND estado='pendiente' ORDER BY fecha", (uid,))
            hechas = db.q("SELECT id,cancion,titulo,artista,marcada_por,nota,fecha,resuelta FROM cola_edicion WHERE usuario_id=? AND estado='hecha' ORDER BY resuelta DESC LIMIT 10", (uid,))
            return self._json({"pendientes": [dict(p) for p in pend], "hechas": [dict(h) for h in hechas]})
        if ruta == "/api/karaoke/historial":
            c = q.get("c", [""])[0]
            filas = sorted((p for p in puntuaciones_todas(uid) if p["cancion"] == c), key=lambda f: (-f["puntos"], -f["fecha"]))
            return self._json({"mejores": filas[:10], "veces": len(filas)})
        if ruta == "/api/karaoke/logros":
            todas = puntuaciones_todas(uid)
            return self._json({n: perfil_jugador(todas, n) for n in q.get("j", [])[:2]})
        if ruta == "/api/karaoke/puntos":
            periodo = q.get("p", ["todo"])[0]
            ahora = time.time()
            desde = {"hoy": ahora - 86400, "semana": ahora - 7 * 86400, "mes": ahora - 30 * 86400, "anio": time.mktime((time.localtime().tm_year, 1, 1, 0, 0, 0, 0, 0, -1))}.get(periodo, 0)
            todas = puntuaciones_todas(uid)
            filas = [p for p in todas if p["fecha"] >= desde]
            por = {}
            for p in filas:
                j = por.setdefault(p["jugador"], {"nombre": p["jugador"], "veces": 0, "suma": 0, "mejor": None, "ultima": 0, "canciones": {}})
                j["veces"] += 1; j["suma"] += p["puntos"]; j["ultima"] = max(j["ultima"], p["fecha"])
                if j["mejor"] is None or p["puntos"] > j["mejor"]["puntos"]:
                    j["mejor"] = {"puntos": p["puntos"], "titulo": p["titulo"], "cancion": p["cancion"], "fecha": p["fecha"], "cantante": p.get("cantante", "")}
                m = j["canciones"].get(p["cancion"])
                if m is None or p["puntos"] > m["puntos"]:
                    j["canciones"][p["cancion"]] = {"titulo": p["titulo"], "puntos": p["puntos"], "fecha": p["fecha"], "cantante": p.get("cantante", "")}
            jugadores = []
            for j in por.values():
                j["media"] = round(j["suma"] / j["veces"])
                j["distintas"] = len(j["canciones"])
                j["mejores"] = sorted(({"cancion": k, **v} for k, v in j["canciones"].items()), key=lambda x: -x["puntos"])[:5]
                del j["canciones"], j["suma"]
                j.update(perfil_jugador(todas, j["nombre"]))
                jugadores.append(j)
            for nombre in {f["jugador"] for f in puntuaciones_todas(uid, True)} - set(por):      # solo tiene partidas a 0 o anuladas: sigue saliendo para poder restaurarlas
                jugadores.append({"nombre": nombre, "veces": 0, "media": 0, "distintas": 0, "ultima": 0, "mejores": [], "racha": 0, "racha_actual": 0, "logros": [],
                                  "mejor": {"puntos": 0, "titulo": "—", "cancion": "", "fecha": 0}})
            jugadores.sort(key=lambda j: (-j["media"], -j["veces"]))
            top = sorted(filas, key=lambda p: -p["puntos"])[:10]
            return self._json({"jugadores": jugadores, "top": top, "total": len(filas)})
        if ruta == "/api/cola":
            pend = db.q("SELECT id,cancion,titulo,artista,marcada_por,nota,fecha FROM cola_edicion WHERE usuario_id=? AND estado='pendiente' ORDER BY fecha", (uid,))
            hechas = db.q("SELECT id,cancion,titulo,artista,marcada_por,nota,fecha,resuelta FROM cola_edicion WHERE usuario_id=? AND estado='hecha' ORDER BY resuelta DESC LIMIT 10", (uid,))
            return self._json({"pendientes": [dict(p) for p in pend], "hechas": [dict(h) for h in hechas]})
        if ruta == "/api/karaoke/historial":
            c = q.get("c", [""])[0]
            filas = [dict(f) for f in db.q("SELECT fecha,jugador,puntos,notas,doradas,frases,precision,dificultad,voces FROM puntuaciones WHERE usuario_id=? AND cancion=?", (uid, c))]
            propias = [(f["jugador"], f["puntos"], f["fecha"]) for f in filas]
            for d in jsonl_leer(uid):                      # y las de la app de Android (mismo fichero de copia); las de la web ya están, no se cuentan dos veces
                f = d.get("time", 0) / 1000
                if id_cancion(uid, d.get("path", "")) == c and not d.get("short") and not any(j == d["player"] and p == int(d["score"]) and abs(t - f) < 5 for j, p, t in propias):
                    filas.append({"fecha": f, "jugador": d["player"], "puntos": int(d["score"]), "dificultad": "", "voces": "android"})
            filas.sort(key=lambda f: (-f["puntos"], -f["fecha"]))
            return self._json({"mejores": filas[:10], "veces": len(filas)})
        if ruta == "/api/explorar":
            return self._json(explorar(q.get("ruta", [""])[0]))
        if ruta == "/api/cancion":
            d = cancion(uid, q.get("c", [""])[0])
            return self._json(d) if d else self._json({"error": "no encontrada"}, 404)
        if ruta == "/api/trabajos":
            return self._json(trabajos.listar(uid))
        if ruta.startswith("/medio/"):
            nombre, _, fichero = ruta[len("/medio/"):].partition("/")
            c = carpeta_segura(uid, nombre)
            real = c and fichero_real(c, fichero)
            f = c and real and os.path.realpath(os.path.join(c, real))
            if f and os.path.dirname(f) == c and os.path.isfile(f):
                return self._fichero(f)
        return self._json({"error": "no encontrado"}, 404)

    # ----- DELETE -----
    def do_DELETE(self):
        ruta = urllib.parse.unquote(urllib.parse.urlparse(self.path).path)
        try:
            origen = self.headers.get("Origin")
            permitidos = {self.headers.get("Host"), self.headers.get("X-Forwarded-Host"), urllib.parse.urlparse(auth.APP_URL).netloc}
            if origen and urllib.parse.urlparse(origen).netloc not in permitidos:
                return self._json({"error": "Origen no permitido"}, 403)
            us = self.usuario()
            if not us:
                return self._json({"error": "Sesión no iniciada"}, 401)
            if ruta.startswith("/api/passkeys/"):
                return self._json(passkeys.eliminar(us, ruta[len("/api/passkeys/"):]))
            return self._json({"error": "no encontrado"}, 404)
        except passkeys.ErrorPK as e:
            return self._json({"error": str(e)}, e.codigo)
        except Exception as e:
            sys.stderr.write("error DELETE %s: %s %s\n" % (ruta, type(e).__name__, e))
            return self._json({"error": "error interno"}, 500)

    # ----- POST -----
    def do_POST(self):
        ruta = urllib.parse.urlparse(self.path).path
        try:
            origen = self.headers.get("Origin")
            permitidos = {self.headers.get("Host"), self.headers.get("X-Forwarded-Host"), urllib.parse.urlparse(auth.APP_URL).netloc}
            if origen and urllib.parse.urlparse(origen).netloc not in permitidos:
                return self._json({"error": "Origen no permitido"}, 403)
            n = int(self.headers.get("Content-Length") or 0)
            if n > 5_000_000:
                return self._json({"error": "demasiado grande"}, 413)
            d = json.loads(self.rfile.read(n) or b"{}")
            if ruta.startswith("/api/passkeys/login/"):
                return self._post_passkeys_acceso(ruta, d)
            if ruta.startswith("/api/auth/") and ruta != "/api/auth/cambiar":
                return self._post_auth(ruta, d)
            us = self.usuario()
            if not us:
                return self._json({"error": "Sesión no iniciada"}, 401)
            return self._post_privado(us, ruta, d)
        except (auth.ErrorAuth, passkeys.ErrorPK) as e:
            return self._json({"error": str(e)}, e.codigo)
        except (KeyError, ValueError, TypeError) as e:
            return self._json({"error": "petición no válida: %s" % (e if isinstance(e, ValueError) else type(e).__name__)}, 400)
        except Exception as e:
            sys.stderr.write("error POST %s: %s %s\n" % (ruta, type(e).__name__, e))
            return self._json({"error": "error interno"}, 500)

    def _post_auth(self, ruta, d):
        acc = ruta[len("/api/auth/"):]
        if acc == "registro":
            return self._json(auth.registrar(d.get("correo"), d.get("clave")))
        if acc == "verificar":
            return self._json(auth.verificar(d.get("token")))
        if acc == "reenviar":
            return self._json(auth.reenviar(d.get("correo")))
        if acc == "acceso":
            r = auth.acceso(d.get("correo"), d.get("clave"))
            if "sesion" in r:
                return self._json({"ok": True}, cookies=[self._cookie(r.pop("sesion"), 30 * 86400)])
            return self._json(r)
        if acc == "acceso2fa":
            r = auth.acceso_2fa(d.get("token"), d.get("codigo"))
            return self._json({"ok": True}, cookies=[self._cookie(r["sesion"], 30 * 86400)])
        if acc == "olvide":
            return self._json(auth.olvide(d.get("correo")))
        if acc == "restablecer":
            return self._json(auth.restablecer(d.get("token"), d.get("nueva")))
        if acc == "salir":
            return self._json({"ok": True}, cookies=[self._cookie("", 0)])
        return self._json({"error": "no encontrado"}, 404)

    def _post_passkeys_acceso(self, ruta, d):
        if not passkeys.DISPONIBLE:
            return self._json({"error": "Las claves de acceso no están disponibles en este servidor"}, 404)
        if ruta == "/api/passkeys/login/options":
            return self._json(passkeys.opciones_acceso(self.headers, auth.APP_URL))
        if ruta == "/api/passkeys/login/verify":
            us = passkeys.verificar_acceso(self.headers, auth.APP_URL, d)
            # la verificación de usuario del dispositivo cuenta como contraseña y segundo factor: sesión completa de 30 días
            return self._json({"ok": True, "username": us["correo"]}, cookies=[self._cookie(auth.sesion_de(us), 30 * 86400)])
        return self._json({"error": "no encontrado"}, 404)

    def _post_privado(self, us, ruta, d):
        uid = us["id"]
        if ruta.startswith("/api/passkeys/register/"):
            if not passkeys.DISPONIBLE:
                return self._json({"error": "Las claves de acceso no están disponibles en este servidor"}, 404)
            if ruta.endswith("/options"):
                return self._json(passkeys.opciones_registro(us, self.headers, auth.APP_URL))
            if ruta.endswith("/verify"):
                return self._json(passkeys.verificar_registro(us, self.headers, auth.APP_URL, d))
        if ruta == "/api/auth/cambiar":
            return self._json(auth.cambiar_clave(us, d.get("actual"), d.get("nueva")))
        if ruta == "/api/2fa/preparar":
            return self._json(auth.totp_preparar(us))
        if ruta == "/api/2fa/confirmar":
            return self._json(auth.totp_confirmar(us, d.get("codigo")))
        if ruta == "/api/2fa/quitar":
            return self._json(auth.totp_quitar(us, d.get("codigo")))
        if ruta == "/api/ajustes":
            nuevo = {}
            for k in ("descargas", "canciones"):
                if k in d and str(d[k]).strip():
                    nuevo[k] = validar_carpeta(str(d[k]).strip())
            for k in ("procesar", "quitar_de_lista", "remoto"):
                if k in d:
                    nuevo[k] = bool(d[k])
            for k in ("idioma", "modelo"):
                if k in d:
                    nuevo[k] = str(d[k]).strip()
            if nuevo.get("modelo") not in (None, "", "tiny", "base", "small", "medium", "large-v3"):
                raise ValueError("Modelo no válido")
            return self._json({"ajustes": db.ajustes_set(uid, nuevo)})
        if ruta == "/api/video/biblioteca":
            aj = db.ajustes_get(uid)
            if not (aj["remoto"] and aj["descargas"]):
                raise ValueError("Activa antes «Usar el PC» en Ajustes (la conversión de toda la biblioteca se hace allí).")
            ya = db.uno("SELECT id FROM trabajos WHERE usuario_id=? AND tipo='video_pc' AND estado IN ('en cola','en curso') AND datos NOT LIKE '%\"cancion\"%'", (uid,))
            if ya:
                raise ValueError("Ya hay una conversión de la biblioteca en marcha.")
            return self._json({"id": trabajos.encolar(uid, "video_pc", "Preparar los vídeos antiguos de toda la biblioteca (en el PC)", {})})
        if ruta == "/api/cola/marcar":
            if not carpeta_segura(uid, d["c"]):
                raise ValueError("canción no encontrada")
            nota = str(d.get("nota", "")).strip()[:300]
            quien = str(d.get("jugador", "")).strip()[:40] or "Un jugador"
            ya = db.uno("SELECT id, nota FROM cola_edicion WHERE usuario_id=? AND cancion=? AND estado='pendiente'", (uid, d["c"]))
            if ya:                                    # ya estaba en la cola: se añade la nota nueva
                if nota:
                    db.ejecutar("UPDATE cola_edicion SET nota=?, fecha=? WHERE id=?", ((ya["nota"] + " · " if ya["nota"] else "") + quien + ": " + nota, time.time(), ya["id"]))
                return self._json({"ok": True, "ya": True})
            db.ejecutar("INSERT INTO cola_edicion(usuario_id,cancion,titulo,artista,marcada_por,nota,fecha) VALUES(?,?,?,?,?,?,?)",
                        (uid, d["c"], str(d.get("titulo", ""))[:120], str(d.get("artista", ""))[:120], quien, (quien + ": " + nota) if nota else "", time.time()))
            return self._json({"ok": True, "ya": False})
        if ruta == "/api/cola/resolver":
            db.ejecutar("UPDATE cola_edicion SET estado='hecha', resuelta=? WHERE id=? AND usuario_id=?", (time.time(), int(d["id"]), uid))
            return self._json({"ok": True})
        if ruta == "/api/karaoke/resultado":
            if not carpeta_segura(uid, d["c"]):
                raise ValueError("canción no encontrada")
            ahora = time.time()
            for j in d.get("jugadores", [])[:2]:
                db.ejecutar("INSERT INTO puntuaciones(usuario_id,cancion,titulo,artista,fecha,jugador,puntos,notas,doradas,frases,precision,dificultad,voces,cantante) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                            (uid, d["c"], str(d.get("titulo", ""))[:120], str(d.get("artista", ""))[:120], ahora, str(j.get("nombre", ""))[:40] or "Jugador",
                             int(j.get("puntos", 0)), int(j.get("notas", 0)), int(j.get("doradas", 0)), int(j.get("frases", 0)), int(j.get("precision", 0)),
                             str(d.get("dificultad", ""))[:20], str(d.get("voces", ""))[:20], str(j.get("cantante", ""))[:60]))
            dif = {"difícil": 2, "normal": 1, "fácil": 0}.get(str(d.get("dificultad", "")), 0)
            compartido = jsonl_anadir(uid, d["c"], carpeta_segura(uid, d["c"]), str(d.get("titulo", "")), str(d.get("artista", "")), d.get("jugadores", [])[:2], dif, bool(d.get("corta")))
            return self._json({"ok": True, "compartido": compartido})
        if ruta == "/api/letra/afinar":
            return self._json(afinar_cancion(uid, d.get("c", ""), d.get("frases") or []))
        if ruta == "/api/letra/analizar":
            txt = txt_de(uid, d.get("c", ""))
            if not txt:
                raise ValueError("canción no encontrada")
            modelo = u.leer_fichero(txt)[0]
            actual = " ".join("".join(n["txt"] for n in l["notas"]) for l in modelo["lineas"])
            return self._json(letra_mod.analizar(str(d.get("letra") or "")[:40000], actual, bool(d.get("coros"))))
        if ruta == "/api/ortografia":
            palabras = [str(p)[:40] for p in (d.get("palabras") or [])[:3000]]
            ign = [f["palabra"] for f in db.q("SELECT palabra FROM orto_ignoradas WHERE usuario_id=?", (uid,))]
            try:
                r = ortografia.revisar(str(d.get("idioma") or ""), palabras, ign)
            except ImportError:
                return self._json({"error": "Falta el corrector (spylls): hay que redesplegar el servidor con la versión nueva"}, 503)
            except OSError as e:
                return self._json({"error": "No se ha podido descargar el diccionario: %s" % e}, 502)
            return self._json(r)
        if ruta == "/api/ortografia/ignorar":
            w = ortografia.limpiar(str(d.get("palabra", ""))).lower()[:40]
            if w:
                db.ejecutar("INSERT OR IGNORE INTO orto_ignoradas(usuario_id,palabra) VALUES(?,?)", (uid, w))
            return self._json({"ok": True})
        if ruta == "/api/karaoke/anular":
            clave = str(d.get("clave", ""))[:300]
            if not clave:
                raise ValueError("falta la partida")
            if d.get("anular", True):
                db.ejecutar("INSERT OR IGNORE INTO puntos_anulados(usuario_id,clave) VALUES(?,?)", (uid, clave))
            else:
                db.ejecutar("DELETE FROM puntos_anulados WHERE usuario_id=? AND clave=?", (uid, clave))
            return self._json({"ok": True})
        if ruta == "/api/revision/marcar":
            if not carpeta_segura(uid, d.get("c", "")):
                raise ValueError("canción no encontrada")
            if d.get("hecha", True):
                db.ejecutar("INSERT OR REPLACE INTO revisadas(usuario_id,cancion,fecha) VALUES(?,?,?)", (uid, d["c"], time.time()))
            else:
                db.ejecutar("DELETE FROM revisadas WHERE usuario_id=? AND cancion=?", (uid, d["c"]))
            return self._json({"ok": True})
        if ruta == "/api/cancion/caratula":
            try:
                return self._json(guardar_caratula(uid, d.get("c", ""), d.get("url"), d.get("imagen")))
            except OSError as e:
                return self._json({"error": "No se ha podido guardar la carátula: %s" % e}, 502)
        if ruta == "/api/cancion/borrar":
            c = carpeta_segura(uid, d.get("c", ""))
            txt = txt_de(uid, d.get("c", ""))
            if not c or not txt:
                return self._json({"error": "canción no encontrada"}, 404)
            papelera = os.path.join(raiz(uid), ".papelera")
            os.makedirs(papelera, exist_ok=True)
            destino = os.path.join(papelera, os.path.basename(c) + "__" + time.strftime("%Y%m%d-%H%M%S"))
            if len(txts_de(c)) > 1:                          # varias versiones en la carpeta: solo se quita esta; el vídeo y el audio son de todas
                os.makedirs(destino)
                shutil.move(txt, destino)
            else:
                shutil.move(c, destino)      # nunca se borra de verdad: se mueve a la papelera de la biblioteca
            _cache_lista.clear()
            return self._json({"ok": True, "papelera": os.path.basename(destino)})
        if ruta == "/api/favorita":
            if not carpeta_segura(uid, d["c"]):
                raise ValueError("canción no encontrada")
            if d.get("valor"):
                db.ejecutar("INSERT OR IGNORE INTO favoritas(usuario_id,nombre) VALUES(?,?)", (uid, d["c"]))
            else:
                db.ejecutar("DELETE FROM favoritas WHERE usuario_id=? AND nombre=?", (uid, d["c"]))
            return self._json({"ok": True})
        if ruta == "/api/explorar/crear":
            padre = os.path.realpath(d.get("ruta", ""))
            nombre = re.sub(r'[\\/:*?"<>|]+', "_", str(d.get("nombre", "")).strip()).strip(" .")
            if not nombre or not dentro_de_biblioteca(padre):
                raise ValueError("Nombre de carpeta no válido.")
            os.makedirs(os.path.join(padre, nombre), exist_ok=True)
            return self._json(explorar(os.path.join(padre, nombre)))
        if ruta == "/api/admin/registro":
            if not us["admin"]:
                return self._json({"error": "Solo el administrador"}, 403)
            db.global_set("registro_abierto", "true" if d.get("abierto") else "false")
            return self._json({"registro_abierto": auth.registro_abierto()})
        if ruta == "/api/guardar":
            return self._json(guardar(uid, d["c"], d["modelo"]))
        if ruta == "/api/repartir":
            return self._json({"notas": u.repartir(d["notas"], d["texto"])})
        # ---- trabajos ----
        if ruta == "/api/trabajos/descargar":
            m = trabajos.URL_RE.search(d.get("url", ""))
            if not m:
                raise ValueError("Pega un enlace de YouTube (vídeo o lista).")
            url = m.group(0).rstrip(").,;")
            modo = "audio" if d.get("modo") == "audio" else "video"
            return self._json({"id": trabajos.encolar(uid, "descarga", "Descargar " + url[:80], {"url": url, "modo": modo})})
        if ruta == "/api/trabajos/tramo":
            c = carpeta_segura(uid, d["c"])
            if not c:
                raise ValueError("canción no encontrada")
            ini, fin = float(d["ini"]), float(d["fin"])
            letra = str(d.get("letra") or "").strip()[:20000]
            if fin - ini < 2 or fin - ini > (1500 if letra else 180):
                raise ValueError("El tramo debe durar entre 2 segundos y " + ("25 minutos." if letra else "3 minutos."))
            datos = {"cancion": d["c"], "cancion_ruta": c, "txt": os.path.basename(txt_de(uid, d["c"]) or ""), "ini": ini, "fin": fin, "idioma": d.get("idioma", ""), "modelo": d.get("modelo", ""), "calidad": d.get("calidad", "normal")}
            if letra:
                datos["letra"] = letra
                datos["coros"] = bool(d.get("coros"))
                if d.get("lrc"):
                    datos["lrc"] = str(d["lrc"])[:60000]
            return self._json({"id": trabajos.encolar(uid, "tramo", ("Alinear letra en %s (%s–%s)" if letra else "Reconocer %s (%s–%s)") % (d["c"][:40], int(ini), int(fin)), datos)})
        if ruta == "/api/trabajos/voces":
            c = carpeta_segura(uid, d["c"])
            if not c:
                raise ValueError("canción no encontrada")
            frases = [[float(a), float(b)] for a, b in (d.get("frases") or [])[:1500]]
            if len(frases) < 6:
                raise ValueError("Hacen falta al menos 6 frases para distinguir dos voces.")
            datos = {"cancion": d["c"], "cancion_ruta": c, "txt": os.path.basename(txt_de(uid, d["c"]) or ""), "frases": frases}
            return self._json({"id": trabajos.encolar(uid, "voces", "Repartir voces de %s" % d["c"][:50], datos)})
        if ruta == "/api/trabajos/recortar":
            c = carpeta_segura(uid, d["c"])
            if not c:
                raise ValueError("canción no encontrada")
            ini = float(d.get("ini") or 0)
            fin = float(d["fin"]) if d.get("fin") not in (None, "") else None
            if ini < 0 or (ini == 0 and fin is None) or (fin is not None and fin - ini < 5):
                raise ValueError("Indica qué parte quitar (debe quedar al menos 5 segundos).")
            datos = {"cancion": d["c"], "cancion_ruta": c, "txt": os.path.basename(txt_de(uid, d["c"]) or ""), "ini": ini, "fin": fin, "rapido": bool(d.get("rapido", True))}
            que = ("el principio hasta %ds" % ini) if fin is None else (("el final desde %ds" % fin) if ini == 0 else "fuera de %d–%ds" % (ini, fin))
            return self._json({"id": trabajos.encolar(uid, "recorte", "Recortar %s (%s)" % (d["c"][:40], que), datos)})
        if ruta == "/api/trabajos/limpiar":
            db.ejecutar("DELETE FROM trabajos WHERE usuario_id=? AND estado IN ('hecho','error','cancelado')", (uid,))
            return self._json({"ok": True})
        if ruta == "/api/trabajos/cancelar":
            return self._json({"ok": trabajos.cancelar(uid, int(d["id"]))})
        if ruta == "/api/herramientas/instalar":
            if herramientas.estado()["listo"]:
                raise ValueError("Las herramientas ya están instaladas.")
            return self._json({"id": trabajos.encolar(uid, "instalar", "Instalar herramientas de procesado", {})})
        # ---- YouTube ----
        if ruta == "/api/youtube/credenciales":
            youtube.guardar_credenciales(DATOS, uid, d.get("json", ""))
            return self._json(youtube.estado(DATOS, uid))
        if ruta == "/api/youtube/enlace":
            return self._json({"enlace": youtube.enlace(DATOS, uid)})
        if ruta == "/api/youtube/canjear":
            youtube.canjear(DATOS, uid, d.get("entrada", ""))
            return self._json(youtube.estado(DATOS, uid))
        if ruta == "/api/youtube/quitar":
            youtube.quitar(DATOS, uid)
            return self._json(youtube.estado(DATOS, uid))
        return self._json({"error": "no encontrado"}, 404)


def vigilar_bibliotecas(cada=120):
    """Cada pocos minutos mira la carpeta de canciones de cada usuario, para que «Novedades» cuente desde que llega la canción
    y no desde que alguien abre la lista."""
    while True:
        time.sleep(cada)
        try:
            for fila in db.q("SELECT id FROM usuarios WHERE verificado=1"):
                if db.ajustes_get(fila["id"])["canciones"]:
                    listar(fila["id"])
        except Exception as e:
            sys.stderr.write("vigilante de la biblioteca: %s %s\n" % (type(e).__name__, e))


def main():
    if not auth.JWT_SECRET:
        raise SystemExit("Falta la variable JWT_SECRET (cadena larga y aleatoria). La app no arranca sin ella.")
    db.iniciar(os.path.join(DATOS, "app.db"))
    trabajos.iniciar()
    threading.Thread(target=vigilar_bibliotecas, daemon=True).start()
    srv = ThreadingHTTPServer(("0.0.0.0", PUERTO), Manejador)
    srv.daemon_threads = True
    print("UltraStar Editor Karaoke en el puerto %d" % PUERTO, flush=True)
    srv.serve_forever()


if __name__ == "__main__":
    main()
