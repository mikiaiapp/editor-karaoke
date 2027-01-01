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
import ultrastar as u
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
        d["cpu"] = datos.get("cpu")
        out.append(d)
    return out


def _log(tid, texto):
    db.trabajo_set(tid, progreso=texto[-300:])


def _vigilar_cpu(pid, tid):
    """Cada 5 s mide cuánta CPU gasta el proceso (en %% de un núcleo) y la deja en el trabajo: así la interfaz demuestra que sigue vivo."""
    import time as _t
    def ticks():
        try:
            c = open("/proc/%d/stat" % pid).read().rsplit(")", 1)[1].split()
            return int(c[11]) + int(c[12])
        except (OSError, IndexError, ValueError):
            return None
    antes, t0 = ticks(), _t.time()
    while antes is not None:
        _t.sleep(5)
        ahora, t1 = ticks(), _t.time()
        if ahora is None:
            return
        pct = int(round((ahora - antes) / os.sysconf("SC_CLK_TCK") / max(0.1, t1 - t0) * 100))
        antes, t0 = ahora, t1
        try:
            fila = db.trabajo_get(tid)
            if not fila or fila["estado"] != "en curso":
                return
            d = fila["datos"]
            d["cpu"] = pct
            db.trabajo_set(tid, datos=d)
        except Exception:
            return


def _ejecutar(cmd, tid, env=None, filtro=None):
    """Lanza un proceso y deja su última línea como progreso. Devuelve (código, todas las líneas)."""
    p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, bufsize=1, env=env, errors="replace")
    threading.Thread(target=_vigilar_cpu, args=(p.pid, tid), daemon=True).start()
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
def _asegurar_h264(ruta, tid):
    """Los vídeos descargados deben poder reproducirse en el navegador: mp4 con vídeo H.264. Si no lo es (VP9/AV1/HEVC…), se recodifica."""
    ff = herramientas.ffmpeg()
    salida = subprocess.run([ff, "-i", ruta], capture_output=True, text=True, errors="replace").stderr
    m = re.search(r"Video: (\w+)", salida)
    if not m or m.group(1).lower() == "h264":
        return False
    _log(tid, "recodificando a H.264 para que el navegador lo reproduzca: " + os.path.basename(ruta))
    tmp = ruta + ".h264.mp4"
    r = subprocess.run([ff, "-y", "-v", "error", "-i", ruta, "-c:v", "libx264", "-preset", "veryfast", "-crf", "22", "-pix_fmt", "yuv420p",
                        "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", tmp], capture_output=True, text=True)
    if r.returncode != 0 or not os.path.exists(tmp):
        return False
    os.replace(tmp, ruta)
    return True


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
        base.update({"format": "bv*[height<=1080][vcodec^=avc1]+ba[ext=m4a]/bv*[height<=1080][ext=mp4]+ba[ext=m4a]/bv*[height<=1080]+ba/b[height<=1080]/b",
                     "format_sort": ["res:1080", "vcodec:h264", "acodec:aac"], "merge_output_format": "mp4"})
    hechos, ficheros, avisos = 0, [], []
    for i, e in enumerate(entradas):
        if t["id"] in _cancelar:
            break
        vid = e.get("id")
        if not vid:
            continue
        nombre = nombre_cancion(e.get("title"))
        ancho = max(2, len(str(len(entradas))))                      # «XX/YY»: número de canción de la lista / total
        _log(t["id"], "%0*d/%0*d · %s" % (ancho, i + 1, ancho, len(entradas), nombre))
        with yt_dlp.YoutubeDL(dict(base, outtmpl=os.path.join(carpeta, nombre + ".%(ext)s"))) as y:
            r = y.extract_info("https://www.youtube.com/watch?v=" + vid, download=True)
        if not r:
            avisos.append("no se pudo bajar «%s»" % nombre)
            continue
        hechos += 1
        fichero = os.path.join(carpeta, nombre + (".mp3" if modo == "audio" else ".mp4"))
        if os.path.exists(fichero):
            if modo == "video":
                _asegurar_h264(fichero, t["id"])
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


