# 📺 App de Android TV: «Karaoke Miki»

Es la forma más cómoda de cantar en familia: **gran pantalla, micrófonos USB y mando de la tele**. La app **no guarda canciones**: las lee por la red de casa de la misma carpeta que usa el servidor.

## 🧰 Qué necesitas
- Una **tele o caja con Android TV / Google TV** (o cualquier Android con pantalla grande).
- El **servidor ya instalado** ([instalacion.md](instalacion.md)) y la carpeta de música **compartida por red (SMB)**: en un NAS, activa *Panel de control → Carpeta compartida / Servicios de archivos → SMB*.
- 🎤 Un **receptor USB estéreo con dos micrófonos** (los «Karaoke Infinity» y similares): el micro A va por el canal izquierdo y el B por el derecho. Con un solo micro también vale.

## 📥 Instalar la app

1. **Consigue el `.apk`**: en la sección *Releases* de GitHub, o compílalo tú mismo (ver [android/README.md](../android/README.md)).
2. **Permite instalar apps de fuera de la tienda**: *Ajustes → Seguridad → Orígenes desconocidos* (en Google TV: *Ajustes → Apps → Seguridad y restricciones → Instalar apps desconocidas*, y dáselo al gestor de archivos o a *Downloader*).
3. **Pásalo a la tele** de una de estas formas:
   - Copia el `.apk` a un **pendrive USB**, conéctalo y ábrelo con un gestor de archivos.
   - Instala la app **Downloader** desde la tienda de la tele y escribe la dirección del `.apk`.
   - Desde el ordenador, con **ADB**: `adb install KaraokeMiki-X.Y.apk`.
4. Abre **Karaoke Miki**.

🔄 **Actualizaciones**: una vez instalada, si dejas un `KaraokeMiki-X.Y.apk` **más nuevo** en la carpeta de canciones, la app te ofrece instalarlo.

## ⚙️ Primera configuración (Ajustes)

| Campo | Qué poner |
|---|---|
| Dirección del NAS (IP) | La IP del servidor, p. ej. `192.168.1.2` |
| Usuario y contraseña | Un usuario del NAS con acceso a la carpeta de música (si quieres que se guarden las puntuaciones compartidas, que tenga **permiso de escritura**) |
| Carpeta compartida y subcarpeta | Pulsa **«Explorar el servidor…»** y elige con el mando (`music` y `Karaoke`) |
| Dirección web de UltraStar Miki | *(Opcional)* para **editar y borrar** desde la tele; si la dejas vacía usa `http://<IP del NAS>:8097` |

Después pulsa **🔄 Actualizar** para que lea las canciones (la primera vez tarda un poco; luego solo lee lo nuevo).

## 🎮 Manejo con el mando
- **Flechas** para moverte; **OK** para elegir; **Atrás** para volver.
- **Mantener OK** sobre una carátula: **★ favorita**, **✏️ Editar** (la manda a la cola de edición de la web, para arreglarla luego desde un PC) o **🗑️ Borrar** (pide confirmación y la mueve a la carpeta `.papelera` de la biblioteca).
- En el juego, **OK** abre el menú de pausa; **→** salta intro e instrumentales; **↑ / ↓** ajustan el desfase de la letra.
- Con un **teclado USB** puedes escribir directamente para buscar; también hay **búsqueda por voz** con el micrófono del mando.

## ✨ Qué hace

- 🎶 Letra **sílaba a sílaba**, barras de notas, **onda de cada micro**, comentarios por frase y **rachas**.
- 👥 **Uno o dos jugadores** (dúos con dos micros), con **nombre, avatar y color** propio.
- 🎉 **Modo fiesta** con turnos y canciones al azar y clasificación de la noche.
- 🏆 **Puntos, récords, logros y ranking anual**, con gráficas por cantante: evolución de las últimas partidas, las que mejor se le dan y **sus 5 canciones más difíciles**.
- 🎯 **A tu medida:** en *Listas*, «A tu medida» sugiere las canciones cuyo tono va con tu voz (se calcula con lo que ya has cantado); al elegir una canción avisa si es **aguda** o **grave** para ti.
- 🌙 **Resumen de la noche:** al terminar el modo fiesta, podio, canción más aplaudida y una **foto-recuerdo** (se guarda en la carpeta de canciones como `_fiesta_….png` para compartirla desde el PC).
- ✏️ **Letra mala:** en el menú de pausa, «Letra mala» manda la canción a la cola de edición de la web.
- 📚 Carátulas, **artistas con foto**, listas (favoritas, más cantadas, sin probar, Navidad, infantiles, décadas), **novedades**, búsqueda por voz y **escucha previa** del estribillo.
- 🎚️ **Versión corta**, **voz original o solo música**, **letra completa / con huecos / oculta**, saltar intros, volumen igualado entre canciones.
- 🔧 **Calibración automática del retardo** y prueba de micrófonos, **sensibilidad** de cada micro (×1 a ×8).
- 🎄 Temas visuales (Navidad automática en diciembre).

## 🎤 Ajustar la sincronía
Si los puntos no salen cuando cantas, ve a **Ajustes → Calibrar el retardo** y sigue las instrucciones (la app mide el retardo de tus micros). Si, en una canción concreta, la letra va adelantada o atrasada respecto a la voz, usa **↑/↓** durante el juego.

## 🔒 Seguridad
Las credenciales del NAS se guardan en el **almacenamiento privado de la app**. Usa un usuario del NAS **solo para esto**, con acceso únicamente a la carpeta de música.
