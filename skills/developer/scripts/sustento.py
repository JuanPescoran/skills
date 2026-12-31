"""Comprueba que cada fila del sustento diga la verdad: el archivo existe, el enlace abre y la página dice eso.

Uso:
  python sustento.py docs/SUSTENTO.md --repo .
  python sustento.py docs/SUSTENTO.md --repo . --sin-red    solo mira archivos y que cada enlace tenga su frase

Una fila, dentro de cualquier tabla. El archivo va siempre en la segunda columna:

  | Qué se aplicó | `src/archivo.ts` | [Guía](https://…) | «frase copiada de esa página» |

La frase va en su idioma, tal como está, de 4 a 14 palabras. Lo que decidiste tú lleva «decisión propia» y ningún enlace.

Sale con 0 si todo se comprobó, 1 si algo es falso o falta, y 2 si alguna página no se dejó leer desde aquí.
Solo pide las páginas https de esa tabla. Lo que lean no se imprime: dice nada más si la frase está."""
import argparse
import html
import ipaddress
import pathlib
import re
import socket
import sys
import urllib.error
import urllib.parse
import urllib.request

ENLACE = re.compile(r"\]\((https?://[^)\s]+)\)")
FRASE = re.compile(r"«([^»]+)»")
ENTRE_COMILLAS = re.compile(r"`([^`]+)`")
PALABRAS = (4, 14)
MAXIMO = 5_000_000


def plano(texto):
    """Sin etiquetas ni formato, con comillas y espacios iguales: así una frase copiada coincide aunque la página la adorne."""
    texto = re.sub(r"(?is)<(script|style)\b.*?</\1>", " ", texto)
    texto = html.unescape(re.sub(r"<[^>]+>", "", texto))
    texto = re.sub(r"\]\([^)]*\)|[`*_\[\]\\]", "", texto)
    texto = texto.translate(str.maketrans("‘’“”‑–—\u00a0", "''\"\"--- "))
    return re.sub(r"\s+", " ", texto).strip().lower()


def es_publica(url):
    partes = urllib.parse.urlsplit(url)
    if partes.scheme != "https" or not partes.hostname:
        return False
    try:
        return all(ipaddress.ip_address(d[4][0]).is_global for d in socket.getaddrinfo(partes.hostname, 443))
    except (OSError, ValueError):
        return True  # Sin resolver no hay a dónde ir: el pedido fallará solo y quedará pendiente.


class SoloPublicas(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if not es_publica(newurl):
            raise urllib.error.URLError("lleva a una dirección que no es pública")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def leer(url):
    """Devuelve (texto, None), o (None, motivo). El motivo empieza con «no existe» si el enlace está roto."""
    if not es_publica(url):
        return None, "no existe como página pública https"
    pedido = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (sustento.py)", "Accept": "text/html,text/*"})
    try:
        with urllib.request.build_opener(SoloPublicas).open(pedido, timeout=20) as r:
            return r.read(MAXIMO).decode(r.headers.get_content_charset() or "utf-8", "replace"), None
    except urllib.error.HTTPError as e:
        return None, f"no existe ({e.code})" if e.code in (404, 410) else f"respondió {e.code}"
    except (OSError, ValueError) as e:
        return None, f"no se pudo abrir: {getattr(e, 'reason', e)}"


def filas(texto):
    """Cada fila de tabla con su número de línea, sin encabezados ni bloques de código."""
    lineas, en_codigo = texto.splitlines(), False
    for i, linea in enumerate(lineas):
        if linea.lstrip().startswith("```"):
            en_codigo = not en_codigo
        siguiente = lineas[i + 1] if i + 1 < len(lineas) else ""
        es_fila = linea.lstrip().startswith("|") and not re.fullmatch(r"[\s|:-]+", linea)
        if es_fila and not en_codigo and not re.fullmatch(r"\s*\|[\s|:-]*-[\s|:-]*", siguiente):
            yield i + 1, linea


def revisar(fila, repo, abrir):
    """Las faltas y los pendientes de una fila."""
    faltas, pendientes = [], []
    enlaces, frases = ENLACE.findall(fila), FRASE.findall(fila)
    for ruta in ENTRE_COMILLAS.findall(fila.strip().strip("|").split("|")[1] if fila.count("|") > 2 else ""):
        if not (repo / ruta).exists():
            faltas.append(f"no existe el archivo {ruta}")
    if not enlaces:
        if not re.search(r"decisi[oó]n propia", fila, re.IGNORECASE):
            faltas.append("no tiene enlace ni dice «decisión propia»")
        return faltas, pendientes
    if not frases:
        faltas.append("falta la frase de la página que lo sostiene, entre « »")
    for f in frases:
        if not PALABRAS[0] <= len(f.split()) <= PALABRAS[1]:
            faltas.append(f"la frase «{f[:40]}…» debe tener de {PALABRAS[0]} a {PALABRAS[1]} palabras")
    if faltas or abrir is None:
        return faltas, pendientes
    textos = []
    for url in enlaces:
        texto, motivo = abrir(url)
        if texto is not None:
            textos.append(plano(texto))
        elif motivo.startswith("no existe"):
            faltas.append(f"{url}: {motivo}")
        else:
            pendientes.append(f"{url}: {motivo}")
    for f in frases:
        if textos and not any(plano(f) in t for t in textos):
            (pendientes if pendientes else faltas).append(f"ninguna de sus páginas dice «{f}»")
    return faltas, pendientes


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("documento")
    p.add_argument("--repo", default=".")
    p.add_argument("--sin-red", action="store_true")
    a = p.parse_args()
    try:
        texto = pathlib.Path(a.documento).read_text(encoding="utf-8-sig")
    except (OSError, UnicodeDecodeError) as e:
        print(f"No pude leer {a.documento}: {e}", file=sys.stderr)
        return 2
    leidas, faltas, pendientes, total = {}, 0, 0, 0

    def abrir(url):
        sola = url.split("#")[0]
        if sola not in leidas:
            leidas[sola] = leer(sola)
        return leidas[sola]

    for numero, fila in filas(texto):
        total += 1
        malas, por_ver = revisar(fila, pathlib.Path(a.repo), None if a.sin_red else abrir)
        faltas += len(malas)
        pendientes += len(por_ver)
        for m in malas:
            print(f"línea {numero}: FALTA. {m}")
        for m in por_ver:
            print(f"línea {numero}: PENDIENTE. {m}")
    if not total:
        print("No hay ninguna fila de sustento en ese documento.", file=sys.stderr)
        return 2
    print(f"{total} filas, {faltas} faltas, {pendientes} pendientes")
    if pendientes:
        print("Abre tú cada página pendiente, copia la frase exacta que lo dice y compárala con la de la tabla.")
    return 1 if faltas else 2 if pendientes else 0


if __name__ == "__main__":
    sys.exit(main())
