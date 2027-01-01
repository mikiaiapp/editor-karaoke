// Prueba de humo del editor en un DOM simulado (jsdom): abrir canción, datos, ortografía, barra táctil, línea de tiempo (arrastre), revisión y karaoke.
// Uso: npm i jsdom@24 && node tests/prueba_editor.cjs   (los avisos «Not implemented: window.scrollTo» de jsdom son normales)
const {JSDOM, VirtualConsole} = require("jsdom");
const fs = require("fs");
const R = require("path").join(__dirname, "..", "static") + "/";
const errores = [];
const vc = new VirtualConsole(); vc.on("jsdomError", (e) => errores.push("jsdomError: " + (e.detail && e.detail.stack || e.message).split("\n").slice(0, 3).join(" | "))); vc.on("error", (m) => errores.push("console.error: " + m));
const html = fs.readFileSync(R + "index.html", "utf8").replace(/<script src="[^"]+"><\/script>/g, "");
const dom = new JSDOM(html, {runScripts: "dangerously", pretendToBeVisual: true, url: "http://localhost:8097/", virtualConsole: vc});
const w = dom.window;
const llamadas = [];
const modelo = {gap: 1000, bpm: "300", cantantes: ["Ana", "Luis"], relativo: false, cabeceras: [["TITLE", "Hijo de la luna"], ["ARTIST", "Mecano"], ["LANGUAGE", "Español"], ["BPM", "300"], ["GAP", "1000"]],
  lineas: [0, 1, 2].map((i) => ({voz: 1 + (i % 2), corte: null, notas: [{t: ":", ini: i * 40, dur: 8, tono: 5, txt: "amoor "}, {t: ":", ini: i * 40 + 10, dur: 8, tono: 5, txt: "mío"}]}))};
