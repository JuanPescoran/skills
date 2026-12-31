import pathlib
import subprocess
import sys
import tempfile
import unittest

AQUI = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI.parent / "scripts"))
import faltas  # noqa: E402
import freno  # noqa: E402
import lee  # noqa: E402
import lee_js  # noqa: E402
import lee_py  # noqa: E402


def funciones(codigo):
    return {f.nombre: f for f in lee_js.funciones_js("a.ts", list(lee_js.piezas_js(codigo)))}


def tipos(**archivos):
    """Qué faltas salen con esos archivos. El guion bajo doble es una barra: src__a_ts es src/a.ts."""
    textos = {n.replace("__", "/")[:-3] + "." + n[-2:]: t for n, t in archivos.items()}
    return {f.tipo for f in faltas.faltas(lee.Repo(textos))}


class LeeTypeScript(unittest.TestCase):
    def test_cuenta_los_caminos_y_no_los_de_un_texto(self):
        ramas = " ".join(f"if (a === {n}) b();" for n in range(16))
        self.assertEqual(funciones(f"function f(a) {{ {ramas} }}")["f"].caminos, 17)
        texto = "const f = (a) => {\n  const s = `si ${a ? 'if' : `${a && 'x'}`} if for`; // if\n  return /if|for/.test(s);\n};"
        self.assertEqual(funciones(texto)["f"].caminos, 3)

    def test_lo_de_una_funcion_de_adentro_no_se_suma_a_la_de_afuera(self):
        f = funciones("export function f(a) {\n if (a) b();\n const g = () => {\n  if (a && b) c();\n };\n g();\n}")
        self.assertEqual((f["f"].caminos, f["g"].caminos), (2, 3))
        self.assertTrue(f["f"].publica and not f["g"].publica)

    def test_encuentra_el_nombre_en_cada_forma_de_escribirla(self):
        codigo = """
export const a = async (x: string): Promise<{ n: number }> => ({ n: 1 });
export const b: Manejador = (x) => x;
const c = <T extends object>(x: T): T => x;
class K { static async d(x: number): Promise<void> { await x; } #e() { return 1; } }
type F = (x: string) => void;
interface I { g(x: string): void }
export async function h<T>(x: T): Promise<T | { mal: true }> { return x; }
"""
        f = funciones(codigo)
        self.assertEqual({n for n in f if n}, {"a", "b", "c", "d", "#e", "h"})
        self.assertEqual({n for n, x in f.items() if x.publica}, {"a", "b", "h"})

    def test_un_else_if_no_es_otro_nivel(self):
        self.assertEqual(funciones("function f(a) { if (a) { x(); } else if (b) { y(); } else { z(); } }")["f"].hondo, 1)
        self.assertEqual(funciones("function f(a) { for (const x of a) { if (x) { try { y(); } catch { z(); } } } }")["f"].hondo, 3)


class LeePython(unittest.TestCase):
    def test_caminos_y_niveles(self):
        codigo = "def f(a):\n    if a and a > 1:\n        return [x for x in a]\n    elif a:\n        for x in a:\n            pass\n"
        f = next(lee_py.funciones_py("a.py", codigo, list(lee_py.piezas_py(codigo))))
        self.assertEqual((f.caminos, f.hondo, f.recibe), (6, 2, "a"))

    def test_un_archivo_que_no_se_puede_leer_no_tumba_la_revision(self):
        self.assertEqual(faltas.faltas(lee.Repo({"a.py": "def f(:\n", "b.ts": "const a = `sin cerrar ${"})), [])


