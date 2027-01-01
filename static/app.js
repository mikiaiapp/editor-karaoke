"use strict";
const $ = (id) => document.getElementById(id);
const S = {nombre: null, modelo: null, medios: {}, sucio: false, hist: [], sel: new Set(), ultimo: null, activa: -1, lista: [], yo: null, tramo: null,
  letra: "", busqueda: "", ajustes: null, vista: "inicio", modo: "editor"};

function el(tag, props, ...hijos) {
  const e = document.createElement(tag);
  Object.assign(e, props || {});
  for (const h of hijos) e.append(h);
  return e;
}
class ErrorApi extends Error { constructor(m, c) { super(m); this.codigo = c; } }
async function api(ruta, datos) {
  const r = await fetch(ruta, datos !== undefined ? {method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify(datos)} : undefined);
  const d = await r.json().catch(() => ({}));
  if (r.status === 401 && !ruta.startsWith("/api/auth/") && !ruta.startsWith("/api/passkeys/login/")) { mostrarAcceso(); throw new ErrorApi("Sesión caducada", 401); }
  if (!r.ok) throw new ErrorApi(d.error || ("Error " + r.status), r.status);
  return d;
}

// ---------- Tiempos ----------
const seg = (beat) => S.modelo.gap / 1000 + beat * 15 / (parseFloat(String(S.modelo.bpm).replace(",", ".")) || 300);
const t0 = (l) => seg(l.notas[0].ini);
const t1 = (l) => { const n = l.notas[l.notas.length - 1]; return seg(n.ini + n.dur); };
const reloj = (t) => { t = Math.max(0, t); const m = Math.floor(t / 60); return m + ":" + (t - m * 60).toFixed(1).padStart(4, "0"); };
const textoLinea = (l) => l.notas.map((n) => n.txt).join("").trim();
const urlMedio = (nombre, fichero) => "/medio/" + encodeURIComponent(nombre) + "/" + encodeURIComponent(fichero);

// ---------- Vistas ----------
function vista(nombre) {
  S.vista = nombre;
  for (const v of ["inicio", "canciones", "editor", "descargas", "ajustes", "puntos", "fiesta"]) $("vista-" + v).hidden = v !== nombre;
  document.body.dataset.modo = S.modo;
  $("f-revision").hidden = S.modo === "karaoke";
  $("f-fiesta").hidden = S.modo !== "karaoke"; $("f-azar").hidden = S.modo !== "karaoke"; $("azar").hidden = true;
  document.querySelector('#barra-sup nav [data-vista="puntos"]').hidden = !(["canciones", "puntos", "fiesta"].includes(nombre) && S.modo === "karaoke");
  const activa = nombre === "editor" ? "canciones" : nombre;
  const sec = nombre === "descargas" ? "descargas" : nombre === "fiesta" ? "karaoke" : (nombre === "canciones" || nombre === "editor") ? S.modo : "";
  const ET = { karaoke: ["🎤", "Karaoke"], descargas: ["⬇️", "Descargas"], fiesta: ["🎉", "Fiesta"], editor: ["✏️", "Editor"] }[sec] || ["🏠", "Inicio"];
  $("desc-ico").textContent = ET[0]; $("desc-txt").textContent = ET[1]; $("desc-menu").classList.toggle("activa", !!sec);
  document.querySelectorAll("#desc-panel button").forEach((b) => b.classList.toggle("activo", b.dataset.ir === sec));
  document.querySelectorAll("#barra-sup nav button").forEach((b) => b.classList.toggle("activa", b.dataset.vista === activa));
  if (window.Karaoke) Karaoke.previa.detener();
  if (!(["canciones", "fiesta", "puntos"].includes(nombre) && S.modo === "karaoke") && window.Karaoke) Karaoke.liberarMicro();      // fuera del karaoke no hace falta el micro
  if (nombre !== "editor") $("video").pause();
  if (nombre === "descargas") pintarTrabajos();
  if (nombre === "puntos") cargarPuntos();
  if (nombre === "fiesta" && window.Fiesta) Fiesta.mostrar();
  if (nombre === "ajustes") cargarAjustes();
  if (nombre === "canciones") cargarLista();
  scrollTo(0, 0);
}
document.querySelectorAll("#barra-sup nav button").forEach((b) => { b.onclick = () => vista(b.dataset.vista); });
function medirBarra() { document.documentElement.style.setProperty("--alto-barra", $("barra-sup").offsetHeight + "px"); }
addEventListener("resize", medirBarra); addEventListener("orientationchange", medirBarra); setTimeout(medirBarra, 0);
document.querySelectorAll("[data-ir]").forEach((b) => { b.onclick = () => vista(b.dataset.ir); });
$("volver").onclick = () => { if (S.sucio && !confirm("Hay cambios sin guardar. ¿Descartarlos?")) return; marcarSucio(false); vista("canciones"); };

// ---------- Canciones: selector como el de la app de karaoke ----------
const LISTAS = ["Todas", "★ Favoritas", "Más cantadas", "Aún sin probar", "Navidad", "Infantiles", "Años 70", "Años 80", "Años 90", "Años 2000", "Años 2010"];
const DECADAS = {"Años 70": "197", "Años 80": "198", "Años 90": "199", "Años 2000": "200", "Años 2010": "201"};
const NOVEDADES = [["Todas las canciones", 0], ["Último día", 1], ["Última semana", 7], ["Último mes", 30]];
Object.assign(S, {orden: "artista", verArtistas: false, tipo: 0, dias: 0, lista: [], listaSel: 0, artista: null});
S.lista = [];
async function cargarLista() {
  S.lista = await api("/api/canciones");
  try { S.ajustes = (await api("/api/ajustes")).ajustes; } catch (e) { /* sin sesión */ }     // siempre al día: se acaba de poder cambiar en Ajustes
  const vacia = !S.ajustes || !S.ajustes.canciones;
  $("bienvenida").hidden = !vacia;
  $("panel-canciones").hidden = vacia;
  pintarLista();
  if (!vacia && !S.lista.length) $("estado-lista").textContent = "No hay canciones en " + S.ajustes.canciones + ". Cada canción debe estar en su propia subcarpeta, con su fichero .txt.";
}
const sinTildes = (t) => (t || "").normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase();
// Orden alfabético: sin mayúsculas, con las letras acentuadas (y la ñ) como letras normales y sin contar signos al principio («¿Qué…», «"Heroes"»)
const claveOrden = (t) => sinTildes(t).trim().replace(/^[^a-z0-9]+/, "");
const comparar = (a, b) => { const x = claveOrden(a), y = claveOrden(b); return x < y ? -1 : x > y ? 1 : 0; };
const claveArtista = (c) => sinTildes((c.artista || "").trim());
function inicial(txt) {
  const p = (txt || "").trim().split("").find((ch) => /[A-Za-z\u00C0-\u024F0-9]/.test(ch));
  if (!p) return "#";
  const u = p.toUpperCase();
  if (u === "Ñ") return "Ñ";
  const b = u.normalize("NFD")[0];
  return b >= "A" && b <= "Z" ? b : "#";
}
const NAVIDAD = /navidad|christmas|villancico|xmas/, INFANTIL = /infantil|disney|niños|children|kids/;
function filtradas() {
  const palabras = sinTildes(S.busqueda).split(" ").filter(Boolean);
  let ls = S.lista.filter((c) => { const t = sinTildes(c.artista + " " + c.titulo + " " + c.genero + " " + c.idioma + " " + c.anio); return palabras.every((w) => t.includes(w)); });
  if (S.letra) ls = ls.filter((c) => inicial(S.orden === "titulo" && !S.verArtistas ? c.titulo : c.artista) === S.letra);
  ls.sort((a, b) => S.orden === "titulo" ? comparar(a.titulo, b.titulo) : (comparar(a.artista, b.artista) || comparar(a.titulo, b.titulo)));
  if (S.dias > 0) { const desde = Date.now() / 1000 - S.dias * 86400; ls = ls.filter((c) => c.anadida > desde).sort((a, b) => b.anadida - a.anadida); }
  if (S.tipo === 1) ls = ls.filter((c) => !c.duo); else if (S.tipo === 2) ls = ls.filter((c) => c.duo);
  const etiq = (c) => sinTildes(c.genero + " " + c.titulo + " " + c.nombre);
  const lista = LISTAS[S.listaSel];
  if (lista === "★ Favoritas") ls = ls.filter((c) => c.fav);
  else if (lista === "Más cantadas") ls = ls.filter((c) => c.veces > 0).sort((x, y) => y.veces - x.veces);
  else if (lista === "Aún sin probar") ls = ls.filter((c) => !c.veces);
  else if (lista === "Navidad") ls = ls.filter((c) => NAVIDAD.test(etiq(c)));
  else if (lista === "Infantiles") ls = ls.filter((c) => INFANTIL.test(etiq(c)));
  else if (DECADAS[lista]) ls = ls.filter((c) => (c.anio || "").startsWith(DECADAS[lista]));
  if (S.artista) ls = ls.filter((c) => claveArtista(c) === S.artista).sort((a, b) => comparar(a.titulo, b.titulo));
  return ls;
}
function menuTarjeta(x, y, titulo, items) {
  document.querySelectorAll(".menu-ctx").forEach((m) => m.remove());
  const m = el("div", {className: "menu-ctx"}, el("b", {textContent: titulo}));
  items.forEach(([txt, fn, peligro]) => m.append(el("button", {textContent: txt, className: peligro ? "peligro" : "", onclick: () => { m.remove(); fn(); }})));
  document.body.append(m);
  m.style.left = Math.max(6, Math.min(x, innerWidth - m.offsetWidth - 6)) + "px"; m.style.top = Math.max(6, Math.min(y, innerHeight - m.offsetHeight - 6)) + "px";
  setTimeout(() => document.addEventListener("click", () => m.remove(), {once: true}), 0);
}
function menuContextual(t, abrirMenu) {
  t.oncontextmenu = (e) => { e.preventDefault(); abrirMenu(e.clientX, e.clientY); };
  let tm = null, p0 = null;
  t.addEventListener("touchstart", (e) => { const q = e.touches[0]; p0 = [q.clientX, q.clientY]; tm = setTimeout(() => { tm = null; t.dataset.largo = "1"; abrirMenu(p0[0], p0[1]); }, 550); }, {passive: true});
  const corta = () => { if (tm) { clearTimeout(tm); tm = null; } };
  t.addEventListener("touchmove", (e) => { const q = e.touches[0]; if (p0 && Math.hypot(q.clientX - p0[0], q.clientY - p0[1]) > 10) corta(); }, {passive: true});
  t.addEventListener("touchend", (e) => { corta(); if (t.dataset.largo) { e.preventDefault(); setTimeout(() => delete t.dataset.largo, 50); } });
  t.addEventListener("touchcancel", corta);
}
async function borrarCancion(c) {
  if (!confirm("¿Borrar «" + c.artista + " - " + c.titulo + "»?\n\nSe mueve a la carpeta .papelera de la biblioteca (no se pierde: se puede recuperar a mano).")) return;
  try { await api("/api/cancion/borrar", {c: c.nombre}); S.lista = S.lista.filter((x) => x.nombre !== c.nombre); pintarLista(); }
  catch (e) { alert("No se pudo borrar: " + e.message); }
}
function tarjeta(titulo, sub, cover, nombreCover, onclick, extra, menu) {
  const t = el("div", {className: "tarjeta-cancion", tabIndex: 0, title: titulo + " — " + sub});
  t.append(cover ? el("img", {src: urlMedio(nombreCover, cover), loading: "lazy", alt: ""}) : el("div", {className: "sin", textContent: "🎤"}));
  t.append(el("div", {className: "pie"}, el("div", {className: "t", textContent: titulo}), el("div", {className: "a", textContent: sub})));
  if (extra) extra.forEach((x) => t.append(x));
  if (menu) menuContextual(t, menu);
  t.onclick = (e) => { if (t.dataset.largo) return; onclick(e); };
  t.onkeydown = (e) => { if (e.key === "Enter") onclick(); };
  return t;
}
// Escucha previa del estribillo al detenerse el ratón sobre una canción (solo en modo karaoke, con ratón)
function conPrevia(t, nombre) {
  if (S.modo !== "karaoke" || !matchMedia("(hover: hover)").matches) return;
  t.addEventListener("mouseenter", () => { if (S.modo === "karaoke" && window.Karaoke && Karaoke.previa.activa()) Karaoke.previa.programar(nombre); });
  t.addEventListener("mouseleave", () => Karaoke.previa.detener());
  t.addEventListener("click", () => Karaoke.previa.detener());
}
function pintarLista() {
  const abc = $("abc");
  if (!abc.children.length) {
    for (const l of ["Todas", "#", ..."ABCDEFGHIJKLMN", "Ñ", ..."OPQRSTUVWXYZ"]) {
      const b = el("button", {textContent: l, className: l === "Todas" ? "sel" : ""});
      b.onclick = () => { S.letra = l === "Todas" ? "" : l; S.artista = null; [...abc.children].forEach((x) => x.classList.toggle("sel", x === b)); pintarLista(); };
      abc.append(b);
    }
  }
  $("f-orden").textContent = "Orden: " + (S.orden === "titulo" ? "título" : "artista");
  $("f-artistas").classList.toggle("act", S.verArtistas);
  $("f-novedades").textContent = S.dias ? NOVEDADES.find((n) => n[1] === S.dias)[0] : "Novedades"; $("f-novedades").classList.toggle("act", !!S.dias);
  $("f-listas").textContent = S.listaSel ? LISTAS[S.listaSel] : "📋 Listas"; $("f-listas").classList.toggle("act", !!S.listaSel);
  const ls = filtradas();
  const g = $("rejilla");
  g.replaceChildren();
  $("migas").hidden = !S.artista;
  if (S.artista) $("m-artista").textContent = (ls[0] && ls[0].artista) || "";
  if (S.verArtistas && !S.artista) {
    const grupos = new Map();
    ls.forEach((c) => { const k = claveArtista(c); if (!grupos.has(k)) grupos.set(k, []); grupos.get(k).push(c); });
    const arr = [...grupos.values()];
    for (const gr of arr) {
      const primero = gr.find((c) => c.cover) || gr[0];
      g.append(tarjeta(gr[0].artista || "—", gr.length === 1 ? "1 canción" : gr.length + " canciones", primero.cover, primero.nombre, () => { S.artista = claveArtista(gr[0]); pintarLista(); scrollTo(0, 0); }));
    }
    $("estado-lista").textContent = arr.length + " artistas · " + ls.length + " canciones";
  } else {
    for (const c of ls) {
      const star = el("button", {className: "fav" + (c.fav ? " on" : ""), textContent: c.fav ? "★" : "☆", title: "Favorita"});
      star.onclick = async (e) => { e.stopPropagation(); c.fav = !c.fav; star.textContent = c.fav ? "★" : "☆"; star.classList.toggle("on", c.fav); try { await api("/api/favorita", {c: c.nombre, valor: c.fav}); } catch (er) { c.fav = !c.fav; } };
      const extra = [star]; if (c.duo) extra.push(el("div", {className: "ins", textContent: "👥"}));
      const tj = tarjeta((c.fav ? "★ " : "") + c.titulo, c.artista, c.cover, c.nombre, () => alElegir(c.nombre), extra, (x, y) => menuTarjeta(x, y, c.artista + " - " + c.titulo, [["✏️ Editar", () => { S.modo = "editor"; abrir(c.nombre); }], ["🗑️ Borrar…", () => borrarCancion(c), true]]));
      conPrevia(tj, c.nombre); g.append(tj);
    }
    $("estado-lista").textContent = ls.length + " canciones";
  }
  pintarEstadisticas();
}
function pintarEstadisticas() {
  const cont = $("estadisticas");
  cont.replaceChildren();
  const ls = S.lista;
  if (!ls.length) return;
  const duos = ls.filter((c) => c.duo).length, nuevas = ls.filter((c) => c.anadida > Date.now() / 1000 - 7 * 86400).length;
  cont.append(el("div", {className: "estad"}, el("div", {className: "num", textContent: ls.length}), el("div", {className: "et", textContent: "🎵 canciones"})));
  const donut = sv("svg", {viewBox: "0 0 42 42", width: 78, height: 78});
  const circ = 2 * Math.PI * 15.9155, parte = ls.length ? duos / ls.length * circ : 0;
  donut.append(sv("circle", {cx: 21, cy: 21, r: 15.9155, fill: "none", stroke: "#00e5ff", "stroke-width": 6}));
  donut.append(sv("circle", {cx: 21, cy: 21, r: 15.9155, fill: "none", stroke: "#ffd600", "stroke-width": 6, "stroke-dasharray": parte + " " + (circ - parte), "stroke-dashoffset": 25}));
  cont.append(el("div", {className: "estad"}, donut, el("div", {className: "et"}, el("div", {textContent: "🎤 " + (ls.length - duos) + " solistas"}), el("div", {textContent: "👥 " + duos + " dúos"}))));
  cont.append(el("div", {className: "estad"}, el("div", {className: "num", textContent: nuevas}), el("div", {className: "et", textContent: "🆕 nuevas esta semana"})));
  const cuenta = {};
  ls.forEach((c) => { const a = c.artista || "—"; cuenta[a] = (cuenta[a] || 0) + 1; });
  const top = Object.entries(cuenta).sort((a, b) => b[1] - a[1]).slice(0, 5), max = top[0][1];
  const barras = el("div", {className: "barras"});
  top.forEach(([a, n]) => { const i = el("i"); i.style.width = (n / max * 100) + "%"; barras.append(el("div", {className: "b"}, el("span", {textContent: a}), el("span", {}, i), el("span", {textContent: n}))); });
  cont.append(el("div", {className: "estad"}, barras));
}
function menuOpciones(titulo, opciones, actual) {
  return new Promise((resolver) => {
    const m = $("menu-modal"), ul = $("mo-lista");
    $("mo-titulo").textContent = titulo;
    ul.replaceChildren();
    const cerrar = (v) => { m.hidden = true; resolver(v); };
    opciones.forEach((o, i) => { const li = el("li", {textContent: o, tabIndex: 0, className: i === actual ? "sel" : ""}); li.onclick = () => cerrar(i); li.onkeydown = (e) => { if (e.key === "Enter") cerrar(i); }; ul.append(li); });
    $("mo-cerrar").onclick = () => cerrar(null);
    m.hidden = false;
  });
}
$("buscar").oninput = () => { S.busqueda = $("buscar").value.trim(); S.artista = null; pintarLista(); };
$("f-orden").onclick = () => { S.orden = S.orden === "artista" ? "titulo" : "artista"; S.artista = null; pintarLista(); };
$("f-artistas").onclick = () => { S.verArtistas = !S.verArtistas; S.artista = null; pintarLista(); };
$("n-trabajos").onclick = (e) => { e.stopPropagation(); $("desc-panel").hidden = true; vista("descargas"); };      // el número rojo lleva directo a los trabajos
$("d-limpiar").onclick = async () => { try { await api("/api/trabajos/limpiar", {}); pintarTrabajos(); } catch (e) { alert(e.message); } };
$("f-tipo").onclick = async () => {
  const op = ["Todas (simples y dúos)", "🎤 Solo simples", "👥 Solo dúos"];
  const i = await menuOpciones("Tipo de canción", op, S.tipo);
  if (i === null || i === undefined) return;
  S.tipo = i; $("f-tipo").textContent = i ? op[i] : "Simples y dúos"; $("f-tipo").classList.toggle("act", !!i); S.artista = null; pintarLista();
};
$("f-novedades").onclick = async () => { const i = await menuOpciones("🆕 Novedades", NOVEDADES.map((n) => n[0]), NOVEDADES.findIndex((n) => n[1] === S.dias)); if (i !== null) { S.dias = NOVEDADES[i][1]; S.artista = null; pintarLista(); } };
$("f-fiesta").onclick = () => vista("fiesta");
$("f-azar").onclick = () => $("azar").click();
$("f-recargar").onclick = async () => { try { await cargarLista(); } catch (e) { alert(e.message); } };
$("f-listas").onclick = async () => { const i = await menuOpciones("📋 Listas (marca favoritas con la ★ de cada canción)", LISTAS, S.listaSel); if (i !== null) { S.listaSel = i; S.artista = null; pintarLista(); } };
$("m-volver").onclick = () => { S.artista = null; pintarLista(); };
const alElegir = (nombre) => (S.modo === "karaoke" ? Karaoke.preparar(nombre) : abrir(nombre));
$("azar").onclick = () => { const ls = filtradas(); if (ls.length) alElegir(ls[Math.floor(Math.random() * ls.length)].nombre); };
$("ini-karaoke").onclick = () => { S.modo = "karaoke"; vista("canciones"); };
$("ini-descargas").onclick = () => vista("descargas");
$("ini-editor").onclick = () => { S.modo = "editor"; vista("canciones"); };
function ponerModo(m) {
  if (S.vista === "editor" && S.sucio && !confirm("Hay cambios sin guardar. ¿Descartarlos?")) return;
  if (S.vista === "editor") marcarSucio(false);
  S.modo = m; vista("canciones");
}
$("logo-inicio").onclick = () => vista("inicio");
$("desc-menu").onclick = (e) => { e.stopPropagation(); const p = $("desc-panel"); p.hidden = !p.hidden; $("desc-menu").setAttribute("aria-expanded", String(!p.hidden)); };
document.querySelectorAll("#desc-panel button").forEach((b) => { b.onclick = () => { $("desc-panel").hidden = true; if (b.dataset.ir === "inicio") { if (S.vista === "editor" && S.sucio && !confirm("Hay cambios sin guardar. ¿Descartarlos?")) return; if (S.vista === "editor") marcarSucio(false); vista("inicio"); } else if (b.dataset.ir === "fiesta") { if (S.vista === "editor" && S.sucio && !confirm("Hay cambios sin guardar. ¿Descartarlos?")) return; if (S.vista === "editor") marcarSucio(false); vista("fiesta"); } else if (b.dataset.ir === "descargas") { if (S.vista === "editor" && S.sucio && !confirm("Hay cambios sin guardar. ¿Descartarlos?")) return; if (S.vista === "editor") marcarSucio(false); vista("descargas"); } else ponerModo(b.dataset.ir); }; });
document.addEventListener("click", () => { $("desc-panel").hidden = true; });

