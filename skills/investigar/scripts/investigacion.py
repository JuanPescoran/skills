"""Comprueba una investigación contra su bitácora y escribe los archivos que se guardan.

Uso:
  python investigacion.py revisar investigacion.json --respuesta respuesta.md --privado "Banco Tal, servidor-01"
  python investigacion.py escribir investigacion.json --respuesta respuesta.md --nada-privado --salida carpeta-nueva

«escribir» revisa primero y no escribe si falta algo. assets/investigacion.ejemplo.json muestra el formato.
No usa internet: comprueba que lo entregado coincida con lo anotado, no que lo anotado sea verdad.
Sale con 0 si está bien, 1 si falta algo y 2 si no se puede leer."""
import argparse
import datetime
import html
import json
import pathlib
import re
import sys
import unicodedata

PARA = ("estado", "contra", "nuevo", "fuente")
MINIMO = {"rapida": 1, "normal": 2, "a fondo": 2}
PAGINAS = {"rapida": 5, "normal": 15, "a fondo": 40}
LEIDO = ("completo", "una parte", "resumen")
ESTADOS = ("vigente", "en duda", "vencida")
QUE_PASO = ("sigue igual", "cambió", "no la usé")
LABORATORIOS = {"Anthropic": ("anthropic.com", "claude.com"), "OpenAI": ("openai.com",), "Google": ("google.com", "google.dev", "deepmind.google", "withgoogle.com")}
CAPAS = {"define": "quien lo creó o lo mantiene", "ensena": "su curso o preparación oficial", "examina": "la guía del examen o el programa",
         "hace": "cómo lo construyen", "cuenta": "entrevistas o charlas de quien lo hizo", "mide": "quien lo midió sin venderlo"}
PARTES = {"contra": (r"(?:(?:que|lo que) (?:esta|hay|tiene) )?en contra\b|(?:the case )?against\b", "Qué está en contra"),
          "nuevo": (r"(?:que hay de |lo (?:mas )?)?nuevo\b|novedades\b|what'?s new\b", "Lo nuevo"),
          "aprende": (r"donde se (?:aprende|estudia|ensena)\b|where to learn\b", "Dónde se aprende"),
          "necesito": (r"necesito\b|what i need\b", "Necesito de ti")}
MESES = r"\b(?:enero|febrero|marzo|abril|mayo|junio|julio|agosto|septiembre|setiembre|octubre|noviembre|diciembre|january|february|march|april|may|june|july|august|september|october|november|december|20\d\d-\d\d)\b"
CORTE = r"\s*(?:#{1,6}\s|\*\*|__)|\W*(?:que lo sostiene|cambiaria de idea|ya no se recomienda|se contradicen|sin comprobar|referencias|bibliografia|" + "|".join(p for p, _ in PARTES.values()) + ")"


def plano(t):
    t = "".join(c for c in unicodedata.normalize("NFKD", str(t).lower()) if not unicodedata.combining(c))
    return re.sub(r"[‘’ʼ`´]", "'", re.sub(r"[‐-―−]", "-", t))


def compacto(t):
    """Solo letras y números, de cualquier alfabeto: así no estorban las comillas, el formato ni las etiquetas de Crossref."""
    return re.sub(r"[\W_]", "", plano(re.sub(r"</?\w[^<>]*>", "", html.unescape(str(t)))))


def lista(d, clave):
    v = d.get(clave) if isinstance(d, dict) else None
    return [x for x in v if isinstance(x, dict)] if isinstance(v, list) else []


def vale(d, clave):
    return str(d.get(clave) or "").strip()


def fecha(x):
    try:
        return datetime.date.fromisoformat(str(x))
    except ValueError:
        return None


def partes(u):
    """Servidor, ruta y consulta de un enlace, sin usuario, puerto ni ancla."""
    u = re.sub(r"^(?=www\.)|^(?=//)", lambda _: "https://" if str(u).lower().startswith("www.") else "https:", str(u).strip(), flags=re.I)
    m = re.match(r"https?://(?:[^/?#@\\]*@)?([^/?#:\\]+)(?::\d+)?([^?#]*)(?:\?([^#]*))?", u, re.I)
    return (re.sub(r"^www\.", "", m[1].lower()), m[2], m[3] or "") if m else ("", "", "")


