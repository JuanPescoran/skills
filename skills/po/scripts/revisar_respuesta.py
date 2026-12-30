#!/usr/bin/env python3
"""Revisa lo que respondió Copilot, une sus partes y dice qué falta. No usa internet ni cambia los originales.

  python revisar_respuesta.py po-registros.json
  python revisar_respuesta.py parte1.txt parte2.txt po-registros-2.json --unir todo.json

Acepta el archivo JSON que piden los prompts, un texto pegado que lo contenga, y los reportes por partes con
[R01], TIPO:, QUIEN:. --unir guarda un solo JSON con lo sensible tapado, que es el que se usa de ahí en adelante.

Sale con 0 si se puede usar, 1 si falta algo y 2 si no hay nada que leer."""
import argparse
import collections
import datetime as dt
import json
import pathlib
import re
import sys

OCULTO = "[OCULTO]"
DE_CLAVE = r"(?:contraseña|password|passwd|pwd|secret|token|api[_-]?key|access[_-]?key|private[_-]?key)"
CAMPO_CLAVE = re.compile(rf"(?i)[\w-]*{DE_CLAVE}[\w-]*")
SENSIBLE = (
    ("clave privada", re.compile(r"-----BEGIN [A-Z ]{0,30}PRIVATE KEY-----[\s\S]*?(?:-----END [A-Z ]{0,30}PRIVATE KEY-----|\Z)")),
    ("URL con usuario y clave", re.compile(r"(?<=://)[^\s/:@]{1,80}:[^\s/@]{1,200}(?=@)")),
    ("URL con parámetros", re.compile(r"(?<=\S)\?[^\s\"'|)>]{0,500}=[^\s\"'|)>]+")),
    ("token", re.compile(r"\beyJ[\w-]{8,}(?:\.[\w-]+){0,2}|\bgh[pousr]_\w{20,}|\bgithub_pat_\w{20,}|\bAKIA[0-9A-Z]{16}\b|\bxox[a-z]-[\w-]{10,}|\bsk-[\w-]{16,}|\bglpat-[\w-]{16,}"
                         r"|\bAIza[\w-]{30,}|(?i:\b(?:basic|bearer)\s+)(?=[\w.~+/=-]*[\dA-Z=])[\w.~+/=-]{12,}")),
    ("clave", re.compile(rf"(?i)\b[\w-]{{0,40}}(?:{DE_CLAVE}|\bclave|\bpass)[\w-]{{0,20}}[\"']?\s{{0,3}}(?:es\s+|[:=]\s{{0,3}}[\"']?)(?!\[OCULTO\])[^\s\"',;|]{{6,}}"
                         r"|\b(?:clave|contraseña|password|pass|token)\b(?:\s+\w{1,30}){1,5}?\s+es\s+(?!\[OCULTO\])(?=\S{0,60}\d)[^\s\"',;|]{6,}"
                         r"|\busuario\b[\s:]{1,3}\S{1,40}\s{0,3}/\s{0,3}(?=\S{0,60}\d)[^\s\"',;|]{6,}")),
    ("tarjeta", re.compile(r"\b(?:\d[ -]?){13,16}\b")),
    ("documento o celular", re.compile(r"(?i)\bDNI\b\W{0,3}\d{8}\b|(?<![\d.])9\d{8}\b")),
    ("correo personal", re.compile(r"(?i)\b[\w.+-]{1,64}@(?:gmail|hotmail|outlook|yahoo|icloud)\.\w+")),
)
LARGO, PESO = 4000, 10_000_000  # un texto más largo que eso se corta, y un archivo más pesado no se lee
LISTAS = {"extraccion": ("fuentes", "registros", "contradicciones", "pendientes", "no_visto"),
          "exploracion": ("asuntos", "fuentes", "personas", "archivos", "no_visto"),
          "auditoria": ("afirmaciones", "encontrado", "no_visto"), "precedentes": ("encontrado", "no_visto"), "tono": ("situaciones", "no_visto")}
