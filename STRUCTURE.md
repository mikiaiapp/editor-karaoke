# 📁 Estructura del proyecto

> Al día con el 1/1/2027. Cómo funciona: [`docs/FUNCIONAMIENTO.md`](docs/FUNCIONAMIENTO.md).

```
editor-karaoke/                    # UltraStar Miki (web + app de Android TV)
├── server.py                      # servidor HTTP y rutas (biblioteca estándar)
├── db.py · auth.py · passkeys.py  # SQLite, cuentas, 2FA y claves de acceso
├── trabajos.py                    # cola de trabajos (descargas, conversión, tramos, voces, recortes)
├── youtube.py · herramientas.py   # API de YouTube por usuario · entorno de procesado
├── ultrastar.py · ortografia.py   # formato UltraStar · revisión ortográfica (Hunspell)
├── static/                        # interfaz: app.js (biblioteca y editor), karaoke.js, fiesta.js, linea.js, index.html…
├── procesado/                     # IA: extraer, letra, tramo, voces, afinar, videos
│   └── pc/                        # programa ayudante para un PC con tarjeta gráfica (.bat, vigilante)
├── android/                       # app «Karaoke Miki» para Android TV (Kotlin; copia del código)
├── tests/                         # pruebas de Python y de JavaScript
├── Dockerfile · docker-compose.yml · requirements.txt · LICENSE
├── README.md
├── Manual_Usuario_UltraStar_Miki.md · Manual_Usuario.html
├── CHANGELOG.md · AGENTS.md
└── docs/
    ├── FUNCIONAMIENTO.md          # referencia completa
    ├── DESARROLLO.md              # cómo probar, publicar y mantener
    ├── guia-de-uso.md · instalacion.md · android-tv.md · pc-con-gpu.md
    ├── preguntas-frecuentes.md · referencia-tecnica.md
    └── img/
```
