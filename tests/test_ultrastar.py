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

# Recorte del principio y del final: lo que queda suena en el mismo instante relativo
m = u.leer(": 0 4 5 a \n: 6 4 5 b \n- 10\n: 100 4 5 c \n- 104\n: 400 4 5 d \nE\n".replace("\n: ", "\n: ").replace("#", "#"))
m["gap"], m["bpm"] = 2000, "300"
m["lineas"] = [{"voz": 1, "notas": [{"t": ":", "ini": 0, "dur": 4, "tono": 5, "txt": "a "}], "corte": None},
               {"voz": 1, "notas": [{"t": ":", "ini": 100, "dur": 4, "tono": 5, "txt": "b "}], "corte": None},
               {"voz": 1, "notas": [{"t": ":", "ini": 400, "dur": 4, "tono": 5, "txt": "c "}], "corte": None}]
antes = [u.segundos(m, l["notas"][0]["ini"]) for l in m["lineas"]]          # 2 s, 7 s, 22 s
import copy
r, q = u.recortar_modelo(copy.deepcopy(m), 5.0, None)                          # quita la primera frase
assert q == 1 and [round(u.segundos(r, l["notas"][0]["ini"]), 2) for l in r["lineas"]] == [round(antes[1] - 5, 2), round(antes[2] - 5, 2)], r
r, q = u.recortar_modelo(copy.deepcopy(m), 10.0, None)                         # el pulso 0 cae antes: se desplazan los pulsos
assert q == 2 and r["gap"] >= 0 and round(u.segundos(r, r["lineas"][0]["notas"][0]["ini"]), 1) == round(antes[2] - 10, 1), r
r, q = u.recortar_modelo(copy.deepcopy(m), 0.0, 12.0)                          # quita el final
assert q == 1 and len(r["lineas"]) == 2 and r["gap"] == 2000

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
