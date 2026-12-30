"""Compara los archivos que cambiaron con los que dice el plan.

Uso:
  python alcance.py --repo carpeta_del_repositorio --foto antes.json      antes de empezar: anota lo que ya estaba cambiado
  python alcance.py --plan plan.md --repo carpeta --antes antes.json --entrega entrega.md
  python alcance.py --plan plan.md --repo carpeta --base main       también lo que ya tiene commit en la rama
  python alcance.py --plan plan.md --estado salida.txt              si git se corrió en otra máquina

Para --estado, guarda la salida de:
  git --no-optional-locks -c core.quotepath=false status --porcelain -uall

Esa salida, guardada antes de empezar, también sirve para --antes.

Sale con 0 si todo coincide, 1 si hay algo que resolver y 2 si no pudo comparar.
Solo escribe el archivo de --foto, y nunca dentro de un repositorio."""
import argparse
import fnmatch
import hashlib
import json
import pathlib
import re
import subprocess
import sys

SECCIONES = ("archivos", "desvíos aprobados", "desvios aprobados")
MUY_AMPLIAS = {"", ".", "./", "/", "*", "**", "**/*", "*/*"}


def salir(mensaje):
    print(mensaje, file=sys.stderr)
    sys.exit(2)


def leer(ruta, que):
    try:
        return pathlib.Path(ruta).read_text(encoding="utf-8-sig")
    except (OSError, UnicodeDecodeError) as e:
        salir(f"No pude leer {que} ({ruta}): {e}")


def rutas_del_plan(texto):
    """Las rutas entre comillas invertidas que abren cada viñeta de «Archivos» y de «Desvíos aprobados»."""
    rutas, dentro = [], False
    for linea in texto.splitlines():
        if m := re.match(r"#+\s+(.*)", linea):
            dentro = m.group(1).strip().rstrip(":").lower() in SECCIONES
        elif dentro and (m := re.match(r"\s*[-*]\s+`([^`]+)`", linea)):
            rutas.append(m.group(1).strip().replace("\\", "/").removeprefix("./"))
    return rutas


def cubierta(ruta, plan):
    return any(ruta == p or (p.endswith("/") and ruta.startswith(p)) or fnmatch.fnmatchcase(ruta, p) for p in plan)


def git(repo, *orden):
    # En una carpeta conectada el dueño es otro usuario y git se niega a leerla. Se acepta solo esta ruta y no se corre su fsmonitor.
    try:
        r = subprocess.run(["git", "-C", str(repo), "--no-optional-locks", "-c", "core.quotepath=false", "-c", "core.fsmonitor=false",
                            "-c", f"safe.directory={pathlib.Path(repo).resolve().as_posix()}", *orden],
                           capture_output=True, text=True, encoding="utf-8")
    except FileNotFoundError:
        salir("No encontré git. Corre el comando de --help en la máquina del repositorio y usa --estado.")
    if r.returncode:
        salir(f"git no respondió en {repo}: {r.stderr.strip()}")
    return r.stdout


def del_estado(texto):
    cambiados = set()
    for linea in texto.splitlines():
        if len(linea) < 4 or linea[2] != " ":
            continue
        partes = linea[3:].split(" -> ") if linea[0] in "RC" or linea[1] in "RC" else [linea[3:]]
        cambiados.update(p.strip().strip('"') for p in partes)
    return cambiados


def huella(repo, ruta):
    archivo = pathlib.Path(repo) / ruta
    return hashlib.sha256(archivo.read_bytes()).hexdigest() if archivo.is_file() else "no existe"


