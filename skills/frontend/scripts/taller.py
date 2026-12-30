#!/usr/bin/env python3
"""El taller de Blender: calcula la luz antes, y la página solo la mezcla y la mueve.

  python taller.py instala                                   una vez; unos 1,2 GB en la carpeta del taller
  python taller.py prueba  escena.py --salida prueba         segundos: mira prueba.png y corrige
  python taller.py calcula escena.py --salida fotos          minutos: una imagen por luz, limpia y liviana
  python taller.py calcula pelota.py --objeto --cuadros 1 --salida fotos    un objeto suelto, con su relieve
  python taller.py mete    index.html fotos                  deja las fotos en fotos.js, junto a la página; con --junta, adentro

La escena se escribe con las piezas de materia.py. Los ejemplos están en assets/escenas/. Detalles, en references/taller.md
"""
import argparse
import base64
import json
import os
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile
import time

AQUI = pathlib.Path(__file__).resolve().parent
PAQUETES = ("bpy==5.3.1", "pyoidn==2.5.1.0", "OpenEXR==3.5.5", "numpy==2.6.0", "pillow==13.0.0")
CASA = pathlib.Path(os.environ.get("TALLER_BLENDER") or pathlib.Path.home() / ".taller-blender")


class Fallo(Exception):
    """Un problema que la persona puede arreglar; se muestra sin rastro."""


def interprete():
    return CASA / ("Scripts/python.exe" if os.name == "nt" else "bin/python")


def instala():
    if interprete().exists() and subprocess.run([interprete(), "-c", "import bpy, pyoidn, OpenEXR"], capture_output=True).returncode == 0:
        return f"ya está en {CASA}"
    py = sys.executable if sys.version_info[:2] == (3, 13) else shutil.which("python3.13") or shutil.which("py")
    if not py:
        raise Fallo("este Blender pide Python 3.13 exacto. Instálalo, o corre esto en el espacio de trabajo de Claude")
    print(f"Instalo Blender en {CASA}; tarda uno o dos minutos", flush=True)
    subprocess.run([py, *(["-3.13"] if pathlib.Path(py).stem == "py" else []), "-m", "venv", str(CASA)], check=True)
    r = subprocess.run([interprete(), "-m", "pip", "install", "-q", *PAQUETES], capture_output=True, text=True)
    if r.returncode:
        raise Fallo("no se pudo instalar: " + r.stderr.strip().splitlines()[-1])
    return f"listo en {CASA}"


def blender(archivo, modo, carpeta, escala, muestras, cuadros):
    if not interprete().exists():
        raise Fallo("falta el taller: corre primero  python taller.py instala")
    r = subprocess.run([interprete(), "-B", AQUI / "materia.py", archivo, modo, carpeta, str(escala), str(muestras), str(cuadros)], capture_output=True, text=True)
    if r.returncode:
        lineas = (r.stderr or r.stdout).strip().splitlines()
        raise Fallo("Blender se detuvo:\n  " + "\n  ".join(lineas[-6:]))


def revela(*args):
    """La parte que necesita numpy corre con el Python del taller."""
    r = subprocess.run([interprete(), "-B", AQUI / "revela.py", *map(str, args)], capture_output=True, text=True)
    if r.returncode:
        raise Fallo("no pude revelar: " + "\n".join((r.stderr or r.stdout).strip().splitlines()[-4:]))
    return r.stdout.strip()


def calcula(a, rapido):
    archivo, salida = pathlib.Path(a.archivo).resolve(), pathlib.Path(a.salida).resolve()
    if not archivo.is_file():
        raise Fallo(f"no encuentro {archivo}")
    salida.mkdir(parents=True, exist_ok=True); antes = time.time(); modo = "objeto" if a.objeto else "escena"
    escala, muestras = (.32, 24) if rapido else (a.escala, a.muestras or (32 if a.objeto else 96))
    with tempfile.TemporaryDirectory() as t:
        blender(archivo, modo, t, escala, muestras, min(a.cuadros, 4) if rapido else a.cuadros)
        dicho = revela(modo, t, salida, "prueba" if rapido else "final", archivo.stem)
    return f"{dicho}\n{round(time.time() - antes)} segundos"


