#!/usr/bin/env python3
"""Revisa acuerdos.yaml y saca el resumen que lee quien programa. No cambia el archivo.

  python acuerdos.py revisar acuerdos.yaml
  python acuerdos.py revisar acuerdos.yaml --antes copia_anterior.yaml   además, que nada se haya borrado ni reescrito
  python acuerdos.py resumen acuerdos.yaml                               los vigentes, en una tabla para proyecto.md

Entiende el formato de assets/acuerdos.yaml: un dato por línea. Sale con 0 si está bien, 1 si hay errores y 2 si no se puede leer."""
import argparse
import pathlib
import re
import sys

import revisar_respuesta as respuesta

OBLIGATORIOS = ("id", "clave", "valor", "fuente", "responsable", "estado", "verificacion")
CAMBIAN = {"estado", "reemplazado_por"}
VACIO = {"", "null", "~", "none"}


class Ilegible(Exception):
    pass


def valor(texto, numero):
    texto = texto.strip()
    if texto[:1] in ("|", ">", "[", "{", "&", "*"):
        raise Ilegible(f"línea {numero}: usa un solo texto por línea, entre comillas")
    if texto[:1] in ("\"", "'"):
        cierre = re.match(r'"((?:[^"\\]|\\.)*)"\s*(?:#.*)?$' if texto[0] == '"' else r"'((?:[^']|'')*)'\s*(?:#.*)?$", texto)
        if not cierre:
            raise Ilegible(f"línea {numero}: las comillas no cierran, o hay texto después")
        return cierre.group(1).replace('\\"', '"') if texto[0] == '"' else cierre.group(1).replace("''", "'")
    return re.sub(r"\s+#.*$", "", texto)


def leer(ruta):
    try:
        lineas = pathlib.Path(ruta).read_text(encoding="utf-8-sig").splitlines()
    except (OSError, UnicodeDecodeError) as error:
        raise Ilegible(f"no se puede abrir {ruta} ({type(error).__name__})") from None
    cabecera, acuerdos, dentro = {}, [], False
    for numero, linea in enumerate(lineas, 1):
        if not linea.strip() or linea.lstrip().startswith("#"):
            continue
        par = re.match(r"(\s*)(-\s+)?([\w.]+):(?:\s+(.*)|\s*)$", linea)
        if not par:
            raise Ilegible(f"línea {numero}: no se entiende «{linea.strip()[:50]}»")
        sangria, guion, clave, resto = par.groups()
        if not sangria and not guion:
            dentro = clave == "acuerdos"
            if not dentro:
                cabecera[clave] = valor(resto or "", numero)
        elif not dentro:
            raise Ilegible(f"línea {numero}: está fuera de «acuerdos:»")
        else:
            if guion:
                acuerdos.append({"linea": numero})
            if not acuerdos:
                raise Ilegible(f"línea {numero}: falta «- id:» antes")
            if clave in acuerdos[-1]:
                raise Ilegible(f"línea {numero}: «{clave}» está dos veces en el mismo acuerdo")
            acuerdos[-1][clave] = valor(resto or "", numero)
    if not acuerdos:
        raise Ilegible("no hay ningún acuerdo")
    return cabecera, acuerdos


def tiene(acuerdo, clave):
    return acuerdo.get(clave, "").strip().lower() not in VACIO


MISMO = {"prod": "prd", "produccion": "prd", "production": "prd", "qa": "qas", "desarrollo": "dev", "preprod": "pre", "preproduccion": "pre", "preprd": "pre"}


def ambientes(acuerdo):
    """Vacío es en todos."""
    vistos = {MISMO.get(x, x) for x in re.split(r"\s+y\s+|[,/]\s*", respuesta.plano(acuerdo.get("ambiente")).lower()) if x}
    return set() if vistos & {"todos", "todas", "all"} else vistos


def chocan(uno, otro):
    """Dos vigentes chocan si hablan de la misma clave, en la misma pieza y en un ambiente en común."""
    igual = lambda c: respuesta.plano(uno.get(c)).lower() == respuesta.plano(otro.get(c)).lower()
    a, b = ambientes(uno), ambientes(otro)
    return igual("clave") and igual("alcance") and (not a or not b or bool(a & b))