def direccion(u):
    """La misma página escrita de dos formas cuenta como una."""
    host, ruta, consulta = partes(u)
    host = re.sub(r"^dx\.", "", host)
    ruta = re.sub(r"(?:%[0-9A-Fa-f]{2})+", lambda m: bytes.fromhex(m[0].replace("%", "")).decode("utf-8", "replace"), ruta).rstrip("/")
    if host == "arxiv.org":
        ruta, consulta = re.sub(r"^/(?:abs|pdf|html)/(\d{4}\.\d{4,5})(?:v\d+)?(?:\.pdf)?$", r"/abs/\1", ruta), ""
    if host == "doi.org":
        ruta = ruta.lower()
    return host + ruta + (f"?{consulta}" if consulta else "")


def solo_doi(x):
    return re.sub(r"^(?:https?://)?(?:dx\.)?doi\.org/|^doi:\s*", "", str(x or "").strip(), flags=re.I)


def enlace_doi(r):
    return "https://doi.org/" + solo_doi(r.get("doi")) if vale(r, "doi") else ""


def enlaces(texto, conocidos=()):
    """Los enlaces de un texto. Primero reconoce los que ya están anotados, porque un enlace puede terminar en casi cualquier carácter."""
    salida, claves = [], {direccion(u) for u in conocidos}
    for u in sorted(filter(None, conocidos), key=len, reverse=True):
        texto, veces = re.subn(re.escape(u) + r"(?![\w/%?=&#~+@\\-]|[.:,;!][\w])", " ", texto)
        salida += [u] if veces else []
    for u in re.findall(r"(?:https?:/|\bwww\.|(?<=\]\()//)[^\s<>\"“”«»…—。，、]+", texto, re.I):
        u = entero = u.split("](")[0]
        while entero and direccion(entero) not in claves and re.search(r"[.,;:!?*_'’`)\]}|]$", entero):
            entero = entero[:-1]
        if direccion(entero) not in claves:
            entero = u.rstrip(".,;:!?*_'’`]}|")
            while entero.endswith(")") and entero.count(")") > entero.count("("):
                entero = entero[:-1].rstrip(".,;:!?*_'’`]}|")
        salida.append(entero)
    return list(dict.fromkeys(salida))


def seccion(respuesta, cual):
    """El texto de una parte de la respuesta, o None si no está. Acepta con o sin número, tildes y formato."""
    dentro = None
    for linea in unicodedata.normalize("NFC", respuesta).splitlines():
        liso = plano(linea)
        if dentro is None:
            if m := re.match(rf"\W*(?:\d+\W+)?(?:{PARTES[cual][0]})", liso):
                dentro = [linea[m.end():]]
        elif re.match(CORTE, liso) and not re.match(r"\s*[-*+]\s", liso):
            break
        else:
            dentro.append(linea)
    return None if dentro is None else "\n".join(dentro)


def textos(x):
    """Todos los textos de la bitácora, tal como se escribieron."""
    if isinstance(x, dict):
        return [t for v in x.values() for t in textos(v)]
    return [t for v in x for t in textos(v)] if isinstance(x, list) else [str(x)]


