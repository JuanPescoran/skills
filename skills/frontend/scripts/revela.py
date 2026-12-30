"""Limpia el grano, separa cada luz y arma la hoja de prueba. Lo llama taller.py con el Python del taller."""
import json
import math
import pathlib
import sys

import numpy as np
import OpenEXR
import pyoidn
from PIL import Image, ImageDraw


def abre(ruta):
    f = OpenEXR.File(str(ruta))
    return {k.split(".", 1)[1]: np.ascontiguousarray(np.asarray(c.pixels, np.float32)) for q in f.parts for k, c in q.channels.items()}


def limpia(C, capa):
    al = np.clip(C["Denoising Albedo"], 0, 1); no = np.ascontiguousarray(np.stack([C["Denoising Normal." + x] for x in "XYZ"], -1))
    return np.maximum(pyoidn.denoise(np.ascontiguousarray(np.maximum(C[capa][..., :3], 0)), al, no, hdr=True), 0)


def curva(x):
    """Igual a la de los motores: hombro suave y negro con aire."""
    x = np.maximum(x, 0); y = x*(2.51*x + .03) / (x*(2.43*x + .59) + .14)
    return (np.clip(y, 0, 1)**(1/2.2) * 255 + .5).astype(np.uint8)


def rotulo(im, texto):
    i = Image.fromarray(im); d = ImageDraw.Draw(i); d.rectangle((0, 0, 9 + 6.5*len(texto), 17), fill=(0, 0, 0)); d.text((5, 3), texto, fill=(255, 255, 255))
    return i


