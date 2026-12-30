"""Revisa el contrato de una skill y lo resume para que una persona lo apruebe.

Uso:
  python revisar_contrato.py contrato.json
  python revisar_contrato.py contrato.json --aprobar "Nombre" --pregunta "lo que le preguntaste" --palabras "lo que contestó"

Sale con 0 si el contrato sirve y con 1 si falta algo. La investigación del oficio va en «oficio»; references/oficio.md dice cómo."""
import argparse
import pathlib
import re
import sys

from comun import NOMBRE, escribir_json, fecha, hoy, huella_contrato, huellas, leer_json, registrar, serie
import oficio
from pasos import MODELO, TITULOS, es_si, exigir_si, falta_entrevista, formato, saltado, sin_forge, ultima_aprobada

DECISIONES = {"skill", "hook", "script", "mcp", "instruccion", "nada"}
CLASES = ["publico", "interno", "confidencial", "restringido"]
FORMAS = {"script", "persona", "juez"}
CASOS = (3, 5)  # references/evals.md, «Cuántos casos», explica de dónde salen
CASOS_CON_PERMISO = 12
VAGO = re.compile(r"\b(bien|buen[oa]s?|correct[oa]s?|adecuad[oa]s?|calidad|r[aá]pid[oa]s?|clar[oa]s?|"
                  r"profesional(es)?|amigables?|[oó]ptim[oa]s?|eficientes?|complet[oa]s?)\b", re.I)


RIESGOS = {0: "trabaja con lo que le dan", 1: "lee sistemas reales", 2: "prepara un cambio que aplica una persona",
           3: "aplica cambios fuera de producción, con un sí por cada vez", 4: "toca producción o algo irreversible"}


def lista(d, clave):
    v = d.get(clave)
    return v if isinstance(v, list) else []


def textos(d, clave):
    """La lista, o vacía si alguno de sus elementos no es una frase."""
    xs = lista(d, clave)
    return xs if all(isinstance(x, str) and x.strip() for x in xs) else []


def entero(d, clave):
    v = d.get(clave)
    return v if isinstance(v, int) and not isinstance(v, bool) else 0


def dicc(d, clave):
    v = d.get(clave)
    return v if isinstance(v, dict) else {}


def riesgo(c):
    """Nivel de riesgo de 0 a 4, o None si el contrato no lo dice."""
    n = dicc(c, "riesgo").get("nivel")
    return n if isinstance(n, int) and not isinstance(n, bool) and n in RIESGOS else None


def revisar_riesgo(c, pide, avisos):
    r, n = dicc(c, "riesgo"), riesgo(c)
    if not r:
        avisos.append("riesgo: falta el nivel, de 0 a 4. Sin él se trata como 0 y no se permite ningún comando que cambie sistemas")
        return
    pide(n is not None, "riesgo.nivel: debe ser un número de 0 a 4; references/riesgo.md los explica")
    if n is None:
        return
    pide(n < 4, "riesgo: una skill no ejecuta en producción ni lo irreversible. Que prepare el cambio (nivel 2) y lo aplique "
                "el pipeline con su propia aprobación")
    texto = lambda k: str(r.get(k) or "").strip()
    if n >= 1:
        pide(texto("identidad"), "riesgo.identidad: con qué cuenta trabaja y qué puede hacer esa cuenta. Es el límite real; el texto no lo es")
    if n >= 2:
        pide(texto("vuelta_atras"), "riesgo.vuelta_atras: cómo se deshace, cuánto tarda y desde qué punto ya no se puede")
        pide(lista(r, "detenerse_si"), "riesgo.detenerse_si: al menos una señal que se pueda observar y que obligue a parar")
        pide(texto("aprueba"), "riesgo.aprueba: quién da el sí al cambio")
    if n >= 3:
        amb = [a for a in lista(r, "ambientes") if isinstance(a, dict) and a.get("nombre")]
        pide(amb and all(isinstance(a.get("como_produccion"), bool) for a in amb),
             "riesgo.ambientes: nombra cada uno y di en como_produccion si se trata como producción, aunque no se llame así")
        for a in amb:
            pide(not (a.get("aplica") and a.get("como_produccion")),
                 f"riesgo: {a['nombre']} se trata como producción, así que ahí la skill prepara y no aplica")
    if lista(dicc(c, "permisos"), "acciones_externas"):
        pide(n >= 2, "riesgo.nivel: hay acciones externas declaradas, así que es 2 o más")