def revisar_referencia(r, n, respuesta, abiertas, cerradas):
    f, d, t = [], r.get("datos") if isinstance(r.get("datos"), dict) else {}, vale(r, "texto")
    nombre = f"referencia {n} ({solo_doi(r.get('doi')) or vale(d, 'titulo')[:40] or 'sin DOI'})"
    if not t:
        return [f"{nombre}: falta el texto"]
    if compacto(t) not in compacto(respuesta):
        f.append(f"{nombre}: el texto revisado no es el que está en la respuesta; tienen que ser iguales")
    if r.get("leido") not in LEIDO:
        f.append(f"{nombre}: di cuánto leíste: {', '.join(LEIDO)}")
    if r.get("leido") == "resumen" and not {direccion(enlace_doi(r)), direccion(vale(r, "url"))} & set(cerradas):
        f.append(f"{nombre}: solo leíste el resumen. Busca una versión abierta; si no hay, anótala en cerradas y pide la sesión")
    if not isinstance(d.get("apellidos"), list) or not d["apellidos"] or not d.get("anio") or not vale(d, "titulo"):
        return f + [f"{nombre}: en datos faltan apellidos, anio (o «s. f.») o titulo, tal como los da la fuente"]
    de = vale(r, "datos_de")
    if not de or (direccion(de) not in abiertas and not (vale(r, "doi") and solo_doi(r["doi"]).lower() in direccion(de).lower())):
        f.append(f"{nombre}: pon en datos_de la dirección donde viste estos datos, por ejemplo https://api.crossref.org/works/<DOI>")
    liso, junto = plano(t), compacto(t)
    for clave, dicho in (("anio", "el año"), ("volumen", "el volumen"), ("numero", "el número")):
        v = str(d.get(clave) or "").strip()
        if v and not re.search(rf"(?<!\d){re.escape(plano(v))}(?!\d)", liso):
            f.append(f"{nombre}: {dicho} es {v} y no está en el texto")
    if v := re.findall(r"\w+", plano(d.get("paginas") or "")):
        ultimo = v[-1]
        # Vancouver recorta la última página: 710–756 se escribe 710–56.
        if not re.search(rf"(?<!\w){v[0]}(?!\w)", liso) or (len(v) > 1 and not any(re.search(rf"{v[0]}\s*-+\s*{ultimo[i:]}(?!\w)", liso) for i in range(len(ultimo)))):
            f.append(f"{nombre}: las páginas son {d['paginas']} y no están en el texto")
    if compacto(d["titulo"]) not in junto:
        f.append(f"{nombre}: el título no coincide con el de los datos")
    apa = plano(r.get("estilo") or "apa").startswith("apa")
    if apa and vale(d, "fuente") and compacto(d["fuente"]) not in junto:
        f.append(f"{nombre}: la fuente es {d['fuente']} y no está en el texto")
    # APA nombra a todos hasta 20. Los otros estilos recortan antes, así que ahí solo se exige el primero.
    for a in d["apellidos"] if apa and len(d["apellidos"]) <= 20 else d["apellidos"][:1]:
        if compacto(a) not in junto:
            f.append(f"{nombre}: no nombra a {a}")
    if vale(r, "doi") and plano(solo_doi(r["doi"])) not in liso and plano(r.get("estilo") or "") != "vancouver":
        f.append(f"{nombre}: falta el DOI")
    if (d.get("volumen") or d.get("paginas")) and re.search(r"advance online|publicacion anticipada|en prensa|in press", liso.replace(plano(d["titulo"]), "")):
        f.append(f"{nombre}: dice que es una publicación anticipada, pero ya tiene volumen o páginas")
    return f


def revisar_nota(k, n, sirven):
    f, nombre = [], f"nota {n} ({vale(k, 'archivo') or 'sin nombre'})"
    faltan = [c for c in ("archivo", "tema", "afirmacion", "fuente", "revisar", "estado") if not vale(k, c)]
    if faltan:
        return [f"{nombre}: falta {', '.join(faltan)}"]
    if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", str(k["archivo"])):
        f.append(f"{nombre}: archivo va en minúsculas y con guiones, sin carpeta ni extensión")
    if k["estado"] not in ESTADOS:
        f.append(f"{nombre}: estado es {', '.join(ESTADOS)}")
    if not fecha(k["revisar"]):
        f.append(f"{nombre}: revisar va como AAAA-MM-DD")
    elif k["estado"] == "vigente" and fecha(k["revisar"]) <= datetime.date.today():
        f.append(f"{nombre}: revisar ya pasó; pon cuándo hay que volver a mirarla")
    if k["estado"] != "vencida" and direccion(vale(k, "fuente")) not in sirven:
        f.append(f"{nombre}: la fuente tiene que ser una página que abriste y usaste")
    if any("\n" in str(v) for c, v in k.items() if c != "detalle") or re.search(r"^\s*---", str(k.get("detalle") or ""), re.M):
        f.append(f"{nombre}: cada campo va en una sola línea; lo largo va en detalle, sin líneas de guiones")
    return f


