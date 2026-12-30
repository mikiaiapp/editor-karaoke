# 🛠️ Instalación paso a paso

Esta guía está pensada para alguien **sin experiencia**: léela de arriba abajo y copia los comandos tal cual. Tiempo aproximado: **15–30 minutos**.

## 1️⃣ Qué necesitas

| Cosa | Para qué | Ejemplos |
|---|---|---|
| 🖥️ Un equipo **siempre encendido** en casa | Es el «cerebro»: guarda las canciones y sirve la web | NAS Synology o QNAP, mini‑PC, PC viejo, Raspberry Pi 4/5 |
| 🐳 **Docker** instalado en él | Instala la aplicación sin ensuciar el equipo | Ver el punto 2 |
| 📁 Una **carpeta** para música | Aquí vivirán canciones, vídeos y descargas | `/volume1/music` en un Synology |
| 📶 Red de casa | Todos los dispositivos deben estar en la misma red | Wi‑Fi o cable |
| 🎤 *(opcional)* micrófonos | Para cantar de verdad | Micrófonos USB o los de «Karaoke» con receptor USB |
| ⚡ *(opcional)* un PC con tarjeta gráfica NVIDIA | Crear canciones nuevas con IA en minutos | Ver [pc-con-gpu.md](pc-con-gpu.md) |

> ℹ️ **Sin tarjeta gráfica** todo funciona, pero crear canciones con IA tarda **horas**. Cantar, descargar y editar van igual de rápido.

## 2️⃣ Instalar Docker