def _pedido_remoto(t, aj, pedido, maximo_sin_recoger):
    """Deja un pedido en <descargas>/herramientas/trabajos para que lo recoja el vigilante del PC (con su tarjeta gráfica) y espera el resultado.
    Protocolo: <id>.pedido.json → el PC escribe <id>.recibido, <id>.progreso («porcentaje|fase|texto») y <id>.resultado.json o <id>.error."""
    carpeta = os.path.join(aj["descargas"], "herramientas", "trabajos")
    os.makedirs(carpeta, exist_ok=True)
    ident = "%d-%d" % (int(time.time()), t["id"])
    ruta = lambda ext: os.path.join(carpeta, ident + ext)
    with open(ruta(".pedido.tmp"), "w", encoding="utf-8") as f:
        json.dump(pedido, f)
    os.replace(ruta(".pedido.tmp"), ruta(".pedido.json"))
    _log(t["id"], "5|cortar|pedido enviado al PC; esperando a que lo recoja")
    inicio, recibido, ultimo = time.time(), False, ""
    try:
        while True:
            time.sleep(1.5)
            if t["id"] in _cancelar:
                open(ruta(".cancelar"), "w").close()
                raise RuntimeError("Cancelado")
            if os.path.exists(ruta(".error")):
                raise RuntimeError("el PC ha fallado: " + open(ruta(".error"), encoding="utf-8").read())
            if os.path.exists(ruta(".resultado.json")):
                return json.load(open(ruta(".resultado.json"), encoding="utf-8"))
            if not recibido and os.path.exists(ruta(".recibido")):
                recibido = True
            if not recibido and time.time() - inicio > maximo_sin_recoger:
                raise RuntimeError("El PC no ha recogido el trabajo a tiempo (¿está apagado o el vigilante parado?). Desactiva «Usar el PC» en Ajustes o enciéndelo.")
            if time.time() - inicio > 12 * 3600:
                raise RuntimeError("El PC tarda demasiado (más de 12 horas).")
            try:
                p = open(ruta(".progreso"), encoding="utf-8").read().strip()
            except OSError:
                p = ""
            if not recibido and not p and not _pc_activo(aj) and p != ultimo:
                ultimo = "esperando"
                _log(t["id"], "5|cortar|esperando al PC (apagado o sin el vigilante): lo hará en cuanto esté activo")
            if p and p != ultimo:
                ultimo = p
                m = re.match(r"^(\d+\|\w+\|)(.*)$", p)
                _log(t["id"], m[1] + "🖥️ en el PC: " + m[2] if m else "🖥️ en el PC: " + p)
    finally:
        for ext in (".pedido.json", ".pedido.tmp", ".recibido", ".progreso", ".resultado.json", ".resultado.tmp", ".error", ".cancelar", ".letra.tmp", ".frases.tmp", ".lrc.tmp"):
            try:
                os.remove(ruta(ext))
            except OSError:
                pass


