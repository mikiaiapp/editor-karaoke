# Editor Karaoke

Aplicación web para **crear y corregir canciones en formato UltraStar** (`.txt` + vídeo + audio): descarga vídeos de YouTube, los convierte en canciones (voz separada, letra reconocida con Whisper, tono de cada sílaba) y las edita en el navegador con el vídeo y la letra en tiempo real. Con usuarios (cada uno con sus carpetas y credenciales), pensada para uso doméstico en red local o VPN.

## Qué hace
- **Editor**: lista de canciones; vídeo con la letra resaltada; corregir el texto de cada frase (la herramienta reparte las sílabas sobre las notas); en los **dúos**, marcar cada frase como voz 1, voz 2 o ambos (a mano, por selección o en vivo con las teclas 1/2/3) y poner el nombre de cada cantante; guardar (Ctrl+S) con copia previa del `.txt`; deshacer (Ctrl+Z).
- **Reconocer de nuevo un tramo**: marca un inicio y un fin y la app vuelve a transcribir ese tramo «más a fondo» (separa la voz, haz de 10, sin filtro de silencio, con las frases vecinas como pista, y revisa las ventanas con voz donde no salió nada). Te enseña la letra propuesta y solo la sustituye si pulsas «Aplicar» (reversible).
- **Descargas de YouTube**: pega el enlace de un vídeo o de una lista; baja en mp4 1080p (o mp3) con el nombre `Artista_Título`. Opcionalmente **quita de tu lista de YouTube** cada vídeo bajado y, si lo activas, **lo convierte en canción UltraStar**.
- **Ajustes** (con explicación de cada opción): carpeta de descargas, carpeta de canciones, procesado (idioma, modelo, instalación de herramientas), credenciales de YouTube, contraseña y verificación en dos pasos, y —para el administrador— apertura del registro.
- **Usuarios** (estándar de ContaMiki): correo + contraseña (bcrypt), verificación por correo, sesión de 30 días, doble factor TOTP y recuperación de contraseña. El primer usuario es el administrador; el registro se cierra después (el administrador puede abrirlo).

## Instalar (Docker)
```
docker compose up -d --build
```
Variables (en un `.env` o en el stack):
| Variable | Qué es |
|---|---|
| `JWT_SECRET` | **Obligatoria.** Cadena larga y aleatoria (firma las sesiones). Sin ella la app no arranca. |
| `KARAOKE_PATH` | **Obligatoria.** Carpeta de tu equipo con las canciones (dentro del contenedor es `/karaoke`). |
| `DESCARGAS_PATH` | Carpeta de los vídeos descargados (dentro: `/descargas`). |
| `DATA_PATH` | Base de datos, copias de seguridad, herramientas de procesado y modelos (dentro: `/data`). |
| `APP_URL` | Dirección con la que abres la app (la usan los enlaces de los correos). |
| `PORT` | Puerto (8097 por defecto). |
| `REGISTRO_ABIERTO` | `true` deja registrarse a cualquiera tras el primer usuario (por defecto, cerrado). |
| `CENTRAL_EMAIL_URL`, `CENTRAL_EMAIL_KEY` | Servicio de correo central (opcional; tiene prioridad). |
| `SMTP_HOST`, `SMTP_PORT` (587), `SMTP_SECURE`, `SMTP_USER`, `SMTP_PASS`, `SMTP_FROM` | Correo SMTP directo. Sin correo configurado, el enlace de verificación sale en el registro del contenedor (`docker logs editor-karaoke`). |

Abre `http://<equipo>:8097`, crea la cuenta (la primera es administradora), verifica el correo y revisa **Ajustes**.

**Seguridad:** pensada para tu red local o VPN. Si la expones a internet, ponla detrás de HTTPS (proxy inverso), define `APP_URL` con `https://` y mantén cerrado el registro.

## Procesado de canciones (opcional, pesado)
Convertir un vídeo en canción y «Reconocer de nuevo un tramo» usan Whisper y Demucs. Para que la imagen sea ligera, **la app los instala por ti** en `DATA_PATH` la primera vez (Ajustes → Procesado → «Instalar herramientas»: PyTorch para procesador, Whisper, Demucs, SpeechBrain y los modelos, unos 6–8 GB y 20–60 min). Sin tarjeta gráfica NVIDIA una canción completa puede tardar horas; un tramo corto, minutos. Si ya tienes un entorno con las herramientas, apunta a su Python con la variable `PROCESADO_PYTHON` y no se instala nada. El procesado en un equipo más potente (con GPU) se puede hacer con `procesado/extraer.py` fuera de la app.

## YouTube: quitar de la lista lo descargado (opcional)
Necesita una credencial OAuth propia y gratuita de Google (la guía paso a paso está en Ajustes → YouTube): proyecto en Google Cloud, «YouTube Data API v3», pantalla de consentimiento «Externo» publicada, credencial «Aplicación de escritorio». Cada usuario carga su JSON y autoriza una vez. El JSON y el permiso se guardan en `DATA_PATH/usuarios/<id>/youtube` (permisos 600). Cuota gratuita: unos 200 borrados al día.

## Sin Docker
`pip install -r requirements.txt` y `JWT_SECRET=… DATA_DIR=./datos python3 server.py` (necesita `ffmpeg` en el PATH).

## Pruebas
- `python3 tests/test_ultrastar.py` — lectura/escritura UltraStar (con `KARAOKE_DIR` apuntando a canciones reales comprueba que leer y volver a escribir deja el fichero idéntico) y reparto de sílabas.
- `python3 tests/test_app.py` — usuarios, doble factor, recuperación, ajustes, canciones, guardado y YouTube contra un servidor temporal (no envía correos).

## Pendiente
- Recortar la presentación y la despedida del vídeo (con ffmpeg) y quitar la letra que caiga fuera.
- Línea de tiempo con onda de audio para arrastrar los tiempos de cada frase.
- Claves de acceso (passkeys / Face ID / huella).