def revisar(inv, respuesta, privado=()):
    errores, avisos = [], []
    tamano, practicas = plano(inv.get("tamano") or ""), inv.get("entrega") == "practicas"
    busquedas, paginas, notas = lista(inv, "busquedas"), lista(inv, "paginas"), lista(inv, "notas")
    if not vale(inv, "pregunta"):
        errores.append("pregunta: está vacía")
    if tamano not in PAGINAS:
        errores.append("tamano: rápida, normal o a fondo")
    primera = next((plano(x) for x in respuesta.splitlines() if x.strip()), "")
    if not practicas and not re.match(r"\W*(?:no )?(?:va\b|depende\b|go\b|it depends\b)", primera):
        errores.append("la primera línea no empieza con Va, No va o Depende")

    for n, b in enumerate(busquedas, 1):
        if b.get("para") not in PARA or not vale(b, "consulta") or not vale(b, "con"):
            errores.append(f"búsqueda {n}: lleva para ({', '.join(PARA)}), consulta y con qué herramienta")
    for para in ("contra", "nuevo"):
        distintas, minimo = {compacto(vale(b, "consulta")) for b in busquedas if b.get("para") == para}, MINIMO.get(tamano, 2)
        if len(distintas) < minimo:
            errores.append(f"faltan búsquedas {'en contra' if para == 'contra' else 'de lo nuevo'}: hay {len(distintas)} y van {minimo} o más, distintas")
        parte = seccion(respuesta, para)
        if parte is None:
            errores.append(f"la respuesta no tiene la parte «{PARTES[para][1]}»")
        elif len(re.findall(r"\w+", parte)) < 5:
            errores.append(f"la parte «{PARTES[para][1]}» está vacía; si no encontraste nada, di qué buscaste")
    if (nuevo := plano(seccion(respuesta, "nuevo") or "")) and tamano != "rapida" and not re.search(r"no (?:encontre|hay|vi|aparecio|salio) (?:nada|ningun[ao]? (?:cambio|novedad|reemplazo|anuncio))|nothing new", nuevo):
        if len(re.findall(MESES, nuevo)) < 2:
            errores.append("«Lo nuevo»: nombra al menos dos cosas, cada una con su mes, o di que no encontraste nada y dónde miraste")
        if not practicas and not re.search(r"cambi|chang", nuevo):
            errores.append("«Lo nuevo»: di si por eso cambia la respuesta o el objetivo")
    if practicas and not re.search(r"ya no se recomienda", respuesta, re.I):
        errores.append("la respuesta no tiene la parte «Ya no se recomienda»")

    abiertas, usadas = {}, set()
    for n, p in enumerate(paginas, 1):
        if not partes(vale(p, "url"))[0]:
            errores.append(f"página {n}: falta url")
            continue
        abiertas[direccion(p["url"])] = p
        if p.get("leido") not in LEIDO:
            errores.append(f"{p['url']}: di cuánto leíste: {', '.join(LEIDO)}")
        if p.get("usada") is True:
            usadas.add(direccion(p["url"]))
            if len(vale(p, "sostiene").split()) < 4:
                errores.append(f"{p['url']}: anota en sostiene qué dice la página que apoya tu respuesta")
        elif not vale(p, "motivo"):
            errores.append(f"{p['url']}: di en motivo por qué la descartaste")
    if tamano in PAGINAS and len(paginas) > PAGINAS[tamano]:
        avisos.append(f"abriste {len(paginas)} páginas y el tamaño {inv['tamano']} llega a {PAGINAS[tamano]}")

    referencias = lista(inv, "referencias")
    cerradas = {direccion(c["url"]): c for c in lista(inv, "cerradas") if vale(c, "url")}
    con_doi = {direccion(enlace_doi(r)) for r in referencias if vale(r, "doi")}
    conocidos = [vale(x, "url") for x in paginas + lista(inv, "cerradas")] + [enlace_doi(r) for r in referencias]
    necesito = seccion(respuesta, "necesito") or ""
    pedidos = set(enlaces(necesito, conocidos))
    for u in enlaces(respuesta, conocidos):
        d = direccion(u)
        if "\\" in u or not d:
            errores.append(f"{u}: el enlace está mal escrito")
        elif d in abiertas and d not in usadas:
            avisos.append(f"{u}: en la bitácora figura como descartada; en la respuesta tiene que decir por qué")
        elif d in cerradas and d not in con_doi and d not in abiertas and (u not in pedidos or respuesta.count(u) > necesito.count(u)):
            errores.append(f"{u}: está cerrada y no la leíste; nómbrala solo donde pides entrar")
        elif d not in abiertas and d not in cerradas and d not in con_doi:
            errores.append(f"{u}: está en la respuesta y no figura como abierta")
    if usadas and not enlaces(respuesta):
        errores.append("la respuesta no tiene ningún enlace")
    for d, c in cerradas.items():
        if not vale(c, "aporta") or not vale(c, "nombre"):
            errores.append(f"{c['url']}: di en nombre cómo la llamas en la respuesta, y en aporta qué se gana con entrar")
        elif compacto(c["nombre"]) not in compacto(necesito):
            errores.append(f"{c['nombre']}: está cerrada y «Necesito de ti» no pide entrar")
    if cerradas and not any(len(re.findall(r"\w+", re.sub(r"\]\([^)]*\)|https?://\S+", "", x))) >= 12 and re.search(r"\bcuenta\b|\bsesion\b|\baccount\b|\bsign in\b", plano(x))
                            and any(compacto(vale(c, "nombre")) in compacto(x) for c in cerradas.values() if vale(c, "nombre")) for x in necesito.splitlines()):
        errores.append("«Necesito de ti»: en una línea, pide que entre con su cuenta a la fuente cerrada que más ayudaría y di qué hay ahí")

    if plano(inv.get("tema") or "") == "ia":
        for quien, sitios in LABORATORIOS.items():
            if not any(partes(p["url"])[0] == s or partes(p["url"])[0].endswith("." + s) for p in paginas if direccion(vale(p, "url")) in usadas for s in sitios):
                errores.append(f"tema ia: falta una guía de {quien}, abierta y usada")
    if inv.get("explica"):
        conceptos = [str(x) for x in inv["conceptos"]] if isinstance(inv.get("conceptos"), list) else []
        que_es = respuesta[:m.start()] if (m := re.search(r"^\W*qué lo sostiene", respuesta, re.I | re.M)) else respuesta
        # Que esté definida: después del nombre vienen al menos cuatro palabras en la misma línea.
        sueltos = [x for x in conceptos if not re.search(rf"(?<!\w){re.escape(plano(x))}(?!\w)(?:\W+\w+){{4}}", plano(que_es))]
        if len(set(map(compacto, conceptos))) < 3 or sueltos:
            errores.append("conceptos: explica qué es cada pieza antes de «Qué lo sostiene», tres o más" + (f"; falta {', '.join(sueltos)}" if sueltos else ""))
    if tamano == "a fondo" and not practicas:
        capas = inv.get("capas") if isinstance(inv.get("capas"), dict) else {}
        for capa, que in CAPAS.items():
            v = vale(capas, capa)
            if not (direccion(v) in usadas or any(compacto(v) == compacto(vale(c, "nombre")) for c in cerradas.values() if v) or (plano(v).startswith("no hay") and len(v.split()) >= 5)):
                errores.append(f"capas: en {capa} ({que}) va una página que abriste y usaste, el nombre de una cerrada, o «no hay» y dónde la buscaste")
        if direccion(vale(capas, "examina")) in usadas and not (isinstance(inv.get("titulos"), list) and len(inv["titulos"]) >= 3):
            errores.append("titulos: copia los títulos del temario que abriste en examina, y mira si tu respuesta los toca")
        if len(re.findall(r"\w+", seccion(respuesta, "aprende") or "")) < 5:
            errores.append("la respuesta no tiene la parte «Dónde se aprende», con el curso, el temario y la entrevista que más enseñan")

    for n, r in enumerate(referencias, 1):
        errores += revisar_referencia(r, n, respuesta, abiertas, cerradas)
    cuerpo, *final = re.split(r"^\W*(?:referencias|bibliografía)\b", respuesta, maxsplit=1, flags=re.I | re.M)
    for linea in "".join(final).splitlines():
        if re.search(r"\b(?:19|20)\d\d\b|\bs\. ?f\.", linea) and not enlaces(linea) and not any(compacto(r.get("texto")) in compacto(linea) for r in referencias if vale(r, "texto")):
            errores.append(f"«{linea.strip()[:60]}…»: no está en referencias ni lleva su enlace")
    for n, k in enumerate(notas, 1):
        errores += revisar_nota(k, n, usadas | con_doi)
    nombres = [str(k.get("archivo")) for k in notas]
    if repetidos := {x for x in nombres if nombres.count(x) > 1}:
        errores.append(f"notas: hay dos con el mismo archivo: {', '.join(sorted(repetidos))}")
    if usadas and not notas:
        errores.append("notas: guarda al menos el hallazgo que decide la respuesta")
    for p in lista(inv, "previas"):
        a, paso = vale(p, "archivo"), p.get("que_paso")
        if not a or paso not in QUE_PASO:
            errores.append(f"previas: cada nota vieja lleva archivo y que_paso ({', '.join(QUE_PASO)})")
        elif paso == "sigue igual" and not any(k.get("archivo") == a and k.get("estado") == "vigente" for k in notas):
            errores.append(f"{a}: sigue igual, así que entrégala con la fecha de hoy y otra en revisar")
        elif paso == "cambió" and not (any(k.get("archivo") == a and k.get("estado") == "vencida" for k in notas) and any(k.get("reemplaza") == a for k in notas)):
            errores.append(f"{a}: cambió, así que entrega la vieja con estado vencida y la nueva, con otro nombre y reemplaza: {a}")

    guardado = [plano(t) for t in textos(inv)]
    for x in filter(None, (plano(y).strip() for y in privado)):
        if any(re.search(rf"(?<!\w){re.escape(x)}(?!\w)", t) for t in guardado):
            errores.append(f"«{x}» es privado y aparece en la bitácora, en una búsqueda o en una nota")
    palabras, tope = len(re.sub(r"\]\([^)]*\)|https?://\S+", "", cuerpo).split()), 650 if inv.get("explica") else 450
    if palabras > tope:
        avisos.append(f"la respuesta tiene {palabras} palabras sin las referencias, y el tope es {tope}: recorta")
    return errores, avisos


