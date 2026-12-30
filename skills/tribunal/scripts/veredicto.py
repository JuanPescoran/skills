#!/usr/bin/env python3
"""Comprueba que el veredicto siga las reglas y escribe el archivo para la persona. No usa internet.

  python veredicto.py revisar expediente.json --salida veredicto.md
  python veredicto.py ronda expediente.json        qué quedó abierto y si conviene pedir otra ronda
  python veredicto.py corto respuesta.txt          si el modo rápido cabe en 200 palabras

assets/expediente.ejemplo.json muestra el formato. Sale con 0 si está bien, 1 si falta algo y 2 si no se puede leer."""
import argparse
import datetime as dt
import json
import pathlib
import re
import sys
import unicodedata

ESTADOS = ("resiste", "herida", "cayó", "sin resolver")
VEREDICTOS = ("pasa", "pasa con condiciones", "primero pruébalo", "no pasa")
DECIDEN, PESOS = {"dato", "propio", "experiencia"}, {"dato", "propio", "experiencia", "testimonio", "opinión"}
FECHA = re.compile(r"(\d{4})(?:-(\d{2}))?(?:-(\d{2}))?|sin fecha, vista el (\d{4}-\d{2}-\d{2})")
SOLAS, TOPE, POR_RONDA = 2, 4, 2  # vueltas y agentes sin pedir permiso, y agentes de cada ronda de más
SI = re.compile(r"^\W*(s[ií]|ya|ok(ay|ey)?|dale|vale|adelante|contin[uú]a|sigue|listo|aprobad[oa]|apruebo|claro|por supuesto|de acuerdo|h[aá]zlo)(?!\w)", re.IGNORECASE)
REPARO = re.compile(r"\b(no|ni|nunca|pero|antes|todav[ií]a|a[uú]n|esp[eé]ra\w*|cierr\w*|cerr\w*|d[eé]ja\w*|basta|suficiente|hasta ah[ií]|fue|ya est[aá]|mejor|luego|despu[eé]s|ma[ñn]ana)\b|[?¿]", re.IGNORECASE)
URL = re.compile(r"https?://[^\s<>\"\\]+")


def plano(texto):
    return unicodedata.normalize("NFKD", str(texto or "")).encode("ascii", "ignore").decode().lower()


def texto(d, clave):
    v = d.get(clave)
    return v.strip() if isinstance(v, str) else ""


def filas(d, clave):
    v = d.get(clave)
    return [x for x in v if isinstance(x, dict)] if isinstance(v, list) else []


def frases(d, clave):
    v = d.get(clave)
    return [str(x).strip() for x in v if str(x).strip()] if isinstance(v, list) else []


def fecha_vale(valor):
    m = FECHA.fullmatch(str(valor or "").strip())
    if not m:
        return False
    a, mes, dia = (m[4].split("-") if m[4] else (m[1], m[2] or "01", m[3] or "01"))
    try:
        return dt.date(int(a), int(mes), int(dia)) <= dt.date.today() + dt.timedelta(1)
    except ValueError:
        return False


def partes(nombre):
    """El nombre entero y cada par de palabras seguidas: «Banco Andino Sur» también se delata con «andino sur»."""
    p = plano(nombre).split()
    return {" ".join(p)} - {""} | {" ".join(p[i:i + 2]) for i in range(len(p) - 1)}


def fuerte(pruebas, lado):
    """Una prueba de peso, abierta y de quien no gana con ella, o tres testimonios de páginas distintas."""
    valen = [p for p in pruebas if p.get("lado") == lado and p.get("interesado") is False and (p.get("abierta") is True or p.get("peso") == "propio")]
    casos = {re.sub(r"/*(#.*)?$", "", texto(p, "url")) for p in valen if p.get("peso") == "testimonio"} - {""}
    return any(p.get("peso") in DECIDEN for p in valen) or len(casos) >= 3


def permitidos(e, afirmaciones):
    """Los veredictos que admite el estado de cada afirmación. La prueba decide; no se elige."""
    sosten = {a.get("estado") for a in afirmaciones if a.get("sostiene") is True}
    if "cayó" in sosten:
        return {"no pasa", "pasa con condiciones"} if texto(e, "version") and texto(e, "ataque") else {"no pasa"}
    if "sin resolver" in sosten:
        return {"primero pruébalo"}
    return {"pasa con condiciones"} if {a.get("estado") for a in afirmaciones} & {"cayó", "herida"} else {"pasa"}


