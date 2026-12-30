#!/usr/bin/env python3
"""Mira una página en movimiento, de cerca y en reposo. Una captura quieta no enseña lo que se atraviesa, lo que se queda pegado ni las rayas.

  python pelicula.py pagina/index.html --salida pelicula
  python pelicula.py pagina/index.html --salida pelicula --pieza "#pelota" --pieza "#reloj" --cambie "la repisa ahora tiene cuerpo"

--pieza es lo que se mueve o lo principal; sin ella mira lo que tenga data-mueve y, si no hay, los lienzos.
Deja en --salida:
  pelicula-celular.png y pelicula-computadora.png   cuadros seguidos al entrar, al bajar y al tocar
  cerca-1.png, cerca-2.png …                        cada pieza a tres aumentos: como se ve, medio segundo después y con el contraste a tope
  vueltas.json                                      qué se corrigió en cada vuelta; una vuelta cuenta si la página cambió y dices qué
Sale con 0 si no hay nada que corregir, con 1 si lo hay y con 2 si no pudo abrir la página.
"""
import argparse
import datetime
import hashlib
import json
import pathlib

from mirar import SIN_LETRA, cambio, hoja, imagen, unicos
from navegador import ANCHOS, Fallo, abrir, chromium, contexto, pagina, salir, servir

VUELTAS = 2
QUIETO_PX = 3
PEGADO = .03

# Cada pieza contra cada renglón de texto. Lo redondo se mide como círculo, para no culpar a la esquina vacía de su caja.
TAPA = r"""(sel)=>[...document.querySelectorAll(sel)].filter(e=>e.tagName!=='CANVAS'||e.hasAttribute('data-mueve')).map((e,i)=>{const b=e.getBoundingClientRect(),z=+(e.dataset.mueve||.93),R=Math.min(b.width,b.height)/2*z,cx=b.x+b.width/2,cy=b.y+b.height/2,largo=Math.abs(b.width-b.height)>.2*Math.max(b.width,b.height),tapa=[];
 const w=document.createTreeWalker(document.body,4);for(let n;n=w.nextNode();){const p=n.parentElement;if(!n.data.trim()||!p||e.contains(p)||p.closest('[aria-hidden=true],script,style')||!p.checkVisibility({opacityProperty:true,visibilityProperty:true}))continue;const g=document.createRange();g.selectNodeContents(n);
  const barra=(()=>{for(let k=p;k&&!k.contains(e);k=k.parentElement)if(/fixed|sticky/.test(getComputedStyle(k).position))return k;return null})();
  for(const q of g.getClientRects()){if(q.bottom<0||q.top>innerHeight||q.width<2||(barra&&barra.contains(document.elementFromPoint(q.left+q.width/2,q.top+q.height/2))))continue;const toca=largo?(Math.min(q.right,b.right)-Math.max(q.left,b.left)>4&&Math.min(q.bottom,b.bottom)-Math.max(q.top,b.top)>4):Math.hypot(Math.max(q.left-cx,cx-q.right,0),Math.max(q.top-cy,cy-q.bottom,0))<R;if(toca){tapa.push(n.data.trim().slice(0,30));break}}}
 return {i,que:e.tagName.toLowerCase()+(e.id?'#'+e.id:''),x:cx,y:cy,ve:b.bottom>0&&b.top<innerHeight&&b.right>0&&b.left<innerWidth&&b.width>2,tapa:[...new Set(tapa)]}})"""


def elegir(pg, pedidas):
    """El selector de lo que se mira, comprobando que exista."""
    if pedidas:
        faltan = [s for s in pedidas if not pg.query_selector(s)]
        if faltan:
            raise Fallo("no encuentro " + ", ".join(faltan) + " en la página")
        return ", ".join(pedidas)
    return "[data-mueve]" if pg.query_selector("[data-mueve]") else "canvas"


def arrastra(pg, sel, cuadro):
    """Pasa el dedo o el mouse por encima de la primera pieza a la vista, y va tomando cuadros."""
    for e in pg.query_selector_all(sel):
        c = e.bounding_box()
        v = pg.viewport_size
        if not c or c["y"] > v["height"] * .9 or c["y"] + c["height"] < v["height"] * .1:
            continue
        x = min(v["width"] - 12, max(12, c["x"] + c["width"] / 2))
        y = min(v["height"] - 12, max(12, c["y"] + c["height"] / 2))
        pg.mouse.move(x, y)
        pg.mouse.down()
        for n in range(1, 5):
            pg.mouse.move(x + n * v["width"] * .06 * (-1 if x > v["width"] / 2 else 1), y - n * v["height"] * .05, steps=4)
            cuadro(90)
        pg.mouse.up()
        for ms in (120, 260, 500):
            cuadro(ms)
        return


