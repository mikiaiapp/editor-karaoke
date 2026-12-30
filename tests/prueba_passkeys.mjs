#!/usr/bin/env node
// Guion de pruebas de CLAVES DE ACCESO (passkeys / WebAuthn) para cualquier app con usuarios del estándar (docs/usuarios/passkeys.md).
// Simula un autenticador (firmas ES256 reales, atestación «none») y lo prueba contra una app EN MARCHA por HTTP: no depende de la tecnología de la app.
// Uso:  BASE_URL=http://localhost:3000 TEST_USER=prueba@example.com TEST_PASS=... node prueba_passkeys.mjs
// Variables (todas opcionales salvo el usuario):
//   BASE_URL       dirección de la app (por defecto http://localhost:3000); RP_ID y ORIGIN salen de ella (deben coincidir con los de la app)
//   TEST_USER / TEST_PASS   usuario VERIFICADO, sin 2FA activo, con esa contraseña (en apps con 2FA obligatorio, usar una instancia de pruebas con 2FA desactivado)
//   LOGIN_PATH (/api/login) · LOGIN_USER_FIELD (username) · LOGIN_PASS_FIELD (password) · PASSKEYS_PREFIX (/api/passkeys) · TOKEN_FIELD (token)  → contrato de rutas del estándar
//   SEED_USERS_FILE + SEED_BCRYPT   solo para ContaMiki/PostLinkedIn en local: crea el usuario de pruebas en ese users.json (SEED_BCRYPT = ruta del módulo bcryptjs);
//   AUTH_MODE=cookie + TOTP_SECRET   apps con sesión por cookie y 2FA obligatorio (Panel, Resumen diario): el acceso es el formulario /login + /2fa (LOGIN_PATH=/login,
//                    LOGIN_USER_FIELD=email, LOGIN_PASS_FIELD=clave, PASSKEYS_PREFIX=/passkeys); TOTP_SECRET = clave base32 del 2FA del usuario de pruebas
//   AUTH_MODE=jsoncookie   login JSON (LOGIN_PATH, LOGIN_USER_FIELD, LOGIN_PASS_FIELD) que devuelve la sesión en una cookie «…sesion…» (sin 2FA en el usuario de pruebas)
//   SEED_EXTRA = JSON con campos extra del usuario (PostLinkedIn necesita un id: '{"id":"u1"}')
// Contrato que comprueba (23 comprobaciones): registro con sesión, verificación de usuario obligatoria, retos de un solo uso, origen y dominio, contador,
// firma de otra clave, credencial desconocida, borrado y que la contraseña sigue funcionando. Código de salida 1 si algo falla.
import crypto from 'crypto';
import fs from 'fs';
import { createRequire } from 'module';
const B = (process.env.BASE_URL || 'http://localhost:3000').replace(/\/$/, '');
const RP_ID = process.env.RP_ID || new URL(B).hostname;
const ORIGIN = process.env.ORIGIN || new URL(B).origin;
const USER = process.env.TEST_USER || 'prueba@example.com', PASS = process.env.TEST_PASS || 'Clave-Prueba-1';
const LOGIN = process.env.LOGIN_PATH || '/api/login', UF = process.env.LOGIN_USER_FIELD || 'username', PF = process.env.LOGIN_PASS_FIELD || 'password';
const PK = process.env.PASSKEYS_PREFIX || '/api/passkeys';
const TF = process.env.TOKEN_FIELD || 'token'; // campo del JWT en la respuesta (BookTracker: access_token)
if (process.env.SEED_USERS_FILE) {
  const bcrypt = createRequire(import.meta.url)(process.env.SEED_BCRYPT);
  fs.writeFileSync(process.env.SEED_USERS_FILE, JSON.stringify([{ username: USER, password: await bcrypt.hash(PASS, 4), isVerified: true, ...JSON.parse(process.env.SEED_EXTRA || '{}') }]));
}
const b64u = b => Buffer.from(b).toString('base64url');
const sha = d => crypto.createHash('sha256').update(d).digest();
const COOKIE = ['cookie', 'jsoncookie'].includes(process.env.AUTH_MODE);   // cookie: formulario /login + /2fa · jsoncookie: login JSON que responde con la cookie de sesión (UltraStar Editor Karaoke)
const hdr = (tok) => tok ? (COOKIE ? { Cookie: tok } : { Authorization: 'Bearer ' + tok }) : {};
const cookiesDe = (r) => (r.headers.getSetCookie ? r.headers.getSetCookie() : []).map(c => c.split(';')[0]).filter(c => c.split('=')[1]);
const post = async (p, body, tok, method = 'POST') => { const r = await fetch(B + p, { method, headers: { 'Content-Type': 'application/json', ...hdr(tok) }, body: body ? JSON.stringify(body) : undefined }); return { s: r.status, j: await r.json().catch(() => ({})), c: cookiesDe(r) }; };
// TOTP (RFC 6238) para el modo cookie
const b32 = (s) => { const A = 'ABCDEFGHIJKLMNOPQRSTUVWXYZ234567'; let bits = ''; for (const ch of s.replace(/=+$/, '')) bits += A.indexOf(ch).toString(2).padStart(5, '0'); return Buffer.from(bits.match(/.{8}/g).map(x => parseInt(x, 2))); };
const totp = (sec, off = 0) => { const c = Buffer.alloc(8); c.writeBigUInt64BE(BigInt(Math.floor(Date.now() / 30000) + off)); const h = crypto.createHmac('sha1', b32(sec)).update(c).digest(); const o = h[19] & 15; return String(((h.readUInt32BE(o) & 0x7fffffff) % 1000000)).padStart(6, '0'); };
// Acceso con contraseña: devuelve la credencial de sesión (JWT o cookie). En modo cookie: /login (+ cookie «pre») y /2fa con el código.
let totpOff = -2; // cada código TOTP solo se acepta una vez: cada acceso usa un paso distinto (-1, 0)
const loginPass = async () => {
  if (process.env.AUTH_MODE === 'jsoncookie') { const r = await post(LOGIN, { [UF]: USER, [PF]: PASS }); const ses = r.c.find(c => /sesion/.test(c)); return { ok: r.s === 200 && !!ses, tok: ses }; }
  if (!COOKIE) { const r = await post(LOGIN, { [UF]: USER, [PF]: PASS }); return { ok: r.s === 200 && !!r.j[TF], tok: r.j[TF] }; }
  const f = (o) => new URLSearchParams(o).toString();
  const r1 = await fetch(B + LOGIN, { method: 'POST', redirect: 'manual', headers: { 'Content-Type': 'application/x-www-form-urlencoded' }, body: f({ [UF]: USER, [PF]: PASS, mantener: '1' }) });
  const pre = cookiesDe(r1).join('; ');
  const r2 = await fetch(B + '/2fa', { method: 'POST', redirect: 'manual', headers: { 'Content-Type': 'application/x-www-form-urlencoded', Cookie: pre }, body: f({ codigo: totp(process.env.TOTP_SECRET, ++totpOff) }) });
  const ses = cookiesDe(r2).find(c => /sesion/.test(c));
  return { ok: r1.status === 303 && r2.status === 303 && !!ses, tok: ses };
};
let ok = 0, fail = 0;
const t = (n, c) => { console.log((c ? 'OK   ' : 'FALLA'), n); c ? ok++ : fail++; };

