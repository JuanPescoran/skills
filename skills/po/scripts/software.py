#!/usr/bin/env python3
"""Dice qué sale en las listas de software de la empresa. Lee las listas donde están y no guarda copia.

  python software.py "OpenTelemetry" "Next.js" --aprobado "Approved Software List.xlsx" --prohibido "Banned Software.xlsx"

Acepta .xlsx y .csv, sin instalar nada. Un nombre que solo se parece no cuenta como aprobado.
Sale con 0 si todo está aprobado sin condiciones, 1 si hay algo que mirar y 2 si no se puede leer una lista."""
import argparse
import csv
import io
import pathlib
import re
import sys
import unicodedata
import xml.etree.ElementTree as ET
import zipfile

MAXIMO = 30_000_000
COLUMNAS = {"nombre": ("product", "title", "producto", "software", "nombre"), "decision": ("decision", "decisión", "status", "estado"),
            "alternativa": ("alternative", "alternativa")}
APRUEBA = re.compile(r"\W*(approved|aprobad[oa]|yes|s[ií])\b", re.I)
SIMPLE = re.compile(r"\W*(approved|aprobad[oa]|yes|s[ií])( for use)?[\s.!]*", re.I)
EN_DUDA = re.compile(r"\b(pending|until|expired|revoked|rejected|denied|withdrawn|pendiente|vencid[oa]|revocad[oa]|rechazad[oa])\b", re.I)
VERSION = re.compile(r"[\s_-]v?(\d+(?:\.\d+)*)(?:\.x|\+)?\s*$", re.I)
GENERICAS = {"any", "software", "softwares", "app", "apps", "tool", "tools", "the", "for", "free", "cualquier"}


class Ilegible(Exception):
    pass


def partir(texto):
    """El nombre en trozos, sin tildes ni signos, y su versión aparte. «NextJS v15.2» y «Next.js 15.2» dan lo mismo."""
    texto = unicodedata.normalize("NFKD", str(texto or "")).encode("ascii", "ignore").decode().lower().strip()
    v = VERSION.search(texto)
    if v:
        texto = texto[:v.start()]
    return [x for x in re.split(r"[^a-z0-9+#]+", re.sub(r"\.(?=[a-z])", "", texto)) if x], tuple(v[1].split(".")) if v else ()


def de(nodo, nombre):
    """Los elementos con ese nombre. Excel los escribe con un prefijo que cambia según el formato."""
    return (x for x in nodo.iter() if x.tag.rsplit("}", 1)[-1] == nombre)


def junta(nodo):
    return "".join(t.text or "" for t in de(nodo, "t"))


def hojas(ruta):
    """Las filas de cada hoja del libro. Se leen todas: un nombre puede estar en la segunda."""
    with zipfile.ZipFile(ruta) as z:
        if sum(i.file_size for i in z.infolist()) > MAXIMO:
            raise Ilegible("es demasiado grande para ser una lista")
        nombres = sorted((n for n in z.namelist() if re.fullmatch(r"xl/worksheets/sheet\d+\.xml", n)), key=lambda n: int(re.search(r"\d+", n)[0]))
        textos = z.read("xl/sharedStrings.xml") if "xl/sharedStrings.xml" in z.namelist() else b""
        cuerpos = [z.read(n) for n in nombres]
    if not cuerpos:
        raise Ilegible("no trae ninguna hoja")
    if any(b"<!DOCTYPE" in x for x in (textos, *cuerpos)):
        raise Ilegible("trae definiciones que una hoja normal no lleva")
    comunes = [junta(si) for si in de(ET.fromstring(textos), "si")] if textos else []
    return [filas_de(ET.fromstring(cuerpo), comunes) for cuerpo in cuerpos]


def filas_de(raiz, comunes):
    filas = []
    for fila in de(raiz, "row"):
        celdas = {}
        for n, c in enumerate(de(fila, "c")):
            letras = re.match(r"[A-Z]+", c.get("r") or "")
            col = sum((ord(x) - 64) * 26 ** i for i, x in enumerate(reversed(letras[0]))) - 1 if letras else n
            v = next(de(c, "v"), None)
            dato = v.text if v is not None and v.text else ""
            celdas[col] = comunes[int(dato)] if dato and c.get("t") == "s" else dato or junta(c)
        filas.append([str(celdas.get(i) or "").strip() for i in range(max(celdas, default=-1) + 1)])
    return filas


def texto_plano(crudo):
    if len(crudo) > MAXIMO:
        raise Ilegible("es demasiado grande para ser una lista")
    if crudo[:4] == b"\xd0\xcf\x11\xe0":
        raise Ilegible("está protegida o es un .xls antiguo. No busques cómo abrirla: pide una copia en .xlsx o .csv")
    if crudo[:2] in (b"\xff\xfe", b"\xfe\xff"):
        texto = crudo.decode("utf-16")
    else:
        try:
            texto = crudo.decode("utf-8-sig")
        except UnicodeDecodeError:
            texto = crudo.decode("cp1252")  # así guarda el CSV un Excel en español
    separa = max(",;\t", key=texto[:4000].count)
    return [[x.strip() for x in f] for f in csv.reader(io.StringIO(texto), delimiter=separa)]


