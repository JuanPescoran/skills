#!/usr/bin/env python3
"""Abre una página en celular, tableta y computadora, saca capturas y mide lo que a simple vista se escapa.

  python mirar.py pagina/index.html --salida capturas
  python mirar.py pagina/index.html --salida capturas --diseno diseno
  python mirar.py pagina/index.html --salida capturas --tocar "#regar"
  python mirar.py --comparar dir-1 dir-2 dir-3 --salida capturas

Con --diseno comprueba también todo lo que se decidió, y usa marca.json si está en esa carpeta. Con --comparar deja direcciones.png, con la primera pantalla de cada una lado a lado; también acepta imágenes.
Deja las capturas y medidas.json en --salida. Sale con 0 si no hay errores, con 1 si hay algo que corregir y con 2 si no pudo abrir la página.
Esto mira quieto. Para el movimiento, lo cercano y lo que tapa un texto al detenerse, corre pelicula.py.
marca.json: {"colores": ["#0E5E6F"], "letras": ["Nunito"], "propuestas": ["#123456"]}. Lo que esté en propuestas pasa, y se nombra aparte.
"""
import argparse
import colorsys
import io
import json
import pathlib
import re
import statistics

import diseno
from navegador import ANCHOS, PERMITE, Fallo, abrir, chromium, contexto, pagina, recorrer, salir, servir

CONTRASTE, CONTRASTE_GRANDE = 4.5, 3.0
CUADRO_MS = 33.5
DEDO_MIN, DEDO_COMODO = 24, 44

MEDIR = r"""(ancho)=>{
 const fuera=[],textos=[],dedos=[],R=e=>e.getBoundingClientRect();
 const ruta=e=>{let s=e.tagName.toLowerCase();if(e.id)return s+'#'+e.id;const c=(typeof e.className==='string'?e.className:e.className?.baseVal||'').trim().split(/\s+/)[0];return c?s+'.'+c:(e.parentElement&&e.parentElement!==document.body?ruta(e.parentElement)+' > '+s:s)};
 const visto=e=>{if(e.closest('[aria-hidden=true],script,style,noscript,template'))return false;if(!e.checkVisibility({opacityProperty:true,visibilityProperty:true}))return false;const c=getComputedStyle(e);return !(c.clipPath==='inset(50%)'||(c.position==='absolute'&&R(e).width<=1))};
 const recorta=(e,propia)=>{for(let p=propia?e:e.parentElement;p&&p!==document.documentElement;p=p.parentElement){const o=getComputedStyle(p);if(/hidden|clip|auto|scroll/.test(o.overflowX)&&p!==document.body)return p}return null};
 /* lo que de verdad asoma: una lista que se desliza por dentro o un texto recortado a dos líneas no pisa lo que tiene debajo */
 const asoma=(e,rs)=>{let v=rs.map(r=>[r.left,r.top,r.right,r.bottom]);for(let p=e;p&&p!==document.body&&p!==document.documentElement;p=p.parentElement){const o=getComputedStyle(p);if(o.overflowY==='visible'||o.display==='inline')continue;const c=R(p);v=v.map(x=>[x[0],Math.max(x[1],c.top),x[2],Math.min(x[3],c.bottom)])}return v.filter(x=>x[3]-x[1]>2).map(x=>[x[0]+scrollX,x[1]+scrollY,x[2]+scrollX,x[3]+scrollY])};
 const fijo=e=>{for(let p=e;p;p=p.parentElement){const q=getComputedStyle(p).position;if(q==='fixed'||q==='sticky')return true}return false};
 if(document.documentElement.scrollWidth>ancho+1)for(const e of document.body.querySelectorAll('*')){const r=R(e);if(r.width&&r.right>ancho+1&&!recorta(e)&&!fijo(e)&&!e.closest('[aria-hidden=true]'))fuera.push({que:ruta(e),hasta:Math.round(r.right)})}
 const w=document.createTreeWalker(document.body,NodeFilter.SHOW_TEXT);
 for(let n;n=w.nextNode();){const t=n.data.replace(/\s+/g,' ').trim(),e=n.parentElement;if(t.length<2||!e||!visto(e))continue;
  const g=document.createRange();g.selectNodeContents(n);const rs=[...g.getClientRects()].filter(r=>r.width>1&&r.height>1);if(!rs.length)continue;
  const c=getComputedStyle(e),p=recorta(e,true);let corte=null;
  const caja=p&&R(p);let op=1;for(let q=e;q;q=q.parentElement)op*=+getComputedStyle(q).opacity;
  for(const r of rs){if(!fijo(e)&&!p&&(r.left<-1||r.right>ancho+1))corte='se sale de la pantalla';
   if(caja&&!/auto|scroll/.test(getComputedStyle(p).overflowX)&&(r.left<caja.left-2||r.right>caja.right+2)&&r.left<caja.right&&r.right>caja.left)corte='lo corta '+ruta(p)}
  if(rs.every(r=>r.right<=-300||r.left>=ancho+300)&&/absolute|fixed/.test(c.position))continue;if(p&&getComputedStyle(p).textOverflow==='ellipsis')corte=null;
  textos.push({t:t.slice(0,60),que:ruta(e),rs:rs.slice(0,12).map(r=>[r.left+scrollX,r.top+scrollY,r.right+scrollX,r.bottom+scrollY]),ve:asoma(e,rs.slice(0,12)),px:parseFloat(c.fontSize),peso:+c.fontWeight||400,color:c.webkitTextFillColor||c.color,op,fijo:fijo(e),corte,recorte:!!p,apagado:!!e.closest('[disabled],[aria-disabled=true]')})}
 for(const e of document.querySelectorAll('a[href],button,input:not([type=hidden]),select,textarea,[role=button],[role=checkbox],[role=switch]')){if(!visto(e))continue;if(e.type==='range')continue;let r=R(e);const l=e.labels&&e.labels[0]&&R(e.labels[0]);if(l&&l.width*l.height>r.width*r.height)r=l;if(r.width<1)continue;
  const enlinea=e.tagName==='A'&&getComputedStyle(e).display==='inline'&&e.parentElement.textContent.trim().length>e.textContent.trim().length+12;
  dedos.push({que:ruta(e),t:(e.getAttribute('aria-label')||e.textContent||'').trim().slice(0,40),ancho:Math.round(r.width),alto:Math.round(r.height),enlinea,nombre:!!(e.getAttribute('aria-label')||e.textContent.trim()||e.title||(e.labels&&e.labels.length)||e.getAttribute('aria-labelledby')||e.querySelector('img[alt]:not([alt=""]),title'))})}
 const oc=[...document.querySelectorAll('[aria-hidden=true]')].filter(e=>e.checkVisibility()),mudos=oc.map(e=>(e.innerText||'').replace(/\s+/g,' ').trim()).filter(t=>t.length>12).map(t=>t.slice(0,40)),presos=oc.flatMap(e=>[...e.querySelectorAll('a[href],button,input,select,textarea')]).map(ruta);
 return {mudos,presos,fuera:fuera.slice(0,8),textos,dedos,alto:document.documentElement.scrollHeight,vp:!!document.querySelector('meta[name=viewport]'),titulo:document.title,idioma:document.documentElement.lang}}"""