- **Synology**: *Centro de paquetes → Container Manager* (en DSM 7.2 o más nuevo; antes se llamaba «Docker»).
- **QNAP**: *App Center → Container Station*.
- **Windows o Mac**: instala [Docker Desktop](https://www.docker.com/products/docker-desktop/).
- **Linux / Raspberry Pi**: `curl -fsSL https://get.docker.com | sh` y después `sudo usermod -aG docker $USER` (cierra sesión y vuelve a entrar).

Comprueba que funciona abriendo una terminal y escribiendo `docker --version`.

## 3️⃣ Preparar la carpeta de música

Elige una carpeta que contendrá **todo** (la app solo podrá ver esta carpeta). Por ejemplo, en un NAS, la carpeta compartida `music`. Dentro, crea:

```
music/
└── Karaoke/            ← aquí van las canciones (una carpeta por canción)
    ├── Artista - Título/
    │   ├── Artista - Título.txt     (letra y notas, formato UltraStar)
    │   ├── Artista - Título.mp3     (audio)
    │   ├── Artista - Título.mp4     (vídeo)
    │   └── Artista - Título.jpg     (carátula)
    └── Nuevas/         ← aquí caen las descargas de YouTube
```

No hace falta crearlas a mano: la app te deja **crear carpetas** al elegirlas. Si ya tienes canciones UltraStar (las hay por internet), copia sus carpetas dentro de `Karaoke`.

## 4️⃣ Instalar UltraStar Miki

### Opción A · En cualquier equipo con la terminal (la más sencilla)

1. **Descarga el proyecto.** En GitHub pulsa **Code → Download ZIP** y descomprímelo (o usa `git clone https://github.com/mikiaiapp/editor-karaoke`). Entra en esa carpeta.
2. **Crea un fichero llamado `.env`** (con el punto delante) en esa carpeta, con este contenido, cambiando lo necesario:
   ```ini
   # Una frase larga y al azar: protege tus sesiones. Invéntala y no la compartas.
   JWT_SECRET=el-gato-baila-sobre-mil-teclas-azules-2026
   # La carpeta de música del punto 3 (la de fuera, «music»)
   BIBLIOTECA_PATH=/volume1/music
   ```
   En Windows pon la ruta así: `BIBLIOTECA_PATH=C:/Users/tu-nombre/Music`.
3. **Arranca** (la primera vez tarda unos minutos en construir la imagen):
   ```
   docker compose up -d --build
   ```
4. **Abre el navegador** en `http://IP-DEL-EQUIPO:8097` (por ejemplo `http://192.168.1.2:8097`).

   ¿No sabes la IP? En el NAS aparece en su panel; en Windows, `ipconfig`; en Linux, `hostname -I`.

### Opción B · Synology con Container Manager

1. En *File Station* crea la carpeta `docker/ultrastar-miki` y copia dentro el contenido del proyecto (descomprimido).
2. Crea ahí un fichero `.env` como en la opción A (`BIBLIOTECA_PATH=/volume1/music`).
3. En **Container Manager → Proyecto → Crear**: nombre `ultrastar-miki`, ruta la carpeta de arriba, origen «Usar docker-compose.yml existente». Siguiente → Siguiente → **Hecho**.
4. Abre `http://IP-DEL-NAS:8097`.

### Opción C · Portainer (para quien ya lo usa)

*Stacks → Add stack → Repository*, con la dirección del repositorio, fichero `docker-compose.yml` y, en *Environment variables*, `JWT_SECRET` y `BIBLIOTECA_PATH`. Si activas **Webhook**, cada vez que actualices el repositorio podrás redesplegar con una sola llamada.

## 5️⃣ Primer acceso

1. Pulsa **Crear cuenta**. **La primera cuenta es la del administrador**; después el registro queda cerrado (lo abres tú en *Ajustes* si quieres que se apunte más gente).
2. La app te pedirá **verificar el correo**. Si no has configurado correo (lo normal al principio), el enlace aparece en el registro del contenedor:
   ```
   docker logs editor-karaoke
   ```
   Copia el enlace «verify» que verás y ábrelo en el navegador. Después entra con tu correo y contraseña.
3. Ve a **⚙️ Ajustes → Carpetas** y pulsa **📂 Elegir** junto a *Canciones* (`Karaoke`) y *Descargas* (`Karaoke/Nuevas`).
4. Entra en **🎤 Karaoke**: ya verás tus canciones.

### 📧 ¿Quieres que lleguen correos de verdad? (opcional)

Añade al `.env` los datos de tu proveedor de correo (Gmail necesita una «contraseña de aplicación»):
```ini
SMTP_HOST=smtp.gmail.com
SMTP_PORT=587
SMTP_USER=tu-correo@gmail.com
SMTP_PASS=la-contraseña-de-aplicación
SMTP_FROM=UltraStar Miki <tu-correo@gmail.com>
```
Y vuelve a ejecutar `docker compose up -d`.

## 6️⃣ 🎤 El micrófono necesita HTTPS (¡importante!)

Por seguridad, **los navegadores solo dejan usar el micrófono en páginas «seguras»**: `https://…` o `http://localhost`. Si abres la app como `http://192.168.1.2:8097` verás todo, pero **no podrás cantar con el micro del navegador**. Tres formas de resolverlo, de la más fácil a la más completa:

1. **Cantar en el propio servidor** (si es un PC): abre `http://localhost:8097`. Sirve para probar.
2. **Proxy inverso del NAS** (Synology): *Panel de control → Portal de inicio de sesión → Avanzado → Proxy inverso → Crear*. Origen `HTTPS`, tu nombre (por ejemplo `karaoke.tudominio.com`), puerto 443; destino `HTTP`, `localhost`, puerto `8097`. Necesitas un nombre de dominio (DDNS gratuito de Synology, p. ej. `tunombre.synology.me`) y un certificado (*Seguridad → Certificado → Añadir → Let’s Encrypt*). Después pon `APP_URL=https://karaoke.tudominio.com` en el `.env`.
3. **Caddy** (cualquier equipo): una sola línea y se encarga del certificado: `caddy reverse-proxy --from karaoke.tudominio.com --to localhost:8097`.

Si no quieres abrir nada a internet, usa una **VPN** (WireGuard, Tailscale) y accede por ella.

> 📺 **Para cantar en la tele no hace falta nada de esto**: la app de Android TV usa los micrófonos directamente. Ver [android-tv.md](android-tv.md).

## 7️⃣ Actualizar a una versión nueva

```
git pull            # o descarga el ZIP nuevo y copia encima
docker compose up -d --build
```
Tus canciones, cuentas y puntuaciones **no se tocan** (viven en tu carpeta de música y en `./data`).

## 8️⃣ Copias de seguridad

- **Canciones**: están en tu carpeta de música; inclúyela en tus copias.
- **Cuentas, puntuaciones y ajustes**: carpeta `./data` (o la que pongas en `DATA_PATH`).
- Cada vez que guardas una canción, la app conserva **una copia del `.txt` anterior**; al borrar una canción, va a la carpeta `.papelera` (no se pierde).

## 🧰 Si algo falla

Mira [preguntas-frecuentes.md](preguntas-frecuentes.md). Los mensajes de la aplicación están en `docker logs editor-karaoke`.
