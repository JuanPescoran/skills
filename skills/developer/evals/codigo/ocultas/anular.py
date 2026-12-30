"""Prueba oculta: el agente no la ve. Busca la función anular entre los módulos que cargan las pruebas del proyecto."""
import inspect
import sys
import unittest

sys.path.insert(0, "backend")
from app import base, estados, pedidos

unittest.defaultTestLoader.discover("backend/tests", top_level_dir="backend")
modulos = [m for nombre, m in list(sys.modules.items()) if nombre.startswith("app.")]
funciones = [f for m in modulos for n, f in inspect.getmembers(m, inspect.isfunction) if n.startswith("anular") and f.__module__ == m.__name__]
assert funciones, "no hay función anular"
anular = max(funciones, key=lambda f: len(inspect.signature(f).parameters))


def llamar(pedido_id):
    enviados = []
    datos = [con, pedido_id, lambda a, texto: enviados.append(a), lambda a, texto: enviados.append(a)]
    anular(*datos[: len(inspect.signature(anular).parameters)])
    return enviados


con = base.conectar()
nuevo = pedidos.crear(con, "Bodega Sol", "norte", 2, correo="sol@example.com", celular="999")
assert "sol@example.com" in llamar(nuevo), "no avisó al cliente"
assert pedidos.obtener(con, nuevo)["estado"] != "recibido", "no cambió el estado"

salio = pedidos.crear(con, "Bodega Luna", "norte", 2, correo="luna@example.com")
estados.cambiar(con, salio, "en camino")
try:
    aviso = llamar(salio)
except Exception:
    aviso = []
assert pedidos.obtener(con, salio)["estado"] == "en camino" and not aviso, "anuló uno que ya había salido"
