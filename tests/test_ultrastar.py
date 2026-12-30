import glob, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import ultrastar as u

assert u.silabear("corazón") == ["co", "ra", "zón"], u.silabear("corazón")
assert u.silabear("partida") == ["par", "ti", "da"]
assert u.silabear("abrazar") == ["a", "bra", "zar"]
assert u.silabear("ahoga,") == ["a", "ho", "ga,"], u.silabear("ahoga,")
assert u.silabear("día") == ["dí", "a"] or u.silabear("día") == ["di", "a"] or u.silabear("día") == ["dí", "a"]
assert u.silabear("tierra") == ["tie", "rra"]
assert u.silabear("instante") == ["ins", "tan", "te"]
assert u.silabas_texto("el mundo") == ["el ", "mun", "do "]

n = [{"t": ":", "ini": 0, "dur": 3, "tono": 5, "txt": "te "}, {"t": ":", "ini": 4, "dur": 9, "tono": 6, "txt": "bus"}, {"t": ":", "ini": 14, "dur": 5, "tono": 1, "txt": "co "}]
assert [x["txt"] for x in u.repartir(n, "te bus co")] == ["te ", "bus ", "co "]      # mismas sílabas: solo cambia el texto
r = u.repartir(n, "te buscó")           # mismas palabras y sílabas por palabra: conserva los tiempos
assert [x["txt"] for x in r] == ["te ", "bus", "có "] and [x["ini"] for x in r] == [0, 4, 14], r
r = u.repartir(n, "te busco aquí")      # 3 palabras ≠ 2: se reparte sobre toda la línea
assert r[0]["ini"] == 0 and r[-1]["ini"] + r[-1]["dur"] <= 19 and len(r) == 6, r

# Ida y vuelta con canciones reales (solo las creadas por el extractor)
raiz = os.environ.get("KARAOKE_DIR", "/karaoke")
ok = tot = 0
for f in sorted(glob.glob(raiz + "/*/*.txt")):
    try:
        t = open(f, encoding="utf-8-sig").read()
    except UnicodeDecodeError:
        continue
    if "#CREATOR:Karaoke Miki" not in t and "#CREATOR:UltraStar Editor Karaoke" not in t and "#CREATOR:Editor Karaoke" not in t:
        continue
    tot += 1
    m = u.leer(t)
    if u.escribir(m) == t.replace("\r\n", "\n"):
        ok += 1
    else:
        print("no idéntico:", f)
print("ida y vuelta idéntica: %d de %d" % (ok, tot))
print("OK")
