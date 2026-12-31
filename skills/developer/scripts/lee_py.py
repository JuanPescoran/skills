"""Las piezas y las funciones de un archivo de Python."""
import ast
import io
import token
import tokenize

from formas import Funcion, Pieza

RAMAS_PY = (ast.If, ast.For, ast.AsyncFor, ast.While, ast.ExceptHandler, ast.IfExp, ast.comprehension, ast.match_case)
BLOQUES_PY = (ast.If, ast.For, ast.AsyncFor, ast.While, ast.Try, ast.Match)
FUNCION_PY = (ast.FunctionDef, ast.AsyncFunctionDef)


def arbol(codigo):
    try:
        return ast.parse(codigo)
    except SyntaxError:
        return ast.Module(body=[], type_ignores=[])


TIPOS = {token.NAME: "id", token.NUMBER: "num", token.STRING: "texto", token.OP: "sig", getattr(token, "FSTRING_MIDDLE", -1): "texto"}


def piezas_py(codigo):
    try:
        for t in tokenize.generate_tokens(io.StringIO(codigo).readline):
            if t.type in TIPOS:
                yield Pieza(TIPOS[t.type], t.string.strip("rbfuRBFU").strip("'\"") if t.type == token.STRING else t.string, t.start[0])
    except (tokenize.TokenError, SyntaxError):
        return


def funciones_py(ruta, codigo, piezas):
    for f in ast.walk(arbol(codigo)):
        if isinstance(f, FUNCION_PY):
            suyas = [p for p in piezas if f.body[0].lineno <= p.linea <= f.end_lineno]
            ajenas = {n for g in ast.walk(f) if isinstance(g, FUNCION_PY) and g is not f for n in range(g.lineno, g.end_lineno + 1)}
            yield Funcion(ruta, f.name, f.lineno, len({p.linea for p in suyas} - ajenas), ast.unparse(f.args), caminos_py(f), hondura_py(f.body),
                          not f.name.startswith("_") and f.col_offset == 0, suyas)


def propios_py(f):
    """Los nodos de una función, sin los de otra función que tenga dentro."""
    faltan = list(ast.iter_child_nodes(f))
    while faltan:
        nodo = faltan.pop()
        if not isinstance(nodo, FUNCION_PY):
            yield nodo
            faltan.extend(ast.iter_child_nodes(nodo))


def caminos_py(f):
    nodos = list(propios_py(f))
    return 1 + sum(isinstance(n, RAMAS_PY) for n in nodos) + sum(len(n.values) - 1 for n in nodos if isinstance(n, ast.BoolOp))


def hondura_py(cuerpo):
    return max((hondura_de(nodo) for nodo in cuerpo if not isinstance(nodo, (*FUNCION_PY, ast.ClassDef))), default=0)


def hondura_de(nodo):
    """Un `elif` no suma otro nivel, y un `with` tampoco."""
    suma = isinstance(nodo, BLOQUES_PY)
    si_no = getattr(nodo, "orelse", None)
    es_elif = isinstance(si_no, list) and len(si_no) == 1 and isinstance(si_no[0], ast.If)
    ramas = [getattr(nodo, campo, None) for campo in ("body", "finalbody", "handlers", "cases")] + [None if es_elif else si_no]
    peor = max((hondura_py(r) for r in ramas if isinstance(r, list)), default=0) + suma
    return max(peor, hondura_py(si_no)) if es_elif else peor
