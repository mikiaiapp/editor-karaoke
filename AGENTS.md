# UltraStar Miki — guía para asistentes de IA y mantenedores

**Lee primero** [`docs/FUNCIONAMIENTO.md`](docs/FUNCIONAMIENTO.md) y [`docs/DESARROLLO.md`](docs/DESARROLLO.md). Las guías de `docs/` (uso, instalación, Android TV, PC con GPU, preguntas frecuentes, referencia técnica) siguen vigentes.

## Reglas de trabajo
- Puedes ejecutar comandos y scripts sin pedir confirmación, salvo acciones destructivas (borrar canciones o datos, `push --force`) o que afecten a secretos.
- **Borrar no es definitivo** (va a `.papelera/`); no elimines ficheros de la biblioteca del usuario ni modifiques originales (los `.web.mp4` se guardan aparte).
- **La app no arranca sin `JWT_SECRET`**; no añadas valor por defecto. No la expongas sin HTTPS y con el registro cerrado.
- Todo proceso largo es un **trabajo de la cola** (`trabajos.py`). Los formatos compartidos con Android (`_puntuaciones.jsonl`, `_novedades.json`, `_cola_edicion/`) deben cambiar en las dos apps a la vez.
- Tras un cambio: `python -m py_compile`, las pruebas de `tests/` que correspondan (y `prueba_editor.cjs` si tocas `app.js`).
- Nunca subas credenciales, `data/`, música ni cuentas de usuarios.
- **Documenta en el mismo cambio:** `docs/FUNCIONAMIENTO.md`, manual, guías afectadas, `CHANGELOG.md`, `STRUCTURE.md` y README según corresponda.
- Idioma de la interfaz y de la documentación: **castellano**.
