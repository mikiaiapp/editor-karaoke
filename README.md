# 🎤 UltraStar Editor Karaoke

**UltraStar Editor Karaoke** es una aplicación web para **crear, revisar y corregir canciones de karaoke en formato UltraStar** (un `.txt` con la letra y las notas, más el vídeo y el audio). Descarga vídeos de YouTube, los convierte en canciones y te deja repasarlas en el navegador, con el vídeo y la letra moviéndose a la vez.

Pensada para uso doméstico: un servidor pequeño (un NAS, un mini-PC, una Raspberry Pi potente…) al que entras desde cualquier dispositivo de tu red.

## ✨ Qué puedes hacer
| | |
|---|---|
| 🎤 **Karaoke en el navegador** | Elige una canción, asigna un jugador a cada micrófono (dos si es un dúo) y canta: letra sílaba a sílaba, barras de tono, puntos como en la app de Android (9000 por notas, con las doradas dobles, y 1000 por frases) y pantalla final con récord y confeti. Funciona en PC (con dos micros USB, uno por canal) y en iPhone/iPad (un micro por dispositivo). **Necesita HTTPS** para usar el micrófono. |
| 📝 **Cola de edición** | Desde la pantalla final del karaoke se puede marcar una canción «A editar»; el editor guarda la cola, avisa con una campana y un aviso (y, si lo permites, con una notificación del navegador) y la marca como hecha cuando se arregla. |
| 🎵 **Biblioteca** | Selector de canciones con cuadrícula de carátulas: búsqueda por artista, título, género, idioma o año; orden por artista o título; vista de artistas; abecedario; novedades (último día, semana o mes); listas (favoritas ★, Navidad, infantiles, décadas) y estadísticas. |
| ✏️ **Corregir la letra** | Edita cada frase como texto normal mientras suena el vídeo; la app reparte las sílabas sobre las notas. |
| 👥 **Dúos** | Marca qué voz canta cada frase (a mano, por selección o en vivo con las teclas 1 · 2 · 3) y pon el nombre de cada cantante. |
| 🗺️ **Mapa de la canción** | Una barra con todas las frases por colores; arrastra la barra blanca (con el ratón o el dedo) para moverte por el vídeo; los huecos sin letra salen marcados en rojo. |
| 🗑 **Quitar frases** | Borra frases sueltas (o varias seleccionadas): en ese tramo no se pedirá cantar letra aunque se oigan coros. Se puede deshacer hasta guardar, y al guardar queda copia del `.txt` anterior. |
| ✂️ **Recortar** | Quita el principio o el final de una canción (presentaciones, aplausos…) en el vídeo, el audio y la letra a la vez, a partir de donde dejes la barra blanca del mapa. Guarda antes una copia de los originales. |
| 🔍 **Reconocer de nuevo un tramo** | Marca un tramo (o toca un hueco rojo) y la app vuelve a transcribirlo con más cuidado. Te enseña la letra propuesta y solo la sustituye si la aceptas; se puede deshacer. |
| ⬇️ **Descargas de YouTube** | Pega el enlace de un vídeo o de una lista: se guarda en 1080p (o mp3) como `Artista_Título`. |
| ⚙️ **Conversión automática** | Opcional: convierte cada vídeo descargado en una canción UltraStar completa (separa la voz, reconoce la letra y saca el tono de cada sílaba). |
| 📋 **Limpiar tu lista de YouTube** | Opcional: al descargar una lista tuya, quita de ella cada vídeo ya bajado. |
| 📱 **iPhone y móvil** | Diseño adaptable, icono en la pantalla de inicio (se puede «Añadir a pantalla de inicio»), zoom con la pinza y deslizar hacia abajo para actualizar. |
| 👤 **Usuarios** | Cada persona tiene su cuenta, sus carpetas y sus credenciales. |

## 🚀 Instalar con Docker
Necesitas Docker y `docker compose`.

