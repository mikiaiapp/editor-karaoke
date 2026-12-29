"use strict";
const $ = (id) => document.getElementById(id);
const S = {nombre: null, modelo: null, medios: {}, sucio: false, hist: [], sel: new Set(), ultimo: null, activa: -1, lista: []};

function el(tag, props, ...hijos) {
  const e = document.createElement(tag);
  Object.assign(e, props || {});
  for (const h of hijos) e.append(h);
  return e;
}
async function api(ruta, datos) {
  const r = await fetch(ruta, datos ? {method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify(datos)} : undefined);
  const d = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(d.error || ("Error " + r.status));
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
  if (campo || !S.modelo) return;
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

cargarLista().catch((e) => { $("vacio").textContent = "No puedo leer las canciones: " + e.message; });