def nivel(c):
    """Completa cuando un error le puede costar algo a alguien más; ligera en el resto."""
    datos, permisos, motivos = dicc(c, "datos"), dicc(c, "permisos"), []
    if datos.get("clasificacion") in CLASES[2:]:
        motivos.append({"confidencial": "datos confidenciales", "restringido": "datos restringidos"}[datos["clasificacion"]])
    if datos.get("contenido_no_confiable") or permisos.get("busca_en_internet"):
        motivos.append("lee contenido de terceros")
    if lista(permisos, "acciones_externas"):
        motivos.append("actúa fuera de la conversación")
    if lista(permisos, "dominios") or permisos.get("busca_en_internet"):
        motivos.append("usa internet")
    if c.get("compartida"):
        motivos.append("la usarán otras personas")
    if (riesgo(c) or 0) >= 2:
        motivos.append(RIESGOS[riesgo(c)])
    return ("completa" if motivos else "ligera"), motivos


def revisar(c):
    errores, avisos = [], []

    def pide(cond, texto):
        if not cond:
            errores.append(texto)

    for campo in ("requerimiento_original", "objetivo", "motivo_decision"):
        pide(str(c.get(campo) or "").strip(), f"{campo}: está vacío")
    decision = c.get("decision")
    pide(decision in DECISIONES, f"decision: debe ser una de {', '.join(sorted(DECISIONES))}")
    if decision != "skill":
        return errores, avisos

    nombre = str(c.get("nombre") or "")
    pide(NOMBRE.match(nombre) and len(nombre) <= 64,
         "nombre: usa minúsculas, números y guiones simples, hasta 64 caracteres")
    pide(not re.search(r"claude|anthropic", nombre), "nombre: no puede contener claude ni anthropic")
    for campo in ("usuarios", "salida", "valor"):
        pide(str(c.get(campo) or "").strip(), f"{campo}: está vacío")
    for campo in ("entradas", "dentro", "fuera", "entornos"):
        pide(textos(c, campo), f"{campo}: necesita al menos una frase, y todos los elementos deben ser texto")
    act = dicc(c, "activacion")
    for campo, minimo in (("debe", 3), ("no_debe", 3)):
        pide(len(textos(act, campo)) >= minimo, f"activacion.{campo}: necesita {minimo} frases reales o más")

    datos, permisos = dicc(c, "datos"), dicc(c, "permisos")
    pide(datos.get("clasificacion") in CLASES, f"datos.clasificacion: debe ser {', '.join(CLASES)}")
    if datos.get("clasificacion") in CLASES[2:]:
        pide(str(datos.get("entorno_autorizado") or "").strip(),
             "datos.entorno_autorizado: con datos sensibles, anota quién permitió usarlos en este entorno")
    pide(isinstance(datos.get("contenido_no_confiable"), bool), "datos.contenido_no_confiable: responde true o false")
    for campo in ("herramientas", "dominios", "tipos_de_archivo", "acciones_externas"):
        pide(isinstance(permisos.get(campo), list), f"permisos.{campo}: falta la lista; vacía significa ninguno")
    busca = permisos.get("busca_en_internet")
    pide(isinstance(busca, bool), "permisos.busca_en_internet: responde true si el agente hace búsquedas al usarla")
    # Una búsqueda trae páginas ajenas y a la vez manda texto afuera: cuenta por las dos.
    if (datos.get("clasificacion") in CLASES[2:] and (datos.get("contenido_no_confiable") or busca)
            and (lista(permisos, "dominios") or lista(permisos, "acciones_externas") or busca)):
        errores.append("combinación peligrosa: datos sensibles, contenido de terceros y salida al exterior en la "
                       "misma skill. Quita una de las tres o separa el trabajo en dos skills")

    propio = [k for k in lista(c, "conocimiento_propio") if isinstance(k, dict)]
    pide(len(propio) >= 2 and all(str(k.get("dato") or "").strip() and str(k.get("origen") or "").strip() for k in propio),
         "conocimiento_propio: anota al menos dos datos que solo sabe esta persona o su equipo, con su origen. "
         "Si no hay, una skill genérica haría lo mismo: pregunta más o no la construyas")
    pide(isinstance(c.get("depende_de"), list),
         "depende_de: lista lo externo que puede cambiar, como una API o una norma; vacía significa nada")
    if len(textos(c, "depende_de")) != len(lista(c, "depende_de")):
        pide(False, "depende_de: cada elemento es una frase, no un objeto")
    if formato(c) >= 2:
        pide(re.fullmatch(r"\d+\.\d+\.\d+", str(c.get("version") or "")),
             "version: la que se va a construir, como 0.1.0. El sí vale para esa y no para la siguiente")
        if not lista(c, "depende_de"):
            pide(str(c.get("sin_dependencias") or "").strip(), "sin_dependencias: si no depende de nada externo, di por qué. "
                 "Un producto, una app o un formato de otros es una dependencia")
        parecidas = str(c.get("parecidas") or "")
        pide(parecidas.strip(), "parecidas: di qué skills propias miraste y por qué no basta con ampliar una")
        pide(not re.search(r"https?://|github\.com|skills\.sh", parecidas, re.I), "parecidas: solo las de la persona o su equipo. "
             "Una skill de internet no se busca ni se adapta: puede traer instrucciones ocultas")
        pr = dicc(c, "pruebas")
        if not saltado(c, "medir"):
            pide(entero(pr, "casos") and CASOS[0] <= pr["casos"] <= CASOS_CON_PERMISO,
                 f"pruebas.casos: de {CASOS[0]} a {CASOS[1]}, uno por cada fallo distinto que la skill promete corregir; hasta {CASOS_CON_PERMISO} con permiso")
            caro, permiso = MODELO["con_permiso"]["modelo"], dicc(pr, "permiso")
            pide(1 <= entero(pr, "repeticiones") <= 3, "pruebas.repeticiones: 1; hasta 3 con permiso")
            pide(textos(pr, "modelos") and set(textos(pr, "modelos")) <= {MODELO["modelo"], caro},
                 f"pruebas.modelos: usa [\"{MODELO['modelo']}\"], el fijado en assets/modelo-de-prueba.json")
            if entero(pr, "casos") > CASOS[1] or entero(pr, "repeticiones") > 1 or caro in textos(pr, "modelos"):
                pide(str(permiso.get("pregunta") or "").strip() and es_si(permiso.get("palabras")), f"pruebas.permiso: más de {CASOS[1]} casos, repetirlos o usar "
                     f"{caro} pide permiso aparte. Dile cuántos agentes serían, por qué no bastan los de siempre, y anota pregunta y palabras. "
                     "Lo que pidió antes de ver el sustento no cuenta")
            pide(len(str(pr.get("por_que") or "").split()) >= 8, "pruebas.por_que: qué fallo cubre cada caso. Sin eso, la cantidad no está sustentada")
    if formato(c) >= 3:
        errores.extend(oficio.falta_trabaja_con(c))
    criterios = lista(c, "criterios")
    pide(len(criterios) >= 2, "criterios: necesita al menos dos")
    vistos = set()
    for n, k in enumerate(criterios, 1):
        k = k if isinstance(k, dict) else {}
        ident = str(k.get("id") or f"número {n}")
        pide(isinstance(k.get("id"), str) and re.fullmatch(r"[\w-]{1,20}", k["id"]) and ident not in vistos,
             f"criterio {ident}: necesita un id único de letras, números o guiones, como C1; con él se nombra un archivo")
        vistos.add(ident)
        pide(str(k.get("texto") or "").strip(), f"criterio {ident}: no tiene texto")
        pide(k.get("como") in FORMAS, f"criterio {ident}: como debe ser script, persona o juez")
        prueba = str(k.get("comprobacion") or "").strip()
        pide(prueba, f"criterio {ident}: falta comprobacion, qué se mira para decir sí o no")
        if prueba and VAGO.search(str(k.get("texto") or "")) and len(prueba) < 25:
            avisos.append(f"criterio {ident}: el texto es subjetivo y la comprobación es muy corta")
    if criterios and all(isinstance(k, dict) and k.get("como") == "juez" for k in criterios):
        avisos.append("criterios: todos dependen de un modelo como juez; busca uno que pueda comprobar un script")

    for p in lista(c, "preguntas_abiertas"):
        if isinstance(p, dict) and p.get("bloquea"):
            errores.append(f"pregunta sin responder que bloquea: {p.get('texto')}")

    revisar_riesgo(c, pide, avisos)
    mant = dicc(c, "mantenimiento")
    pide(str(mant.get("responsable") or "").strip(), "mantenimiento.responsable: está vacío")
    revisar_el = fecha(mant.get("revisar_el"))
    pide(revisar_el, "mantenimiento.revisar_el: usa una fecha AAAA-MM-DD")
    if revisar_el and (revisar_el - hoy()).days > 366:
        avisos.append("mantenimiento.revisar_el: está a más de un año; los modelos cambian antes")
    if len(lista(c, "dentro")) > 7:
        avisos.append("dentro: hay más de 7 elementos; probablemente son dos skills")
    return errores, avisos