class Faltas(unittest.TestCase):
    def test_un_caso_que_se_decide_en_dos_archivos(self):
        uno = "export const texto = (c: Pago) => c === 'efectivo' ? 'Efectivo' : c === 'tarjeta' ? 'Tarjeta' : 'Otro';"
        otro = "switch (pago) { case 'efectivo': a(); break; case 'tarjeta': b(); }"
        self.assertIn("casos", tipos(src__textos_ts=uno, src__caja_ts=otro))
        self.assertNotIn("casos", tipos(src__pagos_ts=uno + otro, src__caja_ts="PAGOS[pago].cobrar(cuenta);"))
        self.assertNotIn("casos", tipos(src__a_ts="if (typeof x === 'string') a();", src__b_ts="if (typeof y === 'string' || typeof y === 'number') b();"))

    def test_una_consulta_tambien_decide(self):
        self.assertIn("casos", tipos(src__datos__a_ts="db.get(\"SELECT n FROM t WHERE e IN ('libre', 'ocupado')\");", src__b_ts="if (e === 'libre' || e === 'ocupado') b();"))

    def test_una_familia_de_casos_que_se_nombra_en_tres_archivos(self):
        partes = {"src__tipos_ts": "export type Estado = 'libre' | 'ocupado';", "src__base_ts": "db.exec(\"CREATE TABLE m (e TEXT CHECK (e IN ('libre','ocupado')))\");",
                  "src__pantalla_ts": "const TEXTO = { libre: 'Libre', ocupado: 'Ocupada' };"}
        self.assertIn("regados", tipos(**partes))
        self.assertNotIn("regados", tipos(**{**partes, "src__pantalla_ts": "const TEXTO = ESTADOS.map((e) => e.texto);"}))

    def test_lo_escrito_dos_veces(self):
        consulta = "db.get('SELECT n FROM t WHERE a = ?');"
        self.assertIn("repetido", tipos(src__a_ts=consulta, src__b_ts=consulta))
        self.assertIn("repetido", tipos(src__a_ts="abrir(4321);", src__b_ts="cerrar(4321);"))
        self.assertNotIn("repetido", tipos(src__a_ts="const ESPERA_MS = 5000;", src__b_ts="const TOPE_MS = 5000;"))
        self.assertNotIn("repetido", tipos(src__a_ts="import { x } from './una/ruta/larga.ts';", src__b_ts="import { x } from './una/ruta/larga.ts';"))

    def test_dos_funciones_iguales_con_otros_nombres(self):
        molde = "function {0}({1}) {{ const {2} = leer({1}); if (!{2}) throw new Error('no'); for (const z of {2}.lista) {{ z.cuenta += 1; guardar(z); }} return {2}; }}"
        self.assertIn("copia", tipos(src__a_ts=molde.format("abrir", "a", "b"), src__b_ts=molde.format("cerrar", "x", "y")))

    def test_una_regla_que_conoce_la_base_o_el_reloj(self):
        for linea in ("import { db } from '../db.ts';", "import { readFile } from 'node:fs';", "const hoy = new Date();"):
            self.assertIn("nucleo", tipos(src__reglas__cupo_ts=linea), linea)
        self.assertNotIn("nucleo", tipos(src__reglas__cupo_ts="import type { T } from './tipos.ts';\nconst d = new Date(ahora);"))
        self.assertIn("nucleo", tipos(reglas__a_py="import sqlite3\n"))
        self.assertIn("nucleo", tipos(**{f"src__{n}_ts": f"export default {i};" for i, n in enumerate("abcdef")}))

    def test_la_consulta_junto_a_la_pantalla(self):
        self.assertIn("consulta", tipos(src__a_ts="const f = db.all('SELECT a FROM t'); return `<ul>${f}</ul>`;"))
        self.assertNotIn("consulta", tipos(src__datos__a_ts="db.all('SELECT a FROM t');", src__pantalla_ts="return `<ul>${f}</ul>`;"))

    def test_callar_al_compilador(self):
        self.assertIn("calla", tipos(src__a_ts="const x = JSON.parse(t) as Pedido;"))
        self.assertNotIn("calla", tipos(src__a_ts="const x = JSON.parse(t) as unknown; const C = ['a'] as const;"))

    def test_un_dato_con_reglas_que_viaja_como_texto(self):
        partes = {f"src__{n}_ts": f"function {n}(correo: string) {{ return correo; }} {n}('a');" for n in "abc"}
        self.assertIn("valor", tipos(**partes))
        self.assertNotIn("valor", tipos(**{n: t.replace("correo: string", "correo: Correo") for n, t in partes.items()}))

    def test_lo_que_nadie_usa(self):
        self.assertIn("suelta", tipos(src__a_ts="export function sobra() { return 1; }"))
        self.assertNotIn("suelta", tipos(src__a_ts="export function sirve() { return 1; }", src__b_ts="import { sirve } from './a.ts'; sirve();"))


