"""Pruebas de la regla «desde cero y para este contexto». Se corren junto con las demás."""
import copy
import zipfile

import test_scripts
from test_scripts import EJEMPLO, Base, correr, rc

FRASE = "Cuando el pedido llega sin sistema, supón el portal de clientes y pregunta antes de tocar cualquier otra cosa."


class ContextoPropio(Base):
    def test_sin_conocimiento_propio_no_hay_skill(self):
        for valor in (None, [], [{"dato": "uno", "origen": "Ana"}], [{"dato": "a", "origen": ""}, {"dato": "b", "origen": "x"}]):
            with self.subTest(valor=valor):
                c = {**copy.deepcopy(EJEMPLO), "conocimiento_propio": valor}
                self.assertTrue(any("conocimiento_propio" in e for e in rc.revisar(c)[0]))

    def test_llega_a_la_skill(self):
        t = (self.skill() / "SKILL.md").read_text(encoding="utf-8")
        for k in EJEMPLO["conocimiento_propio"]:
            self.assertIn(k["dato"], t)

    def test_detecta_texto_copiado(self):
        s, otra = self.skill(), self.tmp / "ajenas" / "una"
        otra.mkdir(parents=True)
        (otra / "SKILL.md").write_text("Otra cosa distinta que no se parece en nada a la primera.", encoding="utf-8")
        self.assertEqual(correr("comparar.py", s, self.tmp / "ajenas")[0], 0)
        (otra / "SKILL.md").write_text("# Otra\n\n" + FRASE.upper(), encoding="utf-8")
        with (s / "SKILL.md").open("a", encoding="utf-8") as f:
            f.write("\n" + FRASE + "\n")
        cod, sal = correr("comparar.py", s, self.tmp / "ajenas")
        self.assertEqual(cod, 1)
        self.assertIn("Frases iguales: 1", sal)

    def test_subir_version_no_tapa_una_medicion_mala(self):
        s = self.skill()
        correr("puntuar_evals.py", test_scripts.Evals.filas(self, "r", 0, 1), "--guardar", s, "--modelo", "modelo-a")
        t = (s / "SKILL.md").read_text(encoding="utf-8")
        (s / "SKILL.md").write_text(t.replace('"0.1.0"', '"0.1.1"'), encoding="utf-8")
        cod, sal = correr("revisar_skill.py", s, "--publicar")
        self.assertEqual(cod, 1)
        self.assertIn("empeora", sal)

    def test_huella_no_depende_de_la_compresion(self):
        correr("empaquetar.py", self.skill(), "--salida", self.tmp / "x", "--borrador")
        uno, dos = self.tmp / "x" / "requerimiento-claro-0.1.0-borrador.skill", self.tmp / "dos.skill"
        for destino, extra in ((dos, ""), (self.tmp / "tres.skill", " ")):
            with zipfile.ZipFile(uno) as z, zipfile.ZipFile(destino, "w", zipfile.ZIP_STORED) as w:
                for n in z.namelist():
                    w.writestr(n, z.read(n) + (extra.encode() if n.endswith("SKILL.md") else b""))
        huella = lambda r: correr("empaquetar.py", r, "--huella")[1]
        self.assertEqual(huella(uno), huella(dos))
        self.assertNotEqual(huella(uno), huella(self.tmp / "tres.skill"))

    def test_comparar_sin_nada_no_aprueba(self):
        s = self.skill()
        (self.tmp / "vacia").mkdir()
        self.assertEqual(correr("comparar.py", s, self.tmp / "vacia")[0], 1)