def tomar_foto(repo, destino):
    if raiz := dentro_de_un_repositorio(destino):
        salir(f"Guarda la foto fuera del repositorio ({raiz})")
    foto = {r: huella(repo, r) for r in sorted(del_estado(git(repo, "status", "--porcelain", "-uall")))}
    pathlib.Path(destino).write_text(json.dumps(foto, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"Antes de empezar ya había {len(foto)} archivos cambiados. Son de la persona: no los toques sin preguntar.")
    print("\n".join(f"  - {r}" for r in foto))


def ya_estaban(ruta, repo, cambiados):
    """De lo que ya estaba cambiado: lo que sigue igual, lo que se tocó después y lo que desapareció."""
    texto = leer(ruta, "la foto de antes")
    try:
        foto = json.loads(texto)
    except ValueError:
        foto = dict.fromkeys(del_estado(texto))
    ajenos = {r for r in cambiados if r in foto}
    tocados = {r for r in ajenos if repo and foto[r] and huella(repo, r) != foto[r]}
    return ajenos - tocados, tocados, set(foto) - cambiados


def dentro_de_un_repositorio(ruta):
    return next((p for p in pathlib.Path(ruta).resolve().parents if (p / ".git").exists()), None)


def sin_explicar(cambiados, entrega):
    nombres = [pathlib.PurePosixPath(c).name for c in cambiados]
    falta = []
    for c in sorted(cambiados):
        nombre = pathlib.PurePosixPath(c).name
        if c not in entrega and not (nombres.count(nombre) == 1 and re.search(rf"(?<![\w.-]){re.escape(nombre)}(?![\w-])", entrega)):
            falta.append(c)
    return falta


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--plan")
    p.add_argument("--repo", help="carpeta del repositorio")
    p.add_argument("--estado", help="archivo con la salida de git status, si git se corrió en otra máquina")
    p.add_argument("--base", help="rama contra la que se abrirá el PR, para contar también los commits")
    p.add_argument("--entrega", help="archivo con la explicación del PR")
    p.add_argument("--foto", help="anota en este archivo lo que ya estaba cambiado, y termina")
    p.add_argument("--antes", help="el archivo de --foto, o la salida de git status de antes de empezar")
    a = p.parse_args()
    if bool(a.repo) == bool(a.estado):
        p.error("usa --repo o --estado, uno de los dos")
    if a.base and not a.repo:
        p.error("--base necesita --repo")
    if a.foto:
        if not a.repo:
            p.error("--foto necesita --repo")
        return tomar_foto(a.repo, a.foto)
    if not a.plan:
        p.error("falta --plan")

    plan = rutas_del_plan(leer(a.plan, "el plan"))
    if not plan:
        salir("El plan no tiene rutas. En «## Archivos», cada viñeta empieza con la ruta entre comillas invertidas: - `src/pago.py`: qué cambia")
    problemas = [("El plan cubre todo el repositorio; nombra los archivos", [x for x in plan if x in MUY_AMPLIAS])]
    if raiz := dentro_de_un_repositorio(a.plan):
        problemas.append(("El plan está dentro de un repositorio; muévelo fuera para que no entre en el PR", [str(raiz)]))

    if a.repo:
        cambiados = del_estado(git(a.repo, "status", "--porcelain", "-uall"))
        if a.base:
            cambiados |= {x for x in git(a.repo, "diff", "--name-only", "--no-renames", f"{a.base}...HEAD").splitlines() if x}
    else:
        cambiados = del_estado(leer(a.estado, "el estado de git"))

    util = [x for x in plan if x not in MUY_AMPLIAS]
    ajenos, tocados, perdidos = ya_estaban(a.antes, a.repo, cambiados) if a.antes else (set(), set(), set())
    ajenos = {x for x in ajenos if not cubierta(x, util)}
    cambiados -= ajenos
    problemas.append(("Tenían cambios de la persona y ya no están. Avísale ahora", sorted(perdidos)))
    problemas.append(("Ya tenían cambios de la persona y se tocaron después sin estar en el plan. No los reviertas: pregunta",
                      sorted(c for c in tocados if not cubierta(c, util))))
    problemas.append(("Cambiaron y no están en el plan. Si los cambiaste tú, reviértelos o pregunta; si no sabes de quién son, pregunta",
                      sorted(c for c in cambiados - tocados if not cubierta(c, util))))
    if a.entrega:
        problemas.append(("Cambiaron y la entrega no los explica", sin_explicar(cambiados, leer(a.entrega, "la entrega"))))

    print(f"Archivos cambiados: {len(cambiados)}. Rutas en el plan: {len(plan)}.")
    hay = False
    for titulo, xs in problemas:
        if xs:
            hay = True
            print(f"\n{titulo}:")
            print("\n".join(f"  - {x}" for x in xs))
    if ajenos:
        print("\nYa estaban cambiados antes de empezar. Son de la persona, no van en este PR:")
        print("\n".join(f"  - {x}" for x in sorted(ajenos)))
    intactas = [x for x in util if not any(cubierta(c, [x]) for c in cambiados)]
    if intactas:
        print("\nEstán en el plan y no cambiaron. Si ya no hacen falta, dilo en la entrega:")
        print("\n".join(f"  - {x}" for x in intactas))
    print("\nHay cosas por resolver." if hay else "\nTodo lo que cambió está en el plan" + (" y explicado." if a.entrega else "."))
    sys.exit(1 if hay else 0)


if __name__ == "__main__":
    main()