def _alinear_letra_en_servidor(d, res):
    """El PC tiene una versión antigua de tramo.py y ha ignorado la letra pegada: se alinea aquí sobre las palabras que sí reconoció (los
    tiempos de las no oídas se reparten en los huecos; el tono de cada una es el de la palabra oída más cercana)."""
    import statistics
    import ultrastar as u
    from procesado import letra as L
    modelo = u.leer_fichero(os.path.join(d["cancion_ruta"], d["txt"]))[0]
    bpm = float(str(modelo["bpm"]).replace(",", ".")) or 300.0
    oidas, tonos = [], []
    for linea in res.get("lineas", []):
        palabra, a, b, ts = "", None, None, []
        for i, n in enumerate(linea["notas"]):
            s0, s1 = u.segundos(modelo, n["ini"]), u.segundos(modelo, n["ini"] + n["dur"])
            a = s0 if a is None else a
            palabra, b = palabra + n["txt"], s1
            ts.append(n["tono"])
            if n["txt"].endswith(" ") or i == len(linea["notas"]) - 1:
                oidas.append((a, b, palabra.strip(), False))
                tonos.append((a, statistics.median(ts)))
                palabra, a, ts = "", None, []
    lineas, cantantes = L.lineas_de(d["letra"], bool(d.get("coros")))
    if not lineas:
        raise RuntimeError("La letra pegada está vacía.")
    frases, acierto = L.alinear(lineas, oidas)
    informe_lrc = None
    if d.get("lrc"):                                              # letra sincronizada: las frases mal oídas se colocan donde dice el LRC
        anclas = L.anclas_de(lineas, L.leer_lrc(d["lrc"]), bool(d.get("coros")))
        recolocadas, desfase = L.ajustar_con_lrc(frases, anclas, oidas)
        informe_lrc = {"recolocadas": recolocadas, "ancladas": sum(1 for x in anclas if x is not None), "desfase": round(desfase, 2)}
    beat = 15000.0 / bpm
    salida, anterior = [], 1
    duo = len(cantantes) == 2 and any(f["who"] for f in frases)
    for f in frases:
        notas, bien = [], 0
        for s0, s1, w in f["words"]:
            bien += any(L.normal(h[2]) == L.normal(w) and abs(h[0] - s0) < 0.8 for h in oidas)
            partes = u.silabear(w)
            total = sum(len(p) for p in partes) or 1
            tono = int(round(min(tonos, key=lambda x: abs(x[0] - s0))[1])) if tonos else 0
            x = s0
            for k, parte in enumerate(partes):
                y = x + (s1 - s0) * len(parte) / total
                ini = int(round((x * 1000 - modelo["gap"]) / beat))
                dur = max(1, int(round((y * 1000 - modelo["gap"]) / beat)) - ini - 1)
                notas.append({"t": ":", "ini": max(0, ini), "dur": dur, "tono": tono, "txt": parte + (" " if k == len(partes) - 1 else "")})
                x = y
        if notas:
            voz = 1
            if duo:
                voz = anterior = f["who"] if f["who"] in (1, 2, 3) else anterior
            salida.append({"voz": voz, "notas": notas, "corte": None, "coincide": round(100 * bien / max(1, len(f["words"])))})
    return {"lineas": salida, "palabras": len(oidas), "ini": res.get("ini", 0), "fin": res.get("fin", 0), "idioma": res.get("idioma"), "acierto": round(acierto), "cantantes": cantantes if duo else None,
            "informe_letra": dict(L.limpiar(d["letra"], bool(d.get("coros")))[1], **({"lrc": informe_lrc} if informe_lrc else {})),
            "aviso": "El programa del PC es de una versión antigua (no conoce la letra pegada): la letra se ha alineado en el servidor sobre lo que el PC oyó, y el tono de las palabras no oídas es aproximado. Vuelve a ejecutar Instalar_automatico.bat en el PC para el alineado completo."}


def _tramo_remoto(t, aj):
    d = t["datos"]
    pedido = {"cancion": d["cancion"].partition("::")[0], "txt": d.get("txt") or "", "ini": d["ini"], "fin": d["fin"], "idioma": d.get("idioma") or aj["idioma"], "modelo": d.get("modelo") or aj["modelo"],
              "calidad": d.get("calidad") or "normal"}
    if d.get("letra"):
        pedido["letra"] = d["letra"]
        pedido["coros"] = bool(d.get("coros"))
        if d.get("lrc"):
            pedido["lrc"] = d["lrc"]
    res = _pedido_remoto(t, aj, pedido, 180)
    if d.get("letra") and "acierto" not in res:
        res = _alinear_letra_en_servidor(d, res)
    db.trabajo_set(t["id"], datos=dict(d, resultado=res))
    if d.get("letra") and res.get("aviso"):
        return "%d frases alineadas con tu letra (PC antiguo: alineado en el servidor)" % len(res["lineas"])
    return "%d frases nuevas (%d palabras) reconocidas en el PC" % (len(res["lineas"]), res.get("palabras", 0)) if res["lineas"] else "No se ha encontrado letra en ese tramo"


