import pathlib
import sys
import tempfile
import unittest

AQUI = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI.parent / "scripts"))
import listo  # noqa: E402

HUELLA = "3d3c42e5aac5ba805825da76410c181273ba90b1"
DECISIONES = """# Decisiones

## Metas

| Qué | Número | Por qué ese número | Cómo se mide |
|---|---|---|---|
| Rapidez: abrir la lista | 300 ms | Más se siente trabado | npm run measure |
| Cantidad: usuarios a la vez | 20 | Un aula | npm run measure |
| Disponibilidad: caída | 1 hora al mes | Es de una persona | se anota |
| Datos que se pueden perder | 24 horas | Respaldo diario | npm run backup |
| Costo | S/ 0 al mes | Corre en su equipo | se mira |

## Por qué así

| Decisión | Qué se descartó | De dónde sale |
|---|---|---|
| SQLite | Postgres, que pide un servidor aparte | https://sqlite.org/whentouse.html |

## Qué se protege

Los correos, de quien tenga el archivo de la base. Lo frena el permiso 0600.

## Cómo se vuelve atrás

`git revert` del cambio y `npm run restore` con el último respaldo. Probado.
"""
CI = f"""on: push
permissions:
  contents: read
jobs:
  a:
    steps:
      - uses: actions/checkout@{HUELLA}
      - run: npm run typecheck && npm test && npm audit
"""
COMPLETA = {
    "LICENSE": "MIT", "biome.json": "{}", "docs/DECISIONES.md": DECISIONES, ".github/workflows/ci.yml": CI,
    "README.md": "Usa PORT. El respaldo se hace con npm run backup.",
    "src/reglas/cupo.ts": "import type { Taller } from './tipos.ts';\nexport const entra = (n: number, t: Taller) => n < t.cupos;\n",
    "src/reglas/tipos.ts": "export interface Taller { cupos: number }\n",
    "src/servidor.ts": "import { createServer } from 'node:http';\nconst puerto = process.env.PORT;\nconst rutas = ['/salud'];\nconst requestId = 1;\ndb.exec('PRAGMA user_version = 1; CREATE TABLE t (a)');\nres.type('text/html');\n",
    "test/limites.test.ts": "// el núcleo no importa nada\n",
    "e2e/uso.spec.ts": "viewport: { width: 360 }; new AxeBuilder(); fc = 'fast-check'; axe();\n",
}


class Listo(unittest.TestCase):
    def pasar(self, cambios=None, nucleo="src/reglas"):
        with tempfile.TemporaryDirectory() as d:
            for ruta, texto in {**COMPLETA, **(cambios or {})}.items():
                if texto is not None:
                    p = pathlib.Path(d) / ruta
                    p.parent.mkdir(parents=True, exist_ok=True)
                    p.write_text(texto, encoding="utf-8")
            return listo.revisar(d, nucleo)[0]

    def claves(self, *a, **k):
        return {h[0] for h in self.pasar(*a, **k)}

    def test_una_aplicacion_completa_no_tiene_faltas(self):
        self.assertEqual(self.pasar(), [])

    def test_cada_ausencia_se_nombra(self):
        for ruta, clave in {"LICENSE": "licencia", "biome.json": "analizador", "docs/DECISIONES.md": "decisiones",
                            ".github/workflows/ci.yml": "ci", "test/limites.test.ts": "limites"}.items():
            self.assertEqual(self.claves({ruta: None}), {clave}, ruta)

    def test_una_accion_por_etiqueta_no_pasa(self):
        self.assertEqual(self.claves({".github/workflows/ci.yml": CI.replace(HUELLA, "v7")}), {"ci-huella"})

    def test_la_plantilla_sin_llenar_no_pasa(self):
        plantilla = (AQUI.parent / "assets" / "decisiones.md").read_text(encoding="utf-8")
        self.assertEqual(self.claves({"docs/DECISIONES.md": plantilla}), {"decisiones", "metas"})

    def test_una_meta_sin_numero_no_cuenta(self):
        sin = DECISIONES.replace("S/ 0 al mes", "poco")
        self.assertEqual([h[2] for h in self.pasar({"docs/DECISIONES.md": sin})], ["Ninguna meta con número habla de costo"])

    def test_una_regla_que_conoce_la_base_o_el_reloj_no_pasa(self):
        for linea in ("import { db } from '../db.ts';", "import { x } from 'node:crypto';", "const hoy = new Date();"):
            self.assertIn("nucleo", self.claves({"src/reglas/cupo.ts": linea}), linea)
        self.assertIn("nucleo", self.claves({"src/reglas/cupo.ts": None, "src/reglas/tipos.ts": None}))
        self.assertIn("nucleo", self.claves(nucleo=None))

    def test_en_python_tambien(self):
        self.assertNotIn("nucleo", self.claves({"reglas/a.py": "import math\nfrom .b import c\n"}, nucleo="reglas"))
        self.assertIn("nucleo", self.claves({"reglas/a.py": "import sqlite3\n"}, nucleo="reglas"))

    def test_un_descarte_con_motivo_vale_y_uno_vacio_no(self):
        base = {"src/servidor.ts": COMPLETA["src/servidor.ts"].replace("/salud", "/otra")}
        self.assertEqual(self.claves(base), {"salud"})
        self.assertEqual(self.claves({**base, "docs/DECISIONES.md": DECISIONES + "\n## No aplica\n\n- `salud`: es un comando\n"}), set())
        self.assertEqual(self.claves({**base, "docs/DECISIONES.md": DECISIONES + "\n## No aplica\n\n- `salud`:\n"}), {"salud"})

    def test_una_clave_de_verdad_no_se_descarta(self):
        clave = "gh" + "p_" + "a1B2" * 9
        self.assertIn("clave", self.claves({"src/x.ts": f"const t = '{clave}';", "docs/DECISIONES.md": DECISIONES + "\n## No aplica\n\n- `clave`: es vieja\n"}))

    def test_cuenta_los_caminos_de_cada_funcion(self):
        ramas = " ".join(f"if (a === {n}) b();" for n in range(16))
        self.assertEqual(list(listo.funciones_js(f"function f(a) {{ {ramas} }}")), [(1, 17)])
        texto = "const f = (a) => {\n  const s = `si ${a ? 'if' : `${a && 'x'}`} if for`; // if\n  return /if|for/.test(s);\n};"
        self.assertEqual(list(listo.funciones_js(texto)), [(1, 3)])
        anidada = "function f(a) { if (a) b(); g(() => { if (a && b) c(); }); }"
        self.assertEqual(sorted(listo.funciones_js(anidada)), [(1, 2), (1, 3)])
        self.assertEqual(list(listo.funciones_py("def f(a):\n    if a and a > 1:\n        return [x for x in a]\n")), [(1, 4)])

    def test_avisa_de_lo_escrito_dos_veces(self):
        repetida = "db.get('SELECT n FROM t WHERE a = ?');"
        dice = [h for h in self.pasar({"src/a.ts": repetida, "src/b.ts": repetida}) if h[0] == "repetido"]
        self.assertEqual((len(dice), dice[0][1]), (1, "MIRA"))


if __name__ == "__main__":
    unittest.main()
