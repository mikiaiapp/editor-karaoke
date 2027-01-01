#!/usr/bin/env python3
"""Vigila la carpeta «Nuevas» y lanza el extractor cuando entra un vídeo (se instala con Instalar_automatico.bat)."""
import argparse, json, os, subprocess, sys, threading, time
from datetime import datetime
from pathlib import Path

VIDEOS = {".mp4", ".mkv", ".avi", ".webm", ".mov", ".m4v"}
EVERY = 30           # segundos entre miradas; un vídeo debe seguir igual de una a otra


def lock(path):
    """Cerrojo entre procesos: devuelve el fichero abierto, o None si lo tiene otro."""
    handle = open(path, "a")
    try:
        if os.name == "nt":
            import msvcrt
            handle.seek(0)
            msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        handle.close()
        return None
    return handle


def released(path):
    """En Windows, falso mientras otro programa tenga el fichero abierto (p. ej. copiándolo)."""
    if os.name != "nt":
        return True
    import ctypes
    from ctypes import wintypes
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.CreateFileW.restype = wintypes.HANDLE
    kernel.CreateFileW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, ctypes.c_void_p,
                                   wintypes.DWORD, wintypes.DWORD, wintypes.HANDLE]
    handle = kernel.CreateFileW(str(path), 0x80000000, 0, None, 3, 0, None)   # leer sin compartir
    if handle == wintypes.HANDLE(-1).value:
        return False
    kernel.CloseHandle(wintypes.HANDLE(handle))
    return True


def snapshot(folder):
    """Vídeo -> huella de tamaño y fecha, contando también su .letra.txt."""
    found = {}
    for f in folder.iterdir():
        if f.suffix.lower() in VIDEOS and not f.name.startswith(".") and f.is_file():
            lyrics = f.with_name(f.stem + ".letra.txt")
            found[f.name] = tuple((s.st_size, s.st_mtime) for s in (p.stat() for p in (f, lyrics) if p.exists()))
    return found


def ready(before, now, failed, folder):
    return sorted(n for n, mark in now.items()
                  if before.get(n) == mark and failed.get(n) != mark and mark[0][0] > 0 and released(folder / n))


def latido(carpeta):
    """Hilo: marca cada 20 s que este equipo está atento a los pedidos de la aplicación web (UltraStar Editor Karaoke)."""
    while True:
        try:
            carpeta.mkdir(exist_ok=True)
            (carpeta / "_pc_activo").write_text(datetime.now().isoformat(timespec="seconds"), encoding="utf-8")
        except OSError:
            pass
        time.sleep(20)


def atender(tools, news, here, base, python, env, note):
    """Trabajos que deja la aplicación web en Nuevas\\herramientas\\trabajos: <id>.pedido.json → progreso en <id>.progreso y resultado
    en <id>.resultado.json (o <id>.error). Tipos: «tramo» (reconocer de nuevo un tramo, con la gráfica de este equipo; uno a uno) y
    «video»/«videos» (preparar vídeos para el navegador; en un hilo aparte para no frenar la extracción de canciones)."""
    import json
    carpeta = tools / "trabajos"
    try:
        pedidos = sorted(carpeta.glob("*.pedido.json"))
    except OSError:
        return False
    hecho = False
    for pedido in pedidos:
        ident = pedido.name[: -len(".pedido.json")]
        if (carpeta / f"{ident}.recibido").exists():
            continue
        try:
            d = json.loads(pedido.read_text(encoding="utf-8"))
            (carpeta / f"{ident}.recibido").write_text(datetime.now().isoformat(timespec="seconds"), encoding="utf-8")
        except Exception as error:
            note(f"pedido {ident}: ERROR {error}")
            continue
        tipo = d.get("tipo", "tramo")
        if tipo in ("video", "videos"):
            threading.Thread(target=ejecutar_pedido, args=(carpeta, ident, d, tipo, news, here, base, python, env, note), daemon=True).start()
        else:
            ejecutar_pedido(carpeta, ident, d, tipo, news, here, base, python, env, note)
        hecho = True
    return hecho


