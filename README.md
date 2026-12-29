# Editor Karaoke

Editor web para corregir canciones en formato **UltraStar** (`.txt` + vídeo + audio) generadas automáticamente: ve el vídeo con la letra resaltada en tiempo real, corrige el texto que no se interpretó bien y marca quién canta cada frase en los dúos.

## Qué hace
- **Lista de canciones**: lee una carpeta con una subcarpeta por canción (cada una con su `.txt`, el vídeo, el audio y la carátula que cita el `.txt`).
- **Vista previa**: reproduce el vídeo (con salto de posición) y muestra la frase que suena con el karaoke coloreado, a 0,5×, 0,75× o 1×.
- **Corregir el texto**: edita cada frase como texto normal; la herramienta reparte las sílabas nuevas sobre las notas existentes (si coincide el número de palabras y de sílabas por palabra, se conservan los tiempos).
- **Dúos**: cada frase se marca como voz 1, voz 2 o ambos (en el fichero va en los bloques `P1` y `P2`). Se puede marcar a mano, por selección de varias frases (clic en el número, Mayús para rango) o en vivo mientras suena (teclas 1, 2, 3). Nombres de los cantantes editables (`#DUETSINGERP1/P2`).
- **Guardar**: reescribe el `.txt` (Ctrl+S) conservando la codificación y deja antes una copia en la carpeta de datos. Deshacer con Ctrl+Z.
- Las canciones con `#RELATIVE:yes` (formato antiguo) se pueden ver pero no guardar.

## Ejecutar
```
docker compose up -d --build
```
Variables:
| Variable | Qué es |
|---|---|
| `KARAOKE_PATH` | carpeta de canciones en el equipo anfitrión (obligatoria) |
| `DATA_PATH` | carpeta de copias de seguridad (por defecto `/volume1/docker/editor-karaoke/data`) |
| `PORT` | puerto (por defecto 8097) |

Abre `http://<equipo>:8097`. **No lleva usuarios ni contraseña: úsalo solo en tu red local o por VPN, no lo expongas a internet.**

Sin Docker: `KARAOKE_DIR=/ruta/canciones DATA_DIR=/tmp/copias python3 server.py` (solo Python 3, sin dependencias).

## Pruebas
`python3 tests/test_ultrastar.py` (con `KARAOKE_DIR` apuntando a canciones reales comprueba que leer y volver a escribir deja el fichero idéntico).

## Pendiente
- Recortar presentación y despedida del vídeo (con ffmpeg) y quitar la letra que caiga fuera.
- Línea de tiempo con onda de audio para arrastrar los tiempos de cada frase.