def revisar(e):
    f, afirmaciones = [], filas(e, "afirmaciones")

    def pide(bien, que):
        if not bien:
            f.append(que)

    for clave in ("idea", "razon", "hasta_cuando"):
        pide(texto(e, clave), f"{clave}: está vacío")
    nada = filas(e, "no_dicho")
    pide(len(nada) >= 3, f"no_dicho: hay {len(nada)} y hacen falta tres cosas que la persona no mencionó")
    for i, x in enumerate(nada, 1):
        pide(all(texto(x, k) for k in ("que", "por_que", "caro_cuando")), f"no_dicho {i}: lleva que, por_que y caro_cuando, el momento en que se vuelve caro")
    sostienen, vistos = [a for a in afirmaciones if a.get("sostiene") is True], set()
    pide(sostienen, "afirmaciones: ninguna sostiene la idea. Marca las que, si son falsas, la dejan sin sentido")
    abiertas = {texto(x, "id") for x in filas(e, "abierto")}
    for a in afirmaciones:
        ident, estado, pruebas = texto(a, "id") or "sin id", a.get("estado"), filas(a, "pruebas")
        pide(ident not in vistos and ident != "sin id", f"{ident}: cada afirmación lleva un id que no se repite")
        vistos.add(ident)
        pide(isinstance(a.get("sostiene"), bool), f"{ident}: sostiene es true o false, sin comillas")
        pide(texto(a, "la_tumbaria"), f"{ident}: falta la_tumbaria, qué prueba la haría caer. Se escribe antes de buscar")
        pide(texto(a, "razon"), f"{ident}: falta la razón de su estado")
        pide(estado in ESTADOS, f"{ident}: el estado es {', '.join(ESTADOS)}")
        for p in pruebas:
            que = texto(p, "dice")[:50] or "sin texto"
            pide(p.get("lado") in ("contra", "favor"), f"{ident}, «{que}»: lado es contra o favor")
            pide(isinstance(p.get("interesado"), bool) and isinstance(p.get("abierta"), bool), f"{ident}, «{que}»: interesado y abierta son true o false, sin comillas")
            pide(p.get("peso") in PESOS, f"{ident}, «{que}»: peso es {', '.join(sorted(PESOS))}")
            pide(fecha_vale(p.get("fecha")), f"{ident}, «{que}»: falta la fecha, o es futura. Si la página no la trae: «sin fecha, vista el AAAA-MM-DD»")
            enlace = URL.fullmatch(texto(p, "url"))
            if p.get("peso") == "propio":
                pide(texto(p, "donde"), f"{ident}, «{que}»: falta donde, qué trajo la persona")
                pide(enlace or not texto(p, "url"), f"{ident}, «{que}»: el enlace empieza con http:// o https://")
            else:
                pide(enlace, f"{ident}, «{que}»: falta el enlace, o no empieza con http:// o https://")
        if estado == "resiste":
            pide(fuerte(pruebas, "favor"), f"{ident}: no resiste todavía. Le falta una prueba de peso a favor, abierta y con interesado en false, que es cuando quien lo dice no gana con que le creas. Si no hay, es «sin resolver»")
            pide(not fuerte(pruebas, "contra"), f"{ident}: hay una prueba fuerte en contra. Está herida o cayó")
        elif estado in ("herida", "cayó"):
            pide(fuerte(pruebas, "contra"), f"{ident}: dice «{estado}» y no hay prueba de peso en contra, abierta y con interesado en false. Si no hay, es «sin resolver»")
        elif estado == "sin resolver":
            pide(ident in abiertas, f"{ident}: quedó sin resolver y no está en «abierto», con la forma de resolverla")
    v = e.get("veredicto")
    pide(v in VEREDICTOS, f"veredicto: es {', '.join(VEREDICTOS)}")
    if v in VEREDICTOS and sostienen:
        puede = permitidos(e, afirmaciones)
        pide(v in puede, f"veredicto: no puede ser «{v}». Con estos estados admite: {', '.join(x for x in VEREDICTOS if x in puede)}"
             + (". Para «pasa con condiciones» faltan version y ataque: la idea rearmada y qué dijo el segundo ataque" if puede == {"no pasa"} else ""))
    pide(v != "pasa con condiciones" or frases(e, "condiciones"), "condiciones: di qué tiene que cambiar")
    pide(v != "no pasa" or texto(e, "version") or texto(e, "reabrir"), "Un «no pasa» deja algo: la versión que sí pasaría, o qué tendría que cambiar para reabrirla")
    pide(filas(e, "abierto"), "abierto: di al menos una cosa que no se pudo comprobar, y cómo")
    for i, x in enumerate(filas(e, "abierto"), 1):
        pide(all(texto(x, k) for k in ("duda", "como_resolverla", "cuesta")) and isinstance(x.get("con_busqueda"), bool), f"abierto {i}: lleva duda, como_resolverla, cuesta, y con_busqueda en true o false")
    pide(isinstance(e.get("nombres_ocultos"), list), "nombres_ocultos: es una lista con los nombres que no debían salir; vacía si no había ninguno")
    rondas = filas(e, "rondas")
    con_enlace = any(texto(p, "url") for a in afirmaciones for p in filas(a, "pruebas"))
    pide(frases(e, "busquedas") or not con_enlace, "busquedas: copia todas las que se hicieron, también las de los agentes")
    for busqueda in frases(e, "busquedas"):
        for nombre in frases(e, "nombres_ocultos"):
            if any(re.search(rf"(?<!\w){re.escape(x)}(?!\w)", plano(busqueda)) for x in partes(nombre)):
                f.append(f"Una búsqueda llevó un nombre que no debía salir: «{busqueda[:80]}». Díselo a la persona, y quita ese nombre de la lista solo si ella dice que podía salir")
    pide(rondas and all(type(r.get("agentes")) is int and r["agentes"] >= 0 for r in rondas), "rondas: anota cada vuelta con sus agentes. Sin agentes, pon 0")
    usados = sum(r["agentes"] for r in rondas[:SOLAS] if type(r.get("agentes")) is int)
    pide(usados <= TOPE, f"rondas: las dos primeras usaron {usados} agentes y el tope es {TOPE}")
    for n, r in enumerate(rondas, 1):
        if n > SOLAS:
            p = r.get("permiso") if isinstance(r.get("permiso"), dict) else {}
            dijo = texto(p, "palabras")
            pide(r.get("agentes") in range(POR_RONDA + 1), f"ronda {n}: son {POR_RONDA} agentes como máximo")
            pide(texto(p, "pregunta") and SI.match(dijo) and not REPARO.search(dijo), f"ronda {n}: pide su propio sí. Guarda en permiso la pregunta y el trozo de su respuesta que dice que sí")
            pide(re.search(rf"\bronda {n}\b", texto(p, "pregunta"), re.IGNORECASE), f"ronda {n}: la pregunta es la que imprime «ronda», que empieza con «Ronda {n}»")
    return f