// ---------- Vídeo: el navegador solo reproduce H.264/VP8/VP9/AV1; el resto se convierte en el servidor una vez ----------
async function resolverVideo(nombre, alProgreso, activo) {
  for (let i = 0; i < 1500; i++) {
    let e;
    try { e = await api("/api/video?c=" + encodeURIComponent(nombre)); } catch (x) { return null; }
    if (activo && !activo()) return null;
    if (e.estado === "listo") return e.url;
    if (e.estado === "no") return null;
    if (alProgreso) alProgreso(e);
    await new Promise((res) => setTimeout(res, 3000));
  }
  return null;
}
const textoConversion = (e) => "🎞️ Preparando el vídeo para el navegador (formato antiguo, solo la primera vez)" + (e.cola ? " — en cola…" : e.progreso ? " — " + e.progreso.replace(/^convirtiendo el vídeo — /, "") : "…");
async function cargarVideoEditor(nombre) {
  const aviso = $("aviso");
  const url = await resolverVideo(nombre, (e) => { aviso.hidden = false; aviso.textContent = textoConversion(e); }, () => S.nombre === nombre);
  if (S.nombre !== nombre) return;
  if (url) { $("video").src = url + (url.startsWith("/medio/") ? "?v=" + Date.now() : ""); if (aviso.textContent.startsWith("🎞️")) aviso.hidden = true; }
  else { aviso.hidden = false; aviso.textContent = "⚠️ No se ha podido preparar el vídeo."; }
}

// ---------- Abrir ----------
async function abrir(nombre) {
  if (S.sucio && S.nombre !== nombre && !confirm("Hay cambios sin guardar. ¿Descartarlos?")) return;
  let d;
  try { d = await api("/api/cancion?c=" + encodeURIComponent(nombre)); } catch (e) { alert(e.message); return; }
  S.nombre = nombre; S.modelo = d.modelo; S.medios = d.medios; S.hist = []; S.sel.clear(); S.ultimo = null; S.activa = -1; S.tramo = null;
  marcarSucio(false);
  vista("editor");
  $("herramientas").classList.remove("abierta");
  $("titulo").textContent = nombre;
  const v = $("video");
  const f = d.medios.video || d.medios.mp3;
  v.removeAttribute("src");
  if (d.medios.video) cargarVideoEditor(nombre); else if (d.medios.mp3) v.src = urlMedio(nombre, d.medios.mp3) + "?v=" + Date.now();
  v.playbackRate = parseFloat($("velocidad").value);
  $("esduo").checked = !!S.modelo.cantantes;
  $("cant1").value = (S.modelo.cantantes && S.modelo.cantantes[0]) || "";
  $("cant2").value = (S.modelo.cantantes && S.modelo.cantantes[1]) || "";
  const aviso = $("aviso");
  aviso.hidden = !S.modelo.relativo && !!f;
  aviso.textContent = S.modelo.relativo ? "⚠️ Esta canción usa tiempos relativos (#RELATIVE): se puede ver, pero no guardar." : "⚠️ No hay vídeo ni audio en esta carpeta.";
  $("guardar").disabled = !!S.modelo.relativo;
  $("t-resultado").hidden = true; $("t-estado").textContent = ""; $("tramo").open = false;
  Linea.recargar();
  if (!S.revCargada) { S.revCargada = true; cargarRevision(); } else avisoRevision();
  $("af-estado").textContent = ""; $("vz-estado").textContent = "";
  S.orto = {}; $("or-lista").replaceChildren(); $("or-estado").textContent = ""; $("orto").open = false;
  $("datos").open = false; $("dt-busqueda").hidden = true; $("dt-estado").textContent = ""; pintarDatos();
  medirBarra();
  ajustarDuo();
  pintarLineas();
  avisoColaEnEditor();
}
function ajustarDuo() {
  const duo = $("esduo").checked;
  $("cantantes").hidden = !duo;
  $("envivo-etq").hidden = !duo;
  $("lineas").classList.toggle("sin-duo", !duo);
  if (!duo) $("envivo").checked = false;
  actualizarSeleccion();
  if (S.modelo) pintarMapa();
}

// ---------- Cambios, historial y guardado ----------
function marcarSucio(s) {
  S.sucio = s;
  const e = $("estado");
  e.textContent = s ? "● Sin guardar" : "";
  e.className = s ? "sucio" : "";
  $("deshacer").disabled = !S.hist.length;
}
function instantanea() { return JSON.stringify({l: S.modelo.lineas, c: S.modelo.cantantes, h: S.modelo.cabeceras}); }
function antesDeCambiar() {
  S.hist.push(instantanea());
  if (S.hist.length > 80) S.hist.shift();
  marcarSucio(true);
}
function deshacer() {
  if (!S.hist.length) return;
  const d = JSON.parse(S.hist.pop());
  S.modelo.lineas = d.l; S.modelo.cantantes = d.c; if (d.h) { S.modelo.cabeceras = d.h; pintarDatos(); }
  $("esduo").checked = !!d.c;
  $("cant1").value = (d.c && d.c[0]) || ""; $("cant2").value = (d.c && d.c[1]) || "";
  ajustarDuo(); pintarLineas(); marcarSucio(true);
}
async function guardar() {
  if (!S.nombre || S.modelo.relativo) return;
  if (!S.modelo.lineas.length) { alert("La canción se quedaría sin ninguna frase. Deshaz el último cambio (Ctrl+Z) antes de guardar."); return; }
  const m = S.modelo;
  if ($("esduo").checked) m.cantantes = [$("cant1").value.trim() || "Voz 1", $("cant2").value.trim() || "Voz 2"];
  else { m.cantantes = null; m.lineas.forEach((l) => { l.voz = 1; }); }
  $("guardar").disabled = true;
  try {
    await api("/api/guardar", {c: S.nombre, modelo: m});
    S.hist = []; marcarSucio(false);
    $("estado").textContent = "Guardado ✓ " + new Date().toLocaleTimeString();
  } catch (e) { alert("No se ha podido guardar: " + e.message); }
  $("guardar").disabled = false;
}

