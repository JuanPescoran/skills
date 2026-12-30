"""Dice qué skills necesitan atención: fechas vencidas, fuentes viejas y cambios sin publicar.

Uso:
  python mantener.py carpeta_de_una_skill
  python mantener.py carpeta_con_varias_skills
  python mantener.py carpeta --modelo "modelo que usas ahora"

Solo lee. Sale con 1 si alguna necesita atención, para poder programarlo."""
import argparse
import pathlib
import sys

from comun import fecha, hoy, huellas, leer_json, version_de
from pasos import formato, medicion_vale, mediciones
from revisar_contrato import aprobacion_valida, dicc


def estado(carpeta, modelo=None):
    pendientes, forge = [], carpeta / "forge"
    version = version_de(carpeta) or "sin versión"
    if not (forge / "contrato.json").exists():
        return version, ["no tiene contrato; se desconoce su alcance, sus permisos y su responsable"]
    c = leer_json(forge / "contrato.json", dict)
    mant = dicc(c, "mantenimiento")
    limite = fecha(mant.get("revisar_el"))
    if not limite or limite < hoy():
        pendientes.append(f"la revisión venció el {limite}" if limite else "no tiene fecha de revisión")
    if not aprobacion_valida(c):
        pendientes.append("el contrato cambió después de aprobarse, o nunca se aprobó")
    if formato(c) < 2:
        pendientes.append("su contrato es de formato 1: no consta entrevista ni línea base")
    fuentes = leer_json(forge / "fuentes.json", list) if (forge / "fuentes.json").exists() else []
    viejas = [str(s.get("id")) for s in fuentes if not fecha(s.get("revisar")) or fecha(s.get("revisar")) < hoy()]
    if viejas:
        pendientes.append(f"fuentes por volver a comprobar: {', '.join(viejas)}")
    if (forge / "entrega.json").exists():
        entrega = leer_json(forge / "entrega.json", dict)
        if entrega.get("estado") == "borrador":
            pendientes.append("la última entrega fue un borrador")
        antes, ahora = entrega.get("archivos", {}), huellas(carpeta)
        # Una copia entregada sin evals no es un cambio.
        if not (carpeta / "evals").exists():
            antes = {k: v for k, v in antes.items() if not k.startswith("evals/")}
        cambios = sorted(k for k in antes.keys() | ahora.keys() if antes.get(k) != ahora.get(k))
        if cambios:
            muestra = ", ".join(cambios[:5]) + (f" y {len(cambios) - 5} más" if len(cambios) > 5 else "")
            pendientes.append(f"cambió desde la última entrega: {muestra}")
    else:
        pendientes.append("nunca se entregó una versión")
    cubierto = {x for s in fuentes if s.get("id") and str(s["id"]) not in viejas for x in s.get("cubre") or []}
    sueltas = [x for x in c.get("depende_de") or [] if x not in cubierto]
    if sueltas:
        pendientes.append(f"depende de algo sin fuente vigente: {', '.join(map(str, sueltas))}")
    medida = leer_json(forge / "medicion.json", dict) if (forge / "medicion.json").exists() else None
    if not medida:
        pendientes.append("nunca se midió con y sin la skill")
    elif not medicion_vale(carpeta, medida):
        pendientes.append(f"la skill cambió después de medirse; la medición es de la versión {medida.get('version')}")
    elif modelo and modelo not in mediciones(medida):
        pendientes.append(f"se midió con {', '.join(map(str, mediciones(medida))) or medida.get('modelo')} y ahora usas {modelo}; vuelve a medir, también sin la skill")
    elif not mediciones(medida):
        pendientes.append("solo se probó si se activa; falta comparar con y sin la skill")
    else:
        for k, x in mediciones(medida).items():
            if x.get("regresion"):
                pendientes.append(f"con {k} dejó de pasar casos que antes pasaba: {', '.join(x['regresion'])}")
            if x["veredicto"] != "mejora":
                pendientes.append(f"con {k} la última medición salió: {x['veredicto']}")
    return version, pendientes


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("carpeta")
    p.add_argument("--modelo", help="avisa si la skill se midió con otro modelo")
    a = p.parse_args()
    raiz = pathlib.Path(a.carpeta).resolve()
    skills = [raiz] if (raiz / "SKILL.md").is_file() else sorted(d.parent for d in raiz.glob("*/SKILL.md"))
    if not skills:
        sys.exit(f"No hay skills en {raiz}")
    alguna = False
    for s in skills:
        version, pendientes = estado(s, a.modelo)
        alguna = alguna or bool(pendientes)
        print(f"{s.name} {version}: " + ("al día" if not pendientes else "necesita atención"))
        for x in pendientes:
            print(f"  - {x}")
    sys.exit(1 if alguna else 0)


if __name__ == "__main__":
    main()
