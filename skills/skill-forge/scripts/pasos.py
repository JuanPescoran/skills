"""Dice qué pasos se hicieron, cuáles faltan y cuáles pidió saltar la persona.

Uso:
  python pasos.py carpeta_de_la_skill
  python pasos.py carpeta_o_contrato.json --saltar medir --por "Ana" --palabras "esta vez no midas con agentes"
  python pasos.py carpeta_o_contrato.json --saltar medir --por "Ana" --pregunta "¿Quieres que me salte la medición?" --palabras "sí"
  python pasos.py carpeta_de_la_skill --leido "Ana" --palabras "leí SKILL.md y los scripts"
  python pasos.py carpeta_de_la_skill --delegada "Ana" --palabras "léelos tú y dime si están bien"

Un paso solo se salta si la persona lo nombra y pide saltarlo. «Apúrate», «continúa» o «no hay problema» no saltan nada.
El salto vale para esa versión: en la siguiente se vuelve a preguntar. Sale con 1 si falta algo."""
import argparse
import hashlib
import json
import pathlib
import re
import sys

import oficio
from comun import archivos, escribir_json, hoy, huella_contenido, huellas, leer_encabezado, leer_json, registrar, serie, version_de

TEMAS = {"problema": "qué pasó la última vez que le hizo falta", "fallos": "qué sale mal hoy sin la skill",
         "uso": "qué hace con el resultado y dónde lo usa", "borde": "qué pedido parecido no debe resolver",
         "saber_propio": "qué haría mal alguien nuevo en su puesto"}
TITULOS = {"problema": "Qué pasó la última vez", "fallos": "Qué sale mal hoy", "uso": "Qué haces con el resultado",
           "borde": "Qué no debe resolver", "saber_propio": "Qué haría mal alguien nuevo"}
ORIGENES = {"respuesta", "conversacion", "supuesto"}
COMO_BASE = {"agente limpio", "caso real"}
# paso: (nombre, cómo se le pregunta a la persona si quiere saltarlo, palabras que lo nombran). Sin pregunta, no se salta.
PASOS = {
    "contexto": ("1. Contexto y datos", None, None),
    "decision": ("2. Decidir si es una skill", None, None),
    "entrevista": ("3. Entrevista", "la entrevista", r"\bentrevist\w*|\bpregunt(as|es)\b"),
    "oficio": ("3. Cómo lo hacen los mejores", "la investigación del oficio", r"\boficio\b|\b(los|las) mejores\b"),
    "contrato": ("3. Contrato aprobado", None, None),
    "orden": ("3. Aprobado antes de construir", None, r"\btarde\b|\bantes de construir\b|\bya (estaba|est[aá]) (hech|constru)"),
    "linea-base": ("4. Línea base, sin la skill", "la línea base", r"\bl[ií]nea\s+base\b"),
    "fuentes": ("4. Fuentes con fecha", "la investigación con fuentes", r"\bfuentes?\b|\binvestig\w*(?!\w*\s+(?:del\s+oficio|el\s+oficio|c[oó]mo))"),
    "revisar": ("6. Formato y seguridad", None, None),
    "revisor": ("6. Revisor aparte", "el revisor aparte", r"\brevisor\w*"),
    "lectura": ("6. Alguien leyó los scripts", "la lectura de los scripts", r"\blectura\b|\ble(er|erlos|erla)\b"),
    "medir": ("7. Medir con y sin la skill, a ciegas", "la medición", r"\bmedir\w*|\bmidas\b|\bmedici[oó]n\w*|\bpruebas\b|\bpruebes\b|\bprobar\w*"),
    "modelos": ("7. Con el modelo acordado", "la prueba con el modelo acordado", r"\bmodelos?\b"),
    "activacion": ("7. Se activa cuando debe", "la prueba de activación", r"\bactivaci[oó]n\b"),
    "entrega": ("8. Sí de la persona a la entrega", None, None),
}
SALTAR = re.compile(r"\bs[aá]lt(a|as|e|es|ar|arte|emos|[aá]\w*)?\b|\bs[aá]lt[aá]\w*|\bomit\w+|\bdeja\s+fuera\b|\bprescind\w+"
                    r"|\bsin\s+(la\s+|las\s+|el\s+|los\s+)?(entrevista|l[ií]nea|medici|medir|pruebas|revisor|fuentes|lectura|activaci|segundo)"
                    r"|\bno\s+(la\s+|lo\s+|las\s+|los\s+|me\s+|le\s+)?(hagas|midas|pruebes|uses|lances|busques|investigues|entrevistes|preguntes|quiero|necesito|hace falta)\b", re.I)
