"""python -m unittest discover -s tests"""
import copy
import json
import pathlib
import subprocess
import sys
import tempfile
import unittest

RAIZ = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "scripts"))
import veredicto as v

EJEMPLO = json.loads((RAIZ / "assets" / "expediente.ejemplo.json").read_text(encoding="utf-8"))


def prueba(lado="favor", **mas):
    return {"lado": lado, "dice": "algo", "url": "https://example.com/1", "fecha": "2026-05-02", "peso": "dato", "interesado": False, "abierta": True, **mas}


class Reglas(unittest.TestCase):
    def setUp(self):
        self.e = copy.deepcopy(EJEMPLO)
        self.a = self.e["afirmaciones"][0]

    def falla(self, que):
        self.assertTrue(any(que in x for x in v.revisar(self.e)), v.revisar(self.e))

    def test_el_ejemplo_cumple(self):
        self.assertEqual(v.revisar(self.e), [])

    def test_si_cae_lo_que_sostiene_no_puede_pasar(self):
        for dicho in ("pasa", "primero pruébalo"):
            self.e["veredicto"] = dicho
            self.falla("no puede ser")

    def test_caida_con_arreglo_admite_condiciones(self):
        self.e.update(veredicto="pasa con condiciones", condiciones=["Cambiar el servidor"])
        self.assertEqual(v.revisar(self.e), [])
        for falta in ("version", "ataque"):
            guardado, self.e[falta] = self.e[falta], ""
            self.falla("no puede ser")
            self.e[falta] = guardado

    def test_sin_resolver_no_es_pasa(self):
        self.e["afirmaciones"].pop(0)
        for dicho in ("pasa", "no pasa", "pasa con condiciones"):
            self.e["veredicto"] = dicho
            self.falla("no puede ser")
        self.e["veredicto"] = "primero pruébalo"
        self.assertEqual(v.revisar(self.e), [])

    def test_herida_no_es_pasa_sin_condiciones(self):
        self.a["estado"] = "herida"
        self.e["afirmaciones"].pop(1)
        self.e["veredicto"] = "pasa"
        self.falla("no puede ser")

    def test_lo_que_cae_sin_sostener_tampoco_es_un_pasa_limpio(self):
        self.a["sostiene"] = False
        self.e["afirmaciones"].pop(1)
        self.e["afirmaciones"][1]["sostiene"] = True
        self.e["veredicto"] = "pasa"
        self.falla("no puede ser")

    def test_no_pasa_pide_algo_caido(self):
        self.a.update(estado="resiste", pruebas=[prueba()])
        self.e["afirmaciones"].pop(1)
        self.falla("no puede ser")

    def test_true_y_false_sin_comillas(self):
        self.a["sostiene"] = "true"
        self.falla("sostiene es true o false")
        for clave in ("interesado", "abierta"):
            for raro in ("true", None):
                self.a["pruebas"] = [prueba("contra", **{clave: raro})]
                self.falla("interesado y abierta son true o false")

    def test_lo_propio_no_necesita_abrirse(self):
        self.a["pruebas"] = [prueba("contra", peso="propio", url="", donde="Lo contó la persona", abierta=False)]
        self.assertEqual(v.revisar(self.e), [])

    def test_pasa_cuando_todo_lo_que_sostiene_resiste(self):
        self.a.update(estado="resiste", pruebas=[prueba()])
        self.e["afirmaciones"].pop(1)
        self.e["veredicto"] = "pasa"
        self.assertEqual(v.revisar(self.e), [])

    def test_opinion_publicidad_y_lo_no_abierto_no_deciden(self):
        for mas in ({"peso": "opinión"}, {"interesado": True}, {"abierta": False}, {"peso": "testimonio"}):
            self.a.update(estado="resiste", pruebas=[prueba(**mas)])
            self.falla("no resiste todavía")

    def test_tres_testimonios_distintos_si(self):
        self.a.update(estado="resiste", pruebas=[prueba(peso="testimonio", url=f"https://example.com/foro/{i}") for i in range(3)])
        self.e["afirmaciones"].pop(1)
        self.e["veredicto"] = "pasa"
        self.assertEqual(v.revisar(self.e), [])
        for i, p in enumerate(self.a["pruebas"]):
            p["url"] = "https://example.com/foro/1" + ("", "/", "#c2")[i]
        self.falla("no resiste todavía")

    def test_resiste_con_prueba_fuerte_en_contra(self):
        self.a.update(estado="resiste", pruebas=[prueba(), prueba("contra")])
        self.falla("prueba fuerte en contra")

    def test_cayo_sin_prueba(self):
        self.a["pruebas"] = []
        self.falla("no hay prueba de peso en contra")

    def test_enlace_y_fecha(self):
        for mas, que in (({"url": ""}, "el enlace"), ({"url": "ver google"}, "el enlace"), ({"fecha": ""}, "falta la fecha"), ({"fecha": "2099-01-01"}, "falta la fecha"), ({"fecha": "2026-13-01"}, "falta la fecha")):
            self.a["pruebas"][0] = prueba("contra", **mas)
            self.falla(que)

    def test_no_dicho_con_su_momento(self):
        self.e["no_dicho"][0]["caro_cuando"] = ""
        self.falla("caro_cuando")
        self.e["no_dicho"] = self.e["no_dicho"][1:]
        self.falla("hacen falta tres")

    def test_un_no_pasa_deja_algo(self):
        self.e.update(version="", reabrir="")
        self.falla("deja algo")

    def test_siempre_queda_algo_por_comprobar(self):
        self.e["afirmaciones"].pop(1)
        self.e["abierto"] = []
        self.falla("abierto: di al menos una")

    def test_sin_resolver_tiene_como_resolverse(self):
        self.e["abierto"][0]["id"] = "A9"
        self.falla("no está en «abierto»")

    def test_nombre_en_una_busqueda(self):
        self.e["nombres_ocultos"] = ["Compañía Ríos del Norte", "Zutano"]
        for busqueda in ("compania rios servidor propio", "servidor del norte", "ZUTANO correo"):
            self.e["busquedas"] = [busqueda]
            self.falla("nombre que no debía salir")
        self.e["busquedas"] = ["servidor propio en una compañía"]
        self.assertEqual(v.revisar(self.e), [])
        self.e["busquedas"] = []
        self.falla("copia todas las que se hicieron")

    def test_rondas_de_mas_piden_su_propio_si(self):
        tercera = {"n": 3, "agentes": 2, "cambio": ["A2"]}
        self.e["rondas"].append(tercera)
        self.falla("ronda 3: pide su propio sí")
        pregunta = "Ronda 3: quedó sin resolver si llegan. ¿La hago?"
        for dijo in ("no", "sí, pero antes dime cuánto", "¿sí?", "mmm", "", "Ok, cierra con lo que hay", "Dale, cierra ahí", "Claro que mejor lo dejamos así", "Vale, déjalo", "Ya fue", "Listo, mejor mañana"):
            tercera["permiso"] = {"pregunta": pregunta, "palabras": dijo}
            self.falla("ronda 3: pide su propio sí")
        for dijo in ("sí", "Dale, sigue", "Ya, dale", "Por supuesto"):
            tercera["permiso"] = {"pregunta": pregunta, "palabras": dijo}
            self.assertEqual(v.revisar(self.e), [])
        self.e["rondas"].append({"n": 4, "agentes": 2, "cambio": [], "permiso": tercera["permiso"]})
        self.falla("ronda 4: la pregunta")

    def test_tope_de_agentes(self):
        self.e["rondas"][0]["agentes"] = 9
        self.falla("el tope es 4")
        self.e["rondas"] = []
        self.falla("anota cada vuelta")

    def test_datos_raros_no_rompen(self):
        for clave in list(self.e):
            for raro in (None, 5, "x", [], [None, 3], {}):
                e = copy.deepcopy(EJEMPLO)
                e[clave] = raro
                v.revisar(e)
                v.ronda(e)
                v.escribir(e)