class ContraLoQueHabia(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.repo = pathlib.Path(self.dir.name)
        self.git("init", "-q")
        self.git("config", "user.name", "a")
        self.git("config", "user.email", "a@example.com")
        self.escribe("src/a.ts", "export const texto = (c) => c === 'efectivo' ? 'Efectivo' : c === 'cheque' ? 'Cheque' : '';")
        self.escribe("src/b.ts", "import { texto } from './a.ts';\nif (c === 'efectivo') a(texto(c)); if (c === 'cheque') b();")
        self.git("add", "-A")
        self.git("commit", "-qm", "antes")

    def tearDown(self):
        self.dir.cleanup()

    def git(self, *a):
        return subprocess.run(["git", "-C", str(self.repo), *a], capture_output=True, text=True)

    def escribe(self, ruta, texto):
        p = self.repo / ruta
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(texto, encoding="utf-8")

    def corre(self, *a):
        r = subprocess.run([sys.executable, str(AQUI.parent / "scripts/freno.py"), str(self.repo), *a], capture_output=True, text=True, encoding="utf-8")
        return r.returncode, r.stdout + r.stderr

    def test_lo_que_ya_estaba_no_se_cobra(self):
        self.assertEqual(self.corre()[0], 0)
        self.assertEqual(self.corre("--todo")[0], 1)

    def test_sumar_un_caso_en_los_mismos_dos_lados_si_frena(self):
        self.escribe("src/a.ts", "export const texto = (c) => c === 'efectivo' ? 'Efectivo' : c === 'cheque' ? 'Cheque' : c === 'tarjeta' ? 'Tarjeta' : '';")
        self.escribe("src/b.ts", "import { texto } from './a.ts';\nif (c === 'efectivo') a(texto(c)); if (c === 'cheque') b(); if (c === 'tarjeta') d();")
        codigo, dice = self.corre()
        self.assertEqual(codigo, 1)
        self.assertIn("casos:a.ts+b.ts", dice)

    def test_se_puede_dejar_con_su_motivo_y_sale_en_la_entrega(self):
        self.test_sumar_un_caso_en_los_mismos_dos_lados_si_frena()
        self.assertEqual(self.corre("--deja", "casos:a.ts+b.ts", "--porque", "no")[0], 1)
        codigo, dice = self.corre("--deja", "casos:a.ts+b.ts", "--porque", "la pantalla va en otro repositorio")
        self.assertEqual(codigo, 0)
        self.assertIn("DEJADO [casos:a.ts+b.ts] la pantalla va en otro repositorio", dice)
        self.assertEqual(self.git("status", "--porcelain").stdout.count("freno"), 0)

    def test_avisa_si_cambia_lo_que_recibe_algo_que_otros_usan(self):
        self.escribe("src/a.ts", "export const texto = (c, idioma) => c === 'efectivo' ? 'Efectivo' : c === 'cheque' ? 'Cheque' : idioma;")
        codigo, dice = self.corre()
        self.assertEqual(codigo, 0)
        self.assertIn("MIRA [contrato] src/a.ts texto: recibía ( c ) y ahora ( c , idioma )", dice)

    def test_instalado_no_deja_hacer_el_commit(self):
        self.assertIn("Listo", self.corre("--instalar")[1])
        self.assertIn("no lo toqué", self.corre("--instalar")[1])
        self.escribe("src/c.ts", "export function sobra() { return 1; }")
        self.git("add", "-A")
        self.assertNotEqual(self.git("commit", "-qm", "mal").returncode, 0)
        self.escribe("src/c.ts", "function sirve() { return 1; }\nsirve();")
        self.git("add", "-A")
        self.assertEqual(self.git("commit", "-qm", "bien").returncode, 0)

    def test_dice_que_hay_antes_de_escribir_otra(self):
        self.assertIn("src/a.ts:1 texto ( c )", self.corre("--hay", "textos")[1])
        self.assertIn("Nada parecido", self.corre("--hay", "facturas")[1])


class SuPropioCodigo(unittest.TestCase):
    def test_los_programas_nuevos_pasan_su_propio_freno(self):
        textos = {f"src/{n}": (AQUI.parent / "scripts" / n).read_text(encoding="utf-8") for n in ("freno.py", "faltas.py", "casos.py", "lee.py", "lee_js.py", "lee_py.py", "formas.py", "listo.py")}
        halladas = [f for f in faltas.faltas(lee.Repo(textos)) if f.tipo in ("enredo", "larga", "grande", "copia", "suelta")]
        self.assertEqual([f.texto for f in halladas], [])


if __name__ == "__main__":
    unittest.main()