def agentes(c):
    """Cuántos agentes pide la primera ronda y para qué. Es el gasto que la persona autoriza con el contrato."""
    pr = dicc(c, "pruebas")
    casos, guardado = entero(pr, "casos"), lista(pr, "ya_guardado")
    corridas = 0 if saltado(c, "medir") else casos * max(1, entero(pr, "repeticiones")) * len(lista(pr, "modelos"))
    partes = {"sin la skill": 0 if "sin la skill" in guardado or saltado(c, "linea-base") and not corridas else corridas or casos,
              "con la skill": corridas, "juez": 1 if corridas else 0,
              "activación": 0 if "activación" in guardado or saltado(c, "activacion") else 1, "revisor": 0 if saltado(c, "revisor") else 1}
    return {k: v for k, v in partes.items() if v}


def explicar_pruebas(c):
    pr, partes = dicc(c, "pruebas"), agentes(c)
    usa = " y ".join(map(str, lista(pr, "modelos"))) or MODELO["modelo"]
    lineas = [f"Pruebas: {sum(partes.values())} agentes en la primera ronda ({', '.join(f'{v} {k}' for k, v in partes.items())}), con {usa} y esfuerzo {MODELO['esfuerzo']}"]
    if partes.get("con la skill"):
        lineas += ["Si algo falla, se corrige todo junto y va una segunda ronda de 4 como máximo. Una tercera te la pido aparte",
                   f"Por qué esa cantidad: {pr.get('por_que')}"]
    if permiso := dicc(pr, "permiso"):
        lineas.append(f"Es más de lo habitual, con tu permiso: «{permiso.get('pregunta')}» «{permiso.get('palabras')}»")
    return lineas + ["El sí a este contrato autoriza esos agentes"]