// ---------- Líneas ----------
function pintarLineas() {
  const ol = $("lineas");
  ol.replaceChildren();
  S.modelo.lineas.forEach((l, i) => {
    const li = el("li", {className: "v" + l.voz});
    li.dataset.i = i;
    const num = el("span", {className: "num", textContent: i + 1, title: "Seleccionar (Mayús = rango)"});
    num.onclick = (ev) => seleccionar(i, ev.shiftKey);
    const rel = el("button", {className: "reloj", title: "Reproducir desde esta frase / pausar"});
    rel.dataset.t = reloj(t0(l)); rel.textContent = "▶ " + rel.dataset.t;
    rel.onclick = () => { const v = $("video"); if (S.activa === i) { v.paused ? v.play() : v.pause(); } else irA(t0(l)); };
    const voces = el("span", {className: "voces"});
    [["1", "Voz 1"], ["2", "Voz 2"], ["3", "Ambos"]].forEach(([v, n]) => {
      const b = el("button", {className: "b" + v + (l.voz == v ? " on" : ""), textContent: v == "3" ? "⇄" : v, title: nombreVoz(+v)});
      b.onclick = () => asignar([i], +v);
      voces.append(b);
    });
    const txt = el("input", {className: "texto", value: textoLinea(l), spellcheck: false});
    txt.onchange = () => corregirTexto(i, txt);
    txt.onfocus = () => { if (!$("video").paused) $("video").pause(); };
    const quitar = el("button", {className: "quitar", textContent: "🗑", title: "Quitar esta frase de la canción (no se pedirá cantarla; se puede deshacer con Ctrl+Z)"});
    quitar.onclick = () => quitarLineas([i]);
    li.append(num, rel, voces, txt, quitar);
    ol.append(li);
  });
  S.sel.forEach((i) => ol.children[i] && ol.children[i].classList.add("sel"));
  marcarActiva(S.activa, true);
  pintarMapa();
  actualizarNombresVoces();
}
function nombreVoz(v) {
  const n = (k) => ((S.modelo && S.modelo.cantantes && S.modelo.cantantes[k - 1]) || $("cant" + k).value.trim() || "Voz " + k);
  return v === 3 ? "Ambos (" + n(1) + " y " + n(2) + ")" : n(v);
}
function actualizarNombresVoces() {
  document.querySelectorAll("#lineas .voces button").forEach((b) => { b.title = nombreVoz(b.className.includes("b3") ? 3 : b.className.includes("b2") ? 2 : 1); });
  $("lg1").textContent = nombreVoz(1); $("lg2").textContent = nombreVoz(2);
  $("sel-v1").textContent = nombreVoz(1); $("sel-v2").textContent = nombreVoz(2);
}
function refrescarBotonesPlay() {
  const sonando = !$("video").paused;
  [...$("lineas").children].forEach((li, i) => { const b = li.querySelector(".reloj"); if (b) b.textContent = ((sonando && i === S.activa) ? "⏸ " : "▶ ") + b.dataset.t; });
}
function quitarLineas(indices) {
  if (!indices.length) return;
  if (indices.length > 1 && !confirm("Se quitarán " + indices.length + " frases de la canción: en ese tiempo no se pedirá cantar letra (el audio sigue sonando). Se puede deshacer con Ctrl+Z hasta que guardes. ¿Seguir?")) return;
  const pos = $("lineas").scrollTop;
  antesDeCambiar();
  const fuera = new Set(indices);
  S.modelo.lineas = S.modelo.lineas.filter((_, i) => !fuera.has(i));
  S.sel.clear(); S.ultimo = null; S.activa = -1;
  pintarLineas();
  actualizarSeleccion();
  $("lineas").scrollTop = pos;
}
function filaVoz(i) {
  const li = $("lineas").children[i];
  if (!li) return;
  const v = S.modelo.lineas[i].voz;
  li.className = li.className.replace(/\bv[123]\b/g, "").trim() + " v" + v;
  li.querySelectorAll(".voces button").forEach((b) => b.classList.toggle("on", b.className.includes("b" + v)));
}
function asignar(indices, voz) {
  if (!$("esduo").checked) return;
  const cambia = indices.filter((i) => S.modelo.lineas[i].voz !== voz);
  if (!cambia.length) return;
  antesDeCambiar();
  cambia.forEach((i) => { S.modelo.lineas[i].voz = voz; filaVoz(i); });
  pintarMapa();
}
async function corregirTexto(i, input) {
  const l = S.modelo.lineas[i];
  const nuevo = input.value.trim();
  if (nuevo === textoLinea(l)) return;
  if (!nuevo) { input.value = textoLinea(l); return; }
  try {
    const d = await api("/api/repartir", {notas: l.notas, texto: nuevo});
    antesDeCambiar();
    l.notas = d.notas;
    input.value = textoLinea(l);
    pintarMapa();
  } catch (e) { alert(e.message); input.value = textoLinea(l); }
}
function seleccionar(i, rango) {
  const ol = $("lineas");
  if (rango && S.ultimo !== null) {
    const [a, b] = [Math.min(S.ultimo, i), Math.max(S.ultimo, i)];
    for (let k = a; k <= b; k++) S.sel.add(k);
  } else if (S.sel.has(i)) S.sel.delete(i); else S.sel.add(i);
  S.ultimo = i;
  [...ol.children].forEach((li, k) => li.classList.toggle("sel", S.sel.has(k)));
  actualizarSeleccion();
}
function actualizarSeleccion() {
  $("seleccion").hidden = S.sel.size === 0;
  $("sel-voces").hidden = !$("esduo").checked;
  $("nsel").textContent = S.sel.size + (S.sel.size === 1 ? " frase seleccionada" : " frases seleccionadas");
}
document.querySelectorAll("#seleccion [data-voz]").forEach((b) => {
  b.onclick = () => { asignar([...S.sel], +b.dataset.voz); };
});
$("sel-borrar").onclick = () => quitarLineas([...S.sel].sort((x, y) => x - y));
$("sel-nada").onclick = () => { S.sel.clear(); S.ultimo = null; [...$("lineas").children].forEach((li) => li.classList.remove("sel")); actualizarSeleccion(); };


// ---------- Reproducción y karaoke ----------
function irA(t) { const v = $("video"); v.currentTime = Math.max(0, t - 0.5); v.play(); }
function indiceActivo(t) {
  const ls = S.modelo.lineas;
  let idx = -1;
  for (let i = 0; i < ls.length; i++) { if (t0(ls[i]) <= t + 0.03) idx = i; else break; }
  if (idx >= 0 && t > t1(ls[idx]) + 2.5) idx = -1;
  return idx;
}
function siguienteDe(t) {
  const ls = S.modelo.lineas;
  for (let i = 0; i < ls.length; i++) if (t0(ls[i]) > t + 0.03) return i;
  return -1;
}
function pintarFrase(cont, l, t) {
  cont.replaceChildren();
  if (!l) return;
  const c = "c" + l.voz;
  for (const n of l.notas) {
    const a = seg(n.ini), b = seg(n.ini + n.dur);
    const p = t === null ? 0 : Math.max(0, Math.min(1, (t - a) / Math.max(0.05, b - a)));
    const s = el("span", {className: "sil " + c, textContent: n.txt});
    s.style.setProperty("--p", (p * 100).toFixed(0) + "%");
    cont.append(s);
  }
}
function marcarActiva(idx, forzar) {
  const ol = $("lineas");
  if (idx === S.activa && !forzar) return;
  const ant = ol.children[S.activa];
  if (ant) ant.classList.remove("activa");
  S.activa = idx;
  refrescarBotonesPlay();
  const li = ol.children[idx];
  if (li) {
    li.classList.add("activa");
    const r = li.getBoundingClientRect();
    const caja = pantallaPequena.matches ? {top: $("fijo").getBoundingClientRect().bottom + 12, bottom: innerHeight - 20}
      : (() => { const b = $("lineas").getBoundingClientRect(); return {top: b.top + 8, bottom: b.bottom - 8}; })();
    if (!$("video").paused && (r.top < caja.top || r.bottom > caja.bottom)) li.scrollIntoView({block: "center", behavior: "smooth"});
  }
}
function actualizar() {
  if (!S.modelo || $("vista-editor").hidden) return;
  moverCabeza();
  const v = $("video"), t = v.currentTime;
  const idx = indiceActivo(t);
  marcarActiva(idx);
  const ls = S.modelo.lineas;
  pintarFrase($("actual"), idx >= 0 ? ls[idx] : null, t);
  const sig = siguienteDe(t);
  pintarFrase($("siguiente"), sig >= 0 && sig !== idx ? ls[sig] : null, null);
}
function bucle() { actualizar(); requestAnimationFrame(bucle); }
requestAnimationFrame(bucle);
$("velocidad").onchange = () => { $("video").playbackRate = parseFloat($("velocidad").value); };
$("video").onratechange = () => { $("velocidad").value = String($("video").playbackRate); };


// ---------- Mapa de la canción ----------
const NS = "http://www.w3.org/2000/svg";
function sv(tag, attrs) { const e = document.createElementNS(NS, tag); for (const k in attrs) e.setAttribute(k, attrs[k]); return e; }
function duracionMapa() {
  const ls = S.modelo.lineas;
  const fin = ls.length ? Math.max(...ls.map(t1)) : 0;
  const v = $("video").duration;
  return Math.max(isFinite(v) ? v : 0, fin + 5, 30);
}
function huecos() {
  const ls = [...S.modelo.lineas].sort((a, b) => t0(a) - t0(b));
  const out = [];
  let fin = null;
  for (const l of ls) {
    if (fin !== null && t0(l) - fin > 8) out.push([fin, t0(l)]);
    fin = Math.max(fin === null ? 0 : fin, t1(l));
  }
  return out;
}
function pintarMapa() {
  const m = $("mapa");
  m.replaceChildren();
  if (!S.modelo) return;
  const dur = duracionMapa(), X = (t) => (t / dur * 1000).toFixed(2);
  const duo = $("esduo").checked;
  const defs = sv("defs", {});
  const pat = sv("pattern", {id: "rayas", width: 8, height: 8, patternUnits: "userSpaceOnUse", patternTransform: "rotate(45)"});
  pat.append(sv("rect", {width: 8, height: 8, fill: "rgba(255,82,82,.18)"}), sv("rect", {width: 3, height: 8, fill: "#ff5252"}));
  defs.append(pat); m.append(defs);
  const ls = S.modelo.lineas;
  if (ls.length) {
    const a = Math.min(...ls.map(t0)), b = Math.max(...ls.map(t1));
    if (a > 3) m.append(sv("rect", {x: 0, y: 4, width: X(a), height: 38, fill: "rgba(255,255,255,.07)"}));
    if (dur - b > 3) m.append(sv("rect", {x: X(b), y: 4, width: X(dur - b), height: 38, fill: "rgba(255,255,255,.07)"}));
  }
  for (const [a, b] of huecos()) {
    const r = sv("rect", {x: X(a), y: 3, width: Math.max(4, X(b) - X(a)), height: 40, fill: "url(#rayas)", stroke: "#ff5252", "stroke-width": 1.2, rx: 3});
    r.style.cursor = "pointer";
    r.append(sv("title", {})); r.lastChild.textContent = "Hueco sin letra de " + reloj(a) + " a " + reloj(b) + " — clic para reconocer ese tramo";
    r.addEventListener("click", (e) => { e.stopPropagation(); marcarTramo(a + 0.3, b - 0.3); });
    m.append(r);
  }
  const col = {1: "#00e5ff", 2: "#ff4081", 3: "#ffd600"};
  for (const l of ls) {
    const x = +X(t0(l)), w = Math.max(2, X(t1(l)) - x);
    const [y, h] = !duo ? [8, 30] : l.voz === 1 ? [6, 16] : l.voz === 2 ? [24, 16] : [6, 34];
    m.append(sv("rect", {x, y, width: w, height: h, fill: col[l.voz] || col[1], rx: 2, opacity: .9}));
  }
  m.append(sv("line", {id: "cabeza", x1: 0, x2: 0, y1: 0, y2: 46, stroke: "#fff", "stroke-width": 2.5}));
}
function moverCabeza() {
  const c = document.getElementById("cabeza");
  if (!c) return;
  const x = ($("video").currentTime / duracionMapa() * 1000).toFixed(1);
  c.setAttribute("x1", x); c.setAttribute("x2", x);
}
// arrastrar la barra blanca (ratón o dedo): se mueve el vídeo mientras se arrastra
let arrastrando = false;
function irAlMapa(e) {
  const r = $("mapa").getBoundingClientRect();
  const t = Math.max(0, Math.min(1, (e.clientX - r.left) / r.width)) * duracionMapa();
  const v = $("video");
  if (v.fastSeek && arrastrando) v.fastSeek(t); else v.currentTime = t;
  moverCabeza();
}
$("mapa").addEventListener("pointerdown", (e) => { arrastrando = true; try { $("mapa").setPointerCapture(e.pointerId); } catch (er) { /* */ } irAlMapa(e); });
$("mapa").addEventListener("pointermove", (e) => { if (arrastrando) irAlMapa(e); });
["pointerup", "pointercancel", "lostpointercapture"].forEach((n) => $("mapa").addEventListener(n, () => { if (arrastrando) { arrastrando = false; $("video").currentTime = $("video").currentTime; } }));
function marcarTramo(a, b) {
  $("t-ini-v").value = Math.max(0, a).toFixed(1); $("t-fin-v").value = b.toFixed(1);
  const d = $("tramo"); d.open = true; d.scrollIntoView({behavior: "smooth", block: "center"});
  $("t-estado").textContent = "Tramo marcado: " + reloj(a) + " – " + reloj(b) + ". Pulsa «Reconocer».";
}
$("video").addEventListener("loadedmetadata", () => { if (S.modelo) pintarMapa(); });

// ---------- Colocación del editor: en el móvil, vídeo + frase + mapa fijos arriba; en el escritorio, la lista de frases a la derecha ----------
const pantallaPequena = matchMedia("(max-width: 1000px)");
function colocarBloques() {
  const k = $("karaoke"), s = $("seleccion"), der = $("col-der");
  if (pantallaPequena.matches) { $("reproductor").append(k); $("fijo").append(s); }
  else { der.insertBefore(k, der.firstChild); der.insertBefore(s, $("cab-letra")); }
}
pantallaPequena.addEventListener("change", colocarBloques);
colocarBloques();

// ---------- Progreso visual (barra animada, pasos y tiempo transcurrido) ----------
const FASES_TRAMO = [["cortar", "✂️", "Corte"], ["voz", "🎙️", "Voz"], ["modelo", "🧠", "Modelo"], ["transcribir", "✍️", "Letra"], ["revisar", "🔎", "Huecos"], ["tono", "🎼", "Tono"]];
const mmss = (ms) => { const s = Math.max(0, Math.round(ms / 1000)); return Math.floor(s / 60) + ":" + String(s % 60).padStart(2, "0"); };
function pintarProgreso(cont, progreso, inicio, fases, cpu, estimado) {
  const m = /^(\d+)\|(\w+)\|(.*)$/.exec(progreso || "");
  const pct = m ? +m[1] : null, fase = m ? m[2] : null, texto = m ? m[3] : (progreso || "En cola…");
  cont.replaceChildren();
  const caja = el("div", {className: "prog"});
  if (fases) {
    const pasos = el("div", {className: "prog-pasos"});
    const actual = fases.findIndex((f) => f[0] === fase);
    fases.forEach((f, i) => pasos.append(el("div", {className: "prog-paso" + (i < actual ? " hecha" : i === actual ? " ahora" : "")}, el("b", {textContent: i < actual ? "✅" : f[1]}), f[2])));
    caja.append(pasos);
  }
  const barra = el("div", {className: "prog-barra" + (pct === null ? " indeterminada" : "")}, el("i"));
  if (pct !== null) barra.firstChild.style.width = Math.max(4, pct) + "%";
  caja.append(barra, el("div", {className: "prog-texto"}, el("span", {textContent: texto}), el("span", {textContent: (pct !== null ? pct + " % · " : "") + "⏱ " + mmss(Date.now() - inicio)})));
  if (cpu !== undefined && cpu !== null) caja.append(el("div", {className: "prog-vida" + (cpu < 15 ? " baja" : "")}, cpu >= 15 ? "🟢 Trabajando: el servidor usa " + cpu + " % de CPU" : "🟡 CPU casi parada (" + cpu + " %): puede estar esperando un modelo o la red"));
  if (estimado) caja.append(el("div", {className: "prog-vida"}, "⏳ " + estimado + ". La barra solo avanza cuando termina cada trozo de ~30 s de audio, así que puede quedarse un rato en el mismo porcentaje."));
  cont.append(caja);
}

// Estimación orientativa (medida en el NAS de pruebas, con carga): segundos de espera por cada segundo de audio
function estimarTramo(segundos, calidad, modelo) {
  const pequeno = calidad === "rapida" && !modelo, grande = modelo === "large-v3";
  const remoto = S.ajustes && S.ajustes.remoto;
  const [a, b] = remoto ? [0.3, 1.5] : grande ? [20, 50] : pequeno ? [1.5, 4] : [4, 13];
  const m = (x) => Math.max(1, Math.round(x * segundos / 60));
  return (remoto ? "Estimado en el PC con tarjeta gráfica: " : "Estimado en este servidor sin tarjeta gráfica: ") + m(a) + "–" + m(b) + " min (más la carga del modelo)";
}

