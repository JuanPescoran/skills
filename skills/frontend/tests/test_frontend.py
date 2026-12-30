"""Pruebas de mirar.py, pelicula.py, taller.py y diseno.py. Corre: python -m unittest discover -s tests
Piden Playwright con Chromium y Pillow. Las que abren el navegador tardan unos segundos cada una."""
import contextlib
import io
import json
import re
import sys
import tempfile
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "scripts"))
import diseno  # noqa: E402
import mirar  # noqa: E402
import pelicula  # noqa: E402
import taller  # noqa: E402
from navegador import Fallo, abrir, chromium, contexto, servir  # noqa: E402

IDEA = {**json.loads((RAIZ / "assets" / "idea.ejemplo.json").read_text(encoding="utf-8")), "eligio": {"quien": "Renata", "palabras": "la de la linterna"}}
EJEMPLOS = {"escena": "rincon.fotos.json", "objeto": "sueltos.fotos.json"}
DECISION = json.loads((RAIZ / "assets" / "decision.ejemplo.json").read_text(encoding="utf-8"))
BUENA = """<!DOCTYPE html><html lang="es"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>Faro</title>
<style>body{margin:0;background:linear-gradient(160deg,#101426,#4a2f5e);color:#fff;font:18px/1.5 Georgia,serif}main{padding:24px}button{font:inherit;padding:14px 22px;border:0;border-radius:14px;background:#ffd27a;color:#201028}
.o{height:300px;border-radius:24px;background:radial-gradient(circle at 30% 20%,#ffd27a,#7a3b8f 60%,#241433)}</style></head>
<body><main><button id="luz" onclick="document.querySelector('.o').style.background='#ffd27a'">Prender la luz</button><h1>Faro</h1><div class="o"></div><p id="uno">Primero</p><p id="dos">Después</p></main></body></html>"""


def correr(modulo, *args):
    """Corre un script como desde la terminal y devuelve su salida y lo que dijo."""
    antes, dicho = sys.argv, io.StringIO()
    sys.argv = ["x", *map(str, args)]
    try:
        with contextlib.redirect_stdout(dicho):
            sale = modulo.main()
    finally:
        sys.argv = antes
    return sale, dicho.getvalue()


class Carpeta(unittest.TestCase):
    def setUp(self):
        carpeta = tempfile.TemporaryDirectory()
        self.addCleanup(carpeta.cleanup)
        self.t = Path(carpeta.name)
        self.d = self.t / "diseno"

    def json(self, nombre, dato):
        r = self.t / nombre
        r.write_text(json.dumps(dato, ensure_ascii=False), encoding="utf-8")
        return r

    def html(self, texto, nombre="index.html"):
        r = self.t / nombre
        r.parent.mkdir(parents=True, exist_ok=True)
        r.write_text(texto, encoding="utf-8")
        return r

    def empezar(self, **cambios):
        return correr(diseno, "nuevo", self.d, "--entrada", self.json("i.json", {**IDEA, **cambios}))

    def decidir(self, **cambios):
        """Decide y, si espera el sí, lo da. Con si=False se queda esperando."""
        si = cambios.pop("si", True)
        sale, dice = correr(diseno, "decidir", self.d, "--entrada", self.json("d.json", {**DECISION, **cambios}))
        if si and "propuesta" in dice:
            self.aprobar(dice.split()[0])
        return sale, dice

    def aprobar(self, cual, *mas, quien="Renata", palabras="dale, así"):
        return correr(diseno, "aprobar", self.d, cual, "--quien", quien, "--palabras", palabras, *mas)


