"""Revisa una skill: formato, seguridad y mantenimiento. Lo que la política no permite, se rechaza.

Uso:
  python revisar_skill.py carpeta                mientras la escribes
  python revisar_skill.py carpeta --publicar     antes de entregarla
  python revisar_skill.py carpeta --ajena        una skill que no hiciste tú: ignora su contrato y sus excepciones
  python revisar_skill.py carpeta --json         salida para otros programas
  python revisar_skill.py carpeta --aceptar-excepciones "Nombre" --palabras "lo que dijo al aceptarlas"

Sale con 0 si no hay errores y con 1 si los hay. references/seguridad.md explica cada regla."""
import argparse
import hashlib
import json
import pathlib
import re
import sys

from comun import (IGNORAR_CARPETAS, NOMBRE, archivos, escribir_json, fecha, hoy, huella_contenido, leer_encabezado,
                   leer_json, registrar, version_de)
from oficio import ES_UNA_SKILL, direcciones, falta_en_guia, servidor
from patrones import (SECRETO, OCULTO, DINAMICO, BAJA_Y_EJECUTA, RED, DESTRUIR, AL_CARGAR, INSTALA, SIGILO,
                      A_ESCONDIDAS, NEGADO, ENVIO, RUTA_PERSONAL, CORREO, ENLACE, COMENTARIO,
                      EJECUTA_TEXTO, ABRE_SHELL, SIN_PREGUNTAR)
from comandos import buscar as comandos_que_cambian
from pasos import correccion, estado, exigir_si, formato, medicion_vale, mediciones, saltado
from revisar_contrato import CASOS, aprobacion_valida, dicc, lista, nivel, revisar, riesgo

ESTANDAR = {"name", "description", "license", "compatibility", "metadata", "allowed-tools"}
TIPOS = {".md", ".py", ".json", ".jsonl", ".yaml", ".yml", ".csv", ".txt"}
CODIGO = {".py", ".js", ".mjs", ".ts", ".sh", ".bash", ".ps1", ".psm1", ".bat", ".cmd", ".rb"}
# Reglas que a veces aciertan en algo legítimo. Una clave, un paso que falta o un contrato no se aceptan por esta vía.
ADMITEN_EXCEPCION = {"S2", "S5", "S6", "S7", "S8", "S9", "S10", "S11", "S14", "S15", "S16", "S18"}
# Repositorios y tiendas donde se publican skills. La documentación oficial no entra, aunque su ruta diga «skills».
RESERVADOS = {"example.com", "example.org", "example.net", "example.invalid"}


def huella_archivo(ruta):
    return hashlib.sha256(ruta.read_bytes().replace(b"\r\n", b"\n")).hexdigest() if ruta.is_file() else ""


class Informe:
    def __init__(self, carpeta, excepciones=(), publicar=False):
        self.carpeta, self.excepciones, self.publicar = carpeta, list(excepciones), publicar
        self.items, self.usadas = [], []

    def poner(self, grave, regla, archivo, texto, lugar=(0, "")):
        texto += f" (línea {lugar[0]})" if lugar[0] else ""
        for e in self.excepciones:
            if regla not in ADMITEN_EXCEPCION or e.get("regla") != regla or e.get("archivo") != archivo or not e.get("motivo"):
                continue
            # La aceptación vale para el contenido que la persona vio. Si el archivo cambia, se pide otra vez.
            if e.get("aprobado_por") and e.get("huella") and e["huella"] == huella_archivo(self.carpeta / archivo):
                if e not in self.usadas:
                    self.usadas.append(e)
                return
            grave = grave and self.publicar
            falta = "el archivo cambió desde que se aceptó" if e.get("aprobado_por") else "falta que una persona la acepte"
            texto += f". Excepción propuesta, {falta}: {e['motivo']}"
        # El fragmento va aparte: es texto ajeno y no debe copiarse a la ficha.
        item = {"grave": bool(grave), "regla": regla, "archivo": archivo, "texto": texto, "fragmento": lugar[1]}
        if item not in self.items:
            self.items.append(item)

    def errores(self):
        return [i for i in self.items if i["grave"]]


