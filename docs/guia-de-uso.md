# 🎤 Guía de uso

Una vuelta completa por la aplicación web. Arriba a la izquierda está el logo **UltraStar Miki** (te lleva al **Inicio**) y un menú desplegable con las cuatro zonas: **🏠 Inicio · 🎤 Karaoke · ⬇️ Descargas · ✏️ Editor**.

```mermaid
flowchart LR
    I[🏠 Inicio] --> K[🎤 Karaoke]
    I --> D[⬇️ Descargas]
    I --> E[✏️ Editor]
    K --> F[🎉 Fiesta]
    K --> P[🏆 Puntos]
```

---

## 🎤 Karaoke

### Elegir canción
- Verás una **cuadrícula de carátulas** (igual que en la app de la tele). Arriba, el buscador: escribe un **artista, título, género, idioma o año**.
- Botones: **Orden** (por artista o título, sin distinguir mayúsculas ni acentos), **👤 Artistas** (agrupa por cantante), **Novedades** (último día, semana o mes), **Simples y dúos** (filtra por tipo), **📋 Listas** (favoritas, más cantadas, sin probar, Navidad, infantiles, años 80/90…), **🎲 Al azar**, **🎉 Fiesta** y **🔄** (buscar canciones nuevas).
- La **fila de letras** (A–Z) salta directamente a un artista.
- Marca tus canciones preferidas con la **★** de la carátula.
- **Clic derecho** (o **pulsación larga** en el móvil) sobre una carátula: **✏️ Editar** la canción o **🗑️ Borrar**. Borrar **no la elimina de verdad**: la mueve a una carpeta `.papelera` dentro de tu biblioteca, por si te arrepientes.

