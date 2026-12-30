"""Entorno de procesado (Whisper, Demucs…): se crea dentro de la carpeta de datos la primera vez que se pide, para que la imagen
de Docker sea ligera y cualquier usuario tenga la función completa sin instalar nada a mano."""
import glob
import os
import subprocess
import sys

DATOS = os.environ.get("DATA_DIR", "/data")
AQUI = os.path.dirname(os.path.abspath(__file__))
DIR = os.path.join(DATOS, "herramientas")
VENV = os.path.join(DIR, "venv")
MARCA = os.path.join(DIR, "instalado.ok")
# Si ya tienes un entorno con las herramientas (p. ej. uno ya instalado en tu equipo), apunta a él con PROCESADO_PYTHON y no se instala nada.
EXTERNO = os.environ.get("PROCESADO_PYTHON")


def python():
    return EXTERNO or os.path.join(VENV, "bin", "python")


def entorno():
    e = dict(os.environ, PYTHONUTF8="1", PYTHONDONTWRITEBYTECODE="1", HF_HUB_DISABLE_SYMLINKS_WARNING="1",
             HF_HOME=os.path.join(DATOS, "procesado", "modelos", "hf"), TORCH_HOME=os.path.join(DATOS, "procesado", "modelos", "torch"))
    e.pop("PYTHONPATH", None)
    return e


def ffmpeg():
    """Ejecutable de ffmpeg (el del sistema, o el de imageio-ffmpeg del entorno de procesado)."""
    from shutil import which
    return which("ffmpeg") or "ffmpeg"


def estado():
    listo = bool(EXTERNO and os.path.exists(EXTERNO)) or os.path.exists(MARCA)
    return {"listo": listo, "externo": bool(EXTERNO), "ruta": EXTERNO or VENV}


def instalar(avance, cancelado):
    """Crea el entorno virtual, instala las dependencias (varios GB) y descarga los modelos."""
    if estado()["listo"]:
        return
    os.makedirs(DIR, exist_ok=True)

    def paso(texto, cmd):
        avance(texto)
        p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="replace", env=entorno())
        ultimas = []
        for l in p.stdout:
            l = l.strip()
            if l:
                ultimas = (ultimas + [l])[-5:]
                avance("%s — %s" % (texto, l[:160]))
            if cancelado():
                p.terminate()
                raise RuntimeError("Instalación cancelada")
        if p.wait() != 0:
            raise RuntimeError("%s ha fallado: %s" % (texto, " | ".join(ultimas)[-250:]))

    py = os.path.join(VENV, "bin", "python")
    if not os.path.exists(py):
        paso("Creando el entorno", [sys.executable, "-m", "venv", VENV])
    paso("Actualizando pip", [py, "-m", "pip", "install", "-U", "pip", "wheel"])
    paso("Instalando PyTorch (versión para procesador)", [py, "-m", "pip", "install", "torch==2.5.1", "torchaudio==2.5.1", "--index-url", "https://download.pytorch.org/whl/cpu"])     # versiones probadas con Demucs 4.0.1
    paso("Instalando Whisper, Demucs y el resto", [py, "-m", "pip", "install", "-r", os.path.join(AQUI, "procesado", "requisitos.txt")])
    paso("Descargando los modelos", [py, os.path.join(AQUI, "procesado", "extraer.py"), "--preparar", "--local", os.path.join(DATOS, "procesado"), "--cpu"])
    open(MARCA, "w").write("ok\n")
