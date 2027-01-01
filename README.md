<p align="center">
  <img src="docs/img/banner.png" alt="UltraStar Miki" width="420">
</p>

<h1 align="center">🎤 UltraStar Miki</h1>
<p align="center"><b>Tu karaoke de casa, completo y gratis: canta con puntos en la tele y en el navegador, baja vídeos de YouTube, conviértelos en canciones y corrígelas.</b></p>

<p align="center">
  <img alt="Docker" src="https://img.shields.io/badge/Docker-listo-2496ED?logo=docker&logoColor=white">
  <img alt="Android TV" src="https://img.shields.io/badge/Android%20TV-app%20incluida-3DDC84?logo=android&logoColor=white">
  <img alt="Formato" src="https://img.shields.io/badge/formato-UltraStar-ffd600">
  <img alt="Idioma" src="https://img.shields.io/badge/idioma-espa%C3%B1ol-d81b60">
  <img alt="Licencia" src="https://img.shields.io/badge/licencia-MIT-green">
</p>

---

## 🌟 ¿Qué es esto?

**UltraStar Miki** convierte un ordenador pequeño de casa (un NAS, un mini‑PC o una Raspberry Pi potente) en un **karaoke completo**, parecido a SingStar o UltraStar Deluxe, pero hecho a tu medida:

| | |
|---|---|
| 🎤 **Cantar** | La letra va **sílaba a sílaba**, ves las notas, la app **escucha tu voz** con el micrófono y te da **puntos**, rachas, récords y clasificación. Uno o dos cantantes (dúos), modo fiesta con turnos… |
| ⬇️ **Descargar** | Pegas un enlace de **YouTube** (un vídeo o una lista entera) y se guarda en tu biblioteca. |
| 🔄 **Convertir** | La inteligencia artificial **saca la letra y las notas** del vídeo y crea la canción de karaoke por ti. |
| ✏️ **Editar** | Corriges la letra, repartes las voces de un dúo, recortas la intro… con el vídeo sonando. |
| 📺 **En la tele** | Una **app para Android TV** (incluida en este proyecto) para cantar en el salón con micrófonos USB. |

Todo funciona **en tu casa, con tus canciones, sin suscripciones** y sin enviar tus datos a ningún servicio.

```mermaid
flowchart LR
    A[▶️ YouTube] -->|⬇️ Descargas| B[(📁 Tu biblioteca<br/>de canciones)]
    B -->|🔄 Conversión con IA| C[🎼 Canción UltraStar<br/>letra + notas]
    C -->|✏️ Editor| C
    C --> D[🌐 Karaoke en el navegador<br/>PC · iPad · iPhone]
    C --> E[📺 Karaoke Miki<br/>Android TV]
    D <-->|puntuaciones compartidas| E
```

## 🆚 ¿Qué hace cada parte?

| Función | 🌐 Web (UltraStar Miki) | 📺 Android TV (Karaoke Miki) |
|---|:---:|:---:|
| Cantar con puntuación, dúos y modo fiesta | ✅ | ✅ |
| Biblioteca con carátulas, listas, favoritas, novedades | ✅ | ✅ |
| Puntuaciones, récords y clasificación (compartidas) | ✅ | ✅ |
| ⬇️ **Descargar de YouTube** | ✅ | ❌ |
| 🔄 **Convertir vídeos en canciones** | ✅ | ❌ |
| ✏️ **Editar y borrar canciones** | ✅ | ❌ (abre la web) |
| Micrófonos de karaoke USB en la tele | — | ✅ |

> 💡 Lo normal: **cantas en la tele** y **preparas las canciones desde el ordenador o el móvil**.

## ✨ Lo mejor

- 🎶 **Letra sílaba a sílaba**, notas doradas con destellos, onda de cada micro, comentarios por frase y rachas 🔥.
- 👆 **Manejo con el dedo**: en tablet y móvil, barra inferior con botones grandes de reproducción y ajuste fino.
- 🌊 **Línea de tiempo con la onda del audio**: arrastra cada frase (o sus bordes) para ajustar sus tiempos, con ratón o con el dedo.
- 🔤 **Revisión ortográfica de la letra** con sugerencias de un clic (español, inglés, italiano, portugués y alemán; los diccionarios se descargan la primera vez).
- 🩺 **Cola de revisión automática**: las canciones con más huecos, frases raras o dúos sin repartir salen primero, con «Siguiente a revisar».
- 🎯 **Consejo de voz y canciones aconsejadas**: dice a quién le va cada canción (un consejo por voz en un dúo) y, en Puntos, lista las canciones que van con el tono de cada jugador.
- 🎤 **Voces del dúo por el timbre**: distingue a los dos cantantes por su voz y reparte cada frase entre voz 1, voz 2 o ambos.
- 🎯 **Afinado de entradas**: tras pegar una letra, cada frase se ajusta a donde empieza y acaba de verdad la voz (canción − instrumental); también como botón para cualquier canción.
- 🏷️ **Edita título, artista, género, año, idioma y carátula** (buscada en Deezer o subida) sin salir del editor.
- ⏱️ **Letras sincronizadas (LRC)** como puntos de partida del alineado: las frases que no se oyen bien entran donde dice el LRC.
- 🔎 **Buscador de letras en internet** (LRCLIB, gratuito y sin clave): eliges el resultado y se carga en el editor.
- 📝 **Pega o sube la letra buena (.txt) y se alinea con el audio**: antes se limpia y se analiza (secciones, repeticiones, acordes, parecido con la canción) y, si los encabezados nombran a los cantantes (`[Verse 1: The Weeknd]`), reparte las voces del dúo y después marca las frases que casi no se oyen.
- 👥 **Dúos con dos micrófonos**, cada jugador con su nombre, **avatar** y color.
- 🏅 **Logros y rachas por día** (debut, 10 y 50 canciones, más de 5000 y 8000 puntos, superación, 3 y 7 días seguidos): se anuncian al terminar la canción y se ven en el panel de puntos.
- ⏱️ **Calibración automática del retardo**: sonarán 6 pitidos por los altavoces y la app mide cuánto tardan en llegar por el micrófono (Opciones de la preparación).
- 🎧 **Escucha previa del estribillo**: al detenerte con el ratón sobre una canción suena el estribillo (se desactiva en Opciones); en el móvil, botón «Oír el estribillo».
- 🎉 **Modo fiesta**: apuntas a los que juegan y la app reparte turnos y canciones al azar.
- 🏆 **Puntos y récords** por canción y por persona (hoy, semana, mes, siempre).
- 📚 Biblioteca con **carátulas**, búsqueda, artistas, listas («más cantadas», «sin probar», décadas…) y novedades.
- 🤖 **Letra automática** con IA (Whisper) y separación de voz (Demucs) para crear canciones nuevas.
- 🔐 **Cuentas con contraseña, Face ID / huella y verificación en dos pasos**.
- 📱 Funciona en **iPhone, iPad, Android y PC**; se puede añadir a la pantalla de inicio.
- 🐳 Se instala con **Docker** en unos minutos.