PRINCIPAL = {"extraccion": "registros", "exploracion": "asuntos", "auditoria": "afirmaciones", "precedentes": "encontrado", "tono": "situaciones"}
APARTE = ("puntos", "huecos", "personas", "ya_hecho", "aprobaciones")  # listas que Copilot puede omitir
CAMPOS = {"TIPO": "tipo", "QUIEN": "quien", "PARA": "para", "CUANDO": "cuando", "DONDE": "donde", "QUE": "que", "CITA": "cita",
          "SUSTENTO": "sustento", "TANGIBLE": "tangible", "ESTADO": "estado"}
SECCIONES = {"FUENTES": "fuentes", "REGISTROS": "registros", "CONTRADICCIONES": "contradicciones", "PENDIENTES": "pendientes", "NO PUDE VER": "no_visto"}
NADA = {"", "NO VISIBLE", "NO ENCONTRADO", "NINGUNO", "NINGUNA", "SIN SUSTENTO", "NO", "SIN DUENO", "SIN FECHA", "SIN ACLARAR", "R##"}


def plano(texto):
    return str(texto or "").translate(str.maketrans("áéíóúñÁÉÍÓÚÑ", "aeiounAEIOUN")).strip()


def limpio(texto):
    texto = str(texto or "").strip()
    return "" if plano(texto).strip("\"' .").upper() in NADA else texto


def referencias(valor):
    valor = " ".join(map(str, valor)) if isinstance(valor, list) else str(valor or "")
    return ["R%02d" % int(n) for n in re.findall(r"\bR(\d+)\b", valor)]


def fecha(texto):
    """Devuelve la fecha y si traía hora. Entiende AAAA-MM-DD, dd/mm/aaaa y la hora en 12 o 24 horas."""
    texto = str(texto or "")
    iso, corta = re.search(r"(\d{4})-(\d{2})-(\d{2})", texto), re.search(r"(\d{1,2})/(\d{1,2})/(\d{4})", texto)
    if not iso and not corta:
        return None, False
    anio, mes, dia = map(int, iso.groups()) if iso else map(int, reversed(corta.groups()))
    hora = re.search(r"(\d{1,2}):(\d{2})\s*([ap])?", texto[(iso or corta).end():], re.I)
    h, m = (int(hora.group(1)), int(hora.group(2))) if hora else (0, 0)
    if hora and hora.group(3):
        h = h % 12 + (12 if hora.group(3).lower() == "p" else 0)
    try:
        return dt.datetime(anio, mes, dia, h, m), bool(hora)
    except ValueError:
        return None, False


def es_tarjeta(texto):
    cifras = [int(c) for c in texto if c.isdigit()]
    suma = sum(c if i % 2 == 0 else (c * 2 - 9 if c > 4 else c * 2) for i, c in enumerate(reversed(cifras)))
    return 13 <= len(cifras) <= 16 and suma % 10 == 0


def tapar(valor, donde, vistos):
    if isinstance(valor, dict):
        salida = {}
        for k, v in valor.items():
            lugar = f"{donde}.{k}" if donde else str(k)
            if isinstance(v, str) and len(v) > 5 and v != OCULTO and CAMPO_CLAVE.fullmatch(str(k)):
                vistos.append(f"{lugar}: clave")
                v = OCULTO
            salida[k] = tapar(v, lugar, vistos)
        return salida
    if isinstance(valor, list):
        return [tapar(v, f"{donde} {v.get('id', i + 1) if isinstance(v, dict) else i + 1}", vistos) for i, v in enumerate(valor)]
    if not isinstance(valor, str):
        return valor
    if len(valor) > LARGO:
        valor = valor[:LARGO] + " [cortado]"
    for nombre, patron in SENSIBLE:
        def cambio(hallado, nombre=nombre):
            if nombre == "tarjeta" and not es_tarjeta(hallado.group()):
                return hallado.group()
            vistos.append(f"{donde}: {nombre}")
            return OCULTO
        valor = patron.sub(cambio, valor)
    return valor


