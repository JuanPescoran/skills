"""Escribe el registro sin perder nada: un proceso a la vez, y todo o nada.

Está aparte para que se lea rápido: es lo único de la skill que borra algo, y solo son dos archivos que crea aquí mismo,
la señal de que el registro está en uso y el temporal con que lo escribe."""
import contextlib
import json
import os
import tempfile
import time
from pathlib import Path


class Falta(Exception):
    """Lo que hay que corregir, en palabras de quien lo va a corregir."""


@contextlib.contextmanager
def turno(ruta):
    """Un proceso a la vez: dos escrituras juntas perdían casos."""
    senal, limite = Path(str(Path(ruta).resolve()) + ".en-uso"), time.monotonic() + 10
    while True:
        try:
            os.close(os.open(senal, os.O_CREAT | os.O_EXCL | os.O_WRONLY))
            break
        except FileExistsError:
            with contextlib.suppress(FileNotFoundError):
                if time.time() - senal.lstat().st_mtime > 60:
                    senal.unlink()
                    continue
            if time.monotonic() > limite:
                raise Falta(f"Otro proceso está usando {ruta}. Repite el comando")
            time.sleep(0.05)
        except FileNotFoundError:
            break  # la carpeta no existe: lo dirá la lectura
    try:
        yield
    finally:
        with contextlib.suppress(FileNotFoundError):
            senal.unlink()


def cerrar(ruta, r):
    ruta = Path(ruta).resolve()
    texto = json.dumps(r, ensure_ascii=False, indent=1, allow_nan=False) + "\n"
    datos = texto.encode("utf-8")
    fd, tmp = tempfile.mkstemp(dir=ruta.parent, prefix=".registro-")
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(datos)
        os.chmod(tmp, ruta.stat().st_mode & 0o777 if ruta.exists() else 0o644)
        os.replace(tmp, ruta)
    except BaseException:
        with contextlib.suppress(FileNotFoundError):
            os.unlink(tmp)
        raise
