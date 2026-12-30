#!/usr/bin/env python3
"""Lleva el documento de un diseño: la idea original, cada decisión con su debate, lo que viene y las correcciones.

  python diseno.py nuevo diseno --entrada idea.json
  python diseno.py decidir diseno --entrada decision.json
  python diseno.py aprobar diseno D1 --quien Ana --palabras "ya, haz lo que recomiendas"
  python diseno.py corregir diseno --quien Ana --palabras "eso se ve plano" --regla "Toda tarjeta lleva sombra y textura" --entrada prueba.json
  python diseno.py sigue diseno --que "Modo noche" --para "leer en la cama" --cuando "después de publicar"
  python diseno.py comprobar diseno --pagina pagina/index.html
  python diseno.py ver diseno

Guarda diseno.json y escribe DISENO.md en la carpeta que le pases. Sale con 0 si todo está bien, con 1 si algo dejó de cumplirse y con 2 si la entrada está incompleta.
Los modelos de idea.json y decision.json están en assets/. Tipos de prueba: existe, no_existe y primera_pantalla llevan sel; texto y sin_texto, dice; color, sin_color y letra, es;
orden, antes y despues; archivo, ruta y dice; ojo, mira. Cualquiera admite en: celular o computadora.
"""
import argparse
import datetime
import hashlib
import json
import pathlib
import re

from navegador import Fallo, abrir, chromium, contexto, pagina, recorrer, salir, servir

TOCA = {"idea": "La idea", "orden": "El orden", "tecnologia": "La tecnología", "estilo": "El estilo", "contenido": "El contenido"}
PIDE_SI = ("idea", "orden", "tecnologia")
DEL_EJEMPLO = ("la primera, pero que no asuste", "ya, ese")
PRUEBAS = {
    "existe": ("sel",), "no_existe": ("sel",), "texto": ("dice",), "sin_texto": ("dice",), "color": ("es",), "sin_color": ("es",),
    "letra": ("es",), "orden": ("antes", "despues"), "primera_pantalla": ("sel",), "archivo": ("ruta",), "ojo": ("mira",),
}

PROBAR = r"""(ps)=>{
 const R=e=>e.getBoundingClientRect(),visto=e=>{const r=R(e);return e.checkVisibility({opacityProperty:true,visibilityProperty:true})&&r.width>0&&r.height>0&&r.right>0&&r.left<innerWidth};
 const limpio=s=>s.toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g,'').replace(/\s+/g,' ').trim();
 const texto=limpio(document.body.innerText+' '+[...document.querySelectorAll('[aria-label],[alt],[placeholder]')].filter(visto).map(e=>(e.getAttribute('aria-label')||'')+' '+(e.getAttribute('alt')||'')+' '+(e.placeholder||'')).join(' '));
 const cv=document.createElement('canvas');cv.width=cv.height=1;const x=cv.getContext('2d',{willReadFrequently:true});
 const rgb=v=>{x.clearRect(0,0,1,1);x.fillStyle='#000';x.fillStyle=v;x.fillRect(0,0,1,1);const d=x.getImageData(0,0,1,1).data;return d[3]<8?null:[d[0],d[1],d[2]]};
 let cols=null,letras=null;
 const estilos=()=>{if(cols)return;cols=[];letras=new Set();for(const e of document.querySelectorAll('html,body,body *')){if(!e.checkVisibility()||e.closest('script,style'))continue;const c=getComputedStyle(e);
   const vs=[c.backgroundColor,c.fill,c.stroke==='none'?null:c.stroke,parseFloat(c.borderTopWidth)>0?c.borderTopColor:null];if([...e.childNodes].some(n=>n.nodeType===3&&n.data.trim())){vs.push(c.color);letras.add(limpio(c.fontFamily.split(',')[0].replace(/["']/g,'')))}
   for(const m of (c.backgroundImage+' '+c.boxShadow).matchAll(/(?:rgba?|hsla?|oklch|oklab|color)\([^()]*\)/g))vs.push(m[0]);
   for(const v of vs){if(!v||v==='none'||/^url|^context/.test(v))continue;const h=rgb(v);if(h)cols.push(h)}}};
 const hay=v=>{estilos();const h=rgb(v);return h&&cols.some(c=>c.every((n,i)=>Math.abs(n-h[i])<=6))};
 const uno=s=>[...document.querySelectorAll(s)].find(visto);
 return ps.map(p=>{try{switch(p.tipo){
  case 'existe':return uno(p.sel)?null:`no está ${p.sel}`;
  case 'no_existe':return uno(p.sel)?`volvió a aparecer ${p.sel}`:null;
  case 'texto':return texto.includes(limpio(p.dice))?null:`ya no dice «${p.dice}»`;
  case 'sin_texto':return texto.includes(limpio(p.dice))?`dice «${p.dice}»`:null;
  case 'color':return hay(p.es)?null:`ya no usa ${p.es}`;
  case 'sin_color':return hay(p.es)?`usa ${p.es}`:null;
  case 'letra':estilos();return letras.has(limpio(p.es))?null:`ya no usa la letra ${p.es}; usa ${[...letras].slice(0,4).join(', ')}`;
  case 'orden':{const a=uno(p.antes),b=uno(p.despues);if(!a||!b)return `no está ${a?p.despues:p.antes}`;return R(a).top<=R(b).top?null:`${p.antes} quedó después de ${p.despues}`}
  case 'primera_pantalla':{const e=uno(p.sel);if(!e)return `no está ${p.sel}`;const r=R(e);return r.top+scrollY<innerHeight&&r.top+scrollY+Math.min(r.height,40)<=innerHeight+1?null:`${p.sel} no se ve sin bajar`}
 }}catch(x){return `el selector no sirve: ${p.sel||p.antes||''}`}return null})}"""