def leer_bloque(texto):
    """Lee el reporte por partes: [R01] y una etiqueta por línea."""
    datos = {k: [] for k in LISTAS["extraccion"]}
    datos.update(tipo="extraccion", tema="", desde="", hasta="", cortado=not re.search(r"-{2,}\s*FIN\s*-{2,}", texto, re.I))
    actual, registro, campo = None, None, None
    for cruda in texto.splitlines():
        linea = re.sub(r"\*\*|`", "", cruda).strip().lstrip("•*").strip()
        titulo = re.match(r"-{2,}\s*([^-|]+?)\s*-{2,}$", linea)
        if not linea or linea.upper() == "CONTINUA" or re.match(r"-{2,}\s*FIN", linea, re.I):
            campo = None
        elif titulo and plano(titulo.group(1)).upper() in SECCIONES:
            actual, registro, campo = SECCIONES[plano(titulo.group(1)).upper()], None, None
        elif actual is None:
            par = re.match(r"(TEMA|PERIODO)\s*:\s*(.*)", plano(linea), re.I)
            if par and par.group(1).upper() == "TEMA":
                datos["tema"] = linea.split(":", 1)[1].strip()
            elif par:
                limites = [fecha(x)[0] for x in re.findall(r"\d{1,2}/\d{1,2}/\d{4}|\d{4}-\d{2}-\d{2}", linea)]
                if len(limites) == 2 and all(limites):
                    datos["desde"], datos["hasta"] = (f"{x:%Y-%m-%d}" for x in limites)
        elif actual == "registros":
            marca = re.match(r"\[?R(\d+)\]?$", linea)
            par = re.match(r"([A-Za-zÁÉÍÓÚáéíóú]+)\s*:\s*(.*)", linea)
            if marca:
                registro, campo = {"id": "R%02d" % int(marca.group(1))}, None
                datos["registros"].append(registro)
            elif registro is not None and par and plano(par.group(1)).upper() in CAMPOS:
                campo = CAMPOS[plano(par.group(1)).upper()]
                registro[campo] = par.group(2).strip()
            elif registro is not None and campo:
                registro[campo] += " " + linea
        elif limpio(linea):
            partes = [x.strip() for x in linea.split("|")]
            if actual == "fuentes" and len(partes) > 1:
                datos["fuentes"].append({"id": partes[0], "nombre": partes[1], "cobertura": partes[-1].lower(), "visto": " | ".join(partes[2:-1])})
            elif actual == "contradicciones":
                datos[actual].append({"entre": referencias(partes[1] if len(partes) > 1 else linea), "detalle": " | ".join(partes[2:-1]) or linea,
                                      "aclarado_por": "".join(referencias(partes[-1])[:1]) if len(partes) > 3 else ""})
            elif actual == "pendientes":
                partes += [""] * (5 - len(partes))
                datos[actual].append({"que": partes[1] or linea, "responsable": limpio(partes[2]), "limite": limpio(partes[3]), "de": referencias(partes[4])})
            else:
                datos[actual].append({"que": linea})
    for registro in datos["registros"]:
        estado = registro.get("estado", "")
        registro["cerrado_por"] = "".join(referencias(estado)[:1])
        registro["estado"] = "cerrado" if "CERRADO" in estado.upper() else "abierto" if "ABIERTO" in estado.upper() else "no se sabe"
        registro["tangible"] = re.sub(r"(?i)^s[ií]\b[:, ]*", "", limpio(registro.get("tangible")))
        for clave in ("quien", "para", "cita", "sustento", "cuando"):
            registro[clave] = limpio(registro.get(clave))
    return datos


