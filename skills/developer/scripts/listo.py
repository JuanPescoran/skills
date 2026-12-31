"""Dice qué le falta a una aplicación nueva para darla por terminada.

  python listo.py <repo> --nucleo src/reglas

FALTA se corrige. MIRA lo decides tú. Lo que de verdad no toca en esta aplicación se descarta en
docs/DECISIONES.md, bajo «## No aplica», con su motivo:  - `salud`: es un comando, no queda corriendo

Solo lee archivos. Encuentra lo que falta, no si lo que hay es bueno: eso lo mira otro agente.
"""
import argparse
import ast
import collections
import pathlib
import re
import sys

FUENTE = {".ts", ".tsx", ".js", ".mjs", ".jsx", ".py"}
AJENO = {"node_modules", ".git", "dist", "build", ".venv", "venv", "vendor", "__pycache__", "coverage", "test-results"}
ES_PRUEBA = re.compile(r"(^|/)(tests?|pruebas|e2e|__tests__)/|\.(test|spec)\.|(^|/)test_")
ES_HERRAMIENTA = re.compile(r"(^|/)(scripts|herramientas)/|\.config\.")
COMPLEJIDAD, COMPLEJIDAD_MAXIMA, LINEAS = 10, 15, 300
METAS = {"rapidez": r"rapid|tard|segund|\bms\b", "cantidad": r"cantidad|a la vez|registros|usuarios|inscrit|pedidos",
         "disponibilidad": r"disponib|ca[ií]d|vuelve", "datos que se pueden perder": r"perd|respald", "costo": r"cost|S/|USD|gratis"}
SECCIONES = ("Metas", "Por qué así", "Qué se protege", "Cómo se vuelve atrás")
PASOS_DEL_CI = {"pruebas": r"\btest|pytest", "tipos o analizador": r"typecheck|tsc|mypy|pyright|lint|ruff|biome|eslint",
                "claves o dependencias": r"audit|gitleaks|trivy|semgrep|osv|codeql"}
CLAVES = re.compile(r"AKIA[0-9A-Z]{16}|gh[pousr]_\w{30,}|sk-[\w-]{30,}|-----BEGIN [A-Z ]*PRIVATE KEY")
IMPUROS = re.compile(r"\bDate\.now\(|\bnew Date\(\)|\bMath\.random\(|\bprocess\.|\bfetch\(|\bconsole\.|datetime\.now\(|\btime\.time\(|\bos\.|\bopen\(")
PUROS_PY = {"__future__", "abc", "collections", "dataclasses", "datetime", "decimal", "enum", "fractions", "functools",
            "itertools", "math", "re", "statistics", "string", "typing"}


class Repo:
    def __init__(self, raiz):
        self.raiz = pathlib.Path(raiz).resolve()
        self.archivos = {}
        for p in sorted(self.raiz.rglob("*")):
            ruta = p.relative_to(self.raiz)
            if p.is_file() and not AJENO & set(ruta.parts) and p.stat().st_size < 1_000_000:
                self.archivos[ruta.as_posix()] = p

    def leer(self, ruta):
        return self.archivos[ruta].read_text(encoding="utf-8", errors="replace") if ruta in self.archivos else ""

    def que(self, patron):
        return [r for r in self.archivos if re.search(patron, r)]

    def fuente(self):
        return [r for r in self.archivos if pathlib.Path(r).suffix in FUENTE and not ES_PRUEBA.search(r) and not ES_HERRAMIENTA.search(r)]

    def pruebas(self):
        return [r for r in self.archivos if pathlib.Path(r).suffix in FUENTE and ES_PRUEBA.search(r)]

    def todo(self, rutas):
        return "\n".join(self.leer(r) for r in rutas)


def seccion(texto, titulo):
    m = re.search(rf"^##+ {re.escape(titulo)}.*?\n(.*?)(?=^##? |\Z)", texto, re.M | re.S | re.I)
    return m[1].strip() if m else ""


# --- lo que va en el repositorio ---------------------------------------------

def del_repositorio(repo):
    if not repo.que(r"^LICEN[CS]E"):
        yield "licencia", "FALTA", "Sin licencia nadie puede usarla. MIT, si la persona no dijo otra"
    configs = repo.que(r"(^|/)(biome\.jsonc?|eslint\.config\.\w+|\.eslintrc.*|\.prettierrc.*|ruff\.toml|\.golangci\.ya?ml)$")
    if not configs and "[tool.ruff" not in repo.leer("pyproject.toml"):
        yield "analizador", "FALTA", "Sin formateador ni analizador configurados"
    for ruta in repo.archivos:
        if CLAVES.search(repo.leer(ruta)):
            yield "clave", "FALTA", f"Parece una clave de verdad: {ruta}"


