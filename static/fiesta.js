// Modo fiesta (igual que el de la app de karaoke de Android): se apuntan los jugadores y la app reparte turnos y canciones al azar
const Fiesta = (() => {
  const A = {corta: true, propia: false, letra: "completa"};
  let fiesta = null, apuntados = new Set(), cancion = null, jugadores = [];
  const cont = () => $("vista-fiesta");
  const color = (n) => Karaoke.colorJugador(n);                     // mismo color y avatar que en la app de Android
  const avatar = (n) => Karaoke.avatarDe(n);

  class Partida {
    constructor(jugs) { this.jugs = jugs; this.puntos = Object.fromEntries(jugs.map((j) => [j, 0])); this.cantadas = Object.fromEntries(jugs.map((j) => [j, 0])); this.usadas = new Set(); this.turno = 0; }
    get jugador() { return this.jugs[this.turno % this.jugs.length]; }
    get ronda() { return Math.floor(this.turno / this.jugs.length) + 1; }
    elegir(lista) {                                  // una canción al azar que no haya salido; si salieron todas, se empieza de nuevo
      let quedan = lista.filter((c) => !this.usadas.has(c.nombre));
      if (!quedan.length) { this.usadas.clear(); quedan = lista; }
      const c = quedan[Math.floor(Math.random() * quedan.length)];
      if (c) this.usadas.add(c.nombre);
      return c;
    }
    puntuar(p) { this.puntos[this.jugador] += p; this.cantadas[this.jugador]++; this.turno++; }
    saltar() { this.turno++; }
    ranking() { return this.jugs.map((j) => [j, this.puntos[j], this.cantadas[j]]).sort((a, b) => b[1] - a[1]); }
  }

  const t = (txt, clase, estilo) => el("div", {className: clase || "", textContent: txt, style: estilo || ""});
  const boton = (txt, fn, clase) => el("button", {textContent: txt, className: clase || "", onclick: fn});

  async function mostrar() {
    if (fiesta) return turno();
    try { jugadores = await Karaoke.jugadoresConocidos(); } catch (e) { jugadores = []; }
    apuntarse();
  }
  function apuntarse() {
    const c = cont(); c.replaceChildren();
    c.append(el("h1", {textContent: "🎉 Modo fiesta"}), t("Marcad quién juega esta noche (mínimo dos). La app reparte los turnos y las canciones.", "ayuda"));
    const lista = el("div", {className: "fi-jugadores"});
    const pintar = () => {
      lista.replaceChildren();
      jugadores.forEach((n) => lista.append(el("label", {className: "check"}, el("input", {type: "checkbox", checked: apuntados.has(n), onchange: (e) => { e.target.checked ? apuntados.add(n) : apuntados.delete(n); }}),
        el("span", {className: "sw"}), " ", el("b", {textContent: avatar(n) + " " + n, style: "color:" + color(n)}))));
      if (!jugadores.length) lista.append(t("Todavía no hay jugadores: añade el primero.", "ayuda"));
    };
    pintar();
    const nuevo = el("input", {type: "text", placeholder: "Nuevo jugador", maxLength: 30});
    const mas = () => { const n = nuevo.value.trim(); if (!n) return; if (!jugadores.includes(n)) jugadores.push(n); apuntados.add(n); nuevo.value = ""; pintar(); };
    nuevo.onkeydown = (e) => { if (e.key === "Enter") mas(); };
    c.append(lista, el("div", {className: "fila"}, nuevo, boton("➕ Añadir", mas)));
    const opc = (txt, k) => el("label", {className: "check"}, el("input", {type: "checkbox", checked: A[k], onchange: (e) => { A[k] = e.target.checked; }}), el("span", {className: "sw"}), " " + txt);
    const letra = el("select", {onchange: (e) => { A.letra = e.target.value; }}, ...[["completa", "Letra completa"], ["huecos", "Letra con huecos"], ["oculta", "Letra oculta"]].map(([v, x]) => el("option", {value: v, textContent: x, selected: A.letra === v})));
    c.append(opc("Canciones en versión corta (~2 min, si la canción es larga)", "corta"), opc("Sin el cantante original (nuestras voces), si hay pista de solo música", "propia"), el("div", {className: "fila"}, letra));
    c.append(el("div", {className: "fila"}, boton("▶ Empezar la fiesta", () => {
      if (apuntados.size < 2) { alert("Hacen falta al menos dos jugadores."); return; }
      if (!S.lista.length) { alert("No hay canciones en la biblioteca."); return; }
      fiesta = new Partida([...apuntados].sort(() => Math.random() - 0.5)); cancion = fiesta.elegir(S.lista); turno();
    }, "principal gran")));
  }
  function clasificacion(c) {
    const caja = el("div", {className: "fi-clasif"});
    fiesta.ranking().forEach(([n, p, k], i) => caja.append(el("div", {className: "fi-fila", style: "color:" + color(n)}, t((i + 1) + ".", "fi-pos"), t(avatar(n) + " " + n, "fi-nom"), t(p + " puntos", "fi-pts"), t(k + (k === 1 ? " canción" : " canciones"), "fi-can"))));
    c.append(caja);
  }
  function turno() {
    if (!fiesta) return apuntarse();
    const c = cont(); c.replaceChildren();
    if (!cancion) cancion = fiesta.elegir(S.lista);
    c.append(el("h1", {textContent: "🎉 Fiesta · ronda " + fiesta.ronda}),
      t("Le toca a " + avatar(fiesta.jugador) + " " + fiesta.jugador, "fi-turno", "color:" + color(fiesta.jugador)),
      t(cancion ? cancion.artista + " - " + cancion.titulo : "Sin canciones", "fi-cancion"));
    if (cancion && cancion.cover) c.append(el("img", {className: "fi-portada", src: urlMedio(cancion.nombre, cancion.cover), alt: ""}));
    c.append(el("div", {className: "fila"},
      boton("▶ Cantar", () => Karaoke.preparar(cancion.nombre, {jugador: fiesta.jugador, corta: A.corta, propia: A.propia, letra: A.letra, puntuar: (p) => fiesta.puntuar(p), siguiente, alSalir: () => vista("fiesta")}), "principal gran"),
      boton("🎲 Otra canción", () => { cancion = fiesta.elegir(S.lista); turno(); }),
      boton("⏭ Saltar turno", () => { fiesta.saltar(); cancion = fiesta.elegir(S.lista); turno(); })));
    c.append(t("Clasificación", "fi-sub")); clasificacion(c);
    c.append(el("div", {className: "fila"}, boton("🏁 Terminar la fiesta", fin)));
  }
  function siguiente() { cancion = fiesta ? fiesta.elegir(S.lista) : null; vista("fiesta"); }
  function fin() {
    const r = fiesta.ranking(), c = cont(); c.replaceChildren();
    const gana = r.filter((x) => x[1] === r[0][1]).map((x) => x[0]).join(" y ");
    c.append(el("h1", {textContent: "🏆 " + (r[0][1] > 0 ? "Gana " + gana : "Fin de la fiesta")})); clasificacion(c);
    fiesta = null; cancion = null;
    c.append(el("div", {className: "fila"}, boton("🎉 Nueva fiesta", () => { vista("fiesta"); }, "principal")));
  }
  return {mostrar};
})();