w.fetch = async (url, op) => {
  llamadas.push((op && op.method || "GET") + " " + url);
  const J = (d, ok = true) => ({ok, status: ok ? 200 : 500, json: async () => d, arrayBuffer: async () => new ArrayBuffer(8)});
  if (url.startsWith("/api/cancion?")) return J({modelo, medios: {mp3: "a.mp3", cover: "c.jpg"}});
  if (url === "/api/letra/analizar") return J({ok: true, lineas: 4, palabras: 12, parecido: 20, avisos: ["Se han quitado 1 encabezados de sección ([Coro])."], secciones: ["[Coro]"], repeticiones: 0});
  if (url === "/api/letra/afinar") { const b = JSON.parse(op.body); return J({fiable: true, con_instrumental: true, voz: 0.7, frases: b.frases.map(([a, c]) => ({a: a + 0.5, b: c + 0.5, cambio: true}))}); }
  if (url.startsWith("/api/letra/buscar")) return J({resultados: [{id: 1, titulo: "Popular", artista: "The Weeknd", album: "The Idol", duracion: 215, sincronizada: true, letra: "I've seen the devil\nDown Sunset", lrc: "[00:02.00] I've seen the devil\n[00:04.00] Down Sunset"}]});
  if (url === "/api/trabajos/voces") return J({id: 77});
  if (url === "/api/trabajos") return J([{id: 77, estado: "hecho", progreso: "100|hecho|ok", resultado: {detectado: true, cantantes: ["Voz aguda", "Voz grave"], voces: [1, 2, 3, 1, 2, 1], con_instrumental: true}}]);
  if (url.startsWith("/api/karaoke/aconsejadas")) return J({centro: 3, total: 2, canciones: [{nombre: "a", titulo: "A", artista: "X", cover: null, duo: false, voz: 0, dif: -1, cantada: true}, {nombre: "d", titulo: "D", artista: "Y", cover: null, duo: true, voz: 2, dif: 2, cantada: false}]});
  if (url.startsWith("/api/karaoke/consejo")) return J({consejos: [{texto: "Voz 1 (Zzoilo): Va con la voz de Mario", bien: true}, {texto: "Voz 2 (Aitana): Demasiado grave para las voces de casa (la que más se acerca: Marta)", bien: false}]});
  if (url.startsWith("/api/karaoke/partidas")) return J({partidas: [{clave: "Ana|a|1|900", titulo: "A", cancion: "a", puntos: 900, fecha: 1, cero: false, anulada: false, cantante: "voz de Zzoilo"}, {clave: "Ana|b|2|0", titulo: "B", cancion: "b", puntos: 0, fecha: 2, cero: true, anulada: false}, {clave: "Ana|c|3|700", titulo: "C", cancion: "c", puntos: 700, fecha: 3, cero: false, anulada: true}]});
  if (url === "/api/ortografia") return J({idioma: "es", dudosas: {amoor: ["amor"]}});
  if (url === "/api/repartir") { const b = JSON.parse(op.body); return J({notas: b.notas.map((n, i) => Object.assign({}, n, {txt: i ? "mío" : b.texto.split(" ")[0] + " "}))}); }
  if (url === "/api/revision") return J({total: 5, revisadas: 1, con_problemas: 1, pendientes: [{nombre: "x", titulo: "X", artista: "Y", cover: null, puntos: 40, motivos: ["un hueco largo sin letra"]}]});
  if (url === "/api/cola") return J({pendientes: [], hechas: []});
  if (url === "/api/canciones") return J([]);
  if (url === "/api/ajustes") return J({ajustes: {canciones: "/x", descargas: "/y"}, biblioteca: "/"});
  return J({});
};
w.matchMedia = (q) => ({matches: /coarse/.test(q), addEventListener() {}, removeEventListener() {}});
w.HTMLCanvasElement.prototype.getContext = () => new Proxy({}, {get: (_, k) => (k === "measureText" ? () => ({width: 10}) : () => {}), set: () => true});
w.HTMLElement.prototype.scrollIntoView = () => {}; w.requestAnimationFrame = () => 0; w.HTMLMediaElement.prototype.play = () => Promise.resolve(); w.HTMLMediaElement.prototype.pause = () => {};
for (const f of ["app.js", "linea.js", "karaoke.js", "fiesta.js"]) {
  const sc = w.document.createElement("script"); sc.textContent = fs.readFileSync(R + f, "utf8"); w.document.body.appendChild(sc);
}
(async () => {
  const ok = (n, c) => console.log((c ? "OK   " : "FALLA") + " " + n);
  const d = w.document, esperar = (ms) => new Promise((r) => setTimeout(r, ms));
  try {
    w.eval('S.modo="editor"'); await w.eval('abrir("Mecano - Hijo de la luna")'); await esperar(50);
    ok("editor abre y pinta 3 frases", d.querySelectorAll("#lineas li").length === 3);
    ok("datos de la canción rellenados", d.getElementById("dt-titulo").value === "Hijo de la luna" && d.getElementById("dt-anio").value === "");
    d.getElementById("dt-anio").value = "19a86 x"; d.getElementById("dt-anio").dispatchEvent(new w.Event("change"));
    ok("año solo cifras y se anota en el modelo", d.getElementById("dt-anio").value === "1986" && w.eval('cabecera("YEAR")') === "1986");
    d.getElementById("t-letra").value = "[Coro]\nhola"; await w.eval("analizarLetra()"); await esperar(10);
    ok("la letra pegada se analiza y muestra el informe con avisos", !d.getElementById("t-letra-informe").hidden && d.querySelectorAll("#t-letra-informe .av").length === 1);
    await w.eval("revisarOrtografia()"); await esperar(20);
    ok("ortografía marca frases y lista palabra con sugerencia", d.querySelectorAll("#lineas li.orto").length === 3 && d.querySelectorAll(".or-sug").length === 1);
    d.querySelector(".or-sug").click(); await esperar(80);
    ok("aplicar sugerencia cambia el texto de las frases", w.eval('textoLinea(S.modelo.lineas[0])').startsWith("amor") && !w.eval("sospechosas().length"));
    w.eval('vista("editor")'); w.eval("S.sel.clear(); S.activa=1; S.modelo.cantantes=['A','B']; document.getElementById('esduo').checked=true; actualizarDedo()");
    ok("barra táctil visible en móvil", !d.getElementById("dedo").hidden);
    ok("la barra táctil cuelga de la vista del editor (no del panel de herramientas, que se oculta)", d.getElementById("dedo").parentElement.id === "vista-editor");
    ok("la barra táctil ya no lleva botones de voz (cada frase tiene su selector)", !d.getElementById("dedo-voces") && !d.getElementById("dd-v1"));
    const antes = w.eval("S.modelo.lineas[2].notas[0].ini"); w.eval("S.sel=new Set([2])"); d.getElementById("dd-mas").click();
    ok("⏩0,1 s mueve la frase 2 pulsos", w.eval("S.modelo.lineas[2].notas[0].ini") === antes + 2);
    d.getElementById("linea-caja").open = true; d.getElementById("linea-caja").dispatchEvent(new w.Event("toggle")); await esperar(50);
    ok("línea de tiempo se abre sin errores", true);
    const cv = d.getElementById("linea"); cv.getBoundingClientRect = () => ({left: 0, top: 0, width: 1000, height: 150}); Object.defineProperty(cv, "clientWidth", {value: 1000}); Object.defineProperty(cv, "clientHeight", {value: 150}); cv.setPointerCapture = () => {};
    w.eval("Linea.L.ini = 0; Linea.L.ventana = 20; Linea.L.seguir = false");
    const ev = (t, x, y) => { const e = new w.Event(t, {bubbles: true}); Object.assign(e, {clientX: x, clientY: y, pointerId: 1, pointerType: "mouse"}); cv.dispatchEvent(e); };
    const ini0 = w.eval("S.modelo.lineas[0].notas[0].ini"), xm = 50 * (1 + 0.5), ym = 150 * 0.52 + 20;       // dentro del bloque de la frase 1 (empieza en 1 s)
    ev("pointerdown", xm, ym); ev("pointermove", xm + 100, ym); ev("pointerup", xm + 100, ym);
    ok("arrastrar el bloque 100 px (2 s) mueve la frase 40 pulsos", w.eval("S.modelo.lineas.find(l => l.notas.length).notas[0].ini") === ini0 + 40 || w.eval("S.modelo.lineas.some(l => l.notas[0].ini === " + (ini0 + 40) + ")"));
    ok("el arrastre es un solo paso de deshacer y marca cambios", w.eval("S.sucio") === true);
    await w.eval("cargarRevision()"); ok("revisión carga y avisa de la canción abierta", d.getElementById("aviso-rev").hidden === true && w.eval("S.rev.pendientes.length") === 1);
    w.eval("Karaoke.previa.detener()"); ok("escucha previa: detener no falla", true);
    const K = w.eval("Karaoke"); ok("avatar por defecto estable", K.avatarDe("Ana") === K.avatarDe("Ana") && K.AVATARES.includes(K.avatarDe("Ana")));
    ok("avatar y color por defecto = los de Android (Ana: hashCode 65972 → 🦄 y Rosa)", K.avatarDe("Ana") === "🦄" && K.colorJugador("Ana") === "#FF80AB" && K.PALETA.length === 7 && K.AVATARES.length === 16);
    w.eval("S.tramo = {nombre: S.nombre, resultado: {ini: 0, fin: 1000, cantantes: ['The Weeknd', 'Madonna'], lineas: [{voz: 1, corte: null, notas: [{t: ':', ini: 0, dur: 4, tono: 5, txt: 'hola '}]}, {voz: 2, corte: null, notas: [{t: ':', ini: 50, dur: 4, tono: 5, txt: 'adios '}]}, {voz: 3, corte: null, notas: [{t: ':', ini: 90, dur: 4, tono: 5, txt: 'todos '}]}]}}"); d.getElementById("t-aplicar").click();
    ok("aplicar una letra de dúo pone los cantantes y reparte voces 1/2/ambos", JSON.stringify(w.eval("S.modelo.lineas.map(l => l.voz)")) === "[1,2,3]");
    const antesIni = w.eval("S.modelo.lineas[0].notas[0].ini"); const rf = await w.eval("afinarLineas([0,1,2])"); await esperar(10);
    ok("afinar mueve las frases al instante que dice el servidor (+0,5 s = 10 pulsos) y avisa", rf.cambiadas === 3 && w.eval("S.modelo.lineas[0].notas[0].ini") === antesIni + 10 && /ajustadas a la voz/.test(d.getElementById("af-estado").textContent));
    await w.eval("buscarLetra()"); await esperar(10); d.querySelector("#t-letra-res .lr-op").click(); await esperar(10);
    ok("buscar letra: se lista el resultado y al elegirlo pasa al cuadro de la letra", d.getElementById("t-letra").value.startsWith("I've seen the devil") && d.getElementById("t-letra-res").hidden);
    w.eval("S.modelo.cantantes = null; document.getElementById('esduo').checked = false; S.modelo.lineas = [0,1,2,3,4,5].map(i => ({voz: 1, corte: null, notas: [{t: ':', ini: i*40, dur: 8, tono: 5, txt: 'hola '}]}))");
    const rv = await w.eval("repartirVoces()");
    ok("repartir voces por el timbre: activa el dúo y asigna 1/2/ambos a cada frase", rv && rv.aplicado && JSON.stringify(w.eval("S.modelo.lineas.map(l => l.voz)")) === "[1,2,3,1,2,1]" && w.eval("S.modelo.cantantes[0]") === "Voz aguda");
    await w.eval('abrirAconsejadas("Marta")'); await esperar(10);
    ok("canciones aconsejadas: lista con nota de ajuste y voz del dúo", d.querySelectorAll("#acon-lista .cola-item").length === 2 && /algo aguda \(\+2\) · dúo: su voz sería la 2/.test(d.getElementById("acon-lista").textContent) && /tono 3/.test(d.getElementById("acon-resumen").textContent));
    await w.eval('abrirPartidas("Ana")'); await esperar(10);
    const filasP = [...d.querySelectorAll("#part-lista .cola-item")];
    ok("partidas: 0 puntos sin botón, normal con «Anular», anulada con «Restaurar»", filasP.length === 3 && /no cuenta/.test(filasP[1].textContent) && /Anular/.test(filasP[0].textContent) && /Restaurar/.test(filasP[2].textContent) && filasP[2].classList.contains("anulada"));
    ok("al elegir un resultado con LRC se guarda, y solo vale mientras el texto no cambie", w.eval("lrcVigente()").startsWith("[00:02.00]") && (d.getElementById("t-letra").value += " extra", w.eval("lrcVigente()") === ""));
    ok("partidas de un dúo muestran qué voz cantó cada uno", /🎤 voz de Zzoilo/.test(d.getElementById("part-lista").textContent));
    ok("estimarLatencia", K.estimarLatencia([1200, 2210, 3220, 4700], [1000, 2000, 3000, 4000]) === 220 && K.estimarLatencia([1200, 2600], [1000, 2000, 3000]) === null);
    ok("inicioEstribillo usa PREVIEWSTART", Math.round(K.inicioEstribillo({bpm: "300", gap: 0, cabeceras: [["PREVIEWSTART", "12"]], lineas: []})) === 12000);
  } catch (e) { errores.push("prueba: " + e.stack.split("\n").slice(0, 3).join(" | ")); }
  const reales = errores.filter((e) => !/scrollTo/.test(e)); errores.length = 0; errores.push(...reales);
  console.log(errores.length ? "ERRORES:\n" + errores.join("\n") : "sin errores de ejecución"); process.exit(errores.length ? 1 : 0);
})();