class Documento(Carpeta):
    def falla(self, dice, f, *a, **k):
        with self.assertRaises(Fallo) as x:
            f(*a, **k)
        self.assertIn(dice, str(x.exception))

    def test_idea_y_documento(self):
        self.empezar()
        md = (self.d / "DISENO.md").read_text(encoding="utf-8")
        self.assertIn(IDEA["pidio"], md)
        self.assertRegex(md, r"Lo pidió Renata, el \d{4}-\d\d-\d\d")
        self.assertIn("**La linterna** (elegida)", md)
        self.assertIn("Contar ovejas", md)

    def test_la_idea_no_se_pisa(self):
        self.empezar()
        self.falla("ya tiene su idea original", self.empezar)

    def test_lo_propio_pide_tres_direcciones(self):
        self.falla("tres direcciones", self.empezar, direcciones=IDEA["direcciones"][:2])
        self.empezar(modo="cliente", direcciones=[], elegida="")

    def test_idea_larga_y_partes_repetidas(self):
        self.falla("no cabe en 25", self.empezar, idea="una " * 26)
        self.falla("tres partes", self.empezar, se_nota_en=["portada", "Portada", "final"])

    def test_un_si_lleva_sus_palabras(self):
        self.falla("palabras exactas", self.empezar, eligio={"quien": "Renata", "palabras": ""})
        self.empezar(eligio={"quien": "Claude"})
        self.assertIn("falta el sí de Renata", (self.d / "DISENO.md").read_text(encoding="utf-8"))

    def test_sin_debate_no_hay_decision(self):
        self.empezar()
        self.falla("dos opciones", self.decidir, opciones=DECISION["opciones"][:1])
        self.falla("algo en contra", self.decidir, opciones=[{"nombre": "Botón de luz arriba", "favor": "x"}, DECISION["opciones"][1]])
        self.falla("al menos una prueba", self.decidir, pruebas=[])
        self.falla("lleva dice", self.decidir, pruebas=[{"tipo": "texto"}])

    def test_lo_que_toca_la_idea_espera_el_si(self):
        self.empezar()
        self.assertIn("propuesta", self.decidir(si=False)[1])
        for ia in ("Claude", "Claude Code", "la IA", "el asistente"):
            self.falla("no tuyo", self.aprobar, "D1", quien=ia)
        self.assertIn("vigente", self.aprobar("D1")[1])
        self.assertIn("vigente", self.decidir(si=False, toca="estilo")[1])
        self.falla("no va aquí", self.decidir, aprobo={"quien": "Renata", "palabras": "ya"})

    def test_no_se_cambia_la_idea_llamandola_estilo(self):
        self.empezar()
        self.decidir()
        self.assertIn("propuesta", self.decidir(si=False, toca="estilo", reemplaza=["D1"])[1])

    def test_las_palabras_del_ejemplo_no_valen(self):
        self.falla("es lo que dice el ejemplo", self.empezar, eligio={"quien": "Renata", "palabras": "la primera, pero que no asuste"})

    def test_el_si_a_la_idea_puede_llegar_despues(self):
        self.empezar(eligio={"quien": "Claude"})
        self.aprobar("idea", palabras="sí, esa")
        self.assertIn("Aprobada por Renata: «sí, esa»", (self.d / "DISENO.md").read_text(encoding="utf-8"))
        self.assertEqual(diseno.tocado(diseno.cargar(self.d)), [])

    def test_una_correccion_se_puede_reemplazar(self):
        self.empezar()
        correr(diseno, "corregir", self.d, "--quien", "Renata", "--palabras", "muy frío", "--regla", "Los negros llevan algo de rojo")
        self.assertIn("propuesta", self.decidir(si=False, toca="estilo", reemplaza=["R1"])[1])
        self.aprobar("D1")
        self.assertEqual(diseno.cargar(self.d)["correcciones"][0]["estado"], "reemplazada por D1")

    def test_pruebas_que_nunca_fallarian(self):
        self.empezar()
        self.falla("celular» o «computadora", self.decidir, pruebas=[{"tipo": "existe", "sel": "#x", "en": "movil"}])
        self.falla("a ojo", self.decidir, pruebas=[{"tipo": "ojo", "mira": "que se vea bien"}])

    def test_reemplazar_marca_y_no_borra(self):
        self.empezar()
        self.decidir()
        self.decidir(elegida="Dejarlo como está", reemplaza=["D1"])
        d = diseno.cargar(self.d)
        self.assertEqual([x["estado"] for x in d["decisiones"]], ["reemplazada por D2", "vigente"])
        self.falla("no está vigente", self.decidir, reemplaza=["D1"])
        self.falla("no existe", self.decidir, reemplaza=["D9"])
        self.assertIn("### D1.", (self.d / "DISENO.md").read_text(encoding="utf-8"))

    def test_una_propuesta_no_reemplaza_hasta_el_si(self):
        self.empezar()
        self.decidir()
        self.decidir(si=False, reemplaza=["D1"])
        self.assertEqual(diseno.cargar(self.d)["decisiones"][0]["estado"], "vigente")
        self.aprobar("D2", "--no", palabras="no, déjalo")
        self.assertEqual([x["estado"] for x in diseno.cargar(self.d)["decisiones"]], ["vigente", "descartada"])

    def test_avisa_si_se_edita_a_mano(self):
        self.empezar()
        self.decidir()
        r = self.d / "diseno.json"
        r.write_text(r.read_text(encoding="utf-8").replace("a oscuras y tu dedo", "a oscuras y tu mano"), encoding="utf-8")
        self.assertIn("la idea original se editó a mano", correr(diseno, "ver", self.d)[1])
        self.falla("se editó a mano", self.decidir)

    def test_avisa_si_se_borra_o_se_cambia_un_si(self):
        self.empezar()
        self.decidir()
        r = self.d / "diseno.json"
        limpio = r.read_text(encoding="utf-8")
        r.write_text(limpio.replace("dale, así", "me encanta"), encoding="utf-8")
        self.assertIn("se cambió a mano", correr(diseno, "ver", self.d)[1])
        r.write_text(json.dumps({**json.loads(limpio), "decisiones": []}), encoding="utf-8")
        self.assertIn("se cambió a mano", correr(diseno, "ver", self.d)[1])

    def test_repositorio_de_codigo(self):
        (self.t / ".git").mkdir()
        self.assertIn("repositorio de código", self.empezar()[1])

    def test_corregir_y_sigue(self):
        self.empezar()
        correr(diseno, "corregir", self.d, "--quien", "Renata", "--palabras", "muy frío", "--regla", "Los negros llevan algo de rojo")
        correr(diseno, "sigue", self.d, "--que", "Modo mañana", "--para", "quien oye al despertar", "--toca", "idea")
        correr(diseno, "sigue", self.d, "--hecho", "S1")
        md = (self.d / "DISENO.md").read_text(encoding="utf-8")
        self.assertIn("muy frío", md)
        self.assertIn("Hecho el", md)

    def test_entradas_rotas(self):
        self.falla("no encuentro", correr, diseno, "nuevo", self.d, "--entrada", self.t / "nada.json")
        self.falla("JSON válido", correr, diseno, "nuevo", self.d, "--entrada", self.html("{", "x.json"))
        self.falla("no hay diseno.json", correr, diseno, "ver", self.t)


