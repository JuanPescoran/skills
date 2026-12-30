"""Pruebas de laminas.py. Corre: python -m unittest discover -s tests
Las que dibujan piden LibreOffice y poppler, o Chromium; si no están, se saltan."""
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from decimal import Decimal
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "scripts"))
import laminas as L  # noqa: E402
from pptx import Presentation  # noqa: E402
from pptx.chart.data import CategoryChartData  # noqa: E402
from pptx.dml.color import RGBColor  # noqa: E402
from pptx.enum.chart import XL_CHART_TYPE  # noqa: E402
from pptx.enum.shapes import MSO_SHAPE  # noqa: E402
from pptx.util import Inches, Pt  # noqa: E402

DIBUJA = shutil.which("soffice") and shutil.which("pdftotext")
MATERIAL = "Hay 80 casos y 66 salieron bien. Antes demoraba 14 minutos y ahora 6. Son 1 200 personas. Falla dos veces al mes. El umbral es 0,4."


def caja(s, x, y, w, h, t, tam=20, nombre=None, fondo=False):
    f = s.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(x), Inches(y), Inches(w), Inches(h)) if fondo else s.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    if fondo:
        f.fill.solid()
        f.fill.fore_color.rgb = RGBColor(230, 230, 230)
    if nombre:
        f.name = nombre
    f.text_frame.word_wrap = True
    f.text_frame.text = t
    for p in f.text_frame.paragraphs:
        for r in p.runs:
            r.font.size, r.font.name = Pt(tam), "Liberation Sans"
            r.font.color.rgb = RGBColor(20, 20, 20)
    return f


