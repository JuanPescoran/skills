"""Las piezas y las funciones de un archivo de TypeScript o JavaScript, sin instalar nada.

Es una lectura aproximada: alcanza para saber dónde mirar.
"""
import re

from formas import Funcion, Pieza

PARTE_JS = re.compile(r"""
    (?P<nada>\s+|//[^\n]*|/\*.*?\*/)
  | (?P<texto>'(?:\\.|[^'\\\n])*'|"(?:\\.|[^"\\\n])*")
  | (?P<num>\d[\w.]*)
  | (?P<id>[A-Za-z_$\#@][\w$]*)
  | (?P<sig>=>|===|!==|==|!=|&&=?|\|\|=?|\?\?=?|\?\.(?!\d)|\.\.\.|[^\s\w])
""", re.X | re.S)
REGEX_JS = re.compile(r"/(?![/*])(?:\\.|\[(?:\\.|[^\]\\\n])*\]|[^/\\\n\[])+/[a-z]*")
ANTES_DE_REGEX = set("=(,:!&|?[{;") | {"return", "=>", "&&", "||", "??", None}
CIERRA = {"(": ")", "[": "]", "{": "}"}
ACABA_FRASE = {";", ",", ")", "]", "}"}
SIGUE_TIPO = {"|", "&", "<", ":", "is", "keyof", "extends"}
CONTROL = {"if", "for", "while", "switch", "catch", "with"}
MODIFICA = {"async", "static", "get", "set", "public", "private", "protected", "readonly", "override", "export", "default", "*"}
EMPIEZA_FRASE = {"export", "const", "let", "var", "function", "class", "import", "type", "interface", "return", "if", "for", "while",
                 "switch", "try", "throw", "async", "await", "enum"}


def piezas_js(codigo):
    """Las piezas del código, sin comentarios. El texto de una plantilla sale aparte de lo que va en `${ }`."""
    i, linea, llaves, antes = 0, 1, [], None
    while i < len(codigo):
        en_plantilla = bool(llaves) and llaves[-1] == 0
        if en_plantilla or codigo[i] == "`":
            pieza, i = de_plantilla(codigo, i, linea, llaves, en_plantilla)
        else:
            pieza, i = de_codigo(codigo, i, linea, llaves, antes)
        if pieza.tipo != "nada":
            antes = pieza.texto if pieza.tipo in ("sig", "id") else "valor"
            yield Pieza(pieza.tipo, pieza.texto, linea)
        linea += pieza.linea


def de_codigo(codigo, i, linea, llaves, antes):
    """La pieza que empieza en `i` y por dónde seguir. `linea` de la pieza es cuántos saltos trae."""
    regex = REGEX_JS.match(codigo, i) if codigo[i] == "/" and antes in ANTES_DE_REGEX else None
    if regex:
        return Pieza("regex", regex[0], 0), regex.end()
    m = PARTE_JS.match(codigo, i)
    if not m:
        return Pieza("sig", codigo[i], 0), i + 1
    texto = m[0]
    if llaves and texto in "{}":
        llaves[-1] += 1 if texto == "{" else -1
        if llaves[-1] == 0:
            return Pieza("sig", ")", 0), m.end()
    return Pieza(m.lastgroup, texto[1:-1] if m.lastgroup == "texto" else texto, texto.count("\n")), m.end()


def de_plantilla(codigo, i, linea, llaves, dentro):
    """El trozo de texto de una plantilla, hasta `${` o el cierre."""
    if not dentro:
        llaves.append(0)
        return Pieza("nada", "", 0), i + 1
    if codigo.startswith("${", i):
        llaves[-1] = 1
        return Pieza("sig", "(", 0), i + 2
    if codigo[i] == "`":
        llaves.pop()
        return Pieza("nada", "", 0), i + 1
    fin = re.compile(r"(?:\\.|(?!\$\{)[^`\\])+", re.S).match(codigo, i)
    return Pieza("texto", fin[0], fin[0].count("\n")), fin.end()