def celda(x):
    """Texto en una sola línea, sin formato que un visor pueda ejecutar o cargar."""
    return re.sub(r"([\[\]`*!])", r"\\\1", re.sub(r"\s+", " ", str(x or "")).replace("|", "/").replace("<", "‹").replace(">", "›")).strip()


def enlace(p):
    u = re.sub(r"[()<>\\|\s]", lambda m: "%" + m[0].encode().hex().upper(), vale(p, "url"))
    return f"[{celda(p.get('titulo')) or 'sin título'}]({u})" if re.match(r"https?://", u, re.I) else celda(p.get("titulo"))


def bitacora(inv):
    def tabla(titulo, cabecera, filas):
        return ["", f"## {titulo}", "", "| " + " | ".join(cabecera) + " |", "|" + "---|" * len(cabecera), *["| " + " | ".join(x) + " |" for x in filas]] if filas else []
    paginas = lista(inv, "paginas")
    t = [f"# Bitácora: {celda(inv.get('pregunta'))}", "", f"Fecha: {datetime.date.today()}. Tamaño: {celda(inv.get('tamano'))}."]
    t += tabla("Qué busqué", ("Para", "Palabras", "Con"), [[celda(b.get(c)) for c in ("para", "consulta", "con")] for b in lista(inv, "busquedas")])
    t += tabla("Qué usé", ("Página", "Fecha", "Leí", "Sostiene"), [[enlace(p), celda(p.get("fecha")) or "sin fecha", celda(p.get("leido")), celda(p.get("sostiene"))] for p in paginas if p.get("usada") is True])
    t += tabla("Qué descarté", ("Página", "Motivo"), [[enlace(p), celda(p.get("motivo"))] for p in paginas if p.get("usada") is not True])
    capas = inv.get("capas") if isinstance(inv.get("capas"), dict) else {}
    t += tabla("Dónde se estudia", ("Capa", "Qué es", "Dónde"), [[c, CAPAS[c], celda(capas.get(c))] for c in CAPAS if vale(capas, c)])
    if isinstance(inv.get("titulos"), list) and inv["titulos"]:
        t += ["", "Títulos del temario: " + "; ".join(celda(x) for x in inv["titulos"]) + "."]
    t += tabla("Qué estaba cerrado", ("Sitio", "Qué aportaría", "Qué pasó"), [[celda(c.get("nombre")) + " " + celda(c.get("url")), celda(c.get("aporta")), celda(c.get("que_paso"))] for c in lista(inv, "cerradas")])
    if lista(inv, "referencias"):
        t += ["", "## Referencias", "", *[f"- {celda(r.get('texto'))} (leí: {celda(r.get('leido'))})" for r in lista(inv, "referencias")]]
    return "\n".join(t) + "\n"


