import pathlib
import subprocess
import sys
import tempfile
import unittest

CARPETA = pathlib.Path(__file__).resolve().parent.parent / "scripts"
sys.path.insert(0, str(CARPETA))
import sustento  # noqa: E402

PAGINA = "<p>Pin references to <code>actions</code> to a commit&nbsp;SHA in your workflow files.</p><script>nunca visto aquí adentro</script>"


class Fila(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.repo = pathlib.Path(d.name)
        (self.repo / "ci.yml").write_text("x")

    def ver(self, fila, respuesta=(PAGINA, None)):
        return sustento.revisar(fila, self.repo, lambda url: respuesta)

    def test_archivo_enlace_y_frase_ciertos(self):
        self.assertEqual(self.ver("| Huella | `ci.yml` | [G](https://a.b/c) | «Pin references to actions to a commit SHA» |"), ([], []))

    def test_la_pagina_abre_pero_no_dice_eso(self):
        # Lo que pasó en Recado: el enlace existía y no hablaba de permisos.
        faltas, _ = self.ver("| Permisos | `ci.yml` | [G](https://a.b/c) | «set the default permission to read only» |")
        self.assertIn("ninguna de sus páginas dice", faltas[0])

    def test_un_enlace_sin_frase_es_una_falta(self):
        self.assertIn("falta la frase", self.ver("| Permisos | `ci.yml` | [G](https://a.b/c) | |")[0][0])

    def test_un_archivo_que_no_existe(self):
        self.assertIn("no existe el archivo", self.ver("| X | `src/otro.ts` | [G](https://a.b/c) | «Pin references to actions to» |")[0][0])

    def test_enlace_roto_es_falta_y_pagina_cerrada_es_pendiente(self):
        fila = "| X | `ci.yml` | [G](https://a.b/c) | «Pin references to actions to» |"
        self.assertEqual(len(self.ver(fila, (None, "no existe (404)"))[0]), 1)
        faltas, pendientes = self.ver(fila, (None, "respondió 403"))
        self.assertEqual((faltas, len(pendientes)), ([], 1))

    def test_lo_propio_va_sin_enlace_y_dicho(self):
        self.assertEqual(self.ver("| Tope de 1 MB | `ci.yml` | Decisión propia | |"), ([], []))
        self.assertIn("no tiene enlace", self.ver("| Tope de 1 MB | `ci.yml` | | |")[0][0])

    def test_solo_la_segunda_columna_lleva_archivos(self):
        self.assertEqual(self.ver("| Solo escucha en `127.0.0.1` | `ci.yml` | Decisión propia | |"), ([], []))

    def test_lo_que_esta_en_un_script_no_cuenta(self):
        self.assertEqual(len(self.ver("| X | `ci.yml` | [G](https://a.b/c) | «nunca visto aquí adentro» |")[0]), 1)

    def test_no_visita_direcciones_internas(self):
        for url in ("https://127.0.0.1/x", "https://169.254.169.254/latest", "http://example.com/", "https://localhost/"):
            self.assertIsNotNone(sustento.leer(url)[1], url)

    def test_encabezados_y_codigo_no_son_filas(self):
        texto = "| Qué | Archivo |\n|---|---|\n| a | b |\n```\n| c | d |\n```\n"
        self.assertEqual([n for n, _ in sustento.filas(texto)], [3])

    def test_sin_red_y_documento_vacio(self):
        doc = self.repo / "s.md"
        doc.write_text("| Q | A | G | F |\n|---|---|---|---|\n| X | `ci.yml` | [G](https://a.b/c) | «una frase de cinco palabras» |\n", encoding="utf-8")
        orden = [sys.executable, str(CARPETA / "sustento.py"), str(doc), "--repo", str(self.repo), "--sin-red"]
        self.assertEqual(subprocess.run(orden, capture_output=True).returncode, 0)
        doc.write_text("nada", encoding="utf-8")
        self.assertEqual(subprocess.run(orden, capture_output=True).returncode, 2)


if __name__ == "__main__":
    unittest.main()
