"""Empaqueta una skill como archivo .skill, solo si pasa la revisión de publicación.

Uso:
  python empaquetar.py carpeta_de_la_skill --salida carpeta --aprobada-por "Nombre" --pregunta "lo que le preguntaste" --palabras "lo que contestó"
  python empaquetar.py carpeta_de_la_skill --salida carpeta --borrador
  python empaquetar.py archivo.skill --huella

Un borrador sirve para que la persona la vea mientras faltan los últimos pasos. No perdona los de antes de construir,
y sale con otro nombre para no pisar la versión buena.
Deja en forge/ la ficha para quien la va a aprobar o instalar, y la huella de cada archivo para detectar cambios.
Si en la salida había otra versión, la guarda en anteriores/ para poder volver atrás."""
import argparse
import hashlib
import json
import pathlib
import sys
import zipfile

from comun import archivos, escribir_json, hoy, huellas, leer_json, registrar, version_de
from pasos import ANTES_DE_CONSTRUIR, correccion, estado, exigir_si, formato, medidas, mediciones, pendientes, sin_forge, tabla, ultima_aprobada
from revisar_contrato import aprobacion_valida, dicc, internet, lista, nivel
from revisar_skill import ejecutar


def leer(carpeta, nombre, vacio):
    ruta = carpeta / "forge" / nombre
    return leer_json(ruta, type(vacio)) if ruta.exists() else vacio


def ficha(carpeta, version, borrador, inf, pasos):
    c, m = leer(carpeta, "contrato.json", {}), leer(carpeta, "medicion.json", {})
    permisos, datos, mant, ap = (dicc(c, k) for k in ("permisos", "datos", "mantenimiento", "aprobacion"))
    medida = " ".join(f"{k}: {x['veredicto']}, {x['base']:.0%} sin la skill y {x['nueva']:.0%} con ella, margen de "
                      f"±{x['margen'] * 100:.0f} puntos, {x['casos']} casos." for k, x in mediciones(m).items())
    medida = f"{medida} Versión {m.get('version')}." if medida else "Sin medir."
    fuentes = leer(carpeta, "fuentes.json", [])
    filas = [("Versión", version + (" (borrador)" if borrador else "")), ("Fecha", hoy().isoformat()),
             ("Objetivo", c.get("objetivo")), ("Para quién", c.get("usuarios")),
             ("Responsable", mant.get("responsable")), ("Próxima revisión", mant.get("revisar_el")),
             ("Entrega", c.get("salida")),
             ("Datos", datos.get("clasificacion")), ("Internet", internet(permisos)),
             ("Acciones externas", ", ".join(map(str, lista(permisos, "acciones_externas"))) or "Ninguna"),
             ("Nivel de revisión", nivel(c)[0]), ("Medición", medida),
             ("Fuentes", f"{len(fuentes)}, comprobadas con fecha en forge/fuentes.json"),
             ("Contrato aprobado por", f"{ap.get('por')}, {ap.get('fecha')}" if aprobacion_valida(c) else "Pendiente"),
             ("Estado", "Borrador: falta el sí para usarla" if borrador else "Aprobada para usar")]
    partes = [f"# Ficha de {carpeta.name}", "", "| | |", "|---|---|"] + [f"| {a} | {' '.join(str(b or 'No declarado').replace('|', '/').split())} |" for a, b in filas]
    if pasos:
        partes += ["", "## Pasos", "", tabla(pasos)]
    partes += ["", "## No hace", ""] + [f"- {x}" for x in lista(c, "fuera")]
    if inf.usadas:
        partes += ["", "## Excepciones aceptadas", ""] + [f"- {e['archivo']} ({e['regla']}): {e['motivo']}" for e in inf.usadas]
    if inf.items:
        partes += ["", "## Pendientes conocidos", ""] + [f"- {i['archivo']} ({i['regla']}): {i['texto']}" for i in inf.items]
    (carpeta / "forge" / "ficha.md").write_text("\n".join(partes) + "\n", encoding="utf-8", newline="\n")


