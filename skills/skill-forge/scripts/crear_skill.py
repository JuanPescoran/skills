"""Crea la carpeta de una skill a partir de un contrato aprobado y de su línea base.

Uso:
  python crear_skill.py contrato.json --linea-base linea_base.json --bitacora bitacora.md --destino carpeta_donde_crearla

Los criterios del contrato se convierten en comprobaciones de evals, y las frases de activación en consultas."""
import argparse
import datetime
import pathlib
import sys
import tempfile

from comun import escribir_json, hoy, leer_json, registrar
import oficio
from pasos import falta_entrevista, falta_linea_base, formato, saltado
from revisar_contrato import aprobacion_valida, revisar

PLANTILLA = pathlib.Path(__file__).resolve().parent.parent / "assets" / "SKILL.plantilla.md"


def texto(ruta, contenido):
    ruta.parent.mkdir(parents=True, exist_ok=True)
    ruta.write_text(contenido, encoding="utf-8", newline="\n")


def sangrado(t):
    return "\n".join("  " + x for x in str(t).splitlines())


def caso(carpeta, nombre, consulta, c):
    base = carpeta / "evals" / nombre
    texto(base / "prompt.md", "---\ntags: [skill-forge]\nmax_turns: 20\ntimeout_seconds: 600\n"
                              "allowed_tools: [Read, Glob, Grep, Skill, Write, Edit, Bash]\n---\n\n" + consulta + "\n")
    texto(base / "case.yaml", f'schema_version: "1.1"\nname: {nombre}\nexpected_outcome: |\n{sangrado(c["salida"])}\n')
    for n, k in enumerate(c["criterios"], 1):
        if k["como"] != "persona":
            texto(base / "graders" / f"{n:02d}-{k['id'].lower()}.md",
                  f"---\ntype: llm\nfocus: trace\nweight: 1\n---\n\n{k['texto']}. Se comprueba así: {k['comprobacion']}\n")


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("contrato")
    p.add_argument("--linea-base", help="assets/linea-base.ejemplo.json muestra el formato")
    p.add_argument("--bitacora", type=pathlib.Path, help="la que dejó investigar: qué se buscó, qué se usó y qué se descartó")
    p.add_argument("--destino", default=".")
    a = p.parse_args()
    c = leer_json(a.contrato, dict)
    errores, _ = revisar(c)
    if errores:
        sys.exit("El contrato todavía tiene errores. Corre revisar_contrato.py para verlos.")
    if c["decision"] != "skill":
        sys.exit(f"El contrato decidió «{c['decision']}», no una skill. No hay nada que crear aquí.")
    if not aprobacion_valida(c):
        sys.exit("El contrato no tiene una aprobación vigente. Muéstrale el resumen a la persona antes de construir.")
    if formato(c) < 3:
        sys.exit(f"El contrato es de formato {formato(c)}. Una skill nueva usa version_contrato 3, con la entrevista y la investigación del oficio.")
    if falta_entrevista(c):
        sys.exit("Falta la entrevista:\n" + "\n".join(f"  - {x}" for x in falta_entrevista(c)))
    if not saltado(c, "oficio"):
        if falta := oficio.falta_oficio(c):
            sys.exit("Falta investigar cómo lo hacen los mejores:\n" + "\n".join(f"  - {x}" for x in falta))
        if oficio.dicc(c, "oficio").get("hay") and (falta := oficio.falta_bitacora(c, a.bitacora)):
            sys.exit("\n".join(falta) + "\nPásala con --bitacora bitacora.md")
    base = leer_json(a.linea_base, dict) if a.linea_base else None
    if not saltado(c, "linea-base") and falta_linea_base(base, c["version"]):
        sys.exit("Falta la línea base:\n" + "\n".join(f"  - {x}" for x in falta_linea_base(base, c["version"])))
    final = pathlib.Path(a.destino) / c["nombre"]
    if final.exists():
        sys.exit(f"Ya existe {final}. No se sobrescribe: para cambiarla, sigue references/mantenimiento.md")

    # Se arma aparte y se mueve al final: si algo falla a la mitad, no queda una carpeta incompleta.
    final.parent.mkdir(parents=True, exist_ok=True)
    carpeta = pathlib.Path(tempfile.mkdtemp(prefix=".en-obra-", dir=final.parent)) / c["nombre"]
    vinetas = lambda xs: "\n".join(f"- {x}" for x in xs)
    cuerpo = PLANTILLA.read_text(encoding="utf-8")
    for clave, valor in {"nombre": c["nombre"], "version": c["version"], "objetivo": c["objetivo"], "salida": c["salida"],
                         "responsable": c["mantenimiento"]["responsable"], "dentro": vinetas(c["dentro"]),
                         "fuera": vinetas(c["fuera"]), "entradas": vinetas(c["entradas"]),
                         "contexto": vinetas(k["dato"] for k in c["conocimiento_propio"]),
                         "fallos": vinetas(f for x in (base or {}).get("casos", []) for f in x.get("fallos") or []) or "- Ninguno medido: se saltó la línea base",
                         "trabaja": oficio.tabla_trabaja(c),
                         "oficio": vinetas(f"{p['que']} ({p['de_quien']}). {p['motivo']}" for p in oficio.tomadas(c)) or "- Ninguna: la tarea es solo de la persona",
                         "criterios": vinetas(k["texto"] for k in c["criterios"])}.items():
        cuerpo = cuerpo.replace("{{" + clave + "}}", str(valor))
    texto(carpeta / "SKILL.md", cuerpo)
    escribir_json(carpeta / "forge" / "contrato.json", c)
    if base:
        escribir_json(carpeta / "forge" / "linea_base.json", base)
    if a.bitacora and a.bitacora.is_file():
        texto(carpeta / "forge" / "oficio.md", a.bitacora.read_text(encoding="utf-8", errors="replace"))
    escribir_json(carpeta / "forge" / "fuentes.json", oficio.como_fuentes(c, hoy().isoformat(), (hoy() + datetime.timedelta(days=365)).isoformat()))
    escribir_json(carpeta / "forge" / "excepciones.json", [])
    act = c["activacion"]
    escribir_json(carpeta / "evals" / "trigger_queries.json",
                  [{"query": q, "should_trigger": True} for q in act["debe"]]
                  + [{"query": q, "should_trigger": False} for q in act["no_debe"]])
    for n, consulta in enumerate(act["debe"][:3], 1):
        caso(carpeta, f"caso-{n}", consulta, c)
    registrar(carpeta, "contrato", "aprobado", f"por {c['aprobacion']['por']} el {c['aprobacion']['fecha']}")
    registrar(carpeta, "crear", "ok", f"{len(c['criterios'])} criterios")
    carpeta.rename(final)
    carpeta.parent.rmdir()
    print(f"Creada en {final}\nCompleta las líneas que dicen PENDIENTE en SKILL.md y en forge/fuentes.json, donde va en qué regla quedó cada práctica, y adapta los casos de evals.")


if __name__ == "__main__":
    main()
