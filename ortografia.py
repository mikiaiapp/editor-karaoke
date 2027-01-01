"""Revisión ortográfica de la letra con diccionarios Hunspell de LibreOffice (se descargan la primera vez que se usa cada idioma a
DATA_DIR/diccionarios) y el motor Python `spylls`. Devuelve las palabras sospechosas con sugerencias."""
import os
import re
import threading
import urllib.request

DATOS = os.environ.get("DATA_DIR", os.path.join(os.path.dirname(os.path.abspath(__file__)), "datos"))
URL = "https://raw.githubusercontent.com/LibreOffice/dictionaries/master/%s/%s"
# idioma (cabecera #LANGUAGE o código) → (carpeta del repositorio, nombre del diccionario)
DICCIONARIOS = {"es": ("es", "es_ES"), "en": ("en", "en_US"), "it": ("it_IT", "it_IT"), "pt": ("pt_PT", "pt_PT"), "de": ("de", "de_DE_frami")}
NOMBRES = {"español": "es", "castellano": "es", "spanish": "es", "english": "en", "inglés": "en", "ingles": "en", "italiano": "it", "italian": "it",
           "português": "pt", "portugués": "pt", "portugues": "pt", "portuguese": "pt", "deutsch": "de", "alemán": "de", "aleman": "de", "german": "de"}
INTERJECCIONES = {"la", "na", "oh", "ah", "eh", "uh", "ay", "ey", "ooh", "oooh", "ohh", "ahh", "yeah", "hey", "mmm", "hmm", "uuh", "ou", "oe", "ie", "ye", "yo-ho", "lala", "nana"}
_cerrojo = threading.Lock()
_cargados = {}


def codigo_idioma(texto):
    t = (texto or "").strip().lower()
    return t if t in DICCIONARIOS else NOMBRES.get(t) or (t[:2] if t[:2] in DICCIONARIOS else None)


def _diccionario(cod):
    with _cerrojo:
        if cod in _cargados:
            return _cargados[cod]
        from spylls.hunspell import Dictionary
        carpeta, base = DICCIONARIOS[cod]
        destino = os.path.join(DATOS, "diccionarios")
        os.makedirs(destino, exist_ok=True)
        for ext in (".dic", ".aff"):
            f = os.path.join(destino, base + ext)
            if not os.path.isfile(f):
                with urllib.request.urlopen(urllib.request.Request(URL % (carpeta, base + ext), headers={"User-Agent": "UltraStarMiki"}), timeout=60) as r:
                    datos = r.read()
                with open(f + ".tmp", "wb") as o:
                    o.write(datos)
                os.replace(f + ".tmp", f)
        _cargados[cod] = Dictionary.from_files(os.path.join(destino, base))
        return _cargados[cod]


def limpiar(palabra):
    return palabra.strip("¿¡?!,.;:\"“”«»()[]{}…—–-_*").replace("’", "'")


def revisar(idioma, palabras, ignoradas=()):
    """{"idioma": cod, "dudosas": {palabra: [sugerencias]}} para las palabras que el diccionario no conoce."""
    cod = codigo_idioma(idioma)
    if not cod:
        return {"idioma": None, "dudosas": {}}
    d = _diccionario(cod)
    ign = {i.lower() for i in ignoradas}
    dudosas = {}
    for w in dict.fromkeys(limpiar(p) for p in palabras):
        if len(w) < 2 or w.lower() in ign or w.lower() in INTERJECCIONES or re.search(r"\d|(.)\1{2,}", w) or re.fullmatch(r"[A-ZÁÉÍÓÚÑ.]{2,}", w):
            continue
        if d.lookup(w) or d.lookup(w.lower()) or d.lookup(w.capitalize()):
            continue
        if len(dudosas) >= 150:
            break
        dudosas[w] = [s for s in d.suggest(w) if s.lower() != w.lower()][:5]
    return {"idioma": cod, "dudosas": dudosas}