def leer(ruta):
    """Lista de {nombre, decision, alternativa} y las hojas donde no se encontró la columna del nombre."""
    ruta = pathlib.Path(ruta)
    try:
        libro = hojas(ruta) if zipfile.is_zipfile(ruta) else [texto_plano(ruta.read_bytes())]
    except (OSError, UnicodeDecodeError, zipfile.BadZipFile, ET.ParseError, ValueError, TypeError, IndexError, RuntimeError, csv.Error) as error:
        raise Ilegible(f"no se puede leer ({type(error).__name__})") from None
    lista, sin_leer, vacia = [], [], True
    for n, filas in enumerate(libro, 1):
        filas = [f for f in filas if any(f)]
        if not filas:
            continue
        vacia = False
        # El encabezado puede venir debajo de un título.
        for i, fila in enumerate(filas[:10]):
            cabeza = [x.lower() for x in fila]
            lugar = {k: next((cabeza.index(x) for x in nombres if x in cabeza), None) for k, nombres in COLUMNAS.items()}
            if lugar["nombre"] is not None:
                toma = lambda f, k, lugar=lugar: f[lugar[k]] if lugar[k] is not None and lugar[k] < len(f) else ""
                lista += [{k: toma(f, k) for k in COLUMNAS} for f in filas[i + 1:] if toma(f, "nombre")]
                break
        else:
            sin_leer.append(n)
    if vacia:
        raise Ilegible("está vacía")
    if not lista:
        raise Ilegible("no encuentro la columna con el nombre del producto, o no tiene filas")
    return lista, sin_leer


def compara(pedido, nombre):
    """2 si es el mismo, 1 si se parece o es otra versión, 0 si no."""
    (a, va), (b, vb) = partir(pedido), partir(nombre)
    if not a or not b:
        return 0
    if a == b or "".join(a) == "".join(b):
        # «Java 17» en la lista no dice nada de Java 8, ni de «Java» a secas.
        return 2 if not vb or va[:len(vb)] == vb else 1
    propias = set(b) - GENERICAS
    if set(a) <= set(b) and any(len(x) > 2 for x in a) or propias and propias <= set(a) and any(len(x) > 2 for x in propias):
        return 1
    # «Any Torrent Software» prohibe toda una clase: basta con que el nombre la contenga.
    return int(nombre.lower().startswith("any ") and any(len(x) > 4 and x in "".join(a) for x in propias))


def estado(pedido, aprobados, prohibidos):
    buscar = lambda lista, nivel: [x for x in lista if compara(pedido, x["nombre"]) == nivel]
    if malos := buscar(prohibidos, 2):
        otra = next((x["alternativa"] for x in malos if x["alternativa"] and x["alternativa"].lower() != "none"), "")
        return "PROHIBIDO", "está en la lista de prohibidos y no admite excepción" + (f". La lista propone {otra}" if otra else "")
    cerca = [f"{x['nombre']} (prohibido)" for x in buscar(prohibidos, 1)]
    iguales = buscar(aprobados, 2)
    if cerca and iguales:
        return "POR CONSULTAR", f"sale aprobado, pero se parece a {', '.join(cerca)}"
    if iguales:
        dichos = list(dict.fromkeys(x["decision"] for x in iguales))
        if any(not APRUEBA.match(d) or EN_DUDA.search(d) for d in dichos):
            return "POR CONSULTAR", "figura en la lista, pero la decisión dice: " + (" / ".join(d for d in dichos if d) or "nada")
        if condiciones := [d for d in dichos if not SIMPLE.fullmatch(d)]:
            return "CON CONDICIÓN", " ".join(" / ".join(condiciones).split())[:300]
        return "APROBADO", "sin condiciones en la lista"
    cerca += [x["nombre"] for x in buscar(aprobados, 1)]
    if cerca:
        return "POR CONSULTAR", f"no figura con ese nombre y versión. Se parece a: {', '.join(list(dict.fromkeys(cerca))[:5])}. Confirma si es el mismo"
    return "POR CONSULTAR", "no figura en ninguna lista. No estar prohibido no es estar aprobado"


def main():
    for salida in (sys.stdout, sys.stderr):
        if hasattr(salida, "reconfigure"):
            salida.reconfigure(encoding="utf-8", errors="replace")
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("software", nargs="+", help="cada nombre entre comillas")
    a.add_argument("--aprobado", required=True, help="la lista de software aprobado")
    a.add_argument("--prohibido", required=True, help="la lista de software prohibido")
    p = a.parse_args()
    listas = []
    for ruta in (p.aprobado, p.prohibido):
        try:
            lista, sin_leer = leer(ruta)
            listas.append(lista)
            if sin_leer:
                print(f"OJO: en {pathlib.Path(ruta).name} no se pudo usar la hoja {', '.join(map(str, sin_leer))}. Míralas tú.")
        except Ilegible as error:
            print(f"{ruta}: {error}.", file=sys.stderr)
            return 2
    vistos = [(x, *estado(x, *listas)) for x in p.software]
    for nombre, cual, detalle in vistos:
        print(f"{nombre} | {cual} | {detalle}")
    return int(any(cual != "APROBADO" for _, cual, _ in vistos))


if __name__ == "__main__":
    sys.exit(main())
