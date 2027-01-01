# UltraStar Miki — Funcionamiento completo (referencia)

> Revisado contra el código el 1/1/2027. Uso: [`../Manual_Usuario_UltraStar_Miki.md`](../Manual_Usuario_UltraStar_Miki.md) y la [guía de uso](guia-de-uso.md). Mantenimiento: [`DESARROLLO.md`](DESARROLLO.md). Instalación paso a paso: [`instalacion.md`](instalacion.md).

## 1. Qué es
Un **karaoke doméstico completo** con dos caras que comparten biblioteca y puntuaciones:
- **Web «UltraStar Miki»** (navegador: PC, iPad, iPhone): cantar con puntos, **descargar** vídeos de YouTube, **convertirlos** en canciones UltraStar con IA, y **editar** letra, tiempos, voces y carátulas.
- **App de Android TV «Karaoke Miki»** (`android/`): cantar en la tele con micrófonos USB, leyendo la biblioteca por la red (SMB).

Las canciones están en formato **UltraStar** (`.txt` con notas y letra sílaba a sílaba + audio, vídeo y carátula). Todo funciona en casa, sin suscripciones.

## 2. Arquitectura
| Pieza | Detalle |
|---|---|
| Servidor | **Python 3.11 solo con la biblioteca estándar** (`server.py`, `http.server`), más `bcrypt`, `qrcode`, `webauthn`, `yt-dlp` y `spylls` (ortografía); puerto **8097** |
| Módulos | `server.py` (rutas), `db.py` (SQLite), `auth.py` y `passkeys.py` (cuentas), `trabajos.py` (cola de trabajos), `youtube.py` (API de YouTube por usuario), `herramientas.py` (instala el entorno de procesado), `ultrastar.py` (formato), `ortografia.py` (Hunspell) |
| Interfaz | `static/`: JavaScript sin compilar — `app.js` (biblioteca y editor), `karaoke.js` (juego y puntuación con detección de tono YIN), `fiesta.js`, `linea.js` (línea de tiempo con onda), `ptr.js`; PWA (`manifest.webmanifest`) |
| Procesado (IA) | `procesado/`: `extraer.py` (vídeo → canción), `letra.py` (limpieza y análisis de una letra), `tramo.py` (reconocer un tramo a fondo), `voces.py` (repartir las voces de un dúo por el timbre), `afinar.py` (entradas de cada frase con la voz real), `videos.py` (vídeos compatibles con el navegador). Usa Whisper (letra) y Demucs (separar voz), instalados **la primera vez que se piden** en `DATA_DIR` |
| PC ayudante | `procesado/pc/`: programa para un **PC con tarjeta gráfica NVIDIA** que hace el procesado pesado; la web y el PC hablan por ficheros en la carpeta de descargas (ver §6) |
| Android TV | `android/` (Kotlin, VLC, SMB con `smbj`); se compila con Gradle y se publica como `KaraokeMiki-X.Y.apk` |
| Contenedor | Una imagen `python:3.11-slim`; volúmenes: `DATA_PATH` → `/data` y la carpeta de música (`BIBLIOTECA_PATH`) |
| Datos | SQLite en `DATA_DIR` (usuarios, ajustes, trabajos…); las canciones y sus datos compartidos viven en la carpeta de música |

### Datos (SQLite)
`usuarios` (correo, contraseña *bcrypt*, admin, verificación, TOTP), `ajustes` (por usuario), `vistas` (para «Novedades»), `favoritas`, `global`, `trabajos` (cola), `passkeys`, `puntuaciones`, `cola_edicion` (canciones marcadas para editar desde la tele), `orto_ignoradas` y `revisadas`.

### Ficheros especiales en la carpeta de canciones
`_puntuaciones.jsonl` (jugadores e historial **compartidos con Android**), `_novedades.json` (fechas de alta, mismo criterio que Android), `_cola_edicion/` (lo que la tele marca «para editar»), `.papelera/` (**borrar mueve aquí**, no elimina), `<vídeo>.web.mp4` (copia compatible con el navegador; el original no se toca), `[INSTR]` (instrumental, para sacar la voz restando), `<audio>.gain` y `<vídeo>.zoom` (ajustes para la tele), y carpetas `[MULTI]`/dúo para **varias versiones** de una misma canción (cada una cuenta como canción distinta).