def ronda(e):
    """(código, texto) para decidir si se ofrece otra ronda."""
    sin = {texto(a, "id"): texto(a, "texto") for a in filas(e, "afirmaciones") if a.get("estado") == "sin resolver"}
    abiertas = [x for x in filas(e, "abierto") if texto(x, "id") in sin]
    if not sin:
        return 1, "Nada quedó sin resolver. No ofrezcas otra ronda: entrega el veredicto."
    busca, prueba = [x for x in abiertas if x.get("con_busqueda") is True], [x for x in abiertas if x.get("con_busqueda") is not True]
    lineas = [f"Sin resolver: {len(sin)}"] + [f"- {k}: {v}" for k, v in sin.items()]
    if prueba:
        lineas += ["", "Buscar más no lo resuelve. Propón la prueba:"] + [f"- {texto(x, 'id')}: {texto(x, 'como_resolverla')} ({texto(x, 'cuesta')})" for x in prueba]
    if not busca:
        return 1, "\n".join(lineas)
    hechas = filas(e, "rondas")
    if len(hechas) > 1 and not frases(hechas[-1], "cambio"):
        lineas += ["", "OJO: la última ronda no cambió nada. Díselo antes de pedirle otra."]
    dudas = "; ".join(texto(x, "duda") for x in busca)
    return 0, "\n".join(lineas + ["", f"Pregúntale: «Ronda {max(len(hechas), SOLAS) + 1}: quedó sin resolver {dudas}. Son {POR_RONDA} agentes más, solo sobre eso. ¿La hago?»", "Para hasta que conteste."])


def celda(valor):
    """El texto puede venir de una página: sale sin enlaces, imágenes ni HTML que funcionen."""
    limpio = " ".join(str(valor or "").replace("|", "/").replace("&", "&amp;").replace("<", "&lt;").split())
    return re.sub(r"([\\`*\[\]])", r"\\\1", limpio).replace("://", "&#58;//")


def enlazar(url):
    for malo, bueno in (("(", "%28"), (")", "%29"), ("|", "%7C"), ("[", "%5B"), ("]", "%5D"), ("`", "%60")):
        url = url.replace(malo, bueno)
    return f"[enlace]({url})"