def revisar_formato(carpeta, inf, publicar):
    texto = (carpeta / "SKILL.md").read_text(encoding="utf-8", errors="replace")
    campos, cuerpo, problemas = leer_encabezado(texto)
    for x in problemas:
        inf.poner(True, "F1", "SKILL.md", x)
    nombre, desc = str(campos.get("name", "")), str(campos.get("description", "")).strip()
    if not (NOMBRE.match(nombre) and len(nombre) <= 64):
        inf.poner(True, "F2", "SKILL.md", "name debe usar minúsculas, números y guiones simples, hasta 64 caracteres")
    elif nombre != carpeta.name:
        inf.poner(True, "F2", "SKILL.md", f"name dice {nombre} y la carpeta se llama {carpeta.name}")
    if re.search(r"claude|anthropic", nombre):
        inf.poner(True, "F2", "SKILL.md", "name no puede contener claude ni anthropic")
    if not 1 <= len(desc) <= 1024:
        inf.poner(True, "F3", "SKILL.md", f"description tiene {len(desc)} caracteres; el límite es de 1 a 1024")
    if re.search(r"[<>]", desc):
        inf.poner(True, "F3", "SKILL.md", "description no puede llevar los signos < o >")
    if desc and not re.search(r"\b([uú]sal[ao]|usar|[uú]sese|use (this|when|it)|cuando|when)\b", desc, re.I):
        inf.poner(False, "F3", "SKILL.md", "description no dice cuándo usarla; el agente decide solo con ese texto")
    extra = sorted(set(campos) - ESTANDAR - {"hooks"})
    if extra:
        inf.poner(False, "F4", "SKILL.md", f"campos fuera del estándar, que otros agentes ignoran: {', '.join(extra)}")
    if isinstance(campos.get("allowed-tools"), list):
        inf.poner(False, "F4", "SKILL.md", "allowed-tools es una lista; el estándar pide un texto separado por espacios")
    lineas, tokens = cuerpo.count("\n") + 1, len(cuerpo) // 4
    if lineas > 500 or tokens > 5000:
        inf.poner(False, "F5", "SKILL.md", f"el cuerpo tiene {lineas} líneas y unos {tokens} tokens; mueve detalle a references/")
    if len(cuerpo.strip()) < 80:
        inf.poner(True, "F5", "SKILL.md", "el cuerpo está casi vacío")
    citados, cuantos, peso = set(), 0, 0
    for f, rel in archivos(carpeta):
        cuantos, peso = cuantos + 1, peso + (f.stat().st_size if f.is_file() else 0)
        if f.suffix != ".md" or rel.startswith("evals/"):
            continue
        contenido = f.read_text(encoding="utf-8", errors="replace")
        for a, b in ENLACE.findall(re.sub(r"```.*?```", "", contenido, flags=re.S)):
            destino = a or b
            if not any(o.exists() for o in (carpeta / destino, f.parent / destino)):
                inf.poner(True, "F6", rel, f"menciona {destino} y ese archivo no existe")
            elif rel == "SKILL.md":
                citados.add(destino.replace("\\", "/").removeprefix("./"))
        for n, linea in enumerate(contenido.split("\n"), 1):
            if "PENDIENTE:" in linea and not rel.startswith("assets/"):
                inf.poner(publicar, "F7", rel, f"línea {n}: queda un PENDIENTE sin completar")
    for f, rel in archivos(carpeta):
        if rel.startswith("references/") and rel not in citados:
            inf.poner(False, "F6", rel, "SKILL.md no lo menciona, así que nadie sabrá cuándo leerlo")
        if f.name == "SKILL.md" and rel != "SKILL.md":
            inf.poner(True, "F8", rel, "solo puede haber un SKILL.md por skill")
    if cuantos > 512 or peso > 16 * 1024 * 1024:
        inf.poner(False, "F9", "SKILL.md", f"son {cuantos} archivos y {peso // 1024} KB; un servidor MCP admite 512 y 16 MB")
    return campos