// ---------- Datos de la canción: título, artista, género, año, idioma y carátula ----------
const CAMPOS_DATOS = {"dt-titulo": "TITLE", "dt-artista": "ARTIST", "dt-genero": "GENRE", "dt-anio": "YEAR", "dt-idioma": "LANGUAGE"};
const cabecera = (k) => { const c = (S.modelo.cabeceras.find(([x]) => x === k) || [])[1]; return c === undefined ? "" : c; };
function ponerCabecera(k, v) {
  const c = S.modelo.cabeceras.find(([x]) => x === k);
  if (c) c[1] = v; else if (v) S.modelo.cabeceras.push([k, v]);
}
function pintarDatos() {
  if (!S.modelo) return;
  Object.entries(CAMPOS_DATOS).forEach(([id, k]) => { $(id).value = cabecera(k); });
  const img = $("dt-cover"), c = S.medios && S.medios.cover;
  img.hidden = !c; if (c) img.src = urlMedio(S.nombre, c) + "?v=" + (S.coverV || 0);
}
Object.entries(CAMPOS_DATOS).forEach(([id, k]) => {
  $(id).onchange = () => {
    let v = $(id).value.trim();
    if (k === "YEAR") { v = v.replace(/\D/g, "").slice(0, 4); $(id).value = v; }
    if (v === cabecera(k)) return;
    antesDeCambiar(); ponerCabecera(k, v);
    $("dt-estado").textContent = "Cambiado: se guarda con «Guardar» (Ctrl+S) y se deshace con Ctrl+Z.";
  };
});
async function aplicarCaratula(datos) {
  $("dt-estado").textContent = "⏳ Guardando la carátula…";
  try {
    const r = await api("/api/cancion/caratula", Object.assign({c: S.nombre}, datos));
    S.medios.cover = r.cover; S.coverV = Date.now(); ponerCabecera("COVER", r.cover); pintarDatos();
    $("dt-busqueda").hidden = true; $("dt-estado").textContent = "✅ Carátula cambiada (la anterior queda en las copias del servidor).";
    cargarLista().catch(() => {});
  } catch (e) { $("dt-estado").textContent = "⚠️ " + e.message; }
}
$("dt-buscar").onclick = async () => {
  const q = ($("dt-artista").value + " " + $("dt-titulo").value).trim(), caja = $("dt-busqueda");
  caja.hidden = false; caja.replaceChildren(el("p", {className: "nota", textContent: "🔍 Buscando «" + q + "» en Deezer…"}));
  try {
    const r = (await api("/api/caratulas/buscar?q=" + encodeURIComponent(q))).resultados;
    caja.replaceChildren(...(r.length ? r.map((x) => { const b = el("button", {type: "button", className: "dt-op", title: x.artista + " — " + x.album}, el("img", {src: x.mini, alt: "", loading: "lazy"}), el("small", {textContent: x.album})); b.onclick = () => aplicarCaratula({url: x.url}); return b; })
      : [el("p", {className: "nota", textContent: "No hay resultados: cambia el artista o el título y repite, o sube una imagen."})]));
  } catch (e) { caja.replaceChildren(el("p", {className: "nota", textContent: "⚠️ " + e.message})); }
};
$("dt-subir").onclick = () => $("dt-archivo").click();
$("dt-archivo").onchange = () => {
  const f = $("dt-archivo").files[0]; $("dt-archivo").value = "";
  if (!f) return;
  const url = URL.createObjectURL(f), im = new Image();
  im.onload = () => {                       // se reduce a 1000 px y se envía como JPG (carátulas ligeras para la tele)
    const k = Math.min(1, 1000 / Math.max(im.width, im.height)), c = document.createElement("canvas");
    c.width = Math.round(im.width * k); c.height = Math.round(im.height * k);
    c.getContext("2d").drawImage(im, 0, 0, c.width, c.height); URL.revokeObjectURL(url);
    aplicarCaratula({imagen: c.toDataURL("image/jpeg", 0.9)});
  };
  im.onerror = () => { $("dt-estado").textContent = "⚠️ No se ha podido leer esa imagen."; };
  im.src = url;
};

// ---------- Repartir las voces del dúo por el timbre (trabajo en el PC o en el servidor) ----------
async function repartirVoces(opciones) {
  const est = $("vz-estado"), auto = !!(opciones && opciones.auto), boton = $("vz-ir");
  const ord = S.modelo.lineas.map((_, i) => i).sort((a, b) => t0(S.modelo.lineas[a]) - t0(S.modelo.lineas[b]));
  if (ord.length < 6) { est.textContent = "Hacen falta al menos 6 frases para distinguir dos voces."; return null; }
  boton.disabled = true; est.textContent = "⏳ Enviando el trabajo…";
  try {
    const r = await api("/api/trabajos/voces", {c: S.nombre, frases: ord.map((i) => [t0(S.modelo.lineas[i]), t1(S.modelo.lineas[i])])});
    let t;
    for (;;) {
      await new Promise((ok) => setTimeout(ok, 1500));
      t = (await api("/api/trabajos")).find((x) => x.id === r.id);
      if (!t) throw new Error("el trabajo ha desaparecido");
      if (t.estado === "en curso" || t.estado === "en cola") { est.textContent = "⏳ " + (t.progreso || "en cola").replace(/^\d+\|\w+\|/, ""); continue; }
      break;
    }
    if (t.estado !== "hecho" || !t.resultado) throw new Error((t.progreso || t.estado).replace(/^\d+\|\w+\|/, ""));
    const res = t.resultado;
    if (!res.detectado) { est.textContent = "ℹ️ No se distinguen dos voces en esta canción (o una canta casi todo): no se ha tocado nada."; return {aplicado: false}; }
    if (!auto) antesDeCambiar();
    if (!S.modelo.cantantes) { S.modelo.cantantes = res.cantantes.slice(); $("esduo").checked = true; $("cant1").value = res.cantantes[0]; $("cant2").value = res.cantantes[1]; ajustarDuo(); }
    const cuenta = {1: 0, 2: 0, 3: 0};
    ord.forEach((i, k) => { const v = res.voces[k]; if ([1, 2, 3].includes(v)) { S.modelo.lineas[i].voz = v; cuenta[v]++; } });
    pintarLineas();
    est.textContent = "✅ Voces repartidas: " + nombreVoz(1) + " " + cuenta[1] + " frases · " + nombreVoz(2) + " " + cuenta[2] + " · ambos " + cuenta[3] + (res.con_instrumental ? "" : " · sin instrumental: menos fiable") + ". Revisa y guarda (Ctrl+Z deshace).";
    return {aplicado: true, cuenta};
  } catch (e) { est.textContent = "⚠️ " + e.message; return null; } finally { boton.disabled = false; }
}
$("vz-ir").onclick = () => repartirVoces();

// ---------- Afinar cuándo entra cada frase con la voz real ----------
async function afinarLineas(indices, opciones) {
  const est = $("af-estado"), auto = !!(opciones && opciones.auto);
  const ord = [...indices].filter((i) => S.modelo.lineas[i]).sort((a, b) => t0(S.modelo.lineas[a]) - t0(S.modelo.lineas[b]));
  if (!ord.length) { est.textContent = "No hay frases que afinar."; return null; }
  est.textContent = "⏳ Analizando la voz de la canción (unos segundos)…";
  let r;
  try { r = await api("/api/letra/afinar", {c: S.nombre, frases: ord.map((i) => [t0(S.modelo.lineas[i]), t1(S.modelo.lineas[i])])}); }
  catch (e) { est.textContent = "⚠️ " + e.message; return null; }
  if (!r.fiable) { est.textContent = "ℹ️ " + r.mensaje; return {cambiadas: 0, mensaje: r.mensaje}; }
  const bpm = parseFloat(String(S.modelo.bpm).replace(",", ".")) || 300, beatMs = 15000 / bpm;
  const cambios = ord.map((i, k) => [i, r.frases[k]]).filter(([, f]) => f && f.cambio);
  if (!cambios.length) { est.textContent = "✅ Todas las frases ya entran donde empieza la voz (" + ord.length + " revisadas)."; return {cambiadas: 0, revisadas: ord.length}; }
  if (!auto) antesDeCambiar();
  let suma = 0, mayor = 0;
  cambios.forEach(([i, f]) => {
    const l = S.modelo.lineas[i], a = t0(l), b = t1(l), k = b > a ? Math.max(0.3, Math.min(3, (f.b - f.a) / (b - a))) : 1, A = l.notas[0].ini;
    const nuevoA = Math.max(0, Math.round((f.a * 1000 - S.modelo.gap) / beatMs));
    l.notas.forEach((n) => { n.ini = Math.max(0, Math.round(nuevoA + (n.ini - A) * k)); if (Math.abs(k - 1) > 0.02) n.dur = Math.max(1, Math.round(n.dur * k)); });
    suma += Math.abs(f.a - a); mayor = Math.max(mayor, Math.abs(f.a - a));
  });
  S.modelo.lineas.sort((p, q) => t0(p) - t0(q)); pintarLineas();
  est.textContent = "✅ " + cambios.length + " de " + ord.length + " frases ajustadas a la voz (entrada: media " + (suma / cambios.length).toFixed(2) + " s, máx " + mayor.toFixed(2) + " s)" + (r.con_instrumental ? "" : " · sin instrumental: menos fiable") + ". Ctrl+Z deshace.";
  return {cambiadas: cambios.length, revisadas: ord.length, media: suma / cambios.length};
}
$("af-todas").onclick = () => afinarLineas(S.modelo.lineas.map((_, i) => i));
$("af-sel").onclick = () => { if (!S.sel.size) { $("af-estado").textContent = "Selecciona antes algunas frases (toca su número)."; return; } afinarLineas([...S.sel]); };

