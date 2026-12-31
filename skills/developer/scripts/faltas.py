"""Qué deja el código peor: cada revisión mira una cosa y devuelve sus faltas, con lo que se hace en su lugar.

`clave` nombra la falta sin decir la línea, para reconocerla después de otros cambios. `peso` dice cuánta es: si crece, es nueva.
"""
import collections
import pathlib
import posixpath
import re

from lee_js import EMPIEZA_FRASE

CAMINOS, LINEAS, HONDO, ARCHIVO = 10, 60, 3, 300
CON_NUCLEO = 6
NUCLEO = re.compile(r"(^|/)(reglas|dominio|domain|nucleo|core)(/|\.\w+$)")
Falta = collections.namedtuple("Falta", "tipo clave peso texto arreglo")


def corto(ruta):
    return pathlib.PurePosixPath(ruta).name


# --- una función o un archivo que ya no se sigue ---------------------------------

def enredo(repo):
    for f in todas(repo):
        nombre = f.nombre or "la función"
        if f.caminos > CAMINOS:
            yield Falta("enredo", f"{corto(f.ruta)}:{f.nombre}", f.caminos, f"{f.ruta}:{f.linea} {nombre} junta {f.caminos} caminos",
                        "Saca a su propia función cada parte que se pueda nombrar, o cambia el condicional por una tabla")
        if f.lineas > LINEAS or f.hondo > HONDO:
            yield Falta("larga", f"{corto(f.ruta)}:{f.nombre}", max(f.lineas, f.hondo * 20), f"{f.ruta}:{f.linea} {nombre} tiene {f.lineas} líneas y {f.hondo} niveles",
                        "Los casos raros salen al principio y lo demás se parte por lo que hace")


def grande(repo):
    for ruta in repo.fuente(True):
        lineas = repo.leer(ruta).count("\n")
        if lineas > ARCHIVO:
            yield Falta("grande", corto(ruta), lineas, f"{ruta} tiene {lineas} líneas", "Di de qué trata en una frase sin «y». Si no puedes, son dos archivos")


def todas(repo):
    return (f for r in repo.fuente(True) for f in repo.funciones(r))


# --- un caso que se decide en varios lados ----------------------------------------

NO_ES_CASO = {"string", "number", "object", "function", "undefined", "boolean", "bigint", "symbol", "", "GET", "POST", "PUT", "PATCH", "DELETE",
              "HEAD", "OPTIONS", "__main__", "production", "development", "test", "true", "false", "null"}
EN_CONSULTA = re.compile(r"(?:=|<>|!=)\s*'([\w-]+)'|\bIN\s*\(((?:\s*'[\w-]+'\s*,?)+)\)", re.I)
SQL = re.compile(r"\b(SELECT\s.+\sFROM|INSERT\s+(OR\s+\w+\s+)?INTO|UPDATE\s+\w+\s+SET|DELETE\s+FROM|CREATE\s+TABLE)\b", re.S)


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


# --- lo mismo escrito dos veces ---------------------------------------------------

COMUNES = {"200", "201", "202", "204", "301", "302", "303", "304", "307", "308", "400", "401", "403", "404", "405", "409", "410", "413", "415",
           "422", "429", "500", "502", "503", "504", "1000", "1024", "100"}


def se_repite(texto):
    """Textos que, si cambian en un lado, tienen que cambiar en el otro: rutas, consultas y frases."""
    return len(texto) >= 6 and (re.fullmatch(r"/[\w-]+(/[\w:-]*)*", texto) or SQL.search(texto) or len(re.findall(r"[a-záéíóúñ]{2,}", texto, re.I)) >= 4 and "<" not in texto)


def tiene_nombre(piezas, i):
    """`const ESPERA_MS = 5000` ya dice qué es: que otro archivo use el mismo número puede ser casualidad."""
    return i > 1 and piezas[i - 1].texto == "=" and bool(re.fullmatch(r"[A-Z][A-Z0-9_]+", piezas[i - 2].texto))


def textos_y_numeros(repo, ruta):
    """Lo que se escribe a mano en un archivo. Los nombres de lo que importa no cuentan."""
    piezas = repo.piezas(ruta)
    for i, p in enumerate(piezas):
        texto = re.sub(r"\s+", " ", p.texto).strip()
        if p.tipo == "num" and es_numero_suelto(texto) and not tiene_nombre(piezas, i):
            yield texto.replace("_", "")
        elif p.tipo == "texto" and se_repite(texto) and not se_importa(piezas, i):
            yield texto