# «No quiero algo genérico, busca a los mejores» nombra el oficio y pide lo contrario: el verbo tiene que apuntar a él, sin nada en medio.
SALTAR_OFICIO = re.compile(r"^(?!.*\bno\b.{0,30}\bsin\b).*?(?:\bs[aá]lt\w*|\bomit\w+|\bprescind\w+|\bdeja\s+fuera|\bsin|\bno\s+(?:me\s+|lo\s+|la\s+)?(?:hagas|busques|investigues|quiero|necesito|hace\s+falta))"
                           r"(?:\s+(?:l[aoe]s?|el|de|del|a|c[oó]mo|hacen|que|paso|fase|parte|investigaci[oó]n|investigar|buscar))*\s+(?:oficio|mejores)\b", re.I | re.S)
# Una queja, una pregunta o una prohibición nombra el paso, pero no pide saltarlo.
AL_REVES = re.compile(r"[?¿]|\b(no|nunca|ni|jam[aá]s|tampoco|ning[uú]n)\b.{0,60}?\b(s[aá]lt|omit|dej|prescind)\w*|\b(salt|omit)(aste|aron|ado|iste|ido|ieron|[oó])\b", re.I)
# Un sí se reconoce de dos formas. Con un verbo que aprueba («apruebo», «adelante», «hazlo») puede seguir una frase; con un «ok» o un «dale»,
# todo lo que diga tiene que ser parte del sí: «ok, lo reviso y te digo» no aprueba nada. Una condición, una espera o un «no» lo anulan. Ante la duda se pregunta otra vez.
MODISMOS = re.compile(r"\b(no hay|no tengo|sin|ningun[oa]?) (?:ningun[oa]? )?(problemas?|cambios?|dudas?|observaci[oó]n(?:es)?|objeci[oó]n(?:es)?|peros?|comentarios?)\b"
                      r"|\bno (cambies|toques|muevas|le cambies) nada\b|\bno hay (ninguna )?duda\b|\bc[oó]mo no\b(?=\W*$)|\bsin peros\b|\bni lo dudes\b", re.I)
APRUEBA = re.compile(r"\b(apruebo|aprobemos|apru[eé]b\w*|apro[bv]?ad[oa]s?|autorizo|autorizad[oa]s?|acepto|aceptad[oa]s?|visto bueno|conforme(?=\W*$|\s*[,.;])|de acuerdo|adelante|procede|proced[ae]n?"
                     r"|h[aá]zlo|h[aá]ganlo|h[aá]gale|constr[uú]yel[oa]|entr[eé]gal[oa]|c[oó]rrel[oa]s?|approved|go ahead)\b", re.I)
REFUERZO = r"(?:re)?contra|re|s[uú]per|mil|total(?:mente)?|completamente|muy|bien|bueno|genial|excelente|buen[ií]simo|chevere|chévere|bac[aá]n|joya|de diez|pues|pe|pos|que|nom[aá]s|todo|as[ií]|mismo|gracias|listo|\d+/\d+|se[nñ]or|por m[ií]|me gusta|c[oó]mo qued[oó]|[uú]sal[oa]|sigue|sigamos|contin[uú]a|continuemos|a todo|a los \w+|los \w+|con gusto|y"
SI_CORTO = (r"s[ií]+p?|ok(?:ay|ey|a|is)?|dokey|dale+|vale|va|ya|claro(?: que s[ií])?|perfecto|correcto|exacto|obvio|afirmativo|por supuesto|de una|[oó]rale|sale|venga|sim[oó]n|me late|me parece (?:bien|perfecto|genial)"
            r"|est[aá] (?:bien|perfecto)|tal cual|hecho|yes|yep|c[oó]mo no|a huevo|conforme|sin problemas?|👍")
