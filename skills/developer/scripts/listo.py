"""Dice qué le falta a una aplicación nueva para darla por terminada.

  python listo.py <repo>

FALTA se corrige. MIRA lo decides tú. Lo que de verdad no toca en esta aplicación se descarta en
docs/DECISIONES.md, bajo «## No aplica», con su motivo:  - `salud`: es un comando, no queda corriendo

Solo lee archivos y encuentra lo que falta. Cómo está escrito el código lo mira freno.py, y si es bueno, otro agente.
"""
import argparse
import re
import sys

import lee

METAS = {"rapidez": r"rapid|tard|segund|\bms\b", "cantidad": r"cantidad|a la vez|registros|usuarios|inscrit|pedidos",
         "disponibilidad": r"disponib|ca[ií]d|vuelve", "datos que se pueden perder": r"perd|respald", "costo": r"cost|S/|USD|gratis"}
SECCIONES = ("Metas", "Por qué así", "Qué se protege", "Cómo se vuelve atrás")
PASOS_DEL_CI = {"pruebas": r"\btest|pytest", "tipos o analizador": r"typecheck|tsc|mypy|pyright|lint|ruff|biome|eslint",
                "claves o dependencias": r"audit|gitleaks|trivy|semgrep|osv|codeql"}
CLAVES = re.compile(r"AKIA[0-9A-Z]{16}|gh[pousr]_\w{30,}|sk-[\w-]{30,}|-----BEGIN [A-Z ]*PRIVATE KEY")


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
    for ruta in repo.textos:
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


def de_los_limites(repo):
    if repo.que(r"(^|/)(reglas|dominio|domain|nucleo|core)/") and not [r for r in repo.pruebas() if re.search(r"limite|arquitect|boundar", r, re.I)]:
        yield "limites", "FALTA", "Ninguna prueba vigila que las reglas sigan sin conocer lo demás (test/limites)"


# --- cuando ya corre ---------------------------------------------------------

SERVIDOR = re.compile(r"createServer|express\(|fastify\(|new Hono|FastAPI\(|Flask\(", re.I)
BASE = re.compile(r"DatabaseSync|better-sqlite3|sqlite3|CREATE TABLE|psycopg|\bpg\b")
VERSION_DEL_ESQUEMA = re.compile(r"user_version|migraci|migration|schema_version|alembic", re.I)
VARIABLE = re.compile(r"process\.env\.([A-Z_]+)|os\.environ(?:\.get\(|\[)[\"']([A-Z_]+)")


def de_lo_que_corre(repo):
    fuente = repo.todo(repo.fuente())
    if not SERVIDOR.search(fuente):
        return
    if not re.search(r"/(salud|health|healthz|livez|readyz)\b", fuente):
        yield "salud", "FALTA", "Queda corriendo y no hay dónde preguntar si está viva (/salud)"
    if not re.search(r"request.?id|x-request-id|pedido.?id|id.?pedido|correlation", fuente, re.I):
        yield "registro", "FALTA", "Los registros no llevan un número para seguir un pedido de principio a fin"


def de_las_variables(repo):
    leeme = repo.leer("README.md")
    for variable in sorted({a or b for a, b in VARIABLE.findall(repo.todo(repo.fuente()))} - {"NODE_ENV"}):
        if variable not in leeme:
            yield "variables", "FALTA", f"{variable} no está en el README"


def de_la_base(repo):
    fuente = repo.todo(repo.fuente())
    if not BASE.search(fuente):
        return
    if not re.search(r"respald|backup", repo.leer("README.md") + repo.leer("docs/DECISIONES.md"), re.I):
        yield "respaldo", "FALTA", "Guarda datos y no dice cómo se respaldan ni cómo se recuperan"
    if not VERSION_DEL_ESQUEMA.search(fuente + " ".join(repo.textos)):
        yield "esquema", "FALTA", "La base no guarda qué versión de su esquema tiene: el primer cambio se hará a ciegas"


def de_las_pruebas(repo):
    pruebas = repo.todo(repo.pruebas() + repo.que(r"^(playwright|cypress)\.config\."))
    if re.search(r"text/html|<html|\.html\b", repo.todo(repo.fuente())) or repo.que(r"\.html$"):
        if "360" not in pruebas:
            yield "celular", "FALTA", "Ninguna prueba abre la pantalla a 360 px"
        if "axe" not in pruebas:
            yield "acceso", "FALTA", "Ninguna prueba mira si la puede usar quien navega con teclado o lector (axe)"
    if not re.search(r"fast-check|hypothesis|Math\.random|random\.", pruebas):
        yield "azar", "MIRA", "Las reglas se prueban con los casos que se te ocurrieron. ¿Aguantan miles al azar?"


REVISAN = (del_repositorio, del_ci, de_las_decisiones, de_los_limites, de_lo_que_corre, de_las_variables, de_la_base, de_las_pruebas)


def descartadas(repo):
    return set(re.findall(r"^[-*]\s+`([\w-]+)`\s*[:.]\s*\S+", seccion(repo.leer("docs/DECISIONES.md"), "No aplica"), re.M))


def revisar(raiz):
    repo = lee.Repo.del_disco(raiz)
    fuera = descartadas(repo)
    return [h for mira in REVISAN for h in mira(repo) if h[0] not in fuera or h[0] == "clave"], fuera


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("repo")
    a = p.parse_args()
    hallazgos, fuera = revisar(a.repo)
    for clave, nivel, texto in sorted(hallazgos, key=lambda h: h[1]):
        print(f"{nivel} [{clave}] {texto}")
    faltan = sum(h[1] == "FALTA" for h in hallazgos)
    print(f"\n{faltan} por corregir, {len(hallazgos) - faltan} por mirar" + (f"; descartadas con motivo: {', '.join(sorted(fuera))}" if fuera else ""))
    sys.exit(1 if faltan else 0)


if __name__ == "__main__":
    main()
