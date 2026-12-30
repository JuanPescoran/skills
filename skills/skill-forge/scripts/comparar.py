"""Busca frases copiadas: compara una skill con otras carpetas de skills.

Uso:
  python comparar.py carpeta_de_la_skill carpeta_con_otras [mas_carpetas]

Cada skill se escribe desde cero para quien la pide. Este script encuentra trozos iguales de 12 palabras o más,
sin contar enlaces ni líneas de importación, que se repiten en cualquier proyecto.
No detecta una traducción ni una idea contada con otras palabras; eso lo ve una persona al leer.
Sale con 1 si encuentra alguno. No escribe nada en las carpetas que compara."""
import argparse
import pathlib
import re
import sys

from comun import archivos, registrar

LARGO = 12
TEXTO = {".md", ".txt", ".py", ".js", ".ts", ".sh", ".ps1"}


RUIDO = re.compile(r"https?://\S+|^\s*(?:import|from)\s.*$", re.M)


def palabras(ruta):
    return re.findall(r"\w+", RUIDO.sub(" ", ruta.read_text(encoding="utf-8", errors="replace")).lower())


def trozos(ps):
    return {tuple(ps[i:i + LARGO]): i for i in range(len(ps) - LARGO + 1)}


def propios(carpeta):
    for f, rel in archivos(carpeta):
        # Los casos de prueba y los datos de forge siguen un formato fijo que se repite en todas.
        if f.suffix.lower() in TEXTO and not f.is_symlink() and not rel.startswith(("evals/", "forge/")):
            yield rel, palabras(f)


def tramos(ps, iguales):
    """Une los trozos seguidos en tramos (inicio, fin) para mostrarlos una sola vez."""
    salida = []
    for i in sorted(iguales):
        if salida and i <= salida[-1][1]:
            salida[-1][1] = i + LARGO
        else:
            salida.append([i, i + LARGO])
    return [" ".join(ps[a:b]) for a, b in salida]


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("skill")
    p.add_argument("otras", nargs="+")
    a = p.parse_args()
    raiz = pathlib.Path(a.skill).resolve()
    if not (raiz / "SKILL.md").is_file():
        sys.exit(f"No hay SKILL.md en {raiz}")
    mia = {rel: (ps, trozos(ps)) for rel, ps in propios(raiz)}
    revisados, hallados = 0, {}
    for otra in a.otras:
        base = pathlib.Path(otra).resolve()
        if not base.is_dir():
            sys.exit(f"No existe la carpeta: {base}")
        for f in sorted(base.rglob("*")):
            if f.suffix.lower() not in TEXTO or not f.is_file() or f.is_symlink() or f.is_relative_to(raiz):
                continue
            revisados += 1
            ajeno = trozos(palabras(f))
            for rel, (ps, ts) in mia.items():
                iguales = {ts[t] for t in ts.keys() & ajeno.keys()}
                if iguales:
                    for frase in tramos(ps, iguales):
                        hallados.setdefault((rel, frase), str(f.relative_to(base.parent)))
    for (rel, frase), origen in sorted(hallados.items()):
        print(f"  {rel}: «{frase[:160]}»\n      también está en {origen}")
    print(f"Archivos comparados: {revisados}. Frases iguales: {len(hallados)}.")
    if revisados == 0:
        sys.exit("No había nada con qué comparar.")
    registrar(raiz, "comparar", "falla" if hallados else "ok", f"{revisados} archivos, {len(hallados)} frases iguales")
    sys.exit(1 if hallados else 0)


if __name__ == "__main__":
    main()
