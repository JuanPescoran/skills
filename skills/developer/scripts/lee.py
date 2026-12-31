"""Un repositorio de TypeScript, JavaScript o Python: sus archivos, sus piezas y sus funciones. Lo usan freno.py y listo.py."""
import io
import pathlib
import re
import subprocess
import tarfile

import lee_js
import lee_py

FUENTE = {".ts", ".tsx", ".js", ".mjs", ".cjs", ".jsx", ".py"}
AJENO = {"node_modules", ".git", "dist", "build", ".venv", "venv", "vendor", "__pycache__", "coverage", "test-results", ".skill"}
ES_PRUEBA = re.compile(r"(^|/)(tests?|pruebas|e2e|__tests__|evals)/|\.(test|spec)\.|(^|/)test_")
ES_HERRAMIENTA = re.compile(r"(^|/)(scripts|herramientas)/")
NO_SE_MIRA = re.compile(r"(^|/)(migrations|migraciones)/|\.config\.|\.d\.ts$|(^|/)\.[\w-]+\.\w+$")

MUY_PESADO, RENGLON_A_MANO = 1_000_000, 2_000


class Repo:
    """Los archivos de un repositorio, del disco o de un commit."""

    def __init__(self, textos):
        self.textos = textos
        self._piezas, self._funciones = {}, {}

    @classmethod
    def del_disco(cls, raiz):
        raiz = pathlib.Path(raiz).resolve()
        rutas = ((p.relative_to(raiz), p) for p in sorted(raiz.rglob("*")) if p.is_file())
        return cls({r.as_posix(): p.read_text(encoding="utf-8", errors="replace") for r, p in rutas
                    if not AJENO & set(r.parts) and p.stat().st_size < MUY_PESADO})

    @classmethod
    def del_commit(cls, raiz, commit):
        """Vacío si el commit no existe, como en un repositorio recién creado."""
        paquete = subprocess.run(["git", "-C", str(raiz), "archive", "--format=tar", commit], capture_output=True)
        if paquete.returncode:
            return cls({})
        with tarfile.open(fileobj=io.BytesIO(paquete.stdout)) as tar:
            archivos = [m for m in tar if m.isfile() and m.size < MUY_PESADO and not AJENO & set(pathlib.PurePosixPath(m.name).parts)]
            return cls({m.name: tar.extractfile(m).read().decode("utf-8", "replace") for m in archivos})

    def leer(self, ruta):
        return self.textos.get(ruta, "")

    def que(self, patron):
        return [r for r in self.textos if re.search(patron, r)]

    def todo(self, rutas):
        return "\n".join(self.leer(r) for r in rutas)

    def fuente(self, herramientas=False):
        return [r for r in self._codigo() if not ES_PRUEBA.search(r) and (herramientas or not ES_HERRAMIENTA.search(r))]

    def pruebas(self):
        return [r for r in self._codigo() if ES_PRUEBA.search(r)]

    def _codigo(self):
        return [r for r in self.textos if pathlib.PurePosixPath(r).suffix in FUENTE and not NO_SE_MIRA.search(r) and not es_generado(self.textos[r])]

    def piezas(self, ruta):
        if ruta not in self._piezas:
            leer = lee_py.piezas_py if ruta.endswith(".py") else lee_js.piezas_js
            self._piezas[ruta] = list(leer(self.leer(ruta)))
        return self._piezas[ruta]

    def funciones(self, ruta):
        if ruta not in self._funciones:
            piezas = self.piezas(ruta)
            self._funciones[ruta] = list(lee_py.funciones_py(ruta, self.leer(ruta), piezas) if ruta.endswith(".py") else lee_js.funciones_js(ruta, piezas))
        return self._funciones[ruta]


def es_generado(texto):
    """Lo que sale de un compilador trae renglones que nadie escribe a mano."""
    return any(len(renglon) > RENGLON_A_MANO for renglon in texto.split("\n"))