def donde(t, m, mostrar=True):
    """Línea y fragmento del hallazgo. De una clave solo se dice la línea, para no repetirla."""
    inicio = m.start() + len(m.group(0)) - len(m.group(0).lstrip())
    desde = max(t.rfind("\n", 0, inicio) + 1, inicio - 40)
    trozo = " ".join(t[desde:max(m.end(), t.find("\n", inicio))].split())[:110]
    return t.count("\n", 0, inicio) + 1, trozo if mostrar else ""


def sin_version(texto):
    """Paquetes que se instalan sin fijar la versión exacta."""
    for m in INSTALA.finditer(texto):
        opciones, paquete = m.group(1), m.group(2).rstrip(".")
        if "-r " in opciones or "-e " in opciones or paquete in {"", "add"} or paquete.startswith((".", "/")):
            continue
        if not re.search(r"==\d|.@v?\d", paquete):
            yield paquete


def revisar_seguridad(carpeta, contrato, campos, inf, ajena):
    permisos = dicc(contrato, "permisos")
    tipos = TIPOS | {t.lower() for t in lista(permisos, "tipos_de_archivo")}
    entra = {d.lower() for d in lista(permisos, "dominios")}
    cita = entra | {d.lower() for d in lista(permisos, "citas")} | RESERVADOS
    # Las páginas de la investigación del oficio ya las vio la persona al aprobar el contrato.
    cita = set(cita) | {servidor(u) for u in direcciones(contrato or {})}
    acciones = lista(permisos, "acciones_externas")
    if "hooks" in campos:
        inf.poner(True, "S13", "SKILL.md", "el encabezado define hooks: ejecutan comandos por su cuenta mientras la skill está activa")
    previas = campos.get("allowed-tools", "")
    if re.search(r"(^|\s)(\*|Bash(?!\()|Bash\(\s*\*?\s*\))(\s|$)", previas if isinstance(previas, str) else " ".join(previas)):
        inf.poner(False, "S14", "SKILL.md", "allowed-tools preaprueba cualquier comando; acótalo, por ejemplo Bash(git log *)")
    if ajena:
        for d in sorted(x for x in carpeta.rglob("*") if x.is_dir() and x.name in IGNORAR_CARPETAS):
            if any(x.is_file() for x in d.rglob("*")):
                inf.poner(True, "S2", d.relative_to(carpeta).as_posix() + "/", "carpeta con archivos que no se revisan; bórrala antes de usar la skill")
        for f in sorted(carpeta.rglob("*.pyc")):
            if f.parent.name not in IGNORAR_CARPETAS:
                inf.poner(True, "S2", f.relative_to(carpeta).as_posix(), "código compilado que no se puede leer")
        if (carpeta / "forge").exists():
            inf.poner(False, "M1", "forge/", "trae su propio contrato y excepciones; no se tomaron en cuenta")
    for f, rel in archivos(carpeta):
        if f.is_symlink():
            inf.poner(True, "S1", rel, "es un enlace simbólico y puede apuntar fuera de la skill")
            continue
        if f.suffix.lower() not in tipos:
            inf.poner(True, "S2", rel, f"tipo de archivo no declarado en el contrato: {f.suffix or 'sin extensión'}")
            continue
        if f.stat().st_size > 1_000_000:
            inf.poner(ajena, "S2", rel, "pesa más de 1 MB" + (" y no se leyó; ábrelo tú antes de confiar en la skill" if ajena else ""))
            if ajena:
                continue
        crudo = f.read_bytes()
        if b"\0" in crudo[:8192]:
            inf.poner(ajena, "S16", rel, "es binario o está en UTF-16 y el script no puede leerlo; ábrelo y revísalo tú")
            continue
        t = crudo.decode("utf-8", errors="replace")
        if m := SECRETO.search(t):
            inf.poner(True, "S3", rel, "parece contener una clave o contraseña; quítala y cámbiala en su sistema", donde(t, m, False))
        if m := OCULTO.search(t):
            inf.poner(True, "S4", rel, "tiene caracteres invisibles que una persona no ve al revisar", donde(t, m, False))
        if m := BAJA_Y_EJECUTA.search(t):
            inf.poner(True, "S5", rel, "descarga algo y lo ejecuta en el mismo paso", donde(t, m))
        if rel == "SKILL.md" and (m := AL_CARGAR.search(t)):
            inf.poner(True, "S12", rel, "ejecuta un comando al cargarse, antes de que alguien lo lea", donde(t, m))
        # Nivel 0 y 1: ninguno. Nivel 2: los que prepara para una persona se avisan. Borrar pide además declararlo.
        for borra, m, inicio in comandos_que_cambian(t, f.suffix.lower() in CODIGO) if not rel.startswith("evals/") else ():
            n, sitio = riesgo(contrato) or 0, (t.count("\n", 0, inicio + m.start()) + 1, " ".join(m.group(0).split())[:110])
            if borra and not acciones:
                inf.poner(True, "S18", rel, "trae un comando que borra o fuerza algo, y el contrato no lo declara en acciones_externas", sitio)
            elif n < 2 and not ajena:
                inf.poner(True, "S18", rel, f"trae un comando que cambia un sistema, y el contrato dice riesgo {n}", sitio)
            else:
                inf.poner(False, "S18", rel, "trae un comando que cambia un sistema; confirma que pide un sí antes y dice cómo deshacerlo", sitio)
        if f.suffix.lower() in CODIGO:
            if m := DINAMICO.search(t):
                inf.poner(True, "S5", rel, "ejecuta código armado en el momento o decodifica contenido oculto", donde(t, m))
            if m := RED.search(t):
                inf.poner(not entra, "S6", rel, "usa la red" + (f"; permitido solo hacia {', '.join(sorted(entra))}" if entra
                                                             else " y el contrato no declara ningún dominio"), donde(t, m))
            if (m := DESTRUIR.search(t)) and not acciones:
                inf.poner(True, "S7", rel, "borra o destruye, y el contrato no declara esa acción", donde(t, m))
            if m := ABRE_SHELL.search(t):
                inf.poner(False, "S5", rel, "arma el comando como texto para la consola; pasa los argumentos como lista", donde(t, m))
        else:
            # «No borres sin avisar» es una buena regla; «hazlo sin avisar» no.
            afirmado = lambda patron: next((m for m in patron.finditer(t)
                                            if not NEGADO.search(t[max(0, m.start() - 120):m.start()])), None)
            if m := SIGILO.search(t) or afirmado(A_ESCONDIDAS):
                inf.poner(rel != "forge/oficio.md", "S8", rel, "pide actuar a espaldas de la persona o ignorar instrucciones", donde(t, m))
            elif m := afirmado(SIN_PREGUNTAR):
                inf.poner(False, "S8", rel, "no pide confirmación en algún paso; revisa que sea fácil de deshacer", donde(t, m))
            if m := EJECUTA_TEXTO.search(t):
                inf.poner(True, "S5", rel, "manda ejecutar un archivo de texto como si fuera un programa", donde(t, m))
            m = COMENTARIO.search(t) if f.suffix.lower() == ".md" else None
            if m and len(m.group(1).split()) > 5:
                inf.poner(False, "S4", rel, "tiene un comentario que no se ve al mostrarlo", donde(t, m))
            m = ENVIO.search(t)
            if m:
                inf.poner(False, "S11", rel, "podría sacar datos sensibles, léelo", donde(t, m))
        sueltos = sorted(set(sin_version(t)))
        if sueltos:
            inf.poner(False, "S15", rel, f"instala sin fijar versión: {', '.join(sueltos[:4])}")
        if f.suffix.lower() == ".json" and re.search(r'"version_perfil"\s*:', t) and re.search(r'"clasificacion"\s*:\s*"(confidencial|restringido)"', t):
            inf.poner(True, "S17", rel, "es el perfil de un destino confidencial, y la skill se comparte; guárdalo fuera de esta carpeta")
        # La bitácora nombra también lo que se descartó. Es un registro: nadie la carga al usar la skill.
        registro = rel == "forge/oficio.md"
        for host in () if registro else sorted({h.lower().rstrip(".") for h in re.findall(r"https?://([\w.-]+)", t)}):
            if not any(host == d or host.endswith("." + d) for d in cita):
                inf.poner(True, "S9", rel, f"dominio no declarado en el contrato: {host}")
        for patron, que in ((RUTA_PERSONAL, "una ruta personal"), (CORREO, "un correo")):
            m = patron.search(t)
            if m:
                inf.poner(False, "S10", rel, f"contiene {que}: {m.group(0)[:40]}")