def mete(pagina, carpeta, junta=False):
    """Deja las fotos en fotos.js, al lado de la página: abre con doble clic y el código sigue siendo corto de leer. Con --junta van adentro del HTML, para mandar un solo archivo."""
    p, c = pathlib.Path(pagina), pathlib.Path(carpeta)
    fichas = [] if c.is_file() else sorted(c.glob("*.ficha.json"))
    if not fichas and not c.is_file():
        raise Fallo(f"en {c} no hay fotos calculadas; corre primero  taller.py calcula")
    todo = json.loads(c.read_text(encoding="utf-8")) if c.is_file() else {}  # el ejemplo de un motor ya viene junto en un .fotos.json
    for f in fichas:
        d = json.loads(f.read_text(encoding="utf-8"))
        d["fotos"] = {k: f"data:image/{pathlib.Path(v).suffix[1:]};base64," + base64.b64encode((c / v).read_bytes()).decode() for k, v in d["fotos"].items()}
        todo[f.name.removesuffix(".ficha.json")] = d
    t = p.read_text(encoding="utf-8"); a, b = "/*FOTOS*/", "/*FIN FOTOS*/"
    if a not in t or b not in t:
        raise Fallo(f"{p.name} no tiene la marca {a} … {b}")
    i, j = t.index(a) + len(a), t.index(b)
    dato = json.dumps(todo, ensure_ascii=False)
    if junta:
        p.write_text(re.sub(r'<script src="[\w.-]*fotos\.js"></script>\n?', "", t[:i]) + dato + t[j:], encoding="utf-8")
        return f"{p.name}: {', '.join(todo)}, en un solo archivo de {round(p.stat().st_size / 1024)} KB"
    t = t[:i] + "window.FOTOS || {}" + t[j:]
    t, n = re.subn(r'<script src="[\w.-]*fotos\.js"></script>', '<script src="fotos.js"></script>', t, count=1)
    if not n:
        k = t.rindex("<script>", 0, t.index(a)); t = t[:k] + '<script src="fotos.js"></script>\n' + t[k:]
    p.write_text(t, encoding="utf-8"); f = p.parent / "fotos.js"; f.write_text("window.FOTOS=" + dato + ";\n", encoding="utf-8")
    return f"{p.name}: {', '.join(todo)}. Las fotos quedaron en fotos.js, {round(f.stat().st_size / 1024)} KB: va siempre junto a la página"


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    s = p.add_subparsers(dest="orden", required=True)
    s.add_parser("instala")
    for n in ("prueba", "calcula"):
        q = s.add_parser(n); q.add_argument("archivo"); q.add_argument("--salida", required=True); q.add_argument("--objeto", action="store_true", help="un objeto suelto: el archivo define cuadro(t, k, n)")
        q.add_argument("--cuadros", type=int, default=1, help="momentos del movimiento del objeto"); q.add_argument("--escala", type=float, default=1.); q.add_argument("--muestras", type=int, help="más muestras, menos grano y más tiempo")
    q = s.add_parser("mete"); q.add_argument("pagina"); q.add_argument("carpeta", help="la carpeta que dejó calcula, o un .fotos.json de ejemplo"); q.add_argument("--junta", action="store_true", help="las fotos adentro del HTML, para mandar un solo archivo")
    a = p.parse_args()
    try:
        print(instala() if a.orden == "instala" else mete(a.pagina, a.carpeta, a.junta) if a.orden == "mete" else calcula(a, a.orden == "prueba"))
    except (Fallo, subprocess.CalledProcessError, OSError) as e:
        print(f"Error: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