def huella_paquete(ruta):
    """Huella del contenido. No usa la del .zip porque al subirlo o enviarlo se puede volver a comprimir sin cambiar nada."""
    with zipfile.ZipFile(ruta) as z:
        lineas = [f"{n}:{hashlib.sha256(z.read(n)).hexdigest()}\n" for n in sorted(z.namelist())]
    return hashlib.sha256("".join(lineas).encode("utf-8")).hexdigest()


def guardar_anterior(destino, version):
    if not destino.exists():
        return
    try:
        with zipfile.ZipFile(destino) as z:
            antes = json.loads(z.read(f"{destino.stem}/forge/entrega.json"))["version"]
    except (KeyError, zipfile.BadZipFile, json.JSONDecodeError):
        antes = "desconocida"
    if antes != version:
        guardado = destino.parent / "anteriores" / f"{destino.stem}-{antes}.skill"
        guardado.parent.mkdir(exist_ok=True)
        destino.replace(guardado)
        print(f"La versión {antes} quedó en {guardado}")


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("skill")
    p.add_argument("--salida", default=".")
    p.add_argument("--sin-evals", action="store_true", help="deja fuera los casos de prueba, para compartir afuera")
    p.add_argument("--borrador", action="store_true",
                   help="permite que falte la aprobación, la medición o algún caso; formato y seguridad se exigen igual")
    p.add_argument("--aprobada-por", metavar="NOMBRE", help="quién dijo que sí a esta versión, después de ver la entrega")
    p.add_argument("--pregunta", metavar="TEXTO", help="la pregunta exacta que contestó, sobre esta entrega")
    p.add_argument("--palabras", metavar="TEXTO", help="la frase exacta con la que aprobó la entrega")
    p.add_argument("--huella", action="store_true", help="solo calcula la huella de un archivo .skill ya hecho")
    a = p.parse_args()
    if a.huella:
        if not zipfile.is_zipfile(a.skill):
            sys.exit(f"{a.skill} no es un archivo .skill")
        return print(huella_paquete(a.skill))
    carpeta = pathlib.Path(a.skill).resolve()
    c, antes, version = leer(carpeta, "contrato.json", {}), leer(carpeta, "entrega.json", {}), version_de(carpeta)
    if not version:
        sys.exit("Falta metadata.version en SKILL.md. Sin versión no se puede mantener.")
    aprobada, ahora = ultima_aprobada(antes), sin_forge(huellas(carpeta))
    igual = aprobada.get("version") == version and sin_forge(aprobada.get("archivos")) == ahora
    if aprobada.get("version") == version and not igual:
        sys.exit(f"La versión {version} ya se entregó con otro contenido. Sube metadata.version en SKILL.md.")
    nuevo = formato(c) >= 2
    # Una skill de antes de la 0.6.0 se puede volver a empaquetar igual o con una corrección. Para agregar algo, contrato nuevo.
    if not nuevo and not (c and (igual or correccion(carpeta, antes) == "")):
        registrar(carpeta, "empaquetar", "falla", "sin contrato de formato 2")
        sys.exit("No se empaquetó ni como borrador: " + ("el contrato es de formato 1" if c else "la carpeta no tiene contrato") + (f"; {correccion(carpeta, antes)}" if c and correccion(carpeta, antes) else "")
                 + ".\nUna versión nueva empieza por la entrevista y un contrato aprobado. Si la persona tiene apuro, resuélvele la tarea "
                   "en el chat y deja la skill para después.")
    if not a.borrador and not (igual and not nuevo):
        if not all((x or "").strip() for x in (a.aprobada_por, a.pregunta, a.palabras)):
            p.error("para entregarla hace falta --aprobada-por, --pregunta y --palabras: el sí de la persona a esta versión. Sin ese sí, usa --borrador")
        if a.pregunta.strip() == str(dicc(c, "aprobacion").get("pregunta") or "").strip():
            sys.exit("Esa es la pregunta del contrato. La entrega pide su propio sí, después de ver el resultado.")
        exigir_si(a.palabras, "la entrega")
    si = None if a.borrador or not (a.aprobada_por and a.pregunta and a.palabras) else {"por": a.aprobada_por.strip(), "pregunta": a.pregunta.strip(), "palabras": a.palabras.strip(), "fecha": hoy().isoformat()}
    salida = pathlib.Path(a.salida)
    if salida.exists() and not salida.is_dir():
        sys.exit(f"{salida} es un archivo; --salida lleva una carpeta")
    inf = ejecutar(carpeta, publicar=not a.borrador)
    pasos = estado(carpeta, len(inf.errores()), si) if nuevo else []
    antes_de_construir = [f"{n}: {d}" for k, n, e, d in pasos if k in ANTES_DE_CONSTRUIR and e == "falta"]
    if antes_de_construir:
        registrar(carpeta, "empaquetar", "falla", "faltan pasos de antes de construir")
        sys.exit("No se empaquetó ni como borrador. Esto va antes de construir:\n" + "\n".join(f"  - {x}" for x in antes_de_construir))
    if inf.errores():
        for i in inf.errores():
            print(f"  [{i['regla']}] {i['archivo']}: {i['texto']}")
        registrar(carpeta, "empaquetar", "falla", f"{len(inf.errores())} errores")
        sys.exit("No se empaquetó. Corrige los errores y vuelve a intentar.")
    if not a.borrador and pendientes(pasos):
        registrar(carpeta, "empaquetar", "falla", "faltan pasos")
        sys.exit("No se entregó. Falta esto; mientras tanto sirve --borrador:\n" + "\n".join(f"  - {x}" for x in pendientes(pasos)))
    previa = aprobada or antes
    viejas = sin_forge(previa.get("archivos"))
    cambios = sorted(k for k in viejas.keys() | ahora.keys() if viejas.get(k) != ahora.get(k)) if previa else []
    ficha(carpeta, version, a.borrador, inf, pasos)
    escribir_json(carpeta / "forge" / "entrega.json",
                  {"nombre": carpeta.name, "version": version, "fecha": hoy().isoformat(),
                   "estado": "borrador" if a.borrador else "aprobada",
                   "excepciones": len(inf.usadas), **({"aprobacion": si} if si else {}), **medidas(carpeta), "archivos": huellas(carpeta),
                   **({"aprobada": aprobada} if a.borrador and aprobada else {})})
    salida.mkdir(parents=True, exist_ok=True)
    destino, cuenta = salida / (f"{carpeta.name}-{version}-borrador.skill" if a.borrador else f"{carpeta.name}.skill"), 0
    if not a.borrador:
        guardar_anterior(destino, version)
    with zipfile.ZipFile(destino, "w", zipfile.ZIP_DEFLATED) as z:
        for f, rel in archivos(carpeta):
            if rel == "forge/registro.jsonl" or (a.sin_evals and rel.startswith("evals/")):
                continue
            info = zipfile.ZipInfo(f"{carpeta.name}/{rel}", (2020, 1, 1, 0, 0, 0))
            info.compress_type, info.external_attr = zipfile.ZIP_DEFLATED, 0o644 << 16
            z.writestr(info, f.read_bytes())
            cuenta += 1
    registrar(carpeta, "empaquetar", "borrador" if a.borrador else "ok", f"{cuenta} archivos")
    if a.borrador:
        print("BORRADOR. Falta resolver antes de publicarla:")
        print("\n".join(f"  [{i['regla']}] {i['archivo']}: {i['texto']}" for i in inf.items) or "  la aprobación")
    if pasos:
        print("\nPasos, para copiar en la entrega:\n" + tabla(pasos) + "\n")
    if cambios:
        print(f"Cambió desde la {previa.get('version')}, para leer antes de activar: {', '.join(cambios[:12])}" + (f" y {len(cambios) - 12} más" if len(cambios) > 12 else ""))
    print(f"Listo: {destino}\nVersión {version}, {cuenta} archivos\nHuella {huella_paquete(destino)}")
    print("Guarda esa huella fuera del paquete. Con --huella se vuelve a calcular y se ve si alguien cambió algo.")


if __name__ == "__main__":
    main()
