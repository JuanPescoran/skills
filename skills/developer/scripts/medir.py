"""Mide con pocos y con muchos datos, y dice si algo se pone lento o no cumple su meta.

Uso:
  python medir.py --orden "npm run medir -- {n}" --tamanos 1000,20000 --crece lineal --tope 5
  python medir.py --orden "python carga.py {n}" --tamanos 1000,20000 --crece nada --tope 0.3

{n} es cuántos datos hay ya guardados o esperando. Con --crece dices qué debería pasar al subirlo:
  nada     la operación no depende de cuántos hay: guardar uno, abrir la primera página
  lineal   el trabajo es recorrerlos todos: vaciar una cola, exportar

Toma el tiempo de la orden completa. Si la orden prepara datos antes, que imprima una línea
«medida: 0.42» con los segundos de lo que importa, y se usa ese número.

Sale con 0 si cumple, 1 si no y 2 si no pudo medir. No escribe nada."""
import argparse
import math
import re
import shlex
import subprocess
import sys
import time

# Hasta dónde se perdona el ruido: con diez veces más datos, «nada» admite el doble y «lineal», veinte veces.
EXPONENTE_MAXIMO = {"nada": 0.3, "lineal": 1.3}
# Por debajo de esto manda el ruido del reloj y no la cantidad de datos.
MINIMO_CONFIABLE = 0.002


def salir(mensaje):
    print(mensaje, file=sys.stderr)
    sys.exit(2)


def una_vez(orden, n, espera):
    partes = [p.replace("{n}", str(n)) for p in shlex.split(orden)]
    empieza = time.perf_counter()
    try:
        r = subprocess.run(partes, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=espera)
    except FileNotFoundError:
        salir(f"No existe el programa «{partes[0]}». En Windows, usa npm.cmd en vez de npm.")
    except subprocess.TimeoutExpired:
        return float(espera)
    tardo = time.perf_counter() - empieza
    if r.returncode:
        salir(f"La orden falló con {n}:\n{(r.stderr or r.stdout)[-800:]}")
    dichas = re.findall(r"^medida:\s*([\d.]+)\s*$", r.stdout, re.MULTILINE)
    return float(dichas[-1]) if dichas else tardo


def exponente(n1, t1, n2, t2):
    """1 si el tiempo sube igual que los datos, 0 si no cambia, 2 si con el doble de datos tarda cuatro veces."""
    return math.log(max(t2, MINIMO_CONFIABLE) / max(t1, MINIMO_CONFIABLE)) / math.log(n2 / n1)


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--orden", required=True)
    p.add_argument("--tamanos", required=True)
    p.add_argument("--crece", required=True, choices=EXPONENTE_MAXIMO)
    p.add_argument("--tope", required=True, type=float, help="segundos, con el tamaño más grande")
    p.add_argument("--vueltas", type=int, default=3)
    p.add_argument("--espera", type=int, default=300, help="segundos antes de cortar una vuelta")
    a = p.parse_args()
    if "{n}" not in a.orden:
        salir("La orden no usa {n}: mediría dos veces lo mismo.")
    try:
        tamanos = sorted({int(x) for x in a.tamanos.split(",")})
    except ValueError:
        salir("--tamanos lleva números enteros separados por comas.")
    if len(tamanos) < 2 or tamanos[0] < 1 or tamanos[-1] < tamanos[0] * 10:
        salir("Hacen falta dos tamaños o más, y el mayor, diez veces el menor.")

    tiempos = {}
    for n in tamanos:
        tiempos[n] = min(una_vez(a.orden, n, a.espera) for _ in range(a.vueltas))
        print(f"con {n}: {tiempos[n]:.3f} s")
    menor, mayor = tamanos[0], tamanos[-1]
    sube, fallas = exponente(menor, tiempos[menor], mayor, tiempos[mayor]), []
    if sube > EXPONENTE_MAXIMO[a.crece]:
        fallas.append(f"de {menor} a {mayor} pasó de {tiempos[menor]:.3f} a {tiempos[mayor]:.3f} s, y debía crecer «{a.crece}»")
    if tiempos[mayor] > a.tope:
        fallas.append(f"con {mayor} tarda {tiempos[mayor]:.2f} s y la meta es {a.tope:g} s")
    print("NO CUMPLE: " + "; ".join(fallas) if fallas else f"CUMPLE: {tiempos[mayor]:.3f} s con {mayor}, meta {a.tope:g} s")
    return 1 if fallas else 0


if __name__ == "__main__":
    sys.exit(main())