// CBOR mínimo
const cbor = v => { if (typeof v === 'number') return v >= 0 ? hd(0, v) : hd(1, -1 - v);
  if (Buffer.isBuffer(v)) return Buffer.concat([hd(2, v.length), v]);
  if (typeof v === 'string') { const b = Buffer.from(v); return Buffer.concat([hd(3, b.length), b]); }
  const e = Object.entries(v); return Buffer.concat([hd(5, e.length), ...e.flatMap(([k, x]) => [cbor(isNaN(k) ? k : Number(k)), cbor(x)])]); };
const hd = (m, n) => n < 24 ? Buffer.from([m << 5 | n]) : n < 256 ? Buffer.from([m << 5 | 24, n]) : Buffer.from([m << 5 | 25, n >> 8, n & 255]);

const rpIdHash = sha(RP_ID);
const { publicKey, privateKey } = crypto.generateKeyPairSync('ec', { namedCurve: 'P-256' });
const jwk = publicKey.export({ format: 'jwk' });
const cose = cbor({ 1: 2, 3: -7, '-1': 1, '-2': Buffer.from(jwk.x, 'base64url'), '-3': Buffer.from(jwk.y, 'base64url') });
const credId = crypto.randomBytes(32);

const login = await loginPass();
t('login con contraseña' + (COOKIE ? ' + código 2FA' : ''), login.ok);
const tok = login.tok;
t('sin sesión no se puede registrar', (await post(PK + '/register/options')).s === 401);

const mk = async (origin = ORIGIN, uv = true) => {
  const o = (await post(PK + '/register/options', null, tok)).j;
  const flags = 0x01 | (uv ? 0x04 : 0) | 0x40;
  const ad = Buffer.concat([rpIdHash, Buffer.from([flags]), Buffer.alloc(4), Buffer.alloc(16), Buffer.from([0, 32]), credId, cose]);
  const cd = JSON.stringify({ type: 'webauthn.create', challenge: o.challenge, origin, crossOrigin: false });
  return { o, response: { id: b64u(credId), rawId: b64u(credId), type: 'public-key', clientExtensionResults: {}, response: { clientDataJSON: b64u(cd), attestationObject: b64u(cbor({ fmt: 'none', attStmt: {}, authData: ad })), transports: ['internal'] } } };
};
let userHandle;
let r = await mk();
userHandle = r.o.user.id;
t('opciones: userVerification required y clave residente', r.o.authenticatorSelection?.userVerification === 'required' && r.o.authenticatorSelection?.residentKey === 'required');
let bad = await mk('http://evil.example'); 
t('registro con origen falso rechazado', (await post(PK + '/register/verify', { name: 'x', response: bad.response }, tok)).s === 400);
bad = await mk(B, false);
t('registro sin verificación de usuario rechazado', (await post(PK + '/register/verify', { name: 'x', response: bad.response }, tok)).s === 400);
r = await mk();
t('registro correcto', (await post(PK + '/register/verify', { name: '<b>Mi móvil</b>', response: r.response }, tok)).s === 200);
t('reutilizar el reto del registro falla', (await post(PK + '/register/verify', { name: 'x', response: r.response }, tok)).s === 400);
let l = (await post(PK, null, tok, 'GET'));
const lst = (await fetch(B + PK, { headers: hdr(tok) }).then(x => x.json())).passkeys;
t('lista con 1 clave, sin clave pública y nombre saneado', lst.length === 1 && !('publicKey' in lst[0]) && !/[<>]/.test(lst[0].name));