def del_ci(repo):
    flujos = repo.que(r"^\.github/workflows/.*\.ya?ml$|^\.gitlab-ci\.yml$")
    if not flujos:
        yield "ci", "FALTA", "No hay CI. Lo que va a un repositorio sale con el suyo; parte de assets/ci-*.yml"
        return
    texto = repo.todo(flujos)
    for paso, patron in PASOS_DEL_CI.items():
        if not re.search(patron, texto):
            yield "ci", "FALTA", f"El CI no corre {paso}"
    for accion in re.findall(r"uses:\s*([^\s#]+)", texto):
        if not accion.startswith("./") and not re.search(r"@(sha256:)?[0-9a-f]{40,64}$", accion):
            yield "ci-huella", "FALTA", f"{accion} no está fijada por su huella"
    if "permissions:" not in texto and ".github" in flujos[0]:
        yield "ci-permisos", "FALTA", "El CI no declara permisos: queda con los que vengan por defecto"


def de_las_decisiones(repo):
    texto = repo.leer("docs/DECISIONES.md")
    if not texto:
        yield "decisiones", "FALTA", "No está docs/DECISIONES.md: parte de assets/decisiones.md"
        return
    for titulo in SECCIONES:
        if len(seccion(texto, titulo)) < 40:
            yield "decisiones", "FALTA", f"«{titulo}» está vacía o no existe"
    if re.search(r"<[a-záéíóúñ¿][^<>\n]{6,}>", texto, re.I):
        yield "decisiones", "FALTA", "Quedan huecos de la plantilla sin llenar, entre < y >"
    filas = [f for f in seccion(texto, "Metas").split("\n") if f.startswith("|")][2:]
    for meta, patron in METAS.items():
        propias = [f for f in filas if re.search(patron, f, re.I)]
        if not any(re.search(r"\d", f) for f in propias):
            yield "metas", "FALTA", f"Ninguna meta con número habla de {meta}"


# --- cómo está hecho ---------------------------------------------------------

def importa(ruta, texto):
    """Lo que importa un archivo: (texto del import, si es ajeno a su carpeta)."""
    if ruta.endswith(".py"):
        for nodo in ast.walk(ast.parse(texto)):
            if isinstance(nodo, ast.Import):
                yield from ((a.name, a.name.split(".")[0] not in PUROS_PY) for a in nodo.names)
            elif isinstance(nodo, ast.ImportFrom):
                modulo = nodo.module or ""
                yield modulo or ".", (nodo.level > 1) or (nodo.level == 0 and modulo.split(".")[0] not in PUROS_PY)
        return
    for m in re.finditer(r"^\s*(?:import|export)\s+(type\s)?[^;'\"]*?from\s+['\"]([^'\"]+)['\"]", texto, re.M):
        yield m[2], not m[2].startswith("./")


def del_nucleo(repo, nucleo):
    if not nucleo:
        yield "nucleo", "FALTA", "Di con --nucleo en qué carpeta viven las reglas del negocio"
        return
    rutas = [r for r in repo.fuente() if r.startswith(nucleo.strip("/") + "/") or r == nucleo]
    if not rutas:
        yield "nucleo", "FALTA", f"No hay código en {nucleo}"
    for ruta in rutas:
        texto = repo.leer(ruta)
        for modulo, ajeno in importa(ruta, texto):
            if ajeno:
                yield "nucleo", "FALTA", f"{ruta} importa {modulo}: una regla no conoce la base, la red ni la pantalla"
        for m in IMPUROS.finditer(texto):
            yield "nucleo", "FALTA", f"{ruta}:{texto.count(chr(10), 0, m.start()) + 1} usa {m[0]}: el reloj, el azar y el entorno le llegan como dato"
    if rutas and not [r for r in repo.pruebas() if re.search(r"limite|arquitect|boundar", r, re.I)]:
        yield "limites", "FALTA", "Ninguna prueba vigila que el núcleo siga sin conocer lo demás (test/limites)"


ABRE_FUNCION = re.compile(r"(?:\bfunction\b[^{};]*|=>\s*|^\s*(?:(?:async|static|get|set|private|public|\#)\s*)*[\w#$]+\s*\([^;{}]*\)\s*(?::[^;{}=]+)?)$", re.S)
NO_ES_FUNCION = re.compile(r"\b(if|for|while|switch|catch|with)\s*\($|\b(if|for|while|switch|catch|with)\b\s*\([^{}]*\)\s*$")
RAMA = re.compile(r"\b(?:if|for|while|case|catch)\b|&&|\|\||\?\?|(?<!\?)\?(?![?.:])")