// ---------- Revisión ortográfica ----------
const PALABRA = /[\p{L}\p{M}'’]+(?:-[\p{L}\p{M}]+)*/gu;
S.orto = {};
function sospechosas() { return Object.keys(S.orto); }
function marcarOrtografia() {
  [...$("lineas").children].forEach((li, i) => {
    const l = S.modelo.lineas[i], malas = l ? (textoLinea(l).match(PALABRA) || []).filter((w) => S.orto[w]) : [];
    li.classList.toggle("orto", malas.length > 0);
    li.querySelector(".texto").title = malas.length ? "⚠️ Dudosas: " + malas.join(", ") : "";
  });
}
async function revisarOrtografia() {
  if (!S.modelo) return;
  const palabras = [...new Set(S.modelo.lineas.flatMap((l) => textoLinea(l).match(PALABRA) || []))];
  const idioma = $("or-idioma").value || cabecera("LANGUAGE") || "Español";
  $("or-estado").textContent = "⏳ Revisando " + palabras.length + " palabras…"; $("or-ir").disabled = true;
  try {
    const r = await api("/api/ortografia", {idioma, palabras});
    if (!r.idioma) { $("or-estado").textContent = "No hay diccionario para «" + idioma + "»: elige otro idioma arriba."; S.orto = {}; pintarOrto(); return; }
    S.orto = r.dudosas; pintarOrto();
    $("or-estado").textContent = sospechosas().length ? "⚠️ " + sospechosas().length + " palabras dudosas de " + palabras.length : "✅ No hay palabras dudosas (" + palabras.length + " revisadas).";
  } catch (e) { $("or-estado").textContent = "⚠️ " + e.message; } finally { $("or-ir").disabled = false; }
}
function pintarOrto() {
  const cont = $("or-lista"); cont.replaceChildren();
  sospechosas().forEach((w) => {
    const donde = S.modelo.lineas.map((l, i) => (textoLinea(l).match(PALABRA) || []).includes(w) ? i + 1 : null).filter(Boolean);
    const fila = el("div", {className: "or-fila"}, el("b", {textContent: w}), el("small", {textContent: " frase" + (donde.length > 1 ? "s " : " ") + donde.slice(0, 6).join(", ") + (donde.length > 6 ? "…" : "")}));
    S.orto[w].forEach((sug) => { const b = el("button", {type: "button", className: "or-sug", textContent: sug, title: "Cambiar «" + w + "» por «" + sug + "» en todas las frases"}); b.onclick = () => aplicarSugerencia(w, sug); fila.append(b); });
    const ir = el("button", {type: "button", textContent: "👁 Ver", title: "Ir a la primera frase"}); ir.onclick = () => { const li = $("lineas").children[donde[0] - 1]; if (li) { li.scrollIntoView({block: "center"}); irA(t0(S.modelo.lineas[donde[0] - 1])); } };
    const ok = el("button", {type: "button", textContent: "✔ Está bien", title: "No volver a marcarla en ninguna canción"}); ok.onclick = async () => { try { await api("/api/ortografia/ignorar", {palabra: w}); } catch (e) { /* */ } delete S.orto[w]; pintarOrto(); };
    fila.append(ir, ok); cont.append(fila);
  });
  marcarOrtografia();
}
async function aplicarSugerencia(mala, buena) {
  const esc = mala.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
  const re = new RegExp("(?<![\\p{L}\\p{M}'’-])" + esc + "(?![\\p{L}\\p{M}'’-])", "gu");
  const lis = [...$("lineas").children];
  for (let i = 0; i < S.modelo.lineas.length; i++) {
    const viejo = textoLinea(S.modelo.lineas[i]);
    if (!new RegExp(re.source, "u").test(viejo)) continue;
    const input = lis[i].querySelector(".texto");
    input.value = viejo.replace(re, (m) => (m[0] !== m[0].toLowerCase() && buena[0] === buena[0].toLowerCase() ? buena[0].toUpperCase() + buena.slice(1) : buena));
    await corregirTexto(i, input);
  }
  delete S.orto[mala]; pintarOrto();
  $("or-estado").textContent = "✅ «" + mala + "» → «" + buena + "». Revisa y guarda (Ctrl+Z deshace).";
}
$("or-ir").onclick = revisarOrtografia;

// ---------- Reconocer de nuevo un tramo ----------
function tiempoVideo() { return Math.round($("video").currentTime * 10) / 10; }
$("t-ini").onclick = () => { $("t-ini-v").value = tiempoVideo(); };
$("t-fin").onclick = () => { $("t-fin-v").value = tiempoVideo(); };
// Análisis de la letra pegada o subida: se limpia y se comprueba antes de alinearla
let temporizadorLetra = null;
async function analizarLetra() {
  const letra = $("t-letra").value.trim(), caja = $("t-letra-informe");
  if (!letra) { caja.hidden = true; return; }
  try {
    const r = await api("/api/letra/analizar", {c: S.nombre, letra, coros: $("t-coros").checked});
    caja.hidden = false; caja.replaceChildren(
      el("div", {textContent: (r.ok ? "📝 " + r.lineas + " frases · " + r.palabras + " palabras" : "⚠️ Letra vacía") + (r.parecido != null ? " · coincide un " + r.parecido + " % con la letra actual" : "")}),
      ...r.avisos.map((a) => el("div", {className: "av", textContent: (a.startsWith("🎤") ? "" : "⚠️ ") + a})));
    if (lrcVigente()) caja.append(el("div", {textContent: "⏱️ Trae los tiempos de la canción sincronizada (LRC): se usarán para colocar las frases que el audio no deje claras."}));
    if (r.ok && !r.avisos.length) caja.append(el("div", {textContent: "✅ Todo en orden: lista para alinear."}));
  } catch (e) { caja.hidden = false; caja.textContent = "⚠️ " + e.message; }
}
$("t-coros").onchange = analizarLetra;
$("t-letra").addEventListener("input", () => { clearTimeout(temporizadorLetra); temporizadorLetra = setTimeout(analizarLetra, 700); });
// Letra sincronizada (LRC) del resultado elegido: solo se usa si el texto del cuadro sigue siendo el de ese resultado
const norm = (t) => String(t || "").replace(/\s+/g, " ").trim().toLowerCase();
const lrcVigente = () => (S.lrcElegida && norm($("t-letra").value) === norm(S.lrcElegida.plain) ? S.lrcElegida.lrc : "");
// Buscador de letras en internet (LRCLIB): se elige un resultado y su letra pasa al cuadro, donde se analiza como cualquier otra
async function buscarLetra() {
  const caja = $("t-letra-res"), q = $("t-letra-q").value.trim() || (cabecera("ARTIST") + " " + cabecera("TITLE")).trim();
  if (!q) { caja.hidden = false; caja.textContent = "Escribe artista y título."; return; }
  $("t-letra-q").value = q; caja.hidden = false; caja.textContent = "🔎 Buscando «" + q + "»…";
  try {
    const dur = isFinite($("video").duration) ? Math.round($("video").duration) : 0;
    const r = (await api("/api/letra/buscar?q=" + encodeURIComponent(q) + "&t=" + dur)).resultados;
    if (!r.length) { caja.textContent = "No hay resultados: prueba con otro título o solo el título."; return; }
    caja.replaceChildren(...r.map((x) => {
      const b = el("button", {type: "button", className: "lr-op", title: x.letra.split("\n").slice(0, 4).join(" / ")},
        el("b", {textContent: x.artista + " — " + x.titulo}),
        el("small", {textContent: (x.album ? x.album + " · " : "") + reloj(x.duracion).replace(/\.\d$/, "") + (dur && Math.abs(x.duracion - dur) <= 3 ? " ✅ misma duración" : dur ? " (" + (x.duracion > dur ? "+" : "") + (x.duracion - dur) + " s)" : "") + (x.sincronizada ? " · con tiempos" : "")}));
      b.onclick = () => { S.lrcElegida = x.lrc ? {plain: x.letra, lrc: x.lrc} : null; $("t-letra").value = x.letra; caja.hidden = true; $("t-letra").scrollIntoView({block: "nearest"}); analizarLetra(); };
      return b;
    }));
  } catch (e) { caja.textContent = "⚠️ " + e.message; }
}
$("t-letra-buscar").onclick = buscarLetra;
$("t-letra-q").addEventListener("keydown", (e) => { if (e.key === "Enter") { e.preventDefault(); buscarLetra(); } });
$("t-letra-archivo").onclick = () => $("t-letra-file").click();
$("t-letra-file").onchange = async () => {
  const f = $("t-letra-file").files[0]; $("t-letra-file").value = "";
  if (!f) return;
  if (f.size > 200000) { alert("El archivo es demasiado grande para ser una letra."); return; }
  const b = await f.arrayBuffer();
  let t = new TextDecoder("utf-8").decode(b);
  if (t.includes("\ufffd")) t = new TextDecoder("windows-1252").decode(b);          // letras antiguas en ANSI
  $("t-letra").value = t.replace(/^\ufeff/, ""); $("t-letra-caja").open = true; analizarLetra();
};
$("t-toda").onclick = () => { $("t-ini-v").value = 0; $("t-fin-v").value = Math.round($("video").duration * 10) / 10 || ""; };
$("t-ir").onclick = async () => {
  const ini = parseFloat($("t-ini-v").value), fin = parseFloat($("t-fin-v").value);
  if (!(fin > ini)) { $("t-estado").textContent = "Marca un inicio y un fin (el fin debe ser mayor)."; return; }
  if (S.sucio && !confirm("Tienes cambios sin guardar. Se aplicarán sobre ellos, pero guarda antes si quieres poder volver atrás. ¿Seguir?")) return;
  try {
    const letra = $("t-letra").value.trim();
    const r = await api("/api/trabajos/tramo", {c: S.nombre, ini, fin, modelo: $("t-modelo").value, calidad: $("t-calidad").value, letra, coros: $("t-coros").checked, lrc: letra ? lrcVigente() : ""});
    S.tramo = {id: r.id, nombre: S.nombre, ini, fin, inicio: Date.now()};
    $("t-resultado").hidden = true; $("t-ir").disabled = true;
    S.tramo.estimado = estimarTramo(fin - ini, $("t-calidad").value, $("t-modelo").value);
    pintarProgreso($("t-estado"), "", S.tramo.inicio, FASES_TRAMO, null, S.tramo.estimado);
    vigilarTramo();
  } catch (e) { $("t-estado").textContent = e.message; }
};
async function vigilarTramo() {
  if (!S.tramo) return;
  const t = (await api("/api/trabajos")).find((x) => x.id === S.tramo.id);
  if (!t) return;
  if (t.estado === "en curso" || t.estado === "en cola") { pintarProgreso($("t-estado"), t.progreso, S.tramo.inicio, FASES_TRAMO, t.cpu, S.tramo.estimado); setTimeout(vigilarTramo, 1500); return; }
  $("t-estado").textContent = t.estado === "hecho" ? "✅ " + (t.progreso || "").replace(/^\d+\|\w+\|/, "") : (t.estado === "error" ? "⚠️ " : "") + (t.progreso || t.estado).replace(/^\d+\|\w+\|/, "");
  $("t-ir").disabled = false;
  if (t.estado !== "hecho" || !t.resultado) return;
  const res = t.resultado;
  S.tramo.resultado = res;
  $("t-resultado").hidden = !res.lineas.length;
  $("t-resumen").textContent = res.lineas.length ? res.lineas.length + (res.acierto != null ? " frases alineadas con tu letra entre " : " frases nuevas encontradas entre ") + reloj(res.ini) + " y " + reloj(res.fin)
    + (res.acierto != null ? " · " + res.acierto + " % de tus palabras coincide con lo que se oye" + (res.acierto < 50 ? " (poco: comprueba que es la letra de esta versión y el tramo)" : "") : "") : "";
  const ol = $("t-frases");
  ol.replaceChildren();
  res.lineas.forEach((l) => {
    const dudosa = l.coincide != null && l.coincide < 50;
    ol.append(el("li", {textContent: (dudosa ? "⚠️ " : "") + reloj(t0(l)) + "  " + textoLinea(l) + (l.coincide != null ? "  (" + l.coincide + " % oído)" : ""), className: dudosa ? "dudosa" : "", title: dudosa ? "Casi no se oye esta frase en el audio en ese punto: el tiempo es una estimación, revísalo" : ""}));
  });
  document.querySelectorAll("#t-resultado .aviso-pc").forEach((x) => x.remove());
  if (res.aviso) $("t-resumen").after(el("p", {className: "informe-letra aviso-pc", textContent: "ℹ️ " + res.aviso}));
  const lr = res.informe_letra && res.informe_letra.lrc;
  if (lr) $("t-resumen").textContent += " · ⏱️ " + lr.recolocadas + " frases colocadas con los tiempos del LRC (" + lr.ancladas + " casadas, desfase " + lr.desfase + " s)";
  const sin = res.lineas.filter((l) => l.coincide != null && l.coincide < 50).length;
  if (sin) $("t-resumen").textContent += " · ⚠️ " + sin + " frase" + (sin > 1 ? "s" : "") + " con el tiempo estimado (poco oído en el audio)";
}
$("t-aplicar").onclick = () => {
  const r = S.tramo && S.tramo.resultado;
  if (!r || S.tramo.nombre !== S.nombre) { alert("El resultado es de otra canción."); return; }
  antesDeCambiar();
  const quita = S.modelo.lineas.filter((l) => { const m = (t0(l) + t1(l)) / 2; return m >= r.ini && m <= r.fin; });
  const cuenta = {};
  quita.forEach((l) => { cuenta[l.voz] = (cuenta[l.voz] || 0) + 1; });
  const voz = +(Object.keys(cuenta).sort((a, b) => cuenta[b] - cuenta[a])[0] || 1);
  const duoLetra = Array.isArray(r.cantantes) && r.cantantes.length === 2;           // la letra traía los cantantes (encabezados o [Nombre]): cada frase con su voz
  if (duoLetra && !S.modelo.cantantes) { S.modelo.cantantes = r.cantantes.slice(); $("esduo").checked = true; $("cant1").value = r.cantantes[0]; $("cant2").value = r.cantantes[1]; ajustarDuo(); }
  S.modelo.lineas = S.modelo.lineas.filter((l) => !quita.includes(l)).concat(r.lineas.map((l) => { delete l.coincide; return Object.assign(l, {voz: duoLetra && [1, 2, 3].includes(l.voz) ? l.voz : (S.modelo.cantantes ? voz : 1)}); }));
  S.modelo.lineas.sort((a, b) => t0(a) - t0(b));
  pintarLineas();
  $("t-resultado").hidden = true; S.tramo.resultado = null;
  $("t-estado").textContent = "Aplicado: " + quita.length + " frases sustituidas por " + r.lineas.length + (duoLetra ? " (dúo: voces repartidas según la letra)" : "") + ". Revisando cuándo entra cada frase…";
  const nuevas = r.lineas.map((l) => S.modelo.lineas.indexOf(l)).filter((i) => i >= 0);
  afinarLineas(nuevas, {auto: true}).then(async (x) => {
    if ($("t-voces-auto").checked && !duoLetra) { $("t-estado").textContent = "Aplicado. Repartiendo las voces del dúo por el timbre…"; $("voces").open = true; await repartirVoces({auto: true}); }
    $("t-estado").textContent = "Aplicado: " + quita.length + " frases sustituidas por " + r.lineas.length + (duoLetra ? " (dúo: voces repartidas según la letra)" : "") + (x && x.cambiadas ? ". 🎯 Entradas ajustadas a la voz en " + x.cambiadas + " frases" : (x && x.mensaje ? ". " + x.mensaje : "")) + ". Revisa y guarda (Ctrl+Z deshace).";
  });
};


// ---------- Manejo con el dedo (tablet y móvil): barra inferior con botones grandes ----------
const tactil = matchMedia("(pointer: coarse)");
function dianaDedo() { return S.sel.size ? [...S.sel].sort((a, b) => a - b) : (S.activa >= 0 ? [S.activa] : []); }
function actualizarDedo() {
  const v = !!(S.modelo && tactil.matches && S.vista === "editor");
  $("dedo").hidden = !v; document.body.classList.toggle("con-dedo", v);
  if (!v) return;
  const d = dianaDedo();
  $("dd-estado").textContent = d.length ? (S.sel.size ? d.length + " frases seleccionadas" : "Frase " + (d[0] + 1) + " (la que suena)") : "Reproduce o toca una frase";
}
tactil.addEventListener && tactil.addEventListener("change", actualizarDedo);
setInterval(actualizarDedo, 400);
$("dd-play").onclick = () => { const v = $("video"); v.paused ? v.play() : v.pause(); };
function saltarFrase(paso) {
  const ls = S.modelo.lineas, i = Math.max(0, Math.min(ls.length - 1, (S.activa >= 0 ? S.activa : siguienteDe($("video").currentTime) - 1) + paso));
  if (ls[i]) { $("video").currentTime = Math.max(0, t0(ls[i]) - 0.2); $("video").play(); }
}
$("dd-ant").onclick = () => saltarFrase(-1); $("dd-sig").onclick = () => saltarFrase(1);
function empujarFrases(segundos) {            // mueve las frases de la diana (o la que suena) ±0,1 s, en pulsos enteros
  const d = dianaDedo(); if (!d.length) return;
  const pulsos = Math.round(segundos / (15 / (parseFloat(String(S.modelo.bpm).replace(",", ".")) || 300))) || (segundos > 0 ? 1 : -1);
  antesDeCambiar();
  d.forEach((i) => S.modelo.lineas[i].notas.forEach((n) => { n.ini = Math.max(0, n.ini + pulsos); }));
  S.modelo.lineas.sort((a, b) => t0(a) - t0(b)); pintarLineas();
}
$("dd-mas").onclick = () => empujarFrases(0.1); $("dd-menos").onclick = () => empujarFrases(-0.1);

// ---------- Controles ----------
$("esduo").onchange = () => {
  const duo = $("esduo").checked;
  if (!duo && S.modelo.lineas.some((l) => l.voz !== 1) && !confirm("Quitar el modo dúo dejará todas las frases con una sola voz. ¿Seguir?")) { $("esduo").checked = true; return; }
  antesDeCambiar();
  if (!duo) { S.modelo.lineas.forEach((l) => { l.voz = 1; }); S.modelo.cantantes = null; }
  else S.modelo.cantantes = [$("cant1").value.trim() || "Voz 1", $("cant2").value.trim() || "Voz 2"];
  ajustarDuo(); pintarLineas();
};
["cant1", "cant2"].forEach((id) => { $(id).onchange = () => { antesDeCambiar(); S.modelo.cantantes = [$("cant1").value.trim() || "Voz 1", $("cant2").value.trim() || "Voz 2"]; }; });
$("velocidad").onchange = () => { $("video").playbackRate = parseFloat($("velocidad").value); };
$("video").onratechange = () => { $("velocidad").value = String($("video").playbackRate); };
$("video").addEventListener("play", refrescarBotonesPlay);
$("video").addEventListener("pause", refrescarBotonesPlay);
["cant1", "cant2"].forEach((id) => $(id).addEventListener("input", actualizarNombresVoces));
$("btn-herr").onclick = () => $("herramientas").classList.toggle("abierta");
$("herr-cerrar").onclick = () => $("herramientas").classList.remove("abierta");
$("guardar").onclick = guardar;
$("deshacer").onclick = deshacer;
window.addEventListener("beforeunload", (e) => { if (S.sucio) { e.preventDefault(); e.returnValue = ""; } });
requestAnimationFrame(bucle);

document.addEventListener("keydown", (e) => {
  const ctrl = e.ctrlKey || e.metaKey;
  if (S.vista !== "editor") return;
  if (ctrl && e.key.toLowerCase() === "s") { e.preventDefault(); guardar(); return; }
  const campo = /^(INPUT|TEXTAREA|SELECT)$/.test(e.target.tagName) && e.target.type !== "checkbox";
  if (campo || !S.modelo) return;
  const v = $("video");
  if (ctrl && e.key.toLowerCase() === "z") { e.preventDefault(); deshacer(); return; }
  if (e.key === " " && e.target.tagName !== "BUTTON") { e.preventDefault(); v.paused ? v.play() : v.pause(); }
  else if (e.key === "ArrowLeft") { e.preventDefault(); v.currentTime = Math.max(0, v.currentTime - 2); }
  else if (e.key === "ArrowRight") { e.preventDefault(); v.currentTime += 2; }
  else if (["1", "2", "3"].includes(e.key) && $("esduo").checked) {
    e.preventDefault();
    const voz = +e.key;
    if ($("envivo").checked) {
      const idx = S.activa >= 0 ? S.activa : siguienteDe(v.currentTime);
      if (idx >= 0) asignar([idx], voz);
    } else if (S.sel.size) asignar([...S.sel], voz);
  }
});


// ---------- Claves de acceso (Face ID / huella) ----------
// Safari exige un gesto del usuario: el reto se pide ANTES del toque y navigator.credentials.* se llama sin ningún await previo.
const PK = {
  clave: "ultrastar_passkey_device", no: "ultrastar_passkey_no", login: null, reg: null,
  soporta() { return !!(window.PublicKeyCredential && navigator.credentials && window.isSecureContext); },
  id() { try { return localStorage.getItem(this.clave); } catch (e) { return null; } },
  marcar(v) { try { v ? localStorage.setItem(this.clave, v) : localStorage.removeItem(this.clave); } catch (e) { /* */ } },
  nunca() { try { return localStorage.getItem(this.no) === "1"; } catch (e) { return false; } },
};
const b64u = (buf) => { let s = ""; new Uint8Array(buf).forEach((x) => { s += String.fromCharCode(x); }); return btoa(s).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, ""); };
const deB64u = (s) => { const b = atob(s.replace(/-/g, "+").replace(/_/g, "/").padEnd(Math.ceil(s.length / 4) * 4, "=")); const u = new Uint8Array(b.length); for (let i = 0; i < b.length; i++) u[i] = b.charCodeAt(i); return u.buffer; };
function nombreDispositivo() {
  const ua = navigator.userAgent || "", tactil = (navigator.maxTouchPoints || 0) > 1;
  const d = /iPhone/.test(ua) ? "iPhone" : /iPad/.test(ua) || (/Macintosh/.test(ua) && tactil) ? "iPad" : /Android/.test(ua) ? "Android" : /Macintosh/.test(ua) ? "Mac" : /Windows/.test(ua) ? "Windows" : /Linux/.test(ua) ? "Linux" : "Dispositivo";
  const n = /Edg\//.test(ua) ? "Edge" : /OPR\/|Opera/.test(ua) ? "Opera" : /Firefox\//.test(ua) ? "Firefox" : /Chrome\/|CriOS/.test(ua) ? "Chrome" : /Safari\//.test(ua) ? "Safari" : "Navegador";
  return d + " · " + n;
}
const opcionesGet = (o) => Object.assign({}, o, {challenge: deB64u(o.challenge)});
const opcionesCreate = (o) => Object.assign({}, o, {challenge: deB64u(o.challenge), user: Object.assign({}, o.user, {id: deB64u(o.user.id)}),
  excludeCredentials: (o.excludeCredentials || []).map((c) => Object.assign({}, c, {id: deB64u(c.id)}))});
