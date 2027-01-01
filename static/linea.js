"use strict";
// Línea de tiempo con la onda del audio: cada frase es un bloque que se arrastra (mover), o se ensancha por el borde izquierdo o derecho,
// con ratón o con el dedo. Los tiempos se ajustan a pulsos de la canción (1 pulso = 15/BPM s). Usa S, $, seg, t0, t1, antesDeCambiar,
// pintarLineas, textoLinea, urlMedio y marcarSucio de app.js.
const Linea = (function () {
  const L = {picos: null, nombre: null, cargando: false, ini: 0, ventana: 20, seguir: true, arrastre: null, moviendo: false};
  const PASO = 0.01;                                        // un valor de onda cada 10 ms
  const COLOR = {1: "#2196f3", 2: "#f44336", 3: "#b388ff"};
  const cv = $("linea"), g = cv.getContext("2d");
  const bpm = () => parseFloat(String(S.modelo.bpm).replace(",", ".")) || 300;
  const pulsoSeg = () => 15 / bpm();
  const duracion = () => Math.max(isFinite($("video").duration) ? $("video").duration : 0, L.picos ? L.picos.length * PASO : 0, 30);

  async function cargarOnda() {
    if (L.cargando || !S.modelo || L.nombre === S.nombre) return;
    const fichero = S.medios.mp3 || S.medios.video;
    const estado = $("li-estado");
    if (!fichero) { estado.textContent = "No hay audio en esta carpeta."; return; }
    L.cargando = true; estado.textContent = "⏳ Cargando la onda del audio…";
    try {
      const datos = await (await fetch(urlMedio(S.nombre, fichero))).arrayBuffer();
      const ctx = new (window.AudioContext || window.webkitAudioContext)();
      const buf = await ctx.decodeAudioData(datos);
      const n = Math.ceil(buf.duration / PASO), paso = Math.max(1, Math.floor(buf.sampleRate * PASO)), picos = new Float32Array(n), canales = [];
      for (let c = 0; c < buf.numberOfChannels; c++) canales.push(buf.getChannelData(c));
      for (let i = 0; i < n; i++) {
        let m = 0; const a = i * paso, b = Math.min(buf.length, a + paso);
        for (const ch of canales) for (let k = a; k < b; k += 4) { const v = Math.abs(ch[k]); if (v > m) m = v; }
        picos[i] = m;
      }
      ctx.close().catch(() => {});
      L.picos = picos; L.nombre = S.nombre; estado.textContent = "";
    } catch (e) { estado.textContent = "⚠️ No se ha podido dibujar la onda (" + (e.message || e.name) + "); se muestran solo las frases."; L.nombre = S.nombre; L.picos = null; }
    L.cargando = false;
  }

  const xDe = (t, w) => (t - L.ini) / L.ventana * w;
  const tDe = (x, w) => L.ini + x / w * L.ventana;
  function carril(h) { return {y: h * 0.52, alto: h * 0.42}; }

  function dibujar() {
    if (!S.modelo || !$("linea-caja").open) return;
    if (L.nombre !== S.nombre && !L.cargando) cargarOnda();
    const r = window.devicePixelRatio || 1, W = cv.clientWidth, H = cv.clientHeight;
    if (cv.width !== Math.round(W * r) || cv.height !== Math.round(H * r)) { cv.width = Math.round(W * r); cv.height = Math.round(H * r); }
    g.setTransform(r, 0, 0, r, 0, 0); g.clearRect(0, 0, W, H);
    const v = $("video"), tv = v.currentTime;
    if (L.seguir && !L.arrastre && !v.paused) L.ini = Math.max(0, tv - L.ventana * 0.3);
    L.ini = Math.max(0, Math.min(L.ini, Math.max(0, duracion() - L.ventana)));
    g.fillStyle = "rgba(0,0,0,.35)"; g.fillRect(0, 0, W, H);
    // regla de segundos
    const marca = L.ventana > 40 ? 10 : L.ventana > 15 ? 5 : L.ventana > 6 ? 2 : 1;
    g.font = "11px system-ui,sans-serif"; g.textBaseline = "top"; g.strokeStyle = "rgba(255,255,255,.12)"; g.fillStyle = "rgba(255,255,255,.55)"; g.textAlign = "left";
    for (let t = Math.ceil(L.ini / marca) * marca; t < L.ini + L.ventana; t += marca) { const x = xDe(t, W); g.beginPath(); g.moveTo(x, 0); g.lineTo(x, H); g.stroke(); g.fillText(reloj(t), x + 3, 2); }
    // onda
    if (L.picos) {
      const medio = H * 0.27, amp = H * 0.22;
      g.fillStyle = "rgba(0,229,255,.75)";
      for (let x = 0; x < W; x++) {
        const a = Math.floor(tDe(x, W) / PASO), b = Math.max(a + 1, Math.floor(tDe(x + 1, W) / PASO));
        let m = 0; for (let i = Math.max(0, a); i < b && i < L.picos.length; i++) if (L.picos[i] > m) m = L.picos[i];
        const h = Math.max(1, Math.min(1, m) * amp * 2);
        g.fillRect(x, medio - h / 2, 1, h);
      }
    }
    // frases
    const {y, alto} = carril(H), ls = S.modelo.lineas;
    ls.forEach((l, i) => {
      const a = t0(l), b = t1(l);
      if (b < L.ini || a > L.ini + L.ventana) return;
      const x0 = xDe(a, W), x1 = xDe(b, W), ancho = Math.max(3, x1 - x0), activa = L.arrastre && L.arrastre.i === i || S.activa === i;
      g.fillStyle = COLOR[l.voz] || COLOR[1]; g.globalAlpha = activa ? 1 : 0.78; g.fillRect(x0, y, ancho, alto);
      g.globalAlpha = 1; g.fillStyle = "rgba(0,0,0,.28)";
      l.notas.forEach((n) => { const na = xDe(seg(n.ini), W), nb = xDe(seg(n.ini + n.dur), W); g.fillRect(na + 0.5, y + alto * 0.62, Math.max(1, nb - na - 1), alto * 0.3); });
      g.strokeStyle = activa ? "#fff" : "rgba(255,255,255,.55)"; g.lineWidth = activa ? 2 : 1; g.strokeRect(x0 + 0.5, y + 0.5, ancho - 1, alto - 1);
      g.fillStyle = "#fff"; g.fillRect(x0, y, 4, alto); g.fillRect(x0 + ancho - 4, y, 4, alto);          // asas de los bordes
      if (ancho > 40) { g.save(); g.beginPath(); g.rect(x0 + 6, y, ancho - 12, alto * 0.6); g.clip(); g.fillStyle = "#fff"; g.font = "12px system-ui,sans-serif"; g.textBaseline = "middle"; g.fillText(textoLinea(l), x0 + 7, y + alto * 0.3); g.restore(); }
    });
    // cabeza de reproducción
    const xc = xDe(tv, W); g.strokeStyle = "#ff1744"; g.lineWidth = 2; g.beginPath(); g.moveTo(xc, 0); g.lineTo(xc, H); g.stroke();
    $("li-info").textContent = "Visible: " + reloj(L.ini) + " – " + reloj(L.ini + L.ventana) + " (" + Math.round(L.ventana) + " s)";
  }

  // ---------- Ratón y dedo ----------
  function golpe(x, yy, W, H, tactil) {
    const {y, alto} = carril(H), margen = tactil ? 18 : 8;
    if (yy < y - 6 || yy > y + alto + 6) return null;
    let mejor = null;
    S.modelo.lineas.forEach((l, i) => {
      const x0 = xDe(t0(l), W), x1 = xDe(t1(l), W);
      if (x < x0 - margen || x > x1 + margen) return;
      const ancho = x1 - x0, m = Math.min(margen, ancho / 3);
      const zona = x <= x0 + m ? "ini" : x >= x1 - m ? "fin" : "mover";
      const d = Math.min(Math.abs(x - x0), Math.abs(x - x1));
      if (!mejor || (zona !== "mover" && mejor.zona === "mover") || (zona === mejor.zona && d < mejor.d)) mejor = {i, zona, d};
    });
    return mejor;
  }
  const pos = (e) => { const r = cv.getBoundingClientRect(); return [e.clientX - r.left, e.clientY - r.top, r.width, r.height]; };
  cv.addEventListener("pointerdown", (e) => {
    if (!S.modelo) return;
    const [x, yy, W, H] = pos(e), h = golpe(x, yy, W, H, e.pointerType !== "mouse");
    cv.setPointerCapture(e.pointerId);
    if (h) {
      const l = S.modelo.lineas[h.i];
      L.arrastre = {i: h.i, zona: h.zona, x0: x, t: tDe(x, W), orig: l.notas.map((n) => [n.ini, n.dur]), linea: l, cambio: false};
    } else L.arrastre = {zona: "panear", x0: x, ini0: L.ini, moved: false};
    e.preventDefault();
  });
  cv.addEventListener("pointermove", (e) => {
    const [x, yy, W, H] = pos(e), a = L.arrastre;
    if (!a) { const h = golpe(x, yy, W, H, e.pointerType !== "mouse"); cv.style.cursor = !h ? "grab" : h.zona === "mover" ? "move" : "ew-resize"; return; }
    if (a.zona === "panear") { if (Math.abs(x - a.x0) > 3) a.moved = true; L.ini = a.ini0 - (x - a.x0) / W * L.ventana; return; }
    const d = Math.round((x - a.x0) / W * L.ventana / pulsoSeg());
    if (d === 0 && !a.cambio) return;
    if (!a.cambio) { antesDeCambiar(); a.cambio = true; }
    const ns = a.linea.notas, o = a.orig;
    if (a.zona === "mover") { const dd = Math.max(d, -o[0][0]); ns.forEach((n, k) => { n.ini = o[k][0] + dd; }); }
    else if (a.zona === "ini") { const dd = Math.max(-o[0][0], Math.min(d, o[0][1] - 1)); ns[0].ini = o[0][0] + dd; ns[0].dur = o[0][1] - dd; }
    else { const k = ns.length - 1; ns[k].dur = Math.max(1, o[k][1] + d); }
  });
  function soltar(e) {
    const a = L.arrastre; L.arrastre = null;
    if (!a) return;
    if (a.zona === "panear") { if (!a.moved) { const [x, , W] = pos(e); $("video").currentTime = Math.max(0, tDe(x, W)); } return; }
    if (a.cambio) { S.modelo.lineas.sort((p, q) => t0(p) - t0(q)); pintarLineas(); }
    else { const v = $("video"); v.currentTime = Math.max(0, t0(a.linea) - 0.3); }
  }
  cv.addEventListener("pointerup", soltar);
  cv.addEventListener("pointercancel", () => { L.arrastre = null; });
  cv.addEventListener("wheel", (e) => {
    e.preventDefault();
    if (e.ctrlKey || e.metaKey) zoom(e.deltaY > 0 ? 1.25 : 0.8); else L.ini += (e.deltaX || e.deltaY) / 400 * L.ventana;
  }, {passive: false});
  function zoom(k) { const c = L.ini + L.ventana / 2; L.ventana = Math.max(4, Math.min(120, L.ventana * k)); L.ini = c - L.ventana / 2; }
  $("li-mas").onclick = () => zoom(0.7); $("li-menos").onclick = () => zoom(1.4);
  $("li-seguir").onchange = () => { L.seguir = $("li-seguir").checked; };
  $("linea-caja").addEventListener("toggle", () => { if ($("linea-caja").open) cargarOnda(); });
  (function bucle() { dibujar(); requestAnimationFrame(bucle); })();
  return {L, recargar() { L.nombre = null; L.picos = null; if ($("linea-caja").open) cargarOnda(); }};
})();