SI = re.compile(rf"\W*(?:(?:{REFUERZO})\W+)*(?:{SI_CORTO})(?:\W+|$)(?:(?:{REFUERZO}|{SI_CORTO})(?:\W+|$))*", re.I)
# «Sí» más una orden: «sí, corre otra», «sí a la 0.2.0», «sí, puedes seguir».
SI_ORDEN = re.compile(r"\W*(?:s[ií]p?|ok|dale|claro)\W+(?:por fa(?:vor)?\W+|porfa\W+)?(?:a (?:la|los|las|el|ese|esa|todo)|al|corre\w*|c[oó]rre\w*|lanza\w*|l[aá]nza\w*|m[aá]nda\w*|publ[ií]ca\w*|empaqu[eé]ta\w*|p[aá]sa\w*|puedes|sigue|haz|usa|contin[uú]a|empieza|prueba)\b", re.I)
# «Si» sin tilde vale como sí solo cuando no abre una condición: «si, dale» sí; «si me muestras el resumen, lo apruebo» no.
CONDICION = re.compile(r"\bsi\s+(?!apruebo|aprobad|autorizo|acepto|dale|adelante|h[aá]zlo|constr|a todo|se[nñ]or|pues|claro|ok\b|por supuesto|est[aá])\w", re.I)
CON_REPARO = re.compile(r"\b(no|ni|nunca|jam[aá]s|tampoco|pero|antes|primero|salvo|excepto|menos|aunque|todav[ií]a|a[uú]n|falta\w*|esp[eé]r\w*|c[aá]mbi\w*|corrig\w*|corr[ií]ge\w*|qu[ií]ta\w*"
                        r"|solo|s[oó]lo|solamente|[uú]nicamente|en parte|parcial\w*|cuando|hasta que|luego|despu[eé]s|m[aá]s tarde|ma[nñ]ana|un momento|sin embargo|d[eé]jame|d[eé]jalo|olv[ií]d\w*|cancel\w*|rechaz\w*|det[eé]n\w*"
                        r"|(?:lo|la|los|las) (?:reviso|pienso|veo|leo|miro|vemos|consulto)|te (?:digo|aviso|cuento|confirmo)|dame|expl[ií]ca\w*|mu[eé]stra\w*|consult\w*|con (?:las?|tus?|unas?) (?:preguntas?|dudas?|observaciones|cambios))\b|[?¿]", re.I)
NEGACION = re.compile(r"\b(no|ni|nunca|jam[aá]s|tampoco|sin)\b|[?¿]", re.I)
ANTES_DE_CONSTRUIR = ("entrevista", "contrato", "linea-base")
TRABAJO = {"revisar", "medir", "empaquetar"}
DELEGA = re.compile(r"\bl[eé]el[oa]s?\b|\brev[ií]sal[oa]s\b|\b(lee|leas|leer|revisa|revises|revisar)\b.{0,40}\b(scripts?|skill|c[oó]digo|archivos)\b", re.I)
MODELO = leer_json(pathlib.Path(__file__).resolve().parent.parent / "assets" / "modelo-de-prueba.json", dict)
LINEAS = 15  # líneas que puede crecer o achicarse un script en una corrección
CORRECCION = 25  # palabras que puede crecer o achicarse en una corrección; más que eso ya agrega o quita algo


def formato(c):
    v = c.get("version_contrato") if isinstance(c, dict) else None
    return v if isinstance(v, int) else 1


def nombra(paso, palabras, pregunta=""):
    """Si la frase pide saltar ese paso. Un «sí» solo vale si la pregunta lo nombraba."""
    _, _, patron = PASOS[paso]
    palabras, pregunta = str(palabras or ""), str(pregunta or "")
    if not patron or not palabras.strip() or AL_REVES.search(palabras):
        return False
    if paso == "oficio":
        return bool(SALTAR_OFICIO.search(palabras) or re.search(patron, pregunta, re.I) and SALTAR.search(pregunta) and es_si(palabras))
    if paso == "orden":
        return bool(re.search(patron, palabras, re.I) and not NEGACION.search(palabras) or re.search(patron, pregunta, re.I) and es_si(palabras))
    if re.search(patron, palabras, re.I) and SALTAR.search(palabras):
        return True
    return bool(re.search(patron, pregunta, re.I) and SALTAR.search(pregunta) and es_si(palabras))


def es_si(palabras):
    """Solo un sí claro. Ante la duda, se vuelve a preguntar: repetir la pregunta cuesta menos que inventar un permiso."""
    texto = re.sub(r"(.)\1{2,}", r"\1", MODISMOS.sub(" ", str(palabras or ""))).strip()
    if not texto and str(palabras or "").strip():
        return True  # solo dijo «sin problema» o «cómo no»
    if CON_REPARO.search(texto) or CONDICION.search(texto):
        return False
    return bool(APRUEBA.search(texto) or SI_ORDEN.match(texto) or len(texto) < 200 and SI.fullmatch(texto))


def exigir_si(palabras, que):
    if not es_si(palabras):
        sys.exit(f"«{palabras}» no es un sí claro. Pregúntale otra vez por {que}, resolviendo lo que haya dicho, y anota lo que conteste.")


def saltado(c, paso):
    version = serie(c.get("version")) if c.get("version") else None
    for o in c.get("omitidos") or []:
        if isinstance(o, dict) and o.get("paso") == paso and nombra(paso, o.get("palabras"), o.get("pregunta")):
            if version is None or serie(o.get("version")) == version:
                return o
    return None


