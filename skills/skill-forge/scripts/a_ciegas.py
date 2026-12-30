"""Baraja las respuestas para que el juez no sepa cuál usó la skill, y después las destapa.

Uso:
  python a_ciegas.py tapar respuestas --salida para_jueces --clave clave.json --ocultar nombre-de-la-skill
  python a_ciegas.py destapar veredictos.jsonl --clave clave.json --salida resultados.jsonl

«respuestas» lleva una carpeta por caso y, dentro, una por variante: caso-1/con-skill, caso-1/sin-skill.
Para repetir: con-skill-2, sin-skill-2. En una versión nueva, sin-skill es la versión anterior.
El juez recibe caso-1/A y caso-1/B, sin la clave, y escribe una línea por respuesta en veredictos.jsonl:
  {"prueba": "caso-1", "etiqueta": "A", "criterios": {"C1": true}, "evidencia": {"C1": "frase en que se apoya"}}"""
import argparse
import io
import json
import pathlib
import random
import re
import sys
import zipfile

from comun import escribir_json, leer_json, leer_lineas

# «con» a secas no se puede crear en muchos Windows: es un nombre reservado. Se acepta por las carpetas viejas.
VARIANTE = re.compile(r"(con|sin)(?:-skill)?(?:-(\w+))?")


def delata(crudo, patron):
    """Si el nombre oculto sigue dentro de un archivo que no es texto, también dentro de un .docx o un .skill."""
    if zipfile.is_zipfile(io.BytesIO(crudo)):
        with zipfile.ZipFile(io.BytesIO(crudo)) as z:
            return any(patron.search(n) or patron.search(z.read(n).decode("latin-1")) for n in z.namelist())
    # PowerShell guarda en UTF-16, con un cero entre letra y letra: sin ellos el nombre vuelve a verse.
    return bool(patron.search(crudo.decode("latin-1")) or patron.search(crudo.replace(b"\0", b"").decode("latin-1")))


def tapar(origen, salida, clave, ocultar):
    if clave.resolve().is_relative_to(salida.resolve()):
        sys.exit("La clave no puede ir en la carpeta que verán los jueces.")
    if salida.exists() and any(salida.iterdir()):
        sys.exit(f"{salida} ya tiene archivos. Usa una carpeta vacía para no mezclar rondas.")
    azar, mapa, sin_pareja, copias, delatan = random.SystemRandom(), {}, [], [], []
    patron = re.compile("|".join(re.escape(x) for x in sorted(ocultar, key=len, reverse=True)), re.I) if ocultar else None
    for caso in sorted(d for d in origen.iterdir() if d.is_dir()):
        reps = {}
        for v in sorted(d for d in caso.iterdir() if d.is_dir()):
            if m := VARIANTE.fullmatch(v.name):
                reps.setdefault(m[2] or "1", {})[m[1]] = v
            else:
                sin_pareja.append(f"{caso.name}/{v.name} (usa con-skill o sin-skill)")
        for rep, variantes in reps.items():
            if len(variantes) != 2:
                sin_pareja.append(f"{caso.name} ({rep})")
                continue
            prueba, orden = caso.name if rep == "1" else f"{caso.name}--{rep}", list(variantes)
            azar.shuffle(orden)
            mapa[prueba] = {"caso": caso.name, "rep": rep, "etiquetas": dict(zip("AB", orden))}
            for etiqueta, variante in zip("AB", orden):
                for f in sorted(x for x in variantes[variante].rglob("*") if x.is_file()):
                    rel, crudo = f.relative_to(variantes[variante]).as_posix(), f.read_bytes()
                    if patron:
                        rel = patron.sub("la-skill", rel)
                        if b"\0" not in crudo:
                            crudo = patron.sub("[la skill]", crudo.decode("utf-8", errors="replace")).encode("utf-8")
                        elif delata(crudo, patron):
                            delatan.append(f.relative_to(origen).as_posix())
                    copias.append((salida / prueba / etiqueta / rel, crudo))
    if not mapa:
        sys.exit("Ningún caso tiene las dos variantes. Sin pareja no hay comparación a ciegas.")
    if len({d for d, _ in copias}) < len(copias):
        sys.exit("Al borrar el nombre, dos archivos de una respuesta quedan con el mismo. Cámbiale el nombre a uno.")
    if delatan:
        sys.exit("El nombre oculto sigue dentro de estos archivos. Pásalos a texto o sácalos de las respuestas: " + ", ".join(delatan))
    for destino, crudo in copias:
        destino.parent.mkdir(parents=True, exist_ok=True)
        destino.write_bytes(crudo)
    escribir_json(clave, mapa)
    print(f"{len(mapa)} pruebas barajadas en {salida}. No le pases {clave.name} a ningún juez.")
    if sin_pareja:
        print("Sin pareja, fuera de la ronda: " + ", ".join(sin_pareja))


