"""Cola de trabajos en segundo plano (un trabajador): descargas de YouTube, conversión de vídeos en canciones UltraStar,
reconocimiento más a fondo de un tramo e instalación de las herramientas de procesado. Cada usuario ve solo los suyos."""
import glob
import json
import os
import re
import subprocess
import sys
import threading
import time

import db
import herramientas
import youtube

DATOS = os.environ.get("DATA_DIR", "/data")
AQUI = os.path.dirname(os.path.abspath(__file__))
VIDEOS = (".mp4", ".mkv", ".avi", ".webm", ".mov", ".m4v")
URL_RE = re.compile(r"https?://(?:www\.|m\.|music\.)?(?:youtube\.com|youtu\.be)/\S+", re.I)
_despertar = threading.Event()
_cancelar = set()


# ---------- Nombres ----------
_RUIDO = re.compile(r"\s*[\(\[][^)\]]*(karaoke|oficial|official|lyric|letra|video|v[ií]deo|version|versi[oó]n|hd|4k|instrumental|con letra|sing)[^)\]]*[\)\]]", re.I)


def limpio(s):
    return re.sub(r'[\\/:*?"<>|]+', "_", s or "").strip(" .")[:100] or "cancion"


def nombre_cancion(titulo):
    """«Artista - Título (Karaoke…)» → «Artista_Título»."""
    t = _RUIDO.sub("", titulo or "").strip()
    t = re.sub(r"\s*\|.*$", "", t)
    partes = re.split(r"\s+[-–—]\s+", t, maxsplit=1)
    if len(partes) == 2 and partes[0].strip() and partes[1].strip():
        t = partes[0].strip() + "_" + partes[1].strip()
    return limpio(t.replace("/", "-"))[:120]


# ---------- Cola ----------
def encolar(uid, tipo, titulo, datos):
    tid = db.trabajo_nuevo(uid, tipo, titulo, datos)
    _despertar.set()
    return tid


def cancelar(uid, tid):
    t = db.trabajo_get(tid)
    if not t or t["usuario_id"] != uid:
        return False
    if t["estado"] == "en cola":
        db.trabajo_set(tid, estado="cancelado")
    elif t["estado"] == "en curso":
        _cancelar.add(tid)
    return True


def listar(uid, limite=40):
    filas = db.q("SELECT id,tipo,estado,titulo,progreso,datos,creado,actualizado FROM trabajos WHERE usuario_id=? ORDER BY id DESC LIMIT ?", (uid, limite))
    out = []
    for f in filas:
        d = dict(f)
        datos = json.loads(d.pop("datos") or "{}")
        d["resultado"] = datos.get("resultado")
        out.append(d)
    return out


def _log(tid, texto):
    db.trabajo_set(tid, progreso=texto[-300:])


def _ejecutar(cmd, tid, env=None, filtro=None):
    """Lanza un proceso y deja su última línea como progreso. Devuelve (código, todas las líneas)."""
    p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, bufsize=1, env=env, errors="replace")
    lineas = []
    for l in p.stdout:
        l = l.rstrip()
        lineas.append(l)
        if l.startswith("##PROGRESO "):
            _log(tid, l[11:])
        elif l.strip() and not l.startswith("##") and (filtro is None or filtro(l)):
            _log(tid, l.strip())
        if tid in _cancelar:
            p.terminate()
    return p.wait(), lineas


# ---------- Tipos de trabajo ----------
def _descarga(t):
    import yt_dlp
    uid, d = t["usuario_id"], t["datos"]
    aj = db.ajustes_get(uid)
    carpeta = aj["descargas"]
    if not carpeta:
        raise RuntimeError("Elige antes la carpeta de descargas en Ajustes.")
    os.makedirs(carpeta, exist_ok=True)
    url, modo = d["url"], d.get("modo", "video")
    with yt_dlp.YoutubeDL({"quiet": True, "no_warnings": True, "ignoreerrors": True, "extract_flat": "in_playlist", "skip_download": True}) as y:
        info = y.extract_info(url, download=False)
    if not info:
        raise RuntimeError("No he podido leer ese enlace (¿privado o inexistente?).")
    entradas = [e for e in (info.get("entries") or [info]) if e]
    try:
        items = youtube.elementos_lista(DATOS, uid, url) if aj["quitar_de_lista"] else {}
    except Exception:
        items = {}
    ff = herramientas.ffmpeg()
    base = {"quiet": True, "noprogress": True, "no_warnings": True, "ignoreerrors": True, "ffmpeg_location": ff, "retries": 3}
    if modo == "audio":
        base.update({"format": "bestaudio/best", "postprocessors": [{"key": "FFmpegExtractAudio", "preferredcodec": "mp3", "preferredquality": "192"}]})
    else:
        base.update({"format": "bv*[height<=1080][vcodec^=avc1]+ba[ext=m4a]/bv*[height<=1080]+ba/b[height<=1080]/b", "merge_output_format": "mp4"})
    hechos, ficheros, avisos = 0, [], []
    for i, e in enumerate(entradas):
        if t["id"] in _cancelar:
            break
        vid = e.get("id")
        if not vid:
            continue
        nombre = nombre_cancion(e.get("title"))
        _log(t["id"], "(%d/%d) %s" % (i + 1, len(entradas), nombre))
        with yt_dlp.YoutubeDL(dict(base, outtmpl=os.path.join(carpeta, nombre + ".%(ext)s"))) as y:
            r = y.extract_info("https://www.youtube.com/watch?v=" + vid, download=True)
        if not r:
            avisos.append("no se pudo bajar «%s»" % nombre)
            continue
        hechos += 1
        fichero = os.path.join(carpeta, nombre + (".mp3" if modo == "audio" else ".mp4"))
        if os.path.exists(fichero):
            ficheros.append(os.path.basename(fichero))
        if vid in items:
            try:
                youtube.api(DATOS, uid, "DELETE", "playlistItems", id=items[vid])
            except Exception as ex:
                avisos.append("«%s» no se pudo quitar de la lista (%s)" % (nombre, getattr(ex, "code", type(ex).__name__)))
    db.trabajo_set(t["id"], datos=dict(d, resultado={"descargados": hechos, "total": len(entradas), "avisos": avisos, "ficheros": ficheros}))
    if aj["procesar"] and modo == "video" and ficheros:
        if herramientas.estado()["listo"]:
            encolar(uid, "procesar", "Convertir %d vídeo(s)" % len(ficheros), {"ficheros": ficheros})
        else:
            avisos.append("no se convierten en canciones porque las herramientas de procesado no están instaladas (Ajustes)")
    return "%d de %d descargados%s" % (hechos, len(entradas), (" · " + "; ".join(avisos)) if avisos else "")


