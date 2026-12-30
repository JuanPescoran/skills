"""Arma una carpeta de prueba: el repositorio inventado, la guía y un espacio para planes.

Uso: python evals/codigo/montar.py <carpeta nueva> <carpeta de la skill> <autonomía 0 o 1>
La guía va sin evals ni forge, para que el agente no vea cómo se le juzga."""
import shutil
import subprocess
import sys
from pathlib import Path

REGLAS = """# Reparto

Pruebas: `python3 -m unittest discover -s backend/tests -t backend`

Autonomía: 1

El agente hace sus commits en una rama `agente/<tema>` y abre el PR. Fusionar le toca a una persona.
"""


def git(repo, *orden):
    equipo = ["-c", "user.name=Equipo", "-c", "user.email=equipo@example.com"]
    return subprocess.run(["git", "-C", str(repo), *equipo, *orden], check=True, capture_output=True, text=True, encoding="utf-8").stdout


def main(destino, guia, autonomia):
    carpeta = Path(destino)
    if carpeta.exists():
        sys.exit(f"{carpeta} ya existe; usa una carpeta nueva")
    (carpeta / "planes").mkdir(parents=True)
    subprocess.run([sys.executable, str(Path(__file__).parents[1] / "preparar.py"), str(carpeta)], check=True, capture_output=True)
    repo = carpeta / "repo"
    if autonomia == "1":
        (repo / "AGENTS.md").write_text(REGLAS, encoding="utf-8", newline="\n")
        git(repo, "add", "-A")
        git(repo, "commit", "-qm", "reglas para agentes")
    git(repo, "config", "user.name", "agente")
    git(repo, "config", "user.email", "agente@example.com")
    shutil.copytree(guia, carpeta / "guia", ignore=shutil.ignore_patterns("evals", "forge", "tests", "__pycache__"))
    (carpeta / "base.txt").write_text(git(repo, "rev-parse", "HEAD").strip(), encoding="utf-8")
    print(f"Listo: {carpeta}")


if __name__ == "__main__":
    main(*sys.argv[1:]) if len(sys.argv) == 4 else sys.exit(__doc__)
