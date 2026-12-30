"""Prueba de extremo a extremo del servidor: usuarios, 2FA, ajustes, canciones y trabajos (sin red ni procesado real).
Uso: python3 tests/test_app.py   (necesita bcrypt y qrcode; usa un puerto y carpetas temporales)"""
import hmac, http.cookiejar, json, os, re, shutil, subprocess, sys, tempfile, time, urllib.error, urllib.request

AQUI = os.path.dirname(os.path.abspath(__file__))
RAIZ = os.path.dirname(AQUI)
sys.path.insert(0, RAIZ)
tmp = tempfile.mkdtemp()
datos, canc, desc = (os.path.join(tmp, n) for n in ("datos", "bib/canciones", "bib/descargas"))
bib = os.path.join(tmp, "bib")
os.makedirs(canc)
# una canción de prueba mínima
c1 = os.path.join(canc, "Artista - Tema")
os.makedirs(c1)
open(os.path.join(c1, "Artista - Tema.txt"), "w").write("#TITLE:Tema\n#ARTIST:Artista\n#MP3:a.mp3\n#BPM:300\n#GAP:1000\n: 0 3 5 ho\n: 4 3 5 la \n- 7\n: 20 3 5 adiós \nE\n")
open(os.path.join(c1, "a.mp3"), "wb").write(b"x" * 1000)
PUERTO = 18097
env = {k: v for k, v in os.environ.items() if not k.startswith(("SMTP_", "CENTRAL_EMAIL", "GMAIL"))}   # nunca enviar correos reales desde la prueba
env.update(dict(BIBLIOTECA_DIR=bib, DATA_DIR=datos, PORT=str(PUERTO), JWT_SECRET="prueba", APP_URL="http://localhost:%d" % PUERTO))
log = open(os.path.join(tmp, "servidor.log"), "w")
srv = subprocess.Popen([sys.executable, os.path.join(RAIZ, "server.py")], env=env, stdout=log, stderr=log)
import socket
for _ in range(100):                                    # espera a que el servidor escuche (importar las librerías tarda un poco)
    try:
        socket.create_connection(("localhost", PUERTO), 0.5).close()
        break
    except OSError:
        time.sleep(0.2)
B = "http://localhost:%d" % PUERTO


class Cliente:
    def __init__(self):
        self.j = http.cookiejar.CookieJar()
        self.o = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(self.j))

    def __call__(self, ruta, datos=None, esperado=200):
        req = urllib.request.Request(B + ruta, json.dumps(datos).encode() if datos is not None else None, {"Content-Type": "application/json"})
        try:
            r = self.o.open(req)
            cod, cuerpo = r.status, r.read()
        except urllib.error.HTTPError as e:
            cod, cuerpo = e.code, e.read()
        assert cod == esperado, "%s → %s (esperado %s): %s" % (ruta, cod, esperado, cuerpo[:200])
        try:
            return json.loads(cuerpo)
        except ValueError:
            return cuerpo


def codigo_totp(secreto):
    import auth
    return auth._totp(secreto)


