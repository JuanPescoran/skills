"""python -m unittest tests/prueba_investigacion.py"""
import copy
import datetime
import json
import pathlib
import subprocess
import sys
import tempfile
import unittest

RAIZ = pathlib.Path(__file__).resolve().parent.parent
SCRIPT = RAIZ / "scripts" / "investigacion.py"
sys.path.insert(0, str(SCRIPT.parent))
import investigacion as inv  # noqa: E402

BUENO = json.loads((RAIZ / "assets" / "investigacion.ejemplo.json").read_text(encoding="utf-8"))
BUENO["notas"][0]["revisar"] = str(datetime.date.today() + datetime.timedelta(days=90))
RESPUESTA = """**Va**: con menos de mil notas da igual, y los archivos son más simples.

**Qué lo sostiene**
- No hubo diferencia de tiempo ([estudio](https://example.com/estudio)).

**Qué está en contra**
- Con más de mil notas nadie lo ha medido.

**Lo nuevo en los últimos 12 meses**: salió otro formato en marzo y una base liviana en octubre. No cambia la respuesta.

**Necesito de ti**
- Que entres con tu cuenta a Rojas y Vega (2026): ahí está el texto completo del experimento, con las tablas por tamaño.

## Referencias

Rojas, A., & Vega, B. (2026). Files versus databases. *Journal of Notes, 30*(4), 327–350. https://doi.org/10.1234/ejemplo
"""
PIDE = "- Que entres con tu cuenta a Rojas y Vega (2026): ahí está el texto completo del experimento, con las tablas por tamaño."
REF = RESPUESTA.split("## Referencias\n\n")[1].strip()


class Base(unittest.TestCase):
    def setUp(self):
        self.i = copy.deepcopy(BUENO)

    def errores(self, respuesta=RESPUESTA, **k):
        return inv.revisar(self.i, respuesta, **k)[0]

    def dice(self, parte, respuesta=RESPUESTA, **k):
        e = self.errores(respuesta, **k)
        self.assertTrue(any(parte in x for x in e), f"no dijo «{parte}»: {e}")

    def pasa(self, respuesta=RESPUESTA, **k):
        self.assertEqual(self.errores(respuesta, **k), [])

    def con_enlace(self, u, en_texto=None):
        self.i["paginas"][0]["url"] = self.i["notas"][0]["fuente"] = u
        return RESPUESTA.replace("[estudio](https://example.com/estudio)", en_texto or f"[estudio]({u})")