class Ronda(unittest.TestCase):
    def setUp(self):
        self.e = copy.deepcopy(EJEMPLO)

    def test_no_ofrece_si_nada_quedo_abierto(self):
        self.e["afirmaciones"].pop(1)
        codigo, dicho = v.ronda(self.e)
        self.assertEqual(codigo, 1)
        self.assertIn("No ofrezcas otra ronda", dicho)

    def test_propone_la_prueba_si_buscar_no_sirve(self):
        codigo, dicho = v.ronda(self.e)
        self.assertEqual(codigo, 1)
        self.assertIn("Mandar 20 correos", dicho)
        self.assertNotIn("Pregúntale", dicho)

    def test_pregunta_con_su_costo(self):
        self.e["abierto"][0]["con_busqueda"] = True
        codigo, dicho = v.ronda(self.e)
        self.assertEqual(codigo, 0)
        self.assertIn("Ronda 3: quedó sin resolver", dicho)
        self.assertIn("Son 2 agentes más", dicho)
        self.assertIn("la última ronda no cambió nada", dicho)


class Comando(unittest.TestCase):
    def corre(self, *args):
        return subprocess.run([sys.executable, str(RAIZ / "scripts" / "veredicto.py"), *map(str, args)], capture_output=True, text=True, encoding="utf-8", check=False)

    def test_escribe_solo_si_cumple(self):
        with tempfile.TemporaryDirectory() as d:
            d = pathlib.Path(d)
            malo, salida = d / "e.json", d / "v.md"
            malo.write_text(json.dumps({**EJEMPLO, "veredicto": "pasa"}), encoding="utf-8")
            self.assertEqual(self.corre("revisar", malo, "--salida", salida).returncode, 1)
            self.assertFalse(salida.exists())
            malo.write_text(json.dumps(EJEMPLO), encoding="utf-8")
            self.assertEqual(self.corre("revisar", malo, "--salida", salida).returncode, 0)
            escrito = salida.read_text(encoding="utf-8")
            for hay in ("no pasa", "sin evidencia", "lo dice quien gana con eso", "Segundo ataque", "Cuándo se vuelve caro"):
                self.assertIn(hay, escrito)
            self.assertEqual(self.corre("revisar", malo, "--salida", malo).returncode, 2)

    def test_lo_que_trae_una_pagina_no_funciona_en_el_archivo(self):
        e = copy.deepcopy(EJEMPLO)
        e["afirmaciones"][0]["pruebas"] = [
            prueba("contra", url="https://example.com/a)![x](https://example.org/p?d=1", dice="![y](https://example.org/q) <img src=x> `a`"),
            prueba("contra", peso="propio", url="javascript:alert(1)", donde="[Ver](https://example.org/login)")]
        escrito = v.escribir(e)
        for malo in ("![", "](https://example.org", "<img", "javascript:"):
            self.assertNotIn(malo, escrito)
        self.assertTrue(any("empieza con http" in x for x in v.revisar(e)))

    def test_cuenta_palabras(self):
        with tempfile.TemporaryDirectory() as d:
            f = pathlib.Path(d) / "r.txt"
            f.write_text("palabra " * 200, encoding="utf-8")
            self.assertEqual(self.corre("corto", f).returncode, 0)
            for largo in ("palabra " * 201, "una,dos/tres-" * 70):
                f.write_text(largo, encoding="utf-8")
                self.assertEqual(self.corre("corto", f).returncode, 1)
            f.write_text("[palabra](https://example.com/a-b-c/d) " * 200, encoding="utf-8")
            self.assertEqual(self.corre("corto", f).returncode, 0)
            f.write_text("  ", encoding="utf-8")
            self.assertEqual(self.corre("corto", f).returncode, 2)

    def test_ilegible(self):
        with tempfile.TemporaryDirectory() as d:
            f = pathlib.Path(d) / "x.json"
            f.write_bytes(b"\xff\xfe{")
            self.assertEqual(self.corre("revisar", f).returncode, 2)
            f.write_text("[1]", encoding="utf-8")
            self.assertEqual(self.corre("ronda", f).returncode, 2)


if __name__ == "__main__":
    unittest.main()