def es_ia(quien):
    return bool(re.match(r"\s*(claude|copilot|chatgpt|gpt|gemini|(la |una )?ia\b|(el |la )?(asistente|agente|modelo)\b)", str(quien or ""), re.I))


def hoy():
    return datetime.date.today().isoformat()


def palabras(t):
    return len(re.findall(r"\w+", t)) if isinstance(t, str) else 0


def huella(d):
    fijo = {k: v for k, v in d.items() if k not in ("huella", "estado", "aprobo")}
    return hashlib.sha256(json.dumps(fijo, ensure_ascii=False, sort_keys=True).encode()).hexdigest()[:16]


def sello(d):
    """La huella de todo junto: avisa si se borró una decisión o se cambiaron las palabras de un sí."""
    return hashlib.sha256(json.dumps({k: d[k] for k in ("idea", "decisiones", "correcciones", "sigue")}, ensure_ascii=False, sort_keys=True).encode()).hexdigest()[:16]


def leer_json(ruta):
    try:
        d = json.loads(pathlib.Path(ruta).read_text(encoding="utf-8-sig"))
    except OSError:
        raise Fallo(f"no encuentro {ruta}") from None
    except ValueError as x:
        raise Fallo(f"{ruta} no es un JSON válido: {x}") from None
    if not isinstance(d, dict):
        raise Fallo(f"{ruta} tiene que ser un objeto, entre llaves")
    return d


def cargar(carpeta):
    r = pathlib.Path(carpeta) / "diseno.json"
    if not r.is_file():
        raise Fallo(f"en {carpeta} no hay diseno.json; empieza con: python diseno.py nuevo {carpeta} --entrada idea.json")
    d = leer_json(r)
    if not isinstance(d.get("idea"), dict) or not all(isinstance(d.get(k), list) for k in ("decisiones", "correcciones", "sigue")):
        raise Fallo(f"{r} está incompleto: lleva idea, decisiones, correcciones y sigue")
    return d


def para_cambiar(carpeta):
    """Lee el documento y se niega a seguir si alguien lo cambió a mano: guardar encima borraría la señal."""
    d = cargar(carpeta)
    if mal := tocado(d):
        raise Fallo("; ".join(mal))
    return d