function credencialJSON(c) {
  const r = c.response, base = {id: c.id, rawId: b64u(c.rawId), type: c.type, clientExtensionResults: c.getClientExtensionResults ? c.getClientExtensionResults() : {}};
  if (r.attestationObject) return Object.assign(base, {response: {clientDataJSON: b64u(r.clientDataJSON), attestationObject: b64u(r.attestationObject), transports: r.getTransports ? r.getTransports() : []}});
  return Object.assign(base, {response: {clientDataJSON: b64u(r.clientDataJSON), authenticatorData: b64u(r.authenticatorData), signature: b64u(r.signature), userHandle: r.userHandle ? b64u(r.userHandle) : null}});
}
function estadoPK(msg) { $("pk-estado").textContent = msg || ""; }

// Pantalla de acceso: botón en color si el dispositivo ya tiene la clave; atenuado y con una línea que explica por qué si no.
async function prepararAccesoPK() {
  const b = $("pk-entrar");
  $("pk-bloque").hidden = AUTH.modo !== "acceso";
  b.disabled = true; PK.login = null;
  if (AUTH.modo !== "acceso") return;
  if (!PK.soporta()) { estadoPK(window.isSecureContext ? "Este navegador no admite claves de acceso." : "Las claves de acceso necesitan una conexión segura (https)."); return; }
  if (!PK.id()) { estadoPK("Face ID / huella no está activado en este dispositivo: actívalo después de entrar (Ajustes → Mi cuenta)."); return; }
  estadoPK("Preparando…");
  try { PK.login = await api("/api/passkeys/login/options", {}); } catch (e) { estadoPK("No se ha podido preparar el acceso con clave: " + e.message); return; }
  b.disabled = false; estadoPK("");
  if (!PK.auto) { PK.auto = true; entrarConClave(true); }          // con la clave activada se pide sola al abrir
}
function entrarConClave(auto) {
  const o = PK.login;
  if (!o) { estadoPK("Todavía no está listo; espera un momento."); return; }
  estadoPK("Esperando a Face ID / huella…");
  navigator.credentials.get({publicKey: opcionesGet(o.options)}).then(async (cred) => {
    PK.login = null;
    try {
      await api("/api/passkeys/login/verify", {challengeId: o.challengeId, response: credencialJSON(cred)});
      PK.marcar(cred.id);
      await entrar();
    } catch (e) {
      if (/no reconocida/i.test(e.message)) { PK.marcar(null); estadoPK("Esta clave ya no está en el servidor: entra con la contraseña y vuelve a activarla."); }
      else estadoPK("⚠️ " + e.message);
      prepararAccesoPK();
    }
  }).catch((e) => {
    estadoPK(e.name === "NotAllowedError" ? (auto ? "Pulsa el botón para entrar con Face ID / huella." : "Cancelado o sin respuesta del dispositivo.") : "⚠️ " + (e.message || e.name));
    PK.login = null; PK.auto = true; prepararAccesoPK();
  });
}
$("pk-entrar").onclick = () => entrarConClave(false);

// Registro de la clave de este dispositivo (desde la oferta tras entrar o desde Ajustes)
async function prepararRegistroPK() {
  if (!PK.soporta()) return;
  try { PK.reg = await api("/api/passkeys/register/options", {}); } catch (e) { PK.reg = null; }
}
function registrarClave(alTerminar) {
  const o = PK.reg;
  if (!o) { alTerminar(false, "Todavía no está listo; inténtalo de nuevo en un momento."); prepararRegistroPK(); return; }
  navigator.credentials.create({publicKey: opcionesCreate(o)}).then(async (cred) => {
    PK.reg = null;
    try {
      const r = await api("/api/passkeys/register/verify", {name: nombreDispositivo(), response: credencialJSON(cred)});
      PK.marcar(cred.id || r.id); alTerminar(true, "");
    } catch (e) { alTerminar(false, e.message); }
  }).catch((e) => {
    PK.reg = null;
    if (e.name === "InvalidStateError") { PK.marcar(PK.id() || "1"); alTerminar(true, ""); }        // este dispositivo ya tenía la clave
    else alTerminar(false, e.name === "NotAllowedError" ? "Cancelado o sin respuesta del dispositivo." : (e.message || e.name));
  });
}
async function ofrecerPK() {
  if (!PK.soporta() || PK.id() || PK.nunca()) return;
  await prepararRegistroPK();
  if (!PK.reg) return;
  $("pk-oferta-msg").textContent = ""; $("pk-oferta").hidden = false;
}
$("pk-oferta-si").onclick = () => registrarClave((ok, msg) => { if (ok) { $("pk-oferta").hidden = true; } else $("pk-oferta-msg").textContent = "⚠️ " + msg; });
$("pk-oferta-no").onclick = () => { $("pk-oferta").hidden = true; };
$("pk-oferta-nunca").onclick = () => { try { localStorage.setItem(PK.no, "1"); } catch (e) { /* */ } $("pk-oferta").hidden = true; };

// Ajustes → Mi cuenta: interruptor de este dispositivo y lista de los demás
async function pintarClavesAjustes() {
  const sw = $("pk-este"), msg = $("pk-este-msg"), cont = $("pk-otros");
  cont.replaceChildren();
  if (!PK.soporta()) { sw.disabled = true; sw.checked = false; msg.textContent = window.isSecureContext ? "Este navegador no admite claves de acceso." : "Las claves de acceso necesitan una conexión segura (https): abre la aplicación por su dirección https."; return; }
  let lista = [];
  try { lista = (await api("/api/passkeys")).passkeys; } catch (e) { return; }
  const mia = PK.id();
  if (mia && mia !== "1" && !lista.some((p) => p.id === mia)) { PK.marcar(null); }      // el servidor ya no la conoce
  sw.disabled = false; sw.checked = !!PK.id();
  msg.textContent = "Entra sin contraseña ni código con la clave de acceso de este dispositivo.";
  lista.filter((p) => p.id !== PK.id()).forEach((p) => {
    const b = el("button", {textContent: "🗑", title: "Eliminar esta clave"});
    b.onclick = async () => { if (!confirm("¿Eliminar la clave de «" + p.name + "»?")) return; try { await fetch("/api/passkeys/" + encodeURIComponent(p.id), {method: "DELETE"}); } catch (e) { /* */ } pintarClavesAjustes(); };
    cont.append(el("div", {className: "pk-disp"}, "📱 ", el("span", {textContent: p.name}), el("small", {textContent: p.lastUsed ? " · usada " + new Date(p.lastUsed * 1000).toLocaleDateString() : " · sin usar"}), el("span", {className: "espacio"}), b));
  });
  if (!PK.reg && !PK.id()) prepararRegistroPK();
}
$("pk-este").onchange = async () => {
  const sw = $("pk-este"), msg = $("pk-este-msg");
  if (sw.checked) {
    sw.disabled = true;
    registrarClave((ok, m) => { sw.disabled = false; sw.checked = ok; msg.textContent = ok ? "✅ Activada en este dispositivo." : "⚠️ " + m; pintarClavesAjustes(); });
  } else {
    const id = PK.id();
    if (id && id !== "1") { try { await fetch("/api/passkeys/" + encodeURIComponent(id), {method: "DELETE"}); } catch (e) { /* */ } }
    PK.marcar(null); msg.textContent = "Desactivada en este dispositivo."; pintarClavesAjustes();
  }
};

// ---------- Acceso ----------
const AUTH = {modo: "acceso", token2fa: null};
function modoAuth(modo, msg) {
  AUTH.modo = modo;
  $("auth-msg").textContent = msg || "";
  $("auth-correo-b").hidden = ["restablecer", "verificar", "2fa"].includes(modo);
  $("auth-clave-b").hidden = ["olvide", "reenviar", "verificar", "2fa"].includes(modo);
  $("auth-codigo-b").hidden = modo !== "2fa";
  $("auth-clave").autocomplete = modo === "registro" || modo === "restablecer" ? "new-password" : "current-password";
  $("auth-clave-t").textContent = modo === "restablecer" ? "🔑 Nueva contraseña" : "🔑 Contraseña";
  $("auth-enviar").textContent = {acceso: "Entrar", registro: "Crear cuenta", olvide: "Enviar enlace", reenviar: "Reenviar", restablecer: "Cambiar contraseña", "2fa": "Verificar", verificar: "Continuar"}[modo];
  $("auth-enviar").hidden = modo === "verificar";
  prepararAccesoPK();
}
function mostrarAcceso() { $("app").hidden = true; $("auth").hidden = false; if (!["registro", "restablecer", "verificar"].includes(AUTH.modo)) modoAuth("acceso", $("auth-msg").textContent); }
$("auth-modo-registro").onclick = (e) => { e.preventDefault(); modoAuth(AUTH.modo === "registro" ? "acceso" : "registro"); };
$("auth-modo-olvide").onclick = (e) => { e.preventDefault(); modoAuth("olvide"); };
$("auth-modo-reenviar").onclick = (e) => { e.preventDefault(); modoAuth("reenviar"); };
$("auth-form").onsubmit = async (e) => {
  e.preventDefault();
  const correo = $("auth-correo").value.trim(), clave = $("auth-clave").value;
  try {
    if (AUTH.modo === "acceso") {
      const r = await api("/api/auth/acceso", {correo, clave});
      if (r.requires2fa) { AUTH.token2fa = r.tokenTemporal; modoAuth("2fa", "Introduce el código de tu app autenticadora."); return; }
      await entrar();
    } else if (AUTH.modo === "2fa") {
      await api("/api/auth/acceso2fa", {token: AUTH.token2fa, codigo: $("auth-codigo").value});
      await entrar();
    } else if (AUTH.modo === "registro") {
      const r = await api("/api/auth/registro", {correo, clave});
      modoAuth("acceso", r.mensaje);
    } else if (AUTH.modo === "olvide") {
      await api("/api/auth/olvide", {correo});
      modoAuth("acceso", "Si la cuenta existe, te hemos enviado un enlace para cambiar la contraseña.");
    } else if (AUTH.modo === "reenviar") {
      await api("/api/auth/reenviar", {correo});
      modoAuth("acceso", "Si la cuenta existe y no está verificada, te hemos reenviado el enlace.");
    } else if (AUTH.modo === "restablecer") {
      await api("/api/auth/restablecer", {token: AUTH.token, nueva: clave});
      history.replaceState(null, "", location.pathname);
      modoAuth("acceso", "Contraseña cambiada. Ya puedes entrar.");
    }
  } catch (err) { $("auth-msg").textContent = err.message; }
};
$("salir").onclick = async () => { await api("/api/auth/salir", {}).catch(() => {}); location.reload(); };
async function entrar() {
  S.yo = await api("/api/yo");
  $("auth").hidden = true; $("app").hidden = false;
  $("quien").textContent = "👤 " + S.yo.correo;
  vista("inicio");
  sondearTrabajos();
  cargarCola(false);
  ofrecerPK();
}

