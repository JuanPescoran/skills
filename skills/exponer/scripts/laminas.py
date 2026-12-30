"""Mide una presentación: cuánto texto lleva, si cabe en el tiempo, de dónde sale cada cifra y si algo se ve cortado.

Uso, en el orden de trabajo:
  python laminas.py ver deck.pptx                      los títulos en orden y el texto de cada lámina
  python laminas.py capturas deck.pptx capturas        una imagen por lámina, para mirarlas
  python laminas.py medir deck.pptx --minutos 10 --material notas.md pedido.md --guion guion.md --preguntas preguntas.md --capturas capturas

Donde dice deck.pptx también va la carpeta de una presentación de Claude, la que tiene project/deck.json.

Opciones de «medir»:
  --cuentas cuentas.txt   las cifras que calculaste, una por línea: 82,5 = 66 / 80 * 100
  --literal 3 4           láminas cuyo texto te exigieron tal cual, como los objetivos de una rúbrica
  --mas-laminas "motivo"  el formato exige más láminas que minutos, o la persona insistió después del aviso
  --guion-entero "motivo" la persona insistió en un guion para leer
  --sin-dibujo            mide lo demás cuando aquí no hay con qué dibujar
  --json                  el resultado para otro programa

Sale con 0 si no hay nada que arreglar y con 1 si lo hay. No usa internet y solo escribe en la carpeta de capturas."""
import argparse
import ast
import base64
import collections
import hashlib
import html
import html.parser
import json
import mimetypes
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unicodedata
from decimal import Decimal, InvalidOperation
from pathlib import Path

PALABRAS_LAMINA = 25      # fuera del título; propuesta, sin estudio detrás
PALABRAS_TITULO = 15      # propuesta
PALABRAS_IDEA = 20        # se piden 15 por idea; se avisa desde aquí
PARTE_HABLADA = 0.75      # curso del MIT: planear 25 % más corto
POR_MINUTO = 130          # palabras habladas por minuto; propuesta
SEGUNDOS_RESPUESTA = 30   # propuesta
PREGUNTAS = 5             # las cinco peores, de Joe Dolce
LETRA_MINIMA = 12         # puntos, sin contar el pie
HOLGURA = 3               # puntos que puede pasarse una caja antes de avisar

ROTULOS = set("""introduccion agenda indice contenido contexto antecedentes problema problematica objetivo objetivos objetivo general objetivos especificos
solucion propuesta metodologia desarrollo arquitectura resultados pruebas conclusiones conclusion recomendaciones costos presupuesto riesgos plan cronograma
beneficios alcance proximos pasos siguientes pasos pendientes demo gracias preguntas referencias equipo resumen analisis""".split())
NUMEROS = {p: n for n, p in enumerate("cero uno dos tres cuatro cinco seis siete ocho nueve diez once doce trece catorce quince dieciseis diecisiete dieciocho diecinueve veinte veintiuno veintidos veintitres veinticuatro veinticinco veintiseis veintisiete veintiocho veintinueve".split())}
NUMEROS.update(treinta=30, cuarenta=40, cincuenta=50, sesenta=60, setenta=70, ochenta=80, noventa=90, cien=100, ciento=100, doscientos=200, trescientos=300, cuatrocientos=400,
               quinientos=500, seiscientos=600, setecientos=700, ochocientos=800, novecientos=900, mil=1000, millon=1000000, millones=1000000)
CONSTANTES = {Decimal(n) for n in (7, 12, 24, 60, 100, 1000)}
MULTIPLOS = {"mil": 1000, "k": 1000, "millon": 10 ** 6, "millones": 10 ** 6, "mm": 10 ** 6, "M": 10 ** 6}
MESES = "enero|febrero|marzo|abril|mayo|junio|julio|agosto|se[pt]+iembre|octubre|noviembre|diciembre"
CIFRA = re.compile(r"(?<![\w.,])(\d{1,3}(?:[ \u00a0\u202f]\d{3})+(?:[.,]\d+)?|\d+(?:[.,]\d+)*)(?![\w])")
INDICACION = re.compile(r"(preguntas?|si|como|notas?|antes|despues|pendientes?|material|cuando|recuerda|consejos?|tiempos?)\b")


class Falta(Exception):
    pass


class SinDibujo(Falta):
    """Aquí no hay con qué dibujarla; lo demás se mide igual."""


def llano(t):
    t = unicodedata.normalize("NFD", str(t).lower())
    return " ".join(re.findall(r"[a-z0-9ñ]+", "".join(c for c in t if unicodedata.category(c) != "Mn")))


def palabras(t):
    return re.findall(r"\S*\w\S*", str(t))


def numero(t):
    """1 200, 1.200 y 1,200 son mil doscientos; 0,4 y 0.4 son lo mismo."""
    t = re.sub(r"[ \u00a0\u202f]", "", t)
    if re.fullmatch(r"[1-9]\d{0,2}([.,]\d{3})+", t):
        t = re.sub(r"[.,]", "", t)
    elif re.search(r"[.,]\d+[.,]", t):
        entero, _, dec = re.sub(r"[.,](?=.*[.,])", "", t).replace(",", ".").partition(".")
        t = f"{entero}.{dec}"
    try:
        return Decimal(t.replace(",", ".")).normalize()
    except InvalidOperation:
        return None


def separar(t):
    """45min, $3M, S/.5000 y 2h40 llevan cifras aunque vayan pegadas a su unidad. OE1 y v2 son nombres."""
    t = re.sub(r"https?://\S+|(?i:S/\.)", " S/ ", str(t))
    t = re.sub(r"(\d)(min|mins|seg|hrs?|[kKmMgGtT][bB]|kg|km|cm|mm|[kKMhsxd])(?=\d|\b)", r"\1 \2 ", t)
    return re.sub(r"\bx(?=\d)", "x ", t)


def cifras(t):
    """Cada cifra escrita con números, con su valor: «1,5 millones» y «1 500 000» son la misma."""
    t, salen = separar(t), []
    for m in CIFRA.finditer(t):
        if (v := numero(m[1])) is not None:
            sigue = re.match(r"\s*([^\W\d_]+)", t[m.end():])
            por = MULTIPLOS.get(sigue[1], MULTIPLOS.get(llano(sigue[1]) if len(sigue[1]) > 1 or sigue[1] == "K" else "", 1)) if sigue else 1
            salen.append((m[1] + (f" {sigue[1]}" if por > 1 else ""), (v * por).normalize()))
    return salen


def con_marca(t):
    """Los valores que van con % y los que van con moneda: 6 minutos no prueba 6 %."""
    t = separar(t)
    return {v for m in re.finditer(r"(\d[\d.,]*)\s*(?:%|por ciento)", t) for _, v in cifras(m[1])}, {v for m in re.finditer(r"(?:S/|\$|USD|€)\s*(\d[\d.,]*(?:[ \u00a0]\d{3})*(?:\s*(?:mil|millones|k|M)\b)?)", t) for _, v in cifras(m[1])}


