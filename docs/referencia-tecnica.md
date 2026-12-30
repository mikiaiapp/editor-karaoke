# 🔧 Referencia técnica

Para quien quiera personalizar la instalación o colaborar en el código.


## Variables (todas opcionales salvo las dos primeras)
| Variable | Para qué sirve |
|---|---|
| `JWT_SECRET` | **Obligatoria.** Cadena larga y aleatoria que firma las sesiones. Sin ella la app no arranca. |
| `BIBLIOTECA_PATH` | **Obligatoria.** Carpeta de tu equipo que se pone a disposición de la app. |
| `DATA_PATH` | Dónde guarda la base de datos, las copias de seguridad, las herramientas de procesado y los modelos (por defecto `./data`). |
| `APP_URL` | La dirección con la que abres la app (la usan los enlaces de los correos). |
| `PORT` | Puerto (8097 por defecto). |
| `REGISTRO_ABIERTO` | `true` deja registrarse a cualquiera después del primer usuario (por defecto, cerrado; el administrador también lo cambia en Ajustes). |
| `SMTP_HOST`, `SMTP_PORT`, `SMTP_SECURE`, `SMTP_USER`, `SMTP_PASS`, `SMTP_FROM` | Correo saliente (verificación de cuenta y recuperar contraseña). |
| `CENTRAL_EMAIL_URL`, `CENTRAL_EMAIL_KEY` | Alternativa a SMTP: un servicio propio que reciba `POST <URL>/send` con `{to, subject, text, html, key, fromName}`. |

Si no configuras correo, la app sigue funcionando y los enlaces salen en el registro del contenedor.

## 🔐 Cuentas y seguridad
- Registro con **correo y contraseña** (guardada con bcrypt) y verificación por correo.
- **Claves de acceso (Face ID / huella / PIN)**: entra sin contraseña ni código con la verificación del propio dispositivo (WebAuthn). Se activan tras entrar (la app lo ofrece) o en Ajustes → Mi cuenta → «Face ID / huella en este dispositivo», que también lista y elimina las de otros dispositivos. **Solo funcionan por HTTPS** (o `localhost`): el navegador no las permite en `http://` con una IP. El dominio sale de `APP_URL` (o de `WEBAUTHN_RP_ID` / `WEBAUTHN_ORIGIN`); si cambias de dominio, las claves dejan de valer (la contraseña y el código, no).
- **Verificación en dos pasos** opcional con cualquier app autenticadora (Google Authenticator, Authy, 1Password…), desde Ajustes → Mi cuenta.
- Recuperación de contraseña por correo; sesiones de 30 días.
- Esta aplicación **no está pensada para exponerse a internet tal cual**. Úsala en tu red local o por VPN; si la publicas, ponla detrás de HTTPS (proxy inverso), define `APP_URL` con `https://` y deja cerrado el registro.

## ⚙️ Conversión de vídeos y reconocimiento de tramos
Estas funciones usan modelos de inteligencia artificial (Whisper para la letra, Demucs para separar la voz). Para que la instalación sea ligera, **la app los instala por ti** la primera vez que lo pides (Ajustes → Procesado → «Instalar herramientas»): son unos 6–8 GB y entre 20 y 60 minutos, y el progreso se ve en **⬇️ Descargas**.

- Con una tarjeta gráfica NVIDIA va rápido; **sin ella es lento** (una canción completa puede tardar horas; un tramo corto, unos minutos).
- Puedes dejar el procesado desactivado y usar solo las descargas y el editor.
- Si ya tienes un entorno de Python con esas herramientas, apunta a él con `PROCESADO_PYTHON=/ruta/al/python` y no se instala nada.
- Para el reconocimiento de tramos, la voz se obtiene restando el instrumental (`[INSTR].mp3`) a la canción cuando existe; si no, se separa con Demucs.

## 🧪 Sin Docker
Necesitas Python 3.11+ y `ffmpeg`: `pip install -r requirements.txt` y después
`JWT_SECRET=… BIBLIOTECA_DIR=/ruta/a/tu/musica DATA_DIR=./datos python3 server.py`.

## ✅ Pruebas
- `python3 tests/test_ultrastar.py`: lectura y escritura del formato y reparto de sílabas.
- `node tests/prueba_passkeys.mjs` (con la app en marcha y un usuario verificado sin doble factor; variables en su cabecera, modo `AUTH_MODE=jsoncookie`): 23 comprobaciones de las claves de acceso con un autenticador simulado.
- `node tests/prueba_karaoke.mjs`: detección de tono (YIN) y puntuación del modo karaoke sin navegador.
- `python3 tests/test_app.py`: usuarios, doble factor, recuperación, ajustes, explorador de carpetas, canciones y guardado contra un servidor temporal (no envía correos).

## 🧱 Estructura y protocolo del PC ayudante

- **Servidor**: `server.py` (HTTP con la biblioteca estándar de Python), `db.py` (SQLite), `auth.py` y `passkeys.py` (cuentas, 2FA, WebAuthn), `trabajos.py` (cola de trabajos), `youtube.py` y `herramientas.py` (descargas e instalación de herramientas), `ultrastar.py` (lectura y escritura del formato).
- **Cliente**: JavaScript sin compilar en `static/` (`app.js` biblioteca/editor, `karaoke.js` juego, `fiesta.js`).
- **PC ayudante**: la web escribe `<descargas>/herramientas/trabajos/<id>.pedido.json`; el vigilante responde con `.recibido`, `.progreso` (`pct|fase|texto`), `.resultado.json` o `.error`, y la web puede pedir `.cancelar`. Latido en `_pc_activo` cada 20 s.
- **Puntuaciones compartidas** con la app de Android: `_puntuaciones.jsonl` en la carpeta de canciones.
- **Borrado seguro**: borrar una canción la mueve a `.papelera/`.
