"""Funciones compartidas por los scripts de skill-forge. Solo usa la biblioteca estándar."""
import datetime as dt
import hashlib
import json
import pathlib
import re
import sys

for _flujo in (sys.stdout, sys.stderr):
    if hasattr(_flujo, "reconfigure"):
        _flujo.reconfigure(encoding="utf-8", errors="replace")

NOMBRE = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
IGNORAR_CARPETAS = {"__pycache__", "node_modules", ".git", "results"}
IGNORAR_ARCHIVOS = {".DS_Store", "Thumbs.db"}
# No entran en la huella: cambian después de entregar sin que cambie la skill.
FUERA_DE_HUELLA = {"forge/registro.jsonl", "forge/entrega.json", "forge/medicion.json", "forge/lectura.json"}


def ahora():
    return dt.datetime.now().astimezone().isoformat(timespec="seconds")


def hoy():
    return dt.date.today()


def fecha(texto):
    """Devuelve la fecha AAAA-MM-DD, o None si no es válida."""
    try:
        return dt.date.fromisoformat(str(texto))
    except ValueError:
        return None


def leer_texto(ruta):
    """El texto de un archivo de datos, también si PowerShell lo guardó en UTF-16."""
    try:
        crudo = pathlib.Path(ruta).read_bytes()
        return crudo.decode("utf-16" if crudo[:2] in (b"\xff\xfe", b"\xfe\xff") else "utf-8-sig")
    except FileNotFoundError:
        sys.exit(f"No existe el archivo: {ruta}")
    except (IsADirectoryError, PermissionError):
        sys.exit(f"No se puede leer {ruta}: es una carpeta o no hay permiso")
    except UnicodeDecodeError:
        sys.exit(f"{ruta} no está en UTF-8. En PowerShell, guárdalo con -Encoding UTF8")


def leer_json(ruta, tipo=None):
    """Lee un JSON. Con tipo, exige que sea un objeto (dict) o una lista de objetos (list)."""
    try:
        datos = json.loads(leer_texto(ruta))
    except json.JSONDecodeError as e:
        sys.exit(f"{ruta} no es JSON válido. Línea {e.lineno}, columna {e.colno}: {e.msg}")
    if tipo and not isinstance(datos, tipo):
        sys.exit(f"{ruta}: debe ser {'un objeto, entre llaves' if tipo is dict else 'una lista, entre corchetes'}")
    if tipo is list and not all(isinstance(x, dict) for x in datos):
        sys.exit(f"{ruta}: cada elemento de la lista va entre llaves")
    return datos


def leer_lineas(ruta):
    """Un JSONL: un objeto por línea. Devuelve (número de línea, objeto)."""
    salida = []
    for n, linea in enumerate(leer_texto(ruta).splitlines(), 1):
        if linea.strip():
            try:
                salida.append((n, json.loads(linea)))
            except json.JSONDecodeError as e:
                sys.exit(f"{ruta}, línea {n}: no es JSON válido ({e.msg})")
            if not isinstance(salida[-1][1], dict):
                sys.exit(f"{ruta}, línea {n}: cada línea va entre llaves")
    if not salida:
        sys.exit(f"{ruta} está vacío")
    return salida


def serie(version):
    """Los dos primeros números. Entre 0.1.0 y 0.1.1 es la misma serie."""
    return tuple((str(version or "").split(".") + ["", ""])[:2])