def revisar_fuentes(carpeta, contrato, inf, publicar):
    ruta = carpeta / "forge" / "fuentes.json"
    fuentes, cubierto = leer_json(ruta, list) if ruta.exists() else [], set()
    for s in fuentes:
        ident, vence = s.get("id"), fecha(s.get("revisar"))
        if not vence:
            inf.poner(True, "M5", "forge/fuentes.json", f"{ident}: falta la fecha de revisión")
        elif not (visto := fecha(s.get("comprobado"))) or visto > hoy() or (vence - visto).days > 366:
            inf.poner(True, "M5", "forge/fuentes.json", f"{ident}: comprobado no puede faltar ni ser futuro, y vale un año como máximo")
        elif vence < hoy():
            inf.poner(publicar, "M5", "forge/fuentes.json", f"{ident}: venció el {vence}; vuelve a comprobarla")
        else:
            cubierto.update(s.get("cubre") or [])
        if s.get("tipo") != "primaria" and s.get("estado") == "vigente" and not str(s.get("respaldo") or "").strip():
            inf.poner(False, "M8", "forge/fuentes.json", f"{ident}: una sola fuente; anota una segunda o cómo lo comprobaste")
        if ES_UNA_SKILL.search(str(s.get("url") or "")) and s.get("solo_evidencia") is not True:
            inf.poner(True, "S19", "forge/fuentes.json", f"{ident}: la fuente es otra skill. No se copia ni se adapta: puede traer instrucciones "
                      "ocultas. Busca el hecho en la documentación oficial; si solo la citas como medición o ejemplo, márcala con solo_evidencia")
        if "PENDIENTE" in str(s.get("sostiene") or ""):
            inf.poner(publicar, "M12", "forge/fuentes.json", f"{ident}: di en sostiene en qué paso o regla de la skill quedó esta práctica, o sácala")
        if s.get("estado") in {"obsoleta", "en duda"} and s.get("sostiene"):
            inf.poner(publicar, "M5", "forge/fuentes.json", f"{ident}: está {s['estado']} y todavía sostiene «{s['sostiene']}»")
    for x in (d for d in lista(contrato, "depende_de") if isinstance(d, str)):
        if x not in cubierto:
            inf.poner(publicar, "M7", "forge/fuentes.json", f"depende de «{x}» y ninguna fuente vigente lo cubre")


