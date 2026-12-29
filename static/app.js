"use strict";
const $ = (id) => document.getElementById(id);
const S = {nombre: null, modelo: null, medios: {}, sucio: false, hist: [], sel: new Set(), ultimo: null, activa: -1, lista: [], yo: null, tramo: null};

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
  if (r.status === 401 && !ruta.startsWith("/api/auth/")) { mostrarAcceso(); throw new ErrorApi("Sesión caducada", 401); }
  if (!r.ok) throw new ErrorApi(d.error || ("Error " + r.status), r.status);
  return d;
}

// ---------- Tiempos ----------
const seg = (beat) => S.modelo.gap / 1000 + beat * 15 / (parseFloat(String(S.modelo.bpm).replace(",", ".")) || 300);
const t0 = (l) => seg(l.notas[0].ini);
const t1 = (l) => { const n = l.notas[l.notas.length - 1]; return seg(n.ini + n.dur); };
const reloj = (t) => { t = Math.max(0, t); const m = Math.floor(t / 60); return m + ":" + (t - m * 60).toFixed(1).padStart(4, "0"); };
const textoLinea = (l) => l.notas.map((n) => n.txt).join("").trim();

// ---------- Lista de canciones ----------
async function cargarLista() {
  S.lista = await api("/api/canciones");
  pintarLista();
}
function pintarLista() {
  const f = $("buscar").value.trim().toLowerCase();
  const ul = $("canciones");
  ul.replaceChildren();
  for (const c of S.lista.filter((c) => c.nombre.toLowerCase().includes(f))) {
    const li = el("li", {className: c.nombre === S.nombre ? "sel" : ""}, c.nombre);
    if (c.duo) li.append(el("span", {className: "insignia", textContent: "dúo"}));
    li.onclick = () => abrir(c.nombre);
    ul.append(li);
  }
}
$("buscar").oninput = pintarLista;

// ---------- Abrir ----------
async function abrir(nombre) {
  if (S.sucio && !confirm("Hay cambios sin guardar. ¿Descartarlos?")) return;
  let d;
  try { d = await api("/api/cancion?c=" + encodeURIComponent(nombre)); } catch (e) { alert(e.message); return; }
  S.nombre = nombre; S.modelo = d.modelo; S.medios = d.medios; S.hist = []; S.sel.clear(); S.ultimo = null; S.activa = -1;
  marcarSucio(false);
  $("vacio").hidden = true; $("editor").hidden = false;
  $("titulo").textContent = nombre;
  const v = $("video");
  const f = d.medios.video || d.medios.mp3;
  v.src = f ? "/medio/" + encodeURIComponent(nombre) + "/" + encodeURIComponent(f) : "";
  v.playbackRate = parseFloat($("velocidad").value);
  $("esduo").checked = !!S.modelo.cantantes;
  $("cant1").value = (S.modelo.cantantes && S.modelo.cantantes[0]) || "";
  $("cant2").value = (S.modelo.cantantes && S.modelo.cantantes[1]) || "";
  const aviso = $("aviso");
  aviso.hidden = !S.modelo.relativo && !!f;
  aviso.textContent = S.modelo.relativo ? "Esta canción usa tiempos relativos (#RELATIVE): se puede ver, pero no guardar." : "No hay vídeo ni audio en esta carpeta.";
  $("guardar").disabled = !!S.modelo.relativo;
  ajustarDuo();
  pintarLineas();
  pintarLista();
}

function ajustarDuo() {
  const duo = $("esduo").checked;
  $("cantantes").hidden = !duo;
  $("envivo-etq").hidden = !duo;
  $("lineas").classList.toggle("sin-duo", !duo);
  if (!duo) $("envivo").checked = false;
  actualizarSeleccion();
}

