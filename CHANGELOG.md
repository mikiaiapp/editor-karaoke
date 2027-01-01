# 📋 CHANGELOG

> Sin etiquetas de versión en la web; la app de Android lleva las suyas (0.56–0.68 en este historial). Reconstruido desde el repositorio el 1/1/2027 (80 cambios, del 29/12/2026 al 1/1/2027). Detalle en [`docs/FUNCIONAMIENTO.md`](docs/FUNCIONAMIENTO.md).

## 2027-01-01
### Editor
- **Línea de tiempo con la onda del audio** (arrastrar frases o sus bordes) y **manejo con el dedo** (barra táctil, botones grandes).
- **Pegar la letra buena y alinearla con el audio** (tramo o canción entera), con limpieza, análisis previo y frases de tiempo dudoso marcadas; reparto de voces del dúo por encabezados; **buscador de letras** (LRCLIB).
- **Revisión ortográfica** (Hunspell) con sugerencias de un clic y **cola de revisión automática** (huecos, frases cortas o inventadas, dúos sin voces) con «Siguiente a revisar».
- **Afinado** de las entradas de cada frase con la voz real y **reparto de las voces del dúo por el timbre**.
- Editar título, artista, género, año, idioma y carátula (Deezer o imagen propia).
### Karaoke web
- Avatar, logros y rachas por día, **calibración automática del retardo**, escucha previa del estribillo, mismos avatares y colores que Android, consejo de voz genérico y canciones aconsejadas por jugador.
### Arreglos
- Paréntesis de más en `app.js` que impedía cargar la web (y prueba de humo del editor con jsdom).

## 2026-12-31
- **Android 0.68:** resumen de la noche con foto-recuerdo, 5 canciones más difíciles, «A tu medida» y letra mala; web: dúo automático y color por cantante.
- Licencia MIT; micrófono en iPhone (sin vídeo auxiliar con Wake Lock, sensibilidad ×1 a ×8, se suelta al salir); avisos del permiso permanente.

## 2026-12-30
- **Karaoke en el navegador** (como en Android: pistas, notas, onda, puntos), jugadores e historial **compartidos con Android** (`_puntuaciones.jsonl`), Novedades con fechas compartidas (`_novedades.json`), cola de edición desde la tele (`_cola_edicion/`).
- **Android 0.56–0.66:** Novedades, editar desde la tele, borrar con confirmación (a `.papelera`), vídeo HD, filtro simples/dúos, marco de foco en el buscador.
- **PC con tarjeta gráfica** como ayudante (pedidos por la carpeta de descargas), reconocimiento de tramos con calidad rápida/equilibrada/a fondo y progreso; vídeos compatibles con la web.
- **Varias versiones por carpeta** (`[MULTI]`, dúos) como canciones separadas; recorte rápido sin recodificar.
- **Claves de acceso** (Face ID / huella), soporte de proxy inverso HTTPS, y documentación pública completa (README y guías, app de Android TV en `android/`).
- Rediseño de la cabecera y la navegación (Inicio, Karaoke, Descargas, Editor) y renombrado a «UltraStar Miki».

## 2026-12-29
- **Editor Karaoke v1:** ver el vídeo con la letra, corregir texto y marcar dúos.
- **v2:** usuarios, ajustes, descargas de YouTube, procesado y reconocimiento de tramos; selector de canciones como el de la app de karaoke; responsive para iPhone.