def pareja(piezas, i):
    """Dónde cierra lo que abre en `i`."""
    abre, cierra, hondo = piezas[i].texto, CIERRA[piezas[i].texto], 0
    for j in range(i, len(piezas)):
        if piezas[j].tipo == "sig":
            hondo += (piezas[j].texto == abre) - (piezas[j].texto == cierra)
            if not hondo:
                return j
    return len(piezas) - 1


def fin_del_tipo(piezas, i):
    """Después de «): Tipo», dónde está el `{` o el `=>` que sigue. None si no es una función."""
    falta_tipo = True
    while i < len(piezas):
        texto = piezas[i].texto
        if texto == "=>" or (texto == "{" and not falta_tipo):
            return i
        if texto in CIERRA:
            i, falta_tipo = pareja(piezas, i) + 1, False
        elif texto in ACABA_FRASE or texto == "=":
            return None
        else:
            i, falta_tipo = i + 1, texto in SIGUE_TIPO
    return None


def tipos_declarados(piezas):
    """Los índices que son una declaración de tipo: ahí no hay funciones."""
    son, i = set(), 0
    while i < len(piezas) - 2:
        if declara_tipo(piezas, i):
            fin = fin_de_frase(piezas, i + 2)
            son.update(range(i, fin))
            i = fin
        i += 1
    return son


def declara_tipo(piezas, i):
    if piezas[i].texto not in ("interface", "type") or piezas[i + 1].tipo != "id":
        return False
    return i == 0 or piezas[i - 1].texto in (";", "}", "export", "declare") or piezas[i - 1].linea < piezas[i].linea


def fin_de_frase(piezas, i):
    """Dónde acaba una frase, con o sin punto y coma."""
    while i < len(piezas):
        p = piezas[i]
        if p.tipo == "sig" and p.texto in CIERRA:
            i = pareja(piezas, i) + 1
        elif p.tipo == "sig" and p.texto in ACABA_FRASE or p.tipo == "id" and p.texto in EMPIEZA_FRASE and piezas[i - 1].linea < p.linea:
            return i
        else:
            i += 1
    return i


def nombre_antes(piezas, i):
    """El nombre de la función cuyos paréntesis abren en `i`, y si se ofrece hacia afuera."""
    j = retrocede(piezas, i - 1, {"async", "=", ":", "function", "*"}) if i and piezas[i - 1].texto != ">" else antes_de_los_genericos(piezas, i - 1)
    j = donde_se_declara(piezas, j)
    if j < 0 or piezas[j].tipo != "id" or piezas[j].texto in EMPIEZA_FRASE:
        return "", False
    inicio = retrocede(piezas, j - 1, MODIFICA | {"const", "let", "function"})
    return piezas[j].texto, any(p.texto == "export" for p in piezas[inicio + 1:j])


def retrocede(piezas, j, saltables):
    while j >= 0 and piezas[j].texto in saltables:
        j -= 1
    return j


def antes_de_los_genericos(piezas, j):
    """En «abrir<T extends X>(», el nombre está antes del `<`."""
    while j >= 0 and piezas[j].texto != "<":
        j -= 1
    return retrocede(piezas, j - 1, {"async", "=", ":", "function", "*"})


def donde_se_declara(piezas, j):
    """En «const abrir: Tipo = () =>», el nombre es lo que sigue a const y no el tipo."""
    for k in range(j, max(j - 12, 0), -1):
        if piezas[k].texto in ("const", "let"):
            return k + 1
        if piezas[k].tipo == "sig" and piezas[k].texto not in (":", "<", ">", "[", "]", "|", "."):
            break
    return j


def funciones_js(ruta, piezas):
    rangos = sorted({cuerpo: (abre, cierra, cuerpo, fin_del_cuerpo(piezas, cuerpo)) for abre, cierra, cuerpo in reversed(list(donde_hay_funciones(piezas)))}.values())
    for rango in rangos:
        dentro = [(abre, fin) for abre, _, _, fin in rangos if rango[2] < abre and fin <= rango[3]]
        yield funcion_js(ruta, piezas, rango, dentro)