def _voces(t):
    """Reparte las voces de un dúo por el timbre (en el PC con tarjeta gráfica si está activo; si no, aquí). El resultado lo aplica la interfaz."""
    uid, d = t["usuario_id"], t["datos"]
    aj = db.ajustes_get(uid)
    if aj["remoto"] and aj["descargas"]:
        if _pc_activo(aj):
            pedido = {"tipo": "voces", "cancion": d["cancion"].partition("::")[0], "txt": d.get("txt") or "", "frases": d["frases"]}
            res = _pedido_remoto(t, aj, pedido, 180)
            db.trabajo_set(t["id"], datos=dict(d, resultado=res))
            return "Voces repartidas en el PC" if res.get("detectado") else "No se distinguen dos voces en esta canción"
        _log(t["id"], "5|voz|El PC no responde (¿apagado?): se hace en este servidor, más lento")
        time.sleep(3)
    if not herramientas.estado()["listo"]:
        raise RuntimeError("Las herramientas de procesado no están instaladas (Ajustes → Herramientas de procesado).")
    salida = os.path.join(DATOS, "procesado", "voces_%d.json" % t["id"])
    frases = os.path.join(DATOS, "procesado", "voces_%d_frases.json" % t["id"])
    with open(frases, "w", encoding="utf-8") as f:
        json.dump(d["frases"], f)
    cmd = [herramientas.python(), os.path.join(AQUI, "procesado", "voces.py"), "--cancion", d["cancion_ruta"], "--frases", frases,
           "--local", os.path.join(DATOS, "procesado"), "--salida", salida]
    if d.get("txt"):
        cmd += ["--txt", d["txt"]]
    codigo, lineas = _ejecutar(cmd, t["id"], env=herramientas.entorno())
    try:
        os.remove(frases)
    except OSError:
        pass
    if codigo != 0 or not os.path.exists(salida):
        raise RuntimeError("; ".join(l for l in lineas[-3:] if l.strip())[:300] or "falló el reparto de voces")
    res = json.load(open(salida, encoding="utf-8"))
    os.remove(salida)
    db.trabajo_set(t["id"], datos=dict(d, resultado=res))
    return "Voces repartidas" if res.get("detectado") else "No se distinguen dos voces en esta canción"


def _video_pc(t):
    """Prepara en el PC el vídeo de una canción («video») o de toda la biblioteca («videos») para que lo reproduzca el navegador."""
    d, aj = t["datos"], db.ajustes_get(t["usuario_id"])
    pedido = {"tipo": "video", "carpetas": [d["cancion"].partition("::")[0]]} if d.get("cancion") else {"tipo": "videos"}
    res = _pedido_remoto(t, aj, pedido, 12 * 3600)       # si el PC está apagado, el pedido espera a que se encienda
    db.trabajo_set(t["id"], datos=dict(d, resultado=res))
    return "%d vídeos preparados en el PC%s" % (res.get("convertidos", 0), (" (%d con error)" % len(res["fallidos"])) if res.get("fallidos") else "")


def _pc_activo(aj):
    try:
        return time.time() - os.path.getmtime(os.path.join(aj["descargas"], "herramientas", "trabajos", "_pc_activo")) < 90
    except OSError:
        return False


def _tramo(t):
    uid, d = t["usuario_id"], t["datos"]
    aj = db.ajustes_get(uid)
    if aj["remoto"] and aj["descargas"]:
        if _pc_activo(aj):
            return _tramo_remoto(t, aj)
        _log(t["id"], "5|cortar|El PC no responde (¿apagado?): se hace en este servidor, más lento")
        time.sleep(3)
    if not herramientas.estado()["listo"]:
        raise RuntimeError("Las herramientas de procesado no están instaladas (Ajustes → Herramientas de procesado).")
    salida = os.path.join(DATOS, "procesado", "tramo_%d.json" % t["id"])
    cmd = [herramientas.python(), os.path.join(AQUI, "procesado", "tramo.py"), "--cancion", d["cancion_ruta"], "--ini", str(d["ini"]), "--fin", str(d["fin"]),
           "--local", os.path.join(DATOS, "procesado"), "--salida", salida, "--idioma", d.get("idioma") or aj["idioma"]]
    calidad = d.get("calidad") if d.get("calidad") in ("rapida", "normal", "fondo") else "normal"
    # «Rápida» usa el modelo pequeño (unas 3,5 veces más rápido que el medio en CPU, con más erratas) salvo que se elija otro a mano
    modelo = d.get("modelo") or ("small" if calidad == "rapida" else aj["modelo"])
    if modelo:
        cmd += ["--modelo", modelo]
    if d.get("txt"):
        cmd += ["--txt", d["txt"]]
    cmd += ["--calidad", calidad]
    letra = None
    if d.get("letra"):
        letra = os.path.join(DATOS, "procesado", "letra_%d.txt" % t["id"])
        open(letra, "w", encoding="utf-8").write(d["letra"])
        cmd += ["--letra", letra] + (["--con-coros"] if d.get("coros") else [])
        if d.get("lrc"):
            lrc_f = os.path.join(DATOS, "procesado", "lrc_%d.txt" % t["id"])
            open(lrc_f, "w", encoding="utf-8").write(d["lrc"])
            cmd += ["--lrc", lrc_f]
    codigo, lineas = _ejecutar(cmd, t["id"], env=herramientas.entorno())
    if letra:
        for f in (letra, os.path.join(DATOS, "procesado", "lrc_%d.txt" % t["id"])):
            try:
                os.remove(f)
            except OSError:
                pass
    if codigo != 0 or not os.path.exists(salida):
        raise RuntimeError("; ".join(l for l in lineas[-3:] if l.strip())[:300] or "falló el reconocimiento")
    res = json.load(open(salida, encoding="utf-8"))
    os.remove(salida)
    db.trabajo_set(t["id"], datos=dict(d, resultado=res))
    return "%d frases nuevas (%d palabras)" % (len(res["lineas"]), res.get("palabras", 0)) if res["lineas"] else "No se ha encontrado letra en ese tramo"