let counter = 1;
const firmar = async ({ ch, cid, origin = ORIGIN, uv = true, cnt = counter, key = privateKey, tipo = 'webauthn.get' }) => {
  const ad = Buffer.concat([rpIdHash, Buffer.from([0x01 | (uv ? 0x04 : 0)]), Buffer.from([0, 0, 0, cnt])]);
  const cd = Buffer.from(JSON.stringify({ type: tipo, challenge: ch, origin, crossOrigin: false }));
  const sig = crypto.sign('sha256', Buffer.concat([ad, sha(cd)]), key);
  return { challengeId: cid, response: { id: b64u(credId), rawId: b64u(credId), type: 'public-key', clientExtensionResults: {}, response: { clientDataJSON: b64u(cd), authenticatorData: b64u(ad), signature: b64u(sig), userHandle: userHandle } } };
};
const opts = async () => { const x = (await post(PK + '/login/options')).j; return { ch: x.options.challenge, cid: x.challengeId, x }; };
let o = await opts();
t('opciones de login sin lista de credenciales (usernameless) y con UV required', !o.x.options.allowCredentials?.length && o.x.options.userVerification === 'required');
let v = await post(PK + '/login/verify', await firmar({ ch: o.ch, cid: o.cid }));
const tokPk = COOKIE ? v.c.find(c => /sesion/.test(c)) : v.j[TF];
t('login con clave correcto (sin contraseña ni 2FA)', v.s === 200 && !!tokPk && (!v.j.username || v.j.username === USER));
const me = await fetch(B + PK, { headers: hdr(tokPk) });
t('el token de la clave da acceso', me.status === 200);
const rep = await post(PK + '/login/verify', await firmar({ ch: o.ch, cid: o.cid, cnt: 2 }));
t('repetir el mismo reto falla (un solo uso)', rep.s === 401);
o = await opts(); counter = 2;
t('contador que no sube (clonada) rechazado', (await post(PK + '/login/verify', await firmar({ ch: o.ch, cid: o.cid, cnt: 1 }))).s === 401);
o = await opts();
t('origen falso rechazado', (await post(PK + '/login/verify', await firmar({ ch: o.ch, cid: o.cid, origin: 'http://evil.example', cnt: 3 }))).s === 401);
o = await opts();
t('sin verificación de usuario (UV) rechazado', (await post(PK + '/login/verify', await firmar({ ch: o.ch, cid: o.cid, uv: false, cnt: 3 }))).s === 401);
o = await opts();
const otra = crypto.generateKeyPairSync('ec', { namedCurve: 'P-256' }).privateKey;
t('firma de otra clave rechazada', (await post(PK + '/login/verify', await firmar({ ch: o.ch, cid: o.cid, key: otra, cnt: 3 }))).s === 401);
o = await opts();
t('reto de otra sesión (challengeId inventado) rechazado', (await post(PK + '/login/verify', await firmar({ ch: o.ch, cid: 'inventado', cnt: 3 }))).s === 401);
o = await opts();
t('credencial desconocida rechazada', (await post(PK + '/login/verify', { challengeId: o.cid, response: { id: 'AAAA', rawId: 'AAAA', type: 'public-key', response: {} } })).s === 401);
o = await opts();
v = await post(PK + '/login/verify', await firmar({ ch: o.ch, cid: o.cid, cnt: 5 }));
t('segundo login válido con contador mayor', v.s === 200);
const id = b64u(credId);
t('no se puede borrar sin sesión', (await post(PK + '/' + id, null, null, 'DELETE')).s === 401);
t('borrar la clave', (await post(PK + '/' + id, null, tok, 'DELETE')).s === 200);
o = await opts();
t('tras borrarla ya no entra', (await post(PK + '/login/verify', await firmar({ ch: o.ch, cid: o.cid, cnt: 9 }))).s === 401);
t('la contraseña sigue funcionando', (await loginPass()).ok);
console.log(`\n${ok} correctas, ${fail} fallidas`); process.exit(fail ? 1 : 0);