// ---------- Cambios, historial y guardado ----------
function marcarSucio(s) {
  S.sucio = s;
  const e = $("estado");
  e.textContent = s ? "● Sin guardar" : "";
  e.className = s ? "sucio" : "";
  $("deshacer").disabled = !S.hist.length;
}
function instantanea() { return JSON.stringify({l: S.modelo.lineas, c: S.modelo.cantantes}); }
function antesDeCambiar() {
  S.hist.push(instantanea());
  if (S.hist.length > 80) S.hist.shift();
  marcarSucio(true);
}
function deshacer() {
  if (!S.hist.length) return;
  const d = JSON.parse(S.hist.pop());
  S.modelo.lineas = d.l; S.modelo.cantantes = d.c;
  $("esduo").checked = !!d.c;
  $("cant1").value = (d.c && d.c[0]) || ""; $("cant2").value = (d.c && d.c[1]) || "";
  ajustarDuo(); pintarLineas(); marcarSucio(true);
}
async function guardar() {
  if (!S.nombre || S.modelo.relativo) return;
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
    const rel = el("button", {className: "reloj", textContent: "▶ " + reloj(t0(l)), title: "Ir a esta frase"});
    rel.onclick = () => irA(t0(l));
    const voces = el("span", {className: "voces"});
    [["1", "Voz 1"], ["2", "Voz 2"], ["3", "Ambos"]].forEach(([v, n]) => {
      const b = el("button", {className: "b" + v + (l.voz == v ? " on" : ""), textContent: v == "3" ? "⇄" : v, title: n});
      b.onclick = () => asignar([i], +v);
      voces.append(b);
    });
    const txt = el("input", {className: "texto", value: textoLinea(l), spellcheck: false});
    txt.onchange = () => corregirTexto(i, txt);
    txt.onfocus = () => { if (!$("video").paused) $("video").pause(); };
    li.append(num, rel, voces, txt);
    ol.append(li);
  });
  S.sel.forEach((i) => ol.children[i] && ol.children[i].classList.add("sel"));
  marcarActiva(S.activa, true);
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
  const mostrar = S.sel.size > 0 && $("esduo").checked;
  $("seleccion").hidden = !mostrar;
  $("nsel").textContent = S.sel.size + " frases seleccionadas →";
}
document.querySelectorAll("#seleccion button").forEach((b) => {
  b.onclick = () => { asignar([...S.sel], +b.dataset.voz); };
});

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
  const li = ol.children[idx];
  if (li) {
    li.classList.add("activa");
    const r = li.getBoundingClientRect(), p = $("principal").getBoundingClientRect();
    if (!$("video").paused && (r.top < p.top + 160 || r.bottom > p.bottom - 20)) li.scrollIntoView({block: "center", behavior: "smooth"});
  }
}
function actualizar() {
  if (!S.modelo) return;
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
$("guardar").onclick = guardar;
$("deshacer").onclick = deshacer;
window.addEventListener("beforeunload", (e) => { if (S.sucio) { e.preventDefault(); e.returnValue = ""; } });

document.addEventListener("keydown", (e) => {
  const ctrl = e.ctrlKey || e.metaKey;
  if (ctrl && e.key.toLowerCase() === "s") { e.preventDefault(); guardar(); return; }
  const campo = /^(INPUT|TEXTAREA|SELECT)$/.test(e.target.tagName) && e.target.type !== "checkbox";
  if (campo || !S.modelo || $("vista-editor").hidden) return;
  const v = $("video");
  if (ctrl && e.key.toLowerCase() === "z") { e.preventDefault(); deshacer(); return; }
  if (e.key === " ") { e.preventDefault(); v.paused ? v.play() : v.pause(); }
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


// ---------- Reconocer de nuevo un tramo ----------
function tiempoVideo() { return Math.round($("video").currentTime * 10) / 10; }
$("t-ini").onclick = () => { $("t-ini-v").value = tiempoVideo(); };
$("t-fin").onclick = () => { $("t-fin-v").value = tiempoVideo(); };
$("t-ir").onclick = async () => {
  const ini = parseFloat($("t-ini-v").value), fin = parseFloat($("t-fin-v").value);
  if (!(fin > ini)) { $("t-estado").textContent = "Marca un inicio y un fin (el fin debe ser mayor)."; return; }
  if (S.sucio && !confirm("Tienes cambios sin guardar. Se aplicarán sobre ellos, pero guarda antes si quieres poder volver atrás. ¿Seguir?")) return;
  try {
    const r = await api("/api/trabajos/tramo", {c: S.nombre, ini, fin, modelo: $("t-modelo").value});
    S.tramo = {id: r.id, nombre: S.nombre, ini, fin};
    $("t-resultado").hidden = true; $("t-ir").disabled = true;
    $("t-estado").textContent = "En cola…";
    vigilarTramo();
  } catch (e) { $("t-estado").textContent = e.message; }
};
async function vigilarTramo() {
  if (!S.tramo) return;
  const t = (await api("/api/trabajos")).find((x) => x.id === S.tramo.id);
  if (!t) return;
  $("t-estado").textContent = t.estado + (t.progreso ? " — " + t.progreso : "");
  if (t.estado === "en curso" || t.estado === "en cola") { setTimeout(vigilarTramo, 3000); return; }
  $("t-ir").disabled = false;
  if (t.estado !== "hecho" || !t.resultado) return;
  const res = t.resultado;
  S.tramo.resultado = res;
  $("t-resultado").hidden = !res.lineas.length;
  $("t-resumen").textContent = res.lineas.length ? res.lineas.length + " frases nuevas encontradas entre " + reloj(res.ini) + " y " + reloj(res.fin) : "";
  const ol = $("t-frases");
  ol.replaceChildren();
  res.lineas.forEach((l) => ol.append(el("li", {textContent: reloj(t0(l)) + "  " + textoLinea(l)})));
}
$("t-aplicar").onclick = () => {
  const r = S.tramo && S.tramo.resultado;
  if (!r || S.tramo.nombre !== S.nombre) { alert("El resultado es de otra canción."); return; }
  antesDeCambiar();
  const quita = S.modelo.lineas.filter((l) => { const m = (t0(l) + t1(l)) / 2; return m >= r.ini && m <= r.fin; });
  const cuenta = {};
  quita.forEach((l) => { cuenta[l.voz] = (cuenta[l.voz] || 0) + 1; });
  const voz = +(Object.keys(cuenta).sort((a, b) => cuenta[b] - cuenta[a])[0] || 1);
  S.modelo.lineas = S.modelo.lineas.filter((l) => !quita.includes(l)).concat(r.lineas.map((l) => Object.assign(l, {voz: S.modelo.cantantes ? voz : 1})));
  S.modelo.lineas.sort((a, b) => t0(a) - t0(b));
  pintarLineas();
  $("t-resultado").hidden = true; S.tramo.resultado = null;
  $("t-estado").textContent = "Aplicado: " + quita.length + " frases sustituidas por " + r.lineas.length + ". Revisa el texto y guarda (Ctrl+Z deshace).";
};

// ---------- Vistas y acceso ----------
function vista(nombre) {
  document.querySelectorAll(".vista").forEach((v) => { v.hidden = v.id !== "vista-" + nombre; });
  document.querySelectorAll("#barra-sup nav button").forEach((b) => b.classList.toggle("activa", b.dataset.vista === nombre));
  if (nombre === "descargas") { pintarTrabajos(); }
  if (nombre === "ajustes") cargarAjustes();
  if (nombre !== "editor") $("video").pause();
}
document.querySelectorAll("#barra-sup nav button").forEach((b) => { b.onclick = () => vista(b.dataset.vista); });

const AUTH = {modo: "acceso", token2fa: null};
function modoAuth(modo, msg) {
  AUTH.modo = modo;
  $("auth-msg").textContent = msg || "";
  $("auth-correo-b").hidden = ["restablecer", "verificar", "2fa"].includes(modo);
  $("auth-clave-b").hidden = ["olvide", "reenviar", "verificar", "2fa"].includes(modo);
  $("auth-codigo-b").hidden = modo !== "2fa";
  $("auth-clave").autocomplete = modo === "registro" || modo === "restablecer" ? "new-password" : "current-password";
  $("auth-clave").previousSibling.textContent = modo === "restablecer" ? "Nueva contraseña " : "Contraseña ";
  $("auth-enviar").textContent = {acceso: "Entrar", registro: "Crear cuenta", olvide: "Enviar enlace", reenviar: "Reenviar", restablecer: "Cambiar contraseña", "2fa": "Verificar", verificar: "Continuar"}[modo];
  $("auth-enviar").hidden = modo === "verificar";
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
  $("quien").textContent = S.yo.correo;
  vista("editor");
  cargarLista().catch((e) => { $("vacio").textContent = "No puedo leer las canciones: " + e.message; });
  sondearTrabajos();
}

// ---------- Descargas y trabajos ----------
$("d-ir").onclick = async () => {
  try {
    await api("/api/trabajos/descargar", {url: $("d-url").value, modo: $("d-modo").value});
    $("d-url").value = ""; $("d-msg").textContent = "En cola. Puedes seguir usando el editor.";
    pintarTrabajos();
  } catch (e) { $("d-msg").textContent = e.message; }
};
async function pintarTrabajos() {
  const ts = await api("/api/trabajos");
  const activos = ts.filter((t) => t.estado === "en cola" || t.estado === "en curso").length;
  $("n-trabajos").hidden = !activos; $("n-trabajos").textContent = activos;
  const tb = document.querySelector("#trabajos tbody");
  tb.replaceChildren();
  for (const t of ts) {
    const b = t.estado === "en cola" || t.estado === "en curso" ? el("button", {textContent: "Cancelar"}) : null;
    if (b) b.onclick = async () => { await api("/api/trabajos/cancelar", {id: t.id}); pintarTrabajos(); };
    tb.append(el("tr", {className: "e-" + t.estado.replace(" ", "")}, el("td", {textContent: t.titulo}), el("td", {textContent: t.estado}), el("td", {textContent: t.progreso || ""}), el("td", {}, b || "")));
  }
}
async function sondearTrabajos() {
  try { if (!$("app").hidden) await pintarTrabajos(); } catch (e) { /* sin sesión */ }
  setTimeout(sondearTrabajos, 4000);
}

// ---------- Ajustes ----------
async function cargarAjustes() {
  const d = await api("/api/ajustes");
  const a = d.ajustes;
  $("a-descargas").value = a.descargas; $("a-canciones").value = a.canciones;
  $("a-procesar").checked = a.procesar; $("a-idioma").value = a.idioma; $("a-modelo").value = a.modelo; $("a-quitar").checked = a.quitar_de_lista;
  const h = d.herramientas;
  $("h-estado").textContent = h.listo ? "instaladas ✓" + (h.externo ? " (entorno externo)" : "") : "no instaladas";
  $("h-instalar").hidden = h.listo;
  $("h-nota").textContent = h.listo ? "" : "La instalación descarga varios GB y puede tardar bastante (20–60 min). Sigue el progreso en Descargas → Trabajos.";
  const y = d.youtube;
  $("y-estado").textContent = !y.credenciales ? "sin credenciales" : (y.autorizado ? "autorizado ✓" : "credenciales cargadas, falta autorizar");
  $("c-correo").textContent = S.yo.correo;
  $("c-2fa-estado").textContent = S.yo.totp ? "Activada ✓" : "Desactivada";
  $("c-2fa-activar").hidden = S.yo.totp; $("c-2fa-quitar").hidden = !S.yo.totp;
  $("c-2fa-codigo").hidden = S.yo.totp && false;
  $("admin").hidden = !d.admin;
  if (d.admin) { $("ad-registro").checked = d.admin.registro_abierto; $("ad-usuarios").textContent = d.admin.usuarios.join(", "); }
}
$("a-guardar").onclick = async () => {
  try {
    await api("/api/ajustes", {descargas: $("a-descargas").value, canciones: $("a-canciones").value, procesar: $("a-procesar").checked,
      idioma: $("a-idioma").value, modelo: $("a-modelo").value, quitar_de_lista: $("a-quitar").checked});
    $("a-msg").textContent = "Guardado ✓"; cargarLista();
  } catch (e) { $("a-msg").textContent = e.message; }
};
$("h-instalar").onclick = async () => {
  try { await api("/api/herramientas/instalar", {}); $("h-nota").textContent = "Instalación en cola: mira Descargas → Trabajos."; } catch (e) { $("h-nota").textContent = e.message; }
};
async function accionYT(ruta, datos) {
  try { const r = await api(ruta, datos); return r; } catch (e) { alert(e.message); return null; }
}
$("y-subir").onclick = async () => {
  const f = $("y-fichero").files[0];
  if (!f) { alert("Elige primero el fichero JSON."); return; }
  if (await accionYT("/api/youtube/credenciales", {json: await f.text()})) cargarAjustes();
};
$("y-enlace").onclick = async () => {
  const r = await accionYT("/api/youtube/enlace", {});
  if (!r) return;
  const caja = $("y-enlace-v");
  caja.hidden = false; caja.replaceChildren(el("a", {href: r.enlace, target: "_blank", rel: "noopener", textContent: "Abrir la autorización de Google"}));
};
$("y-canjear").onclick = async () => { if (await accionYT("/api/youtube/canjear", {entrada: $("y-pegar").value})) { $("y-pegar").value = ""; cargarAjustes(); } };
$("y-quitar").onclick = async () => { if (confirm("¿Quitar las credenciales y la autorización de YouTube de este servidor?") && await accionYT("/api/youtube/quitar", {})) cargarAjustes(); };
$("c-cambiar").onclick = async () => {
  try { await api("/api/auth/cambiar", {actual: $("c-actual").value, nueva: $("c-nueva").value}); $("c-msg").textContent = "Contraseña cambiada ✓"; $("c-actual").value = $("c-nueva").value = ""; } catch (e) { $("c-msg").textContent = e.message; }
};
$("c-2fa-activar").onclick = async () => {
  try {
    const r = await api("/api/2fa/preparar", {});
    $("c-qr").innerHTML = r.qr_svg; $("c-secreto").textContent = r.secreto; $("c-2fa-pasos").hidden = false; $("c-2fa-ok").hidden = false; $("c-2fa-activar").hidden = true;
  } catch (e) { $("c-msg").textContent = e.message; }
};
$("c-2fa-ok").onclick = async () => {
  try { await api("/api/2fa/confirmar", {codigo: $("c-2fa-codigo").value}); S.yo.totp = true; $("c-2fa-pasos").hidden = true; $("c-2fa-ok").hidden = true; $("c-msg").textContent = "Verificación en dos pasos activada ✓"; cargarAjustes(); } catch (e) { $("c-msg").textContent = e.message; }
};
$("c-2fa-quitar").onclick = async () => {
  try { await api("/api/2fa/quitar", {codigo: $("c-2fa-codigo").value}); S.yo.totp = false; $("c-msg").textContent = "Desactivada"; cargarAjustes(); } catch (e) { $("c-msg").textContent = e.message; }
};
$("ad-registro").onchange = async () => { try { await api("/api/admin/registro", {abierto: $("ad-registro").checked}); } catch (e) { alert(e.message); } };

// ---------- Arranque ----------
(async function () {
  const p = new URLSearchParams(location.search);
  const info = await fetch("/api/auth/info").then((r) => r.json()).catch(() => ({}));
  if (p.get("action") === "verify") {
    modoAuth("verificar", "Verificando tu cuenta…");
    $("auth").hidden = false;
    try { await api("/api/auth/verificar", {token: p.get("token")}); history.replaceState(null, "", location.pathname); modoAuth("acceso", "Cuenta verificada ✓. Ya puedes entrar."); } catch (e) { modoAuth("acceso", e.message); }
    return;
  }
  if (p.get("action") === "reset") { AUTH.token = p.get("token"); $("auth").hidden = false; modoAuth("restablecer", "Escribe tu nueva contraseña."); return; }
  try { await entrar(); } catch (e) { $("auth").hidden = false; modoAuth(info.hay_usuarios === false ? "registro" : "acceso", info.hay_usuarios === false ? "Primera vez: crea la cuenta de administrador." : ""); }
})();
