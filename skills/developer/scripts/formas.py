"""Lo que se sabe de un archivo de código, sea cual sea su lenguaje."""
import collections
import pathlib
import re

Pieza = collections.namedtuple("Pieza", "tipo texto linea")
# `lineas` cuenta las propias: no suma las de otra función que tenga dentro ni las de un texto largo.
Funcion = collections.namedtuple("Funcion", "ruta nombre linea lineas recibe caminos hondo publica piezas")
# `clave` nombra la falta sin decir la línea, para reconocerla después de otros cambios. `peso` dice cuánta es: si crece, es nueva.
Falta = collections.namedtuple("Falta", "tipo clave peso texto arreglo")
SQL = re.compile(r"\b(SELECT\s.+\sFROM|INSERT\s+(OR\s+\w+\s+)?INTO|UPDATE\s+\w+\s+SET|DELETE\s+FROM|CREATE\s+TABLE)\b", re.S)


def corto(ruta):
    return pathlib.PurePosixPath(ruta).name
