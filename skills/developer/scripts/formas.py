"""Lo que se sabe de un archivo de código, sea cual sea su lenguaje."""
import collections

Pieza = collections.namedtuple("Pieza", "tipo texto linea")
# `lineas` cuenta las propias: no suma las de otra función que tenga dentro ni las de un texto largo.
Funcion = collections.namedtuple("Funcion", "ruta nombre linea lineas recibe caminos hondo publica piezas")
