"use strict";
// Modo Karaoke en el navegador: micrófono (getUserMedia + AudioWorklet), detección de tono YIN y puntuación como la app de Android
// (9000 puntos por notas, con las doradas dobles, y 1000 por frases cantadas al 90 % o más). Las notas se comparan con el tono doblado
// a la octava de la nota, con la tolerancia de la dificultad. Se usa el $, el(), api() y S de app.js.
const Karaoke = (function () {
  const K = {
    nombre: null, modelo: null, medios: {}, ctx: null, flujo: null, nodo: null, canales: 0, fs: 48000, hist: null,
    jugando: false, pausa: false, jug: [], fin: false, ultimoDibujo: 0, ultimaPuntuacion: 0, preparado: false, bps: 20, gap: 0, bpm: 300,
  };
  // Colores de los cantantes: los mismos 7 de la app de Android (mismos nombres y valores); mientras no se elija, cada nombre tiene siempre el mismo
  const PALETA = [["Azul", "#29B6F6"], ["Verde", "#66BB6A"], ["Naranja", "#FFA726"], ["Morado", "#B388FF"], ["Rosa", "#FF80AB"], ["Turquesa", "#1DE9B6"], ["Lima", "#C6FF00"]];
  const indiceColor = (nombre) => { const v = parseInt(leer("ek_kar_colidx_" + nombre, ""), 10); return v >= 0 && v < PALETA.length ? v : ((hashJava(nombre || "") % PALETA.length) + PALETA.length) % PALETA.length; };
  const colorDe = (nombre) => PALETA[indiceColor(nombre)][1];
  const BLOQUE = 1024;
  const CODIGO = `class Captura extends AudioWorkletProcessor{constructor(){super();this.n=0;this.a=new Float32Array(${BLOQUE});this.b=new Float32Array(${BLOQUE});}
process(i){const x=i[0];if(!x||!x.length)return true;const c0=x[0],c1=x[1]||x[0];for(let k=0;k<c0.length;k++){this.a[this.n]=c0[k];this.b[this.n]=c1[k];this.n++;
if(this.n===${BLOQUE}){this.port.postMessage({a:this.a,b:this.b,dos:x.length>1,t:currentTime});this.a=new Float32Array(${BLOQUE});this.b=new Float32Array(${BLOQUE});this.n=0;}}return true;}}
registerProcessor('captura',Captura);`;

  // ---------- Avatar (los mismos de la app de Android; mientras no se elija, cada nombre tiene siempre el suyo) ----------
  const AVATARES = ["🦁", "🐼", "🦊", "🐸", "🦄", "🐙", "🐯", "🐨", "🦉", "🐝", "🎸", "👑", "🚀", "🌟", "😎", "🤠"];
  function hashJava(s) { let h = 0; for (let i = 0; i < s.length; i++) h = (Math.imul(h, 31) + s.charCodeAt(i)) | 0; return h; }
  const avatarPorDefecto = (nombre) => AVATARES[((hashJava(nombre) % AVATARES.length) + AVATARES.length) % AVATARES.length];
  const avatarDe = (nombre) => { const a = leer("ek_kar_av_" + nombre, ""); return AVATARES.includes(a) ? a : avatarPorDefecto(nombre || ""); };

  // ---------- Calibración del retardo: 6 pitidos por los altavoces y cuánto tardan en llegar por el micro (igual que la app de Android) ----------
  const PITIDOS = [1000, 2000, 3000, 4000, 5000, 6000];
  function estimarLatencia(oidos, pitidos) {
    const retardos = pitidos.map((p) => { const o = oidos.find((x) => x >= p && x < p + 800); return o === undefined ? null : o - p; }).filter((x) => x !== null).sort((a, b) => a - b);
    if (retardos.length < 3) return null;
    const mediana = retardos[retardos.length >> 1];
    return retardos.filter((r) => Math.abs(r - mediana) <= 60).length >= 3 ? Math.round(mediana) : null;
  }

  // ---------- Escucha previa: dónde empieza el estribillo (lo que diga el fichero o la primera frase que más adelante se repite) ----------
  function inicioEstribillo(modelo) {
    const cab = (k) => { const c = (modelo.cabeceras.find(([x]) => x === k) || [])[1]; const n = parseFloat(String(c || "").replace(",", ".")); return isFinite(n) ? n : null; };
    const bpm = parseFloat(String(modelo.bpm).replace(",", ".")) || 300, gap = modelo.gap || 0, aMs = (b) => gap + b * 15000 / bpm;
    if (cab("PREVIEWSTART") !== null) return cab("PREVIEWSTART") * 1000;
    if (cab("MEDLEYSTARTBEAT") !== null) return aMs(cab("MEDLEYSTARTBEAT"));
    const ls = modelo.lineas.filter((l) => l.notas.length && (l.voz === 1 || l.voz === undefined || l.voz === 0));
    if (!ls.length) return 0;
    const pal = ls.map((l) => l.notas.map((n) => n.txt).join("").toLowerCase().replace(/[^\p{L}]/gu, ""));
    let i = -1;
    for (let k = 0; k < ls.length - 1 && i < 0; k++) {
      if (pal[k].length > 5) for (let m = k + 2; m < ls.length - 1; m++) if (pal[m] === pal[k] && pal[m + 1] === pal[k + 1]) { i = k; break; }
    }
    return aMs(ls[i >= 0 ? i : Math.floor(ls.length / 3)].notas[0].ini);
  }
  const Previa = {
    audio: null, temporizador: null, parar: null, actual: "", id: 0,
    activa: () => leer("ek_kar_prev", "1") === "1",
    detener() { clearTimeout(this.temporizador); clearTimeout(this.parar); this.id++; this.actual = ""; if (this.audio) { try { this.audio.pause(); } catch (e) { /* */ } this.audio = null; } },
    // Solo si la selección se queda quieta un momento
    programar(nombre, demora) { if (this.actual === nombre) return; this.detener(); this.actual = nombre; const id = this.id; this.temporizador = setTimeout(() => this.cargar(nombre, id), demora === undefined ? 450 : demora); },
    async cargar(nombre, id) {
      try {
        const d = await api("/api/cancion?c=" + encodeURIComponent(nombre));
        const fichero = d.medios.mp3 || d.medios.instrumental;
        if (id !== this.id || !fichero) return;
        const cab = (k) => (d.modelo.cabeceras.find(([x]) => x === k) || [])[1];
        const a = new Audio(urlMedio(nombre, fichero)); a.volume = 0.7; a.preload = "auto";
        const inicio = Math.max(0, inicioEstribillo(d.modelo) - 5000) / 1000;      // unos segundos antes, para oír cómo se entra
        a.addEventListener("loadedmetadata", () => { a.currentTime = Math.min(inicio, Math.max(0, (a.duration || inicio) - 5)); }, {once: true});
        fetch(urlMedio(nombre, (cab("MP3") || fichero) + ".gain")).then((r) => r.ok ? r.text() : "0").then((t) => { const db = parseFloat(t); if (isFinite(db) && id === this.id) a.volume = 0.7 * Math.min(1, Math.pow(10, db / 20)); }).catch(() => {});
        if (id !== this.id) return;
        this.audio = a; await a.play();
        this.parar = setTimeout(() => { if (id === this.id) this.detener(); }, 20000);
      } catch (e) { if (id === this.id) this.detener(); }
    },
  };

  // ---------- Tono: algoritmo YIN (el mismo de la app de Android). Devuelve semitonos respecto a do4, o null si hay silencio o ruido ----------
  function yin(m, fs, minVol) {
    let e = 0;
    for (let i = 0; i < m.length; i++) e += m[i] * m[i];
    if (Math.sqrt(e / m.length) < minVol) return null;
    const maxLag = Math.min(Math.floor(fs / 70), Math.floor(m.length / 2)), minLag = Math.floor(fs / 1000), ventana = m.length - maxLag;
    const d = new Float32Array(maxLag + 1);
    let suma = 0;
    d[0] = 1;
    for (let lag = 1; lag <= maxLag; lag++) {
      let dif = 0;
      for (let i = 0; i < ventana; i++) { const x = m[i] - m[i + lag]; dif += x * x; }
      suma += dif;
      d[lag] = suma > 0 ? dif * lag / suma : 1;
    }
    let lag = minLag;
    while (lag < maxLag) {
      if (d[lag] < 0.2) {
        while (lag + 1 < maxLag && d[lag + 1] < d[lag]) lag++;
        const a = d[lag - 1], b = d[lag], c = d[lag + 1], den = a - 2 * b + c;
        const exacto = lag + (den !== 0 ? 0.5 * (a - c) / den : 0);
        return 12 * Math.log2(fs / exacto / 261.6256);
      }
      lag++;
    }
    return null;
  }

  // ---------- Notas y puntuación ----------
  const PESO = {":": 1, "*": 2, "F": 0, "R": 1, "G": 2};
  function lineasDe(modelo, voz) {
    return modelo.lineas.filter((l) => voz === 0 || l.voz === voz || l.voz === 3 || (!modelo.cantantes && true))
      .map((l) => ({notas: l.notas.map((n) => ({tipo: n.t, inicio: n.ini, largo: n.dur, fin: n.ini + n.dur, tono: n.tono, texto: n.txt, peso: (PESO[n.t] !== undefined ? PESO[n.t] : 1)}))}))
      .filter((l) => l.notas.length).sort((a, b) => a.notas[0].inicio - b.notas[0].inicio);
  }
  class Puntuador {
    constructor(lineas, tolerancia) {
      this.lineas = lineas; this.tol = tolerancia;
      this.notas = lineas.flatMap((l) => l.notas).filter((n) => n.peso > 0);
      this.total = Math.max(1, this.notas.reduce((s, n) => s + n.largo * n.peso, 0));
      this.lineasPuntuan = Math.max(1, lineas.filter((l) => l.notas.some((n) => n.peso > 0)).length);
      this.aciertos = new Set(); this.pesoAcertado = 0; this.cantado = new Map(); this.ultimoPulso = -1000; this.fallos = 0; this.recientes = [];
    }
    notaEn(pulso) {                                   // búsqueda binaria (las notas están ordenadas por inicio)
      let a = 0, b = this.notas.length - 1;
      while (a <= b) { const m = (a + b) >> 1, n = this.notas[m]; if (pulso < n.inicio) b = m - 1; else if (pulso >= n.fin) a = m + 1; else return n; }
      return null;
    }
    alimentar(pulso, tono) {
      if (tono === null) return;
      const nota = this.notaEn(pulso);
      if (!nota) return;
      let doblado = Math.round(tono);
      while (doblado - nota.tono > 6) doblado -= 12;
      while (nota.tono - doblado > 6) doblado += 12;
      const rap = nota.tipo === "R" || nota.tipo === "G";
      const acierto = rap || Math.abs(doblado - nota.tono) <= this.tol;
      if (acierto && !this.aciertos.has(pulso)) { this.aciertos.add(pulso); this.pesoAcertado += nota.peso; }
      this.dibujar(pulso, nota, doblado, acierto);
    }
    dibujar(pulso, nota, doblado, acierto) {          // lo que se ve de lo cantado: no rectifica ni parpadea; la puntuación no depende de esto
      const igual = this.ultimoPulso >= nota.inicio && pulso - this.ultimoPulso >= 0 && pulso - this.ultimoPulso <= 3;
      if (!igual) this.recientes = [];
      this.recientes.push(doblado); if (this.recientes.length > 3) this.recientes.shift();
      this.fallos = acierto ? 0 : this.fallos + 1;
      const antes = igual ? this.cantado.get(this.ultimoPulso) : null;
      let valor;
      if (acierto) valor = [nota.tono, true];
      else if (antes && antes[1] && this.fallos < 3) valor = antes;
      else { const med = [...this.recientes].sort((x, y) => x - y)[this.recientes.length >> 1]; valor = [(antes && !antes[1] && Math.abs(antes[0] - med) <= 1) ? antes[0] : med, false]; }
      const actual = this.cantado.get(pulso);
      if (!(actual && actual[1]) || valor[1]) this.cantado.set(pulso, valor);
      if (igual) for (let g = this.ultimoPulso + 1; g < pulso; g++) this.cantado.set(g, valor);
      this.ultimoPulso = pulso;
    }
    razon(l) {
      const pun = l.notas.filter((n) => n.peso > 0), pulsos = pun.reduce((s, n) => s + n.largo, 0);
      if (!pulsos) return null;
      let ok = 0; pun.forEach((n) => { for (let p = n.inicio; p < n.fin; p++) if (this.aciertos.has(p)) ok++; });
      return ok / pulsos;
    }
    desglose() {
      const doradas = this.notas.filter((n) => n.peso > 1);
      let dorAc = 0; doradas.forEach((n) => { for (let p = n.inicio; p < n.fin; p++) if (this.aciertos.has(p)) dorAc++; });
      const ptsDor = Math.round(9000 * dorAc * 2 / this.total);
      const ptsNotas = Math.round(9000 * this.pesoAcertado / this.total) - ptsDor;
      const razones = this.lineas.map((l) => this.razon(l)).filter((x) => x !== null);
      const pulsos = Math.max(1, this.notas.reduce((s, n) => s + n.largo, 0));
      let ac = 0; this.notas.forEach((n) => { for (let p = n.inicio; p < n.fin; p++) if (this.aciertos.has(p)) ac++; });
      const llenas = razones.filter((x) => x >= 0.9).length;
      const ptsFrases = Math.round(1000 * llenas / this.lineasPuntuan);
      return {notas: ptsNotas, doradas: ptsDor, frases: ptsFrases, precision: Math.round(100 * ac / pulsos), total: ptsNotas + ptsDor + ptsFrases};
    }
  }

  // ---------- Micrófono ----------
  const msAPulso = (ms) => (ms + (K.desfase || 0) - K.gap) * K.bpm / 15000;
  async function abrirFlujo(idDispositivo) {
    if (K.flujo) K.flujo.getTracks().forEach((t) => t.stop());
    if (K.nodo) { try { K.nodo.disconnect(); } catch (e) { /* */ } K.nodo = null; }
    const audio = {echoCancellation: false, noiseSuppression: false, autoGainControl: false, channelCount: {ideal: 2}};
    if (idDispositivo) audio.deviceId = {exact: idDispositivo};
    K.flujo = await navigator.mediaDevices.getUserMedia({audio});
    if (!K.ctx) K.ctx = new (window.AudioContext || window.webkitAudioContext)({latencyHint: "interactive"});
    if (K.ctx.state === "suspended") await K.ctx.resume();
    K.fs = K.ctx.sampleRate;
    if (!K.cargado) {
      const url = URL.createObjectURL(new Blob([CODIGO], {type: "application/javascript"}));
      await K.ctx.audioWorklet.addModule(url);
      K.cargado = true;
    }
    const fuente = K.ctx.createMediaStreamSource(K.flujo);
    K.nodo = new AudioWorkletNode(K.ctx, "captura", {numberOfInputs: 1, numberOfOutputs: 1, channelCount: 2, channelCountMode: "explicit"});
    const mudo = K.ctx.createGain(); mudo.gain.value = 0;
    K.ganancia = K.ctx.createGain(); K.ganancia.gain.value = +($("kp-sens").value || 1);          // sensibilidad del micro (el del iPhone llega muy bajo)
    fuente.connect(K.ganancia); K.ganancia.connect(K.nodo); K.nodo.connect(mudo); mudo.connect(K.ctx.destination);
    K.canales = (K.flujo.getAudioTracks()[0].getSettings().channelCount) || 1;
    K.hist = {a: new Float32Array(BLOQUE * 2), b: new Float32Array(BLOQUE * 2)};
    K.nodo.port.onmessage = (e) => alBloque(e.data);
  }
  function rms(x) { let s = 0; for (let i = 0; i < x.length; i++) s += x[i] * x[i]; return Math.sqrt(s / x.length); }
  function alBloque(m) {
    K.hist.a.copyWithin(0, BLOQUE); K.hist.a.set(m.a, BLOQUE);
    K.hist.b.copyWithin(0, BLOQUE); K.hist.b.set(m.b, BLOQUE);
    if (K.calib) calibrarBloque(m);
    if (!K.jugando) {                                          // en la preparación solo se muestra el nivel
      $("kp-vu1").style.width = Math.min(100, rms(m.a) * 400) + "%"; $("kp-vu2").style.width = Math.min(100, rms(m.dos ? m.b : m.a) * 400) + "%";
      return;
    }
    if (K.pausa || K.girando) return;
    const ms = relojMs() - K.latencia - BLOQUE * 500 / K.fs;
    const pulso = Math.floor(msAPulso(ms));
    K.jug.forEach((j) => {
      const tono = yin(j.canal === 0 ? K.hist.a : K.hist.b, K.fs, j.sonando ? 0.012 : 0.02);
      j.sonando = tono !== null; j.tono = tono; j.tonoMs = performance.now();
      const bl = j.canal === 0 ? m.a : m.b; j.onda = Array.from({length: 24}, (_, k) => bl[Math.floor(k * bl.length / 24)] || 0);
      j.punt.alimentar(pulso, tono);
    });
  }

  function calibrarBloque(m) {
    const c = K.calib, fin = (m.t + 128 / K.fs - c.t0) * 1000;         // instante (ms desde el primer pitido programado) del final del bloque
    for (let i = 0; i < BLOQUE; i++) {
      const nivel = Math.max(Math.abs(m.a[i]), Math.abs(m.b[i])), ms = fin - (BLOQUE - i) * 1000 / K.fs;
      if (ms < 800) c.ruido = Math.max(c.ruido, nivel);                       // el primer tramo, sin pitidos, mide el ruido de la sala
      else if (ms > c.callado && nivel > Math.max(0.05, c.ruido * 2)) { c.oidos.push(ms); c.callado = ms + 500; }
    }
  }
  async function calibrar() {
    const msg = $("kp-cal-msg");
    if (!K.flujo) { if (!(await activarMicro())) return; }
    if (K.calib) return;
    msg.textContent = "🔔 Sube el volumen y acerca el micrófono al altavoz: sonarán 6 pitidos…"; $("kp-calibrar").disabled = true; Previa.detener();
    if (K.ctx.state === "suspended") await K.ctx.resume();
    const t0 = K.ctx.currentTime + 0.3;
    K.calib = {t0, ruido: 0, callado: 0, oidos: []};
    PITIDOS.forEach((p) => {
      const o = K.ctx.createOscillator(), g = K.ctx.createGain(); o.frequency.value = 1000; g.gain.value = 0.7;
      o.connect(g); g.connect(K.ctx.destination); o.start(t0 + p / 1000); o.stop(t0 + p / 1000 + 0.1);
    });
    setTimeout(() => {
      const oidos = K.calib.oidos; K.calib = null; $("kp-calibrar").disabled = false;
      const lat = estimarLatencia(oidos, PITIDOS);
      if (lat === null) { msg.textContent = "⚠️ No he oído bien los pitidos: sube el volumen, acerca el micrófono al altavoz (o a los auriculares) y repite."; return; }
      const v = Math.max(0, Math.min(600, lat)); $("kp-latencia").value = v; guardar("ek_kar_lat", String(v));
      msg.textContent = "✅ Retardo medido y guardado: " + lat + " ms" + (lat > 600 ? " (se ha limitado a 600)" : "");
    }, 7600);
  }
  $("kp-calibrar").onclick = calibrar;

  // Pulso donde cortar la versión corta: la pausa más larga entre frases a los 75-120 s de empezar a cantar (null si la canción ya es corta)
  function corteCorto(modelo) {
    const ls = modelo.lineas.map((l) => ({ini: l.notas[0].ini, fin: l.notas[l.notas.length - 1].ini + l.notas[l.notas.length - 1].dur})).sort((a, b) => a.ini - b.ini);
    if (!ls.length) return null;
    const ms = (b) => K.gap + b * 15000 / K.bpm, primero = ms(ls[0].ini);
    let cantado = ls[0].fin, mejor = null, mejorPausa = -1;
    for (const sig of ls.slice(1)) {
      const en = (ms(cantado) - primero) / 1000;
      if (en > 120 && mejor !== null) break;
      const pausa = sig.ini - cantado;
      if (en >= 75 && pausa >= 0 && pausa > mejorPausa) { mejor = cantado; mejorPausa = pausa; if (en > 120) break; }
      cantado = Math.max(cantado, sig.fin);
    }
    return mejor;
  }

  // ---------- Preparación: usuario del micro 1 y del micro 2 (si la canción es un dúo) y a cantar ----------
  const guardar = (k, v) => { try { localStorage.setItem(k, v); } catch (e) { /* */ } };
  const leer = (k, d) => { try { const v = localStorage.getItem(k); return v === null ? d : v; } catch (e) { return d; } };
  function cabecera(clave) { const c = (K.modelo.cabeceras.find(([k]) => k === clave) || [])[1]; return c || ""; }
  const NUEVO = "__nuevo__", NADIE = "", ELIGE = "__elige__";
  async function jugadoresConocidos() {
    let lista = [];
    try { lista = JSON.parse(leer("ek_kar_jugadores", "[]")); } catch (e) { /* */ }
    try { lista = lista.concat((await api("/api/karaoke/jugadores")).jugadores); } catch (e) { /* */ }
    return [...new Set(lista.filter(Boolean))];
  }
  function rellenarUsuarios(sel, nombres, actual, conNadie, textoNadie) {
    sel.replaceChildren();
    if (conNadie) sel.append(el("option", {value: NADIE, textContent: textoNadie}));
    else sel.append(el("option", {value: ELIGE, textContent: nombres.length ? "Elige un jugador…" : "Añade un jugador con «➕ Nuevo»"}));
    nombres.forEach((n) => sel.append(el("option", {value: n, textContent: "👤 " + n})));
    sel.append(el("option", {value: NUEVO, textContent: "➕ Jugador nuevo…"}));
    sel.value = nombres.includes(actual) || (conNadie && actual === NADIE) ? actual : (conNadie ? NADIE : (nombres[0] !== undefined ? nombres[0] : ELIGE));
    sel.dataset.anterior = sel.value;
  }
  function alCambiarUsuario(sel) {
    if (sel.value === NUEVO) {
      const n = (prompt("Nombre del jugador nuevo:") || "").trim().slice(0, 30);
      if (n) {
        let l = []; try { l = JSON.parse(leer("ek_kar_jugadores", "[]")); } catch (e) { /* */ }
        if (!l.includes(n)) { l.push(n); guardar("ek_kar_jugadores", JSON.stringify(l)); }
        [$("kp-u1"), $("kp-u2")].forEach((o) => { if (!Array.from(o.options).some((x) => x.value === n)) o.insertBefore(el("option", {value: n, textContent: "👤 " + n}), o.options[o.options.length - 1]); });
        sel.value = n;
      } else sel.value = sel.dataset.anterior;
    }
    sel.dataset.anterior = sel.value;
    actualizarCantar();
  }
  $("kp-mas1").onclick = () => { $("kp-u1").value = NUEVO; alCambiarUsuario($("kp-u1")); };
  $("kp-mas2").onclick = () => { $("kp-u2").value = NUEVO; alCambiarUsuario($("kp-u2")); };
  $("kp-u1").onchange = () => alCambiarUsuario($("kp-u1"));
  $("kp-u2").onchange = () => alCambiarUsuario($("kp-u2"));
  async function preparar(nombre, fiesta) {
    K.fiesta = fiesta || null;
    let d;
    try { d = await api("/api/cancion?c=" + encodeURIComponent(nombre)); } catch (e) { alert(e.message); return; }
    K.nombre = nombre; K.modelo = d.modelo; K.medios = d.medios; K.gap = d.modelo.gap; K.bpm = parseFloat(String(d.modelo.bpm).replace(",", ".")) || 300;
    const duo = !!d.modelo.cantantes || d.modelo.lineas.some((l) => l.voz !== 1);
    K.duo = duo;
    $("kp-nombre").textContent = cabecera("TITLE") || nombre; $("kp-artista").textContent = cabecera("ARTIST");
    const total = d.modelo.lineas.length ? Math.round(Math.max(...d.modelo.lineas.map((l) => l.notas[l.notas.length - 1].ini + l.notas[l.notas.length - 1].dur)) * 15 / K.bpm) : 0;
    $("kp-info").textContent = (duo ? "👥 Dúo" : "🎤 Un solo cantante") + " · " + d.modelo.lineas.length + " frases · " + Math.floor(total / 60) + ":" + String(total % 60).padStart(2, "0") + " de canto";
    K.videoUrl = null; $("kp-video-msg").textContent = "";
    if (d.medios.video) {
      $("kp-video-msg").textContent = "🎞️ Comprobando el vídeo…";
      resolverVideo(nombre, (e) => { $("kp-video-msg").textContent = textoConversion(e) + ". Puedes cantar ya sin vídeo."; }, () => K.nombre === nombre)
        .then((url) => { if (K.nombre !== nombre) return; K.videoUrl = url; $("kp-video-msg").textContent = url ? "🎞️ Vídeo listo." : "⚠️ No se ha podido preparar el vídeo: se canta sin él."; });
    }
    const cv = $("kp-cover"); cv.hidden = !d.medios.cover; if (d.medios.cover) cv.src = urlMedio(nombre, d.medios.cover);
    $("kp-sens").value = leer("ek_kar_sens", /iPhone|iPad/.test(navigator.userAgent) ? "3" : "1"); if (K.ganancia) K.ganancia.gain.value = +$("kp-sens").value;
    $("kp-latencia").value = leer("ek_kar_lat", "150"); $("kp-dificultad").value = leer("ek_kar_dif", "2");
    const cant = d.modelo.cantantes || [];
    K.alterna = false; $("kp-alterna").value = "0"; $("kp-alterna-fila").hidden = duo;          // canción de un solo cantante: se puede cantar entre dos, a frases alternas
    $("kp-micro2").hidden = !duo;
    $("kp-voz1").textContent = duo ? "· voz de " + (cant[0] || "la voz 1") : "";
    $("kp-voz2").textContent = duo ? "· voz de " + (cant[1] || "la voz 2") : "";
    delete $("kp-parte").dataset.modo;
    const nombres = await jugadoresConocidos();
    rellenarUsuarios($("kp-u1"), nombres, leer("ek_kar_u1", ""), false);
    rellenarUsuarios($("kp-u2"), nombres, leer("ek_kar_u2", ""), true, "— Nadie: canto yo las dos voces");
    K.corte = corteCorto(d.modelo);
    $("kp-largo-fila").hidden = K.corte === null; activar("#kp-largo", "completa");
    $("kp-letra").value = leer("ek_kar_letra", "completa");
    const hay = !!d.medios.instrumental;
    document.querySelector('#kp-version [data-v="mia"]').disabled = !hay;
    if (!hay) activar("#kp-version", "original");
    if (fiesta) {                                   // modo fiesta: jugador, versión y letra vienen de la fiesta
      const sel = $("kp-u1"); if (!Array.from(sel.options).some((x) => x.value === fiesta.jugador)) sel.insertBefore(el("option", {value: fiesta.jugador, textContent: fiesta.jugador}), sel.firstChild);
      sel.value = fiesta.jugador; $("kp-u2").value = NADIE;
      if (K.corte !== null) activar("#kp-largo", fiesta.corta ? "corta" : "completa");
      if (hay && fiesta.propia) activar("#kp-version", "mia");
      $("kp-letra").value = fiesta.letra || "completa";
    }
    $("kp-record").textContent = "";
    $("kp-consejo").replaceChildren();
    api("/api/karaoke/consejo?c=" + encodeURIComponent(nombre)).then((r) => {             // quién encaja con esta canción según lo que ha cantado cada uno (uno por voz en un dúo)
      if (K.nombre === nombre && r.consejos.length) $("kp-consejo").replaceChildren(...r.consejos.map((x) => el("div", {className: x.bien ? "bien" : "ojo", textContent: (x.bien ? "🎯 " : "⚠️ ") + x.texto})),
        el("small", {className: "nota", textContent: "Según el tono de las canciones que ha cantado cada uno"}));
    }).catch(() => {});
    api("/api/karaoke/historial?c=" + encodeURIComponent(nombre)).then((h) => { if (h.mejores.length) $("kp-record").textContent = "🏆 Récord: " + h.mejores[0].puntos + " puntos (" + h.mejores[0].jugador + (h.mejores[0].cantante ? ", " + h.mejores[0].cantante : "") + ") · cantada " + h.veces + (h.veces === 1 ? " vez" : " veces"); }).catch(() => {});
    $("kar-prep").hidden = false;
    actualizarCantar();
    if (!K.flujo && navigator.permissions && navigator.permissions.query) {          // si el permiso del micrófono ya está dado, se activa solo
      try { const p = await navigator.permissions.query({name: "microphone"}); if (p.state === "granted") activarMicro(); } catch (e) { /* */ }
    }
  }
  function activar(cont, valor) { document.querySelectorAll(cont + " button").forEach((b) => b.classList.toggle("sel", b.dataset.v === valor)); }
  const valorActivo = (cont) => { const b = document.querySelector(cont + " button.sel"); return b ? b.dataset.v : null; };
  const dosMicros = () => (K.duo || K.alterna) && $("kp-u2").value !== NADIE && $("kp-u2").value !== NUEVO;
  // Qué voz canta cada micro en un dúo
  function ponerPartes() {
    const fila = $("kp-parte-fila"), sel = $("kp-parte"), cant = (K.modelo && K.modelo.cantantes) || [], dos = K.duo && dosMicros();
    fila.hidden = !K.duo;
    if (!K.duo) return;
    const modo = dos ? "dos" : "uno";
    if (sel.dataset.modo === modo) return;
    sel.dataset.modo = modo;
    const v1 = "voz 1" + (cant[0] ? " (" + cant[0] + ")" : ""), v2 = "voz 2" + (cant[1] ? " (" + cant[1] + ")" : "");
    const ops = dos ? [["n", "Micro 1: " + v1 + " · Micro 2: " + v2], ["s", "Micro 1: " + v2 + " · Micro 2: " + v1], ["b", "Los dos cantan las dos voces"]]
                    : [["0", "Las dos voces"], ["1", "Solo la " + v1], ["2", "Solo la " + v2]];
    sel.replaceChildren(...ops.map(([v, t]) => el("option", {value: v, textContent: t})));
    sel.value = ops[0][0];
  }
  function actualizarCantar() {
    ponerPartes();
    $("kp-col1").value = String(indiceColor($("kp-u1").value)); $("kp-col2").value = String(indiceColor($("kp-u2").value));
    $("kp-av1").value = avatarDe($("kp-u1").value); $("kp-av2").value = avatarDe($("kp-u2").value);
    const b = $("kp-cantar"), msg = $("kp-mic-msg");
    if (!K.flujo) { b.textContent = "🎤 Activar el micrófono"; b.disabled = false; msg.textContent = "Para cantar hace falta el micrófono: el navegador pedirá permiso." + (/iPhone|iPad/.test(navigator.userAgent) ? " Para que no lo pregunte cada vez: toca «aA» en la barra de Safari → Configuración del sitio web → Micrófono → Permitir (si usas el icono de la pantalla de inicio, iOS lo pregunta siempre)." : " (solo la primera vez)"); return; }
    const falta2 = dosMicros() && K.canales < 2;
    const sinJugador = $("kp-u1").value === NUEVO || $("kp-u1").value === ELIGE;
    b.textContent = "▶ ¡A cantar!"; b.disabled = falta2 || sinJugador;
    msg.textContent = falta2 ? "⚠️ Este micrófono es de un solo canal: para dos cantantes hace falta una entrada estéreo (por ejemplo, el receptor USB de dos micros en el PC). Pon «Nadie» en el micro 2." :
      (sinJugador ? "👤 Elige o añade el jugador del micro 1 para poder cantar." : "✅ Micrófono activo (" + K.canales + (K.canales === 1 ? " canal" : " canales") + "). Si quieres comprobarlo, mira las barras en Opciones.");
  }
  document.querySelectorAll("#kp-version button").forEach((b) => { b.onclick = () => { if (!b.disabled) activar("#kp-version", b.dataset.v); }; });
  document.querySelectorAll("#kp-largo button").forEach((b) => { b.onclick = () => activar("#kp-largo", b.dataset.v); });
  $("kp-sens").onchange = () => { guardar("ek_kar_sens", $("kp-sens").value); if (K.ganancia) K.ganancia.gain.value = +$("kp-sens").value; };
  $("kp-cerrar").onclick = () => { Previa.detener(); $("kar-prep").hidden = true; liberarMicro(); if (K.fiesta) K.fiesta.alSalir(); };
  [1, 2].forEach((i) => {
    const sel = $("kp-av" + i); sel.replaceChildren(...AVATARES.map((a) => el("option", {value: a, textContent: a})));
    sel.onchange = () => guardar("ek_kar_av_" + $("kp-u" + i).value, sel.value);
  });
  $("kp-prev").checked = Previa.activa(); $("kp-prev").onchange = () => { guardar("ek_kar_prev", $("kp-prev").checked ? "1" : "0"); if (!$("kp-prev").checked) Previa.detener(); };
  $("kp-oir").onclick = () => { if (Previa.actual === K.nombre) Previa.detener(); else Previa.programar(K.nombre, 0); };
  [1, 2].forEach((i) => {
    const sel = $("kp-col" + i); sel.replaceChildren(...PALETA.map(([n, c], k) => el("option", {value: String(k), textContent: "● " + n, style: "color:" + c})));
    sel.onchange = () => guardar("ek_kar_colidx_" + $("kp-u" + i).value, sel.value);
  });
  $("kp-alterna").onchange = () => { K.alterna = $("kp-alterna").value === "1"; $("kp-micro2").hidden = !K.alterna; actualizarCantar(); };
  async function activarMicro() {
    if (!navigator.mediaDevices || !window.isSecureContext) { $("kp-mic-msg").textContent = "⚠️ El micrófono necesita una conexión segura: abre la aplicación por su dirección https."; return false; }
    try {
      await abrirFlujo($("kp-dispositivo").value || null);
      const lista = (await navigator.mediaDevices.enumerateDevices()).filter((d) => d.kind === "audioinput");
      const s = $("kp-dispositivo"), actual = K.flujo.getAudioTracks()[0].getSettings().deviceId;
      s.replaceChildren(...lista.map((d, i) => el("option", {value: d.deviceId, textContent: d.label || "Micrófono " + (i + 1), selected: d.deviceId === actual})));
      s.hidden = lista.length < 2; $("kp-nivel").hidden = false; $("kp-vu2-caja").hidden = K.canales < 2;
    } catch (e) { $("kp-mic-msg").textContent = "⚠️ " + (e.name === "NotAllowedError" ? "Permiso del micrófono denegado: actívalo en el navegador." : e.message || e.name); return false; }
    actualizarCantar();
    return true;
  }
  $("kp-dispositivo").onchange = () => activarMicro();
  $("kp-cantar").onclick = async () => { if (!K.flujo) { await activarMicro(); return; } empezar(); };

  // ---------- Juego ----------
  function empezar() {
    Previa.detener();
    const version = valorActivo("#kp-version"), duo = K.duo;
    const u1 = $("kp-u1").value, u2 = $("kp-u2").value, n = (duo || K.alterna) && u2 !== NADIE && u2 !== NUEVO ? 2 : 1;
    guardar("ek_kar_u1", u1); guardar("ek_kar_u2", u2); guardar("ek_kar_lat", $("kp-latencia").value); guardar("ek_kar_sens", $("kp-sens").value); guardar("ek_kar_dif", $("kp-dificultad").value);
    K.latencia = parseFloat($("kp-latencia").value) || 0; K.tolerancia = +$("kp-dificultad").value; K.version = version;
    K.corta = K.corte !== null && valorActivo("#kp-largo") === "corta"; K.modoLetra = $("kp-letra").value; guardar("ek_kar_letra", K.modoLetra);
    K.desfase = parseFloat(leer("ek_kar_des_" + K.nombre, "0")) || 0;
    K.jug = [];
    for (let i = 0; i < n; i++) {
      const parte = $("kp-parte").value;                                  // un micro: «0» las dos voces, «1» o «2»; dos micros: «n» normal, «s» cambiadas, «b» los dos las dos voces
      const voz = !duo ? 0 : (n === 2 ? (parte === "b" ? 0 : parte === "s" ? 2 - i : i + 1) : (+parte || 0));
      const base = lineasDe(K.modelo, voz);
      const lineas = (!duo && n === 2 ? base.filter((_, ix) => Math.floor(ix / 2) % 2 === i) : base).filter((l) => !K.corta || l.notas[0].inicio < K.corte);     // sin dúo: las frases se alternan de dos en dos
      const notas = lineas.flatMap((l) => l.notas);
      K.jug.push({nombre: (i === 0 ? u1 : u2) || "Jugador " + (i + 1), canal: i, voz, color: colorDe(i === 0 ? u1 : u2, i), avatar: avatarDe((i === 0 ? u1 : u2) || "Jugador " + (i + 1)), lineas,
        punt: new Puntuador(lineas, K.tolerancia), tono: null, tonoMs: 0, sonando: false, puntos: 0, sigLinea: 0, media: 0, cuenta: 0, onda: null, razon: 0, msgDesde: 0, racha: 0, mejorRacha: 0, msg: null, msgHasta: 0,
        lo: Math.min(...notas.map((x) => x.tono)) - 1, hi: Math.max(...notas.map((x) => x.tono)) + 1});
    }
    K.video = $("kj-video"); K.audio = $("kj-audio");
    const original = K.medios.mp3, instr = K.medios.instrumental;
    const fichero = version === "mia" && instr ? instr : (original || instr);
    K.audio.src = fichero ? urlMedio(K.nombre, fichero) : ""; K.audio.volume = 1;
    fetch(urlMedio(K.nombre, (version === "mia" && instr ? K.modelo.cabeceras.find(([k]) => k === "INSTRUMENTAL")[1] : cabecera("MP3")) + ".gain")).then((r) => r.ok ? r.text() : "0")
      .then((t) => { const db = parseFloat(t); if (isFinite(db)) { K.volBase = Math.min(1, Math.pow(10, db / 20)); K.audio.volume = K.volBase * K.vol; } }).catch(() => {});
    K.volBase = 1;
    K.video.removeAttribute("src"); if (K.videoUrl) K.video.src = K.videoUrl; K.video.muted = !!fichero;
    K.ultimoFin = K.corta ? K.corte : Math.max(...K.jug.flatMap((j) => j.lineas.map((l) => l.notas[l.notas.length - 1].fin)));
    K.vol = 1; $("kj-vol").value = 100; actualizarMenuAjustes();
    $("kar-prep").hidden = true; $("kar-juego").hidden = false; $("kj-final").hidden = true; $("kj-menu").hidden = true;
    K.audio.currentTime = 0; K.video.currentTime = 0; K.reloj = null; K.fin = false; K.pausa = false; K.jugando = true;
    if (K.ctx && K.ctx.state === "suspended") K.ctx.resume();
    (fichero ? K.audio : K.video).play().catch(() => {});
    if (K.videoUrl) K.video.play().catch(() => {});
    K.audio.onended = () => finalizar();
    K.girando = false; K.pausaGiro = false; medirMargenes(); mantenerDespierto(true);
    comprobarGiro();                                 // en el móvil en vertical: se pausa y se pide girarlo
    cancelAnimationFrame(K.raf); K.raf = requestAnimationFrame(bucle);
  }
  // En el móvil el juego solo se ve bien en horizontal: en vertical se pausa y se pide girar el aparato; al girarlo, sigue solo
  const esVertical = () => matchMedia("(pointer: coarse)").matches && innerHeight > innerWidth;
  function comprobarGiro() {
    const aviso = $("kj-girar");
    if (!K.jugando || K.fin) { aviso.hidden = true; return; }
    const v = esVertical();
    if (v && !K.girando) {
      K.girando = true; aviso.hidden = false;
      if (!K.pausa) { K.pausaGiro = true; K.audio.pause(); K.video.pause(); }
    } else if (!v && K.girando) {
      K.girando = false; aviso.hidden = true;
      if (K.pausaGiro) { K.pausaGiro = false; if (!K.pausa) { if (K.audio.src) K.audio.play().catch(() => {}); if (K.videoUrl) K.video.play().catch(() => {}); else if (!K.audio.src) K.video.play().catch(() => {}); } }
      medirMargenes();
    }
  }
  window.addEventListener("resize", () => { medirMargenes(); comprobarGiro(); });
  window.addEventListener("orientationchange", () => setTimeout(() => { medirMargenes(); comprobarGiro(); }, 150));
  // Margen de seguridad (isla dinámica, esquinas redondeadas, barra inferior): la letra y los paneles se dibujan dentro
  function medirMargenes() {
    const sonda = $("kj-margenes"), c = getComputedStyle(sonda);
    K.ins = {t: parseFloat(c.paddingTop) || 0, r: parseFloat(c.paddingRight) || 0, b: parseFloat(c.paddingBottom) || 0, l: parseFloat(c.paddingLeft) || 0};
  }
  const vgap = () => parseFloat((cabecera("VIDEOGAP") || "0").replace(",", ".")) || 0;
  // Pantalla encendida mientras se canta (en el iPhone se atenúa y se apaga si no se toca): Wake Lock y, si no existe, un vídeo diminuto en bucle
  const MINI_VIDEO = "data:video/mp4;base64,AAAAIGZ0eXBpc29tAAACAGlzb21pc28yYXZjMW1wNDEAAAN3bW9vdgAAAGxtdmhkAAAAAAAAAAAAAAAAAAAD6AAAA+gAAQAAAQAAAAAAAAAAAAAAAAEAAAAAAAAAAAAAAAAAAAABAAAAAAAAAAAAAAAAAABAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAgAAAqJ0cmFrAAAAXHRraGQAAAADAAAAAAAAAAAAAAABAAAAAAAAA+gAAAAAAAAAAAAAAAAAAAAAAAEAAAAAAAAAAAAAAAAAAAABAAAAAAAAAAAAAAAAAABAAAAAABAAAAAQAAAAAAAkZWR0cwAAABxlbHN0AAAAAAAAAAEAAAPoAAAQAAABAAAAAAIabWRpYQAAACBtZGhkAAAAAAAAAAAAAAAAAAAoAAAAKABVxAAAAAAALWhkbHIAAAAAAAAAAHZpZGUAAAAAAAAAAAAAAABWaWRlb0hhbmRsZXIAAAABxW1pbmYAAAAUdm1oZAAAAAEAAAAAAAAAAAAAACRkaW5mAAAAHGRyZWYAAAAAAAAAAQAAAAx1cmwgAAAAAQAAAYVzdGJsAAAAwXN0c2QAAAAAAAAAAQAAALFhdmMxAAAAAAAAAAEAAAAAAAAAAAAAAAAAAAAAABAAEABIAAAASAAAAAAAAAABFExhdmM2My4xLjEwMiBsaWJ4MjY0AAAAAAAAAAAAAAAAGP//AAAAN2F2Y0MBZAAK/+EAGWdkAAqscgRewEQAAAMABAAAAwAoPEiWEYABAAdo6EODksiw/fj4AAAAABBwYXNwAAAAAQAAAAEAAAAUYnRydAAAAAAAABdYAAAAAAAAABhzdHRzAAAAAAAAAAEAAAAFAAAIAAAAABRzdHNzAAAAAAAAAAEAAAABAAAAOGN0dHMAAAAAAAAABQAAAAEAABAAAAAAAQAAKAAAAAABAAAQAAAAAAEAAAAAAAAAAQAACAAAAAAcc3RzYwAAAAAAAAABAAAAAQAAAAUAAAABAAAAKHN0c3oAAAAAAAAAAAAAAAUAAAK3AAAADQAAAA0AAAANAAAADQAAABRzdGNvAAAAAAAAAAEAAAOnAAAAYXVkdGEAAABZbWV0YQAAAAAAAAAhaGRscgAAAAAAAAAAbWRpcmFwcGwAAAAAAAAAAAAAAAAsaWxzdAAAACSpdG9vAAAAHGRhdGEAAAABAAAAAExhdmY2My4xLjEwMgAAAAhmcmVlAAAC821kYXQAAAKhBgX//53cRem95tlIt5Ys2CDZI+7veDI2NCAtIGNvcmUgMTY1IC0gSC4yNjQvTVBFRy00IEFWQyBjb2RlYyAtIENvcHlsZWZ0IDIwMDMtMjAyNSAtIGh0dHA6Ly93d3cudmlkZW9sYW4ub3JnL3gyNjQuaHRtbCAtIG9wdGlvbnM6IGNhYmFjPTEgcmVmPTE2IGRlYmxvY2s9MTowOjAgYW5hbHlzZT0weDM6MHgxMzMgbWU9dW1oIHN1Ym1lPTEwIHBzeT0xIHBzeV9yZD0xLjAwOjAuMDAgbWl4ZWRfcmVmPTEgbWVfcmFuZ2U9MjQgY2hyb21hX21lPTEgdHJlbGxpcz0yIDh4OGRjdD0xIGNxbT0wIGRlYWR6b25lPTIxLDExIGZhc3RfcHNraXA9MSBjaHJvbWFfcXBfb2Zmc2V0PS0yIHRocmVhZHM9MSBsb29rYWhlYWRfdGhyZWFkcz0xIHNsaWNlZF90aHJlYWRzPTAgbnI9MCBkZWNpbWF0ZT0xIGludGVybGFjZWQ9MCBibHVyYXlfY29tcGF0PTAgY29uc3RyYWluZWRfaW50cmE9MCBiZnJhbWVzPTggYl9weXJhbWlkPTIgYl9hZGFwdD0yIGJfYmlhcz0wIGRpcmVjdD0zIHdlaWdodGI9MSBvcGVuX2dvcD0wIHdlaWdodHA9MiBrZXlpbnQ9MjUwIGtleWludF9taW49NSBzY2VuZWN1dD00MCBpbnRyYV9yZWZyZXNoPTAgcmNfbG9va2FoZWFkPTYwIHJjPWNyZiBtYnRyZWU9MSBjcmY9NDAuMCBxY29tcD0wLjYwIHFwbWluPTAgcXBtYXg9NjkgcXBzdGVwPTQgaXBfcmF0aW89MS40MCBhcT0xOjEuMDAAgAAAAA5liIEAAl/+3iPAph5JgQAAAAlBmgiNiH//nIAAAAAJQZ4QRxBD/+CBAAAACQGeGCaIf//igAAAAAkBnhhtSH//4oE=";
  async function mantenerDespierto(si) {
    try {
      if (si) {
        // El vídeo diminuto solo se usa si no hay Wake Lock: en el iPhone, reproducir otro vídeo mientras se graba puede bajar el volumen del micrófono
        if ("wakeLock" in navigator) { if (!K.wl) { K.wl = await navigator.wakeLock.request("screen"); K.wl.addEventListener("release", () => { K.wl = null; }); } }
        else { const v = $("kj-despierto"); if (!v.getAttribute("src")) v.src = MINI_VIDEO; v.play().catch(() => {}); }
      } else {
        if (K.wl) { K.wl.release().catch(() => {}); K.wl = null; }
        $("kj-despierto").pause();
      }
    } catch (e) { /* sin esta función se atenúa como siempre */ }
  }
  document.addEventListener("visibilitychange", () => { if (document.visibilityState === "visible" && K.jugando && !K.wl) mantenerDespierto(true); });
  function maestro() { return K.audio.src ? K.audio : K.video; }
  // Reloj suave: currentTime se actualiza a saltos (cada tanda de audio); entre salto y salto se avanza con el reloj del sistema
  function relojMs() {
    const m = maestro(), ahora = performance.now(), pos = m.currentTime * 1000;
    const r = K.reloj || (K.reloj = {pos: -1, en: ahora});
    if (pos !== r.pos) { r.pos = pos; r.en = ahora; }
    return (K.pausa || m.paused) ? pos : pos + Math.min(120, ahora - r.en);
  }
  function bucle(ahora) {
    if (!K.jugando) return;
    K.raf = requestAnimationFrame(bucle);
    const m = maestro();
    if (K.videoUrl && !K.video.getAttribute("src")) { K.video.src = K.videoUrl; K.video.currentTime = m.currentTime; K.video.play().catch(() => {}); }     // el vídeo terminó de prepararse con la canción ya en marcha
    if (K.audio.src && K.videoUrl && !K.pausa && Math.abs(K.video.currentTime - K.audio.currentTime - vgap()) > 0.25) K.video.currentTime = Math.max(0, K.audio.currentTime + vgap());
    const reloj = relojMs();
    dibujar(reloj, ahora);
    const salto = objetivoSalto(m.currentTime * 1000);
    $("kj-saltar").hidden = salto === null || K.pausa;
    if (!K.fin && m.currentTime * 1000 > msAPulsoInverso(K.ultimoFin) + 2500) finalizar();
  }
  const msAPulsoInverso = (pulso) => K.gap + pulso * 15000 / K.bpm;
  function ajustarLienzo() {
    if (K.lienzoPrueba) return K.lienzoPrueba;
    const c = $("kj-lienzo"), r = window.devicePixelRatio || 1;
    if (c.width !== Math.round(c.clientWidth * r) || c.height !== Math.round(c.clientHeight * r)) { c.width = Math.round(c.clientWidth * r); c.height = Math.round(c.clientHeight * r); }
    const g = c.getContext("2d"); g.setTransform(r, 0, 0, r, 0, 0);
    return [g, c.clientWidth, c.clientHeight];
  }
  function redondo(g, x, y, w, h, r) { r = Math.min(r, h / 2, w / 2); g.beginPath(); g.moveTo(x + r, y); g.arcTo(x + w, y, x + w, y + h, r); g.arcTo(x + w, y + h, x, y + h, r); g.arcTo(x, y + h, x, y, r); g.arcTo(x, y, x + w, y, r); g.closePath(); }
  function dibujar(ms, ahora) {
    const [g, W0, H0] = ajustarLienzo();
    g.clearRect(0, 0, W0, H0);
    if (!K.videoUrl) fondoAnimado(g, W0, H0, ms);
    const ins = K.ins || {t: 0, r: 0, b: 0, l: 0}, W = W0 - ins.l - ins.r, H = H0 - ins.t - ins.b;
    g.save(); g.translate(ins.l, ins.t);
    const n = K.jug.length, des = K.desfase || 0, pulso = msAPulso(ms), area = H / n, t = ms / 1000;
    if (ahora - K.ultimaPuntuacion > 250) { K.ultimaPuntuacion = ahora; K.jug.forEach((j) => { j.puntos = j.punt.desglose().total; }); }
    // comentario al terminar cada frase y rachas
    K.jug.forEach((j) => {
      while (j.sigLinea < j.lineas.length && pulso > j.lineas[j.sigLinea].notas[j.lineas[j.sigLinea].notas.length - 1].fin + 400 * K.bpm / 15000) {
        const razon = j.punt.razon(j.lineas[j.sigLinea]); j.sigLinea++;
        if (razon === null) continue;
        j.racha = razon >= 0.7 ? j.racha + 1 : 0; j.mejorRacha = Math.max(j.mejorRacha, j.racha);
        j.msg = (razon >= 0.9 ? "¡Perfecto! ⭐" : razon >= 0.7 ? "¡Muy bien!" : razon >= 0.4 ? "Bien" : razon > 0.1 ? "¡Ánimo!" : "") + (j.racha >= 3 ? "  🔥 ¡Racha x" + j.racha + "!" : "");
        j.razon = razon; j.msgDesde = ahora; j.msgHasta = ahora + 1600;
        j.media = (j.media * j.cuenta + razon) / (j.cuenta + 1); j.cuenta++;
      }
    });
    K.jug.forEach((j, i) => pista(g, j, i, W, area, ahora, ms, pulso, t));
    barraProgreso(g, W, H, ms);
    const quedan = Math.max(0, Math.round((K.duracionMs() - ms) / 1000));
    g.font = "800 " + (H / 22) + "px system-ui,sans-serif"; g.textAlign = "left"; g.textBaseline = "alphabetic";
    texto(g, "-" + Math.floor(quedan / 60) + ":" + String(quedan % 60).padStart(2, "0"), W * 0.06, H * 0.08, "#fff");
    g.restore();
  }
  K.duracionMs = () => { const m = maestro(), d = m.duration; return isFinite(d) && d > 0 ? d * 1000 : msAPulsoInverso(K.ultimoFin) + 2500; };
  function texto(g, s, x, y, color) { g.lineJoin = "round"; g.lineWidth = Math.max(3, parseFloat(g.font.split("px")[0].split(" ").pop()) / 7); g.strokeStyle = "rgba(0,0,0,.85)"; g.strokeText(s, x, y); g.fillStyle = color; g.fillText(s, x, y); }
  const colorNota = (r) => r >= 0.7 ? "#66bb6a" : r >= 0.4 ? "#ffca28" : "#ef5350";
  function estrella(g, cx, cy, r, color) {
    g.beginPath();
    for (let i = 0; i < 10; i++) { const rr = i % 2 ? r * 0.45 : r, a = Math.PI * i / 5, px = cx + rr * Math.sin(a), py = cy - rr * Math.cos(a); if (i) g.lineTo(px, py); else g.moveTo(px, py); }
    g.closePath(); g.fillStyle = color; g.fill();
  }
  // Frase visible: sigue en pantalla un poco después de acabar (retardo del micro y margen)
  function lineaVisible(j, pulso) {
    const mantener = (K.latencia + 250) * K.bpm / 15000;
    for (let q = 0; q < j.lineas.length; q++) if (j.lineas[q].notas[j.lineas[q].notas.length - 1].fin + mantener > pulso) return q;
    return j.lineas.length - 1;
  }
  function textosFrase(linea, pulso, modo) {
    // «huecos»: cada dos sílabas una se oculta; «oculta»: todas; lo oculto se descubre al pasar su momento
    return linea.notas.map((nt, i) => {
      if (!modo || modo === "completa" || pulso >= nt.fin) return nt.texto;
      return (modo === "huecos" && i % 2 === 0) ? nt.texto : nt.texto.replace(/\S/g, "·");
    });
  }
  // Sin vídeo: círculos de colores que palpitan al ritmo de la canción
  function fondoAnimado(g, W, H, ms) {
    const fase = ((ms / 1000) * K.bpm / 240) % 1, hue = (ms / 60) % 360;
    for (let c = 0; c < 7; c++) {
      const x = W * (0.12 + 0.76 * ((c * 0.381 + ms / 25000) % 1)), y = H * (0.15 + 0.7 * ((c * 0.618) % 1));
      g.globalAlpha = 0.16; g.fillStyle = "hsl(" + ((hue + c * 50) % 360) + ",80%,55%)";
      g.beginPath(); g.arc(x, y, H * (0.14 + 0.05 * Math.sin(ms / 900 + c) + 0.08 * (1 - fase)), 0, 6.3); g.fill();
    }
    g.globalAlpha = 1;
  }
  function pista(g, j, i, W, area, ahora, ms, pulso, t) {
    if (!j.lineas.length) return;
    const top = i * area, idx = lineaVisible(j, pulso), l = j.lineas[idx], nts = l.notas;
    const ini = nts[0].inicio, fin = nts[nts.length - 1].fin, pulsos = Math.max(1, fin - ini);
    const izq = W * 0.12, ancho = W * 0.84, paso = area * 0.022, centro = top + area * 0.38;
    const medio = nts.reduce((s, x) => s + x.tono, 0) / nts.length;
    const X = (b) => izq + ancho * (b - ini) / pulsos, Y = (p) => centro - Math.max(-12, Math.min(12, p - medio)) * paso;
    g.fillStyle = "rgba(0,0,0,.6)"; g.fillRect(0, top + area * 0.04, W, area * 0.94);
    onda(g, j, i, W, top + area * 0.28, area * 0.16);
    // notas de la frase
    nts.forEach((nt) => {
      g.fillStyle = nt.peso > 1 ? "#ffca28" : nt.tipo === "F" ? "rgba(255,255,255,.33)" : "rgba(255,255,255,.6)";
      redondo(g, X(nt.inicio), Y(nt.tono) - paso, Math.max(2, X(nt.fin) - X(nt.inicio) - 3), paso * 2, paso); g.fill();
    });
    // lo cantado: acierto con el color del jugador, fallo en rojo; el extremo avanza suave
    const ultimo = j.punt.ultimoPulso === undefined ? -1 : j.punt.ultimoPulso, objetivo = ultimo + 1;
    j.cabeza = (j.cabeza > objetivo || objetivo - j.cabeza > 8 || j.cabeza === undefined) ? objetivo : j.cabeza + (objetivo - j.cabeza) * 0.25;
    let desde = null, tono = 0, ok = false;
    const volcar = (hasta) => {
      if (desde === null) return;
      const fino = hasta === objetivo ? Math.max(desde + 0.5, Math.min(hasta, j.cabeza)) : hasta;
      g.fillStyle = ok ? j.color : "rgba(239,83,80,.87)";
      redondo(g, X(desde), Y(tono) - paso, Math.max(2, X(fino) - X(desde) - 3), paso * 2, paso); g.fill(); desde = null;
    };
    for (let p = ini; p < fin && p <= ultimo; p++) {
      const v = j.punt.cantado.get(p);
      if (!v) { volcar(p); continue; }
      if (desde !== null && (v[0] !== tono || v[1] !== ok)) volcar(p);
      if (desde === null) { desde = p; tono = v[0]; ok = v[1]; }
    }
    volcar(Math.min(fin, ultimo + 1));
    // notas doradas: destellos, chispas al acertar y estrella al clavarlas
    nts.forEach((nt) => {
      if (nt.peso <= 1) return;
      const a = X(nt.inicio), b = X(nt.fin), y = Y(nt.tono);
      for (let k = 0; k < 3; k++) {
        const pulsoBrillo = Math.abs(Math.sin(t * 4 + k * 2.1 + nt.inicio)), px = a + (b - a) * ((k * 0.37 + 0.12 + nt.inicio * 0.13) % 1);
        estrella(g, px, y + (k % 2 ? paso : -paso), paso * 0.9 * pulsoBrillo, "#fff59d");
      }
      const ult = j.punt.cantado.get(ultimo);
      if (pulso >= nt.inicio && pulso < nt.fin + 2 && ultimo >= nt.inicio && ult && ult[1]) {
        const cx = X(Math.min(pulso, nt.fin));
        for (let k = 0; k < 12; k++) {
          const vida = (t * 2.2 + k / 12) % 1, ang = k * 0.524 + nt.inicio, lejos = paso * (0.8 + vida * 4);
          estrella(g, cx + lejos * Math.cos(ang), y + lejos * Math.sin(ang), paso * 0.7 * (1 - vida), k % 2 ? "#fff" : "#ffd600");
        }
      }
      const desdeFin = (pulso - nt.fin) * 15000 / K.bpm;
      if (desdeFin >= 0 && desdeFin <= 700) {
        let todo = true; for (let p = nt.inicio; p < nt.fin; p++) { const v = j.punt.cantado.get(p); if (!v || !v[1]) { todo = false; break; } }
        if (todo) { const cre = desdeFin / 700; estrella(g, (a + b) / 2, y, paso * (2 + cre * 5), "rgba(255,214,0," + (1 - cre) + ")"); }
      }
    });
    // letra sílaba a sílaba
    let tam = area * 0.11; g.textBaseline = "alphabetic"; g.textAlign = "left";
    const tx = textosFrase(l, pulso, K.modoLetra);
    const medir = () => { g.font = "800 " + tam + "px system-ui,sans-serif"; return tx.map((s) => g.measureText(s).width); };
    let an = medir(), total = an.reduce((a, b) => a + b, 0);
    if (total > ancho) { tam *= ancho / total; an = medir(); total = an.reduce((a, b) => a + b, 0); }
    let cx = (W - total) / 2;
    nts.forEach((nt, k) => { texto(g, tx[k], cx, top + area * 0.8, pulso >= nt.fin ? j.color : pulso >= nt.inicio ? "#ffee58" : "#fff"); cx += an[k]; });
    const sig = j.lineas[idx + 1];
    if (sig) { g.font = "700 " + (area * 0.065) + "px system-ui,sans-serif"; g.textAlign = "center"; texto(g, textosFrase(sig, pulso, K.modoLetra).join(""), W / 2, top + area * 0.93, "#b0bec5"); }
    // cuenta atrás en las pausas largas
    const espera = (ini - pulso) * 15 / K.bpm;
    g.textAlign = "center";
    if (espera > 3) { g.font = "800 " + (area * 0.10) + "px system-ui,sans-serif"; texto(g, String(Math.round(espera)), W / 2, top + area * 0.2, j.color); }
    // nombre, puntos y medidor de frases
    g.textAlign = "right"; g.font = "800 " + (area * 0.08) + "px system-ui,sans-serif";
    texto(g, j.avatar + " " + j.nombre + "  " + j.puntos, W - izq, top + area * 0.14, j.color);
    const w = W * 0.18, y = top + area * 0.17;
    g.fillStyle = "rgba(0,0,0,.4)"; redondo(g, W - izq - w, y, w, area * 0.025, 6); g.fill();
    if (j.media > 0) { g.fillStyle = colorNota(j.media); redondo(g, W - izq - w, y, Math.max(8, w * j.media), area * 0.025, 6); g.fill(); }
    // comentario de la frase
    const edad = (ahora - (j.msgDesde || -1e9)) / 1600;
    if (j.msg && edad >= 0 && edad <= 1) {
      const s = area * 0.085 * (1 + 0.35 * (1 - Math.min(1, edad * 6)));
      g.font = "800 " + s + "px system-ui,sans-serif"; g.textAlign = "center";
      const mitad = g.measureText(j.msg).width / 2 + s * 0.6, cy = top + area * 0.13;
      g.fillStyle = colorNota(j.razon || 0); redondo(g, W / 2 - mitad, cy - s, mitad * 2, s * 1.5, s); g.fill();
      g.fillStyle = "#fff"; g.fillText(j.msg, W / 2, cy);
    }
  }
  // recuadro con la forma de onda de cada micro
  function onda(g, j, i, W, y0, alto) {
    const x0 = W * 0.03, w = W * 0.075, med = y0 + alto / 2;
    g.fillStyle = "rgba(0,0,0,.6)"; redondo(g, x0, y0, w, alto, 12); g.fill();
    g.strokeStyle = j.color; g.lineWidth = 2; g.beginPath();
    const o = j.onda && performance.now() - j.tonoMs < 400 ? j.onda : null;
    if (!o) { g.moveTo(x0, med); g.lineTo(x0 + w, med); }
    else o.forEach((v, k) => { const px = x0 + w * k / (o.length - 1), py = med - Math.max(-1, Math.min(1, v * 4)) * alto * 0.45; if (k) g.lineTo(px, py); else g.moveTo(px, py); });
    g.stroke();
    g.textAlign = "center"; g.textBaseline = "alphabetic";
    ["Micro " + "AB"[i], j.avatar + " " + j.nombre].forEach((s, k) => {
      let tam = alto * 0.28; g.font = "700 " + tam + "px system-ui,sans-serif";
      const a = g.measureText(s).width; if (a > w) { tam *= w / a; g.font = "700 " + tam + "px system-ui,sans-serif"; }
      texto(g, s, x0 + w / 2, y0 + alto * (1.35 + k * 0.32), j.color);
    });
  }
  function barraProgreso(g, W, H, ms) {
    const total = K.duracionMs(), izq = W * 0.04, ancho = W * 0.92, y = H * 0.958, alto = H * 0.022;
    const X = (m) => izq + ancho * Math.max(0, Math.min(1, m / total));
    g.fillStyle = "rgba(0,0,0,.67)"; g.fillRect(izq, y, ancho, alto);
    const duo = K.jug.length > 1;
    K.jug.forEach((j, v) => j.lineas.forEach((l) => {
      const a = msAPulsoInverso(l.notas[0].inicio) - (K.desfase || 0), b = msAPulsoInverso(l.notas[l.notas.length - 1].fin) - (K.desfase || 0);
      g.fillStyle = v === 0 ? "#2196f3" : "#f44336"; g.fillRect(X(a), y + (duo ? v * alto / 2 : 0), Math.max(1, X(b) - X(a)), duo ? alto / 2 : alto);
    }));
    g.fillStyle = "rgba(0,0,0,.73)"; g.fillRect(izq, y, X(ms) - izq, alto);
    g.fillStyle = "#fff"; g.fillRect(X(ms) - 3, y - alto * 0.4, 6, alto * 1.8);
  }

  // ---------- Pausa y final ----------
  function pausar(si) {
    if (!K.jugando || K.fin) return;
    K.pausa = si; $("kj-menu").hidden = !si;
    if (si) { K.audio.pause(); K.video.pause(); } else if (K.girando) { K.pausaGiro = true; } else { if (K.audio.src) K.audio.play(); if (K.videoUrl) K.video.play(); }
  }
  // Saltar introducciones, instrumentales largos y el final: devuelve el instante (ms) al que ir, o null si no procede
  function objetivoSalto(ms) {
    if (!K.jug.length || K.fin) return null;
    const bps = K.bpm / 15, pulso = msAPulso(ms);
    const inicios = K.jug.flatMap((j) => j.lineas.map((l) => [l.notas[0].inicio, l.notas[l.notas.length - 1].fin])).sort((a, b) => a[0] - b[0]);
    const enCurso = inicios.some(([a, b]) => pulso >= a - 2 * bps && pulso <= b + 1 * bps);
    if (enCurso) return null;
    const sig = inicios.find(([a]) => a > pulso);
    if (!sig) return pulso > K.ultimoFin + 2 * bps ? "fin" : null;
    return sig[0] - pulso > 8 * bps ? K.gap - K.desfase + (sig[0] - 3 * bps) * 15000 / K.bpm : null;
  }
  function saltar() {
    const m = maestro(), o = objetivoSalto(m.currentTime * 1000);
    if (o === null) return;
    if (o === "fin") { finalizar(); return; }
    K.audio.currentTime = o / 1000; if (K.videoUrl) K.video.currentTime = o / 1000;
  }
  $("kj-saltar").onclick = saltar;
  function actualizarMenuAjustes() {
    $("kj-des-val").textContent = (K.desfase > 0 ? "+" : "") + Math.round(K.desfase) + " ms";
    const hay = !!K.medios.instrumental && !!K.medios.mp3;
    $("kj-voz").disabled = !hay;
    $("kj-voz").textContent = K.version === "mia" ? "🎵 Pasar a la voz original" : "🎙️ Quitar la voz original (canto yo)";
  }
  function cambiarDesfase(d) {
    K.desfase = Math.max(-1500, Math.min(1500, (K.desfase || 0) + d)); guardar("ek_kar_des_" + K.nombre, String(K.desfase)); actualizarMenuAjustes();
  }
  $("kj-des-menos").onclick = () => cambiarDesfase(-50); $("kj-des-mas").onclick = () => cambiarDesfase(50);
  $("kj-vol").oninput = () => { K.vol = +$("kj-vol").value / 100; K.audio.volume = (K.volBase || 1) * K.vol; };
  $("kj-voz").onclick = () => {
    const nueva = K.version === "mia" ? "original" : "mia", t = K.audio.currentTime, fich = nueva === "mia" ? K.medios.instrumental : K.medios.mp3;
    if (!fich) return;
    K.version = nueva; K.audio.src = urlMedio(K.nombre, fich);
    K.audio.addEventListener("loadedmetadata", () => { K.audio.currentTime = t; }, {once: true});
    K.audio.volume = (K.volBase || 1) * K.vol; actualizarMenuAjustes();
  };
  $("kj-pausa").onclick = () => pausar(true);
  $("kj-seguir").onclick = () => pausar(false);
  function toastKar(t) { const x = $("kj-toast"); x.textContent = t; x.hidden = false; clearTimeout(K.tt); K.tt = setTimeout(() => { x.hidden = true; }, 1500); }
  $("kj-reiniciar").onclick = () => { cerrarJuego(); empezar(); };
  $("kj-salir").onclick = () => { cerrarJuego(); $("kar-prep").hidden = true; if (K.fiesta) K.fiesta.alSalir(); };
  document.addEventListener("keydown", (e) => {
    if (!K.jugando || K.fin) return;
    if (e.key === " " || e.key === "Escape" || e.key.toLowerCase() === "p") { e.preventDefault(); pausar(!K.pausa); }
    else if (e.key === "ArrowRight" && !K.pausa) { e.preventDefault(); saltar(); }
    else if (e.key === "ArrowUp" || e.key === "ArrowDown") { e.preventDefault(); cambiarDesfase(e.key === "ArrowUp" ? 50 : -50); toastKar("Desfase de la letra: " + (K.desfase > 0 ? "+" : "") + Math.round(K.desfase) + " ms"); }
  });
  // El micrófono abierto en el iPhone deja el resto de sonidos casi sin volumen (y la isla dinámica sigue «grabando»): se suelta al terminar
  function liberarMicro() {
    if (K.flujo) { K.flujo.getTracks().forEach((t) => t.stop()); K.flujo = null; }
    if (K.nodo) { try { K.nodo.disconnect(); } catch (e) { /* */ } K.nodo = null; }
    if (K.ganancia) { try { K.ganancia.disconnect(); } catch (e) { /* */ } K.ganancia = null; }
    if (K.ctx && K.ctx.state === "running") K.ctx.suspend().catch(() => {});
  }
  function cerrarJuego(conservarMicro) {
    mantenerDespierto(false);
    if (!conservarMicro) liberarMicro();
    K.jugando = false; cancelAnimationFrame(K.raf);
    try { K.audio.pause(); K.video.pause(); } catch (e) { /* */ }
    $("kar-juego").hidden = true; $("kj-menu").hidden = true; $("kj-final").hidden = true;
  }
  // Qué voz de un dúo ha cantado cada uno (se guarda con la puntuación y se muestra en partidas, récords y panel de puntos)
  function etiquetaVoz(j) {
    if (!K.duo) return "";
    const c = (K.modelo && K.modelo.cantantes) || [];
    return j.voz === 1 ? (c[0] ? "voz de " + c[0] : "voz 1") : j.voz === 2 ? (c[1] ? "voz de " + c[1] : "voz 2") : "las dos voces";
  }
  function veredicto(p) { return p >= 9000 ? "¡Estrella del karaoke! 🌟" : p >= 7500 ? "¡Qué nivel! 🔥" : p >= 5000 ? "¡Muy bien! 👏" : p >= 2500 ? "Vas mejorando 🙂" : "¡A practicar! 🎶"; }
  async function finalizar() {
    if (K.fin) return;
    K.fin = true; K.jugando = false; cancelAnimationFrame(K.raf); mantenerDespierto(false);
    $("kj-edit-caja").hidden = true; $("kj-edit-msg").textContent = ""; $("kj-editar").disabled = false;
    try { K.audio.pause(); K.video.pause(); } catch (e) { /* */ }
    const res = K.jug.map((j) => Object.assign({nombre: j.nombre}, j.punt.desglose()));
    const perfiles = (lista) => api("/api/karaoke/logros?" + lista.map((n) => "j=" + encodeURIComponent(n)).join("&")).catch(() => ({}));
    const perfilAntes = await perfiles(res.map((r) => r.nombre));
    const ganador = res.length > 1 && res[0].total !== res[1].total ? (res[0].total > res[1].total ? 0 : 1) : -1;
    const cont = $("kj-final-puntos"); cont.replaceChildren();
    res.forEach((r, i) => cont.append(el("div", {className: "kj-jug" + (ganador === i ? " ganador" : "")},
      el("div", {className: "nom", textContent: (ganador === i ? "👑 " : "") + K.jug[i].avatar + " " + r.nombre}), etiquetaVoz(K.jug[i]) ? el("div", {className: "cant", textContent: "🎤 " + etiquetaVoz(K.jug[i])}) : "", el("div", {className: "pts", textContent: r.total}),
      el("div", {className: "desg", textContent: "Notas " + r.notas + " · Doradas " + r.doradas + " · Frases " + r.frases + " · Precisión " + r.precision + " %" + (K.jug[i].mejorRacha >= 2 ? " · 🔥 Mejor racha " + K.jug[i].mejorRacha : "")}),
      el("div", {className: "vale", textContent: veredicto(r.total)}), el("div", {className: "logros", id: "kj-logros-" + i}))));
    $("kj-final-tit").textContent = res.length > 1 && ganador >= 0 ? "🏆 ¡Gana " + res[ganador].nombre + "!" : "🏆 ¡Canción terminada!";
    $("kj-final-record").textContent = ""; $("kj-final").hidden = false;
    confeti(Math.max(...res.map((r) => r.total)));
    $("kj-repetir").hidden = !!K.fiesta; if (K.fiesta) { K.fiesta.puntuar(res[0].total); $("kj-otra").textContent = "🎉 Siguiente turno"; } else $("kj-otra").textContent = "🎵 Otra canción";
    try {
      const antes = await api("/api/karaoke/historial?c=" + encodeURIComponent(K.nombre)).catch(() => ({mejores: []}));
      const mejorAntes = antes.mejores.length ? antes.mejores[0].puntos : 0;
      await api("/api/karaoke/resultado", {c: K.nombre, titulo: cabecera("TITLE"), artista: cabecera("ARTIST"), dificultad: ["difícil", "normal", "fácil"][K.tolerancia], voces: K.version + (K.corta ? "+corta" : ""),
        corta: K.corta, jugadores: res.map((r, i) => ({nombre: r.nombre, cantante: etiquetaVoz(K.jug[i]), puntos: r.total, notas: r.notas, doradas: r.doradas, frases: r.frases, precision: r.precision}))});
      const despues = await perfiles(res.map((r) => r.nombre));
      res.forEach((r, i) => {
        const a = perfilAntes[r.nombre] || {logros: [], racha_actual: 0}, d = despues[r.nombre]; if (!d) return;
        const nuevos = d.logros.filter((x) => !a.logros.includes(x)).slice(0, 3), caja = $("kj-logros-" + i); if (!caja) return;
        nuevos.forEach((x) => caja.append(el("div", {className: "logro", textContent: "🏅 Logro: " + x})));
        if (d.racha_actual >= 2) caja.append(el("div", {className: "racha-dias", textContent: "🔥 " + d.racha_actual + " días seguidos cantando"}));
      });
      const mejor = Math.max(...res.map((r) => r.total));
      $("kj-final-record").textContent = mejor > mejorAntes ? (mejorAntes ? "🎉 ¡Nuevo récord de esta canción! (antes: " + mejorAntes + ")" : "🎉 ¡Primer récord de esta canción!") : "Récord de la canción: " + mejorAntes;
    } catch (e) { /* sin sesión: no se guarda */ }
  }
  function confeti(puntos) {
    const c = $("kj-confeti"), g = c.getContext("2d"); c.width = c.clientWidth; c.height = c.clientHeight;
    const n = puntos >= 7500 ? 160 : puntos >= 5000 ? 90 : puntos >= 2500 ? 40 : 0;
    const ps = Array.from({length: n}, () => ({x: Math.random() * c.width, y: -Math.random() * c.height * 0.5, vx: (Math.random() - .5) * 2, vy: 2 + Math.random() * 4, r: 4 + Math.random() * 6, col: ["#ffd600", "#ff4081", "#00e5ff", "#ce93d8", "#69f0ae"][Math.floor(Math.random() * 5)], a: Math.random() * 6}));
    let f = 0;
    (function paso() {
      g.clearRect(0, 0, c.width, c.height);
      ps.forEach((p) => { p.x += p.vx; p.y += p.vy; p.a += 0.1; g.save(); g.translate(p.x, p.y); g.rotate(p.a); g.fillStyle = p.col; g.fillRect(-p.r / 2, -p.r / 4, p.r, p.r / 2); g.restore(); });
      if (++f < 420 && n) requestAnimationFrame(paso); else g.clearRect(0, 0, c.width, c.height);
    })();
  }
  $("kj-editar").onclick = () => { $("kj-edit-caja").hidden = false; $("kj-edit-nota").focus(); };
  $("kj-edit-no").onclick = () => { $("kj-edit-caja").hidden = true; };
  $("kj-edit-ok").onclick = async () => {
    try {
      const r = await api("/api/cola/marcar", {c: K.nombre, titulo: cabecera("TITLE"), artista: cabecera("ARTIST"), jugador: K.jug[0] ? K.jug[0].nombre : "", nota: $("kj-edit-nota").value});
      $("kj-edit-caja").hidden = true; $("kj-edit-nota").value = "";
      $("kj-edit-msg").textContent = r.ya ? "✏️ Ya estaba marcada para editar: se ha añadido tu nota." : "✏️ Marcada para editar: aparecerá en la cola del editor.";
      $("kj-editar").disabled = true;
    } catch (e) { $("kj-edit-msg").textContent = "⚠️ " + e.message; }
  };
  $("kj-repetir").onclick = () => { cerrarJuego(true); empezar(); };
  $("kj-otra").onclick = () => { cerrarJuego(); if (K.fiesta) K.fiesta.siguiente(); else vista("canciones"); };
  $("kj-fin-salir").onclick = () => { cerrarJuego(); if (K.fiesta) K.fiesta.alSalir(); else vista("inicio"); };

  return {preparar, liberarMicro, previa: Previa, avatarDe, colorJugador: colorDe, PALETA, indiceColor, AVATARES, estimarLatencia, inicioEstribillo, avatarPorDefecto, jugadoresConocidos, yin, Puntuador, lineasDe, _estado: K, _dibujar: (ms, ahora) => dibujar(ms, ahora)};
})();