## 3. Qué hace la web
- **Karaoke:** letra sílaba a sílaba, notas doradas, onda por micro, **puntuación** (1 o 2 cantantes, dúos, **modo fiesta** por turnos), rachas, avatares, récords, logros, clasificación («Puntos») y consejos de voz; calibración automática del retardo y escucha previa del estribillo.
- **Descargas:** pegar un enlace de YouTube (vídeo o lista completa, numerada XX/YY) → la cola de trabajos lo baja en H.264. Opcional: API de YouTube por usuario para quitar de la lista lo ya descargado.
- **Convertir:** un trabajo `procesar` convierte los vídeos de la carpeta «Nuevas» en canciones UltraStar (letra y notas por IA); se puede dejar un vigilante en el PC que lo haga solo.
- **Editor:** corregir letra y tiempos con el vídeo sonando; **línea de tiempo con la onda** (arrastrar frases o sus bordes, con ratón o dedo); repartir voces de un dúo (por encabezados de la letra o **por el timbre**); quitar frases; recortar principio y final (copia sin recodificar); pegar la letra buena y **alinearla con el audio** (tramo o canción entera); **reconocer un tramo a fondo** (calidad rápida, equilibrada o a fondo); buscador de letras en internet (LRCLIB); **revisión ortográfica** con sugerencias; **cola de revisión automática** (huecos, frases cortas o inventadas, dúos sin voces); carátula (Deezer o propia), título, artista, género, año e idioma.
- **Biblioteca:** selector con orden, artistas, **novedades**, listas, favoritas, filtro simples/dúos, **borrar con papelera**.

## 4. Cómo se procesa una canción
1. **Cola de trabajos** (`trabajos.py`): un solo trabajador; tipos `descarga`, `procesar`, `tramo`, `voces`, `recorte`, `video`, `video_pc` (espera al PC ayudante en su propio hilo y no ocupa al trabajador) e `instalar` (herramientas de procesado). Cada usuario ve solo los suyos; indicador de CPU en vivo, estimación de tiempo y cancelación.
2. **Conversión:** el extractor transcribe la letra con Whisper, separa la voz con Demucs, calcula las notas y el tiempo, y escribe el `.txt` UltraStar; después `afinar.py` pega cada frase a la entrada real de la voz.
3. **Sin tarjeta gráfica** el procesado es lento (una canción completa puede tardar horas); con NVIDIA, rápido. Se puede desactivar y usar solo descargas y editor, o apuntar a un Python propio con `PROCESADO_PYTHON`.

## 5. Rutas
Salvo las de acceso, **todas exigen sesión**. Los ficheros de la biblioteca se sirven por `/medio/…` y `/convertido/…` con soporte de rangos (vídeo).

### GET
`/api/auth/info`, `/api/yo`, `/api/ajustes`, `/api/canciones`, `/api/cancion`, `/api/passkeys`, `/api/video`, `/api/video/pendientes`, `/api/revision`, `/api/letra/buscar`, `/api/caratulas/buscar`, `/api/karaoke/{consejo,aconsejadas,jugadores,historial,logros,puntos}`, `/api/cola`, `/api/explorar`, `/api/trabajos`, `/medio/…`, `/convertido/…` y `/` (la página).

### POST
- **Cuenta:** `/api/auth/…` (registro, entrada, verificación, recuperación), `/api/auth/cambiar`, `/api/2fa/{preparar,confirmar,quitar}`, `/api/passkeys/{login,register}/…`, `/api/ajustes`, `/api/admin/registro`.
- **Canciones:** `/api/guardar`, `/api/repartir`, `/api/favorita`, `/api/cancion/{caratula,borrar}`, `/api/letra/{analizar,afinar}`, `/api/ortografia[/ignorar]`, `/api/revision/marcar`, `/api/explorar/crear`, `/api/video/biblioteca`.
- **Karaoke:** `/api/karaoke/resultado`, `/api/cola/{marcar,resolver}`.
- **Trabajos:** `/api/trabajos/{descargar,tramo,voces,recortar,limpiar,cancelar}`, `/api/herramientas/instalar`.
- **YouTube:** `/api/youtube/{credenciales,enlace,canjear,quitar}`.