def escribir(e):
    def una(p):
        lugar = enlazar(texto(p, "url")) if URL.fullmatch(texto(p, "url")) else celda(p.get("donde"))
        return f"{celda(p.get('dice'))} ({lugar}, {celda(p.get('peso'))}, {celda(p.get('fecha'))}{', lo dice quien gana con eso' if p.get('interesado') else ''})"

    def detalle(a):
        lados = [(titulo, [una(p) for p in filas(a, "pruebas") if p.get("lado") == lado]) for titulo, lado in (("En contra", "contra"), ("A favor", "favor"))]
        return ["", f"### {celda(a.get('id'))}. {celda(a.get('texto'))}", ""] + [x for titulo, hay in lados for x in ([f"**{titulo}**", ""] + [f"- {p}" for p in hay] if hay else [f"**{titulo}:** sin evidencia"]) + [""]][:-1]

    s = [f"# {celda(e.get('idea'))}", "", f"**Veredicto: {e.get('veredicto')}.** {celda(e.get('razon'))}", "", f"**Puedes echarte atrás sin costo:** {celda(e.get('hasta_cuando'))}", "",
         "## Lo que no estaba dicho", "", "| Qué | Por qué cambia la decisión | Cuándo se vuelve caro |", "|---|---|---|"]
    s += [f"| {celda(x.get('que'))} | {celda(x.get('por_que'))} | {celda(x.get('caro_cuando'))} |" for x in filas(e, "no_dicho")]
    s += ["", "## Afirmación por afirmación", "", "| Afirmación | Queda | Por qué |", "|---|---|---|"]
    s += [f"| {celda(a.get('id'))}. {celda(a.get('texto'))}{' **(la sostiene)**' if a.get('sostiene') is True else ''} | **{celda(a.get('estado'))}** | {celda(a.get('razon'))} |"
          for a in filas(e, "afirmaciones")]
    if frases(e, "condiciones"):
        s += ["", "## Pasa si", ""] + [f"- {celda(x)}" for x in frases(e, "condiciones")]
    if texto(e, "version"):
        s += ["", "## La versión que quedó en pie", "", celda(e["version"])]
    if texto(e, "ataque"):
        s += ["", f"Segundo ataque: {celda(e['ataque'])}"]
    if texto(e, "reabrir"):
        s += ["", "## Qué la haría volver", "", celda(e["reabrir"])]
    s += ["", "## Lo que sigue abierto", "", "| Duda | Cómo resolverla | Cuesta |", "|---|---|---|"]
    s += [f"| {celda(x.get('duda'))} | {celda(x.get('como_resolverla'))} | {celda(x.get('cuesta'))} |" for x in filas(e, "abierto")]
    s += ["", "## Las pruebas"] + [x for a in filas(e, "afirmaciones") for x in detalle(a)]
    n = filas(e, "rondas")
    return "\n".join(s + ["", f"{len(n)} rondas, {sum(r['agentes'] for r in n if isinstance(r.get('agentes'), int))} agentes, {celda(e.get('fecha'))}. "
                          "Esto dice qué se intentó contra la idea y qué quedó en pie, no que sea infalible.", ""])


def main():
    for salida in (sys.stdout, sys.stderr):
        if hasattr(salida, "reconfigure"):
            salida.reconfigure(encoding="utf-8", errors="replace")
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("accion", choices=("revisar", "ronda", "corto"))
    a.add_argument("archivo", type=pathlib.Path)
    a.add_argument("--salida", type=pathlib.Path, help="con revisar: dónde escribir el archivo para la persona")
    a.add_argument("--tope", type=int, default=200, help="con corto: palabras como máximo")
    p = a.parse_args()
    try:
        crudo = p.archivo.read_text(encoding="utf-8-sig")
        e = {} if p.accion == "corto" else json.loads(crudo)
    except (OSError, UnicodeDecodeError, ValueError, RecursionError) as error:
        print(f"{p.archivo}: no se puede leer ({type(error).__name__}).", file=sys.stderr)
        return 2
    if not isinstance(e, dict):
        print("El expediente es un objeto como el de assets/expediente.ejemplo.json.", file=sys.stderr)
        return 2
    if p.accion == "corto":
        limpio = re.sub(r"\]\([^)]*\)|https?://\S+", " ", crudo)
        n = max(len(limpio.split()), len(re.findall(r"[^\W_]+(?:[.,:]\d+)*", limpio))) if re.search(r"\w", limpio) else 0
        if not n:
            print(f"{p.archivo}: está vacío.", file=sys.stderr)
            return 2
        print(f"{n} palabras" + (f". El tope es {p.tope}: deja lo que mueve la decisión" if n > p.tope else ""))
        return int(n > p.tope)
    if p.accion == "ronda":
        codigo, dicho = ronda(e)
        print(dicho)
        return codigo
    faltas = revisar(e)
    if faltas:
        print("Falta corregir:\n" + "\n".join(f"- {x}" for x in faltas))
        return 1
    if p.salida:
        if p.salida.resolve() == p.archivo.resolve():
            print("--salida necesita otro nombre.", file=sys.stderr)
            return 2
        p.salida.write_text(escribir(e), encoding="utf-8", newline="\n")
    print(f"Veredicto: {e['veredicto']}. Cumple las reglas" + (f". Escrito en {p.salida}" if p.salida else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())
