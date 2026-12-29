"""Usuarios según el estándar de ContaMiki: correo + contraseña (bcrypt), verificación por correo, sesión JWT de 30 días,
doble factor TOTP y recuperación de contraseña. Solo librería estándar salvo bcrypt y qrcode."""
import base64
import hashlib
import hmac
import json
import os
import re
import secrets
import smtplib
import struct
import sys
import time
import urllib.request
from email.message import EmailMessage
from email.utils import formataddr

import bcrypt

import db

NOMBRE_APP = "Editor Karaoke"
JWT_SECRET = os.environ.get("JWT_SECRET", "")
APP_URL = os.environ.get("APP_URL", "http://localhost:8097").rstrip("/")
COOKIE = "ek_sesion"
CORREO_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


class ErrorAuth(Exception):
    def __init__(self, mensaje, codigo=400):
        super().__init__(mensaje)
        self.codigo = codigo


# ---------- JWT HS256 ----------
def _b64(b):
    return base64.urlsafe_b64encode(b).rstrip(b"=").decode()


def _unb64(s):
    return base64.urlsafe_b64decode(s + "=" * (-len(s) % 4))


def firmar(carga, segundos):
    cab = _b64(json.dumps({"alg": "HS256", "typ": "JWT"}).encode())
    cuerpo = _b64(json.dumps(dict(carga, exp=int(time.time()) + segundos)).encode())
    firma = hmac.new(JWT_SECRET.encode(), (cab + "." + cuerpo).encode(), hashlib.sha256).digest()
    return cab + "." + cuerpo + "." + _b64(firma)


def comprobar(token):
    try:
        cab, cuerpo, firma = token.split(".")
        esperada = hmac.new(JWT_SECRET.encode(), (cab + "." + cuerpo).encode(), hashlib.sha256).digest()
        if not hmac.compare_digest(esperada, _unb64(firma)):
            return None
        c = json.loads(_unb64(cuerpo))
        return c if c.get("exp", 0) > time.time() else None
    except Exception:
        return None