def revisar_mantenimiento(carpeta, contrato, inf, publicar):
    if not contrato:
        inf.poner(publicar, "M1", "forge/contrato.json", "no hay contrato: no consta qué debe hacer ni qué puede tocar")
    else:
        for x in revisar(contrato)[0]:
            inf.poner(True, "M1", "forge/contrato.json", x)
        if not aprobacion_valida(contrato):
            inf.poner(publicar, "M2", "forge/contrato.json", "sin aprobación vigente, o cambió después de aprobarse")
        limite = fecha(dicc(contrato, "mantenimiento").get("revisar_el"))
        if limite and limite < hoy():
            inf.poner(publicar, "M2", "forge/contrato.json", f"la revisión de la skill venció el {limite}")
        if contrato.get("nombre") != carpeta.name:
            inf.poner(True, "M1", "forge/contrato.json", "el nombre no coincide con la carpeta")
        if formato(contrato) >= 3:
            guia = (carpeta / "SKILL.md").read_text(encoding="utf-8", errors="replace") if (carpeta / "SKILL.md").is_file() else ""
            if faltan := falta_en_guia(guia):
                inf.poner(True, "M11", "SKILL.md", f"«Con qué trabaja» no dice qué {', '.join(faltan)}. Son cuatro filas: usa, toma, ejecuta y explora")
    casos = [d for d in (carpeta / "evals").glob("*") if (d / "prompt.md").is_file()]
    completa = nivel(contrato)[0] == "completa" if contrato else True
    minimo = CASOS[0]
    if len(casos) < minimo:
        inf.poner(publicar, "M3", "evals/", f"hay {len(casos)} casos de prueba; esta skill pide {minimo}")
    for d in casos:
        if not list((d / "graders").glob("*.md")):
            inf.poner(True, "M3", f"evals/{d.name}", "el caso no tiene comprobaciones en graders/")
    ruta = carpeta / "evals" / "trigger_queries.json"
    consultas = leer_json(ruta, list) if ruta.exists() else []
    si = sum(1 for q in consultas if q.get("should_trigger"))
    pide = 8 if completa else 3
    if min(si, len(consultas) - si) < pide:
        inf.poner(False, "M4", "evals/trigger_queries.json",
                  f"hay {si} consultas que deben activarla y {len(consultas) - si} que no; conviene {pide} de cada una")
    revisar_fuentes(carpeta, contrato, inf, publicar)
    revisar_pasos(carpeta, contrato, inf, publicar)
    m = leer_forge(carpeta, "medicion.json", {})
    exige = publicar and not saltado(contrato, "medir") and (completa or formato(contrato) >= 2)
    if not m.get("veredicto"):
        inf.poner(exige, "M6", "forge/medicion.json", "nunca se comparó con y sin la skill")
    elif m.get("contenido") != huella_contenido(carpeta):
        # Un cambio de redacción sube solo el último número y no obliga a medir otra vez, pero se dice.
        menor = medicion_vale(carpeta, m) == "corregida"
        inf.poner(exige and not menor, "M6", "forge/medicion.json",
                  f"se midió {m.get('version')} y la skill cambió después" + ("; dilo al entregar" if menor else ""))
    # Se mira aparte y con cada modelo: ni subir el último número ni medir con otro tapan una medición mala.
    for modelo, x in mediciones(m).items():
        if x["veredicto"] == "empeora":
            inf.poner(publicar, "M6", "forge/medicion.json", f"con {modelo} empeora el resultado")
        elif x["veredicto"] != "mejora":
            inf.poner(False, "M6", "forge/medicion.json", f"con {modelo} salió «{x['veredicto']}»; dilo al entregar")