// ---------- Puntos: comparativa entre cantantes (web + app de Android) ----------
S.periodo = "todo";
document.querySelectorAll("#pt-periodo button").forEach((b) => { b.onclick = () => { S.periodo = b.dataset.p; document.querySelectorAll("#pt-periodo button").forEach((x) => x.classList.toggle("sel", x === b)); cargarPuntos(); }; });
const COLORES_JUG = ["#00e5ff", "#ff4081", "#ffd600", "#69f0ae", "#ce93d8", "#ff9100", "#40c4ff", "#ff6e6e"];
// Canciones aconsejadas para la voz de un jugador (según el tono de lo que ya ha cantado; igual que en la app de Android)
async function abrirAconsejadas(jugador) {
  const lista = $("acon-lista"), resumen = $("acon-resumen");
  $("acon-tit").textContent = "🎯 Para " + Karaoke.avatarDe(jugador) + " " + jugador; $("acon-modal").hidden = false;
  resumen.textContent = "";
  lista.replaceChildren(el("div", {className: "cola-vacia", textContent: "Buscando canciones que vayan con su voz…"}));
  let r;
  try { r = await api("/api/karaoke/aconsejadas?j=" + encodeURIComponent(jugador)); } catch (e) { lista.replaceChildren(el("div", {className: "cola-vacia", textContent: "⚠️ " + e.message})); return; }
  if (r.centro === null) { lista.replaceChildren(el("div", {className: "cola-vacia", textContent: "Todavía no sé su tono de voz: hacen falta al menos 2 canciones distintas cantadas."})); return; }
  resumen.textContent = "Su voz ronda el tono " + r.centro + " (según lo que ha cantado). " + r.total + " canciones le van a la medida" + (r.total > r.canciones.length ? " (las " + r.canciones.length + " más ajustadas)" : "") + ".";
  if (!r.canciones.length) { lista.replaceChildren(el("div", {className: "cola-vacia", textContent: "No hay canciones dentro de su rango."})); return; }
  lista.replaceChildren(...r.canciones.map((x) => {
    const img = x.cover ? el("img", {src: urlMedio(x.nombre, x.cover), alt: "", loading: "lazy"}) : el("div", {className: "sin", textContent: "🎤"});
    const ir = el("button", {className: "principal", textContent: "🎤 Cantar"});
    ir.onclick = () => { try { localStorage.setItem("ek_kar_u1", jugador); } catch (e) { /* */ } $("acon-modal").hidden = true; S.modo = "karaoke"; Karaoke.preparar(x.nombre); };
    const nota = (x.dif === 0 ? "a su medida" : x.dif > 0 ? "algo aguda (+" + x.dif + ")" : "algo grave (" + x.dif + ")") + (x.duo ? " · dúo: su voz sería la " + x.voz : "") + (x.cantada ? " · ya la ha cantado" : " · aún sin cantar");
    return el("div", {className: "cola-item"}, img, el("div", {}, el("div", {className: "t", textContent: (x.artista ? x.artista + " — " : "") + x.titulo}), el("div", {className: "a", textContent: nota})), ir);
  }));
}
$("acon-cerrar").onclick = () => { $("acon-modal").hidden = true; };
// Partidas de un jugador: las de 0 puntos no cuentan en las medias y cualquiera se puede anular a mano (o restaurar)
async function abrirPartidas(jugador) {
  const lista = $("part-lista");
  $("part-tit").textContent = "🧮 Partidas de " + Karaoke.avatarDe(jugador) + " " + jugador; $("part-modal").hidden = false;
  let r;
  try { r = (await api("/api/karaoke/partidas?j=" + encodeURIComponent(jugador))).partidas; } catch (e) { lista.textContent = "⚠️ " + e.message; return; }
  if (!r.length) { lista.replaceChildren(el("div", {className: "cola-vacia", textContent: "Sin partidas."})); return; }
  lista.replaceChildren(...r.map((p) => {
    const cuenta = !p.cero && !p.anulada;
    const b = p.cero ? el("span", {className: "nota", textContent: "0 puntos: no cuenta"})
      : el("button", {textContent: p.anulada ? "↩ Restaurar" : "🚫 Anular", title: p.anulada ? "Volver a contarla en las medias" : "Que no cuente en las medias"});
    if (!p.cero) b.onclick = async () => { await api("/api/karaoke/anular", {clave: p.clave, anular: !p.anulada}); abrirPartidas(jugador); cargarPuntos(); };
    return el("div", {className: "cola-item" + (cuenta ? "" : " anulada")}, el("div", {className: "sin", textContent: cuenta ? "🎤" : "🚫"}),
      el("div", {}, el("div", {className: "t", textContent: p.titulo}), el("div", {className: "a", textContent: p.puntos + " puntos · " + new Date(p.fecha * 1000).toLocaleString() + (p.cantante ? " · 🎤 " + p.cantante : "") + (p.anulada ? " · anulada a mano" : "")})), b);
  }));
}
$("part-cerrar").onclick = () => { $("part-modal").hidden = true; };
async function cargarPuntos() {
  let d;
  try { d = await api("/api/karaoke/puntos?p=" + S.periodo); } catch (e) { return; }
  const cont = $("pt-jugadores"), top = $("pt-top");
  cont.replaceChildren(); top.replaceChildren();
  $("pt-total").textContent = d.total ? d.total + " actuaciones · " + d.jugadores.length + " cantantes" : "";
  if (!d.jugadores.length) cont.append(el("p", {className: "estado", textContent: "Todavía no hay puntuaciones en este periodo. ¡A cantar! 🎤"}));
  d.jugadores.forEach((j, i) => {
    const color = Karaoke.colorJugador(j.nombre);                  // el mismo color que en la app de Android
    const barra = el("i"); barra.style.width = Math.max(3, j.media / 100) + "%"; barra.style.background = color;
    const detalle = el("div", {className: "pt-detalle", hidden: true}, ...j.mejores.map((m) => el("div", {className: "pt-fila"}, el("span", {textContent: m.titulo + (m.cantante ? " (" + m.cantante + ")" : "")}), el("b", {textContent: m.puntos}))));
    const tarjeta = el("div", {className: "pt-jug"},
      el("div", {className: "pt-cab"}, el("div", {className: "pt-avatar", textContent: Karaoke.avatarDe(j.nombre || "?"), style: "background:" + color}),
        el("div", {className: "pt-nombre"}, el("b", {textContent: (i === 0 ? "🥇 " : i === 1 ? "🥈 " : i === 2 ? "🥉 " : "") + j.nombre}),
          el("small", {textContent: j.veces + (j.veces === 1 ? " canción cantada" : " canciones cantadas") + " · " + j.distintas + " distintas"})),
        el("div", {className: "pt-media"}, el("b", {textContent: j.media}), el("small", {textContent: "media"}))),
      el("div", {className: "pt-barra"}, barra),
      el("div", {className: "pt-mejor", textContent: "🏆 Mejor: " + j.mejor.puntos + " · " + j.mejor.titulo + (j.mejor.cantante ? " (" + j.mejor.cantante + ")" : "")}),
      el("button", {type: "button", className: "pt-acon", textContent: "🧮 Partidas y medias", title: "Ver sus partidas y anular las que no deban contar en la media",
        onclick: (ev) => { ev.stopPropagation(); abrirPartidas(j.nombre); }}),
      el("button", {type: "button", className: "pt-acon", textContent: "🎯 Canciones aconsejadas", title: "Canciones que van con el tono de voz de " + j.nombre,
        onclick: (ev) => { ev.stopPropagation(); abrirAconsejadas(j.nombre); }}),
      el("div", {className: "pt-mejor", textContent: "🔥 Racha: " + (j.racha_actual ? j.racha_actual + " días seguidos ahora · " : "") + "mejor " + j.racha + (j.racha === 1 ? " día" : " días")}),
      el("div", {className: "pt-logros"}, ...j.logros.map((l) => el("span", {textContent: l}))), detalle);
    tarjeta.onclick = () => { detalle.hidden = !detalle.hidden; };
    cont.append(tarjeta);
  });
  d.top.forEach((p) => top.append(el("li", {}, el("b", {textContent: p.puntos}), " · " + p.jugador + (p.cantante ? " (" + p.cantante + ")" : "") + " — " + p.titulo + " ", el("small", {textContent: new Date(p.fecha * 1000).toLocaleDateString()}))));
}

// ---------- Descargas y trabajos ----------
document.querySelectorAll("#d-modo button").forEach((b) => { b.onclick = () => document.querySelectorAll("#d-modo button").forEach((x) => x.classList.toggle("sel", x === b)); });
$("d-ir").onclick = async () => {
  try {
    await api("/api/trabajos/descargar", {url: $("d-url").value, modo: document.querySelector("#d-modo .sel").dataset.m});
    $("d-url").value = ""; $("d-msg").textContent = "✅ En cola. Puedes seguir usando el editor.";
    pintarTrabajos();
  } catch (e) { $("d-msg").textContent = "⚠️ " + e.message; }
};
const ICONOS = {descarga: "⬇️", procesar: "⚙️", tramo: "🔍", instalar: "🧰"};
async function pintarTrabajos() {
  const ts = await api("/api/trabajos");
  const activos = ts.filter((t) => t.estado === "en cola" || t.estado === "en curso").length;
  $("n-trabajos").hidden = !activos; $("n-trabajos").textContent = activos; $("n-trabajos2").hidden = !activos; $("n-trabajos2").textContent = activos; $("n-trabajos").title = activos + (activos === 1 ? " trabajo en curso (míralo en Descargas)" : " trabajos en curso (míralos en Descargas)");
  if (S.vista !== "descargas") return;
  const cont = $("trabajos");
  cont.replaceChildren();
  if (!ts.length) cont.append(el("p", {className: "estado", textContent: "Aún no hay trabajos."}));
  for (const t of ts) {
    const clase = t.estado.replace(" ", "");
    const info = el("div", {}, el("div", {className: "tt", textContent: t.titulo}), el("div", {className: "pg", textContent: (t.progreso || "").replace(/^\d+\|\w+\|/, "")}));
    if (t.estado === "en curso") { const mp = /^(\d+)\|/.exec(t.progreso || "") || / (\d+) %/.exec(t.progreso || ""); const b = el("div", {className: "prog-barra" + (mp ? "" : " indeterminada")}, el("i")); if (mp) b.firstChild.style.width = Math.max(4, +mp[1]) + "%"; info.append(b); }
    const der = el("div", {}, el("span", {className: "chip " + clase, textContent: t.estado}));
    if (t.estado === "en cola" || t.estado === "en curso") {
      const b = el("button", {textContent: "✕", title: "Cancelar"});
      b.onclick = async () => { await api("/api/trabajos/cancelar", {id: t.id}); pintarTrabajos(); };
      der.append(" ", b);
    }
    cont.append(el("div", {className: "trabajo " + clase}, el("div", {className: "ic", textContent: ICONOS[t.tipo] || "📦"}), info, der));
  }
}
async function sondearTrabajos() {
  try { if (!$("app").hidden) await pintarTrabajos(); } catch (e) { /* sin sesión */ }
  setTimeout(sondearTrabajos, 4000);
}

// ---------- Selector de carpetas ----------
function elegirCarpeta(inicial, titulo) {
  return new Promise((resolver) => {
    const modal = $("modal");
    let actual = null;
    const cerrar = (v) => { modal.hidden = true; resolver(v); };
    async function ir(ruta) {
      try {
        const d = await api("/api/explorar?ruta=" + encodeURIComponent(ruta || ""));
        actual = d;
        $("m-ruta").textContent = "📍 " + d.ruta;
        const ul = $("m-lista");
        ul.replaceChildren();
        if (d.padre) { const li = el("li", {textContent: "⬆️ Subir", tabIndex: 0}); li.onclick = () => ir(d.padre); ul.append(li); }
        for (const n of d.carpetas) { const li = el("li", {tabIndex: 0}, "📁 " + n); li.onclick = () => ir(d.ruta + "/" + n); ul.append(li); }
        if (!d.carpetas.length) ul.append(el("li", {textContent: "(sin subcarpetas)", style: "cursor:default;opacity:.6"}));
        $("m-elegir").disabled = !d.escribible;
        $("m-elegir").title = d.escribible ? "" : "No se puede escribir en esta carpeta";
      } catch (e) { alert(e.message); }
    }
    $("m-titulo").textContent = titulo || "📂 Elegir carpeta";
    $("m-cerrar").onclick = () => cerrar(null);
    $("m-elegir").onclick = () => cerrar(actual.ruta);
    $("m-nueva").onclick = async () => {
      const n = prompt("Nombre de la carpeta nueva:");
      if (!n) return;
      try { actual = await api("/api/explorar/crear", {ruta: actual.ruta, nombre: n}); ir(actual.ruta); } catch (e) { alert(e.message); }
    };
    modal.hidden = false;
    ir(inicial);
  });
}


// ---------- Cola de canciones por editar (las marca quien canta en el modo karaoke) ----------
S.cola = {pendientes: [], hechas: []}; S.colaConocidas = null;
function toast(texto) {
  const t = el("div", {className: "toast", textContent: texto}); document.body.append(t); setTimeout(() => t.remove(), 6000);
}
async function cargarCola(avisar) {
  let d;
  try { d = await api("/api/cola"); } catch (e) { return; }
  S.cola = d;
  const ids = new Set(d.pendientes.map((p) => p.id));
  if (avisar && S.colaConocidas) {
    d.pendientes.filter((p) => !S.colaConocidas.has(p.id)).forEach((p) => {
      const msg = "📝 «" + (p.titulo || p.cancion) + "» marcada para editar por " + p.marcada_por;
      toast(msg);
      try { if ("Notification" in window && Notification.permission === "granted") new Notification("UltraStar Editor Karaoke", {body: msg, icon: "/iconos/icon-192.png"}); } catch (e) { /* */ }
    });
  }
  S.colaConocidas = ids;
  const n = d.pendientes.length;
  $("campana").hidden = false; $("n-cola").textContent = n; $("n-cola").hidden = !n;
  $("ini-cola").hidden = !n; $("ini-cola").textContent = "📝 " + n + (n === 1 ? " canción por editar" : " canciones por editar");
  if (!$("cola-modal").hidden) pintarCola();
  avisoColaEnEditor();
}
function pintarCola() {
  const cont = $("cola-lista");
  cont.replaceChildren();
  if (!S.cola.pendientes.length) cont.append(el("div", {className: "cola-vacia", textContent: "🎉 No hay canciones pendientes de editar."}));
  const porNombre = Object.fromEntries(S.lista.map((c) => [c.nombre, c]));
  S.cola.pendientes.forEach((p) => {
    const info = porNombre[p.cancion];
    const img = info && info.cover ? el("img", {src: urlMedio(p.cancion, info.cover), alt: ""}) : el("div", {className: "sin", textContent: "🎤"});
    const abrirB = el("button", {className: "principal", textContent: "✏️ Editar"});
    abrirB.onclick = () => { $("cola-modal").hidden = true; S.modo = "editor"; abrir(p.cancion); };
    const hecho = el("button", {textContent: "✔", title: "Ya está arreglada: quitar de la cola"});
    hecho.onclick = async () => { await api("/api/cola/resolver", {id: p.id}); cargarCola(false); };
    cont.append(el("div", {className: "cola-item"}, img,
      el("div", {}, el("div", {className: "t", textContent: p.titulo || p.cancion}), el("div", {className: "a", textContent: p.artista + " · marcada por " + p.marcada_por + " · " + new Date(p.fecha * 1000).toLocaleDateString()}), p.nota ? el("div", {className: "n", textContent: "💬 " + p.nota}) : ""),
      el("div", {style: "display:flex;gap:6px"}, abrirB, hecho)));
  });
  $("cola-notif").hidden = !("Notification" in window) || Notification.permission === "granted";
}
$("campana").onclick = () => { $("cola-modal").hidden = false; pintarCola(); };
$("cola-cerrar").onclick = () => { $("cola-modal").hidden = true; };
$("cola-notif").onclick = async () => { try { await Notification.requestPermission(); } catch (e) { /* */ } pintarCola(); };
function avisoColaEnEditor() {
  const p = S.nombre && S.cola.pendientes.find((x) => x.cancion === S.nombre);
  $("aviso-cola").hidden = !p;
  if (p) { $("ac-nota").textContent = p.nota ? "— " + p.nota : "(por " + p.marcada_por + ")"; $("ac-listo").onclick = async () => { await api("/api/cola/resolver", {id: p.id}); cargarCola(false); }; }
}
setInterval(() => { if (!$("app").hidden) cargarCola(true); }, 30000);