def leer(texto):
    """Devuelve los datos, o un texto que explica por qué no se pueden leer."""
    if re.search(r"^\W*\[?R\d+\]?\W*$", texto, re.M) and "TIPO" in texto and not re.search(r'"registros"\s*:', texto):
        return leer_bloque(texto)
    inicio, fin = texto.find("{"), texto.rfind("}")
    if inicio < 0:
        return "no trae el JSON ni registros [R01]. Vuelve a pegar el prompt en un chat nuevo de Copilot"
    try:
        datos = json.loads(texto[inicio:fin + 1])
    except ValueError as error:
        return f"el JSON está cortado o mal cerrado ({error}). Pide a Copilot: «El archivo no abre. Vuelve a crearlo con código y comprueba que sea JSON válido»"
    if not isinstance(datos, dict):
        return "el JSON no tiene la estructura pedida"
    tipo = next((t for t, clave in (("exploracion", "asuntos"), ("auditoria", "afirmaciones"), ("extraccion", "registros"), ("precedentes", "encontrado"), ("tono", "situaciones"))
                 if clave in datos), "extraccion")
    if PRINCIPAL[tipo] not in datos:
        return f"el JSON no trae «{PRINCIPAL[tipo]}»"
    datos["tipo"] = tipo
    for clave in LISTAS[tipo]:
        lista = datos.get(clave)
        datos[clave] = [x if isinstance(x, dict) else {"que": str(x)} for x in lista if x] if isinstance(lista, list) else []
    for x in datos.get("fuentes", []):
        x["id"] = x["id"] if isinstance(x.get("id"), str) else str(x.get("id") or "")
    for clave in APARTE:
        if clave in datos and clave not in LISTAS[tipo]:
            datos[clave] = [x for x in datos[clave] if isinstance(x, dict)] if isinstance(datos[clave], list) else []
    for registro in datos.get("registros", []):
        registro["donde"] = registro["donde"] if isinstance(registro.get("donde"), str) else str(registro.get("donde") or "")
        registro["id"] = "".join(referencias(registro.get("id"))[:1])
        for clave in ("responde_a", "cerrado_por"):
            registro[clave] = "".join(referencias(registro.get(clave))[:1])
        for clave in ("quien", "para", "cita", "sustento", "tangible"):
            registro[clave] = limpio(registro.get(clave))
    return datos


def unir(partes):
    todo, avisos = partes[0], []
    for parte in partes[1:]:
        if parte["tipo"] != todo["tipo"]:
            return todo, [f"hay archivos de tipos distintos ({todo['tipo']} y {parte['tipo']}): revísalos por separado"]
        cambio = {}
        propias = {plano(f.get("nombre")).lower(): f.get("id") for f in todo.get("fuentes", [])}
        for fuente in parte.get("fuentes", []):
            nombre = plano(fuente.get("nombre")).lower()
            if nombre not in propias:
                propias[nombre] = f"F{len(todo['fuentes']) + 1}"
                todo["fuentes"].append({**fuente, "id": propias[nombre]})
            cambio[fuente.get("id")] = propias[nombre]
        conocidos = {r.get("id") for r in todo.get("registros", [])}
        for registro in parte.get("registros", []):
            registro["donde"] = cambio.get(registro.get("donde"), registro.get("donde"))
            if registro["id"] in conocidos:
                avisos.append(f"{registro['id']} venía en dos partes; quedó el primero")
            else:
                todo["registros"].append(registro)
        for clave in LISTAS[todo["tipo"]]:
            if clave not in ("fuentes", "registros"):
                todo[clave] += [x for x in parte[clave] if x not in todo[clave]]
        todo["cortado"] = parte.get("cortado", False)
        for clave in ("puntos", "huecos"):
            if parte.get(clave):
                todo[clave] = parte[clave]
        for clave in ("personas", "ya_hecho", "aprobaciones"):
            if parte.get(clave) and clave not in LISTAS[todo["tipo"]]:
                todo[clave] = todo.get(clave, []) + [x for x in parte[clave] if x not in todo.get(clave, [])]
        for clave in ("desde", "hasta", "tema"):
            todo[clave] = todo.get(clave) or parte.get(clave)
    return todo, avisos


def dias_sin_nada(datos, fechas):
    desde, hasta = fecha(datos.get("desde"))[0], fecha(datos.get("hasta"))[0]
    if not desde or not hasta or (hasta - desde).days > 60:
        return []
    con = {f.date() for f in fechas}
    dias = [(desde + dt.timedelta(n)).date() for n in range((hasta - desde).days + 1)]
    return [f"{d:%d/%m}" + (" (fin de semana)" if d.weekday() > 4 else "") for d in dias if d not in con]


