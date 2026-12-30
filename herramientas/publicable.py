"""Falla si lo que se va a publicar trae nombres, empresa, correos, rutas propias o le falta licencia.
Uso: python publicable.py <carpeta de la skill> [palabra privada ...]"""
import re
import sys
from pathlib import Path

FORMAS = {
    "correo": r"\b[\w.+-]+@(?!example\.)[\w-]+\.[a-z]{2,}\b",
    "ruta de una computadora": r"(?i)\b[a-z]:\\\\?(users|github_repositories)\b|/(home|Users)/(?!runner)[a-z]+/",
    "clave": r"\bsk-[A-Za-z0-9_-]{20,}|\bgh[pousr]_[A-Za-z0-9]{30,}|\bAIza[\w-]{35}|\bAKIA[0-9A-Z]{16}",
}


def revisar(carpeta, privadas):
    raiz, fallas = Path(carpeta), []
    formas = dict(FORMAS, **({"nombre privado": r"(?i)\b(" + "|".join(map(re.escape, privadas)) + r")\b"} if privadas else {}))
    for archivo in sorted(p for p in raiz.rglob("*") if p.is_file() and p.suffix in {".md", ".json", ".py", ".yaml", ".yml", ".html", ".js", ".txt"}):
        for n, linea in enumerate(archivo.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
            fallas += [(que, f"{archivo.relative_to(raiz).as_posix()}:{n}") for que, forma in formas.items() if re.search(forma, linea)]
    if not any((raiz / x).is_file() for x in ("LICENSE", "LICENSE.md", "LICENSE.txt")):
        fallas.append(("falta la licencia", "sin ella nadie más puede usarla legalmente"))
    return fallas


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    f = revisar(sys.argv[1], sys.argv[2:])
    for que in sorted({q for q, _ in f}):
        donde = [d for q, d in f if q == que]
        print(f"{que}: {len(donde)}. {', '.join(donde[:4])}")
    print("NO se puede publicar" if f else "Se puede publicar")
    sys.exit(bool(f))
