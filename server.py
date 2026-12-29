#!/usr/bin/env python3
"""Editor Karaoke: servidor web (solo librería estándar). Sirve la interfaz, los medios de cada canción con soporte de
Range (para saltar en el vídeo) y una pequeña API para leer, corregir y guardar los .txt UltraStar."""
import json
import mimetypes
import os
import re
import shutil
import sys
import time
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import ultrastar as u

RAIZ = os.path.realpath(os.environ.get("KARAOKE_DIR", "/karaoke"))
DATOS = os.environ.get("DATA_DIR", "/data")
PUERTO = int(os.environ.get("PORT", "8097"))
ESTATICOS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "static")
IGNORAR = {"Nuevas", "@eaDir", "#recycle"}


def carpeta_segura(nombre):
    """Ruta real de una carpeta de canción dentro de RAIZ, o None."""
    if not nombre or "/" in nombre or "\\" in nombre or nombre in IGNORAR or nombre.startswith("."):
        return None
    ruta = os.path.realpath(os.path.join(RAIZ, nombre))
    return ruta if os.path.dirname(ruta) == RAIZ and os.path.isdir(ruta) else None


def fichero_txt(carpeta):
    t = sorted(f for f in os.listdir(carpeta) if f.lower().endswith(".txt") and not f.startswith("."))
    return os.path.join(carpeta, t[0]) if t else None


def listar():
    res = []
    for n in sorted(os.listdir(RAIZ), key=str.lower):
        c = carpeta_segura(n)
        if not c:
            continue
        txt = fichero_txt(c)
        if txt:
            try:
                dueto = b"\nP2" in open(txt, "rb").read().replace(b"\r", b"")
            except OSError:
                dueto = False
            res.append({"nombre": n, "duo": dueto, "mtime": int(os.path.getmtime(txt))})
    return res


def cancion(nombre):
    c = carpeta_segura(nombre)
    txt = c and fichero_txt(c)
    if not txt:
        return None
    modelo, cod = u.leer_fichero(txt)
    cab = dict((k, v) for k, v in modelo["cabeceras"])
    medios = {k: cab.get(k.upper()) for k in ("video", "mp3", "instrumental", "cover")}
    medios = {k: v for k, v in medios.items() if v and os.path.isfile(os.path.join(c, v))}
    return {"nombre": nombre, "fichero": os.path.basename(txt), "codificacion": cod, "medios": medios, "modelo": modelo}


def guardar(nombre, modelo):
    c = carpeta_segura(nombre)
    txt = c and fichero_txt(c)
    if not txt:
        raise ValueError("canción no encontrada")
    for l in modelo["lineas"]:           # validación mínima: que nada rompa el fichero
        for n in l["notas"]:
            n["ini"], n["dur"], n["tono"] = int(n["ini"]), max(1, int(n["dur"])), int(n["tono"])
            n["txt"] = str(n["txt"]).replace("\n", " ").replace("\r", "")
            if n["t"] not in (":", "*", "F", "R", "G"):
                n["t"] = ":"
    actual, cod = u.leer_fichero(txt)
    if actual.get("relativo"):
        raise ValueError("esta canción usa tiempos relativos (#RELATIVE): no se puede editar aquí")
    copias = os.path.join(DATOS, "copias", nombre)
    os.makedirs(copias, exist_ok=True)
    copia = os.path.join(copias, time.strftime("%Y%m%d-%H%M%S") + ".txt")
    shutil.copy2(txt, copia)
    u.escribir_fichero(txt, modelo, cod)
    return {"copia": copia}


class Manejador(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    server_version = "EditorKaraoke"

    def log_message(self, fmt, *a):
        sys.stderr.write("%s %s\n" % (self.address_string(), fmt % a))

    def _json(self, datos, codigo=200):
        cuerpo = json.dumps(datos, ensure_ascii=False).encode()
        self.send_response(codigo)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(cuerpo)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(cuerpo)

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

    def do_HEAD(self):
        self.do_GET()

    def do_GET(self):
        p = urllib.parse.urlparse(self.path)
        ruta = urllib.parse.unquote(p.path)
        q = urllib.parse.parse_qs(p.query)
        try:
            if ruta == "/api/canciones":
                return self._json(listar())
            if ruta == "/api/cancion":
                d = cancion(q.get("c", [""])[0])
                return self._json(d) if d else self._json({"error": "no encontrada"}, 404)
            if ruta.startswith("/medio/"):
                _, _, resto = ruta.partition("/medio/")
                nombre, _, fichero = resto.partition("/")
                c = carpeta_segura(nombre)
                f = c and os.path.realpath(os.path.join(c, fichero))
                if f and os.path.dirname(f) == c and os.path.isfile(f):
                    return self._fichero(f)
                return self._json({"error": "no encontrado"}, 404)
            if ruta == "/":
                ruta = "/index.html"
            f = os.path.realpath(os.path.join(ESTATICOS, ruta.lstrip("/")))
            if os.path.dirname(f) == os.path.realpath(ESTATICOS) and os.path.isfile(f):
                return self._fichero(f)
            return self._json({"error": "no encontrado"}, 404)
        except Exception as e:
            sys.stderr.write("error GET %s: %s %s\n" % (ruta, type(e).__name__, e))
            return self._json({"error": "error interno"}, 500)

    def do_POST(self):
        ruta = urllib.parse.urlparse(self.path).path
        try:
            n = int(self.headers.get("Content-Length") or 0)
            if n > 5_000_000:
                return self._json({"error": "demasiado grande"}, 413)
            datos = json.loads(self.rfile.read(n) or b"{}")
            if ruta == "/api/guardar":
                return self._json(guardar(datos["c"], datos["modelo"]))
            if ruta == "/api/repartir":
                return self._json({"notas": u.repartir(datos["notas"], datos["texto"])})
            return self._json({"error": "no encontrado"}, 404)
        except (KeyError, ValueError, TypeError) as e:
            return self._json({"error": "petición no válida: %s" % (e if isinstance(e, ValueError) else type(e).__name__)}, 400)
        except Exception as e:
            sys.stderr.write("error POST %s: %s %s\n" % (ruta, type(e).__name__, e))
            return self._json({"error": "error interno"}, 500)


def main():
    os.makedirs(DATOS, exist_ok=True)
    srv = ThreadingHTTPServer(("0.0.0.0", PUERTO), Manejador)
    srv.daemon_threads = True
    print("Editor Karaoke en el puerto %d (canciones: %s)" % (PUERTO, RAIZ), flush=True)
    srv.serve_forever()


if __name__ == "__main__":
    main()
