# Programa auxiliar para un PC con tarjeta gráfica

Convierte vídeos en canciones y reconoce de nuevo tramos de letra usando la **tarjeta gráfica NVIDIA** de un PC con Windows, mucho más rápido que un servidor sin GPU.

1. Copia esta carpeta (o `procesado/pc`) a la carpeta `herramientas` dentro de tu carpeta de descargas (la que eliges en la aplicación, p. ej. `Nuevas\herramientas`).
2. Ejecuta `Extraer.bat` una vez (instala PyTorch, Whisper y los modelos en `%LOCALAPPDATA%\KaraokeMiki`).
3. Ejecuta `Instalar_automatico.bat`: queda un vigilante que arranca con la sesión.
4. En la aplicación web: **Ajustes → Procesado → «Reconocer los tramos en el PC»**.

El vigilante hace dos cosas: convierte cada vídeo que entre en la carpeta de descargas y atiende los pedidos de «Reconocer de nuevo un tramo» que deja la aplicación en `herramientas\trabajos` (sin abrir puertos: todo viaja por la carpeta compartida). Cada 20 s marca `trabajos\_pc_activo`; si la aplicación no lo ve, hace el trabajo en el servidor.
**Tras actualizar los ficheros, vuelve a ejecutar `Instalar_automatico.bat`.** Los ficheros `tramo.py` y `ultrastar.py` son copias de los de la aplicación: mantenlos iguales.