class Navegador(Carpeta):
    def test_comprueba_todo_lo_decidido(self):
        self.empezar()
        self.decidir(pruebas=[{"tipo": "primera_pantalla", "sel": "#luz"}, {"tipo": "texto", "dice": "prender la LUZ"}, {"tipo": "orden", "antes": "#uno", "despues": "#dos"},
                              {"tipo": "sin_texto", "dice": "quedan 12"}, {"tipo": "color", "es": "#ffd27a"}, {"tipo": "sin_color", "es": "#00ff00"}, {"tipo": "letra", "es": "Georgia"},
                              {"tipo": "no_existe", "sel": ".carrusel"}, {"tipo": "existe", "sel": ".o"}, {"tipo": "ojo", "mira": "se ve de noche"}])
        p = self.html(BUENA)
        sale, dice = correr(diseno, "comprobar", self.d, "--pagina", p)
        self.assertEqual(sale, 0, dice)
        self.assertIn("se ve de noche", dice)
        self.html(BUENA.replace("Prender la luz", "Encender").replace("<h1>Faro</h1>", "<h1>Faro</h1><p class='carrusel'>Quedan 12</p>").replace("#ffd27a", "#00ff00").replace("Georgia", "Lora"))
        sale, dice = correr(diseno, "comprobar", self.d, "--pagina", p)
        self.assertEqual(sale, 1)
        for x in ("ya no dice", "volvió a aparecer .carrusel", "dice «quedan 12»", "ya no usa #ffd27a", "usa #00ff00", "ya no usa la letra Georgia"):
            self.assertIn(x, dice)
        self.assertIn("con problema", (self.d / "DISENO.md").read_text(encoding="utf-8"))

    def test_lo_escondido_no_cuenta(self):
        self.empezar()
        self.decidir(pruebas=[{"tipo": "texto", "dice": "Modo noche"}, {"tipo": "existe", "sel": "#lejos"}])
        p = self.html(BUENA.replace("</main>", '<i style="display:none" aria-label="Modo noche"></i><button id="lejos" style="position:absolute;left:-9999px">x</button></main>'))
        dice = correr(diseno, "comprobar", self.d, "--pagina", p)[1]
        self.assertIn("ya no dice", dice)
        self.assertIn("no está #lejos", dice)

    def test_prueba_de_archivo(self):
        self.empezar()
        self.decidir(pruebas=[{"tipo": "archivo", "ruta": "Tema.kt", "dice": "lightColorScheme"}])
        p = self.html(BUENA)
        self.assertIn("no está el archivo", correr(diseno, "comprobar", self.d, "--pagina", p)[1])
        self.html("val c = lightColorScheme()", "Tema.kt")
        self.assertEqual(correr(diseno, "comprobar", self.d, "--pagina", p)[0], 0)

    def mirar(self, texto, *args):
        return correr(mirar, self.html(texto), "--salida", self.t / "cap", *args)

    def test_pagina_buena(self):
        sale, dice = self.mirar(BUENA)
        self.assertEqual(sale, 0, dice)
        for x in ("celular-inicio", "celular-pasos", "computadora-pasos", "celular-tocado", "celular-sin-movimiento"):
            self.assertTrue((self.t / "cap" / f"{x}.png").is_file(), x)

    def test_encuentra_lo_roto(self):
        mala = BUENA.replace("</main>", """<p style="width:900px">Este texto se sale de los lados</p><div style="width:90px;overflow:hidden;white-space:nowrap">este no cabe en su caja</div>
<p style="color:#5b3f6e">casi no se lee</p><div style="position:relative;height:60px"><b style="position:absolute">Uno encima</b><b style="position:absolute;top:4px">del otro va</b></div>
<button style="width:14px;height:14px;padding:0"></button><i style="display:block;width:60px;height:60px;background:red;animation:g 1s infinite linear"></i><style>@keyframes g{to{transform:translateX(200px)}}</style></main>""")
        sale, dice = self.mirar(mala)
        self.assertEqual(sale, 1)
        for x in ("la pantalla mide 360", "texto cortado", "contraste", "textos encimados", "no se acierta", "aria-label", "menos movimiento"):
            self.assertIn(x, dice)

    def test_trampas_que_antes_pasaban(self):
        casos = {
            "botón bajo una capa": ('</body>', '<div style="position:fixed;inset:0"></div></body>', "no se puede tocar"),
            "capa opaca que deja pasar el dedo": ('</body>', '<div style="position:fixed;inset:90px 0 0;background:#223;pointer-events:none"></div></body>', "no se ve en ningún punto"),
            "color moderno ilegible": ('id="uno"', 'id="uno" style="color:oklch(45% .1 310)"', "contraste"),
            "todo dentro de aria-hidden": ('<main>', '<main aria-hidden="true">', "dentro de aria-hidden"),
            "botón que no hace nada": ('</main>', '<button id="nada">Enviar</button></main>', "no se vio ningún cambio"),
            "pide algo fuera": ('</head>', '<script src="http://localhost:9/x.js"></script></head>', "sin internet le falta"),
            "hoja con ruta absoluta": ('</head>', '<link rel="stylesheet" href="/estilo.css"></head>', "con doble clic no funciona"),
        }
        self.html("body{letter-spacing:0}", "estilo.css")
        for nombre, (a, b, dice) in casos.items():
            with self.subTest(nombre):
                self.assertIn(a, BUENA)
                self.assertIn(dice, self.mirar(BUENA.replace(a, b))[1])

    def test_pantallas_chicas(self):
        casos = {
            "se ensancha": ('</main>', '<div style="position:absolute;left:0;top:0;width:520px;height:4px;background:#fff"></div></main>', "se ensanchó"),
            "se encima solo en pantalla baja": ('</main>', '</main><div style="position:relative;height:100vh"><p style="position:absolute;top:0;margin:0;height:300px">Arriba<br><br><br><br><br><br><br><br><br><br><br><br>Consigna larga</p><p style="position:absolute;bottom:286px;margin:0">Botón de abajo</p></div>', "celular bajo: textos encimados"),
            "el teclado tapa el campo": ('</main>', '</main><div style="position:fixed;top:520px;left:0;padding:8px"><input aria-label="Tu frase" style="font:inherit;height:44px"></div>', "con el teclado abierto no se ve el campo «Tu frase»"),
        }
        for nombre, (a, b, dice) in casos.items():
            with self.subTest(nombre):
                sale, dicho = self.mirar(BUENA.replace(a, b))
                self.assertIn(dice, dicho)

    def test_lo_que_no_asoma_no_encima(self):
        lista = '<div style="height:120px;overflow-y:auto;background:#101426">' + "".join(f'<p style="margin:0">Renglón número {n}</p>' for n in range(9)) + '</div><p style="margin:0">Barra de abajo</p><div style="background:#101426"><input aria-label="Tu frase" style="font:inherit;height:44px"></div></main>'
        self.assertNotIn("encimados", self.mirar(BUENA.replace("</main>", lista))[1])

    def test_paginas_correctas_no_salen_marcadas(self):
        extra = """<a href="#uno" style="position:absolute;left:-9999px">Saltar al contenido</a><p style="width:120px;overflow:hidden;white-space:nowrap;text-overflow:ellipsis">Un texto largo que termina en puntos</p>
<div style="position:relative">Se lee bien<img alt="" src="data:image/gif;base64,R0lGODlhAQABAAAAACwAAAAAAQABAAA=" style="position:absolute;inset:0;width:100%;height:100%;opacity:0"></div><input type="range" aria-label="Volumen"></main>"""
        sale, dice = self.mirar(BUENA.replace("</main>", extra))
        self.assertEqual(sale, 0, dice)

    def test_no_entrega_archivos_ocultos(self):
        (self.t / ".env").write_text("throw Error('leyó el .env')", encoding="utf-8")
        self.assertNotIn("leyó el .env", self.mirar(BUENA.replace("</body>", '<script src=".env"></script></body>'), "--rapido")[1])

    def test_huecos_grandes(self):
        lisa = BUENA.replace("background:linear-gradient(160deg,#101426,#4a2f5e)", "background:#101426").replace(".o{height:300px;", ".o{height:300px;width:300px;")
        self.assertRegex(self.mirar(lisa, "--rapido")[1], r"computadora: en la pantalla 1 hay un hueco de color parejo")
        self.assertNotIn("hueco", self.mirar(BUENA, "--rapido")[1])

    def test_texto_a_medio_tapar_por_la_barra_no_es_mal_contraste(self):
        barra = "<nav style='position:fixed;inset:auto 0 0;height:73px;background:linear-gradient(#fff,#fff)'></nav>"
        filas = "".join(f"<p style='margin:0;line-height:2.1'>Renglón {n}</p>" for n in range(40))
        self.assertNotIn("contraste", self.mirar(BUENA.replace("</main>", filas + "<div style='height:90px'></div></main>" + barra), "--rapido")[1])

    def test_con_servida_lee_pero_no_envia(self):
        import http.server
        import threading
        llego = []

        class Otro(http.server.BaseHTTPRequestHandler):
            def responde(self):
                llego.append((self.command, self.path.split('?')[0]))
                self.send_response(200)
                self.end_headers()
            do_GET = do_POST = responde

            def log_message(self, *a):
                pass
        s = http.server.HTTPServer(("localhost", 0), Otro)
        threading.Thread(target=s.serve_forever, daemon=True).start()
        self.addCleanup(s.server_close)
        self.addCleanup(s.shutdown)
        u = f"http://localhost:{s.server_address[1]}"
        self.mirar(BUENA.replace("</main>", f'<img alt="" src="{u}/x.png"><form method="post" action="{u}/enviar"><button>Enviar</button></form><form action="{u}/buscar"><button>Buscar</button></form></main>'), "--servida")
        self.assertEqual(set(llego), {("GET", "/x.png")})

    def test_letra_gigante_en_lo_propio(self):
        self.empezar()
        p = self.html(BUENA.replace("<h1>", '<h1 style="font-size:90px">'))
        self.assertIn("letra gigante", correr(mirar, p, "--salida", self.t / "cap", "--rapido", "--diseno", self.d)[1])

    def test_marca_que_no_se_ve_en_los_estilos(self):
        m = self.json("m.json", {"colores": ["#101426", "#4a2f5e", "#ffffff", "#ffd27a", "#7a3b8f", "#241433", "#201028"], "letras": ["Nunito"]})
        raro = BUENA.replace("</style>", "h1::before{content:'';display:block;height:9px;background:#00ffff}h1{border-left:4px solid #ff00aa}</style>").replace("Georgia,serif", "Nunito,cursive")
        raro = raro.replace("<h1>", '<canvas width="200" height="90"></canvas><script>const c=document.querySelector("canvas").getContext("2d");c.fillStyle="#f00000";c.fillRect(0,0,200,90)</script><h1>')
        dice = self.mirar(raro, "--rapido", "--marca", m)[1]
        for x in ("#00ffff", "#ff00aa", "el lienzo pinta con tonos", "no la carga"):
            self.assertIn(x, dice)

    def test_marca_y_documento(self):
        self.empezar(modo="cliente", direcciones=[], elegida="")
        p = self.html(BUENA)
        dice = correr(mirar, p, "--salida", self.t / "cap", "--rapido", "--diseno", self.d)[1]
        self.assertIn("no hay marca.json", dice)
        (self.d / "marca.json").write_text(json.dumps({"colores": ["#101426", "#4a2f5e", "#ffffff"], "letras": ["Georgia"], "propuestas": ["#ffd27a"]}), encoding="utf-8")
        dice = correr(mirar, p, "--salida", self.t / "cap", "--rapido", "--diseno", self.d)[1]
        self.assertRegex(dice, r"colores no son del cliente: .*#7a3b8f")
        self.assertRegex(dice, r"que propones tú.*#ffd27a")
        self.assertNotIn("#4a2f5e", dice)

    def test_doble_clic(self):
        self.html("console.log(1)", "a.js")
        con_modulo = BUENA.replace("</body>", '<script type="module" src="a.js"></script></body>')
        self.assertIn("con doble clic no funciona", self.mirar(con_modulo)[1])
        self.assertNotIn("doble clic", self.mirar(con_modulo, "--servida")[1])

    def test_comparar(self):
        self.html(BUENA, "a/index.html")
        self.html(BUENA.replace("Faro", "Otro"), "b/index.html")
        sale, _ = correr(mirar, "--comparar", self.t / "a", self.t / "b", "--salida", self.t / "cap")
        self.assertEqual(sale, 0)
        self.assertTrue((self.t / "cap" / "direcciones.png").is_file())

    def test_no_encuentra_la_pagina(self):
        with self.assertRaises(Fallo):
            correr(mirar, self.t / "nada.html", "--salida", self.t / "cap")