def es_fecha(crudo, trozo):
    """Un día, un año o una hora: se avisa, y no se acusa de inventado."""
    n = re.escape(crudo)
    return bool(re.search(rf"\b(?:de|del|en|año|desde|hasta)\s+{n}\b", trozo, re.I) and re.fullmatch(r"20[2-3]\d", crudo)
                or re.search(rf"(?<!\d){n}\s+de\s+({MESES})|({MESES})\s+(?:de\s+|del\s+)?{n}(?!\d)", trozo, re.I)
                or any(re.search(rf"(?<!\d){n}(?!\d)", m[0]) for m in re.finditer(r"(?<!\d)\d{1,2}[/:]\d{2}(?:/\d{2,4})?(?!\d)", trozo)))


# ---------- leer: las dos clases de presentación terminan en la misma forma ----------

def lamina(n, cajas, notas="", oculta=False, ancho=960, alto=540, graficos=(), hasta=0):
    """cajas: nombre, texto, rect (x, y, ancho, alto en puntos), clase (titulo, tabla, texto o pie) y visible, si tiene fondo o borde."""
    if not any(c["clase"] == "titulo" for c in cajas):
        con = [c for c in cajas if c["texto"].strip() and c["clase"] == "texto" and len(palabras(c["texto"])) <= PALABRAS_TITULO]
        arriba = [c for c in con if c["rect"][1] < alto * 0.2 and len(palabras(c["texto"])) > 1]
        if con := arriba or [c for c in con if c["rect"][1] < alto * 0.6 and len(palabras(c["texto"])) > 1]:
            max(con, key=lambda c: (c.get("letra") or 0, -c["rect"][1]))["clase"] = "titulo"
    titulo = next((" ".join(c["texto"].split()) for c in cajas if c["clase"] == "titulo"), "")
    marca = r"\W*(respaldo|backup|anexo)\s*"
    return {"n": n, "cajas": cajas, "titulo": titulo, "notas": notas, "oculta": oculta, "ancho": ancho, "alto": alto, "graficos": list(graficos), "hasta": hasta,
            "respaldo": oculta or re.match(marca + r"\d*\s*[:·|–—-]", titulo, re.I) is not None or any(re.fullmatch(marca + r"\d*\W*", c["texto"], re.I) for c in cajas)}


def leer_pptx(ruta):
    try:
        from pptx import Presentation
        from pptx.oxml.ns import qn
        from pptx.util import Pt
    except ImportError:
        raise Falta("Falta python-pptx: pip install python-pptx==1.0.2")
    try:
        p = Presentation(str(ruta))
    except Exception as e:
        raise Falta(f"{ruta} no se puede abrir como .pptx ({type(e).__name__})" + (". Una plantilla .potx se guarda antes como .pptx" if Path(ruta).suffix.lower() in (".potx", ".ppt") else ""))
    pt = lambda v: (v or 0) / 12700
    limpio = lambda t: re.sub(r"[\v\r]", "\n", t)
    ancho, alto = pt(p.slide_width), pt(p.slide_height)

    def color(s):
        """Si tiene fondo o borde, y si ese fondo tapa lo que hay debajo."""
        try:
            lleno = s.shape_type == 13 or s.fill.type not in (None, 5)
            tapa = lleno and not s._element.xpath(".//p:spPr/a:solidFill//a:alpha")
            return lleno or s.line.fill.type not in (None, 5), tapa
        except (AttributeError, TypeError, NotImplementedError):
            return s.shape_type == 13, s.shape_type == 13

    def girar(s, r):
        """El sitio que ocupa de verdad una caja puesta de costado."""
        g = getattr(s, "rotation", 0) or 0
        x, y, w, h = r
        return ((x + w / 2 - h / 2, y + h / 2 - w / 2, h, w), False) if g % 180 == 90 else (r, g % 180 != 0)

    def recorrer(formas, f=lambda x, y, w, h: (x, y, w, h)):
        for s in formas:
            if s.shape_type == 6:
                x = s._element.grpSpPr.find(qn("a:xfrm"))
                o, e, co, ce = ([int(v) for v in x.find(qn("a:" + k)).attrib.values()] for k in ("off", "ext", "chOff", "chExt")) if x is not None and len(x) == 4 else ([0, 0], [1, 1], [0, 0], [1, 1])
                ex, ey = e[0] / (ce[0] or 1), e[1] / (ce[1] or 1)
                yield from recorrer(s.shapes, lambda a, b, w, h, f=f, o=o, co=co, ex=ex, ey=ey: f(o[0] + (a - co[0]) * ex, o[1] + (b - co[1]) * ey, w * ex, h * ey))
            else:
                yield s, tuple(pt(v) for v in f(s.left or 0, s.top or 0, s.width or 0, s.height or 0))

    for n, s in enumerate(p.slides, 1):
        cajas, graficos, hasta = [], [], 0
        titulo = s.shapes.title
        for f, rect in recorrer(s.shapes):
            fondo, tapa = color(f)
            if rect[2] * rect[3] < 0.8 * ancho * alto and (fondo and rect[3] > 20 or getattr(f, "has_chart", False) or getattr(f, "has_table", False)):
                hasta = max(hasta, rect[1] + rect[3])
            if getattr(f, "has_chart", False) and f.has_chart:
                ch = f.chart
                graficos += [ch.chart_title.text_frame.text] if ch.has_title and ch.chart_title.has_text_frame else []
                graficos += [str(se.name) for pl in ch.plots for se in pl.series if se.name]
                for pl in f.chart.plots:
                    graficos += [str(c) for c in pl.categories] + [float(v) for se in pl.series for v in se.values if v is not None]
                continue
            if getattr(f, "has_table", False) and f.has_table:
                cajas.append(dict(nombre=f.name, texto="\n".join(limpio(c.text) for r in f.table.rows for c in r.cells), rect=rect, clase="tabla", visible=False, tapa=False))
                continue
            texto = limpio(f.text_frame.text) if getattr(f, "has_text_frame", False) and f.has_text_frame else ""
            letras = [r.font.size / Pt(1) for q in f.text_frame.paragraphs for r in q.runs if r.font.size] if texto else []
            es = titulo is not None and f.shape_id == titulo.shape_id or re.match(r"(t[ií]tulo|title)\b", f.name, re.I) and texto.strip() and not re.search(r"sub", f.name, re.I)
            rect, girada = girar(f, rect)
            cajas.append(dict(nombre=f.name, texto=texto, rect=rect, clase="titulo" if es else "texto", visible=fondo, tapa=tapa, girada=girada, letra=max(letras, default=0)))
        notas = s.notes_slide.notes_text_frame.text if s.has_notes_slide and s.notes_slide.notes_text_frame else ""
        yield lamina(n, cajas, notas, s._element.get("show") == "0", ancho, alto, graficos, hasta)


