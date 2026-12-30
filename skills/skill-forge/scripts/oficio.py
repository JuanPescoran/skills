"""Comprueba la investigación del oficio y con qué trabaja la skill. Lo usan pasos.py, revisar_contrato.py, crear_skill.py y revisar_skill.py.

La investigación vive en «oficio» del contrato, para que la persona apruebe viendo qué se tomó de cada quien.
Esto mira que esté completa y que no se contradiga. Que sea verdad depende de haber abierto las páginas.
Los mínimos (tres prácticas, dos sitios, una descartada) son un piso que elegimos para que no se haga de memoria; ningún estudio los mide."""
import re

from comun import serie

# Un enlace que lleva a otra skill. No se usa como fuente ni como modelo.
ES_UNA_SKILL = re.compile(r"SKILL\.md|skills\.sh|skillsmp|clawhub|agentskills\.so|(lobehub|mcpmarket)\.com/\S*skills|(github\.com|githubusercontent\.com|gitlab\.com|bitbucket\.org)/[\w.-]+/"
                          r"((?!(soft|hard|life|people|social|study|job|interview|presentation|communication|speaking|writing)[-_])([\w.-]*[-_])?skills?(?![\w-])|superpowers|\S*/skills?/[\w-])", re.I)
CAPAS = {"define": "quién lo creó o lo mantiene", "ensena": "su curso o preparación", "examina": "el temario o la guía de examen",
         "hace": "cómo lo trabajan: manuales, ejemplos, herramientas", "cuenta": "entrevistas o charlas de quien lo hace", "mide": "quién lo midió sin venderlo"}
COMPROBADO = {"medido": "alguien lo midió y publicó cómo", "visto": "está en su manual o en su trabajo", "coinciden": "lo cuentan dos que no trabajan juntos",
              "solo se repite": "muchos lo dicen y nadie muestra de dónde sale"}
QUEDA = ("se toma", "se adapta", "se descarta")
TRABAJA = {"usa": "herramientas, conectores u otras skills", "toma": "lo que recibe y las fuentes de donde saca datos",
           "ejecuta": "scripts y comandos", "explora": "sitios, carpetas o repositorios donde mira"}
# «Con qué trabaja» en SKILL.md puede ir en el idioma de la persona, como tabla o como lista.
FILAS = {"usa": "usa|uses", "toma": "toma|takes", "ejecuta": "ejecuta|runs|executes|executa", "explora": "explora|explores"}
PARTE = re.compile(r"^#{2,3} (?:Con qué trabaja|What it works with|Com o que trabalha)\b.*?(?=^#{1,3} |\Z)", re.S | re.M | re.I)
SEGUNDO = {"com", "co", "org", "net", "gob", "gov", "gouv", "edu", "ac", "asso", "or", "ne", "go", "mil", "nom", "info"}
# En estos sitios publica mucha gente: ahí la casa es la página o la cuenta, no el dominio.
DE_MUCHOS = re.compile(r"(?:^|\.)(github|gitlab|bitbucket|youtube|medium|linkedin|x|twitter|reddit|doi|arxiv|archive|researchgate|sciencedirect|springer|wiley|sagepub|scribd|slideshare|google)\.(?:com|org|net|be)$|ncbi\.nlm\.nih\.gov$", re.I)
SUBDOMINIOS = re.compile(r"(?:^|\.)(github\.io|gitlab\.io|wordpress\.com|blogspot\.com|substack\.com|medium\.com|netlify\.app|vercel\.app)$", re.I)
NUMERO = re.compile(r"\d|\b(?:tres|cuatro|cinco|seis|siete|ocho|nueve|diez|doce|quince|veinte|treinta|cien)\b", re.I)


def dicc(d, clave):
    v = d.get(clave) if isinstance(d, dict) else None
    return v if isinstance(v, dict) else {}


def frase(x):
    return x.strip() if isinstance(x, str) else ""


def palabras(x):
    """Cuántas palabras de verdad trae: «a b c d» no explica nada."""
    return len(re.findall(r"[^\W\d_]{3,}", frase(x)))


