import pathlib
import subprocess
import sys
import tempfile
import unittest

MEDIR = pathlib.Path(__file__).resolve().parent.parent / "scripts" / "medir.py"


class Medir(unittest.TestCase):
    def correr(self, cuerpo, *mas):
        with tempfile.TemporaryDirectory() as d:
            carga = pathlib.Path(d) / "carga.py"
            carga.write_text("import sys\nn = int(sys.argv[1])\n" + cuerpo, encoding="utf-8")
            orden = f'"{pathlib.Path(sys.executable).as_posix()}" "{carga.as_posix()}" {{n}}'
            r = subprocess.run([sys.executable, str(MEDIR), "--orden", orden, "--tamanos", "1000,20000", "--vueltas", "1", *mas],
                               capture_output=True, text=True, encoding="utf-8")
            return r.returncode, r.stdout + r.stderr

    def test_lo_que_no_debe_crecer_y_crece_no_cumple(self):
        # Los números de la primera versión de Recado: recibir un aviso con la cola cada vez más llena.
        codigo, dice = self.correr('print("medida:", 0.002 if n == 1000 else 0.0147)', "--crece", "nada", "--tope", "0.3")
        self.assertEqual(codigo, 1, dice)
        self.assertIn("debía crecer «nada»", dice)

    def test_lo_parejo_cumple(self):
        self.assertEqual(self.correr('print("medida:", 0.0015)', "--crece", "nada", "--tope", "0.3")[0], 0)

    def test_crece_bien_pero_se_pasa_de_la_meta(self):
        # Vaciar una cola de mil en 63 segundos crece parejo: solo la meta lo atrapa.
        codigo, dice = self.correr('print("medida:", n * 0.063)', "--crece", "lineal", "--tope", "5")
        self.assertEqual(codigo, 1)
        self.assertIn("la meta es 5 s", dice)
        self.assertNotIn("debía crecer", dice)

    def test_cuatro_veces_mas_por_el_doble_no_es_lineal(self):
        self.assertEqual(self.correr('print("medida:", (n / 1000) ** 2 * 0.01)', "--crece", "lineal", "--tope", "99")[0], 1)

    def test_sin_medida_usa_el_reloj(self):
        self.assertEqual(self.correr("import time; time.sleep(0.05)", "--crece", "nada", "--tope", "5")[0], 0)

    def test_no_mide_si_la_orden_falla_o_no_usa_n(self):
        self.assertEqual(self.correr("sys.exit(3)", "--crece", "nada", "--tope", "1")[0], 2)
        r = subprocess.run([sys.executable, str(MEDIR), "--orden", "echo hola", "--tamanos", "1,10", "--crece", "nada", "--tope", "1"], capture_output=True)
        self.assertEqual(r.returncode, 2)

    def test_pide_tamanos_bien_separados(self):
        r = subprocess.run([sys.executable, str(MEDIR), "--orden", "x {n}", "--tamanos", "1000,2000", "--crece", "nada", "--tope", "1"], capture_output=True)
        self.assertEqual(r.returncode, 2)


if __name__ == "__main__":
    unittest.main()