def es_numero_suelto(texto):
    return bool(re.fullmatch(r"\d[\d_]{2,}", texto)) and texto.replace("_", "") not in COMUNES


def se_importa(piezas, i):
    return bool({p.texto for p in piezas[max(i - 2, 0):i]} & {"from", "import", "require"})


def repetido(repo):
    donde = collections.defaultdict(set)
    for ruta in repo.fuente(True):
        for texto in textos_y_numeros(repo, ruta):
            donde[texto].add(ruta)
    for texto, rutas in sorted(donde.items()):
        if len(rutas) > 1:
            yield Falta("repetido", texto[:60], len(rutas), f"«{texto[:60]}» está en {', '.join(sorted(rutas))}",
                        "Se define una vez, con nombre, y los demás lo importan. Si el número coincide por casualidad, cada uno lleva su nombre")


VENTANA, CUERPO = 50, 40


def copia(repo):
    """Trozos iguales de código en dos sitios, o dos funciones con el mismo cuerpo y otros nombres."""
    vistos, dichas = {}, set()
    for f in todas(repo):
        for trozo in trozos(f):
            otra = vistos.setdefault(trozo, f)
            par = tuple(sorted((corto(x.ruta), x.nombre, x.linea) for x in (f, otra)))
            if otra is not f and par not in dichas and not contiene(f, otra):
                dichas.add(par)
                yield Falta("copia", "+".join(f"{r}:{n}" for r, n, _ in par), 1, f"{otra.ruta}:{otra.linea} y {f.ruta}:{f.linea} son lo mismo", "Una sola función, y las dos partes la llaman")


def trozos(f):
    """Cada ventana de piezas seguidas, y el cuerpo entero con los nombres tapados."""
    cuerpo = [p.texto for p in f.piezas]
    yield from (tuple(cuerpo[i:i + VENTANA]) for i in range(len(cuerpo) - VENTANA + 1))
    if len(cuerpo) >= CUERPO:
        yield tuple("·" if p.tipo == "id" and p.texto not in EMPIEZA_FRASE else p.texto for p in f.piezas)


def contiene(a, b):
    """Una está dentro de la otra."""
    (de, hasta), (desde, fin) = [(x.linea, x.piezas[-1].linea) for x in (a, b)]
    return a.ruta == b.ruta and (de <= desde <= hasta or desde <= de <= fin)


def suelta(repo):
    usos = collections.Counter(p.texto for r in repo.fuente(True) for p in repo.piezas(r) if p.tipo == "id")
    otros = repo.todo([r for r in repo.textos if r not in set(repo.fuente(True))])
    for f in todas(repo):
        if f.publica and f.nombre and usos[f.nombre] == 1 and f.nombre != "main":
            quien = "solo la usa una prueba" if re.search(rf"\b{re.escape(f.nombre)}\b", otros) else "nadie la usa"
            yield Falta("suelta", f"{corto(f.ruta)}:{f.nombre}", 1, f"{f.ruta}:{f.linea} {f.nombre}: {quien}", "Bórrala, o deja de ofrecerla hacia afuera")


# --- cada cosa en su sitio --------------------------------------------------------

IMPURO_JS = re.compile(r"\bDate\.now\(|\bnew Date\(\)|\bMath\.random\(|\bprocess\.|\bfetch\(|\bconsole\.")
IMPURO_PY = re.compile(r"datetime\.now\(|\btime\.time\(|\bos\.environ|\bopen\(|\brandom\.")
FUERA_JS = re.compile(r"^\s*(?:import|export)\s+[^;'\"]*?from\s+['\"]([^'\"]+)['\"]", re.M)
DE_FUERA = re.compile(r"^node:(?!crypto|url|assert)|sqlite|^pg$|express|fastify|hono|axios|undici|react")
FUERA_PY = re.compile(r"^\s*(?:from|import)\s+(sqlite3|requests|httpx|flask|fastapi|django|sqlalchemy|os|subprocess|socket|random)\b", re.M)
PANTALLA = re.compile(r"</?(div|main|form|table|section|html|body|button|ul|p)\b", re.I)
CALLA = re.compile(r"\bas unknown as\b|\bas any\b|:\s*any\b|<any>|@ts-ignore|@ts-expect-error|# type: ignore|# noqa|(?:JSON\.parse\([^;\n]*\)|\.json\(\))\)?\s+as\s+(?!unknown)\w+")


