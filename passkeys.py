"""Claves de acceso (passkeys / WebAuthn): entrar con Face ID, huella o PIN del dispositivo, sin usuario, contraseña ni código.
Contrato igual en todas las apps con usuarios: retos aleatorios en memoria, de un solo uso y 5 minutos; credenciales descubribles;
verificación de usuario obligatoria; comprobación de origen, dominio, firma y contador. Usa la librería «webauthn» (py_webauthn).
Si la librería no está, la función se apaga sola y el acceso con contraseña no cambia."""
import json
import os
import re
import secrets
import threading
import time
import urllib.parse

import db

try:
    from webauthn import (generate_authentication_options, generate_registration_options, options_to_json,
                          verify_authentication_response, verify_registration_response)
    from webauthn.helpers import base64url_to_bytes, bytes_to_base64url
    from webauthn.helpers.structs import (AuthenticatorSelectionCriteria, PublicKeyCredentialDescriptor,
                                          ResidentKeyRequirement, UserVerificationRequirement)
    DISPONIBLE = True
except Exception:
    DISPONIBLE = False

_retos = {}
_cerrojo = threading.Lock()
NOMBRE_APP = "UltraStar Editor Karaoke"


class ErrorPK(Exception):
    def __init__(self, mensaje, codigo=400):
        super().__init__(mensaje)
        self.codigo = codigo


def _es_ip_o_local(host):
    return not host or host == "localhost" or bool(re.match(r"^[\d.]+$", host)) or ":" in host


def rp(cabeceras, app_url):
    """(rp_id, origen): de WEBAUTHN_RP_ID/WEBAUTHN_ORIGIN o de APP_URL si es un dominio; si no (IP, localhost), de la propia petición
    (tras un proxy inverso: X-Forwarded-Host y X-Forwarded-Proto)."""
    env_id, env_origen = os.environ.get("WEBAUTHN_RP_ID"), os.environ.get("WEBAUTHN_ORIGIN")
    u = urllib.parse.urlparse(app_url)
    if env_id or (u.hostname and not _es_ip_o_local(u.hostname) and os.environ.get("APP_URL")):
        return env_id or u.hostname, env_origen or "%s://%s" % (u.scheme, u.netloc)
    host = (cabeceras.get("X-Forwarded-Host") or cabeceras.get("Host") or "localhost").split(",")[0].strip()
    esquema = (cabeceras.get("X-Forwarded-Proto") or "http").split(",")[0].strip()
    return env_id or host.split(":")[0], env_origen or "%s://%s" % (esquema, host)


def _guardar_reto(k, reto):
    ahora = time.time()
    with _cerrojo:
        for x in [x for x, v in _retos.items() if v[1] < ahora]:
            _retos.pop(x, None)
        _retos[k] = (reto, ahora + 300)


def _tomar_reto(k):
    with _cerrojo:
        r = _retos.pop(k, None)
    return r[0] if r and r[1] > time.time() else None


def _limpio(nombre):
    return re.sub(r"[<>]", "", str(nombre or "")).strip()[:40] or "Mi dispositivo"


def listar(uid):
    return {"passkeys": [{"id": p["id"], "name": p["nombre"], "createdAt": p["creada"], "lastUsed": p["usada"]}
                         for p in db.q("SELECT id,nombre,creada,usada FROM passkeys WHERE usuario_id=? ORDER BY creada", (uid,))]}


def opciones_registro(us, cabeceras, app_url):
    rp_id, _ = rp(cabeceras, app_url)
    import hashlib
    ya = db.q("SELECT id FROM passkeys WHERE usuario_id=?", (us["id"],))
    opts = generate_registration_options(
        rp_id=rp_id, rp_name=NOMBRE_APP, user_id=hashlib.sha256(("passkeys:%d" % us["id"]).encode()).digest(),
        user_name=us["correo"], user_display_name=us["correo"],
        authenticator_selection=AuthenticatorSelectionCriteria(resident_key=ResidentKeyRequirement.REQUIRED,
                                                               user_verification=UserVerificationRequirement.REQUIRED),
        exclude_credentials=[PublicKeyCredentialDescriptor(id=base64url_to_bytes(p["id"])) for p in ya])
    _guardar_reto("reg:%d" % us["id"], opts.challenge)
    return json.loads(options_to_json(opts))