def filma(b, url, cual, pedidas, salida):
    ctx = contexto(b, cual)
    pg = abrir(ctx, url)
    sel, fotos, alto = elegir(pg, pedidas), [], 520 if cual == "celular" else 330

    def cuadro(ms):
        pg.wait_for_timeout(ms)
        i = imagen(pg.screenshot())
        fotos.append(i.resize((round(i.width * alto / i.height), alto)))

    for ms in (60, 260, 260, 700):
        cuadro(ms)
    arrastra(pg, sel, cuadro)
    largo = pg.evaluate("document.documentElement.scrollHeight-innerHeight")
    for n in range(12 if largo > 40 else 0):
        pg.evaluate("y=>scrollTo({top:y,behavior:'instant'})", largo * (n + 1) / 12)
        cuadro(240)
    hoja(fotos, salida / f"pelicula-{cual}.png", 8 if cual == "celular" else 4)
    ctx.close()
    return sel


def reposa(b, url, cual, sel, inf):
    """A cada altura espera a que lo que se mueve se quede quieto, y mira si acabó encima de un texto o si se perdió."""
    ctx = contexto(b, cual)
    pg = abrir(ctx, url)
    if not pg.evaluate(TAPA, sel):
        ctx.close()
        return
    tapados, inquietos, seguidas, perdidas = {}, set(), {}, set()
    y = -1
    while (ahora := pg.evaluate("scrollY")) != y:
        y = ahora
        antes, quietas = None, 0
        for _ in range(18):
            pg.wait_for_timeout(300)
            hay = pg.evaluate(TAPA, sel)
            quietas = quietas + 1 if antes and all(abs(a["x"] - h["x"]) + abs(a["y"] - h["y"]) < QUIETO_PX for a, h in zip(antes, hay)) else 0
            if quietas == 3:  # arriba de un rebote también se queda quieto un momento
                break
            antes = hay
        else:
            inquietos |= {h["que"] for h, a in zip(hay, antes) if abs(a["x"] - h["x"]) + abs(a["y"] - h["y"]) >= QUIETO_PX}
        for h in hay:
            if h["ve"] and h["tapa"]:
                tapados.setdefault((h["que"], h["tapa"][0]), y)
        pg.evaluate("scrollBy({top:innerHeight*.4,behavior:'instant'})")
        pg.wait_for_timeout(120)
    inf["errores"] += [f"{cual}: {q}, ya quieto, tapa «{t}» cuando la página está en {y}" for (q, t), y in list(tapados.items())[:5]]
    if inquietos:
        inf["avisos"].append(f"{cual}: {', '.join(sorted(inquietos))} no llega a quedarse quieto en cinco segundos; no pude medir si tapa un texto")
    ctx.close()


def distinta(a, z):
    """Cuánto cambió la escena, medido contra su propio contraste: en una oscura, un cambio que se ve son pocos valores."""
    from PIL import Image, ImageOps
    a, z = (x.resize((160, max(1, round(160 * x.height / x.width))), 4) for x in (a, z))
    junta = Image.new("RGB", (160, a.height * 2))
    junta.paste(a, (0, 0))
    junta.paste(z, (0, a.height))
    junta = ImageOps.autocontrast(junta, 2)
    return cambio(junta.crop((0, 0, 160, a.height)), junta.crop((0, a.height, 160, a.height * 2)))


def pegado(b, url, inf):
    """Un lienzo fijo que se ve igual una pantalla más abajo se siente como una calcomanía pegada al vidrio."""
    for cual in ("celular", "computadora"):
        ctx = contexto(b, cual)
        pg = abrir(ctx, url)
        fijo = pg.evaluate("()=>{const f=e=>{for(let p=e;p;p=p.parentElement)if(/fixed|sticky/.test(getComputedStyle(p).position))return true;return false};return [...document.querySelectorAll('canvas')].some(c=>{const r=c.getBoundingClientRect();return f(c)&&r.width*r.height>innerWidth*innerHeight*.3})}")
        if not fijo:
            ctx.close()
            continue
        pg.evaluate("c=>{const s=document.createElement('style');s.textContent=c;document.head.append(s)}", SIN_LETRA + " body *:not(canvas):not(:has(canvas)){visibility:hidden!important}")
        largo = pg.evaluate("document.documentElement.scrollHeight-innerHeight")
        n = max(1, min(6, round(largo / ANCHOS[cual][1])))
        fotos = []
        for k in range(n + 1):
            pg.evaluate("y=>scrollTo({top:y,behavior:'instant'})", largo * k / n)
            pg.wait_for_timeout(1100)
            fotos.append(imagen(pg.screenshot()))
        iguales = sum(distinta(a, z) < PEGADO for a, z in zip(fotos, fotos[1:]))
        if largo > ANCHOS[cual][1] * .6 and iguales * 2 > n:
            inf["errores"].append(f"{cual}: la escena se ve igual en {iguales} de {n} tramos al bajar. Está pegada a la pantalla: haz que viaje con la página, o que cambie la luz, el lugar o la cercanía")
        ctx.close()


