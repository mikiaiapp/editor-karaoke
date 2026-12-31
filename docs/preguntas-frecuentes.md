# ❓ Preguntas frecuentes

## 🔌 Instalación y acceso

**No abre `http://IP:8097`.**
Comprueba que el contenedor está en marcha (`docker ps`), que usas la IP correcta del equipo y que el cortafuegos no bloquea el puerto 8097. Mira `docker logs editor-karaoke`.

**«JWT_SECRET» da error al arrancar.**
Falta esa variable en el `.env`. Es obligatoria: escribe una frase larga cualquiera.

**No llega el correo de verificación.**
Si no has configurado correo, el enlace está en `docker logs editor-karaoke` (busca «verify»). Para recibir correos reales, rellena las variables `SMTP_*` (ver [instalación](instalacion.md)).

**Se me ha olvidado la contraseña.**
Usa «¿Has olvidado la contraseña?» en la pantalla de acceso (necesita correo configurado o leer el enlace en el registro del contenedor).

**«Error 502» al guardar o al abrir.**
La aplicación se estaba reiniciando (por ejemplo, justo al actualizar). Espera medio minuto y repite.

## 🎤 Cantar

**El botón de micrófono no hace nada / dice que hace falta conexión segura.**
Los navegadores solo permiten el micro con **HTTPS** o `localhost`. Mira [instalación → HTTPS](instalacion.md#6️⃣-el-micrófono-necesita-https-importante). En la tele no hace falta.

**El iPhone me pregunta por el micrófono cada vez.**
En Safari: toca **«aA»** en la barra de direcciones → **Configuración del sitio web** → **Micrófono** → **Permitir**. Si abres la app desde el icono de la pantalla de inicio, iOS vuelve a preguntar en cada apertura (es una limitación de Apple); abrirla desde Safari evita el aviso.

**Mis puntos salen muy bajos aunque canto bien.**
Prueba a subir el **retardo del micrófono** en la pantalla previa (o calibrarlo en la app de la tele), baja la dificultad a *fácil* y comprueba que no hay música de fondo ni eco: el micro debe oír **solo tu voz**.

**La voz va por delante de la letra (o por detrás).**
Pulsa **↑** si la letra va tarde (sale antes) o **↓** si va adelantada. Se recuerda por canción. Si pasa en **todas**, ajusta el retardo del micrófono. Si solo pasa en una, puede que esa canción tenga mal los tiempos: márcala «A editar».

**Quiero cantar un dúo pero solo suena un micro.**
Para dos cantantes hace falta una **entrada de micrófono estéreo** (receptor USB de dos micros). Con un micro de un solo canal, deja el micro 2 en «Nadie» y canta las dos voces.

**No se ve el vídeo.**
Los navegadores solo reproducen vídeo **H.264** (MP4). Los AVI/FLV antiguos se convierten solos a `.web.mp4` (ver [guía de uso](guia-de-uso.md#🔄-convertir-un-vídeo-en-canción-ultrastar)). Puedes cantar mientras tanto sin vídeo.

## 📚 Canciones

**Mi biblioteca sale vacía.**
En **Ajustes → Carpetas** elige la carpeta de **Canciones**. Cada canción debe ser una **carpeta con un `.txt`** UltraStar dentro, directamente dentro de esa carpeta.

**¿Dónde consigo canciones?**
Puedes **crearlas tú** (descargas de YouTube + conversión con IA) o usar colecciones de canciones en formato **UltraStar** que encuentres (respeta los derechos de autor).

**Borré una canción sin querer.**
Está en la carpeta `.papelera` de tu biblioteca: mueve su carpeta de vuelta a `Karaoke`.

**¿Por qué una canción nueva no aparece en «Novedades»?**
La primera vez que la app lee tu biblioteca, todo se considera ya existente. Solo cuentan como novedad las canciones que aparecen **después**.

## ⬇️ Descargas y conversión

**La descarga de YouTube falla.**
YouTube cambia a menudo. Actualiza la aplicación (`git pull` + `docker compose up -d --build`), que lleva una versión reciente del descargador.

**La conversión con IA no avanza o tarda una eternidad.**
Sin tarjeta gráfica NVIDIA es muy lenta. Usa el [PC ayudante](pc-con-gpu.md). El progreso se ve en **Descargas**; la primera vez, además, instala varios GB.

**La letra reconocida tiene errores.**
Es normal: es un **borrador**. Corrígela en el **Editor**; para un tramo concreto usa **Reconocer de nuevo un tramo**.

## 📺 Android TV

**La app no encuentra las canciones.**
Revisa IP, usuario y contraseña en *Ajustes*, que el servicio **SMB** esté activo en el NAS y usa **«Explorar el servidor…»** para elegir la carpeta. Pulsa 🔄 Actualizar.

**No se guardan las puntuaciones compartidas.**
El usuario del NAS necesita **permiso de escritura** en la carpeta de canciones (la app guarda `_puntuaciones.jsonl`).

**«No hay navegador en este aparato» al editar.**
Editar y borrar se hacen en la web. Ábrela desde el móvil o el PC.

---

# 📖 Glosario para novatos

| Palabra | Qué significa |
|---|---|
| **UltraStar** | Formato de canciones de karaoke: un `.txt` con la letra y las notas + audio y vídeo. |
| **Docker** | Programa que instala aplicaciones «en cajas» aisladas, sin complicaciones. |
| **NAS** | Disco de red de casa (Synology, QNAP…). |
| **SMB** | La forma en que se comparten carpetas por la red (la que ves en Windows como `\\servidor\carpeta`). |
| **HTTPS** | Conexión web segura (el candado del navegador). Obligatoria para usar el micro. |
| **VPN** | Túnel seguro para conectarte a tu red de casa desde fuera. |
| **Whisper / Demucs** | Modelos de IA que reconocen la letra y separan la voz del instrumental. |
| **GPU** | Tarjeta gráfica; acelera muchísimo la IA. |
| **Dúo** | Canción con dos voces; cada una la canta un jugador. |
| **Sílaba dorada** | Nota especial que da doble puntuación. |