def falta_entrevista(c):
    """Lo que falta para poder pedir el sí al contrato. Una carpeta o un borrador no contestan por la persona."""
    if saltado(c, "entrevista"):
        return []
    filas = [e for e in c.get("entrevista") or [] if isinstance(e, dict)]
    faltas = [f"entrevista: falta saber {que} (tema «{tema}»)" for tema, que in TEMAS.items() if not any(e.get("tema") == tema for e in filas)]
    for e in filas:
        tema = e.get("tema") or "sin tema"
        if not str(e.get("respuesta") or "").strip():
            faltas.append(f"entrevista, {tema}: no tiene respuesta")
        if e.get("origen") not in ORIGENES:
            faltas.append(f"entrevista, {tema}: origen debe ser {', '.join(sorted(ORIGENES))}. Un archivo no cuenta como origen")
        elif e["origen"] == "respuesta" and not str(e.get("pregunta") or "").strip():
            faltas.append(f"entrevista, {tema}: anota la pregunta que contestó")
    esta = [e for e in filas if serie(e.get("version") or "0.1") == serie(c.get("version") or "0.1")]
    nueva, minimo = len(esta) < len(filas), 1 if len(esta) < len(filas) else 2
    contestadas = sum(e.get("origen") == "respuesta" for e in esta)
    if contestadas < minimo:
        faltas.append(f"entrevista: para la {c.get('version') or '0.1.0'} la persona contestó {contestadas} preguntas y hacen falta {minimo} o más. "
                      + ("Pregunta por lo que se agrega" if nueva else "Aceptar tu propuesta también es contestar"))
    if sum(e.get("origen") == "supuesto" for e in filas) > 2:
        faltas.append("entrevista: hay más de dos temas supuestos; pregunta antes de seguir")
    return faltas


def falta_linea_base(b, version):
    if not isinstance(b, dict):
        return ["línea base: no está. assets/linea-base.ejemplo.json muestra el formato"]
    casos = [x for x in b.get("casos") or [] if isinstance(x, dict)] if isinstance(b.get("casos"), list) else []
    faltas = [] if serie(b.get("version") or "0.1") == serie(version) else [f"línea base: es de la {b.get('version') or '0.1.0'} y hace falta una para la {version}"]
    if len(casos) < 2:
        faltas.append("línea base: hacen falta dos casos o más hechos sin la skill")
    for x in casos:
        nombre = x.get("caso") or "sin nombre"
        if x.get("como") not in COMO_BASE:
            faltas.append(f"línea base, {nombre}: como debe ser {' o '.join(sorted(COMO_BASE))}. Hacerlo tú en esta conversación no cuenta: ya sabes la respuesta")
        if not str(x.get("evidencia") or "").strip():
            faltas.append(f"línea base, {nombre}: falta la evidencia de lo que respondió")
        if not isinstance(x.get("fallos"), list) or not all(isinstance(f, str) for f in x["fallos"]):
            faltas.append(f"línea base, {nombre}: fallos es una lista de frases; vacía si no falló")
    if casos and not any(x.get("fallos") for x in casos):
        faltas.append("línea base: no hubo ningún fallo sin la skill. Vuelve al paso 2: quizá no hace falta")
    return faltas


def falta_revisor(r, version):
    if not r:
        return ["ningún agente aparte la revisó"]
    faltas = [] if serie(r.get("version")) == serie(version) else [f"revisó la {r.get('version')} y ahora es la {version}"]
    if not r.get("miro"):
        faltas.append("no dice qué miró")
    for h in (x for x in r.get("hallazgos") or [] if isinstance(x, dict)):
        if h.get("resultado") not in ("corregido", "descartado"):
            faltas.append(f"sin resolver: {str(h.get('que'))[:80]}")
        elif h["resultado"] == "descartado" and not str(h.get("motivo") or "").strip():
            faltas.append(f"descartado sin motivo: {str(h.get('que'))[:80]}")
    return faltas


def ultima_aprobada(entrega):
    """La última versión que la persona aprobó, aunque después se haya empaquetado un borrador."""
    if not isinstance(entrega, dict):
        return {}
    return entrega.get("aprobada") or (entrega if entrega.get("estado") == "aprobada" else {})


def sin_forge(mapa):
    return {k: v for k, v in (mapa or {}).items() if not k.startswith("forge/")}


