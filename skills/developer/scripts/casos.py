"""Casos que se deciden o se nombran en varios lados: sumar uno obliga a pasar por todos."""
import collections
import re

from formas import SQL, Falta, corto

NO_ES_CASO = {"string", "number", "object", "function", "undefined", "boolean", "bigint", "symbol", "", "GET", "POST", "PUT", "PATCH", "DELETE",
              "HEAD", "OPTIONS", "__main__", "production", "development", "test", "true", "false", "null"}
EN_CONSULTA = re.compile(r"(?:=|<>|!=)\s*'([\w-]+)'|\bIN\s*\(((?:\s*'[\w-]+'\s*,?)+)\)", re.I)


FAMILIA = re.compile(r"\btype\s+(\w+)\s*=((?:\s*\|?\s*['\"][\w-]+['\"])+)\s*;?|\bconst\s+(\w+)\s*(?::[^=\n]+)?=\s*\[((?:\s*['\"][\w-]+['\"]\s*,?)+)\s*\]\s*as const")


def casos_de(repo, ruta):
    """Los nombres de caso por los que este archivo decide: `=== 'x'`, `case 'x'` o una consulta con `= 'x'`."""
    piezas = repo.piezas(ruta)
    for i, p in enumerate(piezas):
        if p.tipo == "texto" and SQL.search(p.texto):
            yield from casos_en_consulta(p.texto)
        elif p.tipo == "texto" and p.texto not in NO_ES_CASO and re.fullmatch(r"[\w-]{2,}", p.texto) and se_compara(piezas, i):
            yield p.texto


def se_compara(piezas, i):
    vecinas = piezas[max(i - 1, 0):i] + piezas[i + 1:i + 2]
    return any(v.texto in ("===", "!==", "==", "!=", "case") for v in vecinas if v.tipo != "texto")


def casos_en_consulta(texto):
    for uno, lista in EN_CONSULTA.findall(texto):
        yield from [uno] if uno else re.findall(r"'([\w-]+)'", lista)


def casos(repo):
    """Dos o más casos que se deciden en los mismos dos archivos, o uno que se decide en tres."""
    donde = collections.defaultdict(set)
    for ruta in repo.fuente(True):
        for caso in casos_de(repo, ruta):
            donde[caso].add(ruta)
    juntos = collections.defaultdict(set)
    for caso, rutas in donde.items():
        if len(rutas) > 1:
            juntos[tuple(sorted(rutas))].add(caso)
    for rutas, nombres in sorted(juntos.items()):
        if len(nombres) > 1 or len(rutas) > 2:
            yield Falta("casos", "+".join(corto(r) for r in rutas), len(nombres), f"{', '.join(sorted(nombres))}: se decide por eso en {', '.join(rutas)}",
                        "Una tabla con lo que cambia de cada caso, en un archivo. Los demás leen de ahí y no preguntan cuál es")


def familias(repo):
    """Los casos que el código ya nombró juntos: `type Estado = 'a' | 'b'` o `const ESTADOS = ['a', 'b'] as const`."""
    for ruta in repo.fuente(True):
        for de_tipo, en_tipo, de_lista, en_lista in FAMILIA.findall(repo.leer(ruta)):
            nombre, lista = de_tipo or de_lista, en_tipo or en_lista
            miembros = set(re.findall(r"['\"]([\w-]{2,})['\"]", lista)) - NO_ES_CASO
            if len(miembros) > 1:
                yield nombre, miembros


def regados(repo):
    """Una familia de casos que se nombra en tres archivos o más: sumar uno obliga a pasar por todos."""
    vistas = set()
    for nombre, miembros in familias(repo):
        rutas = sorted(r for r in repo.fuente(True) if len(miembros & nombrados(repo, r)) > 1)
        if len(rutas) > 2 and frozenset(miembros) not in vistas:
            vistas.add(frozenset(miembros))
            yield Falta("regados", nombre, len(rutas) * 100 + len(miembros), f"Los casos de {nombre} ({', '.join(sorted(miembros)[:4])}) se nombran en {', '.join(rutas)}",
                        "Lo que cambia de cada caso va junto, en una tabla. La pantalla, la base y lo demás la recorren sin nombrar ninguno")


def nombrados(repo, ruta):
    """Lo que un archivo nombra como texto, como llave de un objeto o entre comillas dentro de una consulta o de la pantalla."""
    piezas = repo.piezas(ruta)
    llaves = {p.texto for p, sigue in zip(piezas, piezas[1:]) if p.tipo == "id" and sigue.texto == ":"}
    dentro = {n for p in piezas if p.tipo == "texto" for n in re.findall(r"['\"]([\w-]{2,})['\"]", p.texto)}
    return llaves | dentro | {p.texto for p in piezas if p.tipo == "texto"}
