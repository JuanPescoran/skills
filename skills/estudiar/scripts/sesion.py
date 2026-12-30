"""Lleva el registro de estudio de un tema. No usa internet y solo escribe el archivo de registro.

Uso, en el orden de una sesión:
  python sesion.py nuevo registro.json --tema "Redes en Kubernetes" --para-que "Lo uso en el trabajo" --fecha-meta 2027-01-12
  python sesion.py examen registro.json examen.json            el formato del examen, sacado de su guía oficial
  python sesion.py meta registro.json 2027-03-01               cambia la fecha en que lo necesita, o «ninguna»
  python sesion.py hoy registro.json --minutos 45              qué toca repasar hoy, tres como máximo
  python sesion.py guardar registro.json casos.json            la clave, antes de mostrar el caso; pide mejorar las alternativas más débiles y repetir con --debiles 2,5
  python sesion.py mensaje registro.json mensaje.md            revisa lo que le vas a mandar y lo imprime listo; [[c01]] pone el caso y anota la hora, y [[otras_c01]] pone por qué no las otras
  python sesion.py reloj registro.json c01                     cuántos minutos lleva el caso, y la sesión
  python sesion.py pista registro.json c01                     anota que hubo ayuda
  python sesion.py terminar registro.json resultado.json       compara la respuesta con la clave y pone la fecha de repaso
  python sesion.py dejar registro.json c01                     lo dejó sin intentar: se guarda para otro día
  python sesion.py estado registro.json                        cómo va cada punto

assets/casos.ejemplo.json y assets/resultado.ejemplo.json muestran los formatos.
Sale con 0 si está bien y con 1 si falta algo, con lo que hay que corregir."""
import argparse
import contextlib
import datetime as dt
import difflib
import hashlib
import json
import math
import re
import sys
import unicodedata
from pathlib import Path
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from disco import Falta, cerrar, turno

TIPOS = {"sesion": "el caso con el que aprende", "cierre": "un caso nuevo, sin ayuda", "simulacro": "una pregunta con la forma del examen"}
SEGURIDAD = ("lo sé", "dudo", "a la suerte")
SIN_CLAVE = "no hay nada que mostrar: el caso no tiene clave guardada, ni es discutible con sus posturas"
MAX_HOY = 3          # propuesta: una semana sin estudiar no debe tumbar la sesión
CIERRES = 3          # propuesta: un caso solo predice mal el siguiente
SEGUIDOS = 2         # propuesta: casos de aprender antes de un cierre; si no, la sesión se acaba sin él
MARGEN_LARGO = 1.25  # la correcta no puede delatarse por ser la más larga
PAR_RELOJ = 6        # preguntas de cada lado para comparar con y sin reloj
TANDA = 4            # propuesta: preguntas que se escriben de una vez, y las que caben un día con repasos
POR_DEBIL = 4        # propuesta: de cada cuatro alternativas se mejora la más débil
SEGUNDOS = 3         # nadie lee un caso y lo contesta en menos
TOPE_CASO = 100      # propuesta: palabras tuyas junto al primer caso del día; después no va ninguna
TOPE_SIMULACRO = 40  # propuesta: lo mismo junto a un simulacro
TOPE_ABIERTO = 80    # propuesta: lo mismo mientras el caso espera respuesta
RAIZ = 6             # letras que se comparan, para que «restaurar» y «restauración» cuenten como lo mismo
SE_CORRE = {"sql", "python", "py", "js", "javascript", "ts", "typescript", "bash", "sh", "java", "go", "rust", "ruby", "php", "r"}
VACIAS = set("para toda todo todavi cuando desde hasta sobre entre porque cada esta este esto como sino pero algun alguna solo mismo misma otra otro ante despue tambie mientr tiene puede hace hacer donde aunque segun that with this from than they each have when will".split())
PARTES = {"definición": r"definici[oó]n", "ejemplo": r"ejemplos?", "cuándo se usa": r"cu[aá]ndo (?:se usan?|usarl[oa]s?|conviene)", "dónde vive": r"d[oó]nde viven?"}
DELATORES = re.compile(r"(?:^|[.!¡?\n])\W*(?:s[ií]\W+)?(?:exacto|exactamente|correcto|perfecto|muy bien|as[ií] es|eso (?:es|mismo))\b|\b(?:tienes raz[oó]n|buena (?:idea|observaci[oó]n|intuici[oó]n)|(?:vas|bien) encaminad[oa]|vas bien|buen camino|por ah[ií] va|no del todo|(?:cuidado|ojo) con|"
                       r"f[ií]jate|piensa en|la clave es que|justo (?:eso|lo que)|parte de la (?:decisi[oó]n|respuesta)|te (?:lo |la )?(?:resuelvo|regalo)|es lo que (?:este|el) caso)\b", re.I)
ES_UN_CASO = re.compile(r"¿[^?]*\b(qu[eé] har[ií]as|qu[eé] decides|qu[eé] eliges|qu[eé] cambi(?:as|ar[ií]as)|qu[eé] le (?:dices|contestas|respondes|dir[ií]as)|aceptas|c[oó]mo (?:lo )?(?:resolver|responder|actuar)[ií]as|(?:cu[aá]l|qu[eé]) (?:elegir|escoger|cambiar)[ií]as|what (?:would|should) (?:you|the team))\b[^?]*\?", re.I)
DICE_LA_LETRA = re.compile(r"\b(?:correcta|respuesta) (?:es|era|ser[ií]a)\b|\b(?:es|era) la [A-H]\b|\b(?:answer|correct one) is\b", re.I)
QUE_DECIRLE = re.compile(r"\b(?:qu[eé] le (?:dices|dir[ií]as|contestas|contestar[ií]as|respondes|responder[ií]as|escribes|mandas)|c[oó]mo (?:se lo|le) (?:dices|dir[ií]as|cuentas)|escribe lo que le|escr[ií]be(?:lo|selo)?\b[^.?!]{0,40}(?:mensaje|palabras))", re.I)
REPASA_LO_VISTO = re.compile(r"[«\"“][^»\"”\n]{18,}[»\"”]|\b(?:regla|te llevas|aprendiste|en resumen|la idea (?:es|de)|lo importante|lo clave|recuerda|sac[oó] una buena)\b", re.I)
OTRA_SIN_DATO = re.compile(r"\btampoco (?:sirve|basta|alcanza|conviene|funciona|usar[ií]a|har[ií]a|ser[ií]a|uses?|reemplaces?|cambies?|pongas?|hagas?|guardes?|intentes?|vale)\b[^.\n]*", re.I)
NIEGA = re.compile(r"\b(?:no|nunca|ning[uú]n\w*|tampoco|sin|ya|solo|not|never|cannot|no longer|without|only|\w+n't)\b", re.I)
NO_ES_FUENTE = re.compile(r"material:\s*(?:(?:el|la|los|las|este|esta|mi|un|una|del?|propi[oa]) )*(?:casos?|enunciado|tablas?|c[aá]lculos?|cuentas?|datos|problema|ejercicio|escenario|historia|conocimiento|experiencia|l[oó]gica|sentido com[uú]n|elaboraci[oó]n|python|corrida|registro)(?=\s|,)", re.I)
CONCLUYE = re.compile(r"\b(?:as[ií] que|por lo tanto|por eso|de modo que|so|therefore|thus)\b", re.I)
MEZCLA = re.compile(r"\b(?:the|and|of|to|with|each|any|that|is|are|for|from|its|their|this)\b", re.I)
MARCA_ROTA = re.compile(r"\[\[(?!\w+\]\])[^\]\n]{0,12}\]\]|(?<!\[)\[\s*c-?\d+\s*\](?!\]|\()", re.I)
NO_SABE = re.compile(r"\b(no (lo )?se|ni idea|no (me )?(acuerdo|recuerdo)|no tengo idea)\b")


