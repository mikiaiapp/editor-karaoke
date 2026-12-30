#!/usr/bin/env python3
"""Prepara los vídeos de las canciones para el navegador: los que no son H.264/VP8/VP9/AV1 en mp4/webm (AVI con Xvid/DivX, FLV, MPEG…)
se convierten a mp4 H.264 + AAC de como mucho 720 p y se guardan junto al original como «<vídeo>.web.mp4» (el original y el .txt no se tocan).

Uso: videos.py --raiz <carpeta de canciones> [--carpetas A B …] [--salida resultado.json]
Usa la tarjeta gráfica NVIDIA (h264_nvenc) si la hay y, si no, x264 en la CPU. Escribe «##PROGRESO porcentaje|fase|texto» por la salida estándar."""
import argparse, json, os, re, subprocess, sys, tempfile, unicodedata
from pathlib import Path

DIRECTOS = (".mp4", ".m4v", ".webm", ".mov")
BUENOS = ("h264", "vp8", "vp9", "av1")
VIDEOS = (".avi", ".mp4", ".m4v", ".webm", ".mov", ".mkv", ".flv", ".wmv", ".mpg", ".mpeg", ".divx", ".ogv")


def ffmpeg_exe():
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        return "ffmpeg"


def progreso(pct, fase, texto):
    print("##PROGRESO %d|%s|%s" % (pct, fase, texto), flush=True)


def real(carpeta, nombre):
    """Fichero de la carpeta que corresponde a `nombre` sin distinguir mayúsculas ni acentos."""
    if not nombre:
        return None
    if (carpeta / nombre).is_file():
        return nombre
    clave = unicodedata.normalize("NFC", nombre).casefold()
    for f in os.listdir(carpeta):
        if unicodedata.normalize("NFC", f).casefold() == clave:
            return f
    return None


def cabeceras(txt):
    crudo = open(txt, "rb").read(6000)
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


def codec(ff, ruta):
    sal = subprocess.run([ff, "-i", str(ruta)], capture_output=True, text=True, errors="replace").stderr
    m = re.search(r"Video: (\w+)", sal)
    tiene_audio = bool(re.search(r"Audio: ", sal))
    d = re.search(r"Duration: (\d+):(\d+):([\d.]+)", sal)
    dur = int(d[1]) * 3600 + int(d[2]) * 60 + float(d[3]) if d else None
    return (m.group(1).lower() if m else ""), tiene_audio, dur


def hay_nvenc(ff):
    r = subprocess.run([ff, "-v", "error", "-f", "lavfi", "-i", "testsrc=duration=0.2:size=256x144:rate=10", "-c:v", "h264_nvenc", "-f", "null", "-"],
                       capture_output=True, text=True)
    return r.returncode == 0


def pendientes(raiz, carpetas=None):
    """[(carpeta, vídeo, destino)] de las canciones cuyo vídeo no vale para el navegador y aún no tiene su .web.mp4."""
    ff = ffmpeg_exe()
    res = []
    for nombre in sorted(carpetas if carpetas else os.listdir(raiz)):
        c = Path(raiz) / nombre
        if not c.is_dir() or nombre in ("Nuevas", "@eaDir", "#recycle") or nombre.startswith("."):
            continue
        txts = sorted(f for f in os.listdir(c) if f.lower().endswith(".txt") and not f.startswith("."))
        if not txts:
            continue
        v = real(c, cabeceras(c / txts[0]).get("VIDEO"))
        if not v:
            continue
        destino = c / (Path(v).stem + ".web.mp4")
        if destino.exists():
            continue
        if v.lower().endswith(DIRECTOS) and codec(ff, c / v)[0] in BUENOS:
            continue
        res.append((c, v, destino))
    return res


def convertir(ff, origen, destino, nvenc, avance):
    cod, audio, dur = codec(ff, origen)
    tmp = destino.with_name(destino.stem + ".tmp.mp4")
    cmd = [ff, "-y", "-v", "error", "-i", str(origen), "-map", "0:v:0", "-map", "0:a:0?"]
    cmd += (["-c:v", "h264_nvenc", "-preset", "p5", "-rc", "vbr", "-cq", "24", "-b:v", "0"] if nvenc else ["-c:v", "libx264", "-preset", "veryfast", "-crf", "23"])
    cmd += ["-vf", "scale=-2:'min(720,ih)'", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart", "-progress", "pipe:1", "-nostats", str(tmp)]
    p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, errors="replace")
    ultimo = 0.0
    for linea in p.stdout:
        if linea.startswith("out_time_us=") and dur:
            try:
                x = int(linea.split("=")[1]) / 1e6
            except ValueError:
                continue
            if x - ultimo > 3:
                ultimo = x
                avance(min(0.99, x / dur))
    p.wait()
    if p.returncode != 0 or not tmp.exists():
        err = (p.stderr.read() or "")[-300:]
        if tmp.exists():
            tmp.unlink()
        raise RuntimeError(err or "ffmpeg terminó con código %d" % p.returncode)
    tmp.replace(destino)


def main():
    a = argparse.ArgumentParser()
    a.add_argument("--raiz", required=True)
    a.add_argument("--carpetas", nargs="*")
    a.add_argument("--salida")
    args = a.parse_args()
    ff = ffmpeg_exe()
    progreso(2, "buscar", "buscando vídeos que el navegador no reproduce")
    lista = pendientes(args.raiz, args.carpetas)
    nvenc = hay_nvenc(ff) if lista else False
    ok, fallidos = 0, []
    for i, (c, v, destino) in enumerate(lista):
        base = 5 + 94 * i / len(lista)
        try:
            convertir(ff, c / v, destino, nvenc, lambda f: progreso(int(base + 94 / len(lista) * f), "convertir", "%d/%d · %s%s" % (i + 1, len(lista), c.name[:50], " (GPU)" if nvenc else "")))
            ok += 1
        except Exception as e:
            fallidos.append({"cancion": c.name, "error": str(e)[:200]})
            print("ERROR %s: %s" % (c.name, str(e)[:200]), file=sys.stderr, flush=True)
    res = {"convertidos": ok, "fallidos": fallidos, "pendientes": len(lista), "gpu": nvenc}
    if args.salida:
        Path(args.salida).write_text(json.dumps(res, ensure_ascii=False), encoding="utf-8")
    progreso(100, "hecho", "hecho: %d convertidos%s" % (ok, (", %d con error" % len(fallidos)) if fallidos else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())