def revisar(cabecera, acuerdos, antes=None, cabecera_antes=None):
    errores, avisos, por_id = [], [], {}
    conocidos = {a.get("id") for a in antes or []}
    if antes and cabecera_antes.get("proyecto") != cabecera.get("proyecto"):
        errores.append(f"el proyecto era «{cabecera_antes.get('proyecto')}» y ahora dice «{cabecera.get('proyecto')}»")
    if not cabecera.get("proyecto"):
        errores.append("falta «proyecto:» al inicio: sin él no se sabe de quién son los acuerdos")
    for a in acuerdos:
        nombre = a.get("id") or f"línea {a['linea']}"
        faltan = [c for c in OBLIGATORIOS if not tiene(a, c)]
        if faltan:
            errores.append(f"{nombre}: falta {', '.join(faltan)}")
        if a.get("id"):
            if not re.fullmatch(r"ACU-\d{3,}", a["id"]):
                errores.append(f"{nombre}: el id va como ACU-007")
            if a["id"] in por_id:
                errores.append(f"{nombre}: el id está dos veces")
            por_id.setdefault(a["id"], a)
        if tiene(a, "estado") and a["estado"] not in ("vigente", "reemplazado"):
            errores.append(f"{nombre}: estado «{a['estado']}»; solo existe vigente o reemplazado")
        if tiene(a, "proyecto") and a["proyecto"] != cabecera.get("proyecto"):
            errores.append(f"{nombre}: es de otro proyecto ({a['proyecto']})")
        if tiene(a, "fuente") and not respuesta.fecha(a["fuente"])[0]:
            errores.append(f"{nombre}: la fuente no trae fecha, así que nadie puede buscar el mensaje")
        if antes and a.get("id") not in conocidos:
            partes = [x for x in a.get("fuente", "").split("·") if x.strip()]
            if not tiene(a, "cita") or len(partes) < 4 or not respuesta.fecha(a.get("fuente"))[1]:
                errores.append(f"{nombre}: es nuevo y no trae su mensaje. La fuente lleva medio · chat o asunto · persona · fecha con hora, y hace falta la cita")
        if a.get("estado") == "vigente":
            if not tiene(a, "cita"):
                avisos.append(f"{nombre}: sin cita literal; si alguien lo discute, habrá que buscar el mensaje otra vez")
            if tiene(a, "condicion"):
                avisos.append(f"{nombre}: vale solo con una condición. Comprueba si ya cambió: {a['condicion'][:120]}")
        vistos = []
        respuesta.tapar({k: v for k, v in a.items() if isinstance(v, str)}, nombre, vistos)
        errores += [f"{x}; un acuerdo no guarda claves ni datos personales" for x in vistos]
    vigentes = [a for a in acuerdos if a.get("estado") == "vigente"]
    for i, a in enumerate(vigentes):
        for b in vigentes[i + 1:]:
            if chocan(a, b):
                errores.append(f"{a.get('id')} y {b.get('id')}: los dos están vigentes para «{a.get('clave')}» en el mismo lugar")
    sucesor = {a["reemplaza"]: a.get("id") for a in acuerdos if tiene(a, "reemplaza")}
    for viejo, nuevo in sucesor.items():
        if viejo not in por_id:
            errores.append(f"{nuevo}: reemplaza a {viejo}, que no está en el archivo. ¿Se borró?")
        elif por_id[viejo].get("estado") == "vigente":
            errores.append(f"{viejo}: sigue vigente y {nuevo} dice que lo reemplaza")
    for a in acuerdos:
        siguiente = a.get("reemplazado_por") if tiene(a, "reemplazado_por") else sucesor.get(a.get("id"))
        if a.get("estado") == "reemplazado" and siguiente not in por_id:
            errores.append(f"{a.get('id')}: está reemplazado y no se sabe por cuál")
    for viejo in antes or []:
        ahora = por_id.get(viejo.get("id"))
        if ahora is None:
            errores.append(f"{viejo.get('id')}: estaba antes y se borró. Se marca reemplazado, no se quita")
            continue
        cambios = [k for k in dict.fromkeys([*viejo, *ahora]) if k not in CAMBIAN | {"linea"} and viejo.get(k) != ahora.get(k)]
        if cambios:
            errores.append(f"{viejo['id']}: se reescribió {', '.join(cambios)}. Déjalo como estaba y crea uno nuevo que lo reemplace")
        if viejo.get("estado") == "reemplazado" and ahora.get("estado") == "vigente":
            errores.append(f"{viejo['id']}: volvió a vigente. Crea uno nuevo con ese valor")
    return errores, avisos, vigentes


def resumen(cabecera, vigentes):
    celda = lambda x: str(x or "").replace("|", "\\|") or "-"
    filas = [f"| {celda(a.get('id'))} | {celda(a.get('clave'))} | {celda(a.get('alcance'))} | {celda(a.get('ambiente'))} | {celda(a.get('valor'))} | "
             f"{celda(a.get('condicion'))} |" for a in vigentes]
    return "\n".join([f"## Acuerdos vigentes de {cabecera.get('proyecto')}", "",
                      "Copia de `acuerdos.yaml`. Se cambia allá, no aquí.", "",
                      "| Id | Qué | Pieza | Ambiente | Valor | Condición |", "|---|---|---|---|---|---|", *filas])


def main():
    for salida in (sys.stdout, sys.stderr):
        if hasattr(salida, "reconfigure"):
            salida.reconfigure(encoding="utf-8", errors="replace")
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("accion", choices=("revisar", "resumen"))
    a.add_argument("archivo")
    a.add_argument("--antes", metavar="COPIA", help="el archivo como estaba, para ver que nada se borró")
    p = a.parse_args()
    try:
        cabecera, acuerdos = leer(p.archivo)
        cabecera_antes, antes = leer(p.antes) if p.antes else (None, None)
    except Ilegible as error:
        print(f"No se puede leer: {error}.", file=sys.stderr)
        return 2
    errores, avisos, vigentes = revisar(cabecera, acuerdos, antes, cabecera_antes)
    if p.accion == "resumen" and not errores:
        print(resumen(cabecera, vigentes))
        return 0
    numeros = [int(x["id"][4:]) for x in acuerdos if re.fullmatch(r"ACU-\d+", x.get("id", ""))]
    print(f"{cabecera.get('proyecto') or 'sin proyecto'}: {len(acuerdos)} acuerdos, {len(vigentes)} vigentes. Siguiente id: ACU-{max(numeros, default=0) + 1:03d}")
    for titulo, lista in (("ERRORES", errores), ("TEN EN CUENTA", avisos)):
        if lista:
            print(f"\n{titulo}\n" + "\n".join(f"- {x}" for x in lista))
    return 1 if errores else 0


if __name__ == "__main__":
    sys.exit(main())