def servidor(url):
    m = re.match(r"https?://(?:[^/?#@\\]*@)?((?:[\w-]+\.)+[a-z]{2,})(?::\d+)?(?=[/?#]|$)", frase(url), re.I)
    return re.sub(r"^www\.", "", m[1].lower()) if m else ""


def sitio(url):
    """De qué casa es una página. docs.ejemplo.com y ejemplo.com son la misma; dos cuentas de GitHub, no."""
    host = servidor(url)
    if not host:
        return ""
    if SUBDOMINIOS.search(host):
        return host
    if DE_MUCHOS.search(host):
        ruta = re.sub(r"^https?://[^/]+", "", frase(url), flags=re.I).strip("/").split("/")
        return host + "/" + (ruta[0].lower() if host.startswith(("github", "gitlab", "bitbucket")) or ruta[0].startswith("@") else "/".join(ruta).lower())
    partes = host.split(".")
    return ".".join(partes[-(3 if len(partes) > 2 and len(partes[-1]) == 2 and partes[-2] in SEGUNDO else 2):])


def de_donde(p):
    """El sitio de una práctica, o su referencia si salió de un libro o de un manual impreso."""
    return sitio(p.get("url")) or (frase(p.get("referencia")).lower() if palabras(p.get("referencia")) >= 3 else "")


def practicas(c):
    v = dicc(c, "oficio").get("practicas")
    return [p for p in v if isinstance(p, dict)] if isinstance(v, list) else []


def tomadas(c):
    return [p for p in practicas(c) if p.get("queda") in QUEDA[:2]]


def no_hay(x):
    """Un «no hay» que dice dónde se buscó."""
    return bool(re.match(r"no (hay|encontr[eé]|existe)\b", frase(x), re.I)) and palabras(x) >= 4


def direcciones(c):
    o = dicc(c, "oficio")
    return [u for u in [*dicc(o, "capas").values(), *(p.get("url") for p in practicas(c)), *(dicc(p, "tambien").get("url") for p in practicas(c))] if servidor(u)]


def falta_oficio(c):
    """Lo que le falta a la investigación de cómo lo hacen los mejores."""
    o = dicc(c, "oficio")
    if not o:
        return ["oficio: falta investigar cómo hacen esta tarea los mejores. references/oficio.md dice cómo"]
    f = [] if palabras(o.get("pregunta")) >= 4 else ["oficio.pregunta: qué se fue a averiguar, en una frase"]
    if serie(o.get("version") or "0.1") != serie(c.get("version") or "0.1"):
        f.append(f"oficio: es de la {o.get('version') or '0.1.0'} y el contrato va por la {c.get('version')}. Investiga lo que se agrega y pon esa versión")
    for u in direcciones(c):
        if ES_UNA_SKILL.search(u):
            f.append(f"oficio: {u} es otra skill. Se aprende de quien hace el oficio, no de una skill ajena")
    for n, p in enumerate(practicas(c), 1):
        nombre = f"oficio, práctica {n} ({frase(p.get('que'))[:40] or 'sin decir qué'})"
        if faltan := [k for k, minimo in (("que", 3), ("de_quien", 1), ("motivo", 3)) if palabras(p.get(k)) < minimo]:
            f.append(f"{nombre}: falta {', '.join(faltan)}, o no explica nada")
        if not de_donde(p):
            f.append(f"{nombre}: falta el enlace que abriste, o en referencia el libro, su autor y la página")
        if p.get("comprobado") not in COMPROBADO:
            f.append(f"{nombre}: comprobado es {', '.join(COMPROBADO)}")
        elif p["comprobado"] == "medido" and not (NUMERO.search(frase(p.get("medicion"))) and palabras(p.get("medicion")) >= 3):
            f.append(f"{nombre}: en medicion va cuánto cambió y con quiénes. Sin eso no está medida")
        elif p["comprobado"] == "coinciden" and de_donde(dicc(p, "tambien")) in ("", de_donde(p)):
            f.append(f"{nombre}: en tambien va el otro, con de_quien y url, y que no sea del mismo sitio")
        if p.get("queda") not in QUEDA:
            f.append(f"{nombre}: queda es {', '.join(QUEDA)}")
        elif p.get("comprobado") == "solo se repite" and p["queda"] != QUEDA[2]:
            f.append(f"{nombre}: nadie muestra de dónde sale, así que se descarta o se busca su origen")
    buenas = tomadas(c)
    if o.get("hay") is False:
        if palabras(o.get("por_que_no")) < 8:
            f.append("oficio.por_que_no: por qué esta tarea es solo de la persona, y dónde buscaste antes de decirlo")
        if buenas:
            f.append("oficio.practicas: si la tarea es solo de la persona, lo de afuera se le ofrece como pregunta; no se toma")
        return f
    if o.get("hay") is not True:
        f.append("oficio.hay: true si alguien ya hace esto muy bien; false si la tarea es solo de la persona")
    capas = dicc(o, "capas")
    for capa, que in CAPAS.items():
        if not (servidor(capas.get(capa)) or no_hay(capas.get(capa))):
            f.append(f"oficio.capas.{capa}: {que}. Va la página que abriste, o «no hay» y dónde la buscaste")
    if len(buenas) < 3:
        f.append(f"oficio.practicas: hay {len(buenas)} que se toman o se adaptan y van 3 o más")
    elif len({de_donde(p) for p in buenas}) < 2:
        f.append("oficio.practicas: todas salen del mismo sitio; hace falta otro que no dependa de él")
    if not any(p.get("queda") == QUEDA[2] for p in practicas(c)) and palabras(o.get("sin_atajos")) < 5:
        f.append("oficio.practicas: ninguna se descarta. Busca los consejos y atajos más repetidos y júzgalos; si no hay, di en sin_atajos dónde buscaste")
    return f