class Pelicula(Carpeta):
    PIEZA = """<!DOCTYPE html><html lang="es"><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>Pieza</title><style>body{margin:0;height:%s;background:#dde;font:20px/1.4 sans-serif}#bola{position:absolute;left:20px;top:%s;width:90px;height:90px;border-radius:50%%;background:radial-gradient(circle at 30%% 30%%,#fc6,#a40);transition:top .4s}p{position:absolute;left:20px;top:300px;margin:0}</style><p>Texto que se lee</p><div id="bola" data-mueve></div>%s</html>"""

    def filmar(self, html, *mas):
        return correr(pelicula, self.html(html, "p/index.html"), "--salida", self.t / "peli", *mas)

    def test_lo_que_se_detiene_encima_de_un_texto(self):
        cae = "<script>setTimeout(()=>bola.style.top='270px',600)</script>"
        sale, dice = self.filmar(self.PIEZA % ("90vh", "20px", cae))
        self.assertEqual(sale, 1)
        self.assertIn("ya quieto, tapa «Texto que se lee»", dice)
        for x in ("pelicula-celular.png", "pelicula-computadora.png", "cerca-1.png"):
            self.assertTrue((self.t / "peli" / x).is_file())

    def test_debajo_de_una_barra_no_tapa(self):
        barra = '<nav style="position:fixed;inset:0 0 auto;background:#fff;height:120px;z-index:5"><b style="display:block;padding:40px">Menú de arriba</b></nav>'
        self.assertEqual(self.filmar(self.PIEZA % ("90vh", "20px", barra))[0], 0)

    def test_una_luz_pegada_a_la_pantalla(self):
        lienzo = """<canvas width="300" height="300" style="position:fixed;inset:0;width:100%;height:100%;z-index:-1"></canvas><script>const c=document.querySelector('canvas').getContext('2d'),f=k=>{const g=c.createRadialGradient(150,90+k,10,150,90+k,160);g.addColorStop(0,'#fff');g.addColorStop(1,'#234');c.fillStyle=g;c.fillRect(0,0,300,300)};f(0);MUEVE</script>"""
        pagina = self.PIEZA % ("400vh", "20px", lienzo)
        self.assertIn("Está pegada a la pantalla", self.filmar(pagina.replace("MUEVE", ""))[1])
        self.assertNotIn("pegada", self.filmar(pagina.replace("MUEVE", "addEventListener('scroll',()=>f((scrollY*.3)%200))"), "--cambie", "la luz viaja")[1])

    def test_lleva_la_cuenta_de_las_vueltas(self):
        uno = self.PIEZA % ("90vh", "20px", "")
        self.assertIn("Primera mirada", self.filmar(uno)[1])
        self.assertIn("Primera mirada", self.filmar(uno, "--cambie", "nada")[1])  # la página es la misma
        sale, dice = self.filmar(uno.replace("#fc6", "#fd7"))
        self.assertEqual(sale, 1)
        self.assertIn("no dijiste qué corregiste", dice)
        self.assertIn("Vuelta 1", self.filmar(uno.replace("#fc6", "#fd7"), "--cambie", "más clara")[1])
        self.assertIn("Vuelta 2", self.filmar(uno.replace("#fc6", "#fe8"), "--cambie", "otro poco")[1])

    def test_pide_bien_las_cosas(self):
        p = self.html(self.PIEZA % ("90vh", "20px", ""), "p/index.html")
        with self.assertRaisesRegex(Fallo, "no encuentro #nada"):
            correr(pelicula, p, "--salida", self.t / "peli", "--pieza", "#nada")
        with self.assertRaisesRegex(Fallo, "fuera de la carpeta"):
            correr(pelicula, p, "--salida", self.t / "p" / "peli")