### DELETE
`/api/passkeys/<id>` (borrar una clave de acceso).

## 6. Protocolo del PC ayudante
La web escribe `<descargas>/herramientas/trabajos/<id>.pedido.json`; el vigilante del PC responde con `.recibido`, `.progreso` (`pct|fase|texto`), `.resultado.json` o `.error`, y la web puede pedir `.cancelar`. Hay un latido para saber si el PC está activo. Instalación del ayudante: [`pc-con-gpu.md`](pc-con-gpu.md).

## 7. App de Android TV
Código Kotlin en `android/` (`es.cantacasa`): biblioteca por SMB con índice local, juego con micrófonos USB (canal izquierdo = jugador A, derecho = B), puntuación y formato UltraStar con pruebas unitarias, vídeo con VLC, actualizaciones propias (`Updater`), historial y resumen de la noche, «A tu medida», calibración de la sincronía, **Borrar** con confirmación (a `.papelera`) y **Editar** (deja la canción en `_cola_edicion` para la web). Instalación y manejo: [`android-tv.md`](android-tv.md). Para compilar: [`../android/README.md`](../android/README.md). *La carpeta `android/` es una copia de la app; puede ir una versión por detrás de la última publicada.*

## 8. Usuarios y seguridad
- Correo + contraseña (*bcrypt*), verificación por correo, recuperación, sesión **JWT de 30 días**, **2FA opcional** (TOTP) y **claves de acceso** (Face ID / huella / PIN, WebAuthn). El primer usuario es administrador; el registro de más usuarios está cerrado salvo `REGISTRO_ABIERTO=true` o el interruptor de Ajustes.
- **No arranca sin `JWT_SECRET`.** No está pensada para exponerse a internet tal cual: red local o VPN; si se publica, detrás de HTTPS, con `APP_URL` en `https://` y el registro cerrado. Detrás de un proxy HTTPS respeta `X-Forwarded-Proto` y `X-Forwarded-Host`.
- **Borrado seguro:** borrar una canción la mueve a `.papelera/`.
- El micrófono del navegador exige **HTTPS** (o localhost).

## 9. Variables de entorno
Obligatorias: `JWT_SECRET`, `BIBLIOTECA_PATH`. Otras: `DATA_PATH`, `APP_URL`, `PORT` (8097), `REGISTRO_ABIERTO`, correo (`SMTP_*` o `CENTRAL_EMAIL_URL`/`CENTRAL_EMAIL_KEY`), `PROCESADO_PYTHON`, passkeys (`WEBAUTHN_RP_ID`, `WEBAUTHN_ORIGIN`). Detalle en [`referencia-tecnica.md`](referencia-tecnica.md).

## 10. Integración con el agente del NAS
La biblioteca y la app se gestionan desde el NAS; el agente ayuda a **compilar y publicar la app de Android** en la carpeta `/karaoke` y a mantener las canciones (p. ej. la limpieza de APK antiguas). No hay integración en tiempo real con el agente.

## 11. Limitaciones conocidas
- **Sin tarjeta gráfica el procesado con IA es lento**; la calidad de la letra y las notas automáticas necesita revisión en el editor.
- Un **único trabajador** de la cola: los trabajos se hacen de uno en uno (salvo los que esperan al PC ayudante).
- Los vídeos que el navegador no reproduce (AVI Xvid, etc.) se convierten en el PC ayudante o en el servidor; en el NAS es lento.
- La descarga de YouTube depende de `yt-dlp`, que debe mantenerse actualizado.
- El reparto de voces por timbre es una aproximación.
- La app de Android TV no descarga, convierte ni edita: abre la web para eso.

## 12. Mantenimiento de la documentación
Todo cambio se refleja en este documento, en el manual, en `CHANGELOG.md` y, si cambia la instalación, en `docs/instalacion.md` y el `README`. Las guías de `docs/` (uso, instalación, Android TV, PC con GPU, preguntas frecuentes, referencia técnica) siguen vigentes; este documento las integra.