def destapar(veredictos, clave, salida):
    mapa, filas, vistas = leer_json(clave, dict), [], {}
    for n, v in leer_lineas(veredictos):
        prueba, etiqueta, criterios = v.get("prueba"), v.get("etiqueta"), v.get("criterios")
        if prueba not in mapa or etiqueta not in mapa[prueba]["etiquetas"]:
            sys.exit(f"{veredictos}, línea {n}: la prueba «{prueba}» con etiqueta «{etiqueta}» no está en la clave")
        if (prueba, etiqueta) in vistas:
            sys.exit(f"{veredictos}, línea {n}: {prueba} {etiqueta} está calificada dos veces")
        if not isinstance(criterios, dict) or not criterios:
            sys.exit(f"{veredictos}, línea {n}: falta criterios")
        if malos := [k for k, x in criterios.items() if not isinstance(x, bool)]:
            sys.exit(f"{veredictos}, línea {n}, {', '.join(malos)}: usa true o false, sin comillas")
        vistas[(prueba, etiqueta)] = set(criterios)
        filas.append({"caso": mapa[prueba]["caso"], "variante": mapa[prueba]["etiquetas"][etiqueta], "rep": mapa[prueba]["rep"],
                      "criterios": criterios, "a_ciegas": True})
    faltan = [f"{p} {e}" for p in mapa for e in mapa[p]["etiquetas"] if (p, e) not in vistas]
    if faltan:
        sys.exit("Faltan veredictos: " + ", ".join(faltan))
    if distintos := [p for p in mapa if len({frozenset(vistas[(p, e)]) for e in mapa[p]["etiquetas"]}) > 1]:
        sys.exit("A y B no se calificaron con los mismos criterios: " + ", ".join(distintos))
    salida.parent.mkdir(parents=True, exist_ok=True)
    salida.write_text("".join(json.dumps(f, ensure_ascii=False) + "\n" for f in filas), encoding="utf-8", newline="\n")
    print(f"{len(filas)} resultados en {salida}. Sigue con puntuar_evals.py.")


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("accion", choices=("tapar", "destapar"))
    p.add_argument("entrada", type=pathlib.Path)
    p.add_argument("--salida", type=pathlib.Path, required=True)
    p.add_argument("--clave", type=pathlib.Path, required=True)
    p.add_argument("--ocultar", action="append", default=[], help="nombre que delataría a la variante, como el de la skill; se repite")
    p.add_argument("--nada-que-ocultar", action="store_true", help="solo si ninguna respuesta puede nombrar la skill")
    a = p.parse_args()
    if a.accion == "tapar":
        if not a.entrada.is_dir():
            sys.exit(f"No existe la carpeta: {a.entrada}")
        ocultar = [x for x in a.ocultar if x.strip()]
        if not ocultar and not a.nada_que_ocultar:
            p.error("tapar pide --ocultar con el nombre de la skill; si aparece en una respuesta, el juez sabe cuál es")
        return tapar(a.entrada, a.salida, a.clave, ocultar)
    destapar(a.entrada, a.clave, a.salida)


if __name__ == "__main__":
    main()