class Seccion(html.parser.HTMLParser):
    """Una lámina de una presentación de Claude. Cada texto es de la etiqueta no suelta más cercana, igual que en MEDIR_HTML."""
    SUELTAS = {"b", "i", "u", "a", "span", "sup", "sub", "em", "strong", "small", "s", "mark", "code", "tspan", "font", "label"}
    SIN_CIERRE = {"br", "img", "hr", "input", "meta", "link", "source", "wbr"}
    MUDAS = {"script", "style", "title", "desc", "x-embed", "template"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.pila, self.cajas, self.notas, self.oculta, self.imagenes = [], [], "", False, []

    def handle_starttag(self, tag, attrs):
        d = dict(attrs)
        if tag == "section":
            self.oculta = "hidden" in d
        if tag == "img" and d.get("src"):
            self.imagenes.append(d["src"])
        if tag == "br" and (c := next((e for e in reversed(self.pila) if e[0] not in self.SUELTAS), None)) and c[1]:
            c[1]["texto"] += "\n"
        if tag not in self.SIN_CIERRE:
            self.pila.append([tag, None])

    def handle_endtag(self, tag):
        if any(e[0] == tag for e in self.pila):
            while self.pila.pop()[0] != tag:
                pass

    def handle_data(self, data):
        dentro = {e[0] for e in self.pila}
        if "aside" in dentro:
            self.notas += data
        elif not dentro & self.MUDAS and "section" in dentro:
            e = next(e for e in reversed(self.pila) if e[0] not in self.SUELTAS)
            if e[1] is None and data.strip():
                clase = "titulo" if e[0] in ("h1", "h2") and not any(c["clase"] == "titulo" for c in self.cajas) else "tabla" if dentro & {"td", "th"} else "texto"
                e[1] = dict(nombre=e[0], texto="", rect=(0, 0, 0, 0), visible=False, tapa=False, clase=clase)
                self.cajas.append(e[1])
            if e[1] is not None:
                e[1]["texto"] += data


def archivos_de(carpeta):
    raiz = Path(carpeta)
    raiz = raiz / "project" if (raiz / "project/deck.json").is_file() else raiz
    if not (raiz / "deck.json").is_file():
        raise Falta(f"{carpeta}: no encuentro project/deck.json ni es un .pptx")
    d = json.loads((raiz / "deck.json").read_text(encoding="utf-8"))
    orden = d.get("order") if isinstance(d, dict) else None
    medida = re.fullmatch(r"([1-9]\d{0,3}):([1-9]\d{0,3})", str(d.get("size") or "16:9")) if isinstance(d, dict) else None
    if not medida or not isinstance(orden or [], list):
        raise Falta(f"{raiz / 'deck.json'} no tiene la forma esperada: «order» es una lista de nombres y «size» va como 16:9")
    hay = {f.stem: f for f in (raiz / "slides").glob("*.html")}
    orden = list(dict.fromkeys(i for i in orden or [] if isinstance(i, str) and i in hay))
    return raiz, (int(medida[1]), int(medida[2])), [hay[i] for i in orden + sorted(set(hay) - set(orden))]


def leer_claude(carpeta):
    raiz, (a, b), slides = archivos_de(carpeta)
    alto = 540 if a >= b else 540 * b / a
    for n, f in enumerate(slides, 1):
        s = Seccion()
        s.feed(f.read_text(encoding="utf-8"))
        l = lamina(n, s.cajas, s.notas.strip(), s.oculta, alto * a / b, alto)
        l["faltan"] = [i for i in s.imagenes if imagen(raiz, i) is None]
        yield l


def imagen(raiz, src):
    """La imagen como dato, si está dentro de la carpeta de la presentación."""
    f = (raiz.parent / src if src.startswith("project/") else raiz / src).resolve()
    if src.startswith(("http", "/", "data:")) or raiz.resolve() not in f.parents or not f.is_file() or f.stat().st_size > 20_000_000:
        return src if src.startswith("data:") else None
    return f"data:{mimetypes.guess_type(f.name)[0] or 'image/png'};base64," + base64.b64encode(f.read_bytes()).decode()


def leer(ruta):
    ruta = Path(ruta)
    if not ruta.exists():
        raise Falta(f"No encuentro {ruta}")
    ls = list(leer_pptx(ruta) if ruta.is_file() else leer_claude(ruta))
    if not ls:
        raise Falta(f"{ruta} no tiene láminas")
    veces = collections.Counter(t for l in ls for t in {llano(c["texto"]) for c in l["cajas"] if c["clase"] == "texto"})
    for l in ls:
        for c in l["cajas"]:
            t = llano(c["texto"])
            if c["clase"] == "texto" and t and (len(ls) > 3 and veces[t] >= max(3, len(ls) * 0.4) or re.fullmatch(rf"{l['n']}( (de )?{len(ls)})?", t) or re.match(r"fuentes?\b", t) and len(t.split()) <= 15):
                c["clase"] = "pie"
    return ls


def huella(ruta):
    ruta, h = Path(ruta), hashlib.sha256()
    if ruta.is_file():
        h.update(ruta.read_bytes())
    else:
        for f in sorted(x for x in archivos_de(ruta)[0].rglob("*") if x.is_file()):
            h.update(f.name.encode() + f.read_bytes())
    return h.hexdigest()


# ---------- dibujar: lo que se mide es lo que se ve, no las medidas del archivo ----------

def a_pdf(ruta, carpeta):
    programa = shutil.which("soffice") or shutil.which("libreoffice")
    if not programa or not shutil.which("pdftotext"):
        raise SinDibujo("faltan LibreOffice y poppler (soffice, pdftotext, pdftoppm)")
    ambiente = {**os.environ, "SAL_USE_VCLPLUGIN": "svp"}
    try:
        subprocess.run([programa, f"-env:UserInstallation={(Path(carpeta) / 'perfil').as_uri()}", "--headless", "--convert-to", "pdf", "--outdir", str(carpeta), str(Path(ruta).resolve())],
                       env=ambiente, capture_output=True, timeout=240, check=True)
    except (subprocess.TimeoutExpired, subprocess.CalledProcessError) as e:
        raise SinDibujo(f"LibreOffice no pudo dibujar {ruta}: {type(e).__name__}")
    pdf = Path(carpeta) / (Path(ruta).stem + ".pdf")
    if not pdf.is_file():
        raise SinDibujo(f"LibreOffice no dejó el PDF de {ruta}")
    return pdf


def repartir(l, vistas):
    """Reparte las palabras dibujadas entre las cajas del archivo: cada una va a la caja más cercana que la contiene."""
    cajas = [c for c in l["cajas"] if c["texto"].strip()]
    quedan = [collections.Counter(w.casefold() for w in c["texto"].split()) for c in cajas]
    for c in cajas:
        c["vistas"] = []
    pares = []
    for v, (t, x0, y0, x1, y1) in enumerate(vistas):
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        for i, c in enumerate(cajas):
            if quedan[i][t.casefold()]:
                x, y, w, h = c["rect"]
                pares.append((max(x - cx, 0, cx - x - w) + max(y - cy, 0, cy - y - h), v, i))
    puestas = set()
    for _, v, i in sorted(pares):
        t = vistas[v][0].casefold()
        if v not in puestas and quedan[i][t] > 0:
            quedan[i][t] -= 1
            puestas.add(v)
            cajas[i]["vistas"].append(vistas[v][1:])
    for c in cajas:
        c["perdidas"] = len(c["texto"].split()) - len(c["vistas"])


def dibujar_pptx(ruta, ls, destino=None):
    with tempfile.TemporaryDirectory() as t:
        pdf = a_pdf(ruta, t)
        sale = subprocess.run(["pdftotext", "-bbox", str(pdf), "-"], capture_output=True, text=True, timeout=120).stdout
        paginas = re.findall(r'<page width="([\d.]+)" height="([\d.]+)">(.*?)</page>', sale, re.S)
        visibles = [l for l in ls if not l["oculta"]]
        if len(paginas) != len(visibles):
            raise Falta(f"El archivo tiene {len(visibles)} láminas visibles y se dibujaron {len(paginas)}")
        for l, (w, _, cuerpo) in zip(visibles, paginas):
            k = l["ancho"] / float(w)
            repartir(l, [(html.unescape(m[5]), *(float(v) * k for v in m.groups()[:4])) for m in re.finditer(r'<word xMin="([-\d.]+)" yMin="([-\d.]+)" xMax="([-\d.]+)" yMax="([-\d.]+)">(.*?)</word>', cuerpo)])
        if destino:
            subprocess.run(["pdftoppm", "-png", "-r", "96", str(pdf), str(Path(t) / "l")], timeout=300, check=True)
            for l, f in zip(visibles, sorted(Path(t).glob("l*.png"))):
                shutil.copy(f, Path(destino) / f"lamina-{l['n']:02d}.png")


MEDIR_HTML = """() => { const S=document.querySelector('section'), G=new Map(), W=document.createTreeWalker(S,NodeFilter.SHOW_TEXT);
 const suelta=new Set(['b','i','u','a','span','sup','sub','em','strong','small','s','mark','code','tspan','font','label']);
 const ver=e=>{const c=getComputedStyle(e);return c.backgroundColor!=='rgba(0, 0, 0, 0)'||c.backgroundImage!=='none'||parseFloat(c.borderTopWidth)+parseFloat(c.borderLeftWidth)>0};
 while(W.nextNode()){ const n=W.currentNode; let e=n.parentElement; if(e.closest('aside,script,style,title,desc,x-embed,template'))continue;
  while(suelta.has(e.tagName.toLowerCase()))e=e.parentElement;
  if(!G.has(e)){ if(!n.data.trim())continue; G.set(e,[]); }
  for(const m of n.data.matchAll(/\\S+/g)){ const r=document.createRange(); r.setStart(n,m.index); r.setEnd(n,m.index+m[0].length); const b=r.getBoundingClientRect(); if(!b.width)continue;
   const t=document.elementFromPoint((b.left+b.right)/2,(b.top+b.bottom)/2); G.get(e).push([b.left,b.top,b.right,b.bottom,t===null||t===e||e.contains(t)]); } }
 let hasta=0; for(const e of S.querySelectorAll('div,img,svg,table,x-shape,hr')){const b=e.getBoundingClientRect(); if((e.tagName!=='DIV'||ver(e))&&b.height>40&&b.width*b.height<0.8*innerWidth*innerHeight)hasta=Math.max(hasta,b.bottom);}
 return {hasta, cajas:[...G].map(([e,w])=>{ let k=e; while(k!==S&&!ver(k))k=k.parentElement; const b=k.getBoundingClientRect(), q=e.getBoundingClientRect();
  return {w, rect:[q.left,q.top,q.width,q.height], caja:k===S?null:[b.left,b.top,b.width,b.height], letra:parseFloat(getComputedStyle(e).fontSize)};})}; }"""


def dibujar_claude(carpeta, ls, destino=None):
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        raise SinDibujo("falta Playwright con Chromium")
    raiz, _, slides = archivos_de(carpeta)
    css = (raiz / "deck.css").read_text(encoding="utf-8") if (raiz / "deck.css").is_file() else ""
    ancho, alto = round(ls[0]["ancho"] * 2), round(ls[0]["alto"] * 2)
    # Los estilos de base son los que el visor de Claude pone antes que los de la presentación.
    propio = (f"*{{margin:0;pointer-events:auto!important}}body{{font:32px/1.2 sans-serif}}aside,noscript{{display:none!important}}section[hidden]{{display:block}}"
              f"body>section{{width:{ancho}px!important;height:{alto}px!important;overflow:hidden!important;box-sizing:border-box!important;position:relative;isolation:isolate}}"
              "section div,section svg{position:relative}h1{font-size:96px;font-weight:600}h2{font-size:64px;font-weight:600}h3{font-size:44px;font-weight:600}"
              "p,li,h1,h2,h3,td,th{overflow-wrap:break-word;text-wrap:pretty}table{width:100%;border-collapse:separate;border-spacing:0;border:solid #0003;border-width:2px 0 0 2px}"
              "th,td{padding:.35em .6em;text-align:left;border:solid #0003;border-width:0 2px 2px 0}x-shape,x-icon{display:block}.fragment{opacity:1!important;visibility:visible!important}")
    with sync_playwright() as p:
        nav = p.chromium.launch()
        try:
            # Sin JavaScript de la lámina y sin red: solo se dibuja lo que está en la carpeta.
            con = nav.new_context(viewport={"width": ancho, "height": alto}, java_script_enabled=False, offline=True)
            pag = con.new_page()
            for l, f in zip(ls, slides):
                texto = re.sub(r"(?is)<(script|x-embed)\b.*?</\1>", "", f.read_text(encoding="utf-8"))
                texto = re.sub(r"""(<img\b[^>]*?\bsrc=)(["'])(.*?)\2""", lambda m: m[1] + '"' + (imagen(raiz, m[3]) or "") + '"', texto, flags=re.I | re.S)
                pag.set_content(f"<style>{propio}</style><style>{css}</style>{texto}")
                m = pag.evaluate(MEDIR_HTML)
                l["hasta"] = m["hasta"] / 2
                if len(m["cajas"]) != len(l["cajas"]):
                    raise SinDibujo(f"{f.name} tiene etiquetas mal cerradas: revísala")
                for c, x in zip(l["cajas"], m["cajas"]):
                    c.update(vistas=[tuple(v / 2 for v in w[:4]) for w in x["w"]], perdidas=0, tapadas=sum(not w[4] for w in x["w"]), rect=tuple(v / 2 for v in x["rect"]),
                             letra=x["letra"] / 2, contenedor=tuple(v / 2 for v in x["caja"]) if x["caja"] else None)
                if destino:
                    pag.screenshot(path=str(Path(destino) / f"lamina-{l['n']:02d}.png"), clip={"x": 0, "y": 0, "width": ancho, "height": alto})
        finally:
            nav.close()


def dibujar(ruta, ls, destino=None):
    (dibujar_pptx if Path(ruta).is_file() else dibujar_claude)(ruta, ls, destino)


def se_ve_mal(l):
    """Lo que se sale, se corta, se tapa o se encima, medido palabra por palabra sobre el dibujo."""
    e, cajas = [], [c for c in l["cajas"] if c.get("vistas")]
    fondos = [c["rect"] for c in l["cajas"] if c.get("visible") and c["rect"][2] * c["rect"][3] < 0.8 * l["ancho"] * l["alto"]]
    corto = lambda c: " ".join(c["texto"].split())[:45]
    for i, c in enumerate(l["cajas"]):
        if not c["texto"].strip() or "vistas" not in c:
            continue
        v, total = c["vistas"], len(c["texto"].split())
        al_borde = v and (max(w[3] for w in v) > l["alto"] * 0.88 or max(w[2] for w in v) > l["ancho"] * 0.94)
        if c["perdidas"] > total * 0.34 or c["perdidas"] and al_borde:
            e.append(f"«{corto(c)}» no se ve completo: {c['perdidas']} de {total} palabras quedan fuera de la lámina")
        encima = [x["rect"] for x in l["cajas"][i + 1:] if x.get("tapa")] if "tapadas" not in c else []
        tapadas = c.get("tapadas", 0) or sum(any(r[0] < (w[0] + w[2]) / 2 < r[0] + r[2] and r[1] < (w[1] + w[3]) / 2 < r[1] + r[3] for r in encima) for w in v)
        if tapadas:
            e.append(f"«{corto(c)}» queda tapado o recortado: {tapadas} de {total} palabras")
    for c in cajas:
        x0, y0, x1, y1 = (f(v[i] for v in c["vistas"]) for i, f in enumerate((min, min, max, max)))
        if x0 < -HOLGURA or y0 < -HOLGURA or x1 > l["ancho"] + HOLGURA or y1 > l["alto"] + HOLGURA:
            e.append(f"«{corto(c)}» pasa el borde de la lámina")
            continue
        cont = c.get("contenedor")
        if cont is None and c["clase"] != "tabla" and "contenedor" not in c and not c.get("girada"):
            x, y, w, h = c["rect"]
            dentro = [f for f in fondos if f[0] - 2 <= x + w / 2 <= f[0] + f[2] + 2 and f[1] - 2 <= y + min(h, 20) / 2 <= f[1] + f[3] + 2 and f[3] > 20 and f[2] > 20]
            cont = min(dentro, key=lambda f: f[2] * f[3]) if dentro else None
        if cont and (y1 > cont[1] + cont[3] + HOLGURA or x1 > cont[0] + cont[2] + HOLGURA or y0 < cont[1] - HOLGURA or x0 < cont[0] - HOLGURA):
            e.append(f"«{corto(c)}» se sale de su recuadro")
    for i, a in enumerate(cajas):
        for b in cajas[i + 1:]:
            if any(min(p[2], q[2]) - max(p[0], q[0]) > 2 and min(p[3], q[3]) - max(p[1], q[1]) > 0.3 * min(p[3] - p[1], q[3] - q[1]) for p in a["vistas"] for q in b["vistas"]):
                e.append(f"«{corto(a)}» queda encima de «{corto(b)}»")
    return e


# ---------- medir ----------

def resolver(n):
    """Suma, resta, multiplica y divide números. Cualquier otra cosa no es una cuenta."""
    if isinstance(n, ast.Constant) and type(n.value) in (int, float):
        return Decimal(str(n.value))
    if isinstance(n, ast.UnaryOp) and isinstance(n.op, ast.USub):
        return -resolver(n.operand)
    if isinstance(n, ast.BinOp) and type(n.op) in (ast.Add, ast.Sub, ast.Mult, ast.Div):
        a, b = resolver(n.left), resolver(n.right)
        return a + b if isinstance(n.op, ast.Add) else a - b if isinstance(n.op, ast.Sub) else a * b if isinstance(n.op, ast.Mult) else a / b
    raise ValueError


def cuentas(ruta, conocidas):
    """Las cifras calculadas: la cuenta tiene que dar, y salir de cifras del material."""
    buenas, fallos = set(), []
    for linea in filter(str.strip, Path(ruta).read_text(encoding="utf-8").splitlines()):
        izq, _, der = linea.partition("=")
        r = cifras(izq)
        limpia = CIFRA.sub(lambda m: str(numero(m[1])), der).replace("%", "").replace("×", "*").replace("÷", "/")
        limpia = re.sub(r"(?<=\d)\s*x\s*(?=\d)", " * ", limpia).strip()
        usadas = {numero(m[1]) for m in CIFRA.finditer(der)}
        try:
            if len(r) != 1:
                raise ValueError
            da = resolver(ast.parse(limpia, mode="eval").body)
        except (SyntaxError, ValueError, ArithmeticError, RecursionError, MemoryError):
            fallos.append(f"cuentas: no entiendo «{linea.strip()[:80]}»; va como 82,5 = 66 / 80 * 100")
            continue
        texto, valor = r[0]
        paso = Decimal(1).scaleb(-len(f"{valor:f}".partition(".")[2]))
        if nuevas := usadas - conocidas - buenas - CONSTANTES:
            fallos.append(f"cuentas: «{linea.strip()}» usa {', '.join(f'{v:f}' for v in sorted(nuevas))}, que no está en el material")
        elif not usadas & (conocidas | buenas):
            fallos.append(f"cuentas: «{linea.strip()}» no usa ninguna cifra del material")
        elif abs(da - valor) > paso * Decimal("0.51"):
            fallos.append(f"cuentas: «{linea.strip()}» da {float(da):.4g}, no {texto}")
        else:
            buenas.add(valor)
    return buenas, fallos


def segundos(t):
    """La duración al final de un encabezado: · 0:40, (40 s), 1 min 15 s o un tramo 0:40 – 2:30. Una hora en medio del título no cuenta."""
    t = t.rstrip(" *)]_.")
    if m := re.search(r"(\d{1,2}):([0-5]\d)\s*[–—-]\s*(\d{1,2}):([0-5]\d)$", t):
        a, b, x, y = map(int, m.groups())
        return max(x * 60 + y - a * 60 - b, 0) or None
    if m := re.search(r"(?:^|[·|(\[–—-])\s*(\d{1,2}):([0-5]\d)$", t):
        return int(m[1]) * 60 + int(m[2])
    if m := re.search(r"(?:^|[·|(\[–—-])\s*(?:(\d{1,2})\s*min\w*)?\s*(?:y\s*)?(?:(\d{1,3})\s*s(?:eg\w*)?)?$", t):
        return int(m[1] or 0) * 60 + int(m[2] or 0) or None
    return None


def leer_guion(ruta):
    """Las partes del guion: su lámina, su tiempo y lo que se dice. Lo que empieza con «>» es una indicación y no se dice."""
    partes, actual, nivel, suelta = [], None, 9, False
    for linea in Path(ruta).read_text(encoding="utf-8").splitlines():
        m = re.match(r"\s*(#{1,6})\s+(.*)", linea) or re.match(r"\s*(\*\*)(?=\W*(?:l[aá]mina\s*|diapositiva\s*)?\d{1,2}\b)(.*)", linea, re.I)
        if m:
            t, hondo = re.sub(r"\*", "", m[2]).strip(), len(m[1]) if m[1][0] == "#" else 2
            num = re.match(r"\W*(?:l[aá]minas?|diapositivas?|slides?)?\s*(\d{1,2})\b(?!\s*(?:min|s\b|seg)|:\d)", t, re.I)
            if hondo == 1 and not num:
                actual = None
            elif actual and hondo > nivel and not num:
                pass  # un subtítulo dentro de la misma parte
            elif num or not INDICACION.match(llano(t)):
                actual, nivel = {"n": int(num[1]) if num else 0, "titulo": t, "segundos": segundos(t), "lineas": []}, hondo
                partes.append(actual)
            else:
                actual, nivel = None, hondo
            suelta = False
        elif not linea.strip():
            suelta = False
        elif actual and not linea.lstrip().startswith((">", "<!--", "|--", "| --", "---")):
            vineta = re.match(r"\s*([-*•]|\d+[.)])\s+", linea)
            t = re.sub(r"\*\*[^*]{1,40}:\*\*|\[[^\]]*\]|[*_`|]", " ", re.sub(r"^\s*([-*•]|\d+[.)])\s+", "", linea)).strip()
            if suelta and not vineta and actual["lineas"]:
                actual["lineas"][-1] += " " + t  # renglones seguidos son el mismo párrafo
            elif t:
                actual["lineas"].append(t)
            suelta = True
        else:
            suelta = False
    return partes


def leer_material(ruta):
    """Lo que trajo la persona, como texto. De un .docx, .xlsx o .pptx saca las palabras; un .pdf pide poppler."""
    f = Path(ruta)
    fin = f.suffix.lower()
    if fin == ".pptx" or f.is_dir():
        return "\n".join(t for l in leer(f) for t in [*(c["texto"] for c in l["cajas"]), l["notas"], *(g if isinstance(g, str) else f"{g:.10g}".replace("e+", "") for g in l["graficos"])])
    if fin in (".docx", ".xlsx"):
        import zipfile
        with zipfile.ZipFile(f) as z:
            partes = [z.read(n).decode("utf-8", "replace") for n in z.namelist() if re.match(r"word/(document|footnotes)\.xml|xl/(sharedStrings|worksheets/[^/]+)\.xml", n)]
        return html.unescape(re.sub(r"<[^>]+>", "", re.sub(r"</(w:p|w:tc|si|c|row)>", "\n", "\n".join(re.sub(r'<c [^>]*t="s"[^>]*>.*?</c>', "", x) for x in partes))))
    if fin == ".pdf":
        if not shutil.which("pdftotext"):
            raise Falta(f"{ruta}: pásalo a texto, aquí no hay con qué leer un .pdf")
        return subprocess.run(["pdftotext", "-layout", str(f), "-"], capture_output=True, text=True, timeout=120).stdout
    crudo = f.read_bytes()
    if b"\0" in crudo[:4000]:
        raise Falta(f"{ruta} no es texto. Pásalo a .md con lo que dice, y usa ese archivo")
    return crudo.decode("utf-8", "replace")


def medir(ruta, minutos, material, guion=None, preguntas=None, capturas=None, ruta_cuentas=None, literal=(), mas=None, entero=None, dibuja=True):
    ls, arregla, mira = leer(ruta), [], []
    A, M = lambda c, n, t: arregla.append((c, n, t)), lambda c, n, t: mira.append((c, n, t))
    corto = lambda t, n=60: " ".join(str(t).split())[:n]
    principales = [l for l in ls if not l["respaldo"]]
    if not principales:
        raise Falta("Todas las láminas figuran como respaldo")
    textos = "\n".join(leer_material(m) for m in material)
    base = llano(textos)

    for l in principales:
        cuerpo = [c for c in l["cajas"] if c["clase"] == "texto" and c["texto"].strip()]
        n = l["palabras"] = sum(len(palabras(c["texto"])) for c in cuerpo)
        if n > PALABRAS_LAMINA:
            propias = [c for c in cuerpo if len(palabras(c["texto"])) > 3 and not all(llano(x) in base for x in c["texto"].splitlines() if x.strip())]
            if l["n"] not in literal:
                A("palabras", l["n"], f"tiene {n} palabras fuera del título; el tope es {PALABRAS_LAMINA}. Quita, o pasa a una tabla, al guion o a respaldo")
            elif propias:
                A("palabras", l["n"], f"dijiste que su texto es literal, pero «{corto(propias[0]['texto'], 45)}» no está así en el material")
        t = llano(l["titulo"]).split()
        if not t:
            A("titulo", l["n"], "no tiene título")
        elif len(palabras(l["titulo"])) > PALABRAS_TITULO:
            A("titulo", l["n"], f"el título tiene {len(palabras(l['titulo']))} palabras; van {PALABRAS_TITULO} como máximo")
        elif l not in (principales[0], principales[-1]) and (len(t) < 4 or all(p in ROTULOS | {"y", "de", "del", "la", "el", "los", "las", "general", "especificos"} for p in t)):
            M("titulo", l["n"], f"«{l['titulo']}» es un rótulo. Si el formato no lo exige, pon la frase que quieres que recuerden")
        for i in l.get("faltan", ()):
            M("se ve", l["n"], f"la imagen «{corto(i, 40)}» no está en la carpeta y aquí no se ve")
    if len(principales) > minutos and not mas:
        A("laminas", 0, f"son {len(principales)} láminas para {minutos:g} minutos. Pasa a respaldo {len(principales) - int(minutos)}, o usa --mas-laminas con el motivo si el formato las exige o la persona insistió")
    if fuera := [l["n"] for l in ls if l["respaldo"] and l["n"] < principales[-1]["n"] and not l["oculta"]]:
        M("laminas", fuera[0], "es de respaldo y está antes del cierre: van después de la última")

    en_letras = {Decimal(NUMEROS[p]) for p in base.split() if p in NUMEROS}
    conocidas = {v for _, v in cifras(textos)} | {numero(m[1]) for m in CIFRA.finditer(separar(textos))} | en_letras
    con_por, con_plata = con_marca(textos)
    calculadas = set()
    if ruta_cuentas:
        calculadas, fallos = cuentas(ruta_cuentas, conocidas)
        for f in fallos:
            A("cifras", 0, f)

    def revisar_cifras(texto, n, donde, saltar=frozenset()):
        for trozo in re.split(r"\n|(?<=[.;])\s", texto):
            trozo = re.sub(r"^\s*\d{1,2}[.)]\s|\bcada 10+\b", "", trozo)
            por, plata = con_marca(trozo)
            for t, v in cifras(trozo):
                if v in saltar:
                    continue
                if v not in conocidas | calculadas:
                    if not re.search(r"por confirmar|pendiente|sin confirmar", trozo, re.I):
                        if es_fecha(t, trozo):
                            M("cifras", n, f"{donde}: comprueba la fecha u hora, {t} no está en el material («{corto(trozo)}»)")
                        else:
                            A("cifras", n, f"{donde}: {t} no está en el material («{corto(trozo)}»). Quítala, márcala por confirmar, o anota la cuenta en --cuentas")
                elif v not in calculadas and (v in por and v not in con_por or v in plata and v not in con_plata):
                    M("cifras", n, f"{donde}: {t} está en el material, pero no como {'porcentaje' if v in por else 'dinero'} («{corto(trozo)}»)")
            for p in llano(trozo).split():
                if NUMEROS.get(p, 0) > 1 and p not in ("mil", "millones", "millon") and Decimal(NUMEROS[p]) not in conocidas | calculadas:
                    M("cifras", n, f"{donde}: «{p}» no está en el material («{corto(trozo)}»)")

    for l in ls:
        # Un 1, un 2 y un 3 sueltos son los pasos de una secuencia; cualquier otra cifra suelta se revisa.
        sueltos = {int(re.sub(r"\D", "", c["texto"])): c for c in l["cajas"] if re.fullmatch(r"\s*\d{1,2}\s*[.)]?\s*", c["texto"])}
        pasos = {n for n in sueltos if len(sueltos) > 1 and set(range(1, len(sueltos) + 1)) == set(sueltos)} | ({l["n"]} if l["n"] in sueltos and sueltos[l["n"]]["clase"] == "pie" else set())
        for c in l["cajas"]:
            if not any(c is sueltos.get(n) for n in pasos):
                revisar_cifras(c["texto"], l["n"], "lámina", {Decimal(l["n"]), Decimal(len(ls))} if c["clase"] == "pie" else frozenset())
        revisar_cifras(re.sub(r"\[[^\]]*\]|\([^)]*\d:\d\d[^)]*\)|(?m:^\s*(?:[>#].*|[·|\s]*\d{1,2}:\d\d\s*$))|·\s*\d{1,2}:\d\d", " ", l["notas"]), l["n"], "notas")
        for g in l["graficos"]:
            if isinstance(g, str):
                revisar_cifras(g, l["n"], "gráfico")
            elif not any(abs(Decimal(str(round(g, 8))) * f - v) <= Decimal("0.51") * Decimal(1).scaleb(-min(len(f"{v:f}".partition(".")[2]), 6)) for f in (1, 100) for v in conocidas | calculadas):
                A("cifras", l["n"], f"gráfico: {g:g} no está en el material. Quítalo o anota la cuenta en --cuentas")

    hablado = None
    if guion:
        partes = leer_guion(guion)
        if not partes:
            raise Falta(f"{guion}: no encuentro partes. Cada lámina va con «## 1. Título · 0:40»")
        dichas = [sum(len(palabras(x)) for x in p["lineas"]) for p in partes]
        tiempos = [p["segundos"] for p in partes]
        hablado = max(sum(t for t in tiempos if t), sum(dichas) / POR_MINUTO * 60)
        tope = minutos * 60 * PARTE_HABLADA
        reloj = lambda x: f"{int(x) // 60}:{int(x) % 60:02d}"
        dados = [t for t in tiempos if t]
        if len(dados) > 3 and all(a < b for a, b in zip(dados, dados[1:])) and sum(dados) > tope >= dados[-1] * PARTE_HABLADA:
            M("tiempo", 0, "los tiempos suben en cada parte, como la hora de un reloj. Pon cuánto dura cada una")
        if hablado > tope + 5:
            A("tiempo", 0, f"el guion ocupa {reloj(hablado)} y el tope es {reloj(tope)}, tres cuartos de {minutos:g} minutos")
        if None in tiempos:
            M("tiempo", 0, f"{tiempos.count(None)} partes del guion no dicen su tiempo («## 1. Título · 0:40»)")
        vistos = {l["n"]: llano(" ".join(c["texto"] for c in l["cajas"])) for l in ls}
        if faltan := sorted({l["n"] for l in principales} - {p["n"] for p in partes}):
            M("guion", 0, f"no hay parte para la lámina {', '.join(map(str, faltan))}")
        for i, (p, d) in enumerate(zip(partes, dichas)):
            n, medio = p["n"] if p["n"] in vistos else 0, 0 < i < len(partes) - 1
            if p["segundos"] and d / POR_MINUTO * 60 > p["segundos"] + 5:
                A("tiempo", n, f"guion: {d} palabras no caben en {reloj(p['segundos'])}")
            if medio and not entero and len(p["lineas"]) > 4:
                M("guion", n, f"tiene {len(p['lineas'])} ideas; van dos a cuatro")
            if medio and not entero and (largas := [x for x in p["lineas"] if len(palabras(x)) > PALABRAS_IDEA]):
                peor = max(largas, key=lambda x: len(palabras(x)))
                (A if len(palabras(peor)) > 30 else M)("guion", n, f"tiene {len(largas)} párrafos para leer, como «{corto(peor, 50)}…». Déjalos en ideas de 15 palabras; enteros van solo la apertura y el cierre")
            for x in p["lineas"]:
                revisar_cifras(x, n, "guion")
                q = llano(x).split()
                if n and (igual := next((" ".join(q[k:k + 6]) for k in range(len(q) - 5) if " ".join(q[k:k + 6]) in vistos[n]), None)):
                    M("guion", n, f"lee lo que ya está en la lámina: «{igual}»")

    if preguntas:
        t = Path(preguntas).read_text(encoding="utf-8")
        bloques = [b for b in re.split(r"(?m)^\s*(?:#{2,6}\s+|\*\*(?=[^*\n]*\?)|\d{1,2}[.)]\s+(?=¿))", t)[1:] if "?" in b.splitlines()[0]]
        if len(bloques) < PREGUNTAS:
            A("preguntas", 0, f"hay {len(bloques)} preguntas y van {PREGUNTAS} o más, la más dura primero")
        for b in bloques:
            primera, _, resto = b.partition("\n")
            pregunta, _, misma = primera.rpartition("?")
            resp = "\n".join([misma.strip("* :")] + [x for x in resto.splitlines() if not x.lstrip().startswith((">", "#"))]).strip()
            seg = len(palabras(re.sub(r"\*\*[^*]{1,40}:\*\*|\[[^\]]*\]", " ", resp))) / POR_MINUTO * 60
            if not resp:
                A("preguntas", 0, f"«{corto(pregunta)}?» no tiene respuesta")
            elif seg > SEGUNDOS_RESPUESTA + 3:
                A("preguntas", 0, f"«{corto(pregunta)}?»: la respuesta toma {seg:.0f} segundos; van {SEGUNDOS_RESPUESTA}")
            revisar_cifras(resp, 0, "respuesta")

    if dibuja:
        try:
            dibujar(ruta, ls)
        except SinDibujo as f:
            A("se ve", 0, f"aquí no la pude dibujar: {f}. Mírala lámina por lámina en el visor, dilo al entregar, y mide lo demás con --sin-dibujo")
        for l in ls:
            if l["oculta"]:
                continue
            for x in se_ve_mal(l):
                A("se ve", l["n"], x)
            con = [c for c in l["cajas"] if c.get("vistas")]
            chicas = [c for c in con if c["clase"] != "pie" and sorted(v[3] - v[1] for v in c["vistas"])[len(c["vistas"]) // 2] / 1.17 < LETRA_MINIMA - 0.5]
            if chicas:
                M("se ve", l["n"], f"letra menor de {LETRA_MINIMA} puntos en «{corto(chicas[0]['texto'], 45)}»")
            fin = max([l["hasta"]] + [v[3] for c in con if c["clase"] != "pie" for v in c["vistas"]])
            if con and l not in (ls[0], principales[-1]) and fin < l["alto"] * 0.55:
                M("se ve", l["n"], "la mitad de abajo está vacía: agranda la letra o el visual, o repártelos")
    if capturas is not None:
        f = Path(capturas) / "de.json"
        de = json.loads(f.read_text(encoding="utf-8")) if f.is_file() else {}
        if not de:
            A("capturas", 0, "faltan las capturas: corre «capturas» y míralas todas")
        elif de.get("huella") != huella(ruta):
            A("capturas", 0, "no hay capturas de esta versión. Córrelas otra vez y míralas todas")
        elif malas := [n for n, h in (de.get("capturas") or {}).items() if not (Path(capturas) / n).is_file() or hashlib.sha256((Path(capturas) / n).read_bytes()).hexdigest() != h]:
            A("capturas", 0, f"faltan o cambiaron {', '.join(malas[:4])}. Córrelas otra vez")
    unicos = lambda xs: [dict(que=c, lamina=n, detalle=t) for c, n, t in dict.fromkeys(xs)]
    return dict(laminas=len(principales), respaldo=len(ls) - len(principales), minutos=minutos, palabras={l["n"]: l["palabras"] for l in principales},
                hablado=round(hablado) if hablado is not None else None, titulos=[(l["n"], l["titulo"]) for l in principales], arregla=unicos(arregla), mira=unicos(mira))


def fuentes_que_faltan(ruta):
    """Si la letra no está instalada, el dibujo usa otra y las medidas son aproximadas."""
    if Path(ruta).is_dir() or not shutil.which("fc-list"):
        return []
    import zipfile
    with zipfile.ZipFile(ruta) as z:
        usa = {m for n in z.namelist() if re.match(r"ppt/(slides|theme)/[^/]+\.xml", n) for m in re.findall(r'<a:latin typeface="([^"+]+)"', z.read(n).decode("utf-8", "replace"))}
    hay = llano(subprocess.run(["fc-list", ":", "family"], capture_output=True, text=True, timeout=60).stdout)
    return sorted(f for f in usa if llano(f) and llano(f) not in hay)


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    s = p.add_subparsers(dest="orden", required=True)
    s.add_parser("ver").add_argument("deck")
    c = s.add_parser("capturas")
    c.add_argument("deck")
    c.add_argument("carpeta")
    m = s.add_parser("medir")
    m.add_argument("deck")
    m.add_argument("--minutos", type=float, required=True)
    m.add_argument("--material", nargs="+", required=True)
    for o in ("--guion", "--preguntas", "--capturas", "--cuentas", "--mas-laminas", "--guion-entero"):
        m.add_argument(o)
    m.add_argument("--sin-dibujo", action="store_true")
    m.add_argument("--literal", nargs="+", type=int, default=[])
    m.add_argument("--json", action="store_true")
    a = p.parse_args()
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    try:
        if a.orden == "ver":
            for l in leer(a.deck):
                print(f"\n{l['n']}. {l['titulo'] or '(sin título)'}{' [respaldo]' if l['respaldo'] else ''}")
                for x in l["cajas"]:
                    if x["texto"].strip() and x["clase"] in ("texto", "tabla"):
                        print("   " + " / ".join(x["texto"].split("\n")))
                if l["notas"].strip():
                    print("   Notas: " + " ".join(l["notas"].split()))
        elif a.orden == "capturas":
            d, ls = Path(a.carpeta), leer(a.deck)
            d.mkdir(parents=True, exist_ok=True)
            dibujar(a.deck, ls, d)
            de = {f"lamina-{l['n']:02d}.png": None for l in ls if (d / f"lamina-{l['n']:02d}.png").is_file() and not (l["oculta"] and Path(a.deck).is_file())}
            (d / "de.json").write_text(json.dumps({"huella": huella(a.deck), "capturas": {n: hashlib.sha256((d / n).read_bytes()).hexdigest() for n in de}}), encoding="utf-8")
            print(f"{len(de)} capturas en {d}. Míralas todas, una por una")
            if viejas := sorted(f.name for f in d.glob("lamina-*.png") if f.name not in de):
                print(f"Quedan de una versión anterior, no las mires: {', '.join(viejas)}")
            if sin := sorted({i for l in ls for i in l.get("faltan", ())}):
                print(f"Imágenes que aquí no se ven: {', '.join(x[:50] for x in sin[:5])}")
            if Path(a.deck).is_dir():
                print("Es una vista aproximada: los conectores, íconos y formas propias de Claude no se dibujan aquí. Mira también el visor de la app")
            if f := fuentes_que_faltan(a.deck):
                print(f"Aquí no está la letra {', '.join(f[:3])}: el dibujo usa otra y los cortes de línea pueden cambiar. Que la persona la abra una vez en su equipo")
        else:
            r = medir(a.deck, a.minutos, a.material, a.guion, a.preguntas, a.capturas, a.cuentas, a.literal, a.mas_laminas, a.guion_entero, not a.sin_dibujo)
            if a.json:
                print(json.dumps(r, ensure_ascii=False, indent=1))
            else:
                h = r["hablado"]
                print(f"{r['laminas']} láminas y {r['respaldo']} de respaldo para {a.minutos:g} minutos" + (f"; el guion toma {h // 60}:{h % 60:02d}" if h is not None else ""))
                print("Los títulos, en orden:", *(f"  {n}. {t}" for n, t in r["titulos"]), sep="\n")
                for nombre, k in (("ARREGLA", "arregla"), ("MIRA", "mira")):
                    if r[k]:
                        print(f"\n{nombre} ({len(r[k])}):", *(f"- {'Lámina ' + str(x['lamina']) + ', ' if x['lamina'] else ''}{x['que']}: {x['detalle']}" for x in r[k]), sep="\n")
                print("\nNada que arreglar en lo que se puede medir. Falta mirar las capturas" if not r["arregla"] else "")
            sys.exit(1 if r["arregla"] else 0)
    except Falta as f:
        sys.exit(str(f))
    except BrokenPipeError:
        os._exit(0)  # quien leía la salida ya terminó
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as e:
        sys.exit(f"No pude leer un archivo: {e}")
    except (TypeError, ValueError, KeyError, AttributeError, subprocess.SubprocessError) as e:
        sys.exit(f"Un archivo no tiene la forma esperada ({type(e).__name__}: {str(e)[:120]})")


if __name__ == "__main__":
    main()