class Respuesta(Base):
    def test_el_ejemplo_pasa(self):
        self.pasa()

    def test_primera_linea(self):
        self.dice("la primera línea", RESPUESTA.replace("**Va**: con", "Con"))
        for x in ("**No va**", "**Depende de** cuántas sean", "Va"):
            with self.subTest(x):
                self.pasa(RESPUESTA.replace("**Va**", x))

    def test_partes_que_faltan_o_estan_vacias(self):
        self.dice("no tiene la parte «Qué está en contra»", RESPUESTA.replace("**Qué está en contra**", "**Otra cosa**"))
        self.dice("«Qué está en contra» está vacía", RESPUESTA.replace("- Con más de mil notas nadie lo ha medido.", ""))
        self.dice("no tiene la parte «Lo nuevo»", RESPUESTA.replace("**Lo nuevo en los", "**Miré los"))

    def test_titulos_escritos_de_otra_forma(self):
        for t in ("## Qué está en contra", "### 2. En contra", "**Lo que está en contra**", "**Que esta en contra**", "**Que\u0301 esta\u0301 en contra**", "En contra:"):
            with self.subTest(t):
                self.pasa(RESPUESTA.replace("**Qué está en contra**", t))

    def test_lo_nuevo_con_mes_y_con_consecuencia(self):
        self.dice("cada una con su mes", RESPUESTA.replace(" en marzo", "").replace(" en octubre", ""))
        self.dice("cada una con su mes", RESPUESTA.replace(" en marzo", "").replace(" en octubre. No", ". No vi mediciones y no"))
        self.dice("si por eso cambia", RESPUESTA.replace(" No cambia la respuesta.", ""))
        self.pasa(RESPUESTA.replace("salió otro formato en marzo y una base liviana en octubre. No cambia la respuesta.", "no encontré nada; miré las notas de versión y arXiv."))

    def test_practicas(self):
        self.i["entrega"] = "practicas"
        t = f"""**Archivos con cabecera, desde la 1.7**: menos piezas que mantener.

| Qué hacer | Desde qué versión | Fuente |
|---|---|---|
| Un archivo por nota | 1.7 | https://example.com/estudio |

En contra: con más de mil notas nadie lo ha medido.
Lo nuevo: el formato 2 salió en marzo y se corrigió en octubre.
Ya no se recomienda: el índice a mano.
Necesito de ti: que entres con tu cuenta a Rojas y Vega (2026): ahí está el texto completo del experimento

## Referencias

{REF}"""
        self.pasa(t)
        self.dice("Ya no se recomienda", t.replace("Ya no se recomienda", "Antes"))
        self.dice("«Lo nuevo»", t.replace("Lo nuevo", "Además"))

    def test_avisa_si_es_larga(self):
        larga = RESPUESTA.replace("nadie lo ha medido.", "nadie lo ha medido. " + "palabra " * 430)
        self.assertTrue(any("recorta" in x for x in inv.revisar(self.i, larga)[1]))
        self.i.update(explica=True, conceptos=["notas", "archivos", "va"])
        self.assertFalse(any("recorta" in x for x in inv.revisar(self.i, larga)[1]))


    def test_si_explica_define_las_piezas(self):
        self.i["explica"] = True
        r = RESPUESTA.replace("**Qué lo sostiene**", "**Qué es**\n- **Nota:** un dato con su fuente.\n- **Índice:** la lista de lo que hay.\n- **Búsqueda:** cómo se llega a una nota.\n\n**Qué lo sostiene**")
        self.dice("conceptos", r)
        self.i["conceptos"] = ["Nota", "Índice", "Búsqueda"]
        self.pasa(r)
        self.i["conceptos"] = ["Nota", "nota", "Índice"]
        self.dice("tres o más", r)
        self.i["conceptos"] = ["Nota", "Índice", "Evaluación"]
        self.dice("falta Evaluación", r)
        self.i["conceptos"] = ["Nota", "Índice", "Búsqueda"]
        self.dice("falta Búsqueda", r.replace("cómo se llega a una nota.", ""))


class Enlaces(Base):
    def test_no_abierto(self):
        for u in ("https://example.com/otra", "HTTPS://example.com/otra", "www.example.org", "[x](//example.org/a)", "https://api.openalex.org/works/W1",
                  "https://example.com/estudio-falso", "https://example.com/estudio/otro", "https://example.com/estudio.html", "https://doi.org/10.9999/inventado"):
            with self.subTest(u):
                self.dice("no figura como abierta", RESPUESTA + "\n" + u)

    def test_enlaces_que_enganan(self):
        for u in ("https://example.org\\@example.com/estudio", "https://example.com/estudio@example.org", "https://example.com:443@example.org/estudio"):
            with self.subTest(u):
                self.assertTrue(self.errores(RESPUESTA + "\n" + u))

    def test_la_misma_pagina_escrita_distinto(self):
        r = self.con_enlace("https://arxiv.org/pdf/2604.03159v1.pdf", "https://arxiv.org/abs/2604.03159")
        self.pasa(r)
        self.pasa(self.con_enlace("https://example.com/wiki/Educaci%C3%B3n", "https://example.com/wiki/Educación"))
        self.pasa(self.con_enlace("https://example.com/a", "https://www.example.com/a/#parte"))

    def test_caracteres_raros(self):
        for u in ("https://example.com/Git_(software)", "https://example.com/Moore's_law", "https://example.com/id_", "https://example.com/a[1]", "https://example.com/研究"):
            for forma in ("[x]({})", "«{}»", "“{}”", "{}.", "({}),", "{}—dice", "**{}**", "{}。"):
                with self.subTest(forma.format(u)):
                    self.pasa(self.con_enlace(u, forma.format(u)))

    def test_descartado_solo_avisa(self):
        r = RESPUESTA + "\nhttps://example.com/ranking"
        self.pasa(r)
        self.assertTrue(any("descartada" in x for x in inv.revisar(self.i, r)[1]))

    def test_cerrada_que_no_se_pide_o_se_usa_como_prueba(self):
        self.dice("no pide entrar", RESPUESTA.replace(PIDE, "- Tu formato de cita."))
        for x in ("- Que entres a estos y me pases los PDF: Rojas y Vega (2026), que es el que más ayuda de todos los que hay.", "- Que entres con tu cuenta a Rojas y Vega (2026)."):
            self.dice("la fuente cerrada que más ayudaría", RESPUESTA.replace(PIDE, x))
        self.i["cerradas"].append({"url": "https://example.org/curso", "nombre": "el curso", "aporta": "Los ejercicios"})
        r = RESPUESTA.replace("**Necesito de ti**", "**Necesito de ti**\n- Que entres a el curso: https://example.org/curso")
        self.pasa(r)
        self.pasa(RESPUESTA.replace("**Necesito de ti**\n- Que", "**Necesito de ti**: que entres con tu cuenta a El Curso, https://example.org/curso\n- Que").replace("El Curso", "el curso"))
        self.dice("no la leíste", r.replace("nadie lo ha medido.", "nadie lo ha medido (https://example.org/curso)."))

    def test_sin_resultados(self):
        self.i = {"pregunta": "x", "tamano": "rápida", "paginas": [{"url": "https://example.com/r", "leido": "una parte", "usada": False, "motivo": "Vende"}],
                  "busquedas": [{"para": p, "consulta": p, "con": "WebSearch"} for p in ("contra", "nuevo")]}
        self.pasa("Depende de un dato que no encontré.\n\nEn contra: busqué dos veces y no encontré nada.\nLo nuevo: busqué en 2026 y tampoco hay nada.")