def cerca(b, url, sel, salida):
    """Cada pieza a tres aumentos. El contraste a tope enseña rayas, cuadrículas y bordes que en otra pantalla sí se notan."""
    from PIL import Image, ImageOps
    ctx = b.new_context(viewport={"width": 1440, "height": 900}, device_scale_factor=3, service_workers="block")
    pg = abrir(ctx, url)
    hechas = []
    for n, e in enumerate(pg.query_selector_all(sel)[:6], 1):
        e.scroll_into_view_if_needed()
        pg.wait_for_timeout(1500)
        c = e.bounding_box()
        if not c or c["width"] < 4:
            continue
        lado = 460
        x = min(max(0, c["x"] + c["width"] / 2 - lado / 2), 1440 - lado) if c["width"] < 1400 else 1440 * .55
        y = min(max(0, c["y"] + c["height"] / 2 - lado / 2), 900 - lado)
        corte = {"x": x, "y": y, "width": lado, "height": lado}
        uno = imagen(pg.screenshot(clip=corte))
        pg.wait_for_timeout(500)
        dos = imagen(pg.screenshot(clip=corte))
        tope = ImageOps.autocontrast(ImageOps.equalize(uno), 1)
        im = Image.new("RGB", (uno.width * 3 + 24, uno.height), "#8a8a8a")
        for k, f in enumerate((uno, dos, tope)):
            im.paste(f, (k * (uno.width + 12), 0))
        im.resize((im.width // 2, im.height // 2)).save(salida / f"cerca-{n}.png")
        hechas.append(f"cerca-{n}.png")
    ctx.close()
    return hechas


def huella(html):
    """Huella de la página y de lo que tiene al lado, para saber si de verdad cambió."""
    h = hashlib.sha256()
    for r in sorted(p for p in html.parent.rglob("*") if p.is_file() and p.suffix.lower() in (".html", ".js", ".css", ".webp", ".png", ".jpg", ".svg", ".glsl")):
        if not any(x.startswith(".") for x in r.relative_to(html.parent).parts):
            h.update(r.relative_to(html.parent).as_posix().encode() + b"\0" + r.read_bytes())
    return h.hexdigest()[:16]


def anota(salida, html, cambie, inf):
    """Lleva las vueltas. Una vuelta es corregir y volver a mirar: cuenta si la página cambió y se dijo qué. La primera mirada no cuenta."""
    ruta = salida / "vueltas.json"
    try:
        vs = json.loads(ruta.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        vs = []
    ahora = huella(html)
    v = {"cuando": datetime.datetime.now().isoformat(timespec="minutes"), "huella": ahora, "cambie": (cambie or "").strip(), "por_corregir": len(inf["errores"])}
    if vs and vs[-1]["huella"] == ahora:
        v["cambie"] = v["cambie"] or vs[-1]["cambie"]
        vs[-1] = v
    else:
        if vs and not v["cambie"]:
            inf["errores"].append('la página cambió y no dijiste qué corregiste: repite con --cambie "…"')
        vs.append(v)
    ruta.write_text(json.dumps(vs, ensure_ascii=False, indent=1), encoding="utf-8")
    return sum(bool(x["cambie"]) for x in vs[1:])


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("pagina", help="el index.html o su carpeta")
    p.add_argument("--salida", required=True, help="carpeta para la película; usa siempre la misma para la misma página")
    p.add_argument("--pieza", action="append", default=[], help="selector de lo que se mueve o de lo principal; se puede repetir")
    p.add_argument("--cambie", help="qué corregiste desde la vuelta anterior")
    a = p.parse_args()
    html, salida = pagina(a.pagina), pathlib.Path(a.salida)
    if salida.resolve() == html.parent or html.parent in salida.resolve().parents:
        raise Fallo("pon --salida fuera de la carpeta de la página, o las capturas contarían como cambio")
    salida.mkdir(parents=True, exist_ok=True)
    inf = {"errores": [], "avisos": []}
    with servir(html) as url, chromium() as b:
        for cual in ("celular", "computadora"):
            sel = filma(b, url, cual, a.pieza, salida)
        for cual in ANCHOS:
            reposa(b, url, cual, sel, inf)
        pegado(b, url, inf)
        hechas = cerca(b, url, sel, salida)
    n = anota(salida, html, a.cambie, inf)
    for titulo, xs in (("Corrige", inf["errores"]), ("Mira", unicos(inf["avisos"]))):
        if xs:
            print(titulo + ":\n" + "\n".join(f"  - {x}" for x in xs))
    print((f"Vuelta {n}. " if n else "Primera mirada. ") + (f"Falta corregir y volver a mirar {VUELTAS - n} {'vez' if VUELTAS - n == 1 else 'veces'} como mínimo" if n < VUELTAS else "Ya van las que se piden como mínimo; sigue si algo todavía no te convence"))
    print(f"Abre en {salida}: pelicula-celular.png, pelicula-computadora.png" + "".join(f", {h}" for h in hechas))
    print("Busca: algo que se atraviesa, flota o se atora; una sombra que no calza; una línea recta donde no toca; rayas o cuadrícula en la tercera imagen; un salto entre dos cuadros")
    return 1 if inf["errores"] else 0


if __name__ == "__main__":
    salir(main)