def falta_bitacora(c, ruta):
    """La bitácora tiene que ser la de esta investigación: nombra cada página que el contrato usa."""
    if not ruta or not ruta.is_file():
        return ["oficio: falta la bitácora de la investigación, con qué se buscó, qué se usó y qué se descartó"]
    texto = ruta.read_text(encoding="utf-8", errors="replace").replace("%28", "(").replace("%29", ")")
    sin = [u for u in dict.fromkeys(direcciones(c)) if re.sub(r"^https?://(www\.)?|/$", "", u) not in texto]
    return [f"oficio: la bitácora no nombra {', '.join(sin[:3])}. O no es de esta investigación, o esa página no se abrió"] if sin else []


def falta_trabaja_con(c):
    t, f, permisos = dicc(c, "trabaja_con"), [], dicc(c, "permisos")
    for clave, que in TRABAJA.items():
        v = t.get(clave)
        if not (isinstance(v, list) and v and all(palabras(x) for x in v)) and not (re.match(r"nada\b", frase(v), re.I) and palabras(v) >= 3):
            f.append(f"trabaja_con.{clave}: {que}. Va una lista, o «nada» y por qué")
    if permisos.get("herramientas") and frase(t.get("usa")).lower().startswith("nada"):
        f.append("trabaja_con.usa dice «nada» y permisos.herramientas nombra algunas")
    dicho = {k: valor(t.get(k)) for k in TRABAJA if not frase(t.get(k)).lower().startswith("nada")}
    if re.search(r"https?://|\binternet\b|\b[\w-]+\.(?:com|org|net|io|pe|gob|gov|edu)\b", dicho.get("explora", ""), re.I) and not permisos.get("busca_en_internet") and not permisos.get("dominios"):
        f.append("trabaja_con.explora nombra sitios de internet y permisos dice que no sale a internet")
    if re.search(r"\b(?:env[ií]a|manda|publica|borra|elimina|despliega|sube)(?:r|n)?\b", dicho.get("ejecuta", ""), re.I) and not permisos.get("acciones_externas"):
        f.append("trabaja_con.ejecuta envía, publica o borra, y permisos.acciones_externas está vacío")
    v = c.get("sirve_para")
    if not (isinstance(v, list) and len({frase(x).lower() for x in v if palabras(x)}) >= 2):
        f.append("sirve_para: dos situaciones distintas o más en que se usaría. Si solo sirve en un proyecto o con un cliente, no es una skill: son notas de ese proyecto")
    for k in c.get("criterios") if isinstance(c.get("criterios"), list) else []:
        if isinstance(k, dict) and NUMERO.search(re.sub(r"\([^)]*\)", "", frase(k.get("texto")))) and not palabras(k.get("numero_de")):
            f.append(f"criterio {k.get('id')}: en numero_de va de dónde sale cada número: una práctica, la persona, o «propuesta mía»")
    return f