class Busquedas(Base):
    def test_repetir_no_cuenta(self):
        self.i["busquedas"][2]["consulta"] = "Plain text notes PROBLEMS, at scale."
        self.dice("faltan búsquedas en contra")

    def test_faltan_de_lo_nuevo(self):
        self.i["busquedas"].pop()
        self.dice("de lo nuevo")

    def test_la_rapida_pide_una_de_cada(self):
        self.i["tamano"] = "rápida"
        b = self.i["busquedas"]
        self.i["busquedas"] = [b[1], b[3]]
        self.pasa()
        self.i["busquedas"] = [b[0]]
        self.dice("faltan búsquedas en contra")

    def test_tema_ia_pide_los_tres(self):
        self.i["tema"] = "IA"
        for quien in inv.LABORATORIOS:
            self.dice(f"falta una guía de {quien}")
        self.i["paginas"] += [{"url": u, "leido": "una parte", "usada": True, "sostiene": "Empieza por lo más simple"} for u in
                              ("https://" + sitios[0] + "/a" for sitios in inv.LABORATORIOS.values())]
        self.pasa()
        self.i["paginas"][-1]["url"] = "https://" + "no" + inv.LABORATORIOS["Google"][0]
        self.dice("falta una guía de Google")

    def test_a_fondo_pide_las_seis_capas(self):
        r = RESPUESTA.replace("**Necesito de ti**", "**Dónde se aprende**: el curso abierto de la norma, y su examen como temario.\n\n**Necesito de ti**")
        self.i["tamano"] = "a fondo"
        self.pasa(r)
        self.dice("no tiene la parte «Dónde se aprende»")
        for malo in ("", "no hay", "Otro curso", "https://example.com/nunca", "https://example.com/ranking"):
            for capa in inv.CAPAS:
                with self.subTest(capa=capa, malo=malo):
                    self.i["capas"] = {**BUENO["capas"], capa: malo}
                    self.dice(f"en {capa} (", r)
        self.i["capas"] = {**BUENO["capas"], "examina": "https://example.com/estudio"}
        self.dice("titulos:", r)
        self.i["titulos"] = ["Agentes", "Evaluación", "Seguridad"]
        self.pasa(r)
        self.assertIn("Agentes; Evaluación; Seguridad", inv.bitacora(self.i))
        self.i["capas"] = 4
        self.dice("en define", r)