def internet(permisos):
    partes = (["el agente hace búsquedas"] if permisos.get("busca_en_internet") else []) + [str(x) for x in lista(permisos, "dominios")]
    return ", ".join(partes) or "no"


def aprobacion_valida(c):
    a = dicc(c, "aprobacion")
    return bool(a.get("por")) and bool(a.get("palabras")) and a.get("huella") == huella_contrato(c)


def resumen(c):
    niv, motivos = nivel(c)
    datos, permisos, mant = dicc(c, "datos"), dicc(c, "permisos"), dicc(c, "mantenimiento")
    vinetas = lambda xs: "\n".join(f"  - {x}" for x in xs) or "  - ninguno"
    partes = [f"# Contrato: {c.get('nombre') or '(sin nombre)'}" + (f" {c['version']}" if c.get("version") else ""), "",
              f"Pedido original: {c.get('requerimiento_original')}", f"Objetivo: {c.get('objetivo')}",
              f"Decisión: {c.get('decision')}. {c.get('motivo_decision')}"]
    if c.get("decision") == "skill":
        partes += [f"Vale la pena porque: {c.get('valor')}",
                   f"Revisión: {niv}" + (f", porque {'; '.join(motivos)}" if motivos else ""), "",
                   *(["Lo que me dijiste:", vinetas(f"{e.get('pregunta') or TITULOS.get(e.get('tema'), e.get('tema'))} → {e.get('respuesta')}"
                                                     + (" (lo supuse yo)" if e.get("origen") == "supuesto" else "")
                                                     for e in lista(c, "entrevista") if isinstance(e, dict)),
                      f"Skills parecidas: {c.get('parecidas')}",
                      *explicar_pruebas(c),
                      *([f"Saltado a pedido tuyo: {', '.join(str(o.get('paso')) for o in lista(c, 'omitidos') if isinstance(o, dict))}"] if lista(c, "omitidos") else [])]
                     if formato(c) >= 2 else []),
                   *(oficio.lineas(c) if formato(c) >= 3 else []),
                   "Se apoya en este contexto:",
                   vinetas(f"{k.get('dato')} (origen: {k.get('origen')})" for k in lista(c, "conocimiento_propio") if isinstance(k, dict)),
                   "Hace:", vinetas(lista(c, "dentro")), "No hace:", vinetas(lista(c, "fuera")),
                   "Entrega:", f"  - {c.get('salida')}", "Está bien cuando:",
                   vinetas(f"{k.get('texto')} (lo comprueba: {k.get('como')}" + (f"; el número: {k['numero_de']}" if k.get("numero_de") else "") + ")" for k in lista(c, "criterios") if isinstance(k, dict)),
                   f"Datos: {datos.get('clasificacion')}. Prohibido: {', '.join(map(str, lista(datos, 'prohibido'))) or 'nada declarado'}",
                   f"Internet: {internet(permisos)}",
                   f"Acciones externas: {', '.join(map(str, lista(permisos, 'acciones_externas'))) or 'ninguna'}",
                   f"Riesgo: {'sin declarar' if riesgo(c) is None else f'{riesgo(c)}, {RIESGOS[riesgo(c)]}'}",
                   *([f"Se detiene si: {'; '.join(map(str, lista(dicc(c, 'riesgo'), 'detenerse_si')))}",
                      f"Vuelta atrás: {dicc(c, 'riesgo').get('vuelta_atras')}"] if (riesgo(c) or 0) >= 2 else []),
                   f"Destino: {c.get('destino') or 'uso propio, sin reglas de un repositorio'}",
                   f"Depende de: {', '.join(map(str, lista(c, 'depende_de'))) or 'nada externo'}",
                   "Supuestos por confirmar:", vinetas(lista(c, "supuestos")),
                   f"Responsable: {mant.get('responsable')}. Próxima revisión: {mant.get('revisar_el')}"]
    return "\n".join(partes)


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("contrato")
    p.add_argument("--aprobar", metavar="NOMBRE", help="úsalo solo después de que esa persona diga que sí")
    p.add_argument("--pregunta", metavar="TEXTO", help="la pregunta exacta que contestó; un sí a otra cosa no aprueba el contrato")
    p.add_argument("--palabras", metavar="TEXTO", help="la frase exacta con la que aprobó")
    a = p.parse_args()
    if a.aprobar and not (a.palabras or "").strip():
        p.error("--aprobar pide --palabras con la frase exacta de la persona; sin su sí no hay aprobación")
    if a.aprobar:
        exigir_si(a.palabras, "el contrato")
    c = leer_json(a.contrato, dict)
    if a.aprobar and formato(c) >= 2 and "contrato" not in (a.pregunta or "").lower():
        p.error("--aprobar pide --pregunta con la pregunta exacta, y tiene que nombrar el contrato: «¿Apruebas este contrato?»")
    errores, avisos = revisar(c)
    es_skill = c.get("decision") == "skill"
    pendientes = falta_entrevista(c) if formato(c) >= 2 and es_skill else []
    if formato(c) >= 3 and es_skill and not saltado(c, "oficio"):
        pendientes += oficio.falta_oficio(c)
    hecha = pathlib.Path(a.contrato).resolve().parent / "entrega.json"
    ya = ultima_aprobada(leer_json(hecha, dict)) if hecha.is_file() else {}
    # Renovar la fecha o corregir algo de una versión ya entregada no obliga a pasarla al formato nuevo.
    if formato(c) < 3 and es_skill and not (ya and serie(ya.get("version")) == serie(c.get("version") or ya.get("version"))):
        (pendientes if a.aprobar else avisos).append(f"contrato de formato {formato(c)}: no trae la investigación del oficio ni con qué trabaja la skill. Para pedir un sí nuevo usa version_contrato 3, como assets/contrato.ejemplo.json")
    print(resumen(c))
    for titulo, xs in (("Falta corregir", errores), ("Falta antes de pedir el sí", pendientes), ("Conviene mirar", avisos)):
        if xs:
            print(f"\n{titulo}:")
            print("\n".join(f"  - {x}" for x in xs))
    if errores or pendientes:
        sys.exit("\nNo se aprobó: falta lo de arriba." if a.aprobar and not errores else 1)
    if a.aprobar:
        c["aprobacion"] = {"por": a.aprobar.strip(), "pregunta": (a.pregunta or "").strip(), "palabras": a.palabras.strip(),
                           "fecha": hoy().isoformat(), "huella": huella_contrato(c)}
        escribir_json(a.contrato, c)
        carpeta = pathlib.Path(a.contrato).resolve().parent
        if carpeta.name == "forge" and (carpeta.parent / "SKILL.md").is_file():
            # Si la skill ya no es la que se entregó, se construyó antes de este sí. Queda escrito así.
            hecha = leer_json(carpeta / "entrega.json", dict) if (carpeta / "entrega.json").exists() else {}
            iguales = [x for x in (ultima_aprobada(hecha), hecha) if x and sin_forge(x.get("archivos")) == sin_forge(huellas(carpeta.parent))]
            registrar(carpeta.parent, "contrato", "aprobado" if iguales else "tarde", f"por {a.aprobar.strip()}")
            if not iguales:
                print("\nOjo: la skill ya estaba escrita o cambiada antes de este sí. La hoja de pasos lo va a decir.")
        print(f"\nAprobado por {a.aprobar.strip()}. Si el contrato cambia, hay que aprobarlo otra vez.")
    else:
        print("\nAprobación: " + ("vigente" if aprobacion_valida(c) else "pendiente"))


if __name__ == "__main__":
    main()
