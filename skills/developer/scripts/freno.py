"""Frena un cambio que deja el código peor de lo que estaba. Corre después de cada parte, antes del commit.

  python freno.py <repo>                      compara lo que hay con el último commit
  python freno.py <repo> --desde main         compara con otra rama o commit
  python freno.py <repo> --todo               todo, también lo que ya estaba así
  python freno.py <repo> --hay correo aviso   qué funciones existen ya sobre eso, antes de escribir otra
  python freno.py <repo> --instalar           lo corre solo antes de cada commit de este clon

FRENA hay que arreglarlo. MIRA lo decides tú y lo cuentas en la entrega. Lo que ya estaba no se cobra a este cambio.
Si de verdad no toca:  --deja "casos:avisos.ts" --porque "motivo".  Queda anotado en .git y va en la entrega.
"""
import argparse
import collections
import json
import pathlib
import subprocess
import sys

import faltas
import lee


def nuevas(ahora, antes):
    """Lo que no estaba, o estaba y creció."""
    habia = collections.defaultdict(int)
    for x in antes:
        habia[x.tipo, x.clave] = max(habia[x.tipo, x.clave], x.peso)
    return [x for x in ahora if x.peso > habia[x.tipo, x.clave]]


def ofrece(repo):
    return {(f.ruta, f.nombre): f.recibe for f in faltas.todas(repo) if f.publica and f.nombre}


def cambio_lo_que_recibe(ahora, antes):
    """Lo que otros usan y ahora recibe otra cosa, o ya no está. No frena: se avisa en la entrega."""
    son = ofrece(ahora)
    for (ruta, nombre), recibia in ofrece(antes).items():
        recibe = son.get((ruta, nombre), "ya no está")
        if recibe != recibia:
            yield f"{ruta} {nombre}: recibía {recibia[:70]} y ahora {recibe[:70]}"


def anotadas(repo_en_disco, nueva=None):
    """Lo que se dejó a propósito, con su motivo. Vive en .git: no ensucia el repositorio."""
    git = subprocess.run(["git", "-C", str(repo_en_disco), "rev-parse", "--absolute-git-dir"], capture_output=True, text=True)
    archivo = pathlib.Path(git.stdout.strip() or repo_en_disco) / "freno.json"
    notas = json.loads(archivo.read_text(encoding="utf-8")) if archivo.exists() else {}
    if nueva:
        notas.update(nueva)
        archivo.write_text(json.dumps(notas, ensure_ascii=False, indent=1), encoding="utf-8")
    return notas


def que_hay(repo, palabras):
    raices = [p.lower()[:5] for p in palabras]
    for f in faltas.todas(repo):
        if f.nombre and (not raices or any(r in (f.ruta + f.nombre + f.recibe).lower() for r in raices)):
            yield f"{f.ruta}:{f.linea} {f.nombre} {f.recibe[:110]}"


GANCHO = """#!/bin/sh
# Lo puso la skill developer. Para quitarlo, borra este archivo.
[ -f "{freno}" ] || exit 0
exec "{python}" "{freno}" "$(git rev-parse --show-toplevel)"
"""


def instalar(repo):
    ruta = subprocess.run(["git", "-C", str(repo), "rev-parse", "--git-path", "hooks/pre-commit"], capture_output=True, text=True)
    if ruta.returncode:
        return "Esto no es un repositorio de git"
    gancho = pathlib.Path(repo, ruta.stdout.strip())
    if gancho.exists():
        return f"Ya hay algo antes del commit ({gancho}) y no lo toqué. Corre freno.py a mano"
    gancho.parent.mkdir(parents=True, exist_ok=True)
    gancho.write_text(GANCHO.format(freno=pathlib.Path(__file__).resolve().as_posix(), python=pathlib.Path(sys.executable).as_posix()), encoding="utf-8")
    gancho.chmod(0o755)
    return "Listo: antes de cada commit corre el freno. Solo en este clon"


def informe(repo, desde, todo):
    ahora, antes = lee.Repo.del_disco(repo), lee.Repo.del_commit(repo, desde)
    dejadas, halladas = anotadas(repo), faltas.faltas(ahora)
    deben = halladas if todo else nuevas(halladas, faltas.faltas(antes))
    frenan = [x for x in deben if f"{x.tipo}:{x.clave}" not in dejadas]
    for x in frenan:
        print(f"FRENA [{x.tipo}:{x.clave}] {x.texto}\n      {x.arreglo}")
    for aviso in cambio_lo_que_recibe(ahora, antes):
        print(f"MIRA [contrato] {aviso}")
    for clave, motivo in dejadas.items():
        print(f"DEJADO [{clave}] {motivo}")
    print(f"\n{len(frenan)} por arreglar; {len(halladas) - len(deben)} ya estaban")
    return bool(frenan)


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("repo")
    p.add_argument("--desde", default="HEAD")
    p.add_argument("--todo", action="store_true")
    p.add_argument("--hay", nargs="*")
    p.add_argument("--instalar", action="store_true")
    p.add_argument("--deja")
    p.add_argument("--porque")
    a = p.parse_args()
    if a.hay is not None:
        print("\n".join(que_hay(lee.Repo.del_disco(a.repo), a.hay)) or "Nada parecido")
        return
    if a.instalar:
        print(instalar(a.repo))
        return
    if a.deja:
        if not a.porque or len(a.porque.split()) < 4:
            sys.exit("Falta --porque, con el motivo en una frase")
        anotadas(a.repo, {a.deja: a.porque})
    sys.exit(informe(a.repo, a.desde, a.todo))


if __name__ == "__main__":
    main()
