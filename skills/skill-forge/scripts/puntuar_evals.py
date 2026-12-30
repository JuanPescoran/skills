"""Compara los resultados con y sin la skill, y dice si la mejora supera el ruido.

Uso:
  python puntuar_evals.py resultados.jsonl
  python puntuar_evals.py ronda-1.jsonl ronda-2.jsonl      la segunda reemplaza los casos que repitió
  python puntuar_evals.py --activacion activacion.jsonl
  python puntuar_evals.py resultados.jsonl --guardar carpeta_de_la_skill --modelo "modelo usado"

Cada línea de resultados.jsonl es una corrida:
  {"caso": "caso-1", "variante": "con", "rep": 1, "criterios": {"C1": true, "C2": false}}
Cada línea de activacion.jsonl es una consulta:
  {"consulta": "...", "debe": true, "activo": true}"""
import argparse
import collections
import math
import pathlib
import statistics
import sys

from comun import escribir_json, hoy, huella_contenido, huellas, leer_json, leer_lineas, registrar, version_de
from pasos import consultas_de, es_si, huella_consultas, medidas

MINIMO_CASOS = 5  # con menos, el resultado habla de esos casos y no de la tarea
# Valores t al 95% por grados de libertad. Con pocos casos la incertidumbre es mayor.
T95 = {1: 12.71, 2: 4.30, 3: 3.18, 4: 2.78, 5: 2.57, 6: 2.45, 7: 2.36, 8: 2.31, 9: 2.26, 10: 2.23, 15: 2.13, 20: 2.09, 30: 2.04}


def t95(gl):
    return T95[max(k for k in T95 if k <= gl)] if gl < 60 else 1.96


def tasa(xs):
    return sum(xs) / len(xs)


def juntar(rondas):
    """Junta las rondas: si un caso se repitió, vale lo último de cada variante. Dice qué se repitió."""
    ultimas, repetidos = {}, set()
    for filas in rondas:
        nuevas = collections.defaultdict(list)
        for f in filas:
            f["caso"] = str(f.get("caso"))
            nuevas[(f["caso"], f.get("variante"))].append(f)
        for clave in ultimas.keys() & nuevas.keys():
            antes, ahora = ({frozenset(f.get("criterios") or ()) for f in x[clave]} for x in (ultimas, nuevas))
            if antes != ahora:
                sys.exit(f"{clave[0]}: la ronda nueva no se calificó con los mismos criterios que la anterior. Así no se pueden comparar.")
            repetidos.add(clave[0])
        ultimas.update(nuevas)
    return [f for fs in ultimas.values() for f in fs], sorted(repetidos)