## 🚀 Empezar en 10 minutos

> Necesitas un equipo que esté siempre encendido (un NAS Synology/QNAP, un mini‑PC, un PC viejo…) con **Docker** instalado y una carpeta para las canciones.

1. **Descarga el proyecto** (botón verde *Code → Download ZIP* o `git clone`).
2. **Crea un fichero `.env`** junto a `docker-compose.yml`:
   ```ini
   JWT_SECRET=escribe-aqui-una-frase-larga-y-al-azar
   BIBLIOTECA_PATH=/ruta/a/tu/carpeta/de/musica
   ```
3. **Arranca**: `docker compose up -d --build`
4. **Abre** `http://IP-DE-TU-EQUIPO:8097`, crea tu cuenta (la primera es la administradora) y elige las carpetas en **Ajustes**.

👉 **Guía completa paso a paso, para todo tipo de equipos:** [docs/instalacion.md](docs/instalacion.md)

## 📖 Documentación

- 🛠️ [Funcionamiento completo (referencia)](docs/FUNCIONAMIENTO.md) · [Guía de desarrollo](docs/DESARROLLO.md) · [Manual de usuario](Manual_Usuario_UltraStar_Miki.md) ([imprimible](Manual_Usuario.html))
- 🗂️ [Estructura](STRUCTURE.md) · [Historial de cambios](CHANGELOG.md) · [AGENTS.md](AGENTS.md) (para asistentes de IA)

| Guía | Para qué |
|---|---|
| 🛠️ [Instalación paso a paso](docs/instalacion.md) | Poner en marcha el servidor (Synology, Docker en PC, Raspberry…) y el acceso seguro (HTTPS) para el micrófono. |
| 🎤 [Guía de uso](docs/guia-de-uso.md) | Cantar, modo fiesta, descargas, conversión y edición, explicado con ejemplos. |
| 📺 [App de Android TV](docs/android-tv.md) | Instalar Karaoke Miki en la tele (⬇️ [descargar la última `.apk`](https://github.com/mikiaiapp/editor-karaoke/releases/latest)), conectar los micrófonos y ajustar el retardo. |
| ⚡ [PC con tarjeta gráfica](docs/pc-con-gpu.md) | Hacer en minutos lo que un NAS tarda horas (letra automática y vídeos). |
| ❓ [Preguntas frecuentes y glosario](docs/preguntas-frecuentes.md) | Si algo no funciona, empieza aquí. |
| 🔧 [Referencia técnica](docs/referencia-tecnica.md) | Variables, seguridad, pruebas y estructura del proyecto. |

## 🗂️ Qué hay en este repositorio

```
├── server.py, auth.py, db.py …   Servidor web (Python, sin frameworks pesados)
├── static/                        La aplicación web (karaoke, editor, descargas)
├── procesado/                     Conversión con IA y programa auxiliar para PC con GPU
├── android/                       App «Karaoke Miki» para Android TV (Kotlin)
├── docs/                          Guías en español
├── Dockerfile · docker-compose.yml
└── tests/                         Pruebas automáticas
```

## 📄 Licencia

Código bajo licencia **MIT** (ver [LICENSE](LICENSE)): puedes usarlo, copiarlo y modificarlo libremente, también para compartirlo. Las herramientas que instala o usa (Whisper, Demucs, yt-dlp, ffmpeg, VLC…) tienen sus propias licencias.

## 🤝 Importante

- Las canciones, vídeos y letras que uses son **tuyos y de sus autores**: usa solo contenido que tengas derecho a usar (por ejemplo, para uso personal).
- La aplicación está pensada para **tu red de casa**. Si la abres a internet, hazlo siempre detrás de **HTTPS** (la guía lo explica).