def nucleo(repo):
    fuente = repo.fuente()
    suyos = [r for r in fuente if NUCLEO.search(r)]
    if not suyos and len(fuente) >= CON_NUCLEO:
        yield Falta("nucleo", "no hay", 1, "Las reglas del negocio no tienen su carpeta", "Pásalas a una (reglas/, dominio/): reciben datos y devuelven una decisión")
    for ruta in suyos:
        texto = repo.leer(ruta)
        for m in lo_ajeno(ruta, texto):
            yield Falta("nucleo", f"{corto(ruta)}:{m[0].strip()[:40]}", 1, f"{ruta}:{linea(texto, m)} una regla usa «{m[0].strip()[-50:]}»", "La hora, el azar, los datos y el entorno le llegan como dato")


def lo_ajeno(ruta, texto):
    """Lo que una regla no debería conocer: el reloj, el azar, la base, la red o un archivo de otra carpeta."""
    if ruta.endswith(".py"):
        yield from [*IMPURO_PY.finditer(texto), *FUERA_PY.finditer(texto)]
        return
    yield from IMPURO_JS.finditer(texto)
    for m in FUERA_JS.finditer(texto):
        de_otra_carpeta = m[1].startswith(".") and not NUCLEO.search(posixpath.normpath(posixpath.join(posixpath.dirname(ruta), m[1])))
        if de_otra_carpeta or DE_FUERA.search(m[1]):
            yield m


ES_DE_DATOS = re.compile(r"(^|/)(datos|db|database|base|store|almacen|repositor\w*|dao|sql|persisten\w*)(/|\.\w+$)|repositor", re.I)


def consulta(repo):
    """Las consultas viven en una carpeta o un archivo, y nunca junto a la pantalla."""
    con = {r: n for r in repo.fuente() if (n := sum(bool(SQL.search(t)) for t in textos(repo, r)))}
    casa = donde_hay_mas(con)
    for ruta, n in con.items():
        if any(PANTALLA.search(t) for t in textos(repo, ruta)):
            donde = "también arma la pantalla"
        elif carpeta(ruta) != casa and not ES_DE_DATOS.search(ruta):
            donde = f"las demás consultas están en {casa}"
        else:
            continue
        yield Falta("consulta", corto(ruta), n, f"{ruta} habla con la base; {donde}", "La consulta va con las otras y este archivo la llama por su nombre")


def donde_hay_mas(con):
    por_carpeta = collections.Counter()
    for ruta, n in con.items():
        por_carpeta[carpeta(ruta)] += n
    return por_carpeta.most_common(1)[0][0] if por_carpeta else ""


def textos(repo, ruta):
    return (p.texto for p in repo.piezas(ruta) if p.tipo == "texto")


def carpeta(ruta):
    return str(pathlib.PurePosixPath(ruta).parent)


def calla(repo):
    for ruta in repo.fuente(True):
        texto = repo.leer(ruta)
        halladas = list(CALLA.finditer(texto))
        if halladas:
            yield Falta("calla", corto(ruta), len(halladas), f"{ruta}:{linea(texto, halladas[0])} calla al compilador {len(halladas)} vez(es): «{halladas[0][0].strip()[:50]}»",
                        "Una función en la entrada comprueba el dato y devuelve su tipo. Afirmarlo no lo comprueba")


def linea(texto, m):
    return texto.count("\n", 0, m.start() + len(m[0]) - len(m[0].lstrip())) + 1


DATO = "url|correo|email|telefono|monto|precio|importe|moneda|direccion|fecha|horario|zona"
CON_REGLA = re.compile(rf"\w*({DATO})\w*\s*\??\s*:\s*(?:string|number|str|int|float)\b", re.I)


def valor(repo):
    """Un dato con reglas propias que viaja como texto suelto por varias funciones."""
    donde = collections.defaultdict(set)
    for f in todas(repo):
        for nombre in CON_REGLA.findall(f.recibe):
            donde[nombre.lower()].add((f.ruta, f.linea))
    for nombre, sitios in sorted(donde.items()):
        rutas = sorted({r for r, _ in sitios})
        if len(sitios) > 2 and len(rutas) > 1:
            yield Falta("valor", nombre, len(sitios), f"«{nombre}» viaja como texto o número por {len(sitios)} funciones de {', '.join(rutas)}",
                        "Dale su tipo, con una sola función que lo crea y rechaza el que no sirve")


REVISAN = (enredo, grande, casos, repetido, copia, suelta, nucleo, consulta, calla, valor)


def faltas(repo):
    return [x for revisa in REVISAN for x in revisa(repo)]