def valor(v):
    return "; ".join(map(str, v)) if isinstance(v, list) else str(v or "")


def tabla_trabaja(c):
    """Las filas de «Con qué trabaja» para SKILL.md."""
    t = dicc(c, "trabaja_con")
    return "\n".join(f"| **{clave.capitalize()}** | {valor(t.get(clave)).replace('|', '/')} |" for clave in TRABAJA)


def falta_en_guia(texto):
    """Qué filas de «Con qué trabaja» no están o van vacías en SKILL.md."""
    parte = PARTE.search(texto)
    return [k for k, v in FILAS.items() if not re.search(rf"^[^\w\n]*(?:{v})\b[^\n]*?[^\W\d_]{{3,}}", parte[0] if parte else "", re.I | re.M)]


def como_fuentes(c, hoy, vence):
    """Cada práctica tomada, como fuente por completar: obliga a decir en qué regla de la skill quedó."""
    return [{"id": f"oficio-{n}", "afirmacion": p["que"], "url": p.get("url") or "", "tipo": "medicion" if p["comprobado"] == "medido" else "practica", "estado": "vigente",
             "respaldo": f"{p['de_quien']}: {COMPROBADO[p['comprobado']]}" + (f". {p['medicion']}" if p.get("medicion") else ""), "comprobado": hoy, "revisar": vence, "cubre": [],
             "sostiene": "PENDIENTE: en qué paso o regla quedó"} for n, p in enumerate(tomadas(c), 1)]


def lineas(c):
    """Lo que la persona lee antes de aprobar."""
    o, trabaja = dicc(c, "oficio"), ["Con qué trabaja:", *[f"  - {k.capitalize()}: {valor(dicc(c, 'trabaja_con').get(k))}" for k in TRABAJA], f"Sirve para: {valor(c.get('sirve_para'))}"]
    if not o:
        return trabaja

    def quien(p):
        nombre = frase(p.get("de_quien"))
        nombre = nombre[:1].upper() + nombre[1:]
        return f"[{nombre}]({p['url']})" if servidor(p.get("url")) else f"{nombre} ({frase(p.get('referencia'))})"

    def una(p):
        otro = dicc(p, "tambien")
        return (f"  - {frase(p.get('que')).rstrip('.')}. {quien(p)}" + (f" y {quien(otro)}" if otro else "") + f": {COMPROBADO.get(p.get('comprobado'), p.get('comprobado'))}"
                + (f" ({frase(p.get('medicion')).rstrip('.')})" if p.get("medicion") else ""))
    fuera = [p for p in practicas(c) if p.get("queda") == QUEDA[2]]
    sin = [f"  - {CAPAS.get(capa, capa)}: {v}" for capa, v in dicc(o, "capas").items() if no_hay(v)] if o.get("hay") else []
    return [f"Cómo lo hacen los mejores: {o.get('pregunta')}",
            *([] if o.get("hay") else [f"  - Esta tarea es solo tuya: {o.get('por_que_no')}"]),
            *[una(p) + (f". Adaptada: {p.get('motivo')}" if p.get("queda") == QUEDA[1] else "") for p in tomadas(c)],
            *(["Lo que se descarta:", *[f"{una(p)}. Motivo: {p.get('motivo')}" for p in fuera]] if fuera else []),
            *([f"Atajos: {o['sin_atajos']}"] if not fuera and frase(o.get("sin_atajos")) else []),
            *(["Lo que no encontré:", *sin] if sin else []), *trabaja]
