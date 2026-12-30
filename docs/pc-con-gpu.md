# ⚡ PC con tarjeta gráfica: el ayudante

Crear una canción con IA (separar la voz, reconocer la letra) es un trabajo **muy pesado**. En un NAS o una Raspberry puede tardar **horas por canción**; en un PC con una tarjeta gráfica **NVIDIA** son **unos minutos**. Este programa auxiliar deja que tu PC de Windows haga ese trabajo **cuando está encendido**, sin que tengas que tocar nada.

```mermaid
sequenceDiagram
    participant W as 🌐 La web (servidor)
    participant C as 📁 Carpeta compartida
    participant P as ⚡ Tu PC con GPU
    W->>C: deja un pedido (convertir / reconocer / preparar vídeo)
    P->>C: lo recoge y trabaja
    P->>C: guarda el resultado y el progreso
    W->>C: lo lee y te lo muestra
```

No se abre **ningún puerto**: servidor y PC solo se hablan a través de una **carpeta compartida** (la de tus descargas).

## Qué hace
- 🔄 Convierte en canción cada vídeo que cae en la carpeta de descargas.
- 🔍 Atiende «**Reconocer de nuevo un tramo**» del editor.
- 🎞️ Convierte los **vídeos antiguos** (AVI…) para que se vean en el navegador, usando la tarjeta gráfica.

## Requisitos
- Windows 10/11 con tarjeta **NVIDIA** (6 GB de memoria gráfica sirven) y sus controladores al día.
- Acceso desde el PC a la carpeta de descargas del servidor (carpeta de red).
- Espacio en disco: unos **8 GB** para las herramientas y modelos.

## Instalación (una sola vez)
1. En el PC, abre la carpeta de red de tus **descargas** y entra en **`herramientas`** (la crea la app la primera vez que usas la conversión; si no está, créala tú y copia dentro el contenido de `procesado/pc` de este repositorio).
2. Haz doble clic en **`Extraer.bat`**. Instala Python, PyTorch, Whisper y los modelos en `%LOCALAPPDATA%\KaraokeMiki`. Tarda un rato; déjalo terminar.
3. Haz doble clic en **`Instalar_automatico.bat`**. Deja un **vigilante invisible** que arranca solo cada vez que inicias sesión.
4. En la web: **⚙️ Ajustes → Procesado → «Usar el PC para el trabajo pesado»** ✅.

Para comprobar que funciona, en la web pulsa **«▶ Prepararlos todos en el PC»** (vídeos antiguos) o baja un vídeo: verás en *Descargas* mensajes como «🖥️ en el PC: transcribiendo la letra».

## Si actualizas el proyecto
Copia de nuevo los ficheros de `procesado/pc` a `herramientas` y **vuelve a ejecutar `Instalar_automatico.bat`**.

## Si el PC está apagado
No pasa nada malo: el pedido espera en la carpeta y, cuando enciendas el PC, se hace. La web te avisa de que el PC no está activo y, si lo prefieres, puede usar el servidor.