class Base(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.d = Path(t.name)
        self.mat = self.texto("material.md", MATERIAL)

    def texto(self, nombre, t):
        f = self.d / nombre
        f.write_text(t, encoding="utf-8")
        return f

    def deck(self, *laminas, nombre="d.pptx"):
        """Cada lámina: (título, función que la llena)."""
        p = Presentation()
        p.slide_width, p.slide_height = Inches(13.333), Inches(7.5)
        for titulo, llenar in laminas:
            s = p.slides.add_slide(p.slide_layouts[6])
            caja(s, 0.8, 0.5, 11.5, 0.9, titulo, 30, "Título")
            if llenar:
                llenar(s)
        p.save(self.d / nombre)
        return self.d / nombre

    def medir(self, deck, minutos=10, dibuja=False, **k):
        r = L.medir(deck, minutos, [self.mat], dibuja=dibuja, **k)
        return r, [f"{x['que']}:{x['lamina']}:{x['detalle']}" for x in r["arregla"]], [f"{x['que']}:{x['lamina']}:{x['detalle']}" for x in r["mira"]]

    def tiene(self, texto, lista):
        self.assertTrue(any(texto in x for x in lista), f"«{texto}» no está en {lista}")


BIEN = [("Pedimos un sí para automatizar el reporte", lambda s: caja(s, 0.8, 2, 8, 1, "Con lo que ya tenemos")),
        ("Ahora 66 de 80 casos salen bien", lambda s: caja(s, 0.8, 2, 8, 1, "Antes demoraba 14 minutos; ahora 6")),
        ("Hoy necesitamos su sí para empezar", None)]


class Cifras(Base):
    def test_formas_de_escribir_un_numero(self):
        for t, v in (("1 200", 1200), ("1.200", 1200), ("1,200", 1200), ("0,4", "0.4"), ("0.4", "0.4"), ("12.345,67", "12345.67"), ("1,234,567", 1234567), ("82,5", "82.5"), ("0,125", "0.125")):
            self.assertEqual(L.numero(t), Decimal(str(v)), t)
        self.assertEqual([v for _, v in L.cifras("OE1 y v2 no, pero 3 sí; https://ocw.mit.edu/99")], [Decimal(3)])

    def test_cifra_inventada_en_cada_lugar(self):
        def grafico(s):
            d = CategoryChartData()
            d.categories = ["Antes", "Ahora"]
            d.add_series("min", (14, 9))
            s.shapes.add_chart(XL_CHART_TYPE.COLUMN_CLUSTERED, Inches(1), Inches(2), Inches(5), Inches(3), d)
        d = self.deck(BIEN[0], ("Ahorramos 300 horas cada mes", grafico), ("Son 1.200 personas las que esperan", None))
        g = self.texto("g.md", "## 1. Uno · 0:20\n- ahorra 45 soles\n## 2. Dos · 0:20\n- son 80\n## 3. Tres · 0:20\n- fin")
        q = self.texto("q.md", "".join(f"## {n}. ¿Por qué?\nPorque son {80 if n else 77}.\n" for n in range(5)))
        _, a, _ = self.medir(d, guion=g, preguntas=q)
        for t in ("lámina: 300", "gráfico: 9", "guion: 45", "respuesta: 77"):
            self.tiene(t, a)
        self.assertEqual(len([x for x in a if x.startswith("cifras")]), 4)

    def test_por_confirmar_fecha_y_numero_en_letras(self):
        d = self.deck(BIEN[0], ("El costo sería de S/ 900, por confirmar", None), ("Empezamos el 12 de enero de 2027", None), ("Se ahorran nueve horas por turno", None))
        _, a, m = self.medir(d)
        self.assertEqual(a, [])
        for t in ("2027", "12 no está", "«nueve»"):
            self.tiene(t, m)

    def test_cifra_grande_sola_en_su_caja(self):
        for t in ("45%", "300", "82,5", "S/ 9", "S/.5000", "$3M", "500k", "45min", "x10", "2h50"):
            _, a, _ = self.medir(self.deck(BIEN[0], ("Esta cifra no la dio nadie todavía", lambda s: caja(s, 1, 2, 3, 1, t, 54)), BIEN[2]))
            self.assertTrue(any(x.startswith("cifras:2") for x in a), t)
        pasos = lambda s: [caja(s, 1, n + 1, 1, 0.6, str(n)) for n in (1, 2, 3)]
        self.assertEqual(self.medir(self.deck(BIEN[0], ("El camino tiene tres pasos muy cortos", pasos), BIEN[2]))[1], [])

    def test_no_toda_cifra_con_de_es_una_fecha(self):
        d = self.deck(BIEN[0], ("Ahorro de 5000 soles al mes", None), ("Un total de 900 reclamos menos", None), BIEN[2])
        self.assertEqual(len(self.medir(d)[1]), 2)
        self.mat = self.texto("m.md", MATERIAL + " Son 1 500 000. Fue el 12 de enero de 2027, a las 2:30 de la tarde. Vale 3 mil.")
        d = self.deck(BIEN[0], ("Son 1,5 millones y vale 3 000", None), ("Fue el 12/01/2027 a las 14:30", None), BIEN[2])
        self.assertEqual(self.medir(d)[1], [])

    def test_misma_cifra_con_otra_unidad(self):
        d = self.deck(BIEN[0], ("Bajó 6 % y cuesta S/ 66 cada uno", None), ("Ahorramos 80 millones en un año", None), BIEN[2])
        _, a, m = self.medir(d)
        self.tiene("80 millones", a)
        self.tiene("no como porcentaje", m)
        self.tiene("no como dinero", m)

    def test_pie_fuente_notas_y_titulo_de_un_grafico(self):
        abajo = lambda s: caja(s, 1, 6.8, 9, 0.4, "Ahorramos 500000 soles", 11)
        _, a, _ = self.medir(self.deck(*[(f"Esta idea se repite abajo {x}", abajo) for x in "abcd"]))
        self.assertEqual(len([x for x in a if "500000" in x]), 4)
        _, a, _ = self.medir(self.deck(BIEN[0], ("La fuente dice mucho más de eso", lambda s: caja(s, 1, 6, 9, 1, "Fuente: " + "dato largo " * 20 + "999 millones")), BIEN[2]))
        self.tiene("999 millones", a)
        self.tiene("palabras:2", a)
        def grafico(s):
            d = CategoryChartData()
            d.categories = ["Antes"]
            d.add_series("ahorro 9999", (14,))
            g = s.shapes.add_chart(XL_CHART_TYPE.COLUMN_CLUSTERED, Inches(1), Inches(2), Inches(5), Inches(3), d).chart
            g.has_title, g.chart_title.text_frame.text = True, "Ahorra 777 horas"
            s.notes_slide.notes_text_frame.text = "[0:40 – 2:30] Decir 888\n## 3. Otra · 0:55"
        _, a, _ = self.medir(self.deck(BIEN[0], ("El gráfico trae lo que nadie dijo", grafico), BIEN[2]))
        for t in ("9999", "777", "notas: 888"):
            self.tiene(t, a)

    def test_material_que_no_es_texto(self):
        import zipfile
        f = self.d / "notas del jefe ñ.docx"
        with zipfile.ZipFile(f, "w") as z:
            z.writestr("word/document.xml", "<w:p><w:r><w:t>Hay 80 casos y 66 </w:t></w:r><w:r><w:t>salieron bien; antes 14 y ahora 6</w:t></w:r></w:p>")
        self.mat = f
        self.assertEqual(self.medir(self.deck(*BIEN))[1], [])
        self.mat = self.deck(*BIEN, nombre="antes.pptx")
        self.assertEqual(self.medir(self.deck(*BIEN))[1], [])
        self.mat = self.d / "x.bin"
        self.mat.write_bytes(b"\0\1\2")
        with self.assertRaisesRegex(L.Falta, "no es texto"):
            self.medir(self.deck(*BIEN))

    def test_cuentas(self):
        c = lambda t: L.cuentas(self.texto("c.txt", t), {v for _, v in L.cifras(MATERIAL)})
        self.assertEqual(c("82,5 = 66 / 80 * 100\n83 % = 66 / 80 * 100\n8 = 14 - 6\n16 = 8 * 2"), ({Decimal("82.5"), Decimal(83), Decimal(8)}, ["cuentas: «16 = 8 * 2» usa 2, que no está en el material"]))
        self.tiene("da 82.5, no 90", c("90 = 66 / 80 * 100")[1])
        for t in ("100 = 100", "300 = 60 * 60 / 12", "84000 = 1000 * 7 * 12"):
            self.tiene("no usa ninguna cifra del material", c(t)[1])
        self.assertEqual(c("1 = 14 x 6 - 83\n84 = 14 x 6")[0], {Decimal(84)})
        for mala in ("90 = open('x')", "9 = 66 ** 80 ** 80", "hola", "5 = 6 / 0"):
            self.tiene("no entiendo", c(mala)[1])

    def test_porcentaje_de_un_grafico(self):
        def grafico(s):
            d = CategoryChartData()
            d.categories = ["Ahora"]
            d.add_series("bien", (66 / 80,))
            s.shapes.add_chart(XL_CHART_TYPE.COLUMN_CLUSTERED, Inches(1), Inches(2), Inches(5), Inches(3), d)
        d = self.deck(BIEN[0], ("Ahora 83 de cada 100 salen bien", grafico), BIEN[2])
        self.tiene("gráfico: 0.825", self.medir(d)[1])
        self.assertEqual(self.medir(d, ruta_cuentas=self.texto("c.txt", "83 = 66 / 80 * 100"))[1], [])


class Texto(Base):
    def test_veinticinco_palabras(self):
        largo = "palabra " * 26
        d = self.deck(BIEN[0], ("Esta lámina tiene demasiado texto encima", lambda s: caja(s, 1, 2, 8, 2, largo)), BIEN[2])
        self.tiene("palabras:2:tiene 26", self.medir(d)[1])

    def test_literal_solo_si_esta_en_el_material(self):
        obj = "Reducir el tiempo de respuesta de los reclamos por cobro duplicado mediante un asistente que reúna los datos del caso y proponga una respuesta que una persona aprueba antes de enviarla"
        self.mat = self.texto("m2.md", MATERIAL + "\n" + obj + ".")
        d = lambda t: self.deck(BIEN[0], ("Objetivo: responder antes sin perder el control", lambda s: caja(s, 1, 2, 8, 2, t)), BIEN[2])
        self.assertEqual(self.medir(d(obj), literal=[2])[1], [])
        self.tiene("no está así en el material", self.medir(d(obj.replace("reúna", "junte")), literal=[2])[1])

    def test_tablas_pie_y_numero_no_cuentan(self):
        def llenar(s):
            t = s.shapes.add_table(6, 5, Inches(1), Inches(2), Inches(8), Inches(3)).table
            for r in t.rows:
                for c in r.cells:
                    c.text = "dato aquí"
            pie(s)
            caja(s, 12.3, 6.9, 0.6, 0.4, "2", 11)
        pie = lambda s: caja(s, 0.8, 6.9, 9, 0.4, "Curso de ingeniería, exposición de avance del grupo", 11)
        r, a, _ = self.medir(self.deck(("Pedimos un sí para automatizar el reporte", pie), ("La tabla dice todo lo que hay", llenar), ("Ahora 66 de 80 casos salen bien", pie), BIEN[2]))
        self.assertEqual((a, r["palabras"][2]), ([], 0))

    def test_sin_titulo_y_titulo_larguisimo(self):
        p = Presentation()
        for t in ("palabra " * 60, "palabra " * 60):
            caja(p.slides.add_slide(p.slide_layouts[6]), 1, 2, 7, 3, t)
        p.save(self.d / "s.pptx")
        _, a, _ = self.medir(self.d / "s.pptx")
        self.tiene("no tiene título", a)
        self.tiene("tiene 60 palabras", a)
        self.tiene("el título tiene 20 palabras", self.medir(self.deck(BIEN[0], ("palabra " * 20, None), BIEN[2]))[1])

    def test_literal_no_admite_agregados(self):
        self.mat = self.texto("m2.md", MATERIAL + "\n" + "palabra copiada " * 14)
        d = self.deck(BIEN[0], ("Objetivo: responder antes sin perder control", lambda s: (caja(s, 1, 2, 8, 2, "palabra copiada " * 14), caja(s, 1, 5, 5, 1, "aprobado ya por gerencia"))), BIEN[2])
        self.tiene("«aprobado ya por gerencia» no está así", self.medir(d, literal=[2])[1])

    def test_respaldo_se_dice_con_dos_puntos(self):
        r, a, m = self.medir(self.deck(BIEN[0], ("Respaldo diario evita perder los datos", lambda s: caja(s, 1, 2, 9, 3, "palabra " * 40)), ("Respaldo: el costo por mes", None), BIEN[2]))
        self.assertEqual((r["laminas"], r["respaldo"]), (3, 1))
        self.tiene("palabras:2", a)
        self.tiene("está antes del cierre", m)

    def test_rotulos(self):
        _, _, m = self.medir(self.deck(BIEN[0], ("Resultados", None), ("Objetivos específicos del proyecto", None), ("En mayo se perdió la copia", None), BIEN[2]))
        self.assertEqual([x.split(":")[1] for x in m], ["2"])

    def test_la_cifra_gigante_no_es_el_titulo(self):
        p = Presentation()
        s = p.slides.add_slide(p.slide_layouts[6])
        caja(s, 0.5, 0.4, 8, 0.8, "En noviembre salió tarde siete veces", 26)
        caja(s, 0.5, 2.5, 3, 1.2, "7 de 30", 60)
        p.save(self.d / "x.pptx")
        self.assertEqual(L.leer(self.d / "x.pptx")[0]["titulo"], "En noviembre salió tarde siete veces")


class Tiempo(Base):
    def test_laminas_y_respaldo(self):
        d = self.deck(*[(f"Esta es la idea que cuenta {'a' * n}", None) for n in range(1, 6)], ("Respaldo: el detalle del costo", None))
        self.tiene("son 5 láminas para 3 minutos. Pasa a respaldo 2", self.medir(d, 3)[1])
        self.assertEqual(self.medir(d, 3, mas="lo exige la rúbrica")[1], [])
        r, a, _ = self.medir(d, 5)
        self.assertEqual((a, r["respaldo"]), ([], 1))

    def test_guion(self):
        d = self.deck(*BIEN)
        g = lambda t: self.medir(d, 2, mas="x", guion=self.texto("g.md", t))
        self.assertEqual(g("## 1. Uno · 0:20\nHola a todos\n## 2. Dos · 0:20\n- idea\n## 3. Tres · 0:20\nGracias")[1], [])
        self.tiene("el tope es 1:30", g("## 1. Uno · 1:00\nHola\n## 2. Dos · 1:00\n- idea\n## 3. Tres · 1:00\nGracias")[1])
        parrafo = "esto es algo que alguien tendría que leer " * 5
        self.tiene("párrafos para leer", g(f"## 1. Uno · 0:20\nHola\n## 2. Dos · 0:40\n{parrafo}\n## 3. Tres · 0:20\nGracias")[1])
        self.tiene("no caben en 0:10", g(f"## 1. Uno · 0:10\n{parrafo}\n## 2. Dos · 0:20\n- a\n## 3. Tres · 0:20\nGracias")[1])
        self.tiene("lee lo que ya está", g("## 1. Uno · 0:20\nHola\n## 2. Dos · 0:20\n- antes demoraba 14 minutos y ahora 6 minutos\n- ahora 66 de 80 casos salen bien\n## 3. Tres · 0:20\nGracias")[2])

    def test_otras_formas_de_decir_el_tiempo(self):
        lee = lambda t: [(p["n"], p["segundos"]) for p in L.leer_guion(self.texto("g.md", t))]
        self.assertEqual(lee("## Lámina 1. Uno (0:00 – 0:40)\n## Lámina 2. Dos (0:40 – 2:30)\n## Preguntas probables"), [(1, 40), (2, 110)])
        self.assertEqual(lee("## 1. Uno (40 s)\n## 2. Dos (1 min 15 s)\n## 3. Tres (1 min)\n## Si no responde\n"), [(1, 40), (2, 75), (3, 60)])
        self.assertEqual(lee("**1. Uno** · 0:15\n**2. Dos** · 0:55"), [(1, 15), (2, 55)])
        self.assertEqual(lee("## Lámina 2: el problema · 3:00\n## Apertura · 1:00\n## 1. El reporte sale a las 9:00\n## Cómo usar el guion"), [(2, 180), (0, 60), (1, None)])
        p = L.leer_guion(self.texto("g.md", "# Guion\nintro\n## 1. Uno · 0:20\n- idea\n### Transición\nuna frase\nque sigue abajo\n\notra"))
        self.assertEqual([x["lineas"] for x in p], [["idea", "una frase que sigue abajo", "otra"]])
        d = self.deck(*BIEN)
        g = self.texto("g.md", "\n".join(f"## {n}. Parte · 0:{t}\n- idea" for n, t in enumerate((20, 30, 40, 50, 55), 1)))
        _, a, m = self.medir(d, 2, mas="x", guion=g)
        self.tiene("el tope es 1:30", a)
        self.tiene("como la hora de un reloj", m)

    def test_guion_entero_si_insistio(self):
        d, g = self.deck(*BIEN), self.texto("g.md", "## 1. Uno · 0:20\nHola\n## 2. Dos · 1:00\n" + "leer todo esto de corrido " * 10 + "\n## 3. Tres · 0:20\nGracias")
        self.tiene("párrafos para leer", self.medir(d, guion=g)[1])
        self.assertEqual(self.medir(d, guion=g, entero="insistió después del aviso")[1], [])

    def test_preguntas(self):
        d = self.deck(*BIEN)
        q = lambda t: self.medir(d, preguntas=self.texto("q.md", t))[1]
        self.tiene("hay 1 preguntas y van 5", q("## 1. ¿Por qué?\nPorque sí."))
        self.tiene("la respuesta toma", q("## 1. ¿Por qué?\n" + "palabra " * 80 + "\n" + "## ¿Y?\nSí.\n" * 4))
        self.assertEqual(q("**¿Cuánto?**\nPoco.\n" * 5), [])

    def test_los_ejemplos_cumplen(self):
        d = self.deck(("Pedimos mover los respaldos a otra sede", None), ("En mayo se perdieron también las copias", None), ("Con dos sedes una gotera ya no se lleva todo", None), ("Hoy necesitamos su sí para empezar", None))
        self.mat = self.texto("m.md", "El 30 de marzo.")
        _, a, _ = self.medir(d, 10, guion=RAIZ / "assets/guion.ejemplo.md", preguntas=RAIZ / "assets/preguntas.ejemplo.md")
        self.assertEqual(a, [])


@unittest.skipUnless(DIBUJA, "sin LibreOffice o poppler")
class Dibujo(Base):
    def test_bien_y_mal(self):
        d = self.deck(*BIEN, ("Esto se sale de su recuadro gris", lambda s: caja(s, 1, 2, 2.5, 0.7, "un texto que no cabe de ninguna manera en esta caja", 20, fondo=True)),
                      ("Estas dos cajas quedan una encima", lambda s: (caja(s, 1, 2, 5, 1, "primera caja con texto"), caja(s, 1.3, 2.05, 5, 1, "segunda distinta sobre ella"))),
                      ("Esta caja pasa por el borde", lambda s: caja(s, 11.5, 3, 4, 1, "un texto que sigue de largo y se corta en el borde")),
                      ("La tarjeta tiene su texto en otra caja", lambda s: (caja(s, 1, 2, 3, 1, "", fondo=True), caja(s, 1.1, 2.1, 2.8, 0.8, "este texto va aparte de la tarjeta y baja más de lo que ella mide"))))
        _, a, _ = self.medir(d, dibuja=True)
        self.assertEqual(sorted({x.split(":")[1] for x in a}), ["4", "5", "6", "7"], a)
        for t in ("se sale de su recuadro", "queda encima de", "4:«un texto", "7:«este texto"):
            self.tiene(t, a)

    def test_tabla_cortada_caja_cortada_y_texto_tapado(self):
        def tabla(s):
            t = s.shapes.add_table(20, 2, Inches(1), Inches(1.6), Inches(8), Inches(5)).table
            for n, f in enumerate(t.rows):
                for x in f.cells:
                    x.text = f"fila de la letra {'abcdefghijklmnopqrst'[n]}"
        def tapado(s):
            caja(s, 1, 2, 5, 1, "esto queda debajo de todo")
            caja(s, 0.8, 1.8, 6, 1.5, "", fondo=True)
        d = self.deck(BIEN[0], ("Esta tabla no entra en la lámina", tabla), ("Esta caja llega hasta el borde de abajo", lambda s: caja(s, 1, 5.6, 6, 1.5, "\n".join(f"renglón {x}" for x in "abcdefg"))),
                      ("Este texto quedó debajo de un recuadro", tapado), BIEN[2])
        _, a, _ = self.medir(d, dibuja=True)
        self.assertEqual(sorted({x.split(":")[1] for x in a if x.startswith("se ve")}), ["2", "3", "4"], a)
        self.tiene("queda tapado", a)

    def test_mayusculas_giro_y_lamina_a_medio_llenar(self):
        p = Presentation()
        for t in ("Hoy necesitamos su sí para empezar", "Ahora 66 de 80 casos salen bien", "Este título va con su diseño normal"):
            s = p.slides.add_slide(p.slide_layouts[2])
            s.shapes.title.text = t
            s.placeholders[1].text = "un texto corto"
        f = caja(p.slides[1], 7, 3, 3, 0.5, "de costado", 14, fondo=True)
        f.rotation = 90
        p.save(self.d / "m.pptx")
        self.assertEqual(self.medir(self.d / "m.pptx", dibuja=True)[1], [])
        _, _, m = self.medir(self.deck(*BIEN), dibuja=True)
        self.tiene("se ve:2:la mitad de abajo está vacía", m)

    def test_sin_con_que_dibujar(self):
        r = subprocess.run([sys.executable, "-B", str(RAIZ / "scripts/laminas.py"), "medir", str(self.deck(*BIEN)), "--minutos", "2", "--material", str(self.mat)], capture_output=True, text=True, env={"PATH": "/nada"})
        self.assertIn("son 3 láminas para 2 minutos", r.stdout + r.stderr)
        self.assertIn("aquí no la pude dibujar", r.stdout)

    def test_capturas_de_esta_version(self):
        d = self.deck(*BIEN)
        corre = lambda *a: subprocess.run([sys.executable, "-B", str(RAIZ / "scripts/laminas.py"), *map(str, a)], capture_output=True, text=True)
        medir = ("medir", d, "--minutos", 10, "--material", self.mat, "--capturas", self.d / "cap")
        self.assertIn("faltan las capturas", corre(*medir).stdout)
        self.assertIn("3 capturas", corre("capturas", d, self.d / "cap").stdout)
        o = corre(*medir)
        self.assertEqual(o.returncode, 0, o.stdout + o.stderr)
        (self.d / "cap/lamina-02.png").write_bytes(b"otra")
        self.assertIn("faltan o cambiaron lamina-02.png", corre(*medir).stdout)
        self.deck(*BIEN[:2], ("Hoy necesitamos su permiso para empezar", None))
        self.assertIn("no hay capturas de esta versión", corre(*medir).stdout)
        self.deck(*BIEN[:2])
        self.assertIn("no las mires: lamina-03.png", corre("capturas", d, self.d / "cap").stdout)
        self.deck(*BIEN)
        self.assertEqual(json.loads(corre(*medir, "--json").stdout)["laminas"], 3)

    def test_lamina_oculta_y_grupo(self):
        p = Presentation()
        for n in range(3):
            s = p.slides.add_slide(p.slide_layouts[5])
            s.shapes.title.text = f"Esta es la idea número {'abc'[n]}"
            g = s.shapes.add_group_shape()
            b = g.shapes.add_textbox(Inches(1), Inches(3), Inches(4), Inches(1))
            b.text_frame.text = "dentro del grupo"
            if n == 1:
                s._element.set("show", "0")
        p.save(self.d / "o.pptx")
        r, a, _ = self.medir(self.d / "o.pptx", dibuja=True)
        self.assertEqual((r["laminas"], r["respaldo"], a), (2, 1, []))


class Claude(Base):
    def armar(self, **slides):
        r = self.d / "deck/project"
        (r / "slides").mkdir(parents=True, exist_ok=True)
        (r / "deck.json").write_text(json.dumps({"v": 5, "order": list(slides)}), encoding="utf-8")
        (r / "deck.css").write_text("section{padding:128px;background:#fff}p{font-size:36px}.card{background:#eee;padding:24px;width:400px}", encoding="utf-8")
        for k, v in slides.items():
            (r / f"slides/{k}.html").write_text(v, encoding="utf-8")
        return self.d / "deck"

    def test_leer(self):
        d = self.armar(b='<section id="b"><h2>Ahora 66 de 80 <b>salen</b> bien</h2><p>Antes demoraba 14 minutos</p><table><tr><td>uno dos tres</td></tr></table><p class="source">Fuente: registro</p><aside>decir 99</aside></section>',
                       a='<section id="a" hidden><h2>El costo en detalle</h2></section>')
        ls = L.leer(d)
        self.assertEqual([(l["titulo"], l["respaldo"], l["notas"]) for l in ls], [("Ahora 66 de 80 salen bien", False, "decir 99"), ("El costo en detalle", True, "")])
        self.assertEqual(self.medir(d)[0]["palabras"], {1: 4})

    def test_todo_texto_cuenta_y_el_archivo_puede_venir_mal(self):
        d = self.armar(a='<section id="a"><h2>Todo el texto de aquí cuenta</h2><div>un texto <b>suelto</b> con 999999</div><ul><li><p>dentro de una lista</p></li></ul><p>afuera <span>888888</span></p><script>var x = 777777</script></section>')
        r, a, _ = self.medir(d)
        self.assertEqual(r["palabras"], {1: 11})
        self.assertEqual(len([x for x in a if x.startswith("cifras")]), 2)
        for malo in ('{"size": "0:0"}', '{"size": "ancho"}', '[]', '{"order": {"a": 1}}'):
            (d / "project/deck.json").write_text(malo, encoding="utf-8")
            with self.assertRaises(L.Falta):
                L.leer(d)
        (d / "project/deck.json").write_text('{"order": [{"a": 1}, "a", "a"]}', encoding="utf-8")
        self.assertEqual(len(L.leer(d)), 1)

    def test_dibujar(self):
        try:
            from playwright.sync_api import sync_playwright
            with sync_playwright() as p:
                p.chromium.launch().close()
        except Exception:
            self.skipTest("sin Chromium")
        d = self.armar(a='<section id="a"><h2>Esta lámina está bien puesta</h2><p>con poco texto</p></section>',
                       b='<section id="b"><h2>Esta se sale de su tarjeta</h2><div class="card" style="height:90px"><p>un texto demasiado largo para esta tarjeta tan pequeña</p></div></section>',
                       c='<section id="c"><h2>Estas quedan una encima de otra</h2><p style="position:absolute;top:400px;left:200px">primera frase</p><p style="position:absolute;top:404px;left:220px">segunda frase</p></section>')
        _, a, _ = self.medir(d, dibuja=True)
        self.assertEqual(sorted({x.split(":")[1] for x in a}), ["2", "3"], a)
        png = bytes.fromhex("89504e470d0a1a0a0000000d4948445200000001000000010802000000907753de0000000c4944415408d763f8cfc000000301010018dd8db00000000049454e44ae426082")
        d = self.armar(a='<section id="a" style="display:flex;flex-wrap:wrap"><h2 style="width:100%">Dos columnas de verdad van juntas</h2><p style="width:600px">izquierda</p><p style="width:600px">derecha</p></section>',
                       b='<section id="b"><h2>Esto queda tapado o recortado abajo</h2><div style="height:50px;overflow:hidden"><p>uno<br>dos<br>tres<br>cuatro</p></div></section>',
                       c='<section id="c"><h2>Una tarjeta chica con su lista</h2><ul class="card" style="height:60px"><li><p>un texto demasiado largo para esta tarjeta tan pequeña</p></li></ul><script>document.querySelector("h2").textContent="cambiado"</script></section>',
                       e='<section id="e"><h2>La imagen de aquí sí se ve</h2><img src="foto.png" width="900" height="600"><img src="../fuera.png"></section>')
        (d / "project/foto.png").write_bytes(png)
        r, a, m = self.medir(d, dibuja=True)
        self.assertEqual(sorted({x.split(":")[1] for x in a}), ["2", "3"], a)
        self.assertEqual(r["titulos"][2][1], "Una tarjeta chica con su lista")
        self.tiene("«../fuera.png» no está en la carpeta", m)
        antes = L.huella(d)
        (d / "project/foto.png").write_bytes(png + b"0")
        self.assertNotEqual(antes, L.huella(d))


if __name__ == "__main__":
    unittest.main()