def ejecutar_pedido(carpeta, ident, d, tipo, news, here, base, python, env, note):
    try:
        salida = carpeta / f"{ident}.resultado.tmp"
        if tipo in ("video", "videos"):                # preparar vídeos para el navegador (AVI antiguos → mp4 H.264), con la GPU de este equipo
            cmd = [str(python), str(here / "videos.py"), "--raiz", str(news.parent), "--salida", str(salida)]
            if d.get("carpetas"):
                cmd += ["--carpetas", *[c for c in d["carpetas"] if c == Path(c).name]]
        elif tipo == "voces":                           # repartir las voces de un dúo por el timbre
            cancion = news.parent / d["cancion"]
            if d["cancion"] != Path(d["cancion"]).name or not cancion.is_dir():
                raise RuntimeError(f"no encuentro la canción «{d['cancion']}» en {news.parent}")
            frases = carpeta / f"{ident}.frases.tmp"
            frases.write_text(json.dumps(d.get("frases") or []), encoding="utf-8")
            cmd = [str(python), str(here / "voces.py"), "--cancion", str(cancion), "--frases", str(frases), "--local", str(base), "--salida", str(salida)]
            if d.get("txt"):
                cmd += ["--txt", d["txt"]]
        else:
            cancion = news.parent / d["cancion"]
            if d["cancion"] != Path(d["cancion"]).name or not cancion.is_dir():
                raise RuntimeError(f"no encuentro la canción «{d['cancion']}» en {news.parent}")
            cmd = [str(python), str(here / "tramo.py"), "--cancion", str(cancion), "--ini", str(d["ini"]), "--fin", str(d["fin"]),
                   "--local", str(base), "--salida", str(salida), "--idioma", d.get("idioma") or "es", "--calidad", d.get("calidad") or "normal"]
            if d.get("txt"):
                cmd += ["--txt", d["txt"]]
            if d.get("letra"):
                letra = carpeta / f"{ident}.letra.tmp"
                letra.write_text(d["letra"], encoding="utf-8")
                cmd += ["--letra", str(letra)]
            if d.get("lrc"):
                lrc = carpeta / f"{ident}.lrc.tmp"
                lrc.write_text(d["lrc"], encoding="utf-8")
                cmd += ["--lrc", str(lrc)]
            if d.get("coros"):
                cmd += ["--con-coros"]
            if d.get("modelo"):
                cmd += ["--modelo", d["modelo"]]
        note(f"{tipo} {ident}: " + (f"{d['cancion']} {d['ini']}-{d['fin']} s" if tipo == "tramo" else d["cancion"] if tipo == "voces" else f"{len(d.get('carpetas') or []) or 'toda la biblioteca'}"))
        p = subprocess.Popen(cmd, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="replace",
                             creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        ultimas = []
        for linea in p.stdout:
            linea = linea.rstrip()
            if linea.startswith("##PROGRESO "):
                (carpeta / f"{ident}.progreso").write_text(linea[11:], encoding="utf-8")
            elif linea.strip():
                ultimas = (ultimas + [linea])[-4:]
            if (carpeta / f"{ident}.cancelar").exists():
                p.terminate()
        codigo = p.wait()
        if codigo == 0 and salida.exists():
            salida.replace(carpeta / f"{ident}.resultado.json")
        else:
            raise RuntimeError(" | ".join(ultimas)[-400:] or f"el programa terminó con código {codigo}")
    except Exception as error:                       # el fallo se cuenta a la aplicación y el vigilante sigue
        note(f"{tipo} {ident}: ERROR {error}")
        try:
            (carpeta / f"{ident}.error").write_text(str(error)[:500], encoding="utf-8")
        except OSError:
            pass


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--herramientas", type=Path, required=True, help="carpeta herramientas, dentro de Nuevas")
    tools = p.parse_args().herramientas.resolve()
    here = Path(__file__).resolve().parent
    base = here.parent
    only = lock(base / "vigilante.lock")
    if not only:
        return 0
    stop, log = base / "parar-vigilante", base / "vigilante.log"
    news = tools.parent
    env = dict(os.environ, PYTHONUTF8="1", PYTHONDONTWRITEBYTECODE="1", HF_HUB_DISABLE_SYMLINKS_WARNING="1",
               HF_HOME=str(base / "modelos" / "hf"), TORCH_HOME=str(base / "modelos" / "torch"))
    python = Path(sys.executable).with_name("python.exe" if os.name == "nt" else Path(sys.executable).name)

    def note(text):
        with log.open("a", encoding="utf-8") as f:
            f.write(f"{datetime.now():%d/%m/%Y %H:%M:%S}  {text}\n")

    note(f"vigilando {news}")
    threading.Thread(target=latido, args=(tools / "trabajos",), daemon=True).start()
    before, failed = {}, {}
    while not stop.exists():
        try:
            now = snapshot(news)
            videos = ready(before, now, failed, news)
            before = now
            if videos:
                if log.stat().st_size > 5_000_000:
                    log.replace(log.with_suffix(".old.log"))
                note("procesando: " + ", ".join(videos))
                with log.open("a", encoding="utf-8") as out:
                    code = subprocess.run(
                        [str(python), str(here / "extraer.py"), "--raiz", str(news.parent), "--informes", str(tools),
                         "--solo", *videos], env=env, stdout=out, stderr=subprocess.STDOUT,
                        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)).returncode
                if code == 2:        # hay una ejecución a mano en marcha: se reintenta luego
                    note("el extractor está ocupado")
                else:
                    # lo que sigue ahí ha fallado: no se repite hasta que cambie o se reinicie el PC
                    failed.update({n: now[n] for n in videos if (news / n).exists()})
        except OSError as error:     # NAS apagado o red sin levantar
            note(f"sin acceso: {error}")
            before = {}
            time.sleep(EVERY * 4)
        for _ in range(EVERY // 2):
            if stop.exists():
                break
            try:
                atender(tools, news, here, base, python, env, note)
            except Exception as error:
                note(f"trabajos de la aplicación: {error}")
            time.sleep(2)
    note("vigilante parado")
    return 0


if __name__ == "__main__":
    sys.exit(main())