def medidas(carpeta):
    """Lo que se compara para saber si un cambio es solo una corrección."""
    textos = {rel: f.read_text(encoding="utf-8", errors="replace") for f, rel in archivos(carpeta)
              if rel == "SKILL.md" or rel.startswith("references/") and f.suffix == ".md"}
    return {"descripcion": str(leer_encabezado(textos["SKILL.md"])[0].get("description") or ""), "palabras": sum(len(t.split()) for t in textos.values()),
            "secciones": sorted({x.strip("# ") for t in textos.values() for x in re.findall(r"^#{1,4} [^\n]+", t, re.M)}),
            "codigo": {rel: [len(t.splitlines()), sorted(set(re.findall(r"^\s*(?:import|from)\s+([\w.]+)", t, re.M)))] for f, rel in archivos(carpeta)
                       if rel.startswith("scripts/") and f.is_file() for t in [f.read_text(encoding="utf-8", errors="replace")]}}


def crecio(carpeta, antes):
    """"" si lo que cambió desde entonces es solo una corrección, o el motivo por el que es más que eso."""
    m = medidas(carpeta)
    nuevos = sorted(k for k in sin_forge(huellas(carpeta)) if k not in antes.get("archivos", ()) and not k.startswith(("evals/", "tests/")))
    if "descripcion" in antes and antes["descripcion"] != m["descripcion"]:
        return f"cambió la descripción desde la {antes.get('version') or 'que se midió'}: es más que una corrección, sube el segundo número"
    if nuevos:
        return f"agrega archivos ({', '.join(nuevos[:3])}): es más que una corrección, sube el segundo número"
    if secciones := [x for x in m["secciones"] if "secciones" in antes and x not in antes["secciones"]]:
        return f"agrega la sección «{secciones[0]}»: es más que una corrección, sube el segundo número"
    for rel, (lineas, usa) in m["codigo"].items():
        if "codigo" in antes and (abs(lineas - antes["codigo"].get(rel, [0])[0]) > LINEAS or usa != antes["codigo"].get(rel, [0, []])[1]):
            return f"{rel} cambió más que una corrección: otras bibliotecas o más de {LINEAS} líneas. Sube el segundo número"
    if "palabras" in antes and abs(antes["palabras"] - m["palabras"]) > CORRECCION:
        return f"las instrucciones cambiaron de largo en {abs(antes['palabras'] - m['palabras'])} palabras desde la {antes.get('version') or 'que se midió'}: es más que una corrección, sube el segundo número"
    return ""


def correccion(carpeta, entrega):
    """None si no es una corrección de algo ya aprobado, "" si lo es, o el motivo por el que cambió demasiado para serlo."""
    antes, ahora = ultima_aprobada(entrega), version_de(carpeta)
    if not antes or antes.get("version") == ahora or serie(antes.get("version")) != serie(ahora):
        return None
    return crecio(carpeta, antes)


def consultas_de(carpeta):
    """Las consultas de evals/trigger_queries.json: {texto: si debe activarla}."""
    ruta = pathlib.Path(carpeta) / "evals" / "trigger_queries.json"
    return {str(q.get("query")): q.get("should_trigger") is True for q in leer_json(ruta, list)} if ruta.exists() else {}


def huella_consultas(consultas):
    return hashlib.sha256(json.dumps(consultas, sort_keys=True).encode("utf-8")).hexdigest()[:16]


def medicion_vale(carpeta, m):
    """"igual" si se midió esto mismo, "corregida" si después solo hubo una corrección, None si hay que medir otra vez."""
    if not m or m.get("contenido") == huella_contenido(carpeta):
        return "igual" if m else None
    if m.get("medidas"):
        return "corregida" if serie(m.get("version")) == serie(version_de(carpeta)) and crecio(carpeta, m["medidas"]) == "" else None
    return "corregida" if correccion(carpeta, leer(pathlib.Path(carpeta) / "forge", "entrega.json")) == "" else None  # medida antes de la 0.6.0


def orden(forge, version):
    """Si el sí llegó antes de trabajar esta versión. Devuelve (estado, detalle)."""
    ruta, filas = forge / "registro.jsonl", []
    for x in ruta.read_text(encoding="utf-8", errors="replace").splitlines() if ruta.is_file() else []:
        try:
            fila = json.loads(x)
        except json.JSONDecodeError:
            continue
        if isinstance(fila, dict):
            filas.append(fila)
    otras = [i for i, f in enumerate(filas) if f.get("etapa") == "empaquetar" and serie(f.get("version")) != serie(version)]
    ciclo = filas[otras[-1] + 1:] if otras else filas
    si = next((i for i, f in enumerate(ciclo) if f.get("etapa") == "contrato" and f.get("resultado") == "aprobado"), None)
    trabajo = next((i for i, f in enumerate(ciclo) if f.get("etapa") in TRABAJO and serie(f.get("version")) == serie(version)), len(ciclo))
    if si is not None and si < trabajo:
        return "hecho", "antes de construir"
    if any(f.get("etapa") == "contrato" for f in ciclo):
        return "tarde", "el sí llegó con la skill ya escrita"
    return "no consta", "el registro no muestra un sí anterior al trabajo"