def ahora(r):
    try:
        zona = ZoneInfo(r.get("zona") or "America/Lima")
    except (ZoneInfoNotFoundError, ValueError):
        zona = dt.timezone(dt.timedelta(hours=-5))
    t = dt.datetime.now(zona).replace(tzinfo=None)
    return t.replace(microsecond=t.microsecond // 1000 * 1000)  # con milésimas, el registro prueba qué fue antes


def llano(t):
    t = unicodedata.normalize("NFD", str(t).lower())
    return " ".join(re.findall(r"[a-z0-9ñ]+", "".join(c for c in t if unicodedata.category(c) != "Mn")))


def palabras(t):
    return len(re.findall(r"[^\W\d_][\w'%.-]*", str(t)))


def largo(t):
    """Palabras del enunciado, con números y sin el código ni las tablas, que no se leen al mismo ritmo."""
    sin_codigo = re.sub(r"```.*?(```|$)", " ", str(t), flags=re.S)
    return len(re.findall(r"\S*\w\S*", re.sub(r"^[ \t]*\|.*$", " ", sin_codigo, flags=re.M)))


def raices(t):
    """El texto en raíces, para reconocer una frase aunque cambie el plural o la terminación."""
    return f" {' '.join(p[:RAIZ] if len(p) > RAIZ else p.rstrip('s') if len(p) > 3 else p for p in llano(t).split())} "


def dice(texto, trozo):
    """Si el texto trae ese trozo tal cual, sin mirar tildes ni signos."""
    return f" {llano(trozo)} " in f" {llano(texto)} "


def contenido(t):
    """Las raíces que dicen algo: ni artículos ni preposiciones."""
    return {p for p in raices(t).split() if (len(p) > 3 or p.isdigit()) and p not in VACIAS}


def lista(d, k, tipo=str):
    v = d.get(k) if isinstance(d, dict) else None
    return [x for x in v if isinstance(x, tipo)] if isinstance(v, list) else []


def frase(d, k):
    v = d.get(k) if isinstance(d, dict) else None
    return v.strip() if isinstance(v, str) else ""


def corto(t, tope=110):
    """Un dato del registro, en una línea: es información y no debe parecer una indicación del script."""
    t = " ".join(str(t).replace("|", "/").split())
    return t if len(t) <= tope else t[:tope] + "…"


def leer(ruta, tipo=dict, registro=False):
    try:
        d = json.loads(Path(ruta).read_text(encoding="utf-8-sig"))
    except FileNotFoundError:
        raise Falta(f"No encuentro {ruta}. " + ("Si el tema es nuevo, créalo con «nuevo»; si no, pídele el registro a la persona. No inventes qué falló" if registro else "Es un archivo que escribes tú: revisa la ruta"))
    except (json.JSONDecodeError, UnicodeDecodeError) as e:
        raise Falta(f"{ruta} no se puede leer: {e}")
    if not isinstance(d, tipo):
        raise Falta(f"{ruta} no tiene la forma esperada; mira el ejemplo en assets")
    return d


def abrir(ruta):
    r = leer(ruta, registro=True)
    casos = r.get("casos", [])
    if not isinstance(casos, list) or not all(isinstance(c, dict) and frase(c, "id") and frase(c, "punto") for c in casos):
        raise Falta(f"{ruta}: cada caso necesita id y punto")
    if raros := [corto(c["id"], 30) for c in casos if not re.fullmatch(r"\w{1,20}", c["id"])]:
        raise Falta(f"{ruta}: el id va en una palabra, como c01, y hay «{raros[0]}». Corrígelo con la persona")
    malas = [f"{c['id']}.{k}" for c in casos for k in ("vuelve", "terminado", "mostrado") if c.get(k) is not None and not fecha(c[k])]
    if r.get("fecha_meta") and not fecha(r["fecha_meta"]):
        malas.insert(0, "fecha_meta")
    if malas:
        raise Falta(f"{ruta}: no es una fecha AAAA-MM-DD: {', '.join(malas[:5])}. Corrígela con la persona")
    r["casos"] = casos
    return r


def fecha(t):
    if not isinstance(t, str) or not re.fullmatch(r"\d{4}-\d\d-\d\d(T\d\d:\d\d(:\d\d(\.\d+)?)?)?", t):
        return None
    try:
        return dt.date.fromisoformat(t[:10])
    except ValueError:
        return None


def buscar(r, ident):
    for c in r["casos"]:
        if c["id"] == ident:
            return c
    raise Falta(f"No hay un caso {ident}. Los que hay: {', '.join(c['id'] for c in r['casos'][-8:]) or 'ninguno'}")


# ---------- guardar la clave antes de mostrar ----------

def repite_clave(caso):
    """La clave escrita dentro del enunciado: seis palabras seguidas bastan para delatarla, o todas si son menos."""
    texto = " " + llano(caso["enunciado"]) + " "
    for k in caso.get("clave") or []:
        p = llano(frase(k, "dice")).split()
        n = min(6, len(p))
        for i in range(len(p) - n + 1 if n >= 4 else 0):
            if " " + " ".join(p[i:i + n]) + " " in texto:
                return " ".join(p[i:i + n])
    return ""


def en_idioma(texto, idioma):
    """Una mirada rápida, para no hacer en español el simulacro de un examen en inglés."""
    marcas = {"en": {"the", "and", "of", "to", "is", "that", "with"}, "es": {"el", "la", "que", "de", "los", "con", "una"}}
    if idioma not in marcas:
        return True
    p = llano(re.sub(r"```.*?```", " ", texto, flags=re.S)).split()
    cuenta = {i: sum(x in m for x in p) for i, m in marcas.items()}
    return cuenta[idioma] > max(v for i, v in cuenta.items() if i != idioma)


def se_parece(a, b):
    """El mismo caso con otros nombres, o con las frases en otro orden."""
    a, b = llano(a).split(), llano(b).split()
    comunes = len(set(a) & set(b)) / max(len(set(a) | set(b)), 1)
    return max(difflib.SequenceMatcher(None, a, b).ratio(), comunes)


def fuente_mal(f):
    """La forma de la fuente. Que la página exista y lo diga depende de haberla abierto."""
    if re.fullmatch(r"https?://(?!(?:[\w-]+\.)*(?:example\.\w+|[\w-]+\.invalid)(?:[/:]|$))[\w-]+(\.[\w-]+)+(:\d+)?(/\S*)?", f):
        return ""
    if NO_ES_FUENTE.match(f):
        return "el enunciado o tu propia cuenta no son una fuente. Va la página que dice cómo se hace eso, además de lo que corriste"
    if re.fullmatch(r"material: [^,]{3,}, .{3,}", f):
        return ""
    return "va la página que abriste y lo respalda, o «material: archivo, página o sección» si lo trajo la persona"


def errores_opciones(c):
    op, ok, por = c.get("opciones"), c.get("correcta"), c.get("descarta")
    if not isinstance(op, dict) or len(op) < 3 or not all(isinstance(v, str) and v.strip() for v in op.values()):
        return ["opciones: tres o más, como {\"A\": \"…\"}"]
    if not all(re.fullmatch("[A-H]", k) for k in op):
        return ["opciones: las letras van en mayúscula, de la A a la H"]
    e = []
    if not isinstance(ok, list) or not ok or not set(map(str, ok)) < set(op):
        return ["correcta: la letra o letras correctas, como [\"B\"], y que quede alguna incorrecta"]
    for k in op:
        if k not in ok:
            e += [f"descarta, {k}, {x}" for x in error_descarte(por.get(k) if isinstance(por, dict) else None, c["enunciado"], False)]
    mayor = max(palabras(op[k]) for k in op if k not in ok)
    if min(palabras(op[k]) for k in ok) > MARGEN_LARGO * max(mayor, 1) + 1:
        e.append("opciones: la correcta se delata por ser la más larga; empareja los largos")
    if any(re.search(r"\b(todas|ninguna) las anteriores\b|\b(all|none) of the above\b", v, re.I) for v in op.values()):
        e.append("opciones: «todas las anteriores» deja acertar por descarte; cámbiala")
    return e


def condicion(o):
    """Lo que la opción necesita para servir, sin el «que» del principio."""
    return re.sub(r"^que\s+", "", frase(o, "necesita"), flags=re.I).rstrip(".")


def citado(o):
    """El dato en una línea, también si salió de una tabla."""
    return re.sub(r"\s*\|[\s|]*", ", ", " ".join(frase(o, "dato").split())).strip(" ,.")


def error_descarte(o, enunciado, abierto=True):
    """Un dato que está en el caso no siempre descarta la opción. La descarta el que dice que no se cumple lo que ella necesita."""
    e, mal, dato, falta = [], frase(o, "pasaria"), frase(o, "dato"), condicion(o)
    if palabras(falta) < 4:
        e.append("necesita: para servir en este caso, esta opción necesita que… Complétalo. Si ya se cumple, la opción sirve: agrega al enunciado una frase que lo impida")
    elif dice(enunciado, falta) or dato and not NIEGA.search(dato) and se_parece(falta, dato) > 0.75:
        e.append("necesita: eso ya lo dice el enunciado, así que la opción sirve. Agrega una frase que lo impida")
    if len(llano(dato).split()) < 4 or not dice(enunciado, dato):
        e.append("dato: la frase del enunciado, tal cual y de cuatro palabras o más, que dice que eso no se cumple")
    elif m := CONCLUYE.search(dato):
        e.append(f"dato: «{m[0]}» saca la conclusión por la persona. En el enunciado deja solo el hecho")
    elif abierto and en_idioma(enunciado, "es") and palabras(falta) >= 4 and not contenido(dato) & contenido(falta):
        e.append(f"necesita y dato: «{corto(falta, 60)}» y «{corto(dato, 60)}» no hablan de lo mismo. El dato tiene que negar justo lo que la opción necesita: busca otro, o agrega esa frase al enunciado")
    if palabras(mal) < 5:
        e.append("pasaria: qué pasaría en este caso si la eligen igual, en una frase")
    if mezcla := [k for k, v in (("necesita", falta), ("pasaria", mal)) if en_idioma(enunciado, "en") and MEZCLA.search(re.sub(r"`[^`]*`|«[^»]*»", " ", v))]:
        e.append(f"{' y '.join(mezcla)}: mezcla los dos idiomas. Va todo en español; el dato ya cita el caso en el suyo")
    return e


def errores_otras(c):
    """Las alternativas razonables se escriben antes: al explicar en vivo salía una regla general."""
    otras = lista(c, "otras", dict)
    if len(otras) != 2:
        return ["otras: dos alternativas razonables, cada una con «necesita», «dato» y «pasaria»"]
    return [f"otras, {n}, {x}" for n, o in enumerate(otras, 1) for x in (["falta «alternativa»"] if palabras(frase(o, "alternativa")) < 2 else error_descarte(o, c["enunciado"]))]


def corrio(k):
    return palabras(frase(k, "corrido")) >= 4


def archivo(fuente):
    m = re.match(r"material: ([^,]+),", fuente or "")
    return llano(Path(m[1].strip()).name) if m else ""


def falta_archivo(fuente, carpeta):
    """El material que se cita tiene que estar: junto al registro, cerca, o donde diga la ruta. Lo pegado en el chat no lleva extensión."""
    m = re.match(r"material: ([^,]+\.\w{2,5}),", fuente)
    if not m or not carpeta:
        return ""
    sitios = [Path.cwd(), Path(carpeta), *list(Path(carpeta).parents)[:2]]
    return "" if any((s / m[1].strip()).exists() for s in sitios) else m[1].strip()


def errores_punto(k, c, guia="", carpeta=""):
    """Un punto de la clave: qué debe decir, de dónde sale, cómo se comprobó y con qué palabras se delata."""
    e = []
    if palabras(frase(k, "dice")) < 3:
        e.append("falta «dice»")
    if mal := fuente_mal(frase(k, "fuente")):
        e.append(f"fuente: {mal}")
    elif guia and archivo(frase(k, "fuente")) == guia:
        e.append("fuente: la guía del examen dice qué temas entran, no qué es correcto. Busca la página de quien mantiene eso, o el material del curso")
    elif no_esta := falta_archivo(frase(k, "fuente"), carpeta):
        e.append(f"fuente: no encuentro {no_esta}. Pon la ruta del archivo que abriste, o la página web que lo dice")
    if not corrio(k) and not 4 <= palabras(frase(k, "lo_dice")) <= 30:
        e.append("falta cómo lo comprobaste: «lo_dice», la frase de esa página que lo dice, de 4 a 30 palabras, o «corrido», qué corriste y qué salió. Una página que habla de otra cosa no lo respalda")
    elif not corrio(k) and len(contenido(k["lo_dice"]) & contenido(frase(k, "dice"))) < min(2, len(contenido(frase(k, "dice")))):
        e.append(f"lo_dice: «{corto(k['lo_dice'], 60)}» no habla de lo mismo que el punto. Va traducida al idioma del punto; si aun así no lo dice, cambia el punto por lo que sí dice la página, o busca otra")
    if c.get("opciones"):
        return e
    delata = [x for x in lista(k, "delata") if llano(x)]
    if not 2 <= len(delata) <= 5 or any(len(llano(x).split()) > 5 for x in delata):
        return e + ["delata: de dos a cinco palabras o frases cortas que, dichas antes de tiempo, darían este punto"]
    if ya := [x for x in delata if raices(x) in raices(c["enunciado"])]:
        e.append(f"delata: «{ya[0]}» ya está en el enunciado. Si da la respuesta, sácala de ahí; si no, pon otra")
    if not any(set(raices(x).split()) & set(raices(frase(k, "dice")).split()) for x in delata):
        e.append("delata: ninguna tiene que ver con lo que dice el punto")
    return e


def protegidas(c):
    """Lo que no se puede decir mientras el caso no se conteste."""
    p = [x for k in lista(c, "clave", dict) for x in lista(k, "delata")] + lista(c, "delata") + [frase(p, "nombre") for p in lista(c, "posturas", dict)]
    return [x for x in dict.fromkeys(p + [frase(c, "concepto")]) if llano(x)]


def delatan(c, texto):
    texto = raices(texto)
    return [x for x in protegidas(c) if raices(x) in texto]


def errores_caso(c, r):
    e = []
    for k, minimo in (("punto", 1), ("titulo", 2), ("enunciado", 15)):
        if palabras(frase(c, k)) < minimo:
            e.append(f"{k}: falta, o es muy corto")
    if e:
        return e
    if c.get("tipo") not in TIPOS:
        e.append(f"tipo: {', '.join(f'{k} ({v})' for k, v in TIPOS.items())}")
    clave = c.get("clave") if isinstance(c.get("clave"), list) else []
    if not isinstance(c.get("discutible", False), bool):
        return e + ["discutible: va true o false, sin comillas"]
    if c.get("discutible"):
        posturas = [p for p in lista(c, "posturas", dict) if palabras(frase(p, "nombre")) >= 2 and palabras(frase(p, "dice")) >= 8 and " porque " in f" {llano(frase(p, 'dice'))} "]
        if len(posturas) < 2 or len(posturas) < len(c["posturas"]):
            e.append("posturas: si nadie dice qué es correcto, dos o más, cada una con «nombre» y «dice», lo que diría quien la defiende, con su «porque»")
        if palabras(frase(c, "busque")) < 4 or re.search(r"\bno busque\b|\bsin buscar\b", llano(frase(c, "busque"))):
            e.append("busque: dónde buscaste una fuente que diga qué es correcto. Discutible no es «no busqué»")
        if c.get("opciones"):
            e.append("opciones: un caso discutible no lleva una correcta; quítalas")
    else:
        if not clave:
            e.append("clave: qué debe decir una buena respuesta, punto por punto. Si nadie dice qué es correcto, pon \"discutible\": true y las posturas")
        if len(clave) > 4:
            e.append("clave: cuatro puntos como máximo; con más, nadie los cubre en una respuesta")
        for n, k in enumerate(clave, 1):
            e += [f"clave, punto {n}, {x}" for x in errores_punto(k, c, archivo(frase(r.get("examen"), "fuente")), r.get("carpeta"))]
        if QUE_DECIRLE.search(c["enunciado"]) and not any(corrio(k) for k in clave) and palabras(frase(c, "una_sola")) < 5:
            e.append("discutible: el caso pide qué decirle a alguien, y casi siempre hay varias formas que se defienden. Un consejo, aunque sea de una guía profesional, no vuelve a una la correcta: va con \"discutible\": true y sus posturas. Si de verdad hay una sola, di por qué en «una_sola»")
        corre = {x.lower() for x in re.findall(r"```(\w+)", c["enunciado"])} & SE_CORRE
        if corre and not any(corrio(k) for k in clave) and palabras(frase(c, "sin_correr")) < 4:
            e.append(f"clave: el caso trae {', '.join(sorted(corre))}, que se puede correr. Corre la solución y pon qué salió en «corrido»; si aquí no se puede, di por qué en «sin_correr»")
    if not c.get("opciones"):
        if palabras(frase(c, "concepto")) < 1:
            e.append("concepto: el nombre de la idea a la que obliga este caso")
        elif raices(c["concepto"]) in raices(c["enunciado"]):
            e.append(f"concepto: «{c['concepto']}» ya está en el enunciado, y le dice qué usar")
    if t := repite_clave(c):
        e.append(f"enunciado: ya trae la respuesta («{t}»)")
    if "opciones" in c and c.get("tipo") != "simulacro":
        e.append("opciones: van solo en el simulacro. En los demás casos le dan la respuesta a escoger")
    elif "opciones" in c and not c.get("discutible"):
        e += errores_opciones(c)
    elif not c.get("discutible"):
        e += errores_otras(c)
    parecido = max(((se_parece(c["enunciado"], o["enunciado"]), o["id"]) for o in r["casos"] if frase(o, "enunciado")), default=(0, ""))
    if parecido[0] > 0.8:
        e.append(f"enunciado: es casi igual a {parecido[1]}. Tiene que ser otra situación, no el mismo caso con otros nombres")
    ex = r.get("examen") if isinstance(r.get("examen"), dict) else {}
    if c.get("tipo") == "simulacro" and not ex:
        e.append("falta el formato del examen: guárdalo antes con «examen». Sin él no hay a qué parecerse")
    if ex and c.get("tipo") == "simulacro":
        n, lo, hi = largo(c["enunciado"]), ex.get("palabras_min") or 0, ex.get("palabras_max") or 10 ** 6
        if not lo <= n <= hi:
            e.append(f"enunciado: tiene {n} palabras sin contar el código, y la guía pide de {lo} a {hi}")
        if not c.get("opciones"):
            e.append("opciones: el simulacro va con opciones, como el examen")
        elif not en_idioma(" ".join([c["enunciado"], *map(str, dict(c["opciones"]).values())]), ex.get("idioma")):
            e.append(f"enunciado y opciones: el examen es en «{ex['idioma']}»")
        elif ex.get("opciones") and len(c["correcta"] if isinstance(c.get("correcta"), list) else []) == 1 and len(c["opciones"]) != ex["opciones"]:
            e.append(f"opciones: tiene {len(c['opciones'])} y el examen usa {ex['opciones']}")
    if ex.get("temas") and c.get("tema") not in ex["temas"]:
        e.append(f"tema: a cuál de la guía pertenece: {', '.join(map(corto, ex['temas']))}")
    return e


def alternativas(casos):
    """Todas las que se descartan, en orden: el caso, la opción y su descarte."""
    return [(frase(c, "titulo"), alt, o) for c in casos for alt, o in ([(c["opciones"][k], c["descarta"][k]) for k in c["opciones"] if k in c["descarta"]] if c.get("opciones") else [(frase(o, "alternativa"), o) for o in lista(c, "otras", dict)])]


def huella(alt, o):
    return hashlib.sha256(llano(f"{alt} | {condicion(o)} | {frase(o, 'dato')}").encode()).hexdigest()[:12]


def por_mejorar(r, casos, debiles):
    """Releer no alcanzó: decía que todas estaban bien. Ahora elige las más débiles y las cambia. Devuelve lo que falta, o nada."""
    todas = alternativas(casos)
    if not todas:
        return ""
    cuantas, tanda = math.ceil(len(todas) / POR_DEBIL), " | ".join(llano(frase(c, "titulo")) for c in casos)
    antes = (r.get("por_mejorar") or {}).get(tanda) or []
    if debiles is None or len(antes) != len(todas):
        r["por_mejorar"] = {**(r.get("por_mejorar") or {}), tanda: [huella(alt, o) for _, alt, o in todas]}
        return (f"Todavía no se guardó. Lee cada par sin mirar lo que pasaría: ¿lo que dice el caso, solo, alcanza para que no se cumpla lo que la opción necesita?\n"
                + "\n".join(f"{n}. {corto(titulo, 40)} | {corto(alt, 100)}\n   Necesita que {corto(condicion(o), 160)}\n   El caso dice: «{corto(frase(o, 'dato'), 160)}»" for n, (titulo, alt, o) in enumerate(todas, 1))
                + f"\nCorrige todas las que no. Aunque todas pasen, elige {'la más débil' if cuantas == 1 else f'las {cuantas} más débiles'} y mejora su par: casi siempre, con una frase nueva en el enunciado, escrita para cerrarla. Después repite con --debiles y sus números, como --debiles {','.join(map(str, range(1, cuantas + 1)))}")
    if len(set(debiles)) < cuantas or not all(1 <= n <= len(todas) for n in debiles):
        return f"--debiles: {'el número de la más débil' if cuantas == 1 else f'los números de las {cuantas} más débiles'}, del 1 al {len(todas)}"
    iguales = [n for n in debiles if huella(*todas[n - 1][1:]) in antes]
    return f"Siguen igual: {', '.join(map(str, iguales))}. Cambia el dato, lo que necesita o la opción, y repite" if iguales else ""


def guardar(ruta, casos, debiles=None):
    r = abrir(ruta)
    casos = casos if isinstance(casos, list) else [casos]
    if not casos:
        raise Falta("No hay ningún caso en ese archivo. Mira assets/casos.ejemplo.json")
    if sum(isinstance(c, dict) and c.get("tipo") == "simulacro" for c in casos) > TANDA:
        raise Falta(f"Son muchas preguntas de una vez, y las últimas salen flojas. Guárdalas de {TANDA} en {TANDA}, cada tanda en su archivo")
    fallos, listos = [], []
    ultimo = max([int(m[1]) for c in r["casos"] if (m := re.fullmatch(r"[a-z]*(\d{1,6})", c["id"]))] + [len(r["casos"])])
    for n, c in enumerate(casos, 1):
        if not isinstance(c, dict):
            fallos.append(f"caso {n}: no es un caso")
            continue
        fallos += [f"caso {n} ({frase(c, 'titulo') or 'sin título'}), {x}" for x in errores_caso(c, {**r, "casos": r["casos"] + listos, "carpeta": str(Path(ruta).resolve().parent)})]
        limpio = {k: c[k] for k in ("punto", "titulo", "tipo", "enunciado", "opciones", "correcta", "descarta", "otras", "clave", "discutible", "posturas", "busque", "de", "reloj", "tema", "concepto", "delata", "sin_correr", "una_sola") if k in c}
        if limpio.get("discutible"):
            limpio.pop("otras", None)  # aquí nadie queda descartado
        limpio["id"] = f"c{ultimo + n:02d}"
        if limpio.get("de"):
            try:
                if buscar(r, str(limpio["de"]))["punto"] != limpio.get("punto") and limpio.get("tipo") != "sesion":
                    fallos.append(f"caso {n}, de: {limpio['de']} es de otro punto; usa el mismo nombre de punto")
            except Falta as f:
                fallos.append(f"caso {n}, de: {f}")
        if limpio.get("tipo") == "sesion":
            fallos += [f"caso {n}: {x}" for x in choca_con_lo_explicado(limpio, r)]
        listos.append(limpio)
    letras = [c["correcta"][0] for c in (r["casos"] + listos)[-10:] if c.get("tipo") == "simulacro" and c.get("correcta") and isinstance(c["correcta"], list)] if any(c.get("tipo") == "simulacro" for c in listos) else []
    if len(letras) >= 4 and max(letras.count(x) for x in letras) > len(letras) * 0.6:
        fallos.append("correcta: casi todas caen en la misma letra; repártelas")
    for c in r["casos"]:  # la que no se mostró se cambia por la nueva
        if c.get("tipo") == "sesion" and c.get("de") and not c.get("mostrado") and any(x.get("tipo") == "sesion" and x.get("de") == c["de"] for x in listos):
            c["quemado"] = True
    dia, seguidos = ahora(r).date(), 0
    for c in r["casos"] + [{**c, "guardado": dia.isoformat()} for c in listos]:
        if fecha(c.get("guardado")) == dia and not c.get("quemado"):
            seguidos = 0 if c.get("tipo") == "cierre" else seguidos + (c.get("tipo") == "sesion")
            if seguidos > SEGUIDOS:
                fallos.append(f"tipo: ya van {SEGUIDOS} casos de aprender seguidos hoy. Toca el cierre, un caso nuevo sin ayuda, antes de otra complicación")
                break
    if fallos:
        raise Falta("No se guardó nada. Corrige y repite:\n" + "\n".join(f"- {x}" for x in fallos))
    if falta := por_mejorar(r, listos, debiles):
        cerrar(ruta, {**abrir(ruta), "por_mejorar": r.get("por_mejorar")})
        raise Falta(falta)
    (r.get("por_mejorar") or {}).pop(" | ".join(llano(frase(c, "titulo")) for c in listos), None)
    hora = ahora(r).isoformat()
    for c in listos:
        c["guardado"] = hora
    r["casos"] += listos
    cerrar(ruta, r)
    t = ["Clave guardada: " + ", ".join(f"{c['id']} ({c['punto']}, {c['tipo']})" for c in listos) + f". Para mostrarlo, [[{listos[0]['id']}]] en tu mensaje"]
    t += [f"Hasta que conteste {c['id']}, ningún mensaje puede decir: {'; '.join(map(corto, protegidas(c)))}" for c in listos if c["tipo"] == "sesion"]
    return "\n".join(t)


# ---------- mensaje: la única puerta por donde sale algo hacia la persona ----------

def obligado(c):
    """Lo que hay que decir sí o sí al explicar un caso: su concepto y el bloque de las otras. En lo discutible, todo puede esperar."""
    if c.get("discutible"):
        return ""
    return "\n".join([frase(c, "concepto"), *(frase(k, "dice") for k in lista(c, "clave", dict)), *(frase(o, k) for o in descartes(c) for k in ("alternativa", "necesita", "pasaria", "dato"))])


def descartes(c):
    """Las alternativas con su dato. Un registro de antes las traía en texto o sin dato: esas no se exigen."""
    todas = dict(c.get("descarta") or {}).values() if c.get("opciones") and isinstance(c.get("descarta"), dict) else lista(c, "otras", dict)
    return [o for o in todas if isinstance(o, dict) and frase(o, "dato") and frase(o, "pasaria")]


def choca_con_lo_explicado(c, r):
    """Un caso de aprender obliga a algo que todavía no vio."""
    hoy_, e = ahora(r).date(), []
    for x in r["casos"]:
        if fecha(x.get("terminado")) == hoy_ and frase(x, "enunciado") and (ya := delatan(c, obligado(x))):
            e.append(f"«{ya[0]}» sale al explicar {x['id']}, así que lo contestaría copiando. Obliga a otra idea, o quita esa palabra de «delata» si no da la respuesta")
        elif c.get("de") == x["id"] and (ya := delatan(c, frase(x, "respuesta"))):
            e.append(f"«{ya[0]}» ya lo dijo al contestar {x['id']}: la complicación no le pediría nada nuevo. Obliga a otra cosa")
        elif c.get("de") == x["id"] and x.get("explicado"):
            e.append(f"{x['id']} ya se explicó, y esa explicación no se comparó con esta complicación. Pasa al cierre, o abre otro caso sin «de»")
    return e[:1]


def texto_caso(c, titulo, otra_vez, ingles=False, avisa=False):
    if otra_vez:  # ya lo tiene arriba: solo la pregunta, tal cual
        limpio = re.sub(r"```.*?```", "\n", c["enunciado"], flags=re.S)
        preguntas = re.findall(r"¿[^¿?]*\?", limpio) or [x for x in re.split(r"(?<=[.!?])\s+|\n+", limpio) if x.endswith("?")]
        return "**" + (preguntas[-1].strip() if preguntas else "¿Qué harías?") + "**"
    t = (f"**{titulo}**\n\n" if titulo else "") + re.sub(r"(?<=\S)[ \t]+```(?=\w+\n)", "\n\n```", c["enunciado"].strip())
    if c.get("opciones"):
        t += "\n\n" + "\n".join(f"{k}. {v}" for k, v in c["opciones"].items()) + (f"\n\n({'Choose' if ingles else 'Elige'} {len(c['correcta'])})" if avisa or len(c["correcta"]) > 1 else "")
    return t + ("\n\n(Sin reloj)" if c.get("reloj") is False else "")


def ritmo(r, casos):
    ex = r.get("examen") if isinstance(r.get("examen"), dict) else {}
    sims = [c for c in casos if c["tipo"] == "simulacro" and c.get("reloj") is not False]
    return f"Tiempo, al ritmo del examen: {len(sims) * ex['minutos'] / ex['preguntas']:.0f} minutos" + (f" para las {len(sims)} con reloj" if len(sims) < len(casos) else "") if sims and ex.get("minutos") and ex.get("preguntas") else ""


def de_la_guia(r):
    ex = r["examen"]
    idioma = {"en": "en inglés", "es": "en español"}.get(ex["idioma"], f"en «{ex['idioma']}»")
    forma = f"{idioma}, enunciados de {ex['palabras_min']} a {ex['palabras_max']} palabras sin contar el código, {ex['minutos'] / ex['preguntas']:.1f} minutos por pregunta y este tipo de pregunta: {corto(re.sub(r'https?://\S+', '…', ex['estilo']), 260).rstrip('.')}"
    return f"No hay guía oficial, así que la forma es una propuesta: {forma}." if ex["fuente"].startswith("sin guía") else f"La forma sale de tu guía oficial: {forma}. Las preguntas las escribí yo."


def con_casos(r, texto, ids, hora):
    """Un mensaje que muestra casos: el caso, y casi nada más."""
    casos, tuyo, e = [buscar(r, i) for i in ids], re.sub(r"\[\[\w+\]\]", " ", texto), []
    for c in casos:
        if not frase(c, "enunciado"):
            raise Falta(f"{c['id']} no tiene enunciado guardado: es de una sesión anterior. Escribe un caso nuevo del mismo punto, con \"de\": \"{c['id']}\"")
        if not (c.get("clave") or c.get("discutible") is True and c.get("posturas")):
            raise Falta(f"{c['id']}: {SIN_CLAVE}")
        if c.get("terminado") or c.get("quemado"):
            raise Falta(f"{c['id']}: ya se contestó o ya se explicó. Haz un caso nuevo")
    if len(set(ids)) < len(ids):
        e.append("un caso aparece dos veces")
    if len(ids) > 1 and not (all(c["tipo"] == "simulacro" for c in casos) or all(c["tipo"] == "cierre" and c.get("de") for c in casos)):
        e.append("un caso por mensaje. Juntos solo van los repasos, o las preguntas de un simulacro")
    if faltan := sin_explicar(r, hora):
        e.append(f"{', '.join(c['id'] for c in faltan)}: ya contestó y falta explicarlo. Eso va antes, en su propio mensaje")
    if (otros := [c["id"] for c in vivos(r, hora) if c["id"] not in ids]) and not all(c in vivos(r, hora) for c in casos):
        e.append(f"{', '.join(otros)} sigue abierto. Termínalo, o usa «dejar» si no lo va a intentar")
    sim, primero = casos[0]["tipo"] == "simulacro", not any(fecha(c.get("terminado")) == hora.date() or fecha(c.get("dejado")) == hora.date() for c in r["casos"])
    tope = TOPE_ABIERTO if vivos(r, hora) else TOPE_SIMULACRO if sim else TOPE_CASO if primero else 0
    if (n := palabras(tuyo)) > tope:
        e.append(f"hay {n} palabras tuyas junto al caso, y caben {tope}. Lo que le contestes ahí le orienta la respuesta: va al explicar este caso" if tope else "después del primero, el caso va sin una palabra tuya: deja solo la marca. El script abre por ti, y lo que dijo o preguntó lo contestas al explicar este caso")
    if sim and len(casos) > TANDA and any(c.get("de") and c["tipo"] == "cierre" and fecha(c.get("terminado")) == hora.date() for c in r["casos"]):
        e.append(f"hoy ya hizo repasos: caben {TANDA} preguntas como máximo, para que alcance a explicarlas. El diagnóstico de doce va en una sesión para él solo")
    if any(c.get("opciones") for c in casos) and (m := re.search(r"\b\d+\s*[.:)]?\s*[A-H]\b", tuyo)):
        e.append(f"«{m[0]}» parece una respuesta. No pongas un ejemplo de cómo contestar: ya se lo dice el pie")
    if any(c["tipo"] != "sesion" for c in casos) and (nombra := {p for c in casos for p in contenido(f"{c['punto']} {frase(c, 'tema')}")} & contenido(tuyo)):
        e.append(f"el saludo nombra de qué trata alguno ({', '.join(sorted(nombra))}…). Reconocerlo es parte del repaso: quítalo")
    if (n := len({c["id"] for c in r["casos"] + casos if c["tipo"] == "cierre" and c.get("de") and (c in casos or fecha(c.get("mostrado")) == hora.date())})) > MAX_HOY and any(c.get("de") and not c.get("mostrado") for c in casos):
        e.append(f"serían {n} repasos hoy, y caben {MAX_HOY}. Los demás esperan a otra sesión")
    e += [f"{o['id']} dice «{ya[0]}», que contesta {c['id']}. Muéstralos en mensajes separados, o cambia uno" for c in casos for o in casos if o is not c and (ya := delatan(c, o["enunciado"]))][:1]
    e += [x for c in casos for x in habla_de(c, tuyo, 2)]
    if vivos(r, hora) and (m := REPASA_LO_VISTO.search(tuyo)):
        e.append(f"«{corto(m[0], 60)}» vuelve sobre lo visto con el caso sin contestar. Quítalo, aunque sean sus propias palabras")
    e += delatado(tuyo, casos + pendientes(r), casos)
    if e:
        raise Falta("\n".join(f"- {x}" for x in e))
    ingles = sim and (r.get("examen") or {}).get("idioma") == "en"
    avisa = sim and bool(re.search(r"\b(two|dos|m[uú]ltiple select|varias|more than one)\b", (r.get("examen") or {}).get("estilo") or "", re.I))
    if not primero and not vivos(r, hora) and not sim:
        texto = "Anotado. Lo que me dijiste lo vemos después de este caso.\n\n" + texto
    for n, c in enumerate(casos, 1):
        titulo = f"{'Question' if ingles else 'Pregunta'} {n}." if c["tipo"] == "simulacro" else (f"Repaso {n}." if len(casos) > 1 else "Repaso.") if c["tipo"] == "cierre" and c.get("de") else "Caso nuevo, sin ayuda ni pistas." if c["tipo"] == "cierre" else "Se complica." if c.get("de") else ""
        ya, leido = fecha(c.get("mostrado")) == hora.date(), bool(c.get("mostrado"))
        texto = texto.replace(f"[[{c['id']}]]", texto_caso(c, titulo, ya, ingles, avisa))
        if not ya:
            c["mostrado"] = hora.isoformat()
        if leido and (c.get("dejado") or not ya):
            c["retomado"] = True  # ya lo leyó, y desde entonces pudo pensarlo o preguntarlo: cuenta con pista
        c.pop("dejado", None)
    pie = "Contesta cada una con su letra, y di si la sabías, dudaste o fue a la suerte." if casos[0].get("opciones") and len(casos) > 1 else "Contesta con la letra, y di si la sabías, dudaste o fue a la suerte." if casos[0].get("opciones") \
        else "Dime también por qué lo harías así." if all(c.get("discutible") for c in casos) else "Dime también por qué, y si lo sabes, dudas o es a la suerte."
    return "\n\n".join(x for x in (texto.strip(), pie, ritmo(r, casos), de_la_guia(r) if sim else "") if x), "Mándalo tal cual y espera su respuesta." + (" Los repasos o preguntas salen numerados: " + ", ".join(f"{n} es {i}" for n, i in enumerate(ids, 1)) + "." if len(ids) > 1 else "")


def habla_de(c, texto, cuantas):
    """La primera frase que comparte varias palabras con la clave: explica lo que el caso pide pensar, aunque no use las que delatan."""
    opciones = c.get("opciones") if isinstance(c.get("opciones"), dict) else {}
    clave = contenido(" ".join([frase(c, "concepto"), *(frase(k, "dice") for k in lista(c, "clave", dict)), *(str(opciones.get(k, "")) for k in lista(c, "correcta")), *(f"{frase(p, 'nombre')} {frase(p, 'dice')}" for p in lista(c, "posturas", dict))]))
    return [f"«{corto(x.strip(), 60)}» habla de lo que {c['id']} pide decidir. Quítala; si una palabra hace falta para entender el caso, va dentro del enunciado"
            for x in re.split(r"(?<=[.;:!?])\s+|\n+", texto) if len(contenido(x) & clave) >= cuantas][:1]


def vivos(r, hora):
    """Lo que hoy se le mostró y espera respuesta."""
    return [c for c in r["casos"] if fecha(c.get("mostrado")) == hora.date() and not c.get("terminado") and not c.get("dejado") and not c.get("quemado")]


def pendientes(r):
    """Se mostró, hoy u otro día, y no lo contestó: no se le adelanta nada."""
    return [c for c in r["casos"] if c.get("mostrado") and not c.get("terminado") and not c.get("quemado")]


def sin_explicar(r, hora=None):
    """Lo que contestó y no se le explicó; con la hora, solo lo de hoy."""
    return [c for c in r["casos"] if c.get("terminado") and not c.get("explicado") and frase(c, "enunciado") and (not hora or fecha(c["terminado"]) == hora.date())]


def delatado(texto, casos, cortos=()):
    """Qué del mensaje adelanta un caso que todavía no contestó. En «cortos», los que está por contestar ahora mismo."""
    e = []
    for c in {c["id"]: c for c in casos}.values():
        if c.get("quemado") or c.get("pistas", 0) >= 2:
            continue
        if ya := delatan(c, texto):
            e.append(f"«{ya[0]}» adelanta {c['id']}, que todavía no contestó. Quítalo; si lo preguntó, dile solo «Anotada, la vemos después»")
        if c in cortos and not c.get("pistas") and (m := DELATORES.search(texto)):
            e.append(f"«{m[0].strip(' .!¡?')}» confirma, corrige u orienta con {c['id']} sin contestar. Quita la frase entera, sin decir por qué no respondes")
    return list(dict.fromkeys(e))


def espera_complicacion(r, c):
    """En lo discutible, el concepto y las posturas van después de la complicación que se guardó."""
    return bool(c.get("discutible")) and any(x.get("de") == c["id"] and x.get("tipo") == "sesion" and not x.get("mostrado") and not x.get("quemado") for x in r["casos"])


def partes_que_faltan(texto):
    """Cada concepto lleva sus cuatro partes, cada una al empezar una línea."""
    cuenta = {k: len(re.findall(rf"^[^\w\n]*(?:\d+\W+)?{p}\b(?=[^\n]{{0,40}}[:.*])", texto, re.I | re.M)) for k, p in PARTES.items()}
    n = max(v for k, v in cuenta.items() if k != "ejemplo")
    return n, [k for k, v in cuenta.items() if v < n]


def cubierto(c, texto, complica, hoy=None):
    """Qué le falta a la explicación de un caso, y si el mensaje habla de él. Uno de otro día no se da por aludido solo."""
    suelto = not hoy or fecha(c.get("terminado")) == hoy or bool(frase(c, "concepto")) and raices(c["concepto"]) in raices(texto)
    datos = [frase(o, "dato") for o in descartes(c)]
    enteras = [o for o in descartes(c) if dice(texto, frase(o, "dato")) and dice(texto, frase(o, "pasaria"))]
    if c.get("discutible"):
        nombres = [] if complica or c["tipo"] != "sesion" else lista(c, "posturas", dict)
        falta = [f"la postura «{frase(p, 'nombre')}», con lo que dice quien la defiende" for p in nombres if not (dice(texto, frase(p, "nombre")) and dice(texto, frase(p, "dice")))]
        return falta, suelto if not nombres else any(raices(frase(p, "nombre")) in raices(texto) for p in nombres)
    falta = [f"por qué no «{corto(alt, 60)}», completo" for _, alt, o in alternativas([c]) if o in descartes(c) and o not in enteras]
    return falta, suelto if not datos else any(dice(texto, x) for x in datos)


def lo_suyo(r, texto, hechos):
    """Lo que escribió el tutor: sin código, sin citas y sin los bloques que pone el script."""
    bloques = {x for c in hechos for x in para_explicar(r, c)}
    return re.sub(r"[«\"“][^»\"”\n]*[»\"”]", " ", re.sub(r"```.*?```", " ", "\n".join(x for x in texto.splitlines() if x not in bloques), flags=re.S))


def alternativas_sueltas(casos, texto):
    """Una alternativa que se agrega al explicar sale con un motivo improvisado."""
    datos = [frase(o, "dato") for c in casos for o in descartes(c)]
    if not datos:
        return []
    dentro, sueltas = False, []
    for linea in texto.splitlines():
        if re.search(r"por qu[eé] no (?:las?|los?|el|otr[ao]s?)\b", linea, re.I) and not re.match(r"\s*([-*•]|\d+[.)])\s", linea):
            dentro = True
        elif dentro and re.match(r"\s{0,1}([-*•]|\d+[.)])\s", linea):
            if not any(dice(linea, d) for d in datos):
                sueltas.append(corto(re.sub(r"[*_`]", "", linea).strip(" -•"), 60))
        elif linea.strip() and not linea.startswith("  "):
            dentro = False
    return sueltas


def sin_casos(r, texto, hora):
    """Un mensaje sin casos: contesta, explica o se despide."""
    abiertos, hoy_ = vivos(r, hora), [c for c in pendientes(r) if fecha(c["mostrado"]) == hora.date()]
    pend = sin_explicar(r)
    if abiertos or hoy_ and not [c for c in pend if cubierto(c, texto, False, hora.date())[1]]:
        # algo quedó sin contestar: el mensaje es corto y no vuelve sobre lo visto, tampoco al despedirse
        e, ident = delatado(texto, pendientes(r), abiertos), hoy_[0]["id"]
        if all(c.get("pistas", 0) < 2 for c in hoy_):
            if (n := palabras(texto)) > TOPE_ABIERTO:
                e.append(f"son {n} palabras con {', '.join(c['id'] for c in hoy_)} sin contestar, y caben {TOPE_ABIERTO}. " + (f"Pídele lo que falta con [[{ident}]], o usa «dejar» en lo que no va a intentar, y explica todo junto" if abiertos else "Di qué quedó abierto, qué vuelve y qué día"))
            if m := REPASA_LO_VISTO.search(texto):
                e.append(f"«{corto(m[0], 60)}» vuelve sobre lo visto, y {ident} pide usarlo sin ayuda. Quítalo, aunque sean sus propias palabras")
            e += [x for c in hoy_ if not c.get("pistas") for x in habla_de(c, texto, 2)]
        if m := ES_UN_CASO.search(texto):
            e.append(f"«{corto(m[0], 80)}»: para repetir la pregunta usa [[{ident}]]; otro caso no entra mientras este siga abierto")
        if any(c.get("opciones") for c in hoy_) and (m := DICE_LA_LETRA.search(texto)):
            e.append(f"«{m[0]}» dice cuál es la correcta, y hay preguntas sin contestar")
        if e:
            raise Falta("\n".join(f"- {x}" for x in e))
        return texto, f"Mándalo tal cual. {ident} sigue sin contestar"
    e, notas, hechos = [], [], []
    for c in pend:
        complica = [x for x in r["casos"] if x.get("de") == c["id"] and x["tipo"] == "sesion" and not x.get("mostrado")]
        falta, habla = cubierto(c, texto, complica, hora.date())
        if habla and falta:
            e.append(f"{c['id']}: falta {'; '.join(falta)}. Pon [[otras_{c['id']}]] donde va el bloque, y el script lo copia entero")
        elif habla:
            hechos.append(c)
    n, faltan = partes_que_faltan(texto)
    otra_vez = [c for c in r["casos"] if c.get("explicado") and frase(c, "concepto") and raices(c["concepto"]) in raices(texto)]
    if n and not hechos and not otra_vez:
        e.append("un concepto con sus partes entra solo al explicar un caso que ya contestó. Si te preguntó algo, contéstalo en dos o tres frases, o hazlo el caso que sigue")
    if n and hechos and all(espera_complicacion(r, c) for c in hechos):
        e.append("todavía falta la complicación, y un concepto la contesta. Por ahora di solo qué gana y qué arriesga con lo suyo")
    if faltan:
        e.append(f"hay {n} conceptos y a alguno le falta {', '.join(faltan)}. Cada uno lleva definición, ejemplo, cuándo se usa y dónde vive, cada parte al empezar una línea")
    conceptos = [frase(c, "concepto") for c in hechos if frase(c, "concepto") and (c["tipo"] == "sesion" or c.get("resultado") != "solo") and not espera_complicacion(r, c)]
    ya = raices("\n".join(frase(c, "concepto") for c in r["casos"] if fecha(c.get("explicado")) == hora.date()))
    for x in dict.fromkeys(conceptos):
        if raices(x) not in raices(texto) and raices(x) not in ya:
            e.append(f"falta explicar el concepto «{x}», con sus cuatro partes")
        elif raices(x) in raices(texto) and not n and raices(x) not in ya:
            e.append(f"nombra «{x}» sin explicarlo: definición, ejemplo, cuándo se usa y dónde vive")
    if sueltas := alternativas_sueltas(hechos, texto) if hechos else []:
        e.append(f"«{sueltas[0]}» no cita el dato de ninguna alternativa que guardaste. Deja solo las que imprimió «terminar»")
    if hechos and (m := OTRA_SIN_DATO.search(lo_suyo(r, texto, hechos))):
        e.append(f"«{corto(m[0], 80)}» descarta otra opción sin un dato del caso. Di lo que sí va, dentro del concepto, o quítala")
    if m := ES_UN_CASO.search(texto):
        e.append(f"«{corto(m[0], 80)}» es un caso sin clave. Guárdalo con «guardar» y muéstralo con su marca, en otro mensaje")
    puntos, debe = {c["punto"] for c in hechos}, "\n".join(map(obligado, hechos))
    for c in pendientes(r):
        if c["punto"] in puntos and delatan(c, texto) or hechos and delatan(c, debe):
            c["quemado"] = True
            notas.append(f"{c['id']} ya no sirve: lo que explicas lo contesta. Ese punto vuelve con otro caso")
    e += delatado(texto, pendientes(r))
    e += [x + f". O cambia la complicación: guarda otra con «de» {c['de']}" if c.get("de") else x for c in r["casos"] if c["tipo"] == "sesion" and fecha(c.get("guardado")) == hora.date() and not c.get("mostrado") and frase(c, "enunciado") for x in delatado(texto, [c])]
    if e:
        raise Falta("\n".join(f"- {x}" for x in e))
    for c in hechos:
        c["explicado"] = hora.isoformat()
    texto = con_fechas(r, texto, [c for c in hechos if c["tipo"] != "sesion"], hora.date())
    if quedan := [c["id"] for c in pend if c not in hechos and fecha(c["terminado"]) == hora.date()]:
        notas.append(f"Falta explicar {', '.join(quedan)}, también si acertó: sigue en otro mensaje" + (". En lo discutible: cuenta las posturas, o guarda antes la complicación, con su «de»" if any(c.get("discutible") for c in pend if c not in hechos) else ""))
    return texto, " ".join(["Mándalo tal cual."] + notas)


MESES = "enero febrero marzo abril mayo junio julio agosto septiembre octubre noviembre diciembre".split()


def con_fechas(r, texto, casos, dia):
    """Qué día vuelve cada punto que se acaba de explicar. Lo agrega el script, antes de la pregunta con que termina."""
    escribe, grupos = lambda d: f"{d.day} de {MESES[d.month - 1]}", {}
    con_dia = {c["punto"] for c in r["casos"] if fecha(c.get("vuelve"))}
    for c in casos:
        v = fecha(c.get("vuelve"))
        if not v and c["punto"] in con_dia:
            continue  # la fecha la lleva otra pregunta del mismo punto
        grupos.setdefault(f"el {escribe(v)}" if v else "después de la fecha que pusiste", []).append(frase(c, "punto"))
    if not grupos:
        return texto
    linea = "**Cuándo vuelve.** " + " ".join(f"{cuando[:1].upper()}{cuando[1:]}: {'; '.join(dict.fromkeys(map(corto, p)))}." for cuando, p in sorted(grupos.items()))
    if tarde := list(dict.fromkeys(corto(c["punto"]) for c in r["casos"] if fecha(c.get("vuelve")) and fecha(c["vuelve"]) <= dia)):
        linea += f" Atrasados, desde mañana, {escribe(dia + dt.timedelta(days=1))}: {'; '.join(tarde)}."
    antes, _, ultimo = texto.rpartition("\n\n")
    return f"{antes}\n\n{linea}\n\n{ultimo}" if antes and "?" in ultimo and palabras(ultimo) < 60 else f"{texto}\n\n{linea}"


def mensaje(ruta, texto):
    r = abrir(ruta)
    texto = texto.strip()
    if not texto:
        raise Falta("El mensaje está vacío")
    if m := MARCA_ROTA.search(re.sub(r"```.*?```|`[^`]*`", " ", texto, flags=re.S)):
        raise Falta(f"No lo mandes todavía:\n- «{m[0]}» no es una marca. Va así: [[c01]]")
    hora = ahora(r)
    try:
        texto = re.sub(r"\[\[otras_(\w+)\]\]", lambda m: bloque(r, m[1]), texto)
        ids = re.findall(r"\[\[(\w+)\]\]", re.sub(r"```.*?```|`[^`]*`", " ", texto, flags=re.S))
        listo, nota = con_casos(r, texto, ids, hora) if ids else sin_casos(r, texto, hora)
    except Falta as f:
        raise Falta(f"No lo mandes todavía:\n{f}")
    cerrar(ruta, r)
    print(f"Para ti: {nota}", file=sys.stderr)
    return listo


def dejar(ruta, ident):
    r = abrir(ruta)
    c = buscar(r, ident)
    if not c.get("mostrado") or c.get("terminado"):
        raise Falta(f"{ident}: se deja un caso que se mostró y no contestó")
    c["dejado"] = ahora(r).isoformat()
    cerrar(ruta, r)
    return f"{ident}: queda abierto para otro día. No le cuentes la respuesta, tampoco al despedirte"


def reloj(ruta, ident=None):
    r = abrir(ruta)
    hora = ahora(r)
    van = lambda t: f"{(hora - dt.datetime.fromisoformat(t)).total_seconds() / 60:.0f} minutos"
    hoy_ = sorted(c["mostrado"] for c in r["casos"] if fecha(c.get("mostrado")) == hora.date())
    t = [f"Sesión: {van(hoy_[0])} desde el primer caso de hoy"] if hoy_ else []
    if ident:
        c = buscar(r, ident)
        if not c.get("mostrado"):
            raise Falta(f"{ident} todavía no se mostró")
        t.insert(0, f"{ident}: {van(c['mostrado'])}")
    return "\n".join(t) or "Hoy no se mostró ningún caso"


def pista(ruta, ident):
    r = abrir(ruta)
    c = buscar(r, ident)
    if not c.get("mostrado") or c.get("terminado"):
        raise Falta(f"{ident}: la pista va después de mostrar el caso y antes de terminarlo")
    c["pistas"] = c.get("pistas", 0) + 1
    cerrar(ruta, r)
    return f"{ident}: anotada. Ya no cuenta como resuelto sin ayuda" + (". Con dos ya puedes mostrarle resuelto un caso de otra situación" if c["pistas"] >= 2 else "") + ("; haz otro cierre con un caso nuevo" if c["tipo"] == "cierre" else "")


# ---------- terminar: el resultado sale de la clave, no de una impresión ----------

def cuando_vuelve(r, hoy):
    """La pausa sale del plazo (Cepeda y otros, 2008): una parte del tiempo que falta, menor cuanto más lejos está la fecha."""
    meta = fecha(r.get("fecha_meta"))
    if not meta or meta <= hoy:
        return hoy + dt.timedelta(days=21)
    dias = (meta - hoy).days
    if dias == 1:
        return None
    parte = 0.3 if dias <= 10 else 0.2 if dias <= 60 else 0.1 if dias <= 180 else 0.07
    return min(hoy + dt.timedelta(days=max(1, round(dias * parte))), meta - dt.timedelta(days=1))


def calificar(c, res):
    """solo, con pista, a medias o no. En un caso discutible no hay nota.

    Comprueba que cada cita sea suya y distinta. Que la cita diga lo de la clave lo decide quien la eligió: por eso se imprimen juntas."""
    dijo = frase(res, "respuesta")
    if c.get("discutible"):
        return "conversado", ""
    con_letras = re.fullmatch(r"[A-Ha-h](\s*[,y ]\s*[A-Ha-h])*", dijo)
    if c.get("opciones") and not con_letras and not isinstance(res.get("cubre"), list):
        raise Falta(f"{c['id']}: en respuesta van solo las letras que marcó, como «B» o «A, D». Si contestó con palabras, van tal cual, con «cubre» como en una pregunta abierta: no lo mandes a contestar otra vez")
    if c.get("opciones") and con_letras:
        letras = set(re.findall(r"[A-H]", dijo.upper()))
        ok = set(c["correcta"])
        if letras == ok:
            return ("con pista" if c.get("pistas") or c.get("retomado") else "solo"), ""
        return ("a medias" if letras & ok and not letras - ok else "no"), f"marcó {', '.join(sorted(letras)) or 'nada'}; era {', '.join(sorted(ok))}"
    if not c.get("clave"):
        raise Falta(f"{c['id']}: {SIN_CLAVE}")
    cubre, base = {}, f" {llano(dijo)} "
    for k in res.get("cubre") or []:
        n, cita = (k.get("punto"), frase(k, "cita")) if isinstance(k, dict) else (None, "")
        if not isinstance(n, int) or not 1 <= n <= len(c["clave"]):
            raise Falta(f"{c['id']}, cubre: punto va de 1 a {len(c['clave'])}")
        if palabras(cita) < 2 or f" {llano(cita)} " not in base:
            raise Falta(f"{c['id']}, cubre, punto {n}: la cita tiene que ser un trozo de su respuesta, con sus palabras. Si no lo dijo, no lo cubre")
        if NO_SABE.search(llano(cita)):
            raise Falta(f"{c['id']}, cubre, punto {n}: «{cita}» dice que no lo sabe")
        if any(llano(cita) in llano(o) or llano(o) in llano(cita) for m, o in cubre.items() if m != n):
            raise Falta(f"{c['id']}, cubre, punto {n}: la misma cita no cubre dos puntos. Busca dónde dijo cada uno")
        cubre[n] = cita
    faltan = [f"{n}. {corto(k['dice'], 300)}" for n, k in enumerate(c["clave"], 1) if n not in cubre]
    pares = "; ".join(f"«{corto(v, 60)}» por «{corto(c['clave'][n - 1]['dice'], 60)}»" for n, v in sorted(cubre.items()))
    if not faltan:
        return ("con pista" if c.get("pistas") or c.get("retomado") else "solo"), "cuenta " + pares
    return ("a medias" if cubre else "no"), (f"cuenta {pares}; " if pares else "") + "faltó: " + "; ".join(faltan)


def para_explicar(r, c):
    """El bloque que va tal cual en la explicación: el motivo ya se comprobó antes de mostrar el caso."""
    por = [(f"{k}. {(c.get('opciones') or {}).get(k, '')}", o) for k, o in dict(c.get("descarta") or {}).items() if o in descartes(c)] if c.get("opciones") else [(frase(o, "alternativa"), o) for o in descartes(c)]
    if por:
        return ([f"**La correcta: {', '.join(c['correcta'])}.**"] if c.get("opciones") else []) + ["**Por qué no las otras**"] + [
            f"- **{alt.rstrip('.')}.** " + (f"Para servir necesita que {condicion(o)}. Y el caso dice: «{citado(o)}». " if condicion(o) else f"El dato: «{citado(o)}». ")
            + f"{frase(o, 'pasaria')[:1].upper()}{frase(o, 'pasaria')[1:].rstrip('.')}." for alt, o in por]
    if not c.get("discutible"):
        return []
    if [x for x in r["casos"] if x.get("de") == c["id"] and not x.get("mostrado")]:
        return ["  Dile solo qué gana y qué arriesga con lo suyo. Las posturas van después de la complicación que guardaste"]
    return ["  Dile qué gana y qué arriesga, y usa este bloque sin recomendar una. Si va a haber complicación, guárdala antes y déjalo para después:", "**Cómo lo defiende cada lado**",
            *(f"- **{frase(p, 'nombre').rstrip('.')}.** {frase(p, 'dice').rstrip('.')}." if isinstance(p, dict) else f"- {p}" for p in c.get("posturas") or [])]


def bloque(r, ident):
    """[[otras_c01]]: el bloque entero. Copiado a mano salía recortado."""
    c = buscar(r, ident)
    if not c.get("terminado"):
        raise Falta(f"- [[otras_{ident}]]: todavía no contestó {ident}")
    if not (lineas := [x for x in para_explicar(r, c) if not x.startswith("  ")]):
        raise Falta(f"- [[otras_{ident}]]: no tiene bloque, o va después de la complicación. Quita la marca")
    return "\n".join(lineas)


def terminar(ruta, resultados):
    r = abrir(ruta)
    resultados = resultados if isinstance(resultados, list) else [resultados]
    lineas, hora, sims, hechos = [], ahora(r), [], []
    for res in resultados:
        c = buscar(r, frase(res, "id"))
        if not c.get("mostrado") or not frase(c, "enunciado"):
            raise Falta(f"{c['id']}: no se mostró, así que no hay nada que terminar")
        if c.get("terminado"):
            raise Falta(f"{c['id']}: ya estaba terminado. Un resultado no se cambia; haz otro caso")
        if not frase(res, "respuesta"):
            raise Falta(f"{c['id']}: falta su respuesta, tal como la escribió. Si no lo intentó, usa «dejar»")
        if (hora - dt.datetime.fromisoformat(c["mostrado"])).total_seconds() < SEGUNDOS:
            raise Falta(f"{c['id']}: se mostró hace menos de {SEGUNDOS} segundos. La clave y el caso van antes de su respuesta, no después")
        if res.get("seguridad") not in (*SEGURIDAD, "no dijo") and not c.get("discutible"):
            raise Falta(f"{c['id']}: seguridad es {', '.join(SEGURIDAD)}, o «no dijo». No se lo vuelvas a preguntar: gasta la sesión")
        como, detalle = calificar(c, res)
        c.update(respuesta=frase(res, "respuesta"), seguridad=res.get("seguridad"), resultado=como, terminado=hora.isoformat())
        v = cuando_vuelve(r, hora.date())
        c["vuelve"] = v.isoformat() if v else None
        hechos.append(c)
        # Una fecha por punto: el caso nuevo reemplaza a los anteriores del mismo punto.
        for otro in r["casos"]:
            if otro is not c and otro["punto"] == c["punto"] and otro.get("terminado"):
                otro["vuelve"] = None
        minutos = (hora - dt.datetime.fromisoformat(c["mostrado"])).total_seconds() / 60
        suerte = como == "solo" and res.get("seguridad") == "a la suerte"
        lineas.append(f"- {c['id']}, {c['punto']}: {como}{' (a la suerte: vuelve como un fallo)' if suerte else ''}, {minutos:.0f} min"
                      + (f"; {detalle}" if detalle else "") + (f"; vuelve el {v:%d-%m-%Y}" if v else "; no vuelve antes de la fecha"))
        if c["tipo"] == "simulacro":
            sims.append(c)
        suyo = para_explicar(r, c)
        lineas += ([f"  Va entero en tu explicación con [[otras_{c['id']}]]:"] if any(not x.startswith("  ") for x in suyo) else []) + suyo
    for c in hechos:  # en la misma tanda, manda el peor del punto: un acierto no tapa el fallo de al lado
        peor = min((x for x in hechos if x["punto"] == c["punto"]), key=tier)
        c["vuelve"] = (v.isoformat() if (v := cuando_vuelve(r, hora.date())) else None) if c is peor else None
    cerrar(ruta, r)
    if sims:
        bien = [c for c in sims if c["resultado"] == "solo"]
        firmes = [c for c in bien if c["seguridad"] != "a la suerte"]
        lineas += [f"Acertó {len(bien)} de {len(sims)}, {len(firmes)} sin suerte. Cuenta estas preguntas, escritas por una IA: no dice qué puntaje saldrá en el examen",
                   "Explica todas, también las que acertó"]
        if faltan := [c["id"] for c in vivos(r, hora) if c["tipo"] == "simulacro"]:
            lineas.append(f"{', '.join(faltan)}: sin contestar. Usa «dejar» en esas y explica ya las que contestó, antes de que se vaya")
    return "\n".join(lineas)


# ---------- qué toca y cómo va ----------

def tier(c):
    """Un acierto a la suerte vuelve igual que un fallo. Lo que se conversó no es un fallo."""
    return 1 if c.get("resultado") == "conversado" else 0 if c.get("resultado") != "solo" or c.get("seguridad") == "a la suerte" else 1


def cierres(casos):
    """Cierres que cuentan: sin ayuda, sin suerte, de casos distintos, en días distintos y después del último fallo."""
    dias = set()
    for c in sorted((c for c in casos if fecha(c.get("terminado"))), key=lambda c: (c["terminado"], c["id"])):
        if c.get("resultado") in ("no", "a medias"):
            dias = set()
        elif c.get("tipo") == "cierre" and c.get("resultado") == "solo" and c.get("seguridad") != "a la suerte":
            dias.add(fecha(c["terminado"]))
    return dias


def por_punto(r):
    d = {}
    for c in r["casos"]:
        d.setdefault(c["punto"], []).append(c)
    return d


def hoy(ruta, minutos=45):
    r = abrir(ruta)
    dia, meta = ahora(r).date(), fecha(r.get("fecha_meta"))
    pend = sorted((c for c in r["casos"] if fecha(c.get("vuelve")) and fecha(c["vuelve"]) <= dia), key=lambda c: (tier(c), c["vuelve"], c["id"]))
    unicos = list({c["punto"]: c for c in reversed(pend)}.values())
    unicos.sort(key=lambda c: (tier(c), c["vuelve"], c["id"]))
    hechos = sum(1 for c in r["casos"] if c.get("de") and c.get("tipo") != "sesion" and fecha(c.get("terminado")) == dia)
    caben = max(0, (1 if minutos < 30 else MAX_HOY) - hechos)
    ultima = max((fecha(c.get("terminado")) for c in r["casos"] if fecha(c.get("terminado"))), default=None)
    t = [f"{corto(r.get('tema', 'Tema'))}: {len(r['casos'])} casos" + (f", última sesión hace {(dia - ultima).days} días" if ultima else ", sin sesiones todavía")
         + ("" if not meta else f", faltan {(meta - dia).days} días para la fecha" if meta > dia else ". La fecha es hoy" if meta == dia else ". La fecha ya pasó: pregunta cuál es la nueva y ponla con «meta»")]
    if unicos and caben:
        t.append("Toca hoy, con otros datos y sin ayuda (tipo cierre). No le digas de qué punto es cada uno:")
        t += [f"- {corto(c['punto'])}: «{corto(frase(c, 'titulo'))}», "
              + ("se conversó" if c.get("resultado") == "conversado" else "salió a la suerte" if c.get("resultado") == "solo" and tier(c) == 0 else f"salió {corto(c.get('resultado'), 20)}")
              + f" (\"de\": \"{c['id']}\")" for c in unicos[:caben]]
        if len(unicos) > caben:
            t.append(f"Los otros {len(unicos) - caben} esperan a otra sesión. No los sumes a esta")
    else:
        t.append("Hoy ya hizo sus repasos" if unicos else "Hoy no toca repasar nada")
    sueltos = [c for c in pendientes(r) if frase(c, "enunciado")]
    if sueltos:
        t.append("Quedó sin contestar, por si lo quiere retomar. Ya lo leyó, así que no cuenta como sin ayuda: " + ", ".join(f"{c['id']} ({corto(c['punto'], 40)})" for c in sueltos[-3:]) + (f" y {len(sueltos) - 3} más" if len(sueltos) > 3 else ""))
    return "\n".join(t)


def estado(ruta):
    r = abrir(ruta)
    t, dia = ["| Punto | Casos | Cierres sin ayuda | Cómo va | Vuelve |", "|---|---|---|---|---|"], ahora(r).date()
    for punto, casos in por_punto(r).items():
        n, malos = len(cierres(casos)), [c for c in casos if c.get("terminado") and tier(c) == 0]
        abiertos = sum(1 for c in casos if c in pendientes(r))
        discutible = all(c.get("discutible") is True for c in casos)
        v = min((fecha(c["vuelve"]) for c in casos if c.get("vuelve")), default=None)
        como = "se conversa, no se califica" if discutible else "listo" if n >= CIERRES else "falta" + (f"; {len(malos)} que no salieron solos" if malos else "")
        t.append(f"| {corto(punto)} | {len(casos)} | {'no aplica' if discutible else f'{min(n, CIERRES)} de {CIERRES}'} | {como}{f'; {abiertos} sin contestar' if abiertos else ''} | {'sin fecha' if not v else f'{v:%d-%m-%Y}' if v > dia else 'hoy' if v == dia else f'{dia + dt.timedelta(days=1):%d-%m-%Y}, atrasado desde el {v:%d-%m}'} |")
    ex = r.get("examen") if isinstance(r.get("examen"), dict) else {}
    if ex.get("temas"):
        vistos = {c.get("tema") for c in r["casos"]}
        if sin_ver := [k for k in ex["temas"] if k not in vistos]:
            t.append("\nTemas de la guía que todavía no tocó: " + ", ".join(map(corto, sin_ver)) + ". Mientras falten, el examen no está listo aunque los puntos lo estén")
    sims = [c for c in r["casos"] if c.get("tipo") == "simulacro" and c.get("terminado")]
    sin = [c for c in sims if c.get("reloj") is False]
    dias = {fecha(c["terminado"]) for c in sin}
    con = [c for c in sims if c.get("reloj") is not False and fecha(c["terminado"]) in dias]
    if sin:
        bien = lambda xs: sum(c.get("resultado") == "solo" and c.get("seguridad") != "a la suerte" for c in xs)
        t.append(f"\nEl día que comparó, sin contar la suerte: con reloj {bien(con)} de {len(con)}; sin reloj, {bien(sin)} de {len(sin)}. "
                 + ("Si sin reloj sale mejor, pesa leer y el tiempo; si sale igual, pesa decidir" if min(len(con), len(sin)) >= PAR_RELOJ
                    else f"Hacen falta {PAR_RELOJ} de cada lado, el mismo día, para decir algo: todavía no concluyas"))
    t.append(f"\nUn punto está listo con {CIERRES} cierres sin ayuda, de casos distintos y en días distintos, después del último fallo. Ningún número de aquí anticipa un puntaje")
    return "\n".join(t)


def cambiar_meta(ruta, meta):
    r = abrir(ruta)
    if meta != "ninguna" and not (fecha(meta) and len(meta) == 10):
        raise Falta("La fecha va como AAAA-MM-DD, o «ninguna»")
    r["fecha_meta"] = None if meta == "ninguna" else meta
    for casos in por_punto(r).values():  # lo que no alcanzaba a volver antes de la fecha anterior
        hechos = [c for c in casos if c.get("terminado")]
        if hechos and not any(fecha(c.get("vuelve")) for c in casos) and (v := cuando_vuelve(r, ahora(r).date())):
            max(hechos, key=lambda c: (c["terminado"], c["id"]))["vuelve"] = v.isoformat()
    cerrar(ruta, r)
    return f"Fecha: {meta}. Vale para los repasos que se anoten desde ahora"


def nuevo(ruta, tema, para_que, meta, zona):
    if Path(ruta).exists():
        raise Falta(f"{ruta} ya existe. Ábrelo con «hoy»")
    if meta and not (fecha(meta) and len(meta) == 10):
        raise Falta("--fecha-meta va como AAAA-MM-DD")
    Path(ruta).parent.mkdir(parents=True, exist_ok=True)
    cerrar(ruta, {"version": 1, "tema": tema, "para_que": para_que, "fecha_meta": meta, "zona": zona, "casos": []})
    return f"Creado {ruta}"


def examen(ruta, ex):
    r = abrir(ruta)
    f = []
    if (mal := fuente_mal(frase(ex, "fuente"))) and not re.fullmatch(r"sin guía: .{10,}", frase(ex, "fuente")):
        f.append(f"fuente: {mal}; o «sin guía: por qué», como en una entrevista")
    for k in ("preguntas", "minutos"):
        if isinstance(ex.get(k), bool) or not isinstance(ex.get(k), (int, float)) or not math.isfinite(ex[k]) or ex[k] <= 0:
            f.append(f"{k}: un número, sacado de la guía")
    for k in ("palabras_min", "palabras_max"):
        if not isinstance(ex.get(k), int) or ex[k] <= 0:
            f.append(f"{k}: cuánto miden los enunciados. Si la guía no lo dice, cuenta una pregunta oficial de muestra y pon un cuarto menos y un cuarto más")
    if not re.fullmatch(r"[a-z]{2}", frase(ex, "idioma")):
        f.append("idioma: el del examen, como en o es")
    if ex.get("palabras_min") and isinstance(ex.get("palabras_max"), int) and isinstance(ex["palabras_min"], int) and ex["palabras_max"] < ex["palabras_min"]:
        f.append("palabras_max: es menor que palabras_min")
    if not isinstance(ex.get("temas", {}), dict):
        f.append("temas: va como {\"tema\": peso}")
    if "opciones" in ex and (not isinstance(ex["opciones"], int) or not 3 <= ex["opciones"] <= 8):
        f.append("opciones: cuántas trae cada pregunta de una sola respuesta, de 3 a 8")
    if palabras(frase(ex, "estilo")) < 3:
        f.append("estilo: cómo son las preguntas, según la guía")
    if f:
        raise Falta("Falta en el formato del examen:\n" + "\n".join(f"- {x}" for x in f))
    r["examen"] = {k: ex[k] for k in ("fuente", "preguntas", "minutos", "palabras_min", "palabras_max", "idioma", "estilo", "opciones", "temas") if k in ex}
    cerrar(ruta, r)
    return f"Formato guardado: {ex['minutos'] / ex['preguntas']:.1f} minutos por pregunta, enunciados de {ex['palabras_min']} a {ex['palabras_max']} palabras, en «{ex['idioma']}»" + ("" if ex["idioma"] in ("en", "es") else ". Ese idioma no lo puedo comprobar: míralo tú")


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    s = p.add_subparsers(dest="orden", required=True)
    n = s.add_parser("nuevo")
    n.add_argument("registro")
    n.add_argument("--tema", required=True)
    n.add_argument("--para-que", required=True)
    n.add_argument("--fecha-meta")
    n.add_argument("--zona", default="America/Lima")
    for orden, extra in (("examen", "archivo"), ("meta", "fecha"), ("hoy", None), ("guardar", "archivo"), ("mensaje", "archivo"), ("reloj", "id"), ("pista", "id"), ("dejar", "id"), ("terminar", "archivo"), ("estado", None)):
        x = s.add_parser(orden)
        x.add_argument("registro")
        if extra:
            x.add_argument(extra, **({"nargs": "?"} if orden == "reloj" else {}))
        if orden == "guardar":
            x.add_argument("--debiles", type=lambda v: [int(n) for n in re.findall(r"\d+", v)], help="los números de las alternativas más débiles, ya mejoradas")
        if orden == "hoy":
            x.add_argument("--minutos", type=int, default=45)
    a = p.parse_args()
    for canal in (sys.stdin, sys.stdout, sys.stderr):
        if hasattr(canal, "reconfigure"):
            canal.reconfigure(encoding="utf-8")
    try:
        with contextlib.nullcontext() if a.orden in ("hoy", "estado", "reloj") else turno(a.registro):
            print({"nuevo": lambda: nuevo(a.registro, a.tema, a.para_que, a.fecha_meta, a.zona), "examen": lambda: examen(a.registro, leer(a.archivo)),
                   "meta": lambda: cambiar_meta(a.registro, a.fecha), "hoy": lambda: hoy(a.registro, a.minutos), "guardar": lambda: guardar(a.registro, leer(a.archivo, (list, dict)), a.debiles),
                   "mensaje": lambda: mensaje(a.registro, sys.stdin.read() if a.archivo == "-" else Path(a.archivo).read_text(encoding="utf-8-sig")), "dejar": lambda: dejar(a.registro, a.id), "reloj": lambda: reloj(a.registro, a.id), "pista": lambda: pista(a.registro, a.id),
                   "terminar": lambda: terminar(a.registro, leer(a.archivo, (list, dict))), "estado": lambda: estado(a.registro)}[a.orden]())
    except Falta as f:
        sys.exit(str(f))
    except PermissionError as e:
        sys.exit(f"No tengo permiso para escribir en {Path(e.filename or a.registro).parent}. Copia el registro a una carpeta donde sí se pueda, y sigue ahí")
    except FileNotFoundError as e:
        sys.exit(f"No encuentro {e.filename}. Es un archivo que escribes tú: revisa la ruta")
    except (TypeError, ValueError, KeyError, IndexError, AttributeError, RecursionError, OSError) as e:
        sys.exit(f"Un dato no tiene la forma esperada ({type(e).__name__}: {corto(e)}). No se guardó nada; mira los ejemplos de assets")


if __name__ == "__main__":
    main()
