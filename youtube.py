"""Autorización de la API de YouTube por usuario (para quitar de tu lista lo ya descargado). Solo librería estándar.
Cada usuario sube su propio JSON de credenciales de Google («aplicación de escritorio») y autoriza una vez."""
import base64
import hashlib
import json
import os
import re
import secrets
import urllib.parse
import urllib.request

SCOPE = "https://www.googleapis.com/auth/youtube"


def _dir(datos, uid):
    d = os.path.join(datos, "usuarios", str(uid), "youtube")
    os.makedirs(d, mode=0o700, exist_ok=True)
    return d


def _escribir(ruta, datos):
    fd = os.open(ruta, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w") as f:
        json.dump(datos, f)


def _cliente(datos, uid):
    d = json.load(open(os.path.join(_dir(datos, uid), "client_secret.json")))
    return d.get("installed") or d["web"]


def estado(datos, uid):
    d = _dir(datos, uid)
    return {"credenciales": os.path.exists(os.path.join(d, "client_secret.json")), "autorizado": os.path.exists(os.path.join(d, "token.json"))}


def guardar_credenciales(datos, uid, texto):
    try:
        j = json.loads(texto)
        c = j.get("installed") or j.get("web")
        if not c or not all(k in c for k in ("client_id", "client_secret", "auth_uri", "token_uri")):
            raise ValueError
    except ValueError:
        raise ValueError("No parece un JSON de credenciales OAuth de Google (debe traer «installed» con client_id y client_secret).")
    d = _dir(datos, uid)
    _escribir(os.path.join(d, "client_secret.json"), j)
    for n in ("token.json", "pendiente.json"):
        if os.path.exists(os.path.join(d, n)):
            os.remove(os.path.join(d, n))


def quitar(datos, uid):
    d = _dir(datos, uid)
    for n in ("client_secret.json", "token.json", "pendiente.json"):
        if os.path.exists(os.path.join(d, n)):
            os.remove(os.path.join(d, n))


def enlace(datos, uid):
    c = _cliente(datos, uid)
    verif = secrets.token_urlsafe(64)
    reto = base64.urlsafe_b64encode(hashlib.sha256(verif.encode()).digest()).rstrip(b"=").decode()
    estado_ = secrets.token_urlsafe(16)
    _escribir(os.path.join(_dir(datos, uid), "pendiente.json"), {"verificador": verif, "estado": estado_})
    q = {"client_id": c["client_id"], "redirect_uri": c["redirect_uris"][0], "response_type": "code", "scope": SCOPE,
         "access_type": "offline", "prompt": "consent", "code_challenge": reto, "code_challenge_method": "S256", "state": estado_}
    return c["auth_uri"] + "?" + urllib.parse.urlencode(q)


def _peticion_token(datos, uid, campos):
    c = _cliente(datos, uid)
    campos = dict(campos, client_id=c["client_id"], client_secret=c["client_secret"])
    with urllib.request.urlopen(urllib.request.Request(c["token_uri"], urllib.parse.urlencode(campos).encode()), timeout=30) as r:
        return json.load(r)


def canjear(datos, uid, entrada):
    d = _dir(datos, uid)
    p = json.load(open(os.path.join(d, "pendiente.json")))
    q = urllib.parse.parse_qs(urllib.parse.urlparse(entrada).query)
    codigo = q.get("code", [entrada.strip()])[0]
    if q.get("state") and q["state"][0] != p["estado"]:
        raise ValueError("El enlace no corresponde a esta autorización: genera uno nuevo.")
    c = _cliente(datos, uid)
    t = _peticion_token(datos, uid, {"grant_type": "authorization_code", "code": codigo, "redirect_uri": c["redirect_uris"][0],
                                      "code_verifier": p["verificador"]})
    if "refresh_token" not in t:
        raise ValueError("Google no ha devuelto permiso permanente; repite la autorización desde el principio.")
    _escribir(os.path.join(d, "token.json"), {"refresh_token": t["refresh_token"], "scope": t.get("scope")})
    os.remove(os.path.join(d, "pendiente.json"))


def _acceso(datos, uid):
    r = json.load(open(os.path.join(_dir(datos, uid), "token.json")))["refresh_token"]
    return _peticion_token(datos, uid, {"grant_type": "refresh_token", "refresh_token": r})["access_token"]


def api(datos, uid, metodo, ruta, **params):
    req = urllib.request.Request("https://www.googleapis.com/youtube/v3/%s?%s" % (ruta, urllib.parse.urlencode(params)), method=metodo,
                                 headers={"Authorization": "Bearer " + _acceso(datos, uid)})
    with urllib.request.urlopen(req, timeout=30) as r:
        cuerpo = r.read()
    return json.loads(cuerpo) if cuerpo else {}


def elementos_lista(datos, uid, url):
    """{id_vídeo: id_elemento} de una lista propia; {} si no hay autorización o no es una lista accesible."""
    m = re.search(r"[?&]list=([\w-]+)", url)
    if not m or not estado(datos, uid)["autorizado"]:
        return {}
    out, tok = {}, None
    while True:
        p = {"part": "snippet", "playlistId": m.group(1), "maxResults": 50}
        if tok:
            p["pageToken"] = tok
        d = api(datos, uid, "GET", "playlistItems", **p)
        for it in d.get("items", []):
            vid = it["snippet"].get("resourceId", {}).get("videoId")
            if vid:
                out[vid] = it["id"]
        tok = d.get("nextPageToken")
        if not tok:
            return out