def leer(forge, nombre, tipo=dict):
    return leer_json(forge / nombre, tipo) if (forge / nombre).exists() else None


def mediciones(m):
    """Cada modelo con su medición de casos. Uno que solo probó la activación no cuenta."""
    todas = {m.get("modelo"): m, **(m.get("otros_modelos") or {})} if m else {}
    return {k: v for k, v in todas.items() if isinstance(v, dict) and v.get("veredicto")}


def estado(carpeta, errores=0, entrega=None):
    """Lista de (paso, nombre, estado, detalle). estado: hecho, delegado, falta, tarde, no consta, saltado o no aplica."""
    from revisar_contrato import aprobacion_valida, nivel, revisar
    carpeta = pathlib.Path(carpeta)
    forge, version = carpeta / "forge", version_de(carpeta)
    c = leer(forge, "contrato.json") or {}
    completa = nivel(c)[0] == "completa" if c else True
    datos = c.get("datos") if isinstance(c.get("datos"), dict) else {}
    pactado = c.get("pruebas") if isinstance(c.get("pruebas"), dict) else {}
    corr = correccion(carpeta, leer(forge, "entrega.json"))
    contenido = huella_contenido(carpeta)
    m = leer(forge, "medicion.json") or {}
    al_dia = medicion_vale(carpeta, m)
    por_modelo = mediciones(m) if al_dia else {}
    mejor = max(por_modelo.values(), key=lambda x: x.get("casos") or 0, default={})
    act = m.get("activacion") or next((x["activacion"] for x in (m.get("otros_modelos") or {}).values() if x.get("activacion")), None)
    # La activación depende solo de la descripción: mientras no cambie, sigue valiendo.
    act = act if al_dia or (m.get("medidas") or {}).get("descripcion") == medidas(carpeta)["descripcion"] else None
    consultas = consultas_de(carpeta)
    fuentes = leer(forge, "fuentes.json", list) or []
    cubre = {x for s in fuentes if isinstance(s, dict) for x in s.get("cubre") or []}
    lectura, base, revisor = leer(forge, "lectura.json") or {}, leer(forge, "linea_base.json"), leer(forge, "revisor.json")
    ver = {
        "contexto": [] if datos.get("clasificacion") else ["no dice qué tan sensibles son los datos"],
        "decision": ([] if c.get("motivo_decision") else ["no dice por qué es una skill"])
                    + ([] if str(c.get("parecidas") or "").strip() else ["no dice qué skills propias se miraron antes"]),
        "entrevista": falta_entrevista(c),
        "oficio": oficio.falta_oficio(c) + ([] if formato(c) < 3 or not oficio.dicc(c, "oficio").get("hay") else oficio.falta_bitacora(c, forge / "oficio.md")),
        "contrato": ([] if c and aprobacion_valida(c) else ["sin aprobación vigente"])
                    + ([] if serie(c.get("version")) == serie(version) else [f"es para la {c.get('version')} y la skill va por la {version}"]),
        "linea-base": falta_linea_base(base, version),
        "fuentes": [x for x in (revisar(c)[0] if c else ["no hay contrato"]) if x.startswith(("depende_de", "sin_dependencias", "no hay"))]
                   + [f"nada respalda «{x}»" for x in c.get("depende_de") or [] if isinstance(x, str) and x not in cubre],
        "revisar": [f"{errores} errores"] if errores else [],
        "revisor": falta_revisor(revisor, version),
        "lectura": [] if lectura.get("contenido") == contenido else ["cambió después de leerla" if lectura else "nadie la leyó"],
        "medir": ["sin medir, o cambió después"] if not mejor else
                 ([] if (mejor.get("casos") or 0) >= (pactado.get("casos") or 0) else [f"se midieron {mejor.get('casos')} casos y el contrato decía {pactado.get('casos')}"])
                 + ([] if (mejor.get("corridas") or 0) >= (pactado.get("casos") or 0) * (pactado.get("repeticiones") or 1) else ["faltan repeticiones de las que decía el contrato"])
                 + ([] if all(x.get("a_ciegas") for x in por_modelo.values()) else ["los jueces sabían cuál respuesta usó la skill"])
                 + [f"empeora con {k}" for k, x in por_modelo.items() if x["veredicto"] == "empeora"],
        "modelos": [f"falta medir con {x}" for x in pactado.get("modelos") or [MODELO["modelo"]] if x not in por_modelo] if por_modelo else ["sin medir"],
        "activacion": ["sin probar"] if not act else
                      ([] if act.get("consultas", 0) >= len(consultas) else [f"se probaron {act.get('consultas')} de {len(consultas)} consultas"])
                      + ([] if act.get("cuales") in (None, huella_consultas(consultas)) else ["cambiaron las consultas después de probarla"])
                      + ([] if act.get("bien", 0) >= 0.9 * act.get("consultas", 1) else [f"acertó {act.get('bien')} de {act.get('consultas')}: ajusta la descripción"]),
        "entrega": [] if entrega else ["falta su sí a esta versión"],
    }
    regresion = sorted({x for v in por_modelo.values() for x in v.get("regresion") or []})
    bien = {
        "entrevista": f"{sum(e.get('origen') == 'respuesta' for e in c.get('entrevista') or [] if isinstance(e, dict))} preguntas contestadas",
        "oficio": f"{len(oficio.tomadas(c))} prácticas tomadas, {len(oficio.practicas(c)) - len(oficio.tomadas(c))} descartadas" if oficio.dicc(c, "oficio").get("hay") else "la tarea es solo de la persona",
        "linea-base": f"{len((base or {}).get('casos') or [])} casos",
        "fuentes": f"{len(fuentes)} fuentes" if fuentes else f"no depende de nada externo: {str(c.get('sin_dependencias') or '')[:80]}",
        "revisor": f"{len((revisor or {}).get('hallazgos') or [])} hallazgos resueltos",
        "medir": f"{mejor.get('veredicto')}, {mejor.get('casos')} casos, {mejor.get('rondas') or 1} ronda(s)" + (f"; repetido tras corregir: {', '.join(mejor['repetidos'])}" if mejor.get("repetidos") else "") + (f"; dejó de pasar: {', '.join(regresion)}" if regresion else "")
                 + (f"; peor que sin la skill en: {', '.join(mejor['empeoraron'])}" if mejor.get("empeoraron") else ""),
        "modelos": "; ".join(f"{k}: {x['veredicto']}, {x.get('casos')} casos" for k, x in por_modelo.items()),
        "activacion": f"{act.get('bien')} de {act.get('consultas')} consultas" if act else "",
    }
    filas = []
    for paso, (nombre, _, _) in PASOS.items():
        o = saltado(c, paso)
        como, detalle = ("falta", "; ".join(ver[paso][:3])) if ver.get(paso) else ("hecho", bien.get(paso, ""))
        if paso == "orden":
            como, detalle = ("falta", corr) if corr else ("hecho", f"corrección de la {ultima_aprobada(leer(forge, 'entrega.json'))['version']}") if corr == "" else orden(forge, version)
        elif al_dia == "corregida" and paso in ("medir", "modelos", "activacion") and como == "hecho":
            detalle = f"{detalle}; medido en la {m.get('version')}, antes de una corrección"
        if o and como != "hecho":
            como, detalle = "saltado", f"{o.get('por')}: «{o.get('palabras')}»"
        elif paso == "oficio" and formato(c) < 3 and como != "hecho":
            como, detalle = "no aplica", "el contrato es anterior a esta fase; va en la próxima versión"
        elif paso == "lectura" and not completa and como != "hecho":
            como, detalle = "no aplica", "uso propio y sin riesgo"
        elif paso == "lectura" and como == "hecho" and lectura.get("delegada"):
            como, detalle = "delegado", f"los leyó la IA a pedido de {lectura.get('por')}: «{lectura.get('palabras')}»"
        filas.append((paso, nombre, como, detalle))
    return filas