def verificar_registro(us, cabeceras, app_url, datos):
    rp_id, origen = rp(cabeceras, app_url)
    resp = datos.get("response") or {}
    reto = _tomar_reto("reg:%d" % us["id"])
    if not reto:
        raise ErrorPK("La operación ha caducado. Inténtalo de nuevo.")
    try:
        v = verify_registration_response(credential=resp, expected_challenge=reto, expected_rp_id=rp_id, expected_origin=origen,
                                         require_user_verification=True)
    except Exception:
        raise ErrorPK("No se pudo registrar la clave de acceso")
    cid = bytes_to_base64url(v.credential_id)
    if db.uno("SELECT id FROM passkeys WHERE id=?", (cid,)):
        raise ErrorPK("Esa clave ya está registrada", 409)
    nombre = _limpio(datos.get("name"))
    base, n = nombre, 1
    while db.uno("SELECT id FROM passkeys WHERE usuario_id=? AND nombre=?", (us["id"], nombre)):     # numerar si se repite
        n += 1
        nombre = "%s %d" % (base[:36], n)
    db.ejecutar("INSERT INTO passkeys(id,usuario_id,clave_publica,contador,transportes,tipo,copia,nombre,creada,usada) VALUES(?,?,?,?,?,?,?,?,?,NULL)",
                (cid, us["id"], bytes_to_base64url(v.credential_public_key), v.sign_count,
                 json.dumps((resp.get("response") or {}).get("transports") or []), str(v.credential_device_type.value),
                 1 if v.credential_backed_up else 0, nombre, time.time()))
    return {"success": True, "id": cid}


def eliminar(us, cid):
    if not db.uno("SELECT id FROM passkeys WHERE id=? AND usuario_id=?", (cid, us["id"])):
        raise ErrorPK("Clave no encontrada", 404)
    db.ejecutar("DELETE FROM passkeys WHERE id=?", (cid,))
    return {"success": True}


def opciones_acceso(cabeceras, app_url):
    rp_id, _ = rp(cabeceras, app_url)
    opts = generate_authentication_options(rp_id=rp_id, user_verification=UserVerificationRequirement.REQUIRED)
    cid = secrets.token_hex(16)
    _guardar_reto("login:" + cid, opts.challenge)
    return {"options": json.loads(options_to_json(opts)), "challengeId": cid}


def verificar_acceso(cabeceras, app_url, datos):
    """Devuelve la fila del usuario cuando la clave es válida."""
    rp_id, origen = rp(cabeceras, app_url)
    resp = datos.get("response") or {}
    cid = resp.get("id")
    reto = _tomar_reto("login:" + str(datos.get("challengeId") or ""))
    if not reto or not cid:
        raise ErrorPK("La operación ha caducado. Inténtalo de nuevo.", 401)
    pk = db.uno("SELECT * FROM passkeys WHERE id=?", (cid,))
    if not pk:
        raise ErrorPK("Clave de acceso no reconocida", 401)
    try:
        v = verify_authentication_response(credential=resp, expected_challenge=reto, expected_rp_id=rp_id, expected_origin=origen,
                                           credential_public_key=base64url_to_bytes(pk["clave_publica"]),
                                           credential_current_sign_count=pk["contador"], require_user_verification=True)
    except Exception:
        raise ErrorPK("No se pudo verificar la clave de acceso", 401)
    us = db.uno("SELECT * FROM usuarios WHERE id=?", (pk["usuario_id"],))
    if not us or not us["verificado"]:
        raise ErrorPK("Cuenta no verificada. Revisa tu email.", 403)
    db.ejecutar("UPDATE passkeys SET contador=?, usada=? WHERE id=?", (v.new_sign_count, time.time(), cid))
    return us