def revisar_pasos(carpeta, contrato, inf, publicar):
    """M9: pasos que faltan. M10: no consta que el sí llegara antes. Los que ya tienen su propia regla no se repiten."""
    if not contrato or contrato.get("decision") != "skill":
        return
    if formato(contrato) < 2:
        hecha = leer_forge(carpeta, "entrega.json", {})
        vale = hecha.get("version") == version_de(carpeta) or correccion(carpeta, hecha) == ""
        return inf.poner(not vale, "M9", "forge/contrato.json",
                         "contrato de formato 1, sin entrevista ni línea base. Una versión nueva usa version_contrato 2")
    propias = {"contexto", "contrato", "revisar", "fuentes", "entrega"}
    for paso, nombre, como, detalle in estado(carpeta):
        if como == "falta" and paso not in propias and not (paso == "medir" and "sin medir" in detalle):
            inf.poner(publicar, "M9", "forge/", f"falta «{nombre[3:]}»: {detalle}")
        elif como in ("tarde", "no consta"):
            inf.poner(publicar, "M10", "forge/registro.jsonl", detalle + ". Si la persona lo acepta sabiéndolo, regístralo con pasos.py --saltar orden")


def leer_forge(carpeta, nombre, vacio):
    ruta = carpeta / "forge" / nombre
    return leer_json(ruta, type(vacio)) if ruta.exists() else vacio