def escena(entra, sale, final, nombre):
    F = json.loads((entra / "ficha.json").read_text(encoding="utf-8")); luces, dice, hoja = F["luces"], [], []
    for cam, c in F["camaras"].items():
        C, P = abre(entra / f"{cam}.exr"), abre(entra / f"{cam}-plano.exr"); L = {g: limpia(C, "Combined_" + g) for g in luces}; suma = sum(L.values())
        brillo = float(np.percentile(suma @ np.array([.2126, .7152, .0722], np.float32), 90)) or 1.; expo = .55 / brillo
        if not final:
            hoja += [rotulo(curva(suma * expo), f"{cam}: todas")] + [rotulo(curva(v * .55 / (float(np.percentile(v, 97)) or 1)), f"{cam}: {g}") for g, v in L.items()]
            continue
        c.update(expo=round(expo, 4), escalas={}, fotos={})
        for g, v in L.items():
            k = max(1e-5, min(float(np.percentile(v, 99.9)), 6 * brillo)); c["escalas"][g] = round(k, 5); f = f"{nombre}-{cam}-{g}.webp"
            Image.fromarray((np.clip(v / k, 0, 1)**(1/2.2) * 255 + .5).astype(np.uint8)).save(sale / f, quality=95, method=6, use_sharp_yuv=True); c["fotos"][g] = f  # con menos calidad, lo oscuro sale con una trama de cuadritos
        z = P["Depth.Z"]; cerca = float(z.min()); lejos = max(cerca * 1.2, float(np.percentile(z[z < 1e5], 99.8)) if (z < 1e5).any() else cerca * 2); c["z"] = [round(cerca * .97, 3), round(lejos * 1.03, 3)]
        q = np.clip((1/np.clip(z, cerca, lejos*1.03) - 1/c["z"][1]) / (1/c["z"][0] - 1/c["z"][1]), 0, 1); Image.fromarray((q * 255 + .5).astype(np.uint8)).save(sale / f"{nombre}-{cam}-z.png", optimize=True); c["fotos"]["z"] = f"{nombre}-{cam}-z.png"
        if F["toca"]:
            Image.fromarray((P["Object Index.X"].round().astype(np.uint8) * (255 // (len(F["toca"]) + 1)))).save(sale / f"{nombre}-{cam}-toca.png", optimize=True); c["fotos"]["toca"] = f"{nombre}-{cam}-toca.png"
        c.update(luces=luces, toca=F["toca"], paso=255 // (len(F["toca"]) + 1)); (sale / f"{nombre}-{cam}.ficha.json").write_text(json.dumps(c, ensure_ascii=False), encoding="utf-8")
        dice.append(f"{nombre}-{cam}: {c['w']}x{c['h']}, luces {', '.join(luces)}, {round(sum((sale / x).stat().st_size for x in c['fotos'].values()) / 1024)} KB")
    return hoja, dice


def objeto(entra, sale, final, nombre):
    col, nor = [], []
    for r in sorted(entra.glob("c*.exr")):
        C = abre(r); k = C["Combined"]; a = np.clip(k[..., 3:], 0, 1); rgb = np.where(a > .003, k[..., :3] / np.maximum(a, .003), 0)
        col.append(np.concatenate([np.clip(rgb, 0, 1)**(1/2.2), a], -1)); N = np.stack([C["Normal." + x] for x in "XYZ"], -1); nor.append(N * .5 + .5)
    n = len(col); an = math.ceil(math.sqrt(n)); al = math.ceil(n / an); h, w = col[0].shape[:2]

    def junta(v, canales):
        o = np.zeros((h*al, w*an, canales), np.float32)
        for i, x in enumerate(v):
            o[(i//an)*h:(i//an+1)*h, (i % an)*w:(i % an+1)*w] = x
        return (np.clip(o, 0, 1) * 255 + .5).astype(np.uint8)
    c = Image.fromarray(junta(col, 4), "RGBA")
    if not final:
        f = Image.new("RGBA", c.size, (96, 98, 102, 255)); f.alpha_composite(c)
        return [rotulo(np.asarray(f.convert("RGB")), "parejo de luz, como lo recibe la página"), rotulo(junta(nor, 3), "relieve")], []
    c.save(sale / f"{nombre}.webp", quality=88, method=6); Image.fromarray(junta(nor, 3)).save(sale / f"{nombre}-relieve.webp", quality=88, method=6)
    (sale / f"{nombre}.ficha.json").write_text(json.dumps({"apoyo": round(max(float(np.where((x[..., 3] > .5).any(1))[0].max() + 1) for x in col) / h - .5, 4), "cuadros": n, "columnas": an, "filas": al, "w": w, "h": h, "fotos": {"color": f"{nombre}.webp", "relieve": f"{nombre}-relieve.webp"}}), encoding="utf-8")
    return [], [f"{nombre}: {n} cuadro(s) de {w}x{h}, {round(((sale / f'{nombre}.webp').stat().st_size + (sale / f'{nombre}-relieve.webp').stat().st_size) / 1024)} KB"]


def main():
    modo, entra, sale, tipo, nombre = sys.argv[1], pathlib.Path(sys.argv[2]), pathlib.Path(sys.argv[3]), sys.argv[4], sys.argv[5]
    hoja, dice = (escena if modo == "escena" else objeto)(entra, sale, tipo == "final", nombre)
    if hoja:
        alto = 300 if modo == "escena" else max(i.height for i in hoja); hoja = [i.resize((round(i.width * alto / i.height), alto)) for i in hoja]; filas, fila, ancho = [], [], 0
        for i in hoja:
            if fila and ancho + i.width > 1700:
                filas.append(fila); fila, ancho = [], 0
            fila.append(i); ancho += i.width + 6
        filas.append(fila); o = Image.new("RGB", (max(sum(i.width + 6 for i in f) for f in filas), (alto + 6) * len(filas)), (60, 60, 60))
        for y, f in enumerate(filas):
            x = 0
            for i in f:
                o.paste(i, (x, y * (alto + 6))); x += i.width + 6
        o.save(sale / "prueba.png"); dice.append(f"mira {sale / 'prueba.png'}")
    print("\n".join(dice))


if __name__ == "__main__":
    main()