REGEX_JS = re.compile(r"/(?![/*])(?:\\.|\[(?:\\.|[^\]\\\n])*\]|[^/\\\n\[])+/[a-z]*")
TEXTO_JS = re.compile(r"'(?:\\.|[^'\\\n])*'|\"(?:\\.|[^\"\\\n])*\"|//[^\n]*|/\*.*?\*/", re.S)


def sin_textos(codigo):
    """El código sin comentarios ni textos, con las mismas líneas. Lo que va dentro de `${ }` sí es código."""
    sale, i, plantillas = [], 0, []
    while i < len(codigo):
        c = codigo[i]
        if plantillas and plantillas[-1] == 0:
            i = dentro_de_plantilla(codigo, i, sale, plantillas)
            continue
        m = TEXTO_JS.match(codigo, i) or (REGEX_JS.match(codigo, i) if c == "/" and empieza_regex(sale) else None)
        if m:
            sale.append('""' + "\n" * m[0].count("\n") if m[0][0] in "'\"/" and m[0][:2] not in ("//", "/*") else "\n" * m[0].count("\n"))
            i = m.end()
            continue
        if c == "`":
            plantillas.append(0)
        elif plantillas and c in "{}":
            plantillas[-1] += 1 if c == "{" else -1
            c = c if plantillas[-1] else ")"
        sale.append(c if c != "`" else "(")
        i += 1
    return "".join(sale)


def dentro_de_plantilla(codigo, i, sale, plantillas):
    """Salta el texto de una plantilla hasta que cierra o abre `${`. Devuelve por dónde seguir."""
    if codigo[i] == "`":
        plantillas.pop()
        sale.append(")")
    elif codigo.startswith("${", i):
        plantillas[-1] = 1
        sale.append("(")
        return i + 2
    elif codigo[i] == "\n":
        sale.append("\n")
    return i + (2 if codigo[i] == "\\" else 1)


def empieza_regex(sale):
    antes = "".join(sale[-40:]).rstrip()
    return not antes or antes[-1] in "=(,:!&|?[{;" or antes.endswith("return")


def funciones_js(codigo):
    """(línea, complejidad) de cada función. Es una cuenta aproximada: sirve para saber dónde mirar."""
    codigo, pila, desde = sin_textos(codigo), [], 0
    for i, c in enumerate(codigo):
        if c == "{":
            antes = codigo[desde:i]
            es = bool(ABRE_FUNCION.search(antes)) and not NO_ES_FUNCION.search(antes)
            pila and sumar(pila, antes)
            pila.append([codigo.count("\n", 0, i) + 1, 1, es])
            desde = i + 1
        elif c == "}" and pila:
            sumar(pila, codigo[desde:i])
            linea, ramas, es = pila.pop()
            desde = i + 1
            if es:
                yield linea, ramas
            elif pila:
                pila[-1][1] += ramas - 1


def sumar(pila, trozo):
    pila[-1][1] += len(RAMA.findall(trozo))


def funciones_py(codigo):
    ramas = (ast.If, ast.For, ast.While, ast.ExceptHandler, ast.IfExp, ast.comprehension, ast.match_case)
    for f in ast.walk(ast.parse(codigo)):
        if isinstance(f, (ast.FunctionDef, ast.AsyncFunctionDef)):
            nodos = list(ast.walk(f))
            yield f.lineno, 1 + sum(isinstance(n, ramas) for n in nodos) + sum(len(n.values) - 1 for n in nodos if isinstance(n, ast.BoolOp))


def del_codigo(repo):
    for ruta in repo.fuente():
        texto = repo.leer(ruta)
        for linea, n in (funciones_py if ruta.endswith(".py") else funciones_js)(texto):
            if n > COMPLEJIDAD:
                yield "enredo", "FALTA" if n > COMPLEJIDAD_MAXIMA else "MIRA", f"{ruta}:{linea} junta {n} caminos en una función"
        if texto.count("\n") > LINEAS:
            yield "largo", "MIRA", f"{ruta} pasa de {LINEAS} líneas: ¿junta dos temas?"
        for m in re.finditer(r"\bas unknown as\b|\bas any\b|:\s*any\b|@ts-ignore|# type: ignore|# noqa", texto):
            yield "conversion", "MIRA", f"{ruta}:{texto.count(chr(10), 0, m.start()) + 1} calla al compilador con «{m[0].strip()}»"
    yield from repetido(repo)


