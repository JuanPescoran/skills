"""Pruebas del script de alcance. Uso: python -m unittest discover -s tests"""
import os
import pathlib
import subprocess
import sys
import tempfile
import unittest

RAIZ = pathlib.Path(__file__).resolve().parent.parent
GUION = RAIZ / "scripts" / "alcance.py"
PLAN = "# Plan: x\n\n## Archivos\n\n- `src/pago.py`: cobra\n- `tests/`: pruebas\n\n## No entra\n\n- `src/otro.py`: nada\n\n## Desvíos aprobados\n{desvios}\n"


class Alcance(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = pathlib.Path(self.tmp.name)
        self.repo = self.dir / "repo"
        (self.repo / "src").mkdir(parents=True)
        (self.repo / "tests").mkdir()
        for f in ("src/pago.py", "src/otro.py", "src/con espacio.py"):
            (self.repo / f).write_text("a = 1\n", encoding="utf-8")
        self.git("init", "-q", "-b", "main")
        self.git("add", "-A")
        self.git("commit", "-qm", "inicio")
        self.plan()

    def tearDown(self):
        self.tmp.cleanup()

    def git(self, *orden):
        subprocess.run(["git", "-C", str(self.repo), "-c", "user.name=x", "-c", "user.email=x@example.com", *orden], check=True, capture_output=True)

    def plan(self, desvios="", donde=None, texto=None):
        self.ruta_plan = (donde or self.dir) / "plan.md"
        self.ruta_plan.write_text(texto or PLAN.format(desvios=desvios), encoding="utf-8")

    def cambiar(self, f):
        (self.repo / f).write_text("a = 2\n", encoding="utf-8")

    def correr(self, *extra, repo=True):
        r = subprocess.run([sys.executable, "-B", str(GUION), "--plan", str(self.ruta_plan), *(["--repo", str(self.repo)] if repo else []), *map(str, extra)],
                           capture_output=True, text=True, encoding="utf-8", env={**os.environ, "PYTHONIOENCODING": "utf-8"})
        return r.returncode, r.stdout + r.stderr

    def test_lo_que_ya_estaba_cambiado_es_de_la_persona(self):
        self.cambiar("src/otro.py")
        self.cambiar("notas sueltas.txt")
        foto = self.dir / "antes.json"
        self.assertEqual(subprocess.run([sys.executable, "-B", str(GUION), "--repo", str(self.repo), "--foto", str(foto)], capture_output=True).returncode, 0)
        self.cambiar("src/pago.py")
        codigo, salida = self.correr("--antes", foto)
        self.assertEqual(codigo, 0, salida)
        self.assertIn("no van en este PR", salida)
        self.assertIn("notas sueltas.txt", salida)

    def test_avisa_si_se_toco_un_archivo_con_cambios_de_la_persona(self):
        self.cambiar("src/otro.py")
        foto = self.dir / "antes.json"
        subprocess.run([sys.executable, "-B", str(GUION), "--repo", str(self.repo), "--foto", str(foto)], capture_output=True, check=True)
        (self.repo / "src/otro.py").write_text("a = 3\n", encoding="utf-8")
        codigo, salida = self.correr("--antes", foto)
        self.assertEqual(codigo, 1)
        self.assertIn("No los reviertas", salida)

    def test_avisa_si_se_perdieron_cambios_de_la_persona(self):
        self.cambiar("src/otro.py")
        foto = self.dir / "antes.json"
        subprocess.run([sys.executable, "-B", str(GUION), "--repo", str(self.repo), "--foto", str(foto)], capture_output=True, check=True)
        self.git("checkout", "--", "src/otro.py")
        codigo, salida = self.correr("--antes", foto)
        self.assertEqual(codigo, 1)
        self.assertIn("ya no están", salida)

    def test_la_foto_no_se_guarda_en_el_repositorio(self):
        r = subprocess.run([sys.executable, "-B", str(GUION), "--repo", str(self.repo), "--foto", str(self.repo / "antes.json")], capture_output=True)
        self.assertEqual(r.returncode, 2)
        self.assertFalse((self.repo / "antes.json").exists())

    def test_antes_tambien_acepta_la_salida_de_git(self):
        antes, estado = self.dir / "antes.txt", self.dir / "estado.txt"
        antes.write_text("?? recorte.txt\n", encoding="utf-8")
        estado.write_text(" M src/pago.py\n?? recorte.txt\n", encoding="utf-8")
        self.assertEqual(self.correr("--estado", estado, "--antes", antes, repo=False)[0], 0)

    def test_pasa_si_todo_esta_en_el_plan(self):
        self.cambiar("src/pago.py")
        self.cambiar("tests/test_nuevo.py")
        self.assertEqual(self.correr()[0], 0)

    def test_frena_un_archivo_que_nadie_acordo(self):
        self.cambiar("src/pago.py")
        self.cambiar("src/otro.py")
        codigo, salida = self.correr()
        self.assertEqual(codigo, 1)
        self.assertIn("src/otro.py", salida)

    def test_un_desvio_aprobado_cuenta(self):
        self.cambiar("src/otro.py")
        self.plan("- `src/otro.py`: lo aprobó Marta")
        self.assertEqual(self.correr()[0], 0)

    def test_nombrarlo_en_no_entra_no_lo_autoriza(self):
        self.cambiar("src/otro.py")
        self.assertEqual(self.correr()[0], 1)

    def test_borrar_y_renombrar_tambien_son_cambios(self):
        self.git("mv", "src/otro.py", "src/nuevo.py")
        salida = self.correr()[1]
        self.assertIn("src/otro.py", salida)
        self.assertIn("src/nuevo.py", salida)

    def test_nombres_con_espacio(self):
        self.cambiar("src/con espacio.py")
        self.assertIn("- src/con espacio.py", self.correr()[1])

    def test_el_plan_no_puede_estar_en_el_repositorio(self):
        self.plan(donde=self.repo)
        codigo, salida = self.correr()
        self.assertEqual(codigo, 1)
        self.assertIn("dentro de un repositorio", salida)

    def test_un_plan_que_cubre_todo_no_sirve(self):
        self.cambiar("src/otro.py")
        self.plan(texto="## Archivos\n\n- `**`: todo\n")
        codigo, salida = self.correr()
        self.assertEqual(codigo, 1)
        self.assertIn("cubre todo", salida)

    def test_la_entrega_explica_cada_archivo(self):
        self.cambiar("src/pago.py")
        entrega = self.dir / "entrega.md"
        entrega.write_text("Listo.", encoding="utf-8")
        self.assertEqual(self.correr("--entrega", entrega)[0], 1)
        entrega.write_text("| `src/pago.py` | cobra | lo pidió |", encoding="utf-8")
        self.assertEqual(self.correr("--entrega", entrega)[0], 0)

    def test_con_la_salida_de_git_de_otra_maquina(self):
        estado = self.dir / "estado.txt"
        estado.write_text(" M src/pago.py\n?? src/raro.py\n", encoding="utf-8")
        codigo, salida = self.correr("--estado", estado, repo=False)
        self.assertEqual(codigo, 1)
        self.assertIn("src/raro.py", salida)
        self.assertNotIn("- src/pago.py", salida)

    def test_cuenta_los_commits_si_se_da_la_rama_base(self):
        self.git("checkout", "-qb", "trabajo")
        self.cambiar("src/otro.py")
        self.git("commit", "-qam", "de más")
        self.assertEqual(self.correr()[0], 0)
        self.assertEqual(self.correr("--base", "main")[0], 1)

    def test_errores_claros(self):
        self.plan(texto="sin rutas")
        self.assertEqual(self.correr()[0], 2)
        self.plan()
        self.assertEqual(self.correr(repo=False)[0], 2)
        self.assertEqual(self.correr("--estado", self.dir / "no-existe", repo=False)[0], 2)


if __name__ == "__main__":
    unittest.main()