def revisar_registros(datos):
    faltas, avisos, registros = [], [], datos["registros"]
    ids, fuentes = {r["id"] for r in registros}, {f.get("id"): f for f in datos["fuentes"]}
    desde, hasta = fecha(datos.get("desde"))[0], fecha(datos.get("hasta"))[0]
    fechas = []
    for r in registros:
        cuando, con_hora = fecha(r.get("cuando"))
        faltan = [n for n, v in (("quién", r.get("quien")), ("cita", r.get("cita")), ("fecha y hora", cuando and con_hora)) if not v]
        if faltan:
            avisos.append(f"{r['id']} no trae {', '.join(faltan)}: no lo uses como hecho")
        if cuando:
            fechas.append(cuando)
            if desde and hasta and not desde <= cuando < hasta + dt.timedelta(1):
                avisos.append(f"{r['id']} está fuera del periodo pedido")
        if plano(r.get("tipo")).lower().startswith("avance") and not r.get("tangible"):
            avisos.append(f"{r['id']} es un avance dicho, sin prueba")
        if r.get("donde") not in fuentes:
            avisos.append(f"{r['id']} no dice de qué fuente sale")
        for clave in ("responde_a", "cerrado_por"):
            if r.get(clave) and r[clave] not in ids:
                avisos.append(f"{r['id']} apunta a {r[clave]}, que no existe")
    for clave, campo in (("contradicciones", "entre"), ("pendientes", "de")):
        for i, x in enumerate(datos[clave], 1):
            sueltos = set(referencias(x.get(campo))) - ids
            if sueltos or not referencias(x.get(campo)):
                avisos.append(f"{clave} {i}: " + (f"cita {', '.join(sorted(sueltos))}, que no existe" if sueltos else "no dice de qué registro sale"))
    if datos.get("cortado"):
        faltas.append("Copilot no terminó: faltan registros, contradicciones y pendientes. Usa el modo terminar")
    sin_estado = sum(plano(r.get("estado")).lower() not in ("abierto", "cerrado") for r in registros)
    if sin_estado:
        avisos.append(f"{sin_estado} de {len(registros)} registros sin estado: dedúcelo leyendo los registros siguientes")
    vacios = dias_sin_nada(datos, fechas)
    if vacios:
        avisos.append("días sin registros: " + ", ".join(vacios))
    usadas = {r.get("donde") for r in registros}
    for clave, f in fuentes.items():
        if clave not in usadas:
            avisos.append(f"{clave} «{f.get('nombre')}» está en la lista, pero ningún registro sale de ahí")
        elif "completa" not in plano(f.get("cobertura")).lower():
            avisos.append(f"{clave} «{f.get('nombre')}»: cobertura {f.get('cobertura') or 'sin decir'}")
    if fechas:
        r = max((x for x in registros if fecha(x.get("cuando"))[1]), key=lambda x: fecha(x["cuando"])[0], default=None)
        if r:
            avisos.append(f"hora por comprobar en Teams: {r['id']}, {r.get('quien')}, {r.get('cuando')}. Si allá sale otra, todas están corridas")
    return faltas, avisos


def revisar(datos):
    faltas, avisos = revisar_registros(datos) if datos["tipo"] == "extraccion" else ([], [])
    if datos["tipo"] == "auditoria":
        for a in datos["afirmaciones"]:
            if plano(a.get("veredicto")).lower().startswith("confirmada") and not limpio(a.get("cita")):
                avisos.append(f"{a.get('id')} dice confirmada y no trae cita: trátala como sin evidencia")
    for x in datos.get("puntos", []):
        if not referencias(x.get("registros")):
            avisos.append(f"nadie habló de «{x.get('punto')}»: está en el tema y ningún registro lo trata")
    for x in datos.get("huecos", []):
        avisos.append(f"hueco {x.get('id')}: {limpio(x.get('resultado')) or 'Copilot no contestó'}")
    for x in datos.get("aprobaciones", []):
        if limpio(x.get("que")) and not plano(x.get("estado")).lower().startswith("dada"):
            avisos.append(f"falta una aprobación: {x['que']}, la da {limpio(x.get('quien_la_da')) or 'no se sabe quién'}")
    if datos["tipo"] == "tono":
        for x in datos["situaciones"]:
            if not isinstance(x.get("mensajes_leidos"), int) or x["mensajes_leidos"] < 5:
                avisos.append(f"{x.get('id')} sale de {x.get('mensajes_leidos') or 0} mensajes: no alcanza para copiar un estilo")
    if datos["tipo"] == "precedentes" and not datos["encontrado"]:
        avisos.append("no encontró nada que ya exista; buscó con: " + (", ".join(map(str, datos.get("palabras_usadas") or [])) or "no lo dice"))
    elif not datos[PRINCIPAL[datos["tipo"]]]:
        faltas.append(f"«{PRINCIPAL[datos['tipo']]}» llegó vacío")
    conteo = datos.get("conteo") if isinstance(datos.get("conteo"), dict) else {}
    for clave, dicho in conteo.items():
        if isinstance(datos.get(clave), list) and isinstance(dicho, int) and dicho != len(datos[clave]) and not datos.get("unido"):
            faltas.append(f"Copilot dice {dicho} {clave} y llegaron {len(datos[clave])}")
    for x in datos["no_visto"]:
        if limpio(x.get("que")):
            avisos.append("Copilot no lo vio: " + " · ".join(str(v) for v in (x.get("que"), x.get("quien"), x.get("cuando")) if v))
    return faltas, avisos