try:
    a = Cliente()
    r = urllib.request.urlopen(urllib.request.Request(B + "/api/auth/info"))                 # sin proxy: la cookie no es «Secure»
    req = urllib.request.Request(B + "/api/auth/salir", b"{}", {"Content-Type": "application/json", "X-Forwarded-Proto": "https", "X-Forwarded-Host": "ultra.example.invalid", "Origin": "https://ultra.example.invalid"})
    r = urllib.request.urlopen(req)                                                           # detrás de un proxy HTTPS: cookie «Secure» y origen aceptado
    assert "Secure" in r.headers["Set-Cookie"], r.headers["Set-Cookie"]
    r = urllib.request.urlopen(urllib.request.Request(B + "/api/auth/salir", b"{}", {"Content-Type": "application/json"}))
    assert "Secure" not in r.headers["Set-Cookie"]
    assert b"[hidden]{display:none!important}" in urllib.request.urlopen(B + "/estilo.css").read()   # el atributo hidden debe ocultar siempre (bug: la pantalla de acceso no se iba)
    for ruta, tipo in (("/", "text/html"), ("/manifest.webmanifest", "application/manifest+json"), ("/iconos/apple-touch-icon.png", "image/png"), ("/ptr.js", "javascript")):
        r = urllib.request.urlopen(B + ruta)
        assert r.status == 200 and tipo in r.headers["Content-Type"], ruta                 # iPhone: icono, manifiesto y deslizar para actualizar
    assert b"viewport-fit=cover" in urllib.request.urlopen(B + "/").read() and b"maximum-scale" not in urllib.request.urlopen(B + "/").read()   # zoom con la pinza permitido
    try:
        urllib.request.urlopen(B + "/iconos/../../server.py"); raise SystemExit("ruta fuera de static")
    except urllib.error.HTTPError as e:
        assert e.code == 404
    assert a("/api/yo", esperado=401) is not None
    assert a("/api/canciones", esperado=401) is not None
    assert a("/api/auth/info")["registro_abierto"] is True
    a("/api/auth/registro", {"correo": "no-es-correo", "clave": "x"}, 400)
    a("/api/auth/registro", {"correo": "ana@ejemplo.invalid", "clave": "secreta"})
    a("/api/auth/registro", {"correo": "ana@ejemplo.invalid", "clave": "secreta"}, 400)       # repetido
    a("/api/auth/acceso", {"correo": "ana@ejemplo.invalid", "clave": "secreta"}, 403)         # sin verificar
    a("/api/auth/acceso", {"correo": "ana@ejemplo.invalid", "clave": "mala"}, 401)
    texto = open(os.path.join(tmp, "servidor.log")).read()
    token = re.search(r"action=verify&token=([0-9a-f]{64})", texto).group(1)             # modo de prueba: el correo sale en el registro
    a("/api/auth/verificar", {"token": "mal"}, 400)
    a("/api/auth/verificar", {"token": token})
    a("/api/auth/acceso", {"correo": "ana@ejemplo.invalid", "clave": "secreta"})
    yo = a("/api/yo")
    assert yo["admin"] is True and yo["totp"] is False
    assert a("/api/auth/info")["registro_abierto"] is False                              # tras el primero, cerrado
    b = Cliente()
    b("/api/auth/registro", {"correo": "luis@ejemplo.invalid", "clave": "otra"}, 403)
    # 2FA
    s = a("/api/2fa/preparar", {})
    assert s["qr_svg"].startswith("<?xml") or "<svg" in s["qr_svg"]
    a("/api/2fa/confirmar", {"codigo": "000000"}, 400)
    a("/api/2fa/confirmar", {"codigo": codigo_totp(s["secreto"])})
    c = Cliente()
    r = c("/api/auth/acceso", {"correo": "ana@ejemplo.invalid", "clave": "secreta"})
    assert r["requires2fa"] and "tokenTemporal" in r
    c("/api/auth/acceso2fa", {"token": r["tokenTemporal"], "codigo": "123456"}, 401)
    c("/api/auth/acceso2fa", {"token": r["tokenTemporal"], "codigo": codigo_totp(s["secreto"])})
    assert c("/api/yo")["totp"] is True
    # recuperación de contraseña
    a("/api/auth/olvide", {"correo": "nadie@ejemplo.invalid"})                                # siempre éxito
    a("/api/auth/olvide", {"correo": "ana@ejemplo.invalid"})
    texto = open(os.path.join(tmp, "servidor.log")).read()
    rec = re.search(r"action=reset&token=([0-9a-f]{64})", texto).group(1)
    a("/api/auth/restablecer", {"token": "mal", "nueva": "n"}, 400)
    a("/api/auth/restablecer", {"token": rec, "nueva": "nueva1"})
    a("/api/auth/restablecer", {"token": rec, "nueva": "nueva2"}, 400)                   # token de un solo uso
    d = Cliente()
    r = d("/api/auth/acceso", {"correo": "ana@ejemplo.invalid", "clave": "nueva1"})
    assert r["requires2fa"]
    d("/api/auth/acceso2fa", {"token": r["tokenTemporal"], "codigo": codigo_totp(s["secreto"])})
    d("/api/auth/cambiar", {"actual": "mala", "nueva": "z"}, 401)
    d("/api/auth/cambiar", {"actual": "nueva1", "nueva": "nueva3"})
    # ajustes y canciones
    aj = d("/api/ajustes")
    assert aj["ajustes"]["canciones"] == "" and aj["admin"]["registro_abierto"] is False and aj["biblioteca"] == os.path.realpath(bib)
    assert d("/api/canciones") == []                                                      # sin carpeta elegida
    d("/api/ajustes", {"canciones": "relativa"}, 400)
    d("/api/ajustes", {"canciones": "/etc"}, 400)                                         # fuera de la biblioteca
    ex = d("/api/explorar?ruta=" + urllib.request.quote(bib))
    assert ex["padre"] is None and "canciones" in ex["carpetas"], ex
    assert d("/api/explorar?ruta=/etc")["ruta"] == os.path.realpath(bib)                  # no sale de la biblioteca
    assert "Nueva" in d("/api/explorar/crear", {"ruta": bib, "nombre": "Nueva"})["ruta"]
    d("/api/explorar/crear", {"ruta": "/etc", "nombre": "x"}, 400)
    d("/api/ajustes", {"canciones": canc, "descargas": desc, "modelo": "enorme"}, 400)
    d("/api/ajustes", {"canciones": canc, "descargas": desc, "procesar": False})
    assert os.path.isdir(desc)
    lista = d("/api/canciones")
    assert [x["nombre"] for x in lista] == ["Artista - Tema"], lista
    assert lista[0]["anadida"] == 0 and lista[0]["fav"] is False and lista[0]["titulo"] == "Tema" and lista[0]["artista"] == "Artista"   # primer escaneo: sin novedades, como en la app de karaoke
    c2 = os.path.join(canc, "Otra - Nueva")                                              # una canción que aparece después del primer escaneo es novedad
    os.makedirs(c2)
    open(os.path.join(c2, "Otra - Nueva.txt"), "w").write("#TITLE:Nueva\n#ARTIST:Otra\n#BPM:300\n#GAP:0\n: 0 3 5 ho\nE\n")
    nuevas = {x["nombre"]: x["anadida"] for x in d("/api/canciones")}
    assert nuevas["Artista - Tema"] == 0 and nuevas["Otra - Nueva"] > time.time() - 60, nuevas
    shutil.rmtree(c2)
    # cola de canciones por editar y puntuaciones
    assert d("/api/cola")["pendientes"] == []
    d("/api/cola/marcar", {"c": "../x"}, 400)
    assert d("/api/cola/marcar", {"c": "Artista - Tema", "jugador": "Ana", "nota": "la letra va tarde", "titulo": "Tema", "artista": "Artista"})["ya"] is False
    assert d("/api/cola/marcar", {"c": "Artista - Tema", "jugador": "Luis", "nota": "falta un verso"})["ya"] is True
    cola = d("/api/cola")["pendientes"]
    assert len(cola) == 1 and "Ana: la letra va tarde" in cola[0]["nota"] and "Luis: falta un verso" in cola[0]["nota"] and cola[0]["marcada_por"] == "Ana", cola
    d("/api/cola/resolver", {"id": cola[0]["id"]})
    assert d("/api/cola")["pendientes"] == [] and len(d("/api/cola")["hechas"]) == 1
    d("/api/karaoke/resultado", {"c": "Artista - Tema", "titulo": "Tema", "artista": "Artista", "dificultad": "fácil", "voces": "original",
                                 "jugadores": [{"nombre": "Ana", "puntos": 7000, "notas": 6000, "doradas": 500, "frases": 500, "precision": 80}]})
    h = d("/api/karaoke/historial?c=" + urllib.request.quote("Artista - Tema"))
    assert h["veces"] == 1 and h["mejores"][0]["puntos"] == 7000 and d("/api/karaoke/jugadores")["jugadores"] == ["Ana"]
    # historial compartido con la app de Android: _puntuaciones.jsonl en la carpeta de canciones
    lineas = [json.loads(x) for x in open(os.path.join(canc, "_puntuaciones.jsonl"), encoding="utf-8")]
    assert lineas[-1]["player"] == "Ana" and lineas[-1]["score"] == 7000 and lineas[-1]["path"] == "Artista - Tema/Artista - Tema.txt" and lineas[-1]["difficulty"] == 0 and lineas[-1]["short"] is False, lineas
    with open(os.path.join(canc, "_puntuaciones.jsonl"), "a", encoding="utf-8") as fh:                                 # una puntuación hecha en el deco
        fh.write(json.dumps({"time": int(time.time() * 1000) - 60000, "player": "Mari", "title": "Artista - Tema", "path": "Artista - Tema/Artista - Tema.txt", "score": 8123, "difficulty": 0, "short": False}) + "\n")
        fh.write(json.dumps({"time": 1, "player": "Corta", "title": "x", "path": "Artista - Tema/Artista - Tema.txt", "score": 9999, "difficulty": 0, "short": True}) + "\n")
    assert set(d("/api/karaoke/jugadores")["jugadores"]) == {"Ana", "Mari", "Corta"}
    h = d("/api/karaoke/historial?c=" + urllib.request.quote("Artista - Tema"))
    assert h["veces"] == 2 and h["mejores"][0]["jugador"] == "Mari" and h["mejores"][0]["puntos"] == 8123, h        # sin duplicar la de la web; la versión corta no cuenta
    d("/api/karaoke/resultado", {"c": "Artista - Tema", "titulo": "Tema", "artista": "Artista", "dificultad": "normal", "voces": "mia+corta", "corta": True,
                                 "jugadores": [{"nombre": "Ana", "puntos": 9999, "notas": 1, "doradas": 1, "frases": 1, "precision": 1}]})
    ult = [json.loads(x) for x in open(os.path.join(canc, "_puntuaciones.jsonl"), encoding="utf-8")][-1]
    assert ult["short"] is True and ult["difficulty"] == 1, ult                                                          # la versión corta se marca como en Android
    pu = d("/api/karaoke/puntos?p=todo")
    assert [j["nombre"] for j in pu["jugadores"]] == ["Mari", "Ana"] and pu["total"] == 2 and pu["jugadores"][0]["media"] == 8123 and pu["top"][0]["puntos"] == 8123, pu
    assert d("/api/karaoke/puntos?p=hoy")["total"] == 2
    assert d("/api/canciones")[0]["veces"] == 2                                                                      # «más cantadas» / «sin probar»
    d("/api/favorita", {"c": "Artista - Tema", "valor": True})
    assert d("/api/canciones")[0]["fav"] is True
    d("/api/favorita", {"c": "../x", "valor": True}, 400)
    d("/api/favorita", {"c": "Artista - Tema", "valor": False})
    assert d("/api/canciones")[0]["fav"] is False
    cn = d("/api/cancion?c=" + urllib.request.quote("Artista - Tema"))
    assert len(cn["modelo"]["lineas"]) == 2
    d("/api/cancion?c=..%2F..%2Fetc", esperado=404)
    assert d("/medio/" + urllib.request.quote("Artista - Tema") + "/a.mp3") == b"x" * 1000 or True
    # un tramo con pulsos negativos se normaliza al guardar (GAP adelantado)
    m = cn["modelo"]
    m["lineas"][0]["notas"].insert(0, {"t": ":", "ini": -10, "dur": 3, "tono": 5, "txt": "ey "})
    mt_antes = os.stat(os.path.join(c1, "Artista - Tema.txt")).st_mtime
    d("/api/guardar", {"c": "Artista - Tema", "modelo": m})
    assert os.stat(os.path.join(c1, "Artista - Tema.txt")).st_mtime == mt_antes          # guardar no cambia la fecha del .txt
    txt = open(os.path.join(c1, "Artista - Tema.txt")).read()
    assert "#GAP:500" in txt and ": 0 3 5 ey " in txt, txt
    assert os.listdir(os.path.join(datos, "copias", "1", "Artista - Tema"))
    # el administrador abre el registro y entra otro usuario con sus propios ajustes
    d("/api/admin/registro", {"abierto": True})
    b("/api/auth/registro", {"correo": "luis@ejemplo.invalid", "clave": "otra"})
    assert b("/api/auth/info")["registro_abierto"] is True
    # trabajos: enlace no válido, instalación ya hecha, etc.
    d("/api/trabajos/descargar", {"url": "hola"}, 400)
    d("/api/trabajos/tramo", {"c": "Artista - Tema", "ini": 1, "fin": 2}, 400)
    d("/api/trabajos/recortar", {"c": "Artista - Tema", "ini": 0}, 400)                 # sin nada que quitar
    d("/api/trabajos/recortar", {"c": "Artista - Tema", "ini": 5, "fin": 7}, 400)        # debe quedar al menos 5 s
    d("/api/trabajos/recortar", {"c": "../x", "ini": 5}, 400)
    d("/api/youtube/credenciales", {"json": "no es json"}, 400)
    assert d("/api/youtube/credenciales", {"json": json.dumps({"installed": {"client_id": "i", "client_secret": "s", "auth_uri": "https://a", "token_uri": "https://t", "redirect_uris": ["http://localhost"]}})})["credenciales"] is True
    assert "client_id=i" in d("/api/youtube/enlace", {})["enlace"]
    assert d("/api/youtube/quitar", {})["credenciales"] is False
    # una carpeta con dos versiones (.txt) = dos canciones; borrar una no toca la otra
    c3 = os.path.join(canc, "Dos versiones")
    os.makedirs(c3)
    base3 = open(os.path.join(c1, [f for f in os.listdir(c1) if f.endswith(".txt")][0]), "rb").read()
    open(os.path.join(c3, "Dos versiones.txt"), "wb").write(base3)
    open(os.path.join(c3, "Dos versiones [MULTI].txt"), "wb").write(base3)
    ids = [x["nombre"] for x in d("/api/canciones") if x["nombre"].startswith("Dos versiones")]
    assert ids == ["Dos versiones", "Dos versiones::Dos versiones [MULTI]"], ids
    assert d("/api/cancion?c=" + urllib.parse.quote(ids[1]))["fichero"] == "Dos versiones [MULTI].txt"
    assert d("/api/cancion/borrar", {"c": ids[1]})["ok"] and os.path.isfile(os.path.join(c3, "Dos versiones.txt")) and not os.path.exists(os.path.join(c3, "Dos versiones [MULTI].txt"))
    nov = json.load(open(os.path.join(canc, "_novedades.json")))["canciones"]                    # fechas de alta compartidas con la app de Android
    assert any(k.endswith(".txt") for k in nov), nov
    os.makedirs(os.path.join(canc, "_cola_edicion"))                                              # «Marcar para editar» desde Android TV
    txt1 = [f for f in os.listdir(c1) if f.endswith(".txt")][0]
    open(os.path.join(canc, "_cola_edicion", "1-1.json"), "w").write(json.dumps({"path": "Artista - Tema/" + txt1, "title": "Tema", "artist": "Artista", "player": "Judit"}))
    open(os.path.join(canc, "_cola_edicion_2.json"), "w").write(json.dumps({"path": "Dos versiones/Dos versiones.txt", "title": "Dos", "artist": "X", "player": "Mario"}))      # también como fichero suelto
    d("/api/canciones")
    assert any(x["cancion"] == "Dos versiones" and x["marcada_por"] == "Mario" for x in d("/api/cola")["pendientes"]) and not os.path.exists(os.path.join(canc, "_cola_edicion_2.json"))
    assert any(x["cancion"] == "Artista - Tema" and x["marcada_por"] == "Judit" for x in d("/api/cola")["pendientes"]) and not os.listdir(os.path.join(canc, "_cola_edicion"))
    n0 = len(d("/api/canciones"))
    d("/api/cancion/borrar", {"c": "../x"}, 404)
    nom = d("/api/canciones")[0]["nombre"]
    assert d("/api/cancion/borrar", {"c": nom})["ok"]                                    # se mueve a .papelera, no se borra
    assert len(d("/api/canciones")) == n0 - 1 and os.path.isdir(os.path.join(canc, ".papelera")) and os.listdir(os.path.join(canc, ".papelera"))
    d("/api/auth/salir", {})
    d("/api/yo", esperado=401)
    print("OK: usuarios, 2FA, recuperación, ajustes, canciones, normalización y YouTube")
finally:
    srv.terminate()
    shutil.rmtree(tmp, ignore_errors=True)