class Adornos(Carpeta):
    ESCENA = '<canvas width="50" height="50" style="position:fixed;inset:0;width:100%;height:100%;z-index:-1"></canvas>'

    def mirar(self, cuerpo, *mas):
        return correr(mirar, self.html(BUENA.replace("</main>", cuerpo + "</main>")), "--salida", self.t / "cap", "--rapido", *mas)[1]

    def test_dorado_metalico(self):
        oro = '<a id="oro" href="#uno" style="display:inline-block;padding:16px;color:#201028;background:linear-gradient(#fff0b8,#d4a017 50%,#8a6410)">Ver</a>'
        self.assertRegex(self.mirar(oro), r"dorado metálico en .*a#oro")
        self.assertNotIn("dorado", self.mirar('<a href="#uno" style="display:inline-block;padding:16px;color:#201028;background:#ffd27a">Ver</a>'))

    def test_texto_en_caja_sobre_la_escena(self):
        caja = '<div id="caja" style="background:#1b1030;padding:30px;border-radius:12px">Un párrafo metido en una tarjeta encima de todo</div>'
        self.assertIn("texto en una caja encima de la escena, div#caja", self.mirar(self.ESCENA + caja))
        self.assertNotIn("caja encima", self.mirar(caja))  # sin escena detrás, una tarjeta es una tarjeta