def campo(x):
    """Un valor de la cabecera. Con dos puntos, almohadilla o un signo al inicio, YAML pide comillas."""
    x = re.sub(r"\s+", " ", str(x)).strip()
    return "'" + x.replace("'", "’") + "'" if re.search(r":(?:\s|$)|\s#|^[\W_]", x) else x


def nota(k):
    campos = [("tema", k["tema"]), ("afirmacion", k["afirmacion"]), ("fuente", k["fuente"]), ("fecha_pagina", k.get("fecha_pagina")),
              ("comprobado", k.get("comprobado") or datetime.date.today()), ("revisar", k["revisar"]), ("estado", k["estado"]), ("reemplaza", k.get("reemplaza"))]
    return "---\n" + "\n".join(f"{a}: {campo(b)}" for a, b in campos if b) + "\n---\n" + (f"\n{str(k['detalle']).strip()}\n" if k.get("detalle") else "")


def escribir(inv, salida):
    carpeta = pathlib.Path(salida).resolve()
    if any((c / "herramientas" / "cerebro.py").exists() for c in (carpeta, *carpeta.parents)):
        return ["la salida está dentro del repositorio de notas; escribe en otra carpeta y guarda desde ahí lo que la persona acepte"]
    archivos = {carpeta / "bitacora.md": bitacora(inv), **{carpeta / "notas" / f"{k['archivo']}.md": nota(k) for k in lista(inv, "notas")}}
    if ya := [str(a) for a in archivos if a.exists() or a.is_symlink()]:
        return [f"ya existe {', '.join(ya)}; usa una carpeta nueva, que aquí no se pisa nada"]
    (carpeta / "notas").mkdir(parents=True, exist_ok=True)
    for a, texto in archivos.items():
        a.write_text(texto, encoding="utf-8", newline="\n")
    print(f"Escribí bitacora.md y {len(archivos) - 1} notas en {carpeta}")
    return []


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    s = p.add_subparsers(dest="accion", required=True)
    for accion, ayuda in (("revisar", "compara la respuesta con la bitácora"), ("escribir", "revisa, y si está bien escribe bitacora.md y las notas")):
        x = s.add_parser(accion, help=ayuda)
        x.add_argument("archivo")
        x.add_argument("--respuesta", required=True)
        g = x.add_mutually_exclusive_group(required=True)
        g.add_argument("--privado", default="", help="nombres, rutas y direcciones del pedido que no pueden salir, separados por comas")
        g.add_argument("--nada-privado", action="store_true", help="el pedido no traía ninguno")
    x.add_argument("--salida", required=True, help="carpeta nueva")
    a = p.parse_args()
    try:
        inv = json.loads(pathlib.Path(a.archivo).read_text(encoding="utf-8-sig"))
        respuesta = pathlib.Path(a.respuesta).read_text(encoding="utf-8-sig")
    except (OSError, ValueError) as x:
        print(f"No pude leer el archivo: {x}", file=sys.stderr)
        return 2
    if not isinstance(inv, dict):
        print("El JSON tiene que ser un objeto, como assets/investigacion.ejemplo.json", file=sys.stderr)
        return 2
    errores, avisos = revisar(inv, respuesta, a.privado.split(","))
    if not errores and a.accion == "escribir":
        errores = escribir(inv, a.salida)
    for titulo, xs in (("Corrige", errores), ("Mira", avisos)):
        if xs:
            print(f"{titulo}:\n" + "\n".join(f"  - {x}" for x in xs))
    if not errores:
        print("La respuesta coincide con la bitácora.")
    return 1 if errores else 0


if __name__ == "__main__":
    for flujo in (sys.stdout, sys.stderr):
        if hasattr(flujo, "reconfigure"):
            flujo.reconfigure(encoding="utf-8")
    sys.exit(main())