VISIBLES = r"""()=>{const ts=[],w=document.createTreeWalker(document.body,NodeFilter.SHOW_TEXT),cv=document.createElement('canvas');cv.width=cv.height=1;const x=cv.getContext('2d',{willReadFrequently:true});
 const rgba=v=>{x.clearRect(0,0,1,1);x.fillStyle='#000';x.fillStyle=v;x.fillRect(0,0,1,1);const d=x.getImageData(0,0,1,1).data;return [d[0],d[1],d[2],d[3]/255]};let i=0;
 for(let n;n=w.nextNode();i++){const e=n.parentElement,t=n.data.replace(/\s+/g,' ').trim();if(t.length<2||!e||e.closest('[aria-hidden=true],[disabled],[aria-disabled=true],script,style')||!e.checkVisibility({opacityProperty:true,visibilityProperty:true}))continue;
  const g=document.createRange();g.selectNodeContents(n);const rs=[...g.getClientRects()].filter(r=>r.width>3&&r.height>3&&r.top>=0&&r.bottom<=innerHeight&&r.left>=0&&r.right<=innerWidth);if(!rs.length)continue;
  const libre=rs.filter(r=>[[.04,.5],[.5,.12],[.5,.5],[.5,.88],[.96,.5]].every(([k,l])=>{const z=document.elementFromPoint(r.left+r.width*k,r.top+r.height*l);return !z||z===e||z.contains(e)||e.contains(z)||(z.tagName!=='IMG'&&!z.closest('a,button')&&(()=>{for(let q=z;q&&!q.contains(e);q=q.parentElement){const k=getComputedStyle(q);if(k.backgroundColor!=='rgba(0, 0, 0, 0)'||k.backgroundImage!=='none'||k.backdropFilter!=='none')return false}return true})())}));
  const c=getComputedStyle(e);let op=1;for(let q=e;q;q=q.parentElement)op*=+getComputedStyle(q).opacity;const v=e instanceof SVGElement?c.fill:(c.webkitTextFillColor||c.color),caja=r=>[r.left,r.top,r.right,r.bottom];
  ts.push({i,t:t.slice(0,60),todos:rs.slice(0,10).map(caja),rs:libre.slice(0,10).map(caja),px:parseFloat(c.fontSize),peso:+c.fontWeight||400,color:rgba(v),op,contorno:parseFloat(c.webkitTextStrokeWidth)>0||(c.textShadow!=='none'&&/ 0px 0px 0px| [-\d.]+px [-\d.]+px 0px/.test(c.textShadow))})}
 return ts}"""
SIN_LETRA = "*{color:transparent!important;-webkit-text-fill-color:transparent!important;text-shadow:none!important;caret-color:transparent!important;transition:none!important}svg text{fill:transparent!important;stroke:none!important}"

# Dorado metálico: un degradado con dos tonos dorados o más, de claro a oscuro. Caja: un bloque de texto con fondo propio encima de un lienzo o una foto grande.
ADORNO = r"""()=>{const cv=document.createElement('canvas');cv.width=cv.height=1;const x=cv.getContext('2d',{willReadFrequently:true}),oro=[],cajas=[];
 const rgba=v=>{x.clearRect(0,0,1,1);x.fillStyle='#000';x.fillStyle=v;x.fillRect(0,0,1,1);const d=x.getImageData(0,0,1,1).data;return [d[0],d[1],d[2],d[3]/255]};
 const dorado=([r,g,b])=>{const M=Math.max(r,g,b),m=Math.min(r,g,b);if(M-m<40||M!==r||b!==m)return null;const h=60*(g-b)/(M-m);return h>=34&&h<=56?M:null}; /* la madera cae por debajo de 34 */
 const que=e=>e.tagName.toLowerCase()+(e.id?'#'+e.id:(typeof e.className==='string'&&e.className?'.'+e.className.trim().split(/\s+/)[0]:''));
 const esc=[...document.querySelectorAll('canvas,video,img')].map(e=>({e,r:e.getBoundingClientRect(),f:getComputedStyle(e).position==='fixed'||!!e.closest('[data-escena]')})).filter(o=>o.r.width*o.r.height>innerWidth*innerHeight*.45);
 for(const e of document.querySelectorAll('body *')){if(!e.checkVisibility()||e.closest('svg,script,style'))continue;const c=getComputedStyle(e),r=e.getBoundingClientRect(),n=(c.backgroundImage.match(/(?:rgba?|hsla?|oklch|oklab|lab|lch|color)\([^()]*\)|#[0-9a-f]{3,8}/gi)||[]).map(rgba).filter(v=>v[3]>.4).map(dorado).filter(v=>v!==null);
  if(/gradient/.test(c.backgroundImage)&&n.length>1&&Math.max(...n)-Math.min(...n)>38&&r.width*r.height<innerWidth*innerHeight*.6)oro.push(que(e));
  if(!esc.length||e.matches('a,button,input,select,textarea,label,summary,dialog,body,main,section,header,footer,nav')||e.closest('dialog,button,a'))continue;
  const opaco=rgba(c.backgroundColor)[3]>.35||c.backdropFilter!=='none'||(/gradient/.test(c.backgroundImage)&&(c.boxShadow!=='none'||parseFloat(c.borderTopWidth)>0));
  if(!opaco||(e.innerText||'').trim().length<24||r.width<120||r.height<60||r.width>innerWidth*.98)continue;
  if(esc.some(o=>!e.contains(o.e)&&!o.e.contains(e)&&(o.f||(r.left<o.r.right&&r.right>o.r.left&&r.top<o.r.bottom&&r.bottom>o.r.top))))cajas.push([que(e),(e.innerText||'').trim().replace(/\s+/g,' ').slice(0,34)])}
 return {oro:[...new Set(oro)],cajas}}"""

