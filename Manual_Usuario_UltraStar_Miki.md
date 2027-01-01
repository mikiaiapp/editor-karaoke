# 🎤 Manual de Usuario: UltraStar Miki

**Versión enero de 2027.** Resumen de uso; el detalle está en la [guía de uso](docs/guia-de-uso.md), la [instalación](docs/instalacion.md), la [app de Android TV](docs/android-tv.md) y las [preguntas frecuentes](docs/preguntas-frecuentes.md). Funcionamiento por dentro: [`docs/FUNCIONAMIENTO.md`](docs/FUNCIONAMIENTO.md).

---

## 1. Qué hace
UltraStar Miki es tu **karaoke de casa**: cantas con puntos en el navegador o en la tele, **bajas vídeos de YouTube**, la IA los **convierte en canciones** (letra y notas) y tú las **corriges** en un editor. Sin suscripciones.

| | Web (PC, iPad, iPhone) | Android TV |
|---|:---:|:---:|
| Cantar con puntos, dúos y modo fiesta | ✅ | ✅ |
| Biblioteca, favoritas, novedades, puntuaciones compartidas | ✅ | ✅ |
| Descargar de YouTube y convertir | ✅ | — |
| Editar canciones | ✅ | abre la web |
| Micrófonos de karaoke USB | — | ✅ |

---

## 2. Empezar
1.  Instala la app con Docker siguiendo la [guía de instalación](docs/instalacion.md) y abre `http://<tu-servidor>:8097`.
2.  **Crea tu cuenta** (la primera es la administradora), verifica el correo si lo configuraste y, si quieres, activa el **doble factor** y **Face ID / huella** en *Ajustes → Mi cuenta*.
3.  En *Ajustes* elige tus **carpetas** de canciones y de descargas.
4.  Para cantar desde el navegador con micrófono hace falta **HTTPS** (o abrirla en el propio equipo).

---

## 3. Cantar
*   Elige una canción en la **biblioteca** (orden, artistas, **novedades**, listas, favoritas, filtro *simples/dúos*) y mira la **pantalla previa** (voces, consejo, escucha del estribillo).
*   Mientras cantas ves la **letra sílaba a sílaba**, las **notas** y tu **onda**; ganas **puntos** y **rachas**. Uno o dos cantantes; en un dúo se elige quién canta cada voz.
*   **Puntos:** récords, clasificación, logros y consejos. **Fiesta:** turnos entre varios jugadores. Las puntuaciones se **comparten con la app de la tele**.

---

## 4. Preparar canciones
### Descargar
En **Descargas**, pega un enlace de YouTube (un vídeo o una lista entera). Se guarda en tu biblioteca; el número rojo indica trabajos en curso.

### Convertir en canción
Los vídeos de la carpeta **Nuevas** se convierten (letra y notas por IA). **Con tarjeta gráfica NVIDIA es rápido; sin ella, lento** (horas). Puedes usar un **PC ayudante** con GPU (ver [PC con GPU](docs/pc-con-gpu.md)).

### Editar
*   Corrige la **letra** con el vídeo sonando; pega la letra buena y **alinéala con el audio**; busca letras en internet; **revisión ortográfica**.
*   **Línea de tiempo con la onda:** arrastra cada frase o sus bordes (con ratón o dedo).
*   **Dúos:** reparte las voces por encabezados o **por el timbre**. Quita frases, recorta el principio y el final.
*   **Reconocer un tramo a fondo** (rápida, equilibrada o a fondo) para arreglar una zona mal entendida.
*   Título, artista, género, año, idioma y **carátula**.
*   La **cola de revisión** te lleva a lo que más falla (huecos, frases cortas o inventadas, dúos sin voces).

> [!TIP]
> Borrar una canción **no la elimina**: va a la carpeta `.papelera`.

---

## 5. En la tele (Android TV)
Instala **Karaoke Miki** como explica [la guía de Android TV](docs/android-tv.md), indica tu carpeta de red y canta con micrófonos USB. Desde la tele puedes **marcar una canción para editar** (aparece en la web) o borrarla con confirmación.

---

## 6. Varias personas
Cada persona tiene su cuenta, sus favoritas y sus trabajos; la biblioteca y los récords son comunes. El administrador decide si el registro está abierto.

---

## 7. En el móvil
La web se instala como app; en el móvil el karaoke se juega en **horizontal**, la pantalla se mantiene encendida y puedes actualizar deslizando hacia abajo. En iPhone, deja el permiso del micrófono como **permanente** (ver las preguntas frecuentes).

---

## 8. Solución de problemas
*   **No oye mi voz:** comprueba el permiso del micrófono y que la página usa HTTPS; ajusta la **sensibilidad** (×1 a ×8) en el iPhone.
*   **La conversión tarda muchísimo:** sin GPU es lo normal; usa el PC ayudante o desactiva el procesado.
*   **No se reproduce un vídeo:** los AVI y similares se convierten a MP4; puede tardar.
*   **La letra va desfasada:** usa la **calibración** del retardo y el afinado con la voz real.
*   Más en las [preguntas frecuentes](docs/preguntas-frecuentes.md).

---
*Manual de UltraStar Miki — enero de 2027.*
