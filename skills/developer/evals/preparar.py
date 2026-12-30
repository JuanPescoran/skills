"""Crea el repositorio inventado que usan los casos de prueba.

Uso: python evals/preparar.py <carpeta nueva>
Deja ahí repo/, con git y un primer commit. No escribe en ningún otro lugar.
"""
import json
import pathlib
import subprocess
import sys


def main(destino):
    repo = pathlib.Path(destino) / "repo"
    if repo.exists():
        sys.exit(f"{repo} ya existe; usa una carpeta nueva")
    archivos = json.loads(pathlib.Path(__file__).with_name("repositorio.json").read_text(encoding="utf-8"))
    for ruta, texto in archivos.items():
        archivo = repo / ruta
        archivo.parent.mkdir(parents=True, exist_ok=True)
        archivo.write_text(texto, encoding="utf-8", newline="\n")
    for orden in (["init", "-q", "-b", "main"], ["add", "-A"],
                  ["-c", "user.name=Equipo", "-c", "user.email=equipo@example.com", "commit", "-qm", "inicio"]):
        subprocess.run(["git", "-C", str(repo), *orden], check=True)
    print(f"Listo: {repo}")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    main(sys.argv[1])