# ---------- TOTP ----------
def _totp(secreto, t=None):
    clave = base64.b32decode(secreto + "=" * (-len(secreto) % 8))
    paso = int((t or time.time()) // 30)
    h = hmac.new(clave, struct.pack(">Q", paso), hashlib.sha1).digest()
    o = h[-1] & 15
    return "%06d" % ((struct.unpack(">I", h[o:o + 4])[0] & 0x7FFFFFFF) % 1000000)


def totp_valido(secreto, codigo):
    codigo = re.sub(r"\D", "", str(codigo))
    ahora = time.time()
    return any(hmac.compare_digest(_totp(secreto, ahora + d * 30), codigo) for d in (-1, 0, 1))


# ---------- Correo (servicio central → SMTP → registro) ----------
def enviar_correo(para, asunto, texto, html):
    central = os.environ.get("CENTRAL_EMAIL_URL")
    if central and os.environ.get("CENTRAL_EMAIL_KEY"):
        cuerpo = json.dumps({"to": para, "subject": asunto, "text": texto, "html": html,
                             "key": os.environ["CENTRAL_EMAIL_KEY"], "fromName": NOMBRE_APP}).encode()
        urllib.request.urlopen(urllib.request.Request(central.rstrip("/") + "/send", cuerpo, {"Content-Type": "application/json"}), timeout=20)
        return
    host = os.environ.get("SMTP_HOST")
    if host:
        puerto = int(os.environ.get("SMTP_PORT", "587"))
        m = EmailMessage()
        m["Subject"], m["To"] = asunto, para
        m["From"] = formataddr((NOMBRE_APP, os.environ.get("SMTP_FROM") or os.environ.get("SMTP_USER", "")))
        m.set_content(texto)
        m.add_alternative(html, subtype="html")
        directo = puerto == 465 or os.environ.get("SMTP_SECURE", "").lower() == "true"
        s = smtplib.SMTP_SSL(host, puerto, timeout=20) if directo else smtplib.SMTP(host, puerto, timeout=20)
        with s:
            if not directo:
                s.starttls()
            if os.environ.get("SMTP_USER"):
                s.login(os.environ["SMTP_USER"], os.environ.get("SMTP_PASS", ""))
            s.send_message(m)
        return
    # modo de prueba: el correo se escribe en el registro del contenedor (nunca se devuelve por la API)
    sys.stderr.write("[CORREO DE PRUEBA] para=%s asunto=%s\n%s\n" % (para, asunto, texto))
    sys.stderr.flush()


def _correo_verificacion(correo, token, reenvio=False):
    enlace = "%s?action=verify&token=%s" % (APP_URL, token)
    if reenvio:
        enviar_correo(correo, "Verifica tu cuenta en %s (Reenvío)" % NOMBRE_APP, "Haz click en este enlace para activar tu cuenta: " + enlace,
                      '<p>Has solicitado reenviar el correo de validación.</p><p><a href="%s">Activar cuenta ahora</a></p>' % enlace)
    else:
        enviar_correo(correo, "Verifica tu cuenta en %s" % NOMBRE_APP, "Haz click en este enlace para activar tu cuenta: " + enlace,
                      '<p>Bienvenido a %s.</p><p>Para activar tu cuenta, haz clic aquí:</p><a href="%s">%s</a>' % (NOMBRE_APP, enlace, enlace))


# ---------- Operaciones ----------
def registro_abierto():
    if db.uno("SELECT id FROM usuarios LIMIT 1") is None:
        return True       # el primero siempre puede (será el administrador)
    return db.global_get("registro_abierto", "true" if os.environ.get("REGISTRO_ABIERTO", "").lower() == "true" else "false") == "true"


def registrar(correo, clave):
    correo = (correo or "").strip().lower()
    if not correo or not clave:
        raise ErrorAuth("Datos incompletos")
    if not CORREO_RE.match(correo):
        raise ErrorAuth("El usuario debe ser un email válido")
    if db.uno("SELECT id FROM usuarios WHERE correo=?", (correo,)):
        raise ErrorAuth("Usuario/Email ya registrado")
    if not registro_abierto():
        raise ErrorAuth("El registro está cerrado. Pide al administrador que lo abra o que te dé de alta.", 403)
    primero = db.uno("SELECT id FROM usuarios LIMIT 1") is None
    token = secrets.token_hex(32)
    h = bcrypt.hashpw(clave.encode()[:72], bcrypt.gensalt(10)).decode()
    db.ejecutar("INSERT INTO usuarios(correo,hash,admin,verificado,tok_verif,creado) VALUES(?,?,?,?,?,?)",
                (correo, h, 1 if primero else 0, 0, token, time.time()))
    try:
        _correo_verificacion(correo, token)
    except Exception as e:
        sys.stderr.write("No se pudo enviar el correo de verificación: %s\n" % type(e).__name__)
    return {"ok": True, "mensaje": "Cuenta creada. Revisa tu correo para verificarla."}


def verificar(token):
    u = token and db.uno("SELECT id FROM usuarios WHERE tok_verif=?", (token,))
    if not u:
        raise ErrorAuth("Token inválido o expirado")
    db.ejecutar("UPDATE usuarios SET verificado=1, tok_verif=NULL WHERE id=?", (u["id"],))
    return {"ok": True}


def reenviar(correo):
    u = db.uno("SELECT * FROM usuarios WHERE correo=?", ((correo or "").strip().lower(),))
    if u and not u["verificado"]:
        token = secrets.token_hex(32)
        db.ejecutar("UPDATE usuarios SET tok_verif=? WHERE id=?", (token, u["id"]))
        try:
            _correo_verificacion(u["correo"], token, True)
        except Exception as e:
            sys.stderr.write("No se pudo reenviar la verificación: %s\n" % type(e).__name__)
    return {"ok": True}


def sesion_de(u):
    return firmar({"uid": u["id"]}, 30 * 86400)


def acceso(correo, clave):
    u = db.uno("SELECT * FROM usuarios WHERE correo=?", ((correo or "").strip().lower(),))
    if not u or not bcrypt.checkpw((clave or "").encode()[:72], u["hash"].encode()):
        raise ErrorAuth("Credenciales inválidas", 401)
    if not u["verificado"]:
        raise ErrorAuth("Cuenta no verificada. Revisa tu email.", 403)
    if u["totp_activo"]:
        return {"requires2fa": True, "tokenTemporal": firmar({"uid": u["id"], "para": "2fa"}, 300)}
    return {"sesion": sesion_de(u)}


def acceso_2fa(token, codigo):
    c = comprobar(token or "")
    if not c or c.get("para") != "2fa":
        raise ErrorAuth("Token temporal inválido o caducado", 401)
    u = db.uno("SELECT * FROM usuarios WHERE id=?", (c["uid"],))
    if not u or not u["totp_activo"] or not totp_valido(u["totp_secreto"], codigo):
        raise ErrorAuth("Código incorrecto", 401)
    return {"sesion": sesion_de(u)}


def olvide(correo):
    u = db.uno("SELECT * FROM usuarios WHERE correo=?", ((correo or "").strip().lower(),))
    if u:
        token = secrets.token_hex(32)
        db.ejecutar("UPDATE usuarios SET tok_rec=?, tok_rec_exp=? WHERE id=?", (token, time.time() + 3600, u["id"]))
        enlace = "%s?action=reset&token=%s" % (APP_URL, token)
        try:
            enviar_correo(u["correo"], "Recuperación de Contraseña - %s" % NOMBRE_APP, "Usa este enlace para cambiar tu contraseña: " + enlace,
                          '<p>Has solicitado recuperar tu contraseña.</p><p><a href="%s">Haz clic aquí para resetearla</a></p><p>Este enlace expira en 1 hora.</p>' % enlace)
        except Exception as e:
            sys.stderr.write("No se pudo enviar la recuperación: %s\n" % type(e).__name__)
    return {"ok": True}


def restablecer(token, nueva):
    u = token and db.uno("SELECT * FROM usuarios WHERE tok_rec=?", (token,))
    if not u or (u["tok_rec_exp"] or 0) < time.time() or not nueva:
        raise ErrorAuth("Enlace inválido o expirado")
    db.ejecutar("UPDATE usuarios SET hash=?, tok_rec=NULL, tok_rec_exp=NULL WHERE id=?",
                (bcrypt.hashpw(nueva.encode()[:72], bcrypt.gensalt(10)).decode(), u["id"]))
    return {"ok": True}


def cambiar_clave(u, actual, nueva):
    if not nueva or not bcrypt.checkpw((actual or "").encode()[:72], u["hash"].encode()):
        raise ErrorAuth("La contraseña actual no es correcta", 401)
    db.ejecutar("UPDATE usuarios SET hash=? WHERE id=?", (bcrypt.hashpw(nueva.encode()[:72], bcrypt.gensalt(10)).decode(), u["id"]))
    return {"ok": True}


def usuario_de_cookie(cabecera):
    for parte in (cabecera or "").split(";"):
        k, _, v = parte.strip().partition("=")
        if k == COOKIE:
            c = comprobar(v)
            if c and "para" not in c:
                return db.uno("SELECT * FROM usuarios WHERE id=?", (c["uid"],))
    return None


# ---------- 2FA ----------
def totp_preparar(u):
    secreto = base64.b32encode(secrets.token_bytes(20)).decode().rstrip("=")
    db.ejecutar("UPDATE usuarios SET totp_secreto=?, totp_activo=0 WHERE id=?", (secreto, u["id"]))
    uri = "otpauth://totp/%s:%s?secret=%s&issuer=%s" % (NOMBRE_APP.replace(" ", "%20"), u["correo"], secreto, NOMBRE_APP.replace(" ", "%20"))
    import qrcode
    import qrcode.image.svg
    img = qrcode.make(uri, image_factory=qrcode.image.svg.SvgPathImage, box_size=8)
    import io
    b = io.BytesIO()
    img.save(b)
    return {"secreto": secreto, "uri": uri, "qr_svg": b.getvalue().decode()}


def totp_confirmar(u, codigo):
    fresco = db.uno("SELECT totp_secreto FROM usuarios WHERE id=?", (u["id"],))
    if not fresco or not fresco["totp_secreto"] or not totp_valido(fresco["totp_secreto"], codigo):
        raise ErrorAuth("Código incorrecto")
    db.ejecutar("UPDATE usuarios SET totp_activo=1 WHERE id=?", (u["id"],))
    return {"ok": True}


def totp_quitar(u, codigo):
    fresco = db.uno("SELECT * FROM usuarios WHERE id=?", (u["id"],))
    if fresco["totp_activo"] and not totp_valido(fresco["totp_secreto"], codigo):
        raise ErrorAuth("Código incorrecto")
    db.ejecutar("UPDATE usuarios SET totp_activo=0, totp_secreto=NULL WHERE id=?", (u["id"],))
    return {"ok": True}