def escribir_json(ruta, datos):
    ruta = pathlib.Path(ruta)
    ruta.parent.mkdir(parents=True, exist_ok=True)
    ruta.write_text(json.dumps(datos, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")


def huella_contrato(contrato):
    """Huella del contrato sin la aprobación: si cambia una coma del acuerdo, la aprobación deja de valer."""
    limpio = {k: v for k, v in contrato.items() if k not in ("aprobacion", "omitidos")}
    texto = json.dumps(limpio, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(texto.encode("utf-8")).hexdigest()


def archivos(carpeta):
    carpeta = pathlib.Path(carpeta)
    for f in sorted(carpeta.rglob("*")):
        rel = f.relative_to(carpeta)
        if any(p in IGNORAR_CARPETAS for p in rel.parts[:-1]) or f.name in IGNORAR_ARCHIVOS or f.suffix == ".pyc":
            continue
        if f.is_symlink() or f.is_file():
            yield f, rel.as_posix()


def huellas(carpeta):
    """Huella por archivo. Iguala los saltos de línea para que Git en Windows no parezca un cambio."""
    salida = {}
    for f, rel in archivos(carpeta):
        if rel in FUERA_DE_HUELLA or f.is_symlink():
            continue
        salida[rel] = hashlib.sha256(f.read_bytes().replace(b"\r\n", b"\n")).hexdigest()
    return salida


def huella_contenido(carpeta):
    """Huella de lo que el agente usa: sin forge, casos ni pruebas. La medición vale mientras esto no cambie."""
    usa = {k: v for k, v in huellas(carpeta).items() if not k.startswith(("forge/", "evals/", "tests/"))}
    return hashlib.sha256(json.dumps(usa, sort_keys=True).encode("utf-8")).hexdigest()


def _valor(texto):
    texto = texto.strip()
    if len(texto) >= 2 and texto[0] == texto[-1] and texto[0] in "\"'":
        return texto[1:-1], None
    if re.search(r":(\s|$)", texto) or " #" in texto:
        return texto, "contiene ': ' o ' #' sin comillas, y eso rompe el YAML"
    if texto and texto[0] in "[{&*!|>%@`":
        return texto, f"empieza con '{texto[0]}' sin comillas"
    return texto, None


def leer_encabezado(texto):
    """Lee el encabezado de SKILL.md. Devuelve (campos, cuerpo, errores).

    Cubre valores en una línea, bloques > y |, listas, y pares anidados. Guarda como texto lo más profundo."""
    texto = texto.replace("\r\n", "\n").lstrip("\ufeff")
    m = re.match(r"^---\n(.*?)\n---[ \t]*(?:\n|$)", texto, re.S)
    if not m:
        return {}, texto, ["SKILL.md no empieza con un encabezado entre líneas ---"]
    campos, errores, lineas, i = {}, [], m.group(1).split("\n"), 0
    while i < len(lineas):
        linea = lineas[i]
        i += 1
        if not linea.strip() or linea.lstrip().startswith("#"):
            continue
        par = re.match(r"^([A-Za-z_][\w-]*):(.*)$", linea)
        if not par:
            errores.append(f"línea de encabezado que no se entiende: {linea.strip()[:60]}")
            continue
        clave, resto = par.group(1), par.group(2).strip()
        bloque = []
        while i < len(lineas) and (not lineas[i].strip() or lineas[i][0] in " \t"):
            bloque.append(lineas[i])
            i += 1
        if resto[:1] in (">", "|"):
            campos[clave] = (" " if resto[0] == ">" else "\n").join(b.strip() for b in bloque).strip()
        elif resto.startswith("[") and resto.endswith("]"):
            campos[clave] = [x.strip().strip("\"'") for x in resto[1:-1].split(",") if x.strip()]
        elif resto:
            campos[clave], problema = _valor(" ".join([resto] + [b.strip() for b in bloque if b.strip()]))
            if problema:
                errores.append(f"el campo {clave} {problema}")
        elif any(b.lstrip().startswith("- ") for b in bloque[:1]):
            campos[clave] = [b.strip()[2:].strip().strip("\"'") for b in bloque if b.lstrip().startswith("- ")]
        else:
            anidado = {}
            for b in bloque:
                sub = re.match(r"^\s+([\w.-]+):\s*(.*)$", b)
                if sub:
                    anidado[sub.group(1)], problema = _valor(sub.group(2))
                    if problema:
                        errores.append(f"el campo {clave}.{sub.group(1)} {problema}")
            campos[clave] = anidado
    return campos, texto[m.end():], errores


def version_de(carpeta):
    ruta = pathlib.Path(carpeta) / "SKILL.md"
    if not ruta.is_file():
        sys.exit(f"No hay SKILL.md en {carpeta}")
    campos, _, _ = leer_encabezado(ruta.read_text(encoding="utf-8", errors="replace"))
    meta = campos.get("metadata")
    return meta.get("version") if isinstance(meta, dict) else None


def registrar(skill, etapa, resultado, resumen):
    """Agrega una línea al registro de la skill. Solo guarda conteos y estados, nunca contenido del usuario."""
    ruta = pathlib.Path(skill) / "forge" / "registro.jsonl"
    if not ruta.parent.is_dir():
        return  # ya está en su destino: revisar no debe dejar archivos ahí
    linea = {"fecha": ahora(), "version": version_de(skill),
             "etapa": etapa, "resultado": resultado, "resumen": resumen}
    try:
        ruta.parent.mkdir(parents=True, exist_ok=True)
        with ruta.open("a", encoding="utf-8", newline="\n") as f:
            f.write(json.dumps(linea, ensure_ascii=False) + "\n")
    except OSError:
        print("Aviso: no se pudo escribir el registro; la carpeta es de solo lectura.", file=sys.stderr)
