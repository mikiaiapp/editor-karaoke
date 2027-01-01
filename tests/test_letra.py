"""Pruebas de procesado/letra.py (limpieza, análisis y alineado de la letra pegada). Uso: python3 tests/test_letra.py"""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "procesado"))
import letra

TEXTO = """[Intro: Madonna & The Weeknd]
I've seen the devil
Yeah (Uh, uh)
[Verse 1: The Weeknd]
Tell me, do you see her? (Yeah; uh) She's livin' her life (Uh)
Put it in her veins, I know what shе fiends (Oh-oh)
[Chorus: The Weeknd]
Beggin' on her knees to be popular
That's her dream, to be popular (Ha)
[Post-Chorus]
Money on top of me (Uh-huh) x2
"""
lineas, _ = letra.lineas_de(TEXTO)
palabras = [w for _, ws in lineas for w in ws]
assert len(lineas) == 8, len(lineas)                                  # 6 frases + la repetida (x2), sin encabezados
assert "shе" not in palabras and "she" in palabras                   # la «е» cirílica pasa a latina
assert not any("(" in w for w in palabras)                            # coros fuera
conservados, _ = letra.lineas_de(TEXTO, True)
assert any("(Uh," in w or "(Uh-huh)" in w for _, ws in conservados for w in ws)
# solo se oyen 2 frases de 8: la letra sale entera igualmente, en orden y dentro de los huecos
oidas = [(4.6, 5.0, "I've", True), (5.0, 5.3, "seen", False), (5.3, 5.5, "the", False), (5.5, 6.0, "devil", False), (60.0, 60.4, "popular", False)]
frases, acierto = letra.alinear(lineas, oidas)
tiempos = [w[0] for f in frases for w in f["words"]]
assert len(tiempos) == len(palabras) and tiempos == sorted(tiempos), "debe salir entera y en orden"
assert 0 < acierto < 100
frases2, _ = letra.alinear(lineas, oidas, lambda a, b: [(a + 1, a + (b - a) / 2)])          # con «actividad de voz» el reparto cae solo en los tramos con voz
t2 = [w[0] for f in frases2 for w in f["words"]]
assert t2 == sorted(t2)
inf = letra.analizar(TEXTO, "")
assert inf["ok"] and inf["coros"] == 6 and len(inf["secciones"]) == 4, inf
# dúo por encabezados: «[Verse: The Weeknd]» → voz 1; «[Chorus: The Weeknd & Madonna]» → ambos; «Madonna» sola → voz 2; un tercer cantante no cuenta
DUO = """[Intro: Madonna & The Weeknd]
uno
[Verse 1: The Weeknd]
dos
tres
[Verse 2: Madonna]
cuatro
[Chorus: The Weeknd & Madonna, The Weeknd]
cinco
seis
[Post-Chorus: Playboi Carti & The Weeknd]
siete
"""
lin, cant = letra.lineas_de(DUO)
assert cant == ["The Weeknd", "Madonna"] or [c.lower() for c in cant] == ["the weeknd", "madonna"], cant
assert [q for q, _ in lin] == [3, 1, 1, 2, 3, 1, 1], [q for q, _ in lin]
assert letra.lineas_de("[Ana] hola\n[Luis] adios")[1] == ["Ana", "Luis"]       # las marcas [Nombre] de cada línea siguen funcionando
assert letra.lineas_de("hola\nadios")[1] == []
assert any("Dúo detectado" in a for a in letra.analizar(DUO)["avisos"])
print("test_letra: todo correcto")