def _ffprobe():
    from shutil import which
    return which("ffprobe")


def _keyframe_antes(origen, ini):
    """Segundo del último fotograma clave del vídeo que no pasa de `ini` (None si no se puede saber)."""
    fp = _ffprobe()
    if not fp:
        return None
    r = subprocess.run([fp, "-v", "error", "-select_streams", "v:0", "-show_entries", "packet=pts_time,flags", "-of", "csv=p=0",
                        "-read_intervals", "%.3f%%%.3f" % (max(0.0, ini - 15), ini + 0.5), origen], capture_output=True, text=True)
    claves = []
    for l in r.stdout.splitlines():
        p = l.split(",")
        if len(p) >= 2 and "K" in p[1]:
            try:
                x = float(p[0])
            except ValueError:
                continue
            if x <= ini + 0.001:
                claves.append(x)
    return max(claves) if claves else None


def _duracion(ff, ruta):
    out = subprocess.run([ff, "-i", ruta], capture_output=True, text=True).stderr
    m = re.search(r"Duration: (\d+):(\d+):([\d.]+)", out)
    return int(m[1]) * 3600 + int(m[2]) * 60 + float(m[3]) if m else None


def _ffmpeg_con_progreso(cmd, tid, total, etiqueta):
    """Lanza ffmpeg, muestra el porcentaje y permite cancelar. Devuelve (código, últimas líneas de error)."""
    p = subprocess.Popen(cmd[:1] + ["-progress", "pipe:1", "-nostats"] + cmd[1:], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, errors="replace")
    ultimo = 0.0
    for l in p.stdout:
        if tid in _cancelar:
            p.kill()
            break
        if l.startswith("out_time_us=") and total:
            try:
                x = int(l.split("=")[1]) / 1e6
            except ValueError:
                continue
            if x - ultimo > 2:
                ultimo = x
                _log(tid, "%s — %d %%" % (etiqueta, min(99, int(x * 100 / total))))
    p.wait()
    return p.returncode, (p.stderr.read() or "")[-300:]