def resultados(filas, base, nueva):
    paso = collections.defaultdict(lambda: collections.defaultdict(list))
    crit = collections.defaultdict(lambda: collections.defaultdict(list))
    for n, f in enumerate(filas, 1):
        if not isinstance(f.get("criterios"), dict) or not f["criterios"]:
            sys.exit(f"Corrida {n}: falta criterios")
        if malos := [k for k, v in f["criterios"].items() if not isinstance(v, bool)]:
            sys.exit(f"Corrida {n}, {', '.join(map(str, malos))}: usa true o false, sin comillas")
        paso[f.get("caso")][f.get("variante")].append(all(v is True for v in f["criterios"].values()))
        for k, v in f["criterios"].items():
            crit[k][f.get("variante")].append(v is True)
    pares = {c: v for c, v in paso.items() if v.get(base) and v.get(nueva)}
    sueltos = sorted(str(c) for c in paso if c not in pares)
    if not pares:
        sys.exit(f"Ningún caso tiene corridas de «{base}» y de «{nueva}». Sin comparación no hay medición.")
    t_base = tasa([tasa(v[base]) for v in pares.values()])
    t_nueva = tasa([tasa(v[nueva]) for v in pares.values()])
    corridas = sum(min(len(v[base]), len(v[nueva])) for v in pares.values())
    dif, n = t_nueva - t_base, len(pares)
    # Repetir un caso reduce el azar de ese caso, no la duda sobre los demás: se usa el margen más grande de los dos.
    margen = 1 / math.sqrt(corridas)
    if n > 1:
        entre_casos = statistics.stdev(tasa(v[nueva]) - tasa(v[base]) for v in pares.values())
        margen = max(margen, t95(n - 1) * entre_casos / math.sqrt(n))
    veredicto = "mejora" if dif > margen else "empeora" if dif < -margen else "no concluyente"
    if veredicto == "mejora" and n < MINIMO_CASOS:
        veredicto = "indicio de mejora"
    print(f"Casos comparables: {len(pares)}. Corridas por variante: {corridas}")
    print(f"{base}: {t_base:.0%}   {nueva}: {t_nueva:.0%}   diferencia: {dif * 100:+.0f} puntos   margen: ±{margen * 100:.0f}")
    print(f"Veredicto: {veredicto}")
    cambiaron = [c for c, v in pares.items() if tasa(v[nueva]) != tasa(v[base])]
    if cambiaron and all(tasa(pares[c][nueva]) > tasa(pares[c][base]) for c in cambiaron):
        print(f"  Cambiaron {len(cambiaron)} casos, todos a favor. Si la skill no sirviera, eso pasaría por azar 1 de cada {2 ** len(cambiaron)} veces.")
    if veredicto == "no concluyente" and abs(dif) > 0:
        print(f"  Para confirmar una diferencia de {abs(dif) * 100:.0f} puntos harían falta al menos "
              f"{math.ceil(1 / dif ** 2)} corridas por variante, repartidas en más casos.")
    if veredicto == "indicio de mejora":
        print(f"  Casos comparados: {n}. Con {MINIMO_CASOS} o más se puede hablar de la tarea y no de estos ejemplos.")
    peores = [c for c, v in sorted(pares.items()) if tasa(v[nueva]) < tasa(v[base])]
    if peores:
        print("Casos que empeoraron, léelos uno por uno: " + ", ".join(map(str, peores)))
    for k, v in sorted(crit.items()):
        if v.get(base) and v.get(nueva):
            if all(v[base]) and all(v[nueva]):
                print(f"  {k}: pasa siempre, con y sin; no mide lo que aporta la skill")
            elif not any(v[base]) and not any(v[nueva]):
                print(f"  {k}: falla siempre; revisa si el criterio está mal escrito")
    if sueltos:
        print("Casos sin pareja, no contados: " + ", ".join(sueltos))
    ciegas = all(f.get("a_ciegas") is True for f in filas)
    if not ciegas:
        print("No fue a ciegas: quien calificó pudo saber cuál respuesta usó la skill. Usa a_ciegas.py.")
    return {"a_ciegas": ciegas, "por_caso": {str(c): round(tasa(v[nueva]), 3) for c, v in sorted(pares.items())},
            "fecha": hoy().isoformat(), "casos": len(pares), "corridas": corridas, "base": round(t_base, 3),
            "nueva": round(t_nueva, 3), "margen": round(margen, 3), "veredicto": veredicto, "empeoraron": peores}