// ---------- Cola de revisión automática ----------
S.rev = {pendientes: [], total: 0, revisadas: 0}; S.revSaltadas = new Set();
async function cargarRevision() {
  try { S.rev = await api("/api/revision"); } catch (e) { return; }
  avisoRevision();
  if (!$("rev-modal").hidden) pintarRevision();
}
function siguienteRevision() { return S.rev.pendientes.find((p) => p.nombre !== S.nombre && !S.revSaltadas.has(p.nombre)); }
function irASiguienteRevision() {
  const p = siguienteRevision();
  if (!p) { alert(S.rev.pendientes.length ? "Has visto ya todas las pendientes de esta sesión." : "🎉 No queda ninguna canción con problemas por revisar."); return; }
  if (S.sucio && !confirm("Hay cambios sin guardar. ¿Descartarlos?")) return;
  S.sucio = false; $("rev-modal").hidden = true; S.modo = "editor"; abrir(p.nombre);
}
function avisoRevision() {
  const p = S.nombre && S.rev.pendientes.find((x) => x.nombre === S.nombre);
  $("aviso-rev").hidden = !p;
  if (p) $("ar-motivos").textContent = "— " + p.motivos.join(" · ");
}
function pintarRevision() {
  const cont = $("rev-lista"); cont.replaceChildren();
  $("rev-resumen").textContent = S.rev.con_problemas + " de " + S.rev.total + " canciones con algo que repasar · " + S.rev.revisadas + " ya revisadas" + (S.rev.con_problemas > S.rev.pendientes.length ? " (se muestran las " + S.rev.pendientes.length + " más urgentes)" : "");
  if (!S.rev.pendientes.length) cont.append(el("div", {className: "cola-vacia", textContent: "🎉 No hay canciones con problemas por revisar."}));
  S.rev.pendientes.forEach((p) => {
    const img = p.cover ? el("img", {src: urlMedio(p.nombre, p.cover), alt: "", loading: "lazy"}) : el("div", {className: "sin", textContent: "🎤"});
    const ir = el("button", {className: "principal", textContent: "✏️ Revisar"});
    ir.onclick = () => { if (S.sucio && !confirm("Hay cambios sin guardar. ¿Descartarlos?")) return; S.sucio = false; $("rev-modal").hidden = true; S.modo = "editor"; abrir(p.nombre); };
    const ok = el("button", {textContent: "✔", title: "Ya está revisada: quitar de la cola"});
    ok.onclick = async () => { await api("/api/revision/marcar", {c: p.nombre}); cargarRevision(); };
    cont.append(el("div", {className: "cola-item"}, img, el("div", {}, el("div", {className: "t", textContent: (p.artista ? p.artista + " — " : "") + p.titulo}),
      el("div", {className: "a", textContent: p.puntos + " puntos"}), el("div", {className: "n", textContent: p.motivos.join(" · ")})), el("div", {style: "display:flex;gap:6px"}, ir, ok)));
  });
}
$("f-revision").onclick = async () => { $("rev-modal").hidden = false; await cargarRevision(); pintarRevision(); };
$("rev-cerrar").onclick = () => { $("rev-modal").hidden = true; };
$("rev-siguiente").onclick = irASiguienteRevision;
$("ar-hecha").onclick = async () => { try { await api("/api/revision/marcar", {c: S.nombre}); } catch (e) { alert(e.message); return; } await cargarRevision(); irASiguienteRevision(); };
$("ar-saltar").onclick = () => { S.revSaltadas.add(S.nombre); irASiguienteRevision(); };

// ---------- Ajustes ----------
async function cargarAjustes() {
  const d = await api("/api/ajustes");
  const a = S.ajustes = d.ajustes;
  $("a-descargas").value = a.descargas; $("a-canciones").value = a.canciones; $("a-biblioteca").textContent = d.biblioteca;
  $("a-procesar").checked = a.procesar; $("a-remoto").checked = a.remoto; $("a-idioma").value = a.idioma; $("a-modelo").value = a.modelo; $("a-quitar").checked = a.quitar_de_lista;
  const h = d.herramientas;
  $("h-estado").textContent = h.listo ? "✅ instaladas" + (h.externo ? " (entorno externo)" : "") : "⬜ sin instalar";
  $("h-instalar").hidden = h.listo;
  const y = d.youtube;
  $("y-estado").textContent = !y.credenciales ? "⬜ sin credenciales" : (y.autorizado ? "✅ autorizado" : "🟡 falta autorizar");
  $("c-correo").textContent = "👤 " + S.yo.correo;
  $("c-2fa-estado").textContent = S.yo.totp ? "🛡️ Activada" : "Desactivada";
  $("c-2fa-activar").hidden = S.yo.totp; $("c-2fa-quitar").hidden = !S.yo.totp;
  $("admin").hidden = !d.admin;
  pintarClavesAjustes();
  api("/api/video/pendientes").then((v) => {
    $("v-estado").textContent = v.pendientes ? "⏳ " + v.pendientes + " de " + v.total + " con vídeo antiguo" : "✅ todos listos (" + v.total + ")";
    $("v-convertir").hidden = !v.pendientes; $("v-convertir").disabled = !a.remoto;
    $("v-convertir").title = a.remoto ? "Prepara en el PC los vídeos antiguos (AVI…) que el navegador no reproduce; el original no se toca" : "Activa antes «Usar el PC» y guarda los ajustes";
  }).catch(() => {});
  if (d.admin) { $("ad-registro").checked = d.admin.registro_abierto; $("ad-usuarios").textContent = d.admin.usuarios.join(", "); }
}
$("a-canciones-b").onclick = async () => { const r = await elegirCarpeta($("a-canciones").value, "🎵 Carpeta de canciones"); if (r) $("a-canciones").value = r; };
$("a-descargas-b").onclick = async () => { const r = await elegirCarpeta($("a-descargas").value, "⬇️ Carpeta de descargas"); if (r) $("a-descargas").value = r; };
$("v-convertir").onclick = async () => {
  try { await api("/api/video/biblioteca", {}); vista("descargas"); } catch (e) { alert(e.message); }
};
$("a-guardar").onclick = async () => {
  try {
    await api("/api/ajustes", {descargas: $("a-descargas").value, canciones: $("a-canciones").value, procesar: $("a-procesar").checked, remoto: $("a-remoto").checked,
      idioma: $("a-idioma").value, modelo: $("a-modelo").value, quitar_de_lista: $("a-quitar").checked});
    $("a-msg").textContent = "✅ Guardado";
    S.ajustes = (await api("/api/ajustes")).ajustes;
  } catch (e) { $("a-msg").textContent = "⚠️ " + e.message; }
};
$("h-instalar").onclick = async () => {
  try { await api("/api/herramientas/instalar", {}); vista("descargas"); } catch (e) { alert(e.message); }
};
async function accionYT(ruta, datos) { try { return await api(ruta, datos); } catch (e) { alert(e.message); return null; } }
$("y-subir").onclick = async () => {
  const f = $("y-fichero").files[0];
  if (!f) { alert("Elige primero el fichero JSON."); return; }
  if (await accionYT("/api/youtube/credenciales", {json: await f.text()})) cargarAjustes();
};
$("y-enlace").onclick = async () => {
  const r = await accionYT("/api/youtube/enlace", {});
  if (!r) return;
  const caja = $("y-enlace-v");
  caja.hidden = false; caja.replaceChildren(el("a", {href: r.enlace, target: "_blank", rel: "noopener", textContent: "🔗 Abrir la autorización de Google"}));
};
$("y-canjear").onclick = async () => { if (await accionYT("/api/youtube/canjear", {entrada: $("y-pegar").value})) { $("y-pegar").value = ""; cargarAjustes(); } };
$("y-quitar").onclick = async () => { if (confirm("¿Quitar las credenciales y la autorización de YouTube de este servidor?") && await accionYT("/api/youtube/quitar", {})) cargarAjustes(); };
$("c-cambiar").onclick = async () => {
  try { await api("/api/auth/cambiar", {actual: $("c-actual").value, nueva: $("c-nueva").value}); $("c-msg").textContent = "✅ Contraseña cambiada"; $("c-actual").value = $("c-nueva").value = ""; } catch (e) { $("c-msg").textContent = "⚠️ " + e.message; }
};
$("c-2fa-activar").onclick = async () => {
  try {
    const r = await api("/api/2fa/preparar", {});
    $("c-qr").innerHTML = r.qr_svg; $("c-secreto").textContent = r.secreto; $("c-2fa-pasos").hidden = false; $("c-2fa-ok").hidden = false; $("c-2fa-activar").hidden = true;
  } catch (e) { $("c-msg").textContent = "⚠️ " + e.message; }
};
$("c-2fa-ok").onclick = async () => {
  try { await api("/api/2fa/confirmar", {codigo: $("c-2fa-codigo").value}); S.yo.totp = true; $("c-2fa-pasos").hidden = true; $("c-2fa-ok").hidden = true; $("c-msg").textContent = "✅ Verificación en dos pasos activada"; cargarAjustes(); } catch (e) { $("c-msg").textContent = "⚠️ " + e.message; }
};
$("c-2fa-quitar").onclick = async () => {
  try { await api("/api/2fa/quitar", {codigo: $("c-2fa-codigo").value}); S.yo.totp = false; $("c-msg").textContent = "Desactivada"; cargarAjustes(); } catch (e) { $("c-msg").textContent = "⚠️ " + e.message; }
};
$("ad-registro").onchange = async () => { try { await api("/api/admin/registro", {abierto: $("ad-registro").checked}); } catch (e) { alert(e.message); } };

// ---------- Arranque ----------
async function enlaceDirecto(p) {
  const ed = p.get("editar"), bo = p.get("borrar");
  if (!ed && !bo) return;
  history.replaceState(null, "", location.pathname);
  const c = (S.lista || []).find((x) => x.nombre === (ed || bo));
  if (!c) { alert("No encuentro esa canción en la biblioteca."); return; }
  if (ed) { S.modo = "editor"; abrir(c.nombre); } else borrarCancion(c);
}
(async function () {
  const p = new URLSearchParams(location.search);
  const info = await fetch("/api/auth/info").then((r) => r.json()).catch(() => ({}));
  if (p.get("action") === "verify") {
    modoAuth("verificar", "Verificando tu cuenta…");
    $("auth").hidden = false;
    try { await api("/api/auth/verificar", {token: p.get("token")}); history.replaceState(null, "", location.pathname); modoAuth("acceso", "✅ Cuenta verificada. Ya puedes entrar."); } catch (e) { modoAuth("acceso", e.message); }
    return;
  }
  if (p.get("action") === "reset") { AUTH.token = p.get("token"); $("auth").hidden = false; modoAuth("restablecer", "Escribe tu nueva contraseña."); return; }
  try { await entrar(); await enlaceDirecto(p); } catch (e) { $("auth").hidden = false; modoAuth(info.hay_usuarios === false ? "registro" : "acceso", info.hay_usuarios === false ? "Primera vez: crea la cuenta de administrador." : ""); }
})();

// ---------- Deslizar hacia abajo para actualizar (sin recargar la página) ----------
window.addEventListener("ptr:refresh", async (e) => {
  e.preventDefault();
  try {
    if (S.vista === "editor") {
      if (S.sucio && !confirm("Hay cambios sin guardar; al actualizar se perderán. ¿Seguir?")) return;
      marcarSucio(false); await abrir(S.nombre);
    } else if (S.vista === "descargas") await pintarTrabajos();
    else if (S.vista === "ajustes") await cargarAjustes();
    else await cargarLista();
  } catch (err) { /* sin sesión: ya se muestra el acceso */ }
});

// ---------- Quitar el principio o el final (vídeo, audio y letra) ----------
async function recortar(modo) {
  if (!S.modelo) return;
  const v = $("video"), t = Math.round(v.currentTime * 10) / 10;
  if (modo === "ini" ? t < 1 : t > duracionMapa() - 1) { $("r-estado").textContent = "Mueve la barra blanca (o el vídeo) hasta el punto donde quieres cortar."; return; }
  const lineas = S.modelo.lineas.filter((l) => modo === "ini" ? t0(l) < t - 0.5 : t1(l) > t + 0.5).length;
  const msg = (modo === "ini" ? "Se quitará todo lo anterior a " : "Se quitará todo lo posterior a ") + reloj(t) +
    ": el vídeo, el audio y la letra (" + lineas + " frases).\n\nSe guarda antes una copia de los originales, pero la canción cambia. ¿Seguir?";
  if (!confirm(msg)) return;
  v.pause();
  if (S.sucio) { await guardar(); if (S.sucio) return; }
  try {
    const rapido = $("r-rapido").checked;
    const r = await api("/api/trabajos/recortar", Object.assign(modo === "ini" ? {c: S.nombre, ini: t} : {c: S.nombre, ini: 0, fin: t}, {rapido}));
    $("r-ini").disabled = $("r-fin").disabled = true;
    ini0Recorte = Date.now();
    vigilarRecorte(r.id, S.nombre);
  } catch (e) { $("r-estado").textContent = "⚠️ " + e.message; }
}
let ini0Recorte = Date.now();
async function vigilarRecorte(id, nombre) {
  const t = (await api("/api/trabajos")).find((x) => x.id === id);
  if (!t) return;
  if (t.estado === "en curso" || t.estado === "en cola") {
    const mp = /(\d+) %/.exec(t.progreso || "");
    pintarProgreso($("r-estado"), (mp ? mp[1] : "") + (mp ? "|recorte|" : "") + (t.progreso || "✂️ en cola").replace(/ — \d+ %/, ""), ini0Recorte, null);
    setTimeout(() => vigilarRecorte(id, nombre), 1500); return;
  }
  $("r-estado").textContent = "✂️ " + t.estado + (t.progreso ? " — " + t.progreso : "");
  $("r-ini").disabled = $("r-fin").disabled = false;
  if (t.estado === "hecho" && S.nombre === nombre) { marcarSucio(false); await abrir(nombre); $("r-estado").textContent = "✅ " + t.progreso; }
}
$("r-ini").onclick = () => recortar("ini");
$("r-fin").onclick = () => recortar("fin");

// Tema de Navidad (del 1 de diciembre al 6 de enero): fondo rojo y verde y copos cayendo, como en la app de Android TV
(function () {
  const f = new Date(), m = f.getMonth() + 1, d = f.getDate();
  if (!(m === 12 || (m === 1 && d <= 6))) return;
  document.body.classList.add("navidad");
  const nieve = document.createElement("div"); nieve.id = "nieve"; nieve.setAttribute("aria-hidden", "true");
  for (let i = 0; i < 16; i++) { const s = document.createElement("span"); s.textContent = "❄"; s.style.cssText = "left:" + (i * 6.4 + (i % 3) * 2) + "%;animation-delay:" + (-i * 1.3) + "s;animation-duration:" + (9 + (i % 5) * 2) + "s;font-size:" + (12 + (i % 4) * 6) + "px"; nieve.append(s); }
  document.body.append(nieve);
})();
