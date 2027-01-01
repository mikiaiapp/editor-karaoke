# UltraStar Miki — Guía de desarrollo y mantenimiento

> Qué hace: [`FUNCIONAMIENTO.md`](FUNCIONAMIENTO.md). Uso: [`../Manual_Usuario_UltraStar_Miki.md`](../Manual_Usuario_UltraStar_Miki.md). Referencia técnica original: [`referencia-tecnica.md`](referencia-tecnica.md).

## Ejecutar en local
    pip install -r requirements.txt            # y tener ffmpeg instalado
    JWT_SECRET=una-cadena-larga BIBLIOTECA_DIR=/ruta/a/tu/musica DATA_DIR=./datos python3 server.py    # http://localhost:8097

Con Docker: `docker compose up -d --build` con `JWT_SECRET` y `BIBLIOTECA_PATH` (y opcionalmente `DATA_PATH`). El micrófono del navegador exige HTTPS o `localhost`.

## Pruebas
| Prueba | Qué comprueba |
|---|---|
| `python3 tests/test_ultrastar.py` | Lectura y escritura del formato UltraStar y reparto de sílabas |
| `python3 tests/test_letra.py` | Limpieza y análisis de letras |
| `python3 tests/test_app.py` | Usuarios, 2FA, recuperación, ajustes, explorador de carpetas, canciones y guardado contra un servidor temporal (no envía correos) |
| `node tests/prueba_karaoke.mjs` | Detección de tono (YIN) y puntuación del karaoke, sin navegador |
| `node tests/prueba_editor.cjs` | Prueba de humo del editor (jsdom): que la web carga y el editor arranca |
| `node tests/prueba_passkeys.mjs` | 23 comprobaciones de las claves de acceso con un autenticador simulado (con la app en marcha y un usuario verificado; variables en su cabecera) |
| Android: `cd android && gradle testDebugUnitTest` | Puntuación y formato UltraStar de la app de la tele |

Tras un cambio: `python -m py_compile *.py procesado/*.py` y las pruebas que correspondan. Si tocas `app.js`, ejecuta `prueba_editor.cjs` (un paréntesis de más impidió cargar la web una vez).

## Reglas del código
- **Solo biblioteca estándar en el servidor** (más las dependencias listadas). Sin *build* de frontend.
- **Borrar nunca es definitivo:** mover a `.papelera/`. Borrar una versión de una canción no toca las demás.
- **No modificar el original:** las copias compatibles (`.web.mp4`) se guardan junto al original; el `.txt` UltraStar del usuario solo cambia al guardar desde el editor.
- **Todo proceso largo es un trabajo** de la cola (`trabajos.py`), con progreso, cancelación y aislamiento por usuario.
- **Formato compartido con Android:** cualquier cambio en `_puntuaciones.jsonl`, `_novedades.json` o `_cola_edicion/` debe actualizar también la app de Android.
- Secretos solo en variables de entorno; las credenciales de YouTube de cada usuario se guardan por usuario.
- No exponer la app a internet sin HTTPS y registro cerrado.

## Publicar la app de Android TV
Compilar con JDK 17, SDK de Android 34 y Gradle 8.9 (`gradle testDebugUnitTest assembleDebug`). Para que la tele ofrezca la actualización: subir `versionCode` y `versionName` en `android/app/build.gradle.kts` y copiar el `KaraokeMiki-X.Y.apk` a la carpeta que la tele consulta. La carpeta `android/` del repositorio es una copia del código de la app.

## Despliegue
Stack de Portainer o Docker desde el repositorio; los datos (`DATA_PATH`) y la música sobreviven al redespliegue. Tras desplegar, entrar y comprobar `/api/auth/info`.

## Documentación: qué tocar con cada cambio
| Si cambia… | Actualizar |
|---|---|
| Cómo funciona, rutas o formatos | `docs/FUNCIONAMIENTO.md` |
| Lo que ve o hace el usuario | `Manual_Usuario_UltraStar_Miki.md`, `docs/guia-de-uso.md` y `Manual_Usuario.html` |
| Instalación o variables | `README.md`, `docs/instalacion.md` y `docs/referencia-tecnica.md` |
| La app de la tele | `docs/android-tv.md` |
| Cualquier versión | `CHANGELOG.md` |
| Archivos o carpetas | `STRUCTURE.md` |