def pendientes(filas):
    return [f"{n}: {e}. {d}" for _, n, e, d in filas if e in ("falta", "tarde", "no consta")]


def tabla(filas):
    return "\n".join(["| Paso | Estado | Detalle |", "|---|---|---|"] + [f"| {n} | {e} | {d.replace('|', '/')} |" for _, n, e, d in filas])


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("skill")
    p.add_argument("--saltar", choices=[k for k, v in PASOS.items() if v[2]], help="«orden» acepta que el sí al contrato llegó tarde")
    p.add_argument("--por", help="quién lo pidió")
    p.add_argument("--pregunta", help="lo que le preguntaste, si solo contestó «sí»")
    p.add_argument("--leido", metavar="NOMBRE", help="úsalo solo si esa persona dijo que leyó SKILL.md y los scripts")
    p.add_argument("--delegada", metavar="NOMBRE", help="esa persona pidió que los leas tú, y ya los leíste enteros")
    p.add_argument("--palabras", help="la frase exacta de la persona")
    a = p.parse_args()
    ruta = pathlib.Path(a.skill)
    contrato = ruta if ruta.is_file() else ruta / "forge" / "contrato.json"
    if not ruta.is_file() and not (ruta / "SKILL.md").is_file():
        sys.exit(f"No hay SKILL.md en {ruta}")
    if (a.saltar or a.leido or a.delegada) and not (a.palabras or "").strip():
        p.error("pide --palabras con la frase exacta de la persona")
    if (a.leido or a.delegada) and ruta.is_file():
        p.error("--leido y --delegada van con la carpeta de la skill")
    if a.delegada:
        if NEGACION.search(a.palabras) or not DELEGA.search(a.palabras):
            sys.exit(f"«{a.palabras}» no te pide leerlos. Pregúntale: «¿Los lees tú, o los leo yo y te digo qué encontré?»")
        escribir_json(ruta / "forge" / "lectura.json", {"por": a.delegada, "delegada": True, "palabras": a.palabras, "fecha": hoy().isoformat(), "contenido": huella_contenido(ruta)})
        registrar(ruta, "lectura", "delegada", f"por {a.delegada}")
        return print(f"Anotado: los leíste tú a pedido de {a.delegada}. La hoja lo dice así; dile qué encontraste.")
    if a.leido:
        if NEGACION.search(a.palabras) or not re.search(r"\ble[ií]\b|\ble[ií]d[oa]s?\b|\brevis[eé]\b", a.palabras, re.I):
            sys.exit(f"«{a.palabras}» no dice que la leyó. Pregúntale: «¿Leíste SKILL.md y los scripts?»")
        escribir_json(ruta / "forge" / "lectura.json", {"por": a.leido, "palabras": a.palabras, "fecha": hoy().isoformat(), "contenido": huella_contenido(ruta)})
        registrar(ruta, "lectura", "ok", f"por {a.leido}")
        return print(f"Anotado: {a.leido} leyó esta versión.")
    if a.saltar:
        if not (a.por or "").strip():
            p.error("--saltar pide --por con el nombre de la persona")
        nombre, pregunta, _ = PASOS[a.saltar]
        if not nombra(a.saltar, a.palabras, a.pregunta):
            sys.exit(f"Esa frase no pide saltar «{nombre}». Pregúntale: " + (f"«¿Quieres que me salte {pregunta}?»" if pregunta else "«El sí al contrato llegó tarde, con la skill ya hecha. ¿Lo aceptas?»")
                     + " y anota las dos cosas con --pregunta y --palabras.")
        c = leer_json(contrato, dict)
        version = c.get("version") or (version_de(ruta) if not ruta.is_file() else "0.1.0")
        c["omitidos"] = [o for o in c.get("omitidos") or [] if o.get("paso") != a.saltar or serie(o.get("version")) != serie(version)] + [
            {"paso": a.saltar, "version": version, "por": a.por.strip(), "pregunta": (a.pregunta or "").strip(), "palabras": a.palabras.strip(), "fecha": hoy().isoformat()}]
        escribir_json(contrato, c)
        if not ruta.is_file():
            registrar(ruta, "saltar", a.saltar, f"por {a.por.strip()}")
        return print(f"Anotado: {a.por.strip()} pidió saltar «{nombre}» en la {version}. Saldrá en la ficha y en la entrega.")
    if ruta.is_file():
        p.error("indica la carpeta de la skill, no un archivo")
    from revisar_skill import ejecutar
    hecha = leer(ruta / "forge", "entrega.json") or {}
    si = ultima_aprobada(hecha).get("aprobacion") if ultima_aprobada(hecha).get("version") == version_de(ruta) else None
    if si and sin_forge(ultima_aprobada(hecha).get("archivos")) != sin_forge(huellas(ruta)):
        si = None
    filas = estado(ruta, len(ejecutar(ruta).errores()), si)
    print(tabla(filas))
    if formato(leer(ruta / "forge", "contrato.json") or {}) < 2:
        print("\nEl contrato es de formato 1, de antes de exigir entrevista y línea base. Pásalo a 2 cuando agregues algo.")
    sys.exit(1 if pendientes(filas) else 0)


if __name__ == "__main__":
    main()