### Antes de cantar (pantalla previa)
- **Jugador del micro 1** (y del **micro 2** si la canción es un dúo). Pulsa **➕ Nuevo** para apuntar a alguien. Cada persona guarda sus propias puntuaciones.
- **Voces del dúo**: con **un micro** puedes cantar **las dos voces**, solo la 1 o solo la 2; con **dos micros**, cada uno una voz (o intercambiadas) o **los dos las dos voces**.
- **Canción completa o versión corta** (~2 minutos, corta en la pausa más larga).
- **Voz original** o **solo música** (si la canción tiene pista instrumental: cantas tú sobre la música).
- **Letra**: completa, **con huecos** (se oculta una sílaba de cada dos) u **oculta** (aparece al pasar; ideal para retos).
- **Cantantes** (canciones de un solo cantante): «Dos cantantes: frases alternas» reparte las frases de dos en dos entre los dos micros.
- **Color**: cada cantante puede tener su color (se recuerda por nombre).
- **Sensibilidad del micro** (×1 a ×8), en Opciones.
- **Dificultad**: fácil, normal o difícil (cuánta precisión pide el tono).
- **Retardo del micrófono**: si tus puntos salen «tarde», ajústalo (150 ms suele ir bien).
- Pulsa **🎤 Activar el micrófono** (el navegador pedirá permiso la primera vez) y después **▶ ¡A cantar!**. Recuerda: hace falta **HTTPS** o `localhost` (ver [instalación](instalacion.md#6️⃣-el-micrófono-necesita-https-importante)).

### Mientras cantas
- Arriba a la izquierda, el **tiempo que queda**. En cada panel de jugador: su **nombre y puntos**, un **medidor de frases**, la **onda de su micro** y las **notas de la frase** como barras.
- Lo que cantas se pinta sobre las notas: **con tu color si aciertas, en rojo si fallas**. Las **notas doradas** valen doble y brillan.
- La **letra** se ilumina **sílaba a sílaba** (amarillo la que suena, tu color la ya cantada). Debajo, la frase siguiente en gris.
- Al acabar cada frase aparece un comentario («¡Perfecto!», «¡Muy bien!»…) y, con tres seguidas buenas, una **racha 🔥**.
- En las pausas largas, una **cuenta atrás**; el botón **⏭ Saltar** (o la flecha →) se salta introducciones e instrumentales.
- **Pausa**: botón de pausa arriba a la derecha (o **Espacio**/**Esc**). El menú deja **reiniciar**, cambiar **voz original ↔ solo música**, el **volumen** y el **desfase de la letra**.
- **Si la letra va antes o después que la voz**: usa **↑** (la letra sale antes) o **↓** (sale después). Se recuerda **por canción**.

### Puntos
Máximo **10 000**: hasta 9 000 por las **notas** (las doradas cuentan doble) y hasta 1 000 por **frases** cantadas al 90 % o más. Al terminar ves el desglose, el ganador (en dúos), si has batido el **récord** de la canción y confeti 🎊.

Desde la pantalla final puedes **✏️ marcar la canción «A editar»** si notaste errores (queda en una cola para el editor).

### 🏆 Puntos (clasificación)
Botón **🏆 Puntos** (solo en Karaoke): por **hoy, esta semana, este mes, este año o siempre**, con las actuaciones de cada persona, su media y su mejor canción. Suma lo cantado en la web **y** en la app de Android TV.

### 🎉 Fiesta
1. Pulsa **🎉 Fiesta** y marca **quién juega** (mínimo dos; puedes añadir nombres nuevos).
2. Elige si las canciones van en **versión corta**, con **voces propias** (sin cantante) y el modo de **letra**.
3. **▶ Empezar**: la app sortea el orden y propone una canción al azar para cada turno. Puedes **🎲 cambiar de canción** o **⏭ saltar el turno**.
4. Tras cada canción se suman los puntos a la **clasificación de la noche**. **🏁 Terminar** muestra al ganador.

---

## ⬇️ Descargas (YouTube)

1. Entra en **⬇️ Descargas**, pega el **enlace de un vídeo o de una lista** y elige **vídeo (MP4 1080p)** o **solo audio (MP3)**.
2. Se guarda en tu carpeta de descargas (`Nuevas`) con el nombre `Artista_Título`. Las listas se numeran `07/122` para que veas cuánto falta.
3. Abajo ves la **cola de trabajos** con su progreso. Puedes cancelar.

> ⚠️ Si copias un enlace de la barra del navegador viendo un vídeo **dentro de una lista**, trae `&list=…` y bajará **toda la lista**. Para una sola canción usa el botón *Compartir* de YouTube.

Los vídeos se guardan en **MP4 con H.264 + AAC**, el formato que **reproducen todos los navegadores**.

### ▶️ Quitar de tu lista lo que ya has bajado (opcional)
Si descargas una **lista tuya** de YouTube, la app puede **sacar cada vídeo de la lista** cuando lo baja (el vídeo no se borra de YouTube). Necesita una credencial gratuita de Google; en **Ajustes → YouTube** hay una guía paso a paso:
1. En [Google Cloud](https://console.cloud.google.com) crea un proyecto y activa **«YouTube Data API v3»**.
2. *Pantalla de consentimiento*: tipo **Externo**, añade tu cuenta como usuario de prueba y pulsa **Publicar aplicación** (así el permiso no caduca).
3. *Credenciales → Crear → ID de cliente de OAuth → Aplicación de escritorio* y **descarga el JSON**.
4. En la app: carga el JSON, pulsa **Obtener enlace**, acepta el permiso y **pega la dirección final** a la que te lleva el navegador (aunque la página no cargue).

---

## 🔄 Convertir un vídeo en canción UltraStar

Un vídeo musical no es todavía una canción de karaoke: le falta la **letra con tiempos** y las **notas**. La aplicación lo hace sola:

1. **Separa la voz** del instrumental (Demucs).
2. **Reconoce la letra** y cuándo se canta cada palabra (Whisper).
3. **Saca el tono** de cada sílaba.
4. Crea la carpeta de la canción (`.txt`, audio, vídeo, carátula).

Se activa en **⚙️ Ajustes → Procesado** («Convertir en canciones UltraStar los vídeos que descargue»). La **primera vez instala sus herramientas** (varios GB, 20–60 minutos). Es un **borrador**: conviene repasarlo en el editor. En canciones de **dúo** propone también quién canta cada frase.

⏱️ **Tiempos**: con tarjeta gráfica NVIDIA, unos minutos; **sin ella, horas** por canción. Lo ideal es usar un PC con GPU como ayudante: [pc-con-gpu.md](pc-con-gpu.md).

🎞️ **Vídeos antiguos** (AVI, FLV…): los navegadores no los reproducen. La app los convierte a un `.web.mp4` junto al original (no lo toca), en el PC ayudante si lo tienes. En **Ajustes → Vídeos para el navegador** hay un botón para **prepararlos todos de una vez**.

---

## ✏️ Editor

Desde **✏️ Editor** (o con clic derecho → *Editar* en una carátula) se abre la canción con el vídeo y la letra en tiempo real.

| Quiero… | Cómo |
|---|---|
| **Corregir el texto** de una frase | Escríbelo como un texto normal; la app **reparte las sílabas** sobre las notas. |
| **Repartir las voces de un dúo** | Marca quién canta cada frase: a mano, seleccionando varias, o **en vivo con las teclas 1 · 2 · 3** mientras suena. Pon el nombre de cada cantante. |
| **Moverme por la canción** | El **mapa** de colores: arrastra la barra blanca con el ratón o el dedo. Los **huecos rojos** son tramos sin letra. |
| **Quitar frases** | 🗑 en cada frase o selecciona varias → *Quitar frases*. En ese tramo ya no se pedirá cantar. |
| **Recortar intro o final** | Deja la barra donde quieras y pulsa *Quitar el principio hasta aquí* / *Quitar el final desde aquí*: se recorta vídeo, audio, instrumental y letra a la vez. Modo **rápido** (en segundos) o **exacto**. |
| **Reconocer de nuevo un tramo** | Marca inicio y fin (o toca un hueco rojo): la IA lo vuelve a transcribir, te enseña la propuesta y **solo la aplica si la aceptas**. Calidad rápida, equilibrada o a fondo. |
| **Deshacer** | **Ctrl+Z** hasta que guardes. Al guardar se conserva **copia del `.txt` anterior**. |
| **Ver lo pendiente** | La **campana 🔔** muestra las canciones marcadas «A editar» desde el karaoke. |

---

## ⚙️ Ajustes

- **Carpetas**: canciones y descargas, con explorador.
- **Procesado**: instalar/activar la conversión con IA, usar el PC ayudante, calidad.
- **Vídeos para el navegador**: preparar los antiguos.
- **YouTube**: credencial para limpiar tus listas.
- **Mi cuenta**: contraseña, **Face ID / huella (claves de acceso)** y **verificación en dos pasos**.
- **Administración** (solo la primera cuenta): abrir o cerrar el registro y ver usuarios.

## 👥 Varias personas

Cada persona crea **su cuenta** y tiene **sus carpetas y credenciales**. El administrador decide si el registro está abierto. Las **puntuaciones** se asocian al **nombre del jugador** que eliges al cantar, no a la cuenta, así toda la familia puede cantar desde una sola cuenta.

## 📱 En el móvil

Abre la dirección en el navegador y usa **Compartir → Añadir a pantalla de inicio**: se comporta como una app. Pellizca para hacer zoom y **desliza hacia abajo** para actualizar.