def main():
    for salida in (sys.stdout, sys.stderr):
        if hasattr(salida, "reconfigure"):
            salida.reconfigure(encoding="utf-8", errors="replace")
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("respuesta", nargs="+", help="uno o más archivos, en orden")
    a.add_argument("--unir", metavar="SALIDA", help="guarda todo en un solo JSON con lo sensible tapado")
    p = a.parse_args()
    partes = []
    for ruta in p.respuesta:
        try:
            crudo = pathlib.Path(ruta).read_bytes()
        except OSError:
            print(f"{ruta}: no se puede abrir. Revisa la ruta.", file=sys.stderr)
            return 2
        if len(crudo) > PESO:
            print(f"{ruta}: pesa demasiado para ser una respuesta de Copilot. Pide menos días o un solo tema.", file=sys.stderr)
            return 2
        if crudo[:4] in (b"\xd0\xcf\x11\xe0", b"PK\x03\x04"):
            print(f"{ruta}: es un documento de Office o un comprimido, no un JSON. Si está protegido, no lo abras: pide a la persona el contenido que sí pueda compartir.", file=sys.stderr)
            return 2
        datos = leer(crudo.decode("utf-16" if crudo[:2] in (b"\xff\xfe", b"\xfe\xff") else "utf-8-sig", errors="replace"))
        if isinstance(datos, str):
            print(f"{ruta}: {datos}.", file=sys.stderr)
            return 2
        partes.append(datos)
    vistos = []
    datos, extra = unir(partes)
    datos["unido"] = len(partes) > 1
    datos = tapar(datos, "", vistos)
    faltas, avisos = revisar(datos)
    if p.unir:
        destino = pathlib.Path(p.unir)
        if any(destino.resolve() == pathlib.Path(r).resolve() for r in p.respuesta):
            print("--unir necesita otro nombre, para no pisar el original.", file=sys.stderr)
            return 2
        datos["conteo"] = {k: len(datos[k]) for k in LISTAS[datos["tipo"]]}
        datos.pop("unido")
        destino.write_text(json.dumps(datos, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"{datos['tipo']}: " + ", ".join(f"{len(datos[k])} {k}" for k in LISTAS[datos["tipo"]]))
    if datos["tipo"] == "extraccion":
        print("por tipo: " + ", ".join(f"{n} {t}" for t, n in collections.Counter(plano(r.get("tipo")).lower() for r in datos["registros"]).most_common()))
    hechos = [" · ".join(str(v) for v in (x.get("que"), x.get("donde"), x.get("ambiente"), x.get("quien")) if limpio(v)) for x in datos.get("ya_hecho", []) if limpio(x.get("que"))]
    for titulo, lista in (("YA EXISTE: ábrelo o ubícalo antes de pedir que se construya", hechos), ("DATOS SENSIBLES: avisa a la persona dónde están, sin repetirlos", vistos), ("FALTA", faltas), ("TEN EN CUENTA", extra + avisos)):
        if lista:
            print(f"\n{titulo}\n" + "\n".join(f"- {x}" for x in dict.fromkeys(lista)))
    return 1 if faltas else 0


if __name__ == "__main__":
    sys.exit(main())