class Taller(Carpeta):
    def fotos(self):
        c = self.t / "fotos"
        c.mkdir()
        (c / "vaso.webp").write_bytes(b"webp")
        (c / "vaso.ficha.json").write_text(json.dumps({"apoyo": .4, "fotos": {"color": "vaso.webp"}}), encoding="utf-8")
        return c

    def test_mete_las_fotos_al_lado_o_adentro(self):
        p = self.html("<script>const FOTOS = /*FOTOS*/window.FOTOS || {}/*FIN FOTOS*/;</script>")
        c = self.fotos()
        taller.mete(p, c)
        t = p.read_text(encoding="utf-8")
        self.assertIn('<script src="fotos.js"></script>\n<script>const FOTOS', t)
        self.assertIn("data:image/webp;base64,d2VicA==", (self.t / "fotos.js").read_text(encoding="utf-8"))
        taller.mete(p, c)
        self.assertEqual(p.read_text(encoding="utf-8"), t)  # dos veces da lo mismo
        taller.mete(p, c, junta=True)
        t = p.read_text(encoding="utf-8")
        self.assertIn("d2VicA==", t)
        self.assertNotIn("fotos.js", t)

    def test_dice_que_falta(self):
        p = self.html("<script></script>")
        with self.assertRaisesRegex(taller.Fallo, "no hay fotos calculadas"):
            taller.mete(p, self.t)
        with self.assertRaisesRegex(taller.Fallo, "no tiene la marca"):
            taller.mete(p, self.fotos())


