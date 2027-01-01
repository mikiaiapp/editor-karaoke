"""Base de datos SQLite de la app (usuarios, ajustes por usuario y trabajos). Solo librería estándar."""
import json
import os
import sqlite3
import threading
import time

_lock = threading.RLock()
_con = None


def iniciar(ruta):
    global _con
    os.makedirs(os.path.dirname(ruta), exist_ok=True)
    _con = sqlite3.connect(ruta, check_same_thread=False, isolation_level=None)
    _con.row_factory = sqlite3.Row
    with _lock:
        _con.executescript("""
        CREATE TABLE IF NOT EXISTS usuarios(
            id INTEGER PRIMARY KEY AUTOINCREMENT, correo TEXT UNIQUE NOT NULL, hash TEXT NOT NULL,
            admin INTEGER NOT NULL DEFAULT 0, verificado INTEGER NOT NULL DEFAULT 0, tok_verif TEXT,
            tok_rec TEXT, tok_rec_exp REAL, totp_secreto TEXT, totp_activo INTEGER NOT NULL DEFAULT 0, creado REAL);
        CREATE TABLE IF NOT EXISTS ajustes(usuario_id INTEGER PRIMARY KEY, datos TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS vistas(usuario_id INTEGER NOT NULL, nombre TEXT NOT NULL, visto REAL NOT NULL, PRIMARY KEY(usuario_id, nombre));
        CREATE TABLE IF NOT EXISTS favoritas(usuario_id INTEGER NOT NULL, nombre TEXT NOT NULL, PRIMARY KEY(usuario_id, nombre));
        CREATE TABLE IF NOT EXISTS global(clave TEXT PRIMARY KEY, valor TEXT);
        CREATE TABLE IF NOT EXISTS trabajos(
            id INTEGER PRIMARY KEY AUTOINCREMENT, usuario_id INTEGER NOT NULL, tipo TEXT NOT NULL, estado TEXT NOT NULL,
            titulo TEXT, progreso TEXT, datos TEXT, creado REAL, actualizado REAL);
        """)
        _iniciar_passkeys()


def q(sql, args=()):
    with _lock:
        cur = _con.execute(sql, args)
        return cur.fetchall()


def uno(sql, args=()):
    r = q(sql, args)
    return dict(r[0]) if r else None


def ejecutar(sql, args=()):
    with _lock:
        return _con.execute(sql, args).lastrowid


# ---- ajustes globales y por usuario ----
def global_get(clave, defecto=None):
    r = uno("SELECT valor FROM global WHERE clave=?", (clave,))
    return r["valor"] if r else defecto


def global_set(clave, valor):
    ejecutar("INSERT INTO global(clave,valor) VALUES(?,?) ON CONFLICT(clave) DO UPDATE SET valor=excluded.valor", (clave, str(valor)))


AJUSTES_DEFECTO = {
    "descargas": "",                 # carpeta donde se guardan los vídeos bajados de YouTube (se elige en Ajustes)
    "canciones": "",                 # carpeta de canciones UltraStar (destino del procesado y lista del editor; se elige en Ajustes)
    "procesar": False,               # convertir en este equipo los vídeos bajados en canciones UltraStar
    "idioma": "es",                  # idioma de las letras (es, en, fr… o auto)
    "modelo": "",                    # modelo de Whisper (vacío: elegido según haya GPU o no)
    "remoto": False,                 # reconocer tramos en otro equipo con más potencia (el PC con tarjeta gráfica que vigila la carpeta de descargas)
    "quitar_de_lista": True,         # quitar de la lista de YouTube lo ya descargado (necesita la autorización de YouTube)
}


def ajustes_get(uid):
    r = uno("SELECT datos FROM ajustes WHERE usuario_id=?", (uid,))
    a = dict(AJUSTES_DEFECTO)
    if r:
        a.update(json.loads(r["datos"]))
    return a


def ajustes_set(uid, datos):
    a = ajustes_get(uid)
    a.update({k: v for k, v in datos.items() if k in AJUSTES_DEFECTO})
    ejecutar("INSERT INTO ajustes(usuario_id,datos) VALUES(?,?) ON CONFLICT(usuario_id) DO UPDATE SET datos=excluded.datos",
             (uid, json.dumps(a)))
    return a


# ---- trabajos ----
def trabajo_nuevo(uid, tipo, titulo, datos=None):
    ahora = time.time()
    return ejecutar("INSERT INTO trabajos(usuario_id,tipo,estado,titulo,progreso,datos,creado,actualizado) VALUES(?,?,?,?,?,?,?,?)",
                    (uid, tipo, "en cola", titulo, "", json.dumps(datos or {}), ahora, ahora))


def trabajo_set(tid, **campos):
    if "datos" in campos:
        campos["datos"] = json.dumps(campos["datos"])
    campos["actualizado"] = time.time()
    ejecutar("UPDATE trabajos SET %s WHERE id=?" % ",".join(k + "=?" for k in campos), (*campos.values(), tid))


def trabajo_get(tid):
    t = uno("SELECT * FROM trabajos WHERE id=?", (tid,))
    if t:
        t["datos"] = json.loads(t["datos"] or "{}")
    return t


def _iniciar_passkeys():
    _con.executescript("""
    CREATE TABLE IF NOT EXISTS passkeys(
        id TEXT PRIMARY KEY, usuario_id INTEGER NOT NULL, clave_publica TEXT NOT NULL, contador INTEGER NOT NULL DEFAULT 0,
        transportes TEXT, tipo TEXT, copia INTEGER, nombre TEXT, creada REAL, usada REAL);
    CREATE INDEX IF NOT EXISTS idx_passkeys_usuario ON passkeys(usuario_id);
    CREATE TABLE IF NOT EXISTS puntuaciones(
        id INTEGER PRIMARY KEY AUTOINCREMENT, usuario_id INTEGER NOT NULL, cancion TEXT NOT NULL, titulo TEXT, artista TEXT, fecha REAL NOT NULL,
        jugador TEXT, puntos INTEGER, notas INTEGER, doradas INTEGER, frases INTEGER, precision INTEGER, dificultad TEXT, voces TEXT);
    CREATE INDEX IF NOT EXISTS idx_punt_usuario ON puntuaciones(usuario_id, cancion);
    CREATE TABLE IF NOT EXISTS cola_edicion(
        id INTEGER PRIMARY KEY AUTOINCREMENT, usuario_id INTEGER NOT NULL, cancion TEXT NOT NULL, titulo TEXT, artista TEXT,
        marcada_por TEXT, nota TEXT, fecha REAL NOT NULL, estado TEXT NOT NULL DEFAULT 'pendiente', resuelta REAL);
    CREATE INDEX IF NOT EXISTS idx_cola_usuario ON cola_edicion(usuario_id, estado);
    CREATE TABLE IF NOT EXISTS puntos_anulados(usuario_id INTEGER NOT NULL, clave TEXT NOT NULL, PRIMARY KEY(usuario_id, clave));
    CREATE TABLE IF NOT EXISTS orto_ignoradas(usuario_id INTEGER NOT NULL, palabra TEXT NOT NULL, PRIMARY KEY(usuario_id, palabra));
    CREATE TABLE IF NOT EXISTS revisadas(usuario_id INTEGER NOT NULL, cancion TEXT NOT NULL, fecha REAL NOT NULL, PRIMARY KEY(usuario_id, cancion));
    """)
    try:                                      # qué voz de un dúo cantó cada jugador («voz de Zzoilo», «voz 2», «las dos voces»)
        _con.execute("ALTER TABLE puntuaciones ADD COLUMN cantante TEXT")
    except sqlite3.OperationalError:
        pass