class Referencias(Base):
    def cambiar(self, texto, **k):
        self.i["referencias"][0].update(texto=texto, **k)
        return RESPUESTA.replace(REF, texto)

    def test_la_que_se_ve_es_la_revisada(self):
        self.dice("no es el que está en la respuesta", RESPUESTA.replace("Rojas, A., & Vega, B. (2026)", "Soto, C. (2020)"))

    def test_escrita_y_no_anotada(self):
        self.dice("no está en referencias", RESPUESTA + "\nSoto, C. (2020). Un libro que nadie abrió. Editorial Tal.")
        self.pasa(RESPUESTA + "\nExample. (2026). *Estudio*. https://example.com/estudio")

    def test_solo_el_resumen_pide_la_sesion(self):
        self.i["cerradas"] = []
        self.dice("solo leíste el resumen")
        self.i["referencias"][0]["leido"] = "completo"
        self.pasa()

    def test_dice_de_donde_salieron_los_datos(self):
        self.i["referencias"][0]["datos_de"] = "https://example.com/nunca"
        self.dice("datos_de")

    def test_datos_que_no_coinciden(self):
        for viejo, nuevo, parte in (("2026", "2025", "el año es"), ("Rojas", "Rosas", "no nombra a Rojas"), ("Vega", "Einstein", "no nombra a Vega"),
                                    ("Files versus databases", "Files against databases", "el título"), ("Journal of Notes", "Nature", "la fuente es"),
                                    ("10.1234/ejemplo", "10.1234/otro", "falta el DOI"), ("327–350", "327–351", "las páginas"), ("30*(4)", "30*(5)", "el número")):
            with self.subTest(nuevo):
                self.i = copy.deepcopy(BUENO)
                self.dice(parte, self.cambiar(REF.replace(viejo, nuevo)))

    def test_publicacion_anticipada_con_volumen(self):
        r = self.cambiar("Rojas, A., & Vega, B. (2026). Files versus databases. *Journal of Notes*. Advance online publication. https://doi.org/10.1234/ejemplo")
        for parte in ("el volumen es 30", "las páginas son 327-350", "publicación anticipada"):
            self.dice(parte, r)

    def test_ieee_y_vancouver_pasan(self):
        for estilo, t in (("ieee", 'A. Rojas and B. Vega, "Files versus databases," *J. Notes*, vol. 30, no. 4, pp. 327–350, 2026, doi: 10.1234/ejemplo.'),
                          ("vancouver", "Rojas A, Vega B. Files versus databases. J Notes. 2026;30(4):327–50.")):
            with self.subTest(estilo):
                self.pasa(self.cambiar(t, estilo=estilo))

    def test_titulos_dificiles(self):
        for titulo, escrito in (("Public trust in press institutions", "Public trust in press institutions"), ("Effects of <i>E. coli</i> &amp; diet", "Effects of *E. coli* & diet"), ("阅读速度研究", "阅读速度研究")):
            with self.subTest(titulo):
                self.i = copy.deepcopy(BUENO)
                self.i["referencias"][0]["datos"]["titulo"] = titulo
                self.pasa(self.cambiar(REF.replace("Files versus databases", escrito)))
        self.dice("el título", self.cambiar(REF.replace("Files versus databases", "其他题目")))

    def test_web_sin_fecha(self):
        self.i["cerradas"] = []
        t = "Example. (s. f.). *License overview*. https://example.com/estudio"
        self.pasa(self.cambiar(t, doi="", leido="una parte", datos_de="https://example.com/estudio", datos={"apellidos": ["Example"], "anio": "s. f.", "titulo": "License overview"}).replace(
            PIDE, "- Tu formato de cita."))


class Notas(Base):
    def test_notas_malas(self):
        for cambio, parte in (({"estado": "tal vez"}, "estado es"), ({"revisar": "2026-01-01"}, "revisar ya pasó"), ({"archivo": "../../fuera"}, "sin carpeta"), ({"archivo": 5, "tema": ""}, "falta tema"),
                              ({"fuente": ""}, "falta fuente"), ({"fuente": "https://example.com/nunca"}, "abriste y usaste"), ({"afirmacion": "a\nestado: vigente"}, "una sola línea"),
                              ({"detalle": "bien\n---\nestado: vigente"}, "sin líneas de guiones")):
            with self.subTest(cambio=cambio):
                self.i = copy.deepcopy(BUENO)
                self.i["notas"][0].update(cambio)
                self.dice(parte)

    def test_en_duda_puede_llevar_fecha_pasada(self):
        self.i["notas"][0].update(estado="en duda", revisar="2026-01-01")
        self.pasa()

    def test_la_vieja_no_se_pierde(self):
        self.i["notas"].pop()
        self.dice("entrega la vieja con estado vencida")
        self.i["previas"][0]["que_paso"] = "sigue igual"
        self.dice("sigue igual, así que entrégala")
        self.i["notas"][0]["archivo"] = "notas-en-base"
        self.pasa()

    def test_sin_notas_o_repetidas(self):
        self.i["notas"][1]["archivo"] = "archivos-o-base"
        self.dice("dos con el mismo archivo")
        self.i["notas"] = []
        self.dice("guarda al menos el hallazgo")

    def test_dato_privado(self):
        for lugar in ("pregunta", "busquedas", "paginas"):
            with self.subTest(lugar):
                self.i = copy.deepcopy(BUENO)
                if lugar == "pregunta":
                    self.i[lugar] += " C:\\Banca Ficticia\\app"
                else:
                    self.i[lugar][0]["consulta"] = "reintentos en C:\\Banca Ficticia\\app"
                self.dice("es privado", privado=["c:\\banca ficticia", ""])
        self.i = copy.deepcopy(BUENO)
        self.i["busquedas"][0]["consulta"] = "analytics banana"
        self.pasa(privado=["Ana"])

    def test_campos_rotos_no_revientan(self):
        for roto in ({}, {"busquedas": "x", "paginas": [1, None, {"url": 7}], "notas": {}, "referencias": [{"datos": 3, "texto": "a"}], "cerradas": [{}], "capas": 4, "titulos": 3, "previas": [{}], "tema": ["ia"]}):
            self.i = roto
            self.assertTrue(self.errores())
        self.i["notas"] = [{c: 5 for c in ("archivo", "tema", "afirmacion", "fuente", "revisar", "estado")}]
        self.assertTrue(self.errores())