def repetido(repo):
    donde = collections.defaultdict(set)
    for ruta in repo.fuente():
        for m in re.finditer(r"'([^'\n]{10,})'|\"([^\"\n]{10,})\"|`([^`]{10,})`", repo.leer(ruta)):
            texto = re.sub(r"\s+", " ", m[1] or m[2] or m[3])
            if re.search(r"SELECT|INSERT|UPDATE|/\w+/\w+|\w+ \w+ \w+", texto) and not texto.startswith((".", "node:")):
                donde[texto].add(ruta)
        for numero in re.findall(r"(?<![\w.#])\d[\d_]{2,}(?![\w.])", repo.leer(ruta)):
            donde[numero].add(ruta)
    for texto, rutas in sorted(donde.items()):
        if len(rutas) > 1 and texto not in {"200", "201", "204", "302", "303", "304", "400", "401", "403", "404", "405", "409", "410",
                                                "413", "415", "422", "429", "500", "502", "503", "1000", "1024"}:
            yield "repetido", "MIRA", f"«{texto[:60]}» está escrito en {', '.join(sorted(rutas))}"


# --- cuando ya corre ---------------------------------------------------------

def de_la_operacion(repo):
    fuente, leeme = repo.todo(repo.fuente()), repo.leer("README.md")
    pruebas = repo.todo(repo.pruebas() + repo.que(r"^(playwright|cypress)\.config\."))
    if re.search(r"createServer|express\(|fastify\(|new Hono|FastAPI\(|Flask\(", fuente):
        if not re.search(r"/(salud|health|healthz|livez|readyz)\b", fuente):
            yield "salud", "FALTA", "Queda corriendo y no hay dónde preguntar si está viva (/salud)"
        if not re.search(r"request.?id|x-request-id|pedido.?id|id.?pedido|correlation", fuente, re.I):
            yield "registro", "FALTA", "Los registros no llevan un número para seguir un pedido de principio a fin"
    for nombre in sorted(set(re.findall(r"process\.env\.([A-Z_]+)|os\.environ(?:\.get\(|\[)[\"']([A-Z_]+)", fuente))):
        variable = "".join(nombre)
        if variable not in leeme and variable != "NODE_ENV":
            yield "variables", "FALTA", f"{variable} no está en el README"
    if re.search(r"DatabaseSync|better-sqlite3|sqlite3|CREATE TABLE|psycopg|\bpg\b", fuente):
        if not re.search(r"respald|backup", leeme + repo.leer("docs/DECISIONES.md"), re.I):
            yield "respaldo", "FALTA", "Guarda datos y no dice cómo se respaldan ni cómo se recuperan"
        if not re.search(r"user_version|migraci|migration|schema_version|alembic", fuente + " ".join(repo.archivos), re.I):
            yield "esquema", "FALTA", "La base no guarda qué versión de su esquema tiene: el primer cambio se hará a ciegas"
    if re.search(r"text/html|<html|\.html\b", fuente) or repo.que(r"\.html$"):
        if "360" not in pruebas:
            yield "celular", "FALTA", "Ninguna prueba abre la pantalla a 360 px"
        if "axe" not in pruebas:
            yield "acceso", "FALTA", "Ninguna prueba mira si la puede usar quien navega con teclado o lector (axe)"
    if not re.search(r"fast-check|hypothesis|Math\.random|random\.", pruebas):
        yield "azar", "MIRA", "Las reglas se prueban con los casos que se te ocurrieron. ¿Aguantan miles al azar?"


def descartadas(repo):
    return set(re.findall(r"^[-*]\s+`([\w-]+)`\s*[:.]\s*\S+", seccion(repo.leer("docs/DECISIONES.md"), "No aplica"), re.M))


def revisar(raiz, nucleo=None):
    repo = Repo(raiz)
    grupos = (del_repositorio(repo), del_ci(repo), de_las_decisiones(repo), del_nucleo(repo, nucleo), del_codigo(repo), de_la_operacion(repo))
    fuera = descartadas(repo)
    return [h for g in grupos for h in g if h[0] not in fuera or h[0] == "clave"], fuera


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("repo")
    p.add_argument("--nucleo", help="carpeta con las reglas del negocio, desde la raíz")
    a = p.parse_args()
    hallazgos, fuera = revisar(a.repo, a.nucleo)
    for clave, nivel, texto in sorted(hallazgos, key=lambda h: h[1]):
        print(f"{nivel} [{clave}] {texto}")
    faltan = sum(h[1] == "FALTA" for h in hallazgos)
    print(f"\n{faltan} por corregir, {len(hallazgos) - faltan} por mirar" + (f"; descartadas con motivo: {', '.join(sorted(fuera))}" if fuera else ""))
    sys.exit(1 if faltan else 0)


if __name__ == "__main__":
    main()
