#!/usr/bin/env python3
"""Revisa un mensaje antes de entregarlo: largo, tono y que no cuente de dónde salió la información.

  python mensaje.py chat mensaje.txt
  python mensaje.py correo correo.txt

Usa un archivo por mensaje. Reconoce frases conocidas, no intenciones: relee tú si el mensaje cuenta una historia.
Sale con 0 si está bien, 1 si hay algo que corregir y 2 si no se puede leer."""
import argparse
import pathlib
import re
import sys

import revisar_respuesta as respuesta

TOPE = {"chat": 40, "correo": 120}
MAXIMO = 20_000
MEDIO = r"(correos?|e?-?mails?|excels?|hilos?|chats?|documentos?|teams|outlook|reuni[oó]n(es)?|planillas?)"
FUENTE = re.compile(rf"\bseg[uú]n\s+((el|la|los|las|un|una|tu|su|mi)\s+)?{MEDIO}\b|\bseg[uú]n\s+(me|nos|convers|habl|indic|dij|coment|mencion)\w*"
                    r"|\b(me|nos)\s+(dij(o|eron)|coment(ó|o|aron)|cont(ó|aron)|pas(ó|aron)\s+el\s+dato|indic(ó|aron)|mencion(ó|aron))\b|\bcomo\s+dij(o|eron)\b"
                    rf"|\b(vi|vimos|le[ií]|le[ií]mos|encontr[eé]|encontramos|revis[eé]|revisamos|revisando|viendo|mirando|checando|leyendo)(\s+\w+){{0,4}}?\s+{MEDIO}\b"
                    rf"|\ben\s+(el|la|los|las|un|una|su)\s+{MEDIO}\b(\s+\S+){{0,3}}?\s+(dec[ií]an?|dicen?|sal[ií]an?|salen?|figuran?|aparecen?|pusieron|hab[ií]an?)\b", re.I)
PERSONA = re.compile(r"\b[Ss]eg[uú]n\s+[A-ZÁÉÍÓÚÑ][a-záéíóúñ]+")
HISTORIA = re.compile(r"\bestuv(e|imos)\s+(viendo|revisando|buscando|hablando|conversando|checando)\b|\bdespu[eé]s\s+de\s+(hablar|revisar|buscar|conversar)\b|\bdurante\s+(dos|tres|\d+)\s+d[ií]as\b", re.I)
VER = r"(vi[eé]ndo|revis[aá]ndo|chec[aá]ndo|mir[aá]ndo)"
SIN_DATO = re.compile(rf"\b(estamos|estoy|andamos|ando|seguimos|sigo)\s+(en\s+(eso|ello)\b|{VER}(lo|la|los|las)\b|{VER}(\s+(el\s+tema|eso|esto))?\s*([,.!]|$))"
                      rf"|\blo\s+(estamos|estoy|seguimos|sigo)\s+{VER}\b", re.I | re.M)
DE_CORREO = re.compile(r"\b(estimad[oa]s?|quedo\s+atent[oa]|quedamos\s+atent[oa]s|saludos\s+cordiales|cordialmente|espero\s+(que\s+)?est[eé]s|espero\s+que\s+te\s+encuentres|por\s+medio\s+de(l| la)?\s+presente)\b", re.I)
FORMATO = re.compile(r"\*\*|^[ \t]*#+[ \t]|^[ \t]*([-*•]|\d+[.)])[ \t]", re.M)
EMOJI = re.compile("[\U0001F300-\U0001FAFF\u2600-\u27BF]")
ASUNTO = re.compile(r"^[ \t*_>]*(?:asunto|subject)[ \t*_]*:[ \t*_]*(.*)$", re.I | re.M)


def revisar(clase, texto):
    if len(texto) > MAXIMO:
        return 0, ["es demasiado largo para ser un mensaje"]
    asunto = ASUNTO.search(texto)
    cuerpo = texto[:asunto.start()] + texto[asunto.end():] if asunto else texto
    palabras, faltas, claves = len(re.findall(r"\w[\w./@-]*", cuerpo)), [], []
    if not palabras:
        return 0, ["está vacío"]
    if palabras > TOPE[clase]:
        faltas.append(f"tiene {palabras} palabras y el tope es {TOPE[clase]}: deja la respuesta o la pregunta, y su dato")
    for patron, que in ((FUENTE, "cuenta de dónde salió"), (PERSONA, "cuenta de dónde salió"), (HISTORIA, "cuenta lo que hiciste para saberlo"), (SIN_DATO, "dice que se está viendo y no dice qué falta")):
        if m := patron.search(texto):
            faltas.append(f"{que}: «{m[0].strip()}»")
    respuesta.tapar(texto, "", claves)
    if claves:
        faltas.append("lleva una clave o un dato personal: sácalo, y avisa a la persona que conviene cambiarla")
    if clase == "chat":
        for patron, que in ((DE_CORREO, "usa una fórmula de correo"), (FORMATO, "lleva títulos, negritas o listas"), (EMOJI, "lleva emojis"),
                            (re.compile("¿"), "abre la pregunta con «¿»; en chat solo lleva el de cierre")):
            if m := patron.search(cuerpo):
                faltas.append(f"{que}: «{m[0].strip()}»")
        if re.search(r"[^.]\.\s*$", cuerpo):
            faltas.append("termina en punto; en chat va sin punto final")
        if asunto:
            faltas.append("un chat no lleva asunto")
    elif not asunto or not asunto[1].strip():
        faltas.append("el asunto está vacío" if asunto else "falta la línea «Asunto:»")
    return palabras, faltas


def main():
    for salida in (sys.stdout, sys.stderr):
        if hasattr(salida, "reconfigure"):
            salida.reconfigure(encoding="utf-8", errors="replace")
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("clase", choices=sorted(TOPE))
    a.add_argument("archivo", help="el mensaje, en un archivo de texto")
    p = a.parse_args()
    try:
        texto = pathlib.Path(p.archivo).read_text(encoding="utf-8-sig")[:MAXIMO + 1]
    except (OSError, UnicodeDecodeError) as error:
        print(f"{p.archivo}: no se puede leer ({type(error).__name__}).", file=sys.stderr)
        return 2
    palabras, faltas = revisar(p.clase, texto)
    print(f"{p.clase}: {palabras} palabras" + ("" if faltas else ", listo para entregar"))
    print("".join(f"- {x}\n" for x in faltas), end="")
    return int(bool(faltas))


if __name__ == "__main__":
    sys.exit(main())