1. Descarga el proyecto: `git clone https://github.com/mikiaiapp/editor-karaoke && cd editor-karaoke`
2. Crea un fichero `.env` junto a `docker-compose.yml` con lo mínimo:
   ```
   JWT_SECRET=pon-aqui-una-cadena-larga-y-aleatoria
   BIBLIOTECA_PATH=/ruta/de/tu/carpeta/de/musica
   ```
   `BIBLIOTECA_PATH` es **la única carpeta** que la app podrá ver: la que contiene (o contendrá) tus canciones y tus descargas. Las subcarpetas concretas las eliges después dentro de la app.
3. Arranca: `docker compose up -d --build`
4. Abre `http://<tu-servidor>:8097`, crea tu cuenta (la primera es la administradora) y sigue los pasos de abajo.

### Primer arranque
1. **Verifica tu correo** (o, si no has configurado correo, busca el enlace en `docker logs editor-karaoke`).
2. Ve a **⚙️ Ajustes → Carpetas** y pulsa **📂 Elegir** junto a «Canciones» y «Descargas». Se abre un explorador con las carpetas de tu biblioteca; puedes crear carpetas nuevas desde ahí.
3. ¡Listo! Tus canciones aparecen en **🎵 Canciones**.

### Variables (todas opcionales salvo las dos primeras)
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

## ▶️ Quitar de tu lista de YouTube lo ya descargado (opcional)
Necesita una credencial propia y gratuita de Google; la guía paso a paso está en **Ajustes → YouTube**:
1. En Google Cloud crea un proyecto y activa «YouTube Data API v3».
2. Pantalla de consentimiento «Externo»: añade tu cuenta como usuario de prueba y pulsa «Publicar aplicación» (así el permiso no caduca).
3. Crea un «ID de cliente de OAuth» de tipo «Aplicación de escritorio» y descarga el JSON.
4. En la app: carga el JSON, pulsa «Obtener enlace», acepta el permiso y pega la dirección final en la que acaba el navegador.

El JSON y el permiso se guardan solo en tu servidor, en una carpeta privada de tu usuario. La cuota gratuita permite unos 200 borrados al día. El vídeo no se borra de YouTube, solo sale de tu lista.

## 🧪 Sin Docker
Necesitas Python 3.11+ y `ffmpeg`: `pip install -r requirements.txt` y después
`JWT_SECRET=… BIBLIOTECA_DIR=/ruta/a/tu/musica DATA_DIR=./datos python3 server.py`.

## ✅ Pruebas
- `python3 tests/test_ultrastar.py`: lectura y escritura del formato y reparto de sílabas.
- `node tests/prueba_passkeys.mjs` (con la app en marcha y un usuario verificado sin doble factor; variables en su cabecera, modo `AUTH_MODE=jsoncookie`): 23 comprobaciones de las claves de acceso con un autenticador simulado.
- `node tests/prueba_karaoke.mjs`: detección de tono (YIN) y puntuación del modo karaoke sin navegador.
- `python3 tests/test_app.py`: usuarios, doble factor, recuperación, ajustes, explorador de carpetas, canciones y guardado contra un servidor temporal (no envía correos).

## 🗺️ En el horizonte
- Recortar la presentación y la despedida del vídeo.
- Línea de tiempo con onda de audio para ajustar los tiempos arrastrando.

## Vídeos compatibles con el navegador

Los vídeos antiguos (AVI/mpeg4, FLV…) no se pueden ver en el navegador. La app los detecta y, si en Ajustes está activado «Usar el PC para el trabajo pesado», los convierte en el PC (con GPU si la hay) a un fichero `<nombre>.web.mp4` junto al original, que no se toca. Si no hay PC, los convierte el propio servidor. Los vídeos que descarga la app salen ya en MP4 H.264 + AAC. En Ajustes, «Prepararlos todos en el PC» convierte toda la biblioteca de una vez. Para activarlo hay que volver a ejecutar `Instalar_automatico.bat` en el PC.