def donde_hay_funciones(piezas):
    """Dónde abren los paréntesis, dónde cierran y dónde empieza el cuerpo de cada función."""
    tipos = tipos_declarados(piezas)
    for i, p in enumerate(piezas):
        if i in tipos or p.tipo != "sig":
            continue
        if p.texto == "=>" and piezas[i - 1].tipo == "id":
            yield i - 1, i - 1, i
        elif p.texto == "(":
            cierra = pareja(piezas, i)
            cuerpo = cuerpo_de(piezas, i, cierra)
            if cuerpo is not None:
                yield i, cierra, cuerpo


def cuerpo_de(piezas, abre, cierra):
    """El `{` o el `=>` que sigue a unos paréntesis, si son los de una función."""
    antes = piezas[abre - 1] if abre else Pieza("sig", "", 0)
    if cierra + 1 >= len(piezas) or antes.texto in CONTROL:
        return None
    sigue = cierra + 1
    donde = fin_del_tipo(piezas, sigue + 1) if piezas[sigue].texto == ":" else sigue
    if donde is None or piezas[donde].texto not in ("=>", "{"):
        return None
    tiene_nombre = antes.tipo == "id" or antes.texto == ">"
    return donde if piezas[donde].texto == "=>" or tiene_nombre else None


def fin_del_cuerpo(piezas, cuerpo):
    if piezas[cuerpo].texto == "{":
        return pareja(piezas, cuerpo)
    if cuerpo + 1 < len(piezas) and piezas[cuerpo + 1].texto == "{":
        return pareja(piezas, cuerpo + 1)
    return fin_de_frase(piezas, cuerpo + 1) - 1


def funcion_js(ruta, piezas, donde, dentro):
    abre, cierra, cuerpo, fin = donde
    nombre, publica = nombre_antes(piezas, abre)
    ajenas = {k for a, z in dentro for k in range(a, z + 1)}
    propias = [k for k in range(cuerpo, fin + 1) if k not in ajenas]
    recibe = " ".join(p.texto for p in piezas[abre:cierra + 1])
    return Funcion(ruta, nombre, piezas[abre].linea, len({piezas[k].linea for k in propias}), recibe,
                   1 + sum(es_camino(piezas, k) for k in propias), hondura(piezas, propias), publica, piezas[cuerpo:fin + 1])


def es_camino(piezas, k):
    p = piezas[k]
    if p.tipo == "id":
        return p.texto in ("if", "for", "while", "case", "catch") and piezas[k - 1].texto != "."
    if p.tipo != "sig":
        return False
    return p.texto in ("&&", "||", "??") or (p.texto == "?" and k + 1 < len(piezas) and piezas[k + 1].texto not in (":", ")", ",", "]"))


def hondura(piezas, propias):
    """Cuántos bloques de control quedan uno dentro de otro."""
    pila, peor = [], 0
    for k in propias:
        texto = piezas[k].texto
        if texto == "{" and piezas[k].tipo == "sig":
            pila.append(abre_control(piezas, k))
            peor = max(peor, sum(pila))
        elif texto == "}" and piezas[k].tipo == "sig" and pila:
            pila.pop()
    return peor


def abre_control(piezas, k):
    """Si el `{` de `k` es de un if, un bucle o un try. Un «else if» no suma otro nivel."""
    antes = piezas[k - 1].texto
    if antes != ")":
        return antes in ("try", "do", "finally", "catch")
    hondo = 0
    for j in range(k - 1, 0, -1):
        hondo += (piezas[j].texto == ")") - (piezas[j].texto == "(") if piezas[j].tipo == "sig" else 0
        if not hondo:
            return piezas[j - 1].texto in CONTROL and [p.texto for p in piezas[max(j - 2, 0):j]] != ["else", "if"]
    return False