def tocado(d):
    """Lo que alguien cambió a mano. La huella avisa de un descuido; no es un candado."""
    xs = [("la idea original", d["idea"])] + [(f"{x.get('id')}", x) for x in d["decisiones"]]
    mal = [f"{n} se editó a mano. No se corrige encima: vuelve atrás y agrega una decisión que la reemplace" for n, x in xs if x.get("huella") != huella(x)]
    return mal or ([] if d.get("sello") == sello(d) else ["diseno.json se cambió a mano: falta o cambió una decisión, una regla o las palabras de un sí. Vuelve a la copia anterior"])


def guardar(carpeta, d, sellar=True):
    c = pathlib.Path(carpeta)
    c.mkdir(parents=True, exist_ok=True)
    if sellar:
        d["sello"] = sello(d)
    (c / "diseno.json").write_text(json.dumps(d, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    (c / "DISENO.md").write_text(documento(d), encoding="utf-8")


def falta(e, campos, donde):
    return [f"{donde}: falta {k}, {que}" for k, que in campos.items() if palabras(e.get(k)) < 1]


def revisar_pruebas(ps, donde, con_ojo=False):
    if not isinstance(ps, list) or not ps:
        return [f"{donde}: va al menos una prueba, para saber mañana si se sigue cumpliendo. Tipos: {', '.join(PRUEBAS)}. Si de verdad solo se ve, usa ojo"]
    f = []
    for p in ps:
        if not isinstance(p, dict) or p.get("tipo") not in PRUEBAS:
            f.append(f"{donde}: prueba con tipo desconocido; van {', '.join(PRUEBAS)}")
        else:
            f += [f"{donde}: la prueba {p['tipo']} lleva {k}" for k in PRUEBAS[p["tipo"]] if not str(p.get(k) or "").strip()]
            if p.get("en") not in (None, "celular", "computadora"):
                f.append(f"{donde}: en es «celular» o «computadora», o se omite para probar en los dos")
    if not f and not con_ojo and all(p["tipo"] == "ojo" for p in ps):
        f.append(f"{donde}: todas las pruebas son a ojo y nadie las correrá mañana. Agrega una que corra el script, aunque sea un existe o un sin_texto")
    return f


def quien_dijo(x, donde):
    """Un sí de la persona lleva sus palabras. Sin ellas no se le atribuye."""
    if not isinstance(x, dict) or palabras(x.get("quien")) < 1:
        return [f"{donde}: di quién, y con qué palabras"]
    if not es_ia(x["quien"]) and palabras(x.get("palabras")) < 1:
        return [f"{donde}: si lo dijo {x['quien']}, van sus palabras exactas. Si no lo dijo, pon «Claude» y pídele el sí"]
    if x.get("palabras") in DEL_EJEMPLO:
        return [f"{donde}: «{x['palabras']}» es lo que dice el ejemplo. Van las palabras de tu persona"]
    return []


def nuevo(a):
    c = pathlib.Path(a.carpeta)
    if (c / "diseno.json").exists():
        raise Fallo(f"{c} ya tiene su idea original. Lo que cambie va como decisión, con decidir")
    e = leer_json(a.entrada)
    f = falta(e, {"proyecto": "cómo se llama", "pidio": "lo que pidió, con sus palabras exactas", "de": "quién lo pidió", "logra": "qué tiene que lograr quien entra",
                  "para_quien": "quién la va a usar y desde dónde", "idea": "la idea en una frase"}, "idea")
    if e.get("modo") not in ("propio", "cliente"):
        f.append("idea: modo es «propio» o «cliente»")
    if palabras(e.get("idea")) > 25:
        f.append(f"idea: tiene {palabras(e['idea'])} palabras; si no cabe en 25, todavía son dos ideas")
    partes = e.get("se_nota_en")
    if not isinstance(partes, list) or len({str(x).strip().lower() for x in partes if palabras(x)}) < 3:
        f.append("idea: en se_nota_en van tres partes o más de la página donde la idea se ve, no solo la portada")
    if not isinstance(e.get("no_se_toca"), list):
        f.append("idea: en no_se_toca va una lista con lo que no puede cambiar; puede ir vacía")
    ds = e.get("direcciones", [])
    if e.get("modo") == "propio" and (not isinstance(ds, list) or len(ds) < 3):
        f.append("idea: en algo propio van las tres direcciones que mostraste, también las que perdieron")
    for n, x in enumerate(ds if isinstance(ds, list) else [], 1):
        f += falta(x if isinstance(x, dict) else {}, {"nombre": "cómo se llama", "idea": "en una frase", "gana": "qué gana", "cuesta": "qué cuesta"}, f"dirección {n}")
    if ds and e.get("elegida") not in [x.get("nombre") for x in ds if isinstance(x, dict)]:
        f.append("idea: elegida es el nombre de una de las direcciones")
    f += quien_dijo(e.get("eligio"), "idea.eligio")
    if f:
        raise Fallo("a la idea le falta:\n  - " + "\n  - ".join(f))
    e["fecha"] = e.get("fecha") or hoy()
    e["huella"] = huella(e)
    guardar(c, {"version": 1, "idea": e, "decisiones": [], "correcciones": [], "sigue": [], "comprobado": None})
    print(f"Guardada la idea original de {e['proyecto']}: «{e['idea']}». Ya no se edita; lo que cambie se decide y queda anotado")
    r = next((p for p in c.resolve().parents if (p / ".git").exists()), None)
    if r and not (r / "herramientas" / "cerebro.py").exists():
        print(f"Ojo: {c} está dentro de un repositorio de código, {r.name}. Muévela a tu repositorio de notas o fuera del código, para no subir notas con el código")
    return 0


def decidir(a):
    d, e = para_cambiar(a.carpeta), leer_json(a.entrada)
    f = falta(e, {"que": "qué se decide", "por": "qué lo hizo falta, o quién lo pidió", "porque": "por qué gana la elegida", "cambiaria_si": "qué hecho te haría cambiar de opinión"}, "decisión")
    if e.get("toca") not in TOCA:
        f.append(f"decisión: toca es uno de {', '.join(TOCA)}")
    ops = e.get("opciones") if isinstance(e.get("opciones"), list) else []
    if len(ops) < 2:
        f.append("decisión: van dos opciones o más; dejarlo como está cuenta como una")
    for n, o in enumerate(ops, 1):
        f += falta(o if isinstance(o, dict) else {}, {"nombre": "cómo se llama", "favor": "algo a favor", "contra": "algo en contra"}, f"opción {n}")
    if ops and e.get("elegida") not in [o.get("nombre") for o in ops if isinstance(o, dict)]:
        f.append("decisión: elegida es el nombre de una de las opciones")
    f += revisar_pruebas(e.get("pruebas"), "decisión")
    por_id = {x["id"]: x for x in [*d["decisiones"], *d["correcciones"]]}
    viejas = e.get("reemplaza") or []
    for i in viejas:
        if i not in por_id:
            f.append(f"decisión: reemplaza a {i}, que no existe")
        elif por_id[i]["estado"] != "vigente":
            f.append(f"decisión: {i} no está vigente, está {por_id[i]['estado']}")
    if e.get("aprobo"):
        f.append("decisión: el sí no va aquí. Se pide después de mostrar las opciones y se anota con aprobar")
    if f:
        raise Fallo("a la decisión le falta:\n  - " + "\n  - ".join(f))
    e = {"id": f"D{len(d['decisiones']) + 1}", "fecha": hoy(), **{k: v for k, v in e.items() if k not in ("id", "fecha", "estado", "huella", "aprobo")}}
    e["huella"], e["aprobo"] = huella(e), None
    pide = e["toca"] in PIDE_SI or any(por_id[i].get("toca") in PIDE_SI or i.startswith("R") for i in viejas)
    e["estado"] = "propuesta" if pide else "vigente"
    d["decisiones"].append(e)
    if e["estado"] == "vigente":
        for i in viejas:
            por_id[i]["estado"] = f"reemplazada por {e['id']}"
    guardar(a.carpeta, d)
    print(f"{e['id']} queda {e['estado']}: {e['que']} → {e['elegida']}")
    if e["estado"] == "propuesta":
        print(f"{'Toca ' + TOCA[e['toca']].lower() if e['toca'] in PIDE_SI else 'Reemplaza algo que la persona aprobó o corrigió'}, así que falta su sí: python diseno.py aprobar {a.carpeta} {e['id']} --quien … --palabras …")
    otras = [x for x in d["decisiones"][:-1] if x["estado"] == "vigente" and x["toca"] == e["toca"] and x["id"] not in viejas]
    if otras:
        print("Sigue vigente también, y toca lo mismo: " + "; ".join(f"{x['id']} {x['que']} → {x['elegida']}" for x in otras) + ". Si alguna ya no va, tenía que ir en reemplaza")
    return 0


def aprobar(a):
    d = para_cambiar(a.carpeta)
    if a.id == "idea":
        f = quien_dijo({"quien": a.quien, "palabras": a.palabras}, "aprobar") or (["aprobar: el sí es de la persona, no tuyo"] if es_ia(a.quien) else [])
        if f or a.no:
            raise Fallo(f[0] if f else "si no quiere la idea, no se marca: se muestran otras direcciones y se empieza un documento nuevo")
        d["idea"]["aprobo"] = {"quien": a.quien, "palabras": a.palabras, "fecha": hoy()}
        guardar(a.carpeta, d)
        print("La idea original tiene el sí de " + a.quien)
        return 0
    x = next((x for x in d["decisiones"] if x["id"] == a.id), None)
    if not x:
        raise Fallo(f"no existe {a.id}")
    if x["estado"] != "propuesta":
        raise Fallo(f"{a.id} no espera un sí: está {x['estado']}")
    f = quien_dijo({"quien": a.quien, "palabras": a.palabras}, "aprobar")
    if es_ia(a.quien):
        f = ["aprobar: el sí es de la persona, no tuyo"]
    if f:
        raise Fallo(f[0])
    x["estado"], x["aprobo"] = ("descartada" if a.no else "vigente"), {"quien": a.quien, "palabras": a.palabras, "fecha": hoy()}
    if not a.no:
        for y in [*d["decisiones"], *d["correcciones"]]:
            if y["id"] in (x.get("reemplaza") or []):
                y["estado"] = f"reemplazada por {x['id']}"
    guardar(a.carpeta, d)
    print(f"{x['id']} queda {x['estado']}")
    return 0


def corregir(a):
    d = para_cambiar(a.carpeta)
    f = quien_dijo({"quien": a.quien, "palabras": a.palabras}, "corrección")
    if palabras(a.regla) < 3:
        f.append("corrección: la regla dice qué se hace desde ahora, no solo que estuvo mal")
    ps = leer_json(a.entrada).get("pruebas") if a.entrada else [{"tipo": "ojo", "mira": a.regla}]
    f += revisar_pruebas(ps, "corrección", con_ojo=True)
    if f:
        raise Fallo("; ".join(f))
    d["correcciones"].append({"id": f"R{len(d['correcciones']) + 1}", "fecha": hoy(), "quien": a.quien, "palabras": a.palabras, "regla": a.regla, "pruebas": ps, "estado": "vigente"})
    guardar(a.carpeta, d)
    print(f"{d['correcciones'][-1]['id']}: {a.regla}")
    return 0


def sigue(a):
    d = para_cambiar(a.carpeta)
    if a.hecho:
        x = next((x for x in d["sigue"] if x["id"] == a.hecho), None)
        if not x:
            raise Fallo(f"no existe {a.hecho}")
        x["estado"] = f"hecho el {hoy()}"
    else:
        if palabras(a.que) < 1 or palabras(a.para) < 1:
            raise Fallo("van --que y --para: qué viene y qué gana la persona con eso")
        d["sigue"].append({"id": f"S{len(d['sigue']) + 1}", "fecha": hoy(), "que": a.que, "para": a.para, "cuando": a.cuando or "sin fecha", "toca": a.toca or "", "estado": "pendiente"})
        x = d["sigue"][-1]
    guardar(a.carpeta, d)
    print(f"{x['id']}: {x['que']} ({x['estado']})")
    return 0


def por_comprobar(d):
    vivas = [(x["id"], f"{x['que']} → {x['elegida']}", p) for x in d["decisiones"] if x["estado"] == "vigente" for p in x["pruebas"]]
    return vivas + [(x["id"], x["regla"], p) for x in d["correcciones"] if x["estado"] == "vigente" for p in x["pruebas"]]


def cuenta(d):
    ps = [p for _, _, p in por_comprobar(d)]
    ojo = sum(p["tipo"] == "ojo" for p in ps)
    return f"{len(ps) - ojo} pruebas corridas" + (f" y {ojo} que se miran a ojo" if ojo else "")


def probar(d, b, url, raiz):
    """Corre todas las pruebas vigentes, no solo las del último cambio. Devuelve lo que se rompió y lo que hay que mirar."""
    todo, rotas, mirar = por_comprobar(d), [], []
    for cual in ("celular", "computadora"):
        ctx = contexto(b, cual)
        pg = abrir(ctx, url)
        primera = pg.evaluate(PROBAR, [p for _, _, p in todo if p["tipo"] == "primera_pantalla"])
        recorrer(pg)
        for (i, que, p), mal in zip(todo, pg.evaluate(PROBAR, [p for _, _, p in todo])):
            if p.get("en") and p["en"] != cual:
                continue
            if p["tipo"] == "primera_pantalla":
                continue
            if mal:
                rotas.append((i, que, mal, cual))
        for (i, que, p), mal in zip([x for x in todo if x[2]["tipo"] == "primera_pantalla"], primera):
            if mal and p.get("en", cual) == cual:
                rotas.append((i, que, mal, cual))
        ctx.close()
    for i, que, p in todo:
        if p["tipo"] == "ojo":
            mirar.append(f"{i}: {p['mira']}")
        elif p["tipo"] == "archivo":
            r = raiz / p["ruta"]
            if not r.is_file():
                rotas.append((i, que, f"no está el archivo {p['ruta']}", ""))
            elif p.get("dice") and p["dice"] not in r.read_text(encoding="utf-8", errors="replace"):
                rotas.append((i, que, f"{p['ruta']} ya no dice «{p['dice']}»", ""))
    juntas = {}
    for i, que, mal, cual in rotas:
        juntas.setdefault((i, que, mal), []).append(cual)
    return [f"{i} dejó de cumplirse" + (f" en {' y '.join(c)}" if any(c) else "") + f": {mal}. Se había decidido: {que}" for (i, que, mal), c in juntas.items()], mirar


def anotar_comprobacion(carpeta, d, rotas, mirar, html):
    d["comprobado"] = {"fecha": datetime.datetime.now().strftime("%Y-%m-%d %H:%M"), "pagina": html.name, "pruebas": cuenta(d), "rotas": rotas, "a_ojo": mirar}
    guardar(carpeta, d, sellar=False)


def comprobar(a):
    d, html = cargar(a.carpeta), pagina(a.pagina)
    rotas = tocado(d)
    with servir(html) as url, chromium() as b:
        r, mirar = probar(d, b, url, html.parent)
    rotas += r
    anotar_comprobacion(a.carpeta, d, rotas, mirar, html)
    esperan = [x["id"] for x in d["decisiones"] if x["estado"] == "propuesta"]
    for titulo, xs in (("Dejó de cumplirse", rotas), ("Míralo en las capturas, que el script no puede", mirar), ("Esperan el sí de la persona", esperan)):
        if xs:
            print(titulo + ":\n" + "\n".join(f"  - {x}" for x in xs))
    print(f"Lo decidido: {cuenta(d)}, {len(rotas)} con problema")
    return 1 if rotas else 0


def documento(d):
    i, t = d["idea"], []
    vivas = [x for x in d["decisiones"] if x["estado"] == "vigente"]
    cambios = [x for x in vivas if x["toca"] == "idea"]
    t += [f"# {i['proyecto']}: documento de diseño", "", "> Lo escribe `diseno.py`; no se edita a mano. Para cambiar algo se agrega una decisión, y lo anterior queda marcado.", "",
          "## La idea original", "", f"**{i['idea']}**", "",
          f"- Lo pidió {i['de']}, el {i['fecha']}: «{i['pidio']}»", f"- Tiene que lograr: {i['logra']}", f"- Para quién: {i['para_quien']}", f"- Modo: {i['modo']}",
          f"- Se nota en: {'; '.join(i['se_nota_en'])}", f"- No se toca: {'; '.join(i['no_se_toca']) or 'nada en especial'}"]
    e = i.get("aprobo") or i["eligio"]
    t += [f"- Aprobada por {e['quien']}: «{e['palabras']}»" if palabras(e.get("palabras")) and not es_ia(e["quien"]) else f"- La eligió {e['quien']}; falta el sí de {i['de']}", f"- Huella: `{i['huella']}`", ""]
    if i.get("direcciones"):
        t += ["| Dirección | La idea | Gana | Cuesta |", "|---|---|---|---|"]
        t += [f"| {'**' + x['nombre'] + '** (elegida)' if x['nombre'] == i.get('elegida') else x['nombre']} | {x['idea']} | {x['gana']} | {x['cuesta']} |".replace("\n", " ") for x in i["direcciones"]] + [""]
    t += ["## El diseño de hoy", "", "La idea sigue como se pidió." if not cambios else "Decisiones que tocaron la idea desde el pedido: " + "; ".join(f"{x['id']} ({x['elegida']})" for x in cambios) + ".", ""]
    for k, nombre in TOCA.items():
        xs = [x for x in vivas if x["toca"] == k]
        if xs:
            t += [f"**{nombre}**", ""] + [f"- {x['id']}. {x['que']}: **{x['elegida']}**, porque {x['porque'][0].lower() + x['porque'][1:]}" for x in xs] + [""]
    if d["correcciones"]:
        t += ["## Reglas que salieron de una corrección", ""] + [f"- {x['id']}. {x['regla']}. {x['quien']} dijo: «{x['palabras']}» ({x['fecha']})" + (f" **{x['estado'].capitalize()}**" if x["estado"] != "vigente" else "") for x in d["correcciones"]] + [""]
    t += ["## Lo que viene", ""]
    t += [f"- {x['id']}. {x['que']}, para {x['para']}. Cuándo: {x['cuando']}." + (f" Toca {TOCA[x['toca']].lower()}: se debate antes de hacerlo." if x.get("toca") in PIDE_SI else "") + (f" **{x['estado'].capitalize()}**" if x["estado"] != "pendiente" else "") for x in d["sigue"]] or ["Nada anotado todavía."]
    esperan = [x for x in d["decisiones"] if x["estado"] == "propuesta"]
    if esperan:
        t += ["", "**Esperan un sí**", ""] + [f"- {x['id']}. {x['que']}: propongo {x['elegida']}" for x in esperan]
    t += ["", "## Cómo se llegó hasta aquí", ""]
    if not d["decisiones"]:
        t += ["Todavía no se ha decidido nada después de la idea original."]
    for x in d["decisiones"]:
        t += [f"### {x['id']}. {x['que']}", "", f"{x['fecha']}. Estado: **{x['estado']}**. Toca {TOCA[x['toca']].lower()}." + (f" Reemplaza a {', '.join(x['reemplaza'])}." if x.get("reemplaza") else ""), "", f"Por qué se abrió: {x['por']}", "",
              "| Opción | A favor | En contra |", "|---|---|---|"]
        t += [f"| {'**' + o['nombre'] + '** (elegida)' if o['nombre'] == x['elegida'] else o['nombre']} | {o['favor']} | {o['contra']} |".replace("\n", " ") for o in x["opciones"]]
        t += ["", f"- Gana porque: {x['porque']}", f"- Cambiaría si: {x['cambiaria_si']}"]
        t += [f"- {x['aprobo']['quien']}, el {x['aprobo']['fecha']}: «{x['aprobo'].get('palabras') or 'sin palabras de la persona'}»"] if x.get("aprobo") else []
        t += [f"- Se comprueba con: {'; '.join(en_palabras(p) for p in x['pruebas'])}", ""]
    c = d.get("comprobado")
    t += ["", "## Última comprobación", "", (f"{c['fecha']}, sobre `{c['pagina']}`: {c['pruebas']}, {len(c['rotas'])} con problema." if c else "Todavía no se comprueba contra la página.")]
    if c:
        t += [""] * bool(c["rotas"] or c["a_ojo"]) + [f"- {x}" for x in c["rotas"]] + [f"- A ojo, {x}" for x in c["a_ojo"]]
    return "\n".join(t) + "\n"


def en_palabras(p):
    k = p["tipo"]
    return {"existe": f"está `{p.get('sel')}`", "no_existe": f"no está `{p.get('sel')}`", "texto": f"dice «{p.get('dice')}»", "sin_texto": f"no dice «{p.get('dice')}»",
            "color": f"usa {p.get('es')}", "sin_color": f"no usa {p.get('es')}", "letra": f"usa la letra {p.get('es')}", "orden": f"`{p.get('antes')}` va antes de `{p.get('despues')}`",
            "primera_pantalla": f"`{p.get('sel')}` se ve sin bajar", "archivo": f"está {p.get('ruta')}" + (f" y dice «{p['dice']}»" if p.get("dice") else ""), "ojo": f"a ojo: {p.get('mira')}"}[k]


def ver(a):
    d = cargar(a.carpeta)
    i = d["idea"]
    print(f"{i['proyecto']} ({i['modo']}). Idea original, {i['fecha']}: {i['idea']}\nPidió {i['de']}: «{i['pidio']}»")
    for x in d["decisiones"]:
        print(f"{x['id']} [{x['estado']}] toca {x['toca']}: {x['que']} → {x['elegida']}")
    for x in d["correcciones"]:
        print(f"{x['id']} [{x['estado']}] regla: {x['regla']}")
    for x in d["sigue"]:
        print(f"{x['id']} [{x['estado']}] viene: {x['que']}")
    for x in tocado(d):
        print("Ojo: " + x)
    return 0


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    s = p.add_subparsers(dest="orden", required=True)
    def nueva(nombre, funcion, ayuda):
        q = s.add_parser(nombre, help=ayuda)
        q.add_argument("carpeta", help="la carpeta del documento")
        q.set_defaults(f=funcion)
        return q
    nueva("nuevo", nuevo, "guarda la idea original").add_argument("--entrada", required=True)
    nueva("decidir", decidir, "anota una decisión con sus opciones").add_argument("--entrada", required=True)
    q = nueva("aprobar", aprobar, "anota el sí o el no de la persona a una propuesta")
    q.add_argument("id", help="D1, D2… o idea, si la idea original quedó sin su sí")
    q.add_argument("--quien", required=True)
    q.add_argument("--palabras", required=True)
    q.add_argument("--no", action="store_true", help="la persona dijo que no")
    q = nueva("corregir", corregir, "convierte una corrección en regla")
    q.add_argument("--quien", required=True)
    q.add_argument("--palabras", required=True)
    q.add_argument("--regla", required=True)
    q.add_argument("--entrada", help='un JSON con {"pruebas": [...]}')
    q = nueva("sigue", sigue, "anota lo que viene, o lo marca hecho")
    q.add_argument("--que")
    q.add_argument("--para")
    q.add_argument("--cuando")
    q.add_argument("--toca", choices=list(TOCA))
    q.add_argument("--hecho", metavar="S1")
    nueva("comprobar", comprobar, "corre todas las pruebas de lo decidido").add_argument("--pagina", required=True)
    nueva("ver", ver, "resumen en pocas líneas")
    a = p.parse_args()
    return a.f(a)


if __name__ == "__main__":
    salir(main)
