// Prueba de la lógica del modo karaoke (detección de tono YIN y puntuación) sin navegador: carga static/karaoke.js con un DOM de pega.
// Uso: node tests/prueba_karaoke.mjs
import fs from 'fs';
import vm from 'vm';
import path from 'path';
import { fileURLToPath } from 'url';
const aqui = path.dirname(fileURLToPath(import.meta.url));
const codigo = fs.readFileSync(path.join(aqui, '..', 'static', 'karaoke.js'), 'utf8').replace('const Karaoke =', 'globalThis.Karaoke =');
const dummy = () => new Proxy(function () {}, { get: (_, k) => (k === Symbol.toPrimitive ? () => '' : dummy()), set: () => true, apply: () => dummy() });
const ctx = { console, Math, Float32Array, Set, Map, performance: { now: () => 0 }, localStorage: { getItem: () => null, setItem() {} },
  $: () => dummy(), el: () => dummy(), api: async () => ({}), S: {}, urlMedio: () => '', vista: () => {}, window: {}, navigator: {},
  document: { querySelectorAll: () => [], addEventListener() {}, querySelector: () => dummy() }, requestAnimationFrame: () => 0, cancelAnimationFrame() {} };
ctx.globalThis = ctx;
vm.createContext(ctx);
vm.runInContext(codigo, ctx);
const K = ctx.Karaoke;
let ok = 0, fail = 0;
const t = (n, c) => { console.log((c ? 'OK   ' : 'FALLA') + ' ' + n); c ? ok++ : fail++; };

// --- YIN: senos de frecuencia conocida → semitonos respecto a do4 (261,63 Hz)
const seno = (f, fs = 48000, n = 2048) => Float32Array.from({ length: n }, (_, i) => 0.3 * Math.sin(2 * Math.PI * f * i / fs));
const st = (f) => 12 * Math.log2(f / 261.6256);
for (const f of [130.81, 196.0, 261.63, 329.63, 440.0, 659.26]) {
  const r = K.yin(seno(f), 48000, 0.01);
  t(`YIN ${f} Hz → ${st(f).toFixed(2)} semitonos (obtenido ${r === null ? 'null' : r.toFixed(2)})`, r !== null && Math.abs(r - st(f)) < 0.15);
}
t('YIN: silencio → null', K.yin(new Float32Array(2048), 48000, 0.01) === null);
t('YIN: volumen bajo el umbral → null', K.yin(seno(440).map((x) => x * 0.01), 48000, 0.02) === null);
t('YIN a 44,1 kHz', Math.abs(K.yin(seno(293.66, 44100), 44100, 0.01) - st(293.66)) < 0.15);

// --- Puntuación: 2 frases de 20 pulsos; la segunda con una nota dorada
const modelo = { cantantes: null, lineas: [
  { voz: 1, notas: [{ t: ':', ini: 0, dur: 10, tono: 0, txt: 'a ' }, { t: ':', ini: 10, dur: 10, tono: 4, txt: 'b ' }] },
  { voz: 1, notas: [{ t: '*', ini: 40, dur: 10, tono: 7, txt: 'c ' }, { t: ':', ini: 50, dur: 10, tono: 2, txt: 'd ' }] }] };
const lineas = K.lineasDe(modelo, 0);
t('lineasDe: 2 frases con 2 notas', lineas.length === 2 && lineas[0].notas.length === 2 && lineas[1].notas[0].peso === 2);
const cantar = (tol, fn) => { const p = new K.Puntuador(lineas, tol); for (let b = 0; b < 70; b++) p.alimentar(b, fn(b)); return p.desglose(); };
const exacto = (b) => ({ 0: 0, 1: 0, 4: 4, 5: 4 }[b >> 3 << 0] ?? null);
const notaDe = (b) => b < 10 ? 0 : b < 20 ? 4 : b >= 40 && b < 50 ? 7 : b >= 50 && b < 60 ? 2 : null;
let d = cantar(2, notaDe);
t('canción perfecta: 10000 puntos (9000 notas + 1000 frases)', d.total === 10000 && d.precision === 100);
t('las notas doradas cuentan doble (dorada = 3000 de 9000: 10 pulsos × 2 de 50 pesos)', d.doradas === Math.round(9000 * 10 * 2 / 50) && d.notas + d.doradas === 9000);
d = cantar(2, (b) => { const n = notaDe(b); return n === null ? null : n + 12; });
t('una octava arriba también puntúa (tono doblado)', d.total === 10000);
d = cantar(2, (b) => { const n = notaDe(b); return n === null ? null : n - 24; });
t('dos octavas abajo también puntúa', d.total === 10000);
d = cantar(2, (b) => { const n = notaDe(b); return n === null ? null : n + 2; });
t('con tolerancia 2, desafinar 2 semitonos puntúa', d.total === 10000);
d = cantar(1, (b) => { const n = notaDe(b); return n === null ? null : n + 2; });
t('con tolerancia 1, desafinar 2 semitonos no puntúa', d.total === 0);
d = cantar(0, (b) => { const n = notaDe(b); return n === null ? null : n + 1; });
t('con tolerancia 0, medio tono de más no puntúa', d.total === 0);
d = cantar(2, () => null);
t('en silencio: 0 puntos', d.total === 0);
d = cantar(2, (b) => (b < 40 ? notaDe(b) : null));
t('solo la primera frase: 3600 de notas (20 de 50 pesos) + 500 de frases', d.notas + d.doradas === 3600 && d.frases === 500 && d.total === 4100);
d = cantar(2, (b) => (b < 10 || (b >= 40 && b < 50) ? notaDe(b) : null));
t('la mitad de cada frase no da el bonus de frase (<90 %)', d.frases === 0);

// --- Voces de un dúo
const duo = { cantantes: ['A', 'B'], lineas: [{ voz: 1, notas: [{ t: ':', ini: 0, dur: 5, tono: 0, txt: 'x' }] }, { voz: 2, notas: [{ t: ':', ini: 10, dur: 5, tono: 0, txt: 'y' }] }, { voz: 3, notas: [{ t: ':', ini: 20, dur: 5, tono: 0, txt: 'z' }] }] };
t('dúo: la voz 1 canta sus frases y las comunes', K.lineasDe(duo, 1).length === 2 && K.lineasDe(duo, 2).length === 2 && K.lineasDe(duo, 0).length === 3);
console.log(`\n${ok} correctas, ${fail} fallidas`);
process.exit(fail ? 1 : 0);