def _recorte(t):
    """Quita el principio y/o el final de una canción: recorta el vídeo, el audio y el instrumental con ffmpeg y reajusta la letra.
    Modo rápido (por defecto): el vídeo se copia sin recodificar, empezando en el fotograma clave anterior al punto pedido (hasta unos segundos
    antes); el audio y la letra se alinean con ese mismo instante. Modo exacto: recodifica el vídeo (lento sin tarjeta gráfica).
    Antes guarda una copia de los originales y del .txt en DATA_DIR/copias/<usuario>/<canción>/recorte-<fecha>."""
    import shutil
    d = t["datos"]
    carpeta, ini, fin = d["cancion_ruta"], float(d["ini"]), d.get("fin")
    fin = float(fin) if fin not in (None, "") else None
    rapido = d.get("rapido", True)
    txts = sorted(f for f in os.listdir(carpeta) if f.lower().endswith(".txt") and not f.startswith("."))
    if not txts:
        raise RuntimeError("La canción no tiene fichero .txt.")
    for f in os.listdir(carpeta):                        # restos de un recorte interrumpido
        if ".recortando." in f:
            os.remove(os.path.join(carpeta, f))
    txt = os.path.join(carpeta, d.get("txt") or txts[0])
    modelo, cod = u.leer_fichero(txt)
    if modelo.get("relativo"):
        raise RuntimeError("Esta canción usa tiempos relativos (#RELATIVE): no se puede recortar aquí.")
    cab = dict(modelo["cabeceras"])
    medios = [(k, cab[k]) for k in ("VIDEO", "MP3", "INSTRUMENTAL") if cab.get(k) and os.path.isfile(os.path.join(carpeta, cab[k]))]
    if not medios:
        raise RuntimeError("La canción no tiene vídeo ni audio que recortar.")
    ff = herramientas.ffmpeg()
    ini_real, copia_video = ini, False
    video = next((os.path.join(carpeta, f) for k, f in medios if k == "VIDEO"), None)
    if rapido and video and ini > 0:
        kf = _keyframe_antes(video, ini)
        if kf is not None and ini - kf <= 15:
            ini_real, copia_video = kf, True
    elif rapido and video and ini == 0:
        copia_video = True                               # solo se corta el final: no hace falta recodificar
    respaldo = os.path.join(DATOS, "copias", str(t["usuario_id"]), d["cancion"].replace("::", "__"), "recorte-" + time.strftime("%Y%m%d-%H%M%S"))
    os.makedirs(respaldo, exist_ok=True)
    for _, f in medios:
        shutil.copy2(os.path.join(carpeta, f), respaldo)
    for f in txts:
        shutil.copy2(os.path.join(carpeta, f), respaldo)
    nuevos = []
    try:
        for i, (clave, f) in enumerate(medios):
            etiqueta = "recortando %s (%d/%d)" % (f, i + 1, len(medios))
            _log(t["id"], etiqueta)
            origen = os.path.join(carpeta, f)
            base, ext = os.path.splitext(f)
            tmp = os.path.join(carpeta, base + ".recortando" + ext)
            total = _duracion(ff, origen)
            largo = (fin - ini_real) if fin is not None else ((total - ini_real) if total else None)
            cmd = [ff, "-y", "-v", "error", "-ss", "%.3f" % ini_real] + (["-t", "%.3f" % (fin - ini_real)] if fin is not None else []) + ["-i", origen]
            if clave == "VIDEO" and copia_video:
                cmd += ["-c", "copy", "-avoid_negative_ts", "make_zero", "-movflags", "+faststart"]
            elif clave == "VIDEO":
                cmd += ["-c:v", "libx264", "-preset", "veryfast", "-crf", "21", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart"]
            elif rapido:
                cmd += ["-vn", "-c:a", "copy"]                # mp3 sin recodificar: el corte cae en un fotograma de audio (26 ms)
            else:
                cmd += ["-vn", "-c:a", "libmp3lame", "-b:a", "192k"]
            codigo, err = _ffmpeg_con_progreso(cmd + [tmp], t["id"], largo, etiqueta)
            if t["id"] in _cancelar:
                raise RuntimeError("Cancelado")
            if codigo != 0 or not os.path.exists(tmp):
                raise RuntimeError("ffmpeg falló con %s: %s" % (f, err))
            nuevos.append((tmp, origen))
    except Exception:
        for tmp, _ in nuevos:
            try:
                os.remove(tmp)
            except OSError:
                pass
        for f in os.listdir(carpeta):
            if ".recortando." in f:
                try:
                    os.remove(os.path.join(carpeta, f))
                except OSError:
                    pass
        raise
    modelo, quitadas = u.recortar_modelo(modelo, ini_real, fin)
    if not modelo["lineas"]:
        for tmp, _ in nuevos:
            os.remove(tmp)
        raise RuntimeError("Con ese recorte no quedaría ninguna frase.")
    for tmp, origen in nuevos:
        os.replace(tmp, origen)
    antes = os.stat(txt)
    u.escribir_fichero(txt, modelo, cod)
    os.utime(txt, (antes.st_atime, antes.st_mtime))
    for f in txts:                                       # las demás versiones de la carpeta comparten audio y vídeo: se recortan igual
        otro = os.path.join(carpeta, f)
        if otro == txt:
            continue
        try:
            m2, c2 = u.leer_fichero(otro)
            if m2.get("relativo"):
                continue
            m2, _ = u.recortar_modelo(m2, ini_real, fin)
            if m2["lineas"]:
                a2 = os.stat(otro)
                u.escribir_fichero(otro, m2, c2)
                os.utime(otro, (a2.st_atime, a2.st_mtime))
        except Exception as e:
            _log(t["id"], "No se pudo recortar la versión %s: %s" % (f, e))
    db.trabajo_set(t["id"], datos=dict(d, resultado={"quitadas": quitadas, "quedan": len(modelo["lineas"]), "copia": respaldo, "inicio_real": ini_real, "rapido": copia_video}))
    extra = " (corte rápido: empieza %.1f s antes de lo pedido)" % (ini - ini_real) if copia_video and ini_real < ini - 0.05 else ""
    return "Recortada: se quitaron %d frases y quedan %d%s. Copia de los originales en la carpeta de copias." % (quitadas, len(modelo["lineas"]), extra)


def _video(t):
    """Convierte un vídeo que el navegador no reproduce (AVI con Xvid/DivX, FLV, MPEG…) a mp4 H.264 de como mucho 720 p y lo guarda en caché."""
    d = t["datos"]
    origen, destino = d["origen"], d["destino"]
    if os.path.isfile(destino):
        return "El vídeo ya estaba preparado"
    os.makedirs(os.path.dirname(destino), exist_ok=True)
    ff = herramientas.ffmpeg()
    tmp = destino + ".tmp.mp4"
    total = _duracion(ff, origen)
    cmd = [ff, "-y", "-v", "error", "-i", origen, "-map", "0:v:0", "-map", "0:a:0?", "-c:v", "libx264", "-preset", "ultrafast", "-crf", "25",
           "-vf", "scale=-2:'min(720,ih)'", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart", tmp]
    codigo, err = _ffmpeg_con_progreso(cmd, t["id"], total, "convirtiendo el vídeo")
    if t["id"] in _cancelar:
        raise RuntimeError("Cancelado")
    if codigo != 0 or not os.path.exists(tmp):
        try:
            os.remove(tmp)
        except OSError:
            pass
        raise RuntimeError("ffmpeg no ha podido convertir el vídeo: " + err)
    os.replace(tmp, destino)
    return "Vídeo preparado"


def _instalar(t):
    herramientas.instalar(lambda x: _log(t["id"], x), lambda: t["id"] in _cancelar)
    return "Herramientas instaladas"


TIPOS = {"descarga": _descarga, "procesar": _procesar, "tramo": _tramo, "voces": _voces, "recorte": _recorte, "video": _video, "video_pc": _video_pc, "instalar": _instalar}
REMOTOS = {"video_pc"}                 # esperan al PC en su propio hilo: no ocupan el trabajador (que sigue con descargas, recortes…)


def _correr(t):
    try:
        msg = TIPOS[t["tipo"]](t)
        db.trabajo_set(t["id"], estado="cancelado" if t["id"] in _cancelar else "hecho", progreso=msg)
    except Exception as e:
        sys.stderr.write("trabajo %s: %s %s\n" % (t["id"], type(e).__name__, e))
        db.trabajo_set(t["id"], estado="error", progreso=str(e)[:300] or type(e).__name__)
    _cancelar.discard(t["id"])


def _bucle():
    while True:
        fila = db.uno("SELECT id FROM trabajos WHERE estado='en cola' ORDER BY id LIMIT 1")
        if not fila:
            _despertar.wait(5)
            _despertar.clear()
            continue
        t = db.trabajo_get(fila["id"])
        db.trabajo_set(t["id"], estado="en curso", progreso="empezando…")
        if t["tipo"] in REMOTOS:
            threading.Thread(target=_correr, args=(t,), daemon=True).start()
        else:
            _correr(t)


def iniciar():
    db.ejecutar("UPDATE trabajos SET estado='error', progreso='Interrumpido por un reinicio' WHERE estado='en curso'")
    threading.Thread(target=_bucle, daemon=True).start()