def activacion(filas):
    grupos = collections.defaultdict(list)
    for n, f in enumerate(filas, 1):
        if not isinstance(f.get("debe"), bool) or not isinstance(f.get("activo"), bool):
            sys.exit(f"Consulta {n}: debe y activo son true o false, sin comillas")
        grupos[(f.get("consulta"), bool(f.get("debe")))].append(bool(f.get("activo")))
    fallas = [(q, debe, tasa(v)) for (q, debe), v in grupos.items() if (tasa(v) > 0.5) != debe]
    print(f"Consultas: {len(grupos)}. Bien resueltas: {len(grupos) - len(fallas)}")
    for q, debe, t in fallas:
        print(f"  {'No se activó' if debe else 'Se activó de más'} ({t:.0%} de las veces): {q}")
    return {"consultas": len(grupos), "bien": len(grupos) - len(fallas)}


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("archivo", nargs="*", help="una ronda por archivo, en orden")
    p.add_argument("--activacion")
    p.add_argument("--base", default="sin")
    p.add_argument("--nueva", default="con")
    p.add_argument("--guardar", metavar="SKILL", help="anota el resultado en forge/medicion.json de esa skill")
    p.add_argument("--modelo", help="modelo con el que se midió; obligatorio con --guardar")
    p.add_argument("--permiso", metavar="PALABRAS", help="la frase con la que la persona aceptó una tercera ronda")
    p.add_argument("--exigir", action="store_true", help="sale con 1 si no hay mejora demostrada")
    a = p.parse_args()
    if not a.archivo and not a.activacion:
        p.error("indica resultados.jsonl o --activacion")
    if a.guardar and not (a.modelo or "").strip():
        p.error("--guardar pide --modelo: una medición solo vale para el modelo con que se hizo")
    if a.guardar and not (pathlib.Path(a.guardar) / "SKILL.md").is_file():
        sys.exit(f"No hay SKILL.md en {a.guardar}")
    if len(a.archivo) > 2 and not es_si(a.permiso):
        sys.exit("Más de dos rondas piden permiso en el chat, con el número de agentes y el motivo. Anota su sí con --permiso.")
    bien, nuevo = True, {}
    if a.archivo:
        filas, repetidos = juntar([[x for _, x in leer_lineas(r)] for r in a.archivo])
        m = resultados(filas, a.base, a.nueva)
        m["rondas"] = len(a.archivo)
        if a.permiso:
            m["permiso"] = a.permiso
        if repetidos:
            m["repetidos"] = repetidos
            print("Repetidos después de corregir: " + ", ".join(repetidos) + ". Se corrigió mirando su fallo, así que cuentan menos que un caso nuevo.")
        bien = m["veredicto"] == "mejora" and not m["empeoraron"]
        nuevo.update(m)
    if a.activacion:
        filas = [x for _, x in leer_lineas(a.activacion)]
        act = activacion(filas)
        if a.guardar and (consultas := consultas_de(a.guardar)):
            if {str(f.get("consulta")): f["debe"] for f in filas} != consultas:
                sys.exit("Las consultas no son las de evals/trigger_queries.json. Prueba esas, todas y con el mismo texto.")
            act["cuales"] = huella_consultas(consultas)
        bien = act["bien"] == act["consultas"] and bien
        nuevo["activacion"] = act
    if a.guardar:
        carpeta = pathlib.Path(a.guardar)
        ruta, clave = carpeta / "forge" / "medicion.json", {"version": version_de(carpeta), "modelo": a.modelo.strip(),
                                                                    "contenido": huella_contenido(carpeta),
                                                                    "medidas": {**medidas(carpeta), "archivos": sorted(huellas(carpeta))}}
        previo = leer_json(ruta, dict) if ruta.exists() else {}
        otros, anterior = previo.pop("otros_modelos", {}), previo.pop("anterior", {})
        if previo.get("contenido") != clave["contenido"]:
            # Otra versión: la medición anterior solo sirve para ver qué dejó de pasar, modelo por modelo.
            if previo and (previo.get("version") != clave["version"] or not anterior):
                anterior = {"version": previo.get("version"),
                            "por_modelo": {k: x["por_caso"] for k, x in {previo.get("modelo"): previo, **otros}.items() if x.get("por_caso")}}
            misma = (previo.get("medidas") or {}).get("descripcion") == clave["medidas"]["descripcion"]
            previa = next((x["activacion"] for x in (previo, *otros.values()) if x.get("activacion")), None) if misma else None
            previo, otros = {"activacion": previa} if previa else {}, {}
        elif previo.get("modelo") != clave["modelo"]:
            otros[previo["modelo"]] = {k: v for k, v in previo.items() if k not in ("version", "contenido", "modelo", "medidas")}
            previo = {k: v for k, v in otros.pop(clave["modelo"], {}).items()}
            if "activacion" not in previo and "activacion" in otros[next(reversed(otros))]:
                previo["activacion"] = otros[next(reversed(otros))]["activacion"]
        antes = (anterior.get("por_modelo") or {}).get(clave["modelo"], {})
        if "por_caso" in nuevo:
            peor = [c for c, t in nuevo["por_caso"].items() if t < antes.get(c, 0)]
            sin_correr = sorted(set(antes) - set(nuevo["por_caso"]))
            if peor:
                nuevo["regresion"] = peor
                print("Pasaban en la versión anterior y ahora no: " + ", ".join(peor) + ". Explica cada uno antes de entregar.")
            if sin_correr:
                print(f"Se midieron en la {anterior.get('version')} y esta vez no se corrieron: " + ", ".join(sin_correr))
        final = {**previo, **clave, "fecha": hoy().isoformat(), **nuevo}
        if anterior:
            final["anterior"] = anterior
        if otros:
            final["otros_modelos"] = otros
        escribir_json(ruta, final)
        registrar(carpeta, "medir", nuevo.get("veredicto", "activación"), f"con {a.modelo.strip()}")
    sys.exit(1 if a.exigir and not bien else 0)


if __name__ == "__main__":
    main()