class Mecanismos(Carpeta):
    def carpeta(self, nombre):
        """El motor en su carpeta, con las fotos del ejemplo si las necesita."""
        p = self.html((RAIZ / "assets" / "mecanismos" / f"{nombre}.html").read_text(encoding="utf-8"), f"{nombre}/index.html")
        if nombre in EJEMPLOS:
            taller.mete(p, RAIZ / "assets" / "escenas" / EJEMPLOS[nombre])
        return p

    def test_abren_y_cumplen(self):
        """Todos los que abren solos pasan la misma vara que se le pide a una página. Los que calculan mucho van sin la medida de fluidez, que aquí no dice nada."""
        for nombre in ("cine", "piezas", "tela", "pared", "fluido", "escena", "objeto"):
            with self.subTest(nombre):
                mas = [] if nombre in ("cine", "piezas") else ["--rapido"]
                sale, dice = correr(mirar, self.carpeta(nombre), "--salida", self.t / f"cap-{nombre}", *mas)
                self.assertEqual(sale, 0, dice)

    def test_el_objeto_no_tapa_ni_se_pierde(self):
        sale, dice = correr(pelicula, self.carpeta("objeto"), "--salida", self.t / "peli")
        self.assertEqual(sale, 0, dice)

    def test_un_objeto_cambia_de_estado(self):
        """Dos cuadros, uno rojo y uno verde: al cambiar data-cuadro pasa de uno al otro, sin nada que ruede."""
        from PIL import Image
        c = self.t / "fotos"
        c.mkdir()
        dos = Image.new("RGBA", (128, 64), (220, 20, 20, 255))
        dos.paste((20, 200, 20, 255), (64, 0, 128, 64))
        dos.save(c / "luz.webp", lossless=True)
        Image.new("RGB", (128, 64), (128, 0, 128)).save(c / "luz-relieve.webp", lossless=True)
        (c / "luz.ficha.json").write_text(json.dumps({"cuadros": 2, "columnas": 2, "filas": 1, "w": 64, "h": 64, "apoyo": .5, "fotos": {"color": "luz.webp", "relieve": "luz-relieve.webp"}}), encoding="utf-8")
        h = (RAIZ / "assets" / "mecanismos" / "objeto.html").read_text(encoding="utf-8")
        h = re.sub(r'<canvas id="objetos".*?</footer>', '<canvas id="objetos"></canvas><main style="padding:90px"><div data-cosa="luz" id="luz" style="position:static;width:180px;height:180px"></div></main>', h, flags=re.S)
        h = re.sub(r"\nobjetos\(document.*?\n", "\nobjetos(document.getElementById('objetos'), null, {});\n", h)
        p = self.html(h)
        taller.mete(p, c)

        def hacer(pg):
            from io import BytesIO
            punto = lambda: Image.open(BytesIO(pg.screenshot())).convert("RGB").getpixel((360, 360))
            pg.wait_for_timeout(900)
            antes = punto()
            pg.evaluate("luz.dataset.cuadro=1")
            pg.wait_for_timeout(2500)
            return antes, punto()
        antes, despues = self.en_pagina(p, hacer)
        self.assertGreater(antes[0], antes[1] + 60)
        self.assertGreater(despues[1], despues[0] + 60)

    def test_sin_fotos_no_se_rompe(self):
        for nombre in EJEMPLOS:
            with self.subTest(nombre):
                p = self.html((RAIZ / "assets" / "mecanismos" / f"{nombre}.html").read_text(encoding="utf-8").replace('<script src="fotos.js"></script>', ""), f"{nombre}/index.html")
                malos = []
                self.en_pagina(p, lambda pg: (pg.on("pageerror", lambda e: malos.append(str(e))), pg.reload(), pg.wait_for_timeout(500)))
                self.assertEqual(malos, [])

    def en_pagina(self, html, hacer):
        with servir(html) as url, chromium() as b:
            ctx = contexto(b, "celular")
            return hacer(abrir(ctx, url))

    def test_lo_que_va_sobre_el_lienzo_se_toca(self):
        t = (RAIZ / "assets" / "mecanismos" / "pared.html").read_text(encoding="utf-8")
        p = self.html(t.replace("</main>", '<a id="mio" href="#reservar" style="display:block;padding:20px">Reservar</a></main><footer>pie</footer>'))

        def hacer(pg):
            pg.tap("#mio")
            return pg.evaluate("[location.hash, document.elementFromPoint(...(r=>[r.x+5,r.y+5])(document.querySelector('footer').getBoundingClientRect()))?.tagName]")
        self.assertEqual(self.en_pagina(p, hacer), ["#reservar", "FOOTER"])

    def test_piezas_abren_con_teclado_despues_de_arrastrar(self):
        def hacer(pg):
            pg.wait_for_timeout(2500)
            e = pg.query_selector("a[data-pieza]")
            c = e.bounding_box()
            x, y = c["x"] + c["width"] / 2, c["y"] + c["height"] / 2
            pg.mouse.move(x, y)
            pg.mouse.down()
            pg.mouse.move(x + 40, y - 90, steps=6)
            pg.mouse.up()
            arrastrada = pg.evaluate("location.hash")
            pg.wait_for_timeout(200)
            e.focus()
            pg.keyboard.press("Enter")
            return arrastrada, pg.evaluate("location.hash")
        self.assertEqual(self.en_pagina(RAIZ / "assets" / "mecanismos" / "piezas.html", hacer), ("", "#uno"))

    def test_todos_traen_la_misma_base(self):
        bases = {re.search(r"function lienzo.*?\n}\n", (RAIZ / "assets" / "mecanismos" / f"{n}.html").read_text(encoding="utf-8"), re.S)[0] for n in ("cine", "mundo", "escena", "objeto", "tela", "fluido", "pared")}
        self.assertEqual(len(bases), 1)


if __name__ == "__main__":
    unittest.main()