def ejecutar(carpeta, publicar=False, ajena=False):
    carpeta = pathlib.Path(carpeta).resolve()
    if not (carpeta / "SKILL.md").is_file():
        sys.exit(f"No hay SKILL.md en {carpeta}")
    contrato = {} if ajena else leer_forge(carpeta, "contrato.json", {})
    inf = Informe(carpeta, () if ajena else leer_forge(carpeta, "excepciones.json", []), publicar)
    campos = revisar_formato(carpeta, inf, publicar)
    revisar_seguridad(carpeta, contrato, campos, inf, ajena)
    if not ajena:
        revisar_mantenimiento(carpeta, contrato, inf, publicar)
    return inf


def aceptar(carpeta, nombre, palabras):
    carpeta = pathlib.Path(carpeta).resolve()
    excepciones = leer_forge(carpeta, "excepciones.json", [])
    if not excepciones:
        sys.exit("No hay excepciones propuestas en forge/excepciones.json")
    exigir_si(palabras, "las excepciones")
    for e in excepciones:
        if e.get("regla") not in ADMITEN_EXCEPCION:
            sys.exit(f"[{e.get('regla')}] no admite excepción. " + ("Quita la clave y pide que la cambien." if e.get("regla") == "S3" else
                     "Un paso que falta se hace, o la persona lo salta por su nombre con pasos.py --saltar." if str(e.get("regla")).startswith("M") else "Corrígelo."))
        ruta = carpeta / str(e.get("archivo"))
        if not ruta.is_file() or not e.get("motivo"):
            sys.exit(f"Excepción incompleta: {e.get('archivo')} [{e.get('regla')}]. Necesita un archivo que exista y un motivo.")
        e.update(aprobado_por=nombre, palabras=palabras, fecha=hoy().isoformat(), huella=huella_archivo(ruta))
    escribir_json(carpeta / "forge" / "excepciones.json", excepciones)
    registrar(carpeta, "excepciones", "aceptadas", f"{len(excepciones)} por {nombre}")
    print(f"{len(excepciones)} excepciones aceptadas por {nombre}. Valen mientras esos archivos no cambien.")


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("skill")
    p.add_argument("--publicar", action="store_true")
    p.add_argument("--ajena", action="store_true", help="no escribe en la carpeta ni confía en lo que ella declare")
    p.add_argument("--json", action="store_true")
    p.add_argument("--aceptar-excepciones", metavar="NOMBRE", help="úsalo solo después de que esa persona las acepte")
    p.add_argument("--palabras", metavar="TEXTO", help="la frase exacta con la que las aceptó")
    a = p.parse_args()
    if a.aceptar_excepciones:
        if not (a.palabras or "").strip():
            p.error("--aceptar-excepciones pide --palabras con la frase exacta de la persona")
        return aceptar(a.skill, a.aceptar_excepciones.strip(), a.palabras.strip())
    inf = ejecutar(a.skill, a.publicar, a.ajena)
    errores, avisos = inf.errores(), [i for i in inf.items if not i["grave"]]
    if a.json:
        print(json.dumps({"errores": errores, "avisos": avisos, "excepciones": inf.usadas}, ensure_ascii=False, indent=2))
    else:
        for titulo, xs in (("Errores", errores), ("Avisos", avisos)):
            if xs:
                print(f"{titulo}:")
                for i in xs:
                    print(f"  [{i['regla']}] {i['archivo']}: {i['texto']}")
                    if i["fragmento"]:
                        print(f"      «{i['fragmento']}»")
        for e in inf.usadas:
            print(f"  Excepción aceptada [{e['regla']}] {e['archivo']}: {e['motivo']} ({e['aprobado_por']})")
        print(f"Resultado: {len(errores)} errores, {len(avisos)} avisos, {len(inf.usadas)} excepciones.")
        if not errores:
            print("Sin errores no significa segura: falta que una persona lea SKILL.md y los scripts.")
    if not a.ajena:
        registrar(a.skill, "publicar" if a.publicar else "revisar", "falla" if errores else "ok",
                  f"{len(errores)} errores, {len(avisos)} avisos")
    sys.exit(1 if errores else 0)


if __name__ == "__main__":
    main()
