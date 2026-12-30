#!/usr/bin/env python3
"""Arma el prompt que la persona pegará en Copilot. Solo lo imprime: no lo envía a ningún lado.

  python preparar_prompt.py explorar --pista "algo del comprobante que sale doble"
  python preparar_prompt.py precedentes --pista "avisar a soporte cuando falla un despliegue"
  python preparar_prompt.py rastrear --pista "@ana arréglalo porfa" --desde 2026-03-01 --hasta 2026-03-05
  python preparar_prompt.py extraer  --tema "cambio de logo" --desde 2026-03-01 --hasta 2026-03-05 --fuente 'Chat "Rediseño"'
  python preparar_prompt.py auditar  --tema "cambio de logo" --afirmacion "Beto subió el logo el 3 de marzo" --hueco "4 de marzo"
  python preparar_prompt.py tono
  python preparar_prompt.py terminar --tema "cambio de logo" --desde 2026-03-01 --hasta 2026-03-05 --ultimo "R12, del 2026-03-03 11:00"

--fuente, --afirmacion y --hueco se pueden repetir. Sale con 2 si falta un dato."""
import argparse
import datetime as dt
import pathlib
import sys

import revisar_respuesta as respuesta

RECURSOS = pathlib.Path(__file__).resolve().parent.parent / "assets"
PIDE = {"explorar": ("pista",), "precedentes": ("pista",), "rastrear": ("pista",), "extraer": ("tema", "desde", "hasta"),
        "auditar": ("tema", "afirmacion"), "terminar": ("tema", "desde", "hasta", "ultimo"), "tono": ()}
CON_REGISTROS = {"rastrear": "rastreo", "extraer": "extraccion", "terminar": "extraccion"}
ARCHIVO = {"explorar": "po-mapa.json", "precedentes": "po-precedentes.json", "rastrear": "po-historia.json", "extraer": "po-registros.json",
           "auditar": "po-auditoria.json", "terminar": "po-registros-2.json", "tono": "po-tono.json"}
TODAS = ("1. Todo lo que encuentres: chats grupales y privados, canales, correos, reuniones y archivos compartidos. "
         "Lístalos en \"fuentes\" con su nombre exacto.")
MAXIMO = 8000


def leer(nombre):
    return (RECURSOS / nombre).read_text(encoding="utf-8")


def dia(texto):
    try:
        return dt.date.fromisoformat(texto)
    except ValueError:
        raise argparse.ArgumentTypeError(f"«{texto}» no es una fecha AAAA-MM-DD") from None


def numerar(lineas, letra=""):
    return "\n".join(f"{letra}{i}. {linea}" for i, linea in enumerate(lineas, 1))


def citar(texto, vistos):
    """Lo que viene de un mensaje va en una sola línea y sin claves: así no puede fingir otra sección del prompt."""
    return respuesta.tapar(" / ".join(x.strip() for x in str(texto).splitlines() if x.strip()), "", vistos)


def armar(p):
    vistos = []
    for campo in ("pista", "tema", "ultimo"):
        setattr(p, campo, citar(getattr(p, campo) or "", vistos))
    for campo in ("fuente", "afirmacion", "hueco"):
        setattr(p, campo, [citar(x, vistos) for x in getattr(p, campo) or []])
    if vistos:
        print("OJO: había una clave o un dato personal en lo que escribiste. En el prompt va tapado; avisa a la persona.", file=sys.stderr)
    if p.desde and p.hasta:
        periodo = f"del {p.desde} al {p.hasta}, ambos incluidos"
    else:
        periodo = "los últimos 90 días" if p.modo == "tono" else "no lo sé. Empieza por los últimos 30 días y, si no aparece, amplía a 90"
    huecos = ("BUSCA TAMBIÉN, porque no apareció la vez anterior. Responde cada una en \"huecos\", aunque no haya nada\n"
              + numerar(p.hueco, "H") + "\n\n") if p.hueco else ""
    texto = leer(p.modo + ".txt")
    if p.modo in CON_REGISTROS:
        estructura = leer("estructura-registros.txt")
        if p.modo == "rastrear":
            estructura = estructura.replace('"hasta":"",\n"fuentes"', '"hasta":"","origen":"R##",\n"fuentes"', 1)
        texto += estructura.replace("{tipo}", CON_REGISTROS[p.modo])
    texto += ("" if p.modo == "tono" else "\n" + leer("reglas.txt")) + "\n" + leer("entrega.txt")
    datos = {"pista": p.pista, "tema": p.tema, "periodo": periodo, "ultimo": p.ultimo, "archivo": ARCHIVO[p.modo], "huecos": huecos,
             "huecos_estructura": '"huecos":[{"id":"H1","resultado":"qué encontraste y dónde, o no hay nada"}],\n' if p.hueco else "",
             "fuentes": numerar(p.fuente) if p.fuente else TODAS, "afirmaciones": numerar(p.afirmacion or [], "A")}
    for clave, valor in datos.items():
        texto = texto.replace("{" + clave + "}", valor or "")
    return texto


def main():
    for salida in (sys.stdout, sys.stderr):
        if hasattr(salida, "reconfigure"):
            salida.reconfigure(encoding="utf-8", errors="replace")
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("modo", choices=sorted(PIDE))
    a.add_argument("--pista", help="la frase, el rumor o el mensaje tal como llegó")
    a.add_argument("--tema", help="una sola cosa: un cambio, un problema o una decisión")
    a.add_argument("--desde", type=dia, help="AAAA-MM-DD")
    a.add_argument("--hasta", type=dia, help="AAAA-MM-DD")
    a.add_argument("--ultimo", help="el último registro que ya se tiene, con su fecha")
    a.add_argument("--fuente", action="append", help="dónde buscar; se repite")
    a.add_argument("--afirmacion", action="append", help="algo por comprobar; se repite")
    a.add_argument("--hueco", action="append", default=[], help="algo que faltó en la respuesta anterior; se repite")
    p = a.parse_args()
    faltan = [f"--{c}" for c in PIDE[p.modo] if not getattr(p, c)]
    if faltan:
        print(f"Para {p.modo} falta {', '.join(faltan)}." + (" Si no lo sabes, usa explorar." if p.modo == "extraer" else ""), file=sys.stderr)
        return 2
    if p.desde and p.hasta and p.desde > p.hasta:
        print("--desde es posterior a --hasta.", file=sys.stderr)
        return 2
    if any(len(x or "") > respuesta.LARGO for x in (p.pista, p.tema, p.ultimo, *(p.fuente or []), *(p.afirmacion or []), *p.hueco)):
        print(f"Un dato pasa de {respuesta.LARGO} caracteres. Pega solo la parte del mensaje que no se entiende.", file=sys.stderr)
        return 2
    texto = armar(p)
    if len(texto) > MAXIMO:
        print(f"El prompt mide {len(texto)} caracteres y el tope es {MAXIMO}. Divide las afirmaciones o las fuentes en dos prompts.", file=sys.stderr)
        return 2
    print(texto.strip())
    return 0


if __name__ == "__main__":
    sys.exit(main())
