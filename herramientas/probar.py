"""Corre las pruebas de todas las skills y revisa que ninguna traiga datos que no se publican.
Uso: python herramientas/probar.py [skill ...]"""
import re
import shutil
import subprocess
import sys
from importlib.util import find_spec
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent


def probar(skill):
    if skill.name == "frontend" and not (find_spec("playwright") and find_spec("PIL") and shutil.which("google-chrome")):
        return "saltada: necesita playwright, pillow y Chrome", True
    if skill.name == "exponer" and not find_spec("pptx"):
        return "saltada: necesita python-pptx", True
    total, bien = 0, True
    for patron in ("test_*.py", "prueba_*.py"):
        if not list((skill / "tests").glob(patron)):
            continue
        s = subprocess.run([sys.executable, "-m", "unittest", "discover", "-s", "tests", "-p", patron], cwd=skill, capture_output=True, text=True, encoding="utf-8", errors="replace")
        hechas = re.search(r"Ran (\d+) test", s.stderr)
        total += int(hechas[1]) if hechas else 0
        if s.returncode:
            bien = False
            print(s.stderr[-3000:])
    return f"{total} pruebas", bien and total > 0


def main(pedidas):
    todo = True
    for skill in sorted(p for p in (RAIZ / "skills").iterdir() if p.is_dir() and (not pedidas or p.name in pedidas)):
        limpia = subprocess.run([sys.executable, str(RAIZ / "herramientas" / "publicable.py"), str(skill)], capture_output=True, text=True, encoding="utf-8", errors="replace")
        detalle, bien = probar(skill)
        todo &= bien and not limpia.returncode
        print(f"{'bien ' if bien else 'FALLA'} {skill.name}: {detalle}; {limpia.stdout.strip().splitlines()[-1]}", flush=True)
    return 0 if todo else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