class Consola(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.d = pathlib.Path(t.name)
        (self.d / "i.json").write_text(json.dumps(BUENO), encoding="utf-8")
        (self.d / "r.md").write_text(RESPUESTA, encoding="utf-8")

    def correr(self, *a, privado=("--nada-privado",)):
        return subprocess.run([sys.executable, str(SCRIPT), *map(str, a), *privado], capture_output=True, text=True, encoding="utf-8")

    def escribir(self, salida, archivo="i.json"):
        return self.correr("escribir", self.d / archivo, "--respuesta", self.d / "r.md", "--salida", salida)

    def test_escribe_y_no_pisa(self):
        s = self.escribir(self.d / "s")
        self.assertEqual(s.returncode, 0, s.stdout + s.stderr)
        self.assertEqual(sorted(p.name for p in (self.d / "s").rglob("*.md")), ["archivos-o-base.md", "bitacora.md", "notas-en-base.md"])
        self.assertIn("estado: vencida", (self.d / "s/notas/notas-en-base.md").read_text(encoding="utf-8"))
        (self.d / "s/notas/notas-en-base.md").write_text("mío", encoding="utf-8")
        s = self.escribir(self.d / "s")
        self.assertEqual((s.returncode, (self.d / "s/notas/notas-en-base.md").read_text(encoding="utf-8")), (1, "mío"))

    def test_no_escribe_si_no_pasa_ni_dentro_de_cerebro(self):
        malo = copy.deepcopy(BUENO)
        malo["notas"][0]["archivo"] = "../../x"
        (self.d / "m.json").write_text(json.dumps(malo), encoding="utf-8")
        self.assertEqual(self.escribir(self.d / "t", "m.json").returncode, 1)
        self.assertFalse((self.d / "t").exists())
        (self.d / "c/herramientas").mkdir(parents=True)
        (self.d / "c/herramientas/cerebro.py").write_text("", encoding="utf-8")
        s = self.escribir(self.d / "c/investigacion")
        self.assertEqual(s.returncode, 1)
        self.assertIn("dentro del repositorio de notas", s.stdout)

    def test_pide_decir_que_es_privado(self):
        self.assertEqual(self.correr("revisar", self.d / "i.json", "--respuesta", self.d / "r.md", privado=()).returncode, 2)
        self.assertEqual(self.correr("revisar", self.d / "i.json", "--respuesta", self.d / "r.md", privado=("--privado", "estudio de archivos")).returncode, 1)

    def test_archivo_que_no_se_lee(self):
        (self.d / "a.json").write_text("{", encoding="utf-8")
        self.assertEqual(self.escribir(self.d / "z", "a.json").returncode, 2)
        self.assertEqual(self.correr("revisar", self.d / "no.json", "--respuesta", "x").returncode, 2)

    def test_lo_escrito_no_trae_formato_ajeno(self):
        b = inv.bitacora({"paginas": [{"url": "https://example.com/a(1)", "titulo": "x](javascript:1) ![i](https://example.org/p.png) <img src=x>", "usada": True}, {"url": "javascript:1", "titulo": "y"}]})
        for malo in (r"(?<!\\)\]\(javascript", r"(?<!\\)!\[", "<img", r"a\(1\)"):
            self.assertNotRegex(b, malo)
        self.assertIn("tema: 'Obsidian: licencia'", inv.nota({**BUENO["notas"][0], "tema": "Obsidian: licencia"}))


if __name__ == "__main__":
    unittest.main()
