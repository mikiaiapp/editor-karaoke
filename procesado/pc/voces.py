#!/usr/bin/env python3
"""Reparte las voces de un dúo por el timbre y la altura de quien canta (los mismos modelos que al convertir un dúo: ECAPA de speechbrain).

Uso: voces.py --cancion <carpeta> --frases <json [[inicio, fin], …] en segundos> --local <datos> --salida <json> [--txt <fichero>] [--cpu]
Saca la voz (canción menos instrumental; sin instrumental la separa), mide el timbre de cada frase, las agrupa en dos voces (y «los dos» cuando
no se distingue) y escribe en --salida {"voces": [1|2|3 por frase, en el orden recibido], "cantantes": ["Voz aguda", "Voz grave"] | null, "detectado": bool}."""
import argparse, json, os, sys, tempfile
from pathlib import Path

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))
sys.path.insert(0, str(AQUI.parent))
import numpy as np                      # noqa: E402,F401
import extraer as E                     # noqa: E402
import ultrastar as U                   # noqa: E402


def progreso(pct, fase, texto):
    print("##PROGRESO %d|%s|%s" % (pct, fase, texto), flush=True)


def real(carpeta, nombre):
    """Fichero de la carpeta con ese nombre sin distinguir mayúsculas (la cabecera no siempre coincide con el disco)."""
    if not nombre:
        return None
    for f in os.listdir(carpeta):
        if f.lower() == nombre.lower():
            return carpeta / f
    return None


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--cancion", type=Path, required=True)
    p.add_argument("--frases", type=Path, required=True)
    p.add_argument("--local", type=Path, required=True)
    p.add_argument("--salida", type=Path, required=True)
    p.add_argument("--txt", default=None)
    p.add_argument("--cpu", action="store_true")
    a = p.parse_args()
    frases = json.loads(a.frases.read_text(encoding="utf-8"))
    if len(frases) < 6:
        raise SystemExit("Hacen falta al menos 6 frases para distinguir dos voces.")
    txt = (a.cancion / a.txt) if a.txt else sorted(a.cancion.glob("*.txt"))[0]
    cab = dict(U.leer_fichero(str(txt))[0]["cabeceras"])
    audio, instr = real(a.cancion, cab.get("MP3")), real(a.cancion, cab.get("INSTRUMENTAL"))
    if not audio:
        raise SystemExit("La canción no tiene audio.")
    a.local.mkdir(parents=True, exist_ok=True)
    tools = E.Tools(argparse.Namespace(cpu=a.cpu, modelo=None, local=a.local))
    with tempfile.TemporaryDirectory(dir=str(a.local)) as tmp:
        tmp = Path(tmp)
        import soundfile
        progreso(5, "voz", "preparando el audio")
        tools.ff("-i", audio, "-vn", "-ac", "2", "-ar", "44100", tmp / "mezcla.wav")
        if instr:
            progreso(15, "voz", "sacando la voz (canción menos instrumental)")
            tools.ff("-i", instr, "-vn", "-ac", "2", "-ar", "44100", tmp / "instr.wav")
            mezcla, r1 = soundfile.read(tmp / "mezcla.wav", dtype="float32", always_2d=True)
            resto, _ = soundfile.read(tmp / "instr.wav", dtype="float32", always_2d=True)
            n = min(len(mezcla), len(resto))
            soundfile.write(tmp / "voz.wav", (mezcla[:n] - resto[:n]).clip(-1, 1), r1)
        else:
            progreso(15, "voz", "separando la voz (sin instrumental; puede tardar)")
            tools.separate(tmp / "mezcla.wav", tmp / "voz.wav", tmp / "resto.wav")
        tools.ff("-i", tmp / "voz.wav", "-ac", "1", "-ar", E.RATE, tmp / "voz16.wav")
        muestras = soundfile.read(tmp / "voz16.wav", dtype="float32")[0]
        progreso(40, "timbre", "distinguiendo las voces por su timbre")
        orden = sorted(range(len(frases)), key=lambda i: frases[i][0])
        fr = [{"who": None, "words": [[float(frases[i][0]), float(frases[i][1]), "x"]]} for i in orden]
        cantantes = E.find_voices(fr, muestras, tools.device, tools.models)
    voces = [None] * len(frases)
    if cantantes:
        for pos, i in enumerate(orden):
            voces[i] = fr[pos]["who"]
    a.salida.write_text(json.dumps({"voces": voces, "cantantes": cantantes, "detectado": bool(cantantes), "con_instrumental": bool(instr)}), encoding="utf-8")
    progreso(100, "hecho", "voces repartidas" if cantantes else "no se distinguen dos voces en esta canción")
    return 0


if __name__ == "__main__":
    sys.exit(main())