ESTILOS = r"""()=>{const cv=document.createElement('canvas');cv.width=cv.height=1;const x=cv.getContext('2d',{willReadFrequently:true}),col={},let_={};
 const rgb=v=>{x.clearRect(0,0,1,1);x.fillStyle='#000';x.fillStyle=v;x.fillRect(0,0,1,1);const d=x.getImageData(0,0,1,1).data;if(d[3]<8)return null;const f=255/d[3];return '#'+[0,1,2].map(i=>Math.min(255,Math.round(d[i]*(d[3]<255?1:1))).toString(16).padStart(2,'0')).join('')};
 const suma=(v,e,p)=>{if(!v||v==='none'||/^url|^context/.test(v))return;const h=rgb(v);if(!h)return;(col[h]??={veces:0,donde:e.tagName.toLowerCase()+(e.id?'#'+e.id:(typeof e.className==='string'&&e.className?'.'+e.className.trim().split(/\s+/)[0]:'')),prop:p}).veces++};
 for(const e of document.querySelectorAll('html,body,body *')){if(!e.checkVisibility()||e.closest('script,style,defs'))continue;const c=getComputedStyle(e),svg=e instanceof SVGElement;
  for(const q of ['::before','::after']){const k=getComputedStyle(e,q);if(k.content!=='none'&&k.content!=='normal'&&k.display!=='none'){suma(k.backgroundColor,e,q);if(!/^(""|'')$/.test(k.content))suma(k.color,e,q)}}
  if([...e.childNodes].some(n=>n.nodeType===3&&n.data.trim())){if(!svg)suma(c.color,e,'letra');const f=c.fontFamily.split(',')[0].replace(/["']/g,'').trim();(let_[f]??={veces:0,ejemplo:e.textContent.trim().slice(0,30)}).veces++}
  suma(c.backgroundColor,e,'fondo');for(const l of ['Top','Right','Bottom','Left'])if(parseFloat(c[`border${l}Width`])>0)suma(c[`border${l}Color`],e,'borde');
  if(svg&&/path|rect|circle|ellipse|polygon|text|line|polyline/.test(e.tagName)){suma(c.fill,e,'relleno');if(c.stroke!=='none')suma(c.stroke,e,'trazo')}
  for(const m of (c.backgroundImage+' '+c.boxShadow).matchAll(/(?:rgba?|hsla?|oklch|oklab|lab|lch|color)\([^()]*\)|#[0-9a-f]{3,8}/gi))suma(m[0],e,'degradado o sombra')}

 const mide=f=>{x.font='72px '+f;return x.measureText('mmmwwwiiillgW0Ñ@').width},falta=Object.keys(let_).filter(f=>!/^(serif|sans-serif|monospace|cursive|fantasy|system-ui|ui-.*)$/.test(f)&&['monospace','serif'].every(g=>mide(`"${f}",${g}`)===mide(g)));
 return {colores:col,letras:let_,falta,lienzo:!!document.querySelector('canvas')}}"""


def imagen(datos):
    from PIL import Image
    return Image.open(io.BytesIO(datos)).convert("RGB")


def luz(c):
    f = [v / 12.92 if v <= .04045 else ((v + .055) / 1.055) ** 2.4 for v in (x / 255 for x in c)]
    return .2126 * f[0] + .7152 * f[1] + .0722 * f[2]


def razon(a, b):
    x, y = sorted((luz(a), luz(b)), reverse=True)
    return (x + .05) / (y + .05)


def hexa(t):
    m = re.fullmatch(r"#?([0-9a-fA-F]{3}|[0-9a-fA-F]{6})", str(t).strip())
    if not m:
        raise Fallo(f"«{t}» no es un color; escríbelo como #0E5E6F")
    h = m[1] if len(m[1]) == 6 else "".join(c * 2 for c in m[1])
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def cambio(a, b):
    """Qué parte de la imagen cambió, de 0 a 1."""
    from PIL import ImageChops
    a, b = (x.resize((120, max(1, round(120 * x.height / x.width))), 4) for x in (a, b))  # así el grano no cuenta como cambio
    d = ImageChops.difference(a, b).convert("L").point(lambda v: 255 if v > 9 else 0)
    return d.histogram()[255] / (d.width * d.height)


def dominante(im):
    """El color que más ocupa y qué parte cubre, juntando los que se parecen."""
    chica = im.resize((90, max(1, round(90 * im.height / im.width)))).quantize(24)
    veces, n = max(chica.getcolors())
    p = chica.getpalette()[n * 3:n * 3 + 3]
    return veces / (chica.width * chica.height), "#%02x%02x%02x" % tuple(p)


def encimados(textos):
    malos = []
    ts = [t for t in textos if not t["fijo"]]
    for i, a in enumerate(ts):
        for b in ts[i + 1:]:
            for x in a["ve"]:
                for y in b["ve"]:
                    w, h = min(x[2], y[2]) - max(x[0], y[0]), min(x[3], y[3]) - max(x[1], y[1])
                    menor = min((x[2] - x[0]) * (x[3] - x[1]), (y[2] - y[0]) * (y[3] - y[1]))
                    if w > 3 and h > .35 * min(a["px"], b["px"]) and w * h > .12 * menor:
                        malos.append(f"«{a['t'][:30]}» y «{b['t'][:30]}»")
                        break
                else:
                    continue
                break
    return malos