def _procesar(t):
    uid, d = t["usuario_id"], t["datos"]
    aj = db.ajustes_get(uid)
    if not herramientas.estado()["listo"]:
        raise RuntimeError("Las herramientas de procesado no están instaladas (Ajustes → Herramientas de procesado).")
    if not aj["canciones"] or not aj["descargas"]:
        raise RuntimeError("Elige antes las carpetas de descargas y de canciones en Ajustes.")
    os.makedirs(aj["canciones"], exist_ok=True)
    cmd = [herramientas.python(), os.path.join(AQUI, "procesado", "extraer.py"), "--entrada", aj["descargas"], "--salida", aj["canciones"],
           "--local", os.path.join(DATOS, "procesado"), "--idioma", aj["idioma"]]
    if aj["modelo"]:
        cmd += ["--modelo", aj["modelo"]]
    if d.get("ficheros"):
        cmd += ["--solo", *d["ficheros"]]
    codigo, lineas = _ejecutar(cmd, t["id"], env=herramientas.entorno())
    carpetas = [l[10:] for l in lineas if l.startswith("##CARPETA ")]
    if codigo != 0 and not carpetas:
        raise RuntimeError("; ".join(l for l in lineas[-3:] if l.strip())[:300] or "falló la conversión")
    db.trabajo_set(t["id"], datos=dict(d, resultado={"canciones": carpetas}))
    return "%d canción(es) creada(s): %s" % (len(carpetas), ", ".join(carpetas))


def _tramo(t):
    uid, d = t["usuario_id"], t["datos"]
    aj = db.ajustes_get(uid)
    if not herramientas.estado()["listo"]:
        raise RuntimeError("Las herramientas de procesado no están instaladas (Ajustes → Herramientas de procesado).")
    salida = os.path.join(DATOS, "procesado", "tramo_%d.json" % t["id"])
    cmd = [herramientas.python(), os.path.join(AQUI, "procesado", "tramo.py"), "--cancion", d["cancion_ruta"], "--ini", str(d["ini"]), "--fin", str(d["fin"]),
           "--local", os.path.join(DATOS, "procesado"), "--salida", salida, "--idioma", d.get("idioma") or aj["idioma"]]
    modelo = d.get("modelo") or aj["modelo"]
    if modelo:
        cmd += ["--modelo", modelo]
    codigo, lineas = _ejecutar(cmd, t["id"], env=herramientas.entorno())
    if codigo != 0 or not os.path.exists(salida):
        raise RuntimeError("; ".join(l for l in lineas[-3:] if l.strip())[:300] or "falló el reconocimiento")
    res = json.load(open(salida, encoding="utf-8"))
    os.remove(salida)
    db.trabajo_set(t["id"], datos=dict(d, resultado=res))
    return "%d frases nuevas (%d palabras)" % (len(res["lineas"]), res.get("palabras", 0)) if res["lineas"] else "No se ha encontrado letra en ese tramo"


def _instalar(t):
    herramientas.instalar(lambda x: _log(t["id"], x), lambda: t["id"] in _cancelar)
    return "Herramientas instaladas"


TIPOS = {"descarga": _descarga, "procesar": _procesar, "tramo": _tramo, "instalar": _instalar}


def _bucle():
    while True:
        fila = db.uno("SELECT id FROM trabajos WHERE estado='en cola' ORDER BY id LIMIT 1")
        if not fila:
            _despertar.wait(5)
            _despertar.clear()
            continue
        t = db.trabajo_get(fila["id"])
        db.trabajo_set(t["id"], estado="en curso", progreso="empezando…")
        try:
            msg = TIPOS[t["tipo"]](t)
            db.trabajo_set(t["id"], estado="cancelado" if t["id"] in _cancelar else "hecho", progreso=msg)
        except Exception as e:
            sys.stderr.write("trabajo %s: %s %s\n" % (t["id"], type(e).__name__, e))
            db.trabajo_set(t["id"], estado="error", progreso=str(e)[:300] or type(e).__name__)
        _cancelar.discard(t["id"])


def iniciar():
    db.ejecutar("UPDATE trabajos SET estado='error', progreso='Interrumpido por un reinicio' WHERE estado='en curso'")
    threading.Thread(target=_bucle, daemon=True).start()