def contraste(im, textos, escala):
    """im es la pantalla sin letra: lo que hay detrás de verdad, sea foto, degradado o lienzo."""
    malos = {}
    for t in textos:
        n = t["color"]
        if n[3] < .02 or t["contorno"]:  # con contorno o relleno de degradado, el color solo no dice si se lee
            continue
        alfa, peor = n[3] * t["op"], None
        for r in t["rs"]:
            x0, y0, x1, y1 = (round(v * escala) for v in r)
            if x1 - x0 < 2 or y1 - y0 < 2 or x0 < 0 or y0 < 0 or x1 > im.width or y1 > im.height:
                continue
            crudo = im.crop((x0, y0, x1, y1)).resize((24, 6)).tobytes()
            puntos = sorted((crudo[k:k + 3] for k in range(0, len(crudo), 3)), key=luz)
            for fondo in (puntos[len(puntos) // 10], puntos[-len(puntos) // 10]):
                c = razon([n[k] * alfa + fondo[k] * (1 - alfa) for k in range(3)], fondo)
                peor = c if peor is None else min(peor, c)
        pide = CONTRASTE_GRANDE if t["px"] >= 24 or (t["px"] >= 18.5 and t["peso"] >= 700) else CONTRASTE
        if peor is not None and peor < pide:
            malos[t["i"]] = (peor, pide, t["t"])
    return malos


def hoja(pasos, ruta, columnas=6):
    """Junta las pantallas en el orden en que se ven al bajar. Una captura entera miente cuando algo está fijo."""
    from PIL import Image
    a, h = pasos[0].size
    filas = -(-len(pasos) // columnas)
    im = Image.new("RGB", (min(len(pasos), columnas) * (a + 12) - 12, filas * (h + 12) - 12), "#8a8a8a")
    for n, x in enumerate(pasos):
        im.paste(x, ((n % columnas) * (a + 12), (n // columnas) * (h + 12)))
    im.save(ruta)


def se_ve(con, sin, textos, escala):
    """Qué textos cambian la imagen: los que no, están tapados o tienen el color del fondo, lo diga el CSS como lo diga."""
    from PIL import ImageChops
    d, vistos = ImageChops.difference(con, sin).convert("L"), set()
    for t in textos:
        if any(d.crop(tuple(round(v * escala) for v in r)).getextrema()[1] > 24 for r in t["todos"]):
            vistos.add(t["i"])
    return vistos


def hueco(im):
    """El rectángulo más grande de un solo color parejo, como parte de la pantalla, y dónde está."""
    n, m = 24, max(8, round(24 * im.height / im.width))
    chica = im.resize((n * 4, m * 4))
    fondo = tuple(int(dominante(im)[1][k:k + 2], 16) for k in (1, 3, 5))
    libre = [[all(all(abs(v - f) <= 5 for v, f in zip(chica.getpixel((x * 4 + i, y * 4 + j)), fondo)) for i in range(4) for j in range(4)) for x in range(n)] for y in range(m)]
    alto, mejor = [0] * n, (0, "")
    for y in range(m):
        alto = [a + 1 if libre[y][x] else 0 for x, a in enumerate(alto)]
        for x in range(n):
            tope = alto[x]
            for ancho in range(1, n - x + 1):
                tope = min(tope, alto[x + ancho - 1])
                if tope < m * .35 or tope * ancho <= mejor[0]:
                    continue
                cx, cy = x + ancho / 2, y - tope / 2 + 1
                mejor = (tope * ancho, ("arriba" if cy < m * .4 else "abajo" if cy > m * .6 else "al medio") + (" a la izquierda" if cx < n * .4 else " a la derecha" if cx > n * .6 else ""))
    return mejor[0] / (n * m), mejor[1]


def unicos(xs, tope=8):
    vistos = list(dict.fromkeys(xs))
    return vistos[:tope] + ([f"y {len(vistos) - tope} más"] if len(vistos) > tope else [])


def mirar_ancho(b, url, cual, salida, inf):
    ancho, alto = ANCHOS[cual]
    ctx = contexto(b, cual)
    ajenos, js = set(), []
    pg = abrir(ctx, url, ajenos, js)
    nombre = cual.replace(" ", "-")
    pg.screenshot(path=str(salida / f"{nombre}-inicio.png"))
    recorrer(pg)
    d = pg.evaluate(MEDIR, ancho)
    escala = 2 if cual.startswith("celular") else 1
    err, avi = inf["errores"], inf["avisos"]
    if cual == "celular":
        err += [f"la página dio un error; lo que va entre comillas lo escribió ella: «{x[:140]}»" for x in unicos(js, 5)]
        if ajenos:
            (avi if PERMITE["internet"] else err).append("sin internet le falta lo que pide a: " + ", ".join(sorted({u.split('/')[2] for u in ajenos})))
        if not d["vp"]:
            err.append("falta <meta name=\"viewport\">: el celular la muestra achicada")
        if not d["idioma"]:
            avi.append("falta lang en <html>: el lector de pantalla no sabe en qué idioma leer")
        cubre, color = dominante(imagen((salida / "celular-inicio.png").read_bytes()))
        inf["primera_pantalla"] = {"color_que_mas_ocupa": color, "parte": round(cubre, 2)}
    err += [f"{cual}: {x['que']} llega a {x['hasta']} y la pantalla mide {ancho}" for x in d["fuera"][:4]]
    if (real := pg.evaluate("Math.max(innerWidth,document.documentElement.scrollWidth)")) > ancho + 1:
        err.append(f"{cual}: la página se ensanchó a {real} y la pantalla mide {ancho}: en un teléfono se ve achicada. Algo absoluto o girado se sale; ponle overflow-x:clip a lo que lo contiene")
    err += [f"{cual}: texto cortado, «{t['t'][:40]}», {t['corte']}" for t in d["textos"] if t["corte"]][:6]
    err += [f"{cual}: textos encimados, {x}" for x in unicos(encimados(d["textos"]), 5)]
    if d["mudos"]:
        avi.append(f"{cual}: hay texto con aria-hidden, que no medí porque se supone adorno: «{'», «'.join(d['mudos'][:3])}». Si hay que leerlo, quítaselo")
    err += [f"{cual}: {x} está dentro de aria-hidden: con teclado se llega y no dice qué es" for x in unicos(d["presos"], 3)]
    if cual != "tableta":
        ad = pg.evaluate(ADORNO)
        if ad["oro"]:
            (avi if inf.get("con_marca") else err).append(f"{cual}: dorado metálico en " + ", ".join(ad["oro"][:4]) + ". Abarata: usa un color liso de la escena")
        if ad["cajas"]:
            (avi if inf.get("con_marca") else err).append(f"{cual}: texto en una caja encima de la escena, " + ", ".join(f"{q} «{t}»" for q, t in ad["cajas"][:3]) + ". Ponlo directo sobre una zona tranquila")
    pasos, vacias, huecos, estuvo, vistos, bajos, entero = [], [], [], {}, set(), {}, {}
    for n in range(40):
        pg.evaluate("n=>scrollTo({top:n*innerHeight*.9,behavior:'instant'})", n)
        pg.wait_for_timeout(260)
        fin = pg.evaluate("scrollY+innerHeight>=document.documentElement.scrollHeight-2")
        im, visibles = imagen(pg.screenshot()), pg.evaluate(VISIBLES)
        pasos.append(im.resize((im.width // escala // (1 if escala == 2 else 3), im.height // escala // (1 if escala == 2 else 3))))
        if dominante(im)[0] > .985:
            vacias.append(n + 1)
        elif (h := hueco(im))[0] > .22:
            huecos.append((h[0], n + 1, h[1]))
        pg.evaluate("c=>{const s=document.createElement('style');s.id='__sin';s.textContent=c;document.head.append(s)}", SIN_LETRA)
        sin = imagen(pg.screenshot())
        pg.evaluate("document.getElementById('__sin').remove()")
        estuvo.update({x["i"]: x["t"] for x in visibles})
        vistos |= se_ve(im, sin, visibles, escala)
        for x in visibles:  # lo que está apareciendo todavía no se lee: cuenta cuando ya está entero
            if x["op"] > entero.get(x["i"], 0) + .05:
                entero[x["i"]] = x["op"]
                bajos.pop(x["i"], None)
        for i, x in contraste(sin, [x for x in visibles if x["op"] >= entero[x["i"]] - .05], escala).items():
            bajos[i] = min(x, bajos.get(i, x))
        if fin:
            break
    hoja(pasos, salida / f"{nombre}-pasos.png")
    if vacias:
        err.append(f"{cual}: la pantalla {', '.join(map(str, vacias[:6]))} de {len(pasos)} se ve vacía; mira si algo espera el scroll y no apareció")
    for h, n, donde in sorted(huecos, reverse=True)[:2]:
        avi.append(f"{cual}: en la pantalla {n} hay un hueco de color parejo {donde}, el {h:.0%} de lo que se ve. Si no descansa la vista a propósito, recompón esa parte")
    err += [f"{cual}: «{x[:40]}» no se ve en ningún punto: algo lo tapa o tiene el color del fondo" for i, x in estuvo.items() if i not in vistos][:5]
    bajos = {i: x for i, x in bajos.items() if i in vistos}
    err += [f"{cual}: contraste, «{x[:40]}» tiene {h:.2f} a 1 y necesita {p:g}" for h, p, x in list(bajos.values())[:6]]
    if len(bajos) > 6:
        err.append(f"{cual}: contraste, y {len(bajos) - 6} textos más")
    if cual == "celular":
        err += [f"celular: {x['que']} «{x['t']}» mide {x['ancho']}×{x['alto']}; con menos de {DEDO_MIN} no se acierta" for x in d["dedos"] if not x["enlinea"] and min(x["ancho"], x["alto"]) < DEDO_MIN][:5]
        chicos = [f"{x['que']} {x['ancho']}×{x['alto']}" for x in d["dedos"] if not x["enlinea"] and DEDO_MIN <= min(x["ancho"], x["alto"]) < DEDO_COMODO]
        if chicos:
            avi.append(f"celular: se toca mejor desde {DEDO_COMODO}: " + ", ".join(unicos(chicos, 4)))
        err += [f"celular: {x['que']} no tiene nombre para el lector de pantalla; ponle aria-label" for x in d["dedos"] if not x["nombre"]][:4]
        letra = [f"«{t['t'][:24]}» {t['px']:g}px" for t in d["textos"] if t["px"] < 12]
        if letra:
            avi.append("celular: letra de menos de 12: " + ", ".join(unicos(letra, 4)))
    inf["letra_mayor"][cual] = [(t["px"], t["t"][:30]) for t in d["textos"] if len(re.findall(r"[^\W\d_]", t["t"])) > 3] or [(0, "")]
    inf["largo"][cual] = f"{d['alto'] / alto:.1f} pantallas"
    inf["textos"][cual] = [t["t"] for t in d["textos"]][:40]
    ctx.close()


CAMPO = r"""()=>{const c=[...document.querySelectorAll('textarea,input:not([type]),input[type=text],input[type=email],input[type=search],input[type=tel]')].find(e=>!e.disabled&&!e.closest('[aria-hidden=true]')&&e.checkVisibility({opacityProperty:true,visibilityProperty:true}));if(!c)return null;c.focus({preventScroll:true});return (c.getAttribute('aria-label')||c.placeholder||c.name||c.tagName).slice(0,40)}"""
ESCRIBE = r"""()=>{const c=document.activeElement;c.scrollIntoView({block:'nearest',behavior:'instant'});const r=c.getBoundingClientRect(),z=document.elementFromPoint(r.left+Math.min(30,r.width/2),r.top+Math.min(14,r.height/2));return {arriba:r.top,abajo:r.top+Math.min(r.height,34),alto:innerHeight,tapa:z&&z!==c&&!c.contains(z)&&!z.contains(c)?z.tagName.toLowerCase()+(z.id?'#'+z.id:''):null}}"""


def teclado(b, url, salida, inf):
    """Con el teclado abierto queda media pantalla. Si hay un campo, mira que se vea lo que se escribe."""
    ctx = contexto(b, "celular")
    pg = abrir(ctx, url)
    if campo := pg.evaluate(CAMPO):
        pg.set_viewport_size({"width": 360, "height": 420})
        pg.wait_for_timeout(700)
        r = pg.evaluate(ESCRIBE)
        pg.screenshot(path=str(salida / "celular-escribiendo.png"))
        if r["arriba"] < -2 or r["abajo"] > r["alto"] + 2 or r["tapa"]:
            inf["errores"].append(f"celular: con el teclado abierto no se ve el campo «{campo}»" + (f", lo tapa {r['tapa']}" if r["tapa"] else "") + ". Mira celular-escribiendo.png")
    ctx.close()


ALCANZA = r"""()=>{const mal=[];for(const e of [...document.querySelectorAll('a[href],button,input:not([type=hidden]),select,textarea,summary')].slice(0,60)){if(e.closest('[aria-hidden=true],[disabled]')||!e.checkVisibility({opacityProperty:true,visibilityProperty:true}))continue;
  e.scrollIntoView({block:'center',behavior:'instant'});const r=e.getBoundingClientRect();if(r.width<2||r.right<0||r.left>innerWidth)continue;
  const z=document.elementFromPoint(r.left+r.width/2,r.top+r.height/2);if(z&&z!==e&&!e.contains(z)&&!z.contains(e)&&!(z.closest('label')?.control===e))mal.push([e.tagName.toLowerCase()+(e.id?'#'+e.id:''),(e.getAttribute('aria-label')||e.textContent||'').trim().slice(0,30),z.tagName.toLowerCase()+(z.id?'#'+z.id:'')])}
 scrollTo({top:0,behavior:'instant'});return mal}"""
VIGILA = "()=>{window.__m=0;new MutationObserver(m=>window.__m+=m.length).observe(document.documentElement,{subtree:true,childList:true,attributes:true,characterData:true})}"


def tocar(b, url, salida, inf, selector):
    ctx = contexto(b, "celular")
    pg = abrir(ctx, url)
    inf["errores"] += [f"celular: {que} «{dice}» no se puede tocar: encima está {z}" for que, dice, z in pg.evaluate(ALCANZA)][:5]
    pg.wait_for_timeout(300)
    pg.evaluate(VIGILA)
    toque = ctx.new_cdp_session(pg)
    sel = selector or "button:not([disabled]),[role=button],[role=checkbox],[role=switch],input[type=checkbox],summary,canvas,[data-toca],[data-pieza]"
    probados = []
    for e in pg.query_selector_all(sel)[:8]:
        if not e.is_visible() or e.evaluate("e=>e.tagName==='CANVAS'&&getComputedStyle(e).pointerEvents==='none'"):  # adorno: el toque lo recibe otra cosa
            continue
        e.scroll_into_view_if_needed()
        pg.wait_for_timeout(350)
        lienzo = e.evaluate("e=>e.tagName==='CANVAS'")
        nombre = e.evaluate("e=>e.tagName.toLowerCase()+(e.id?'#'+e.id:'')+' '+(e.getAttribute('aria-label')||e.textContent||'').trim().slice(0,30)").strip()
        a, m0 = pg.screenshot(), pg.evaluate("__m")
        pg.wait_for_timeout(450)
        antes, m1 = pg.screenshot(), pg.evaluate("__m")
        try:
            if lienzo:
                c = e.bounding_box()
                arriba, abajo = max(0, c["y"]), min(ANCHOS["celular"][1], c["y"] + c["height"])
                x, y = c["x"] + c["width"] * .3, arriba + (abajo - arriba) * .3
                pg.touchscreen.tap(c["x"] + c["width"] * .62, y)
                for n, paso in enumerate(["touchStart", *["touchMove"] * 8]):  # y un arrastre de lado a lado, que también cuenta
                    toque.send("Input.dispatchTouchEvent", {"type": paso, "touchPoints": [{"x": x + n * c["width"] * .05, "y": y + n * 3}]})
                    pg.wait_for_timeout(30)
                toque.send("Input.dispatchTouchEvent", {"type": "touchEnd", "touchPoints": []})
            else:
                e.tap(timeout=1500)
        except Exception:
            continue
        pg.wait_for_timeout(450)
        if not pg.url.startswith(url.rsplit("/", 1)[0]):
            break
        despues, m2 = pg.screenshot(), pg.evaluate("__m")
        solo, total = cambio(imagen(a), imagen(antes)), cambio(imagen(antes), imagen(despues))
        probados.append({"que": nombre, "cambia": round(total, 4), "ya_se_movia": round(solo, 4), "responde": total - solo > .0012 or (m2 - m1 > m1 - m0 and not lienzo), "duda": solo > .02})
        if len(probados) == 1 or total - solo > max(p["cambia"] - p["ya_se_movia"] for p in probados[:-1]):
            (salida / "celular-antes-de-tocar.png").write_bytes(antes)
            (salida / "celular-tocado.png").write_bytes(despues)
    inf["al_tocar"] = probados
    muertos = [p["que"] for p in probados if not p["responde"] and not p["duda"]]
    dudas = [p["que"] for p in probados if not p["responde"] and p["duda"]]
    if not probados:
        inf["errores"].append("celular: no encontré nada que responda al dedo" + (f" en {selector}" if selector else "; si es otra cosa, dila con --tocar"))
    if muertos:
        inf["errores"].append("celular: toqué " + ", ".join(muertos[:4]) + " y no se vio ningún cambio")
    if dudas:
        inf["avisos"].append("celular: toqué " + ", ".join(dudas[:4]) + " y no lo puedo asegurar, porque la pantalla se mueve sola. Compara celular-antes-de-tocar.png con celular-tocado.png")
    ctx.close()


def cuadros(b, url=None):
    """Baja la página con el procesador 4 veces más lento y devuelve cuánto tardó cada cuadro. Sin url usa una página casi vacía, de referencia."""
    ctx = contexto(b, "celular")
    if url:
        pg = abrir(ctx, url)
    else:
        pg = ctx.new_page()
        pg.set_content("""<body style="margin:0;height:6000px"><canvas style="position:fixed;inset:0;width:100%;height:100%" width="720" height="1600"></canvas><script>
const c=document.querySelector('canvas').getContext('webgl2');if(c){const s=(t,x)=>{const o=c.createShader(t);c.shaderSource(o,'#version 300 es\\nprecision highp float;'+x);c.compileShader(o);return o},g=c.createProgram();
c.attachShader(g,s(c.VERTEX_SHADER,'void main(){gl_Position=vec4(vec2(gl_VertexID&1,gl_VertexID>>1)*4.-1.,0,1);}'));c.attachShader(g,s(c.FRAGMENT_SHADER,'uniform float t;out vec4 o;void main(){o=vec4(.5+.5*sin(gl_FragCoord.xyx*.01+t),1);}'));
c.linkProgram(g);c.useProgram(g);const u=c.getUniformLocation(g,'t');(function f(n){c.uniform1f(u,n/1e3);c.drawArrays(4,0,3);requestAnimationFrame(f)})(0)}</script>""")
    ctx.new_cdp_session(pg).send("Emulation.setCPUThrottlingRate", {"rate": 4})
    pg.evaluate("()=>{window.__c=[];let p=performance.now();requestAnimationFrame(function f(n){__c.push(n-p);p=n;requestAnimationFrame(f)})}")
    for _ in range(14 if url else 5):
        pg.evaluate("scrollBy({top:innerHeight*.35,behavior:'smooth'})")
        pg.wait_for_timeout(170)
    c = sorted(pg.evaluate("__c.slice(2)"))
    ctx.close()
    return c if len(c) >= 5 else c + [1000.0]


def fluidez(b, url, inf):
    c = cuadros(b, url)
    if statistics.median(c) > CUADRO_MS:
        c = min(c, cuadros(b, url), key=statistics.median)
    med, vacia = statistics.median(c), statistics.median(cuadros(b))
    inf["fluidez"] = {"mitad_de_los_cuadros_ms": round(med, 1), "peor_de_cada_20_ms": round(c[int(len(c) * .95) - 1], 1), "cuadros": len(c), "referencia_ms": round(vacia, 1),
                      "como": "celular simulado: procesador 4 veces más lento y dibujo sin tarjeta gráfica. En un 3D pesado sale peor que en uno real"}
    if med > CUADRO_MS and vacia > 20:
        inf["avisos"].append(f"celular lento: salió {med:.0f} ms, pero una página casi vacía también va lenta aquí ({vacia:.0f} ms). El equipo está ocupado: repite la medida más tarde")
    elif med > CUADRO_MS:
        inf["errores"].append(f"celular lento: la mitad de los cuadros tarda {med:.0f} ms y el límite es 33, que son 30 por segundo")


def quieto(b, url, salida, inf):
    ctx = contexto(b, "celular", quieto=True)
    pg = abrir(ctx, url)
    pg.wait_for_timeout(800)
    a = imagen(pg.screenshot())
    pg.wait_for_timeout(900)
    datos = pg.screenshot()
    parte = cambio(a, imagen(datos))
    sigue = pg.evaluate("document.getAnimations().filter(a=>a.playState==='running'&&!a.timeline?.source&&a.effect?.getComputedTiming().iterations===Infinity&&a.effect.target?.checkVisibility?.()).map(a=>a.effect.target.tagName.toLowerCase()+(a.effect.target.id?'#'+a.effect.target.id:typeof a.effect.target.className==='string'&&a.effect.target.className?'.'+a.effect.target.className.split(' ')[0]:''))")
    (salida / "celular-sin-movimiento.png").write_bytes(datos)
    if parte > .002 or sigue:
        inf["errores"].append(f"con «menos movimiento» activado, {parte:.0%} de la primera pantalla se sigue moviendo" + (": " + ", ".join(unicos(sigue, 4)) if sigue else ""))
    if dominante(imagen(datos))[0] > .985:
        inf["errores"].append("con «menos movimiento» activado, la primera pantalla sale vacía")
    ctx.close()


def marca(b, url, m, inf):
    ctx = contexto(b, "celular")
    pg = abrir(ctx, url)
    recorrer(pg)
    d = pg.evaluate(ESTILOS)
    pinta = [c.bounding_box() for c in pg.query_selector_all("canvas") if c.is_visible()] if d["lienzo"] else []
    foto = imagen(pg.screenshot())
    ctx.close()
    de_marca, prop = [hexa(c) for c in m.get("colores", [])], [hexa(c) for c in m.get("propuestas", []) if str(c).startswith("#")]
    cerca = lambda c, xs: any(max(abs(c[i] - x[i]) for i in range(3)) <= 6 for x in xs)
    ajenos, usadas = [], []
    for h, x in sorted(d["colores"].items(), key=lambda k: -k[1]["veces"]):
        c = hexa(h)
        if cerca(c, de_marca):
            continue
        (usadas if cerca(c, prop) else ajenos).append(f"{h} ({x['prop']}, {x['donde']})")
    letras = {str(x).lower() for x in [*m.get("letras", []), *[p for p in m.get("propuestas", []) if not str(p).startswith("#")]]}
    otras = [f"{f} («{x['ejemplo']}»)" for f, x in d["letras"].items() if letras and f.lower() not in letras]
    sin_archivo = [f for f in d["falta"] if f.lower() in {str(x).lower() for x in m.get("letras", [])}]
    if sin_archivo:
        inf["errores"].append(f"marca: la página pide {', '.join(sin_archivo)}, pero no la carga y se ve otra letra. Incrusta el archivo")
    tono = lambda c: colorsys.rgb_to_hsv(*(v / 255 for v in c))
    suyos = [tono(c)[0] for c in [*de_marca, *prop] if tono(c)[1] > .15]
    lejos = {}
    for k in pinta:
        r = tuple(round(2 * v) for v in (max(0, k["x"]), max(0, k["y"]), min(360, k["x"] + k["width"]), min(800, k["y"] + k["height"])))
        if r[2] - r[0] < 8 or r[3] - r[1] < 8:
            continue
        chica = foto.crop(r).resize((60, 60)).quantize(10)
        p = chica.getpalette()
        for veces, n in chica.getcolors():
            c = p[n * 3:n * 3 + 3]
            h, s, v = tono(c)
            if veces > 110 and s > .3 and v > .2 and all(min(abs(h - x), 1 - abs(h - x)) > .07 for x in suyos):
                lejos["#%02x%02x%02x" % tuple(c)] = veces / 3600
    if lejos:
        inf["avisos"].append("marca: el lienzo pinta con tonos que no son del cliente: " + ", ".join(f"{h} ({v:.0%})" for h, v in sorted(lejos.items(), key=lambda x: -x[1])[:4]) + ". Si es la luz, dilo; si no, cámbialos")
    inf["marca"] = {"colores_fuera": ajenos, "propuestas_en_uso": usadas, "letras_fuera": otras}
    if ajenos:
        inf["errores"].append(f"marca: {len(ajenos)} colores no son del cliente: " + ", ".join(ajenos[:6]) + ". Cámbialos, o anótalos en propuestas y dilos")
    if otras:
        inf["errores"].append("marca: letra que no es del cliente: " + ", ".join(otras[:4]))
    if usadas:
        inf["avisos"].append("marca: colores que propones tú; nómbralos al entregar: " + ", ".join(usadas[:6]))


def comparar(b, cosas, salida):
    """Pone la primera pantalla de cada dirección, celular y computadora, en una sola imagen."""
    from PIL import Image, ImageDraw, ImageFont
    alto, filas = 760, []
    for ruta in cosas:
        r = pathlib.Path(ruta)
        if r.suffix.lower() in (".png", ".jpg", ".jpeg", ".webp"):
            if not r.is_file():
                raise Fallo(f"no encuentro {r}")
            fotos = [Image.open(r).convert("RGB")]
        else:
            html, fotos = pagina(ruta), []
            with servir(html) as url:
                for cual in ("celular", "computadora"):
                    ctx = contexto(b, cual)
                    fotos.append(imagen(abrir(ctx, url).screenshot()))
                    ctx.close()
        fotos = [f.resize((round(f.width * alto / f.height), alto)) for f in fotos]
        filas.append((r.parent.name if r.name == "index.html" else r.stem, fotos))
    ancho = max(sum(f.width for f in fs) + 16 * (len(fs) - 1) for _, fs in filas) + 40
    hoja_ = Image.new("RGB", (ancho, len(filas) * (alto + 56) + 20), "#e9e9ea")
    d = ImageDraw.Draw(hoja_)
    for n, (nombre, fs) in enumerate(filas):
        y, x = n * (alto + 56) + 14, 20
        d.text((x, y), f"{n + 1}. {nombre}", fill="#222222", font=ImageFont.load_default(24))
        for f in fs:
            hoja_.paste(f, (x, y + 36))
            x += f.width + 16
    hoja_.save(salida / "direcciones.png")
    print(f"Lado a lado en {salida / 'direcciones.png'}. Míralas: si tapas el color y dos se parecen, son la misma idea")
    return 0


def doble_clic(b, html, inf):
    """Abre el archivo sin servidor, como lo hará quien lo reciba. Ahí fallan los módulos y las fotos que van a WebGL."""
    ctx, malos = contexto(b, "celular"), []
    pg = ctx.new_page()
    pg.on("pageerror", lambda e: malos.append(str(e).splitlines()[0][:160]))
    pg.on("console", lambda m: malos.append(m.text[:160]) if m.type == "error" and re.search(r"CORS|origin 'null'|cross-origin|tainted|insecure", m.text) else None)
    pg.on("requestfailed", lambda q: malos.append("no encuentra " + q.url.split("/")[-1][:60]) if q.url.startswith("file:") else None)
    ctx.set_offline(True)
    pg.goto(html.as_uri(), wait_until="load", timeout=30000)
    pg.wait_for_timeout(900)
    if malos:
        inf["errores"].append(f"con doble clic no funciona: «{malos[0]}». Empaca el código sin módulos e incrusta las fotos en base64, o usa --servida si solo se verá publicada")
    ctx.close()


def letra_gigante(inf, doc):
    """En lo propio, el título no pasa de 64 px en computadora ni de 40 en celular. Es gusto de la persona, no una norma."""
    for cual, tope in (("celular", 40), ("computadora", 64)):
        px, texto = max(inf["letra_mayor"].get(cual, [0, ""]))
        if doc["idea"].get("modo") == "propio" and px > tope:
            inf["errores"].append(f"{cual}: letra gigante, «{texto}» mide {px:g} y en lo propio el tope es {tope}")


def leer_marca(ruta):
    try:
        m = json.loads(pathlib.Path(ruta).read_text(encoding="utf-8-sig"))
    except (OSError, ValueError) as x:
        raise Fallo(f"no pude leer la marca: {x}") from None
    if not isinstance(m, dict) or not isinstance(m.get("colores"), list) or not m["colores"]:
        raise Fallo('la marca lleva al menos {"colores": ["#0E5E6F"]}')
    for c in [*m["colores"], *[p for p in m.get("propuestas", []) if str(p).startswith("#")]]:
        hexa(c)
    return m


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("pagina", nargs="?", help="el index.html o su carpeta")
    p.add_argument("--comparar", nargs="+", metavar="PAGINA", help="varias páginas o imágenes, para verlas lado a lado")
    p.add_argument("--diseno", help="la carpeta del documento de diseño")
    p.add_argument("--salida", required=True, help="carpeta para las capturas y medidas.json")
    p.add_argument("--marca", help="marca.json del cliente")
    p.add_argument("--tocar", help="selector de lo que debe responder al dedo")
    p.add_argument("--rapido", action="store_true", help="solo celular y computadora, para ir probando. No mide toque, fluidez, menos movimiento ni doble clic, y no sirve para entregar")
    p.add_argument("--servida", action="store_true", help="solo se verá publicada: la deja leer de internet, sin enviar nada, y no prueba abrirla con doble clic")
    a = p.parse_args()
    try:
        import PIL  # noqa: F401
    except ImportError:
        raise Fallo("falta Pillow: pip install pillow==13.0.0") from None
    PERMITE["internet"] = a.servida
    salida = pathlib.Path(a.salida)
    salida.mkdir(parents=True, exist_ok=True)
    if a.comparar:
        with chromium() as b:
            return comparar(b, a.comparar, salida)
    if not a.pagina:
        raise Fallo("di qué página miro, o usa --comparar con varias")
    html, doc = pagina(a.pagina), diseno.cargar(a.diseno) if a.diseno else None
    suya = pathlib.Path(a.diseno or ".") / "marca.json"
    if not a.marca and doc and suya.is_file():
        a.marca = str(suya)
    m = leer_marca(a.marca) if a.marca else None
    inf = {"pagina": html.name, "errores": [], "avisos": [], "largo": {}, "textos": {}, "letra_mayor": {}, "medida": "rápida" if a.rapido else "completa", "con_marca": bool(m)}
    with servir(html) as url, chromium() as b:
        for cual in (("celular", "computadora") if a.rapido else ANCHOS):
            mirar_ancho(b, url, cual, salida, inf)
        if not a.rapido:
            tocar(b, url, salida, inf, a.tocar)
            teclado(b, url, salida, inf)
            fluidez(b, url, inf)
            quieto(b, url, salida, inf)
            if not a.servida:
                doble_clic(b, html, inf)
        if m:
            marca(b, url, m, inf)
        elif doc and doc["idea"].get("modo") == "cliente":
            inf["avisos"].append(f"es de un cliente y no hay marca.json en {a.diseno}: no puedo decir si los colores y la letra son los suyos")
        if doc:
            letra_gigante(inf, doc)
            rotas, a_ojo = diseno.probar(doc, b, url, html.parent)
            rotas = diseno.tocado(doc) + rotas
            diseno.anotar_comprobacion(a.diseno, doc, rotas, a_ojo, html)
            inf["errores"] += rotas
            inf["avisos"] += [f"a ojo, {x}" for x in a_ojo]
            inf["decidido"] = diseno.cuenta(doc)
    (salida / "medidas.json").write_text(json.dumps(inf, ensure_ascii=False, indent=1), encoding="utf-8")
    for titulo, xs in (("Corrige", inf["errores"]), ("Mira", inf["avisos"])):
        if xs:
            print(titulo + ":\n" + "\n".join(f"  - {x}" for x in xs))
    if "fluidez" in inf:
        print(f"Fluidez en celular simulado: la mitad de los cuadros en {inf['fluidez']['mitad_de_los_cuadros_ms']} ms")
    if doc:
        print(f"Lo decidido: {inf['decidido']}")
    if a.rapido:
        print("Medida rápida: falta tableta, toque, fluidez, menos movimiento y doble clic. Antes de entregar va la completa")
    print(f"Primera pantalla: {inf['primera_pantalla']['parte']:.0%} es {inf['primera_pantalla']['color_que_mas_ocupa']}. Largo en celular: {inf['largo']['celular']}")
    print(f"Capturas en {salida}. Ábrelas y míralas: el script no sabe si es bonito, si se entiende ni si es lo que pidieron.")
    return 1 if inf["errores"] else 0


if __name__ == "__main__":
    salir(main)
