"""Piezas para armar una escena en Blender por código. No se corre a mano: lo llama taller.py.

Tu archivo define  escena(t)  para un lugar con luces, o  cuadro(t, k, n)  para un objeto suelto, y usa lo de aquí como  t.torno(...) .
Metros, con z hacia arriba. La cámara mira hacia +y: lo que está lejos tiene y grande. Todo color va en luz lineal, de 0 a 1.
"""
import json
import math
import random
import sys

import bpy
import numpy as np
from mathutils import Vector, noise

CAMARAS, TOCA = {}, {}
AZAR = random.Random(7)

# color, rugoso, metal, pelusa, barniz, relieve, escala del relieve
BASE = {
    "terciopelo": ((.20, .018, .022), .75, 0, .9, 0, .25, 240), "tela": ((.45, .40, .34), .85, 0, .4, 0, .35, 220), "fieltro": ((.30, .34, .20), .95, 0, .7, 0, .6, 150),
    "madera": ((.16, .070, .032), .62, 0, 0, 0, .30, 26), "madera_clara": ((.46, .28, .15), .60, 0, 0, 0, .25, 30), "barro": ((.42, .15, .075), .88, 0, 0, 0, .45, 60),
    "ceramica": ((.72, .69, .63), .22, 0, 0, .5, .05, 20), "yeso": ((.70, .67, .62), .92, 0, 0, 0, .35, 24), "cuero": ((.20, .085, .045), .52, 0, 0, .1, .5, 130),
    "goma": ((.80, .10, .06), .45, 0, 0, .15, .04, 50), "plastico": ((.10, .30, .60), .35, 0, 0, .3, 0, 1), "papel": ((.80, .77, .70), .95, 0, 0, 0, .18, 90),
    "piedra": ((.22, .21, .20), .85, 0, 0, 0, .8, 14), "tierra": ((.060, .034, .020), .98, 0, .2, 0, 1., 38), "laton": ((.55, .36, .16), .42, 1, 0, 0, .05, 30),
    "acero": ((.56, .57, .58), .30, 1, 0, 0, .05, 40), "negro": ((.006, .006, .007), .85, 0, 0, 0, 0, 1),
}


def _nodos(nombre):
    m = bpy.data.materials.new(nombre)
    m.use_nodes = True
    return m, m.node_tree.nodes, m.node_tree.links


def mat(base="yeso", color=None, rugoso=None, relieve=None, uso=.35, deja_pasar=0, por_dentro=0):
    """Un material. uso: cuánto varía por gastado. deja_pasar: luz que lo atraviesa, como una hoja o un papel. por_dentro: cera, piel, fruta."""
    c, r, metal, pelusa, barniz, rel, esc = BASE[base]
    c, r, rel = color or c, r if rugoso is None else rugoso, rel if relieve is None else relieve
    m, N, L = _nodos(base)
    p = N["Principled BSDF"]
    for k, v in (("Base Color", (*c, 1)), ("Roughness", r), ("Metallic", metal), ("Sheen Weight", pelusa), ("Sheen Roughness", .35), ("Coat Weight", barniz), ("Coat Roughness", .12), ("Subsurface Weight", por_dentro), ("Subsurface Scale", .05)):
        p.inputs[k].default_value = v
    co = N.new("ShaderNodeTexCoord")
    if uso:   # nada es de un solo color: zonas más claras y más oscuras
        t = N.new("ShaderNodeTexNoise"); t.inputs["Scale"].default_value = 4; t.inputs["Detail"].default_value = 4; L.new(co.outputs["Object"], t.inputs["Vector"])
        g = N.new("ShaderNodeMapRange"); g.inputs["To Min"].default_value = 1 - uso; g.inputs["To Max"].default_value = 1 + uso; L.new(t.outputs[0], g.inputs["Value"])
        h = N.new("ShaderNodeHueSaturation"); h.inputs["Color"].default_value = (*c, 1); L.new(g.outputs[0], h.inputs["Value"]); L.new(h.outputs[0], p.inputs["Base Color"])
    if rel:
        t = N.new("ShaderNodeTexNoise"); t.inputs["Scale"].default_value = esc; t.inputs["Detail"].default_value = 5; L.new(co.outputs["Object"], t.inputs["Vector"])
        if base.startswith("madera"):   # veta: el ruido se estira a lo largo de x
            e = N.new("ShaderNodeMapping"); e.inputs["Scale"].default_value = (.08, 1, 1); L.new(co.outputs["Object"], e.inputs["Vector"]); L.new(e.outputs[0], t.inputs["Vector"])
        b = N.new("ShaderNodeBump"); b.inputs["Strength"].default_value = rel; b.inputs["Distance"].default_value = .01; L.new(t.outputs[0], b.inputs["Height"]); L.new(b.outputs[0], p.inputs["Normal"])
    if deja_pasar:
        q = N.new("ShaderNodeBsdfTranslucent"); q.inputs[0].default_value = (*c, 1); x = N.new("ShaderNodeMixShader"); x.inputs[0].default_value = deja_pasar
        L.new(p.outputs[0], x.inputs[1]); L.new(q.outputs[0], x.inputs[2]); L.new(x.outputs[0], N["Material Output"].inputs[0])
    return m


def vidrio(color=(.92, .97, .95), rugoso=.02):
    m, N, L = _nodos("vidrio")
    p = N["Principled BSDF"]
    for k, v in (("Base Color", (*color, 1)), ("Roughness", rugoso), ("Transmission Weight", 1), ("IOR", 1.45)):
        p.inputs[k].default_value = v
    return m


# ---- formas ----

def malla(nombre, puntos, caras, m, suave=True):
    me = bpy.data.meshes.new(nombre)
    me.from_pydata([tuple(p) for p in puntos], [], caras)
    me.update()
    if suave:
        me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    me.materials.append(m)
    o = bpy.data.objects.new(nombre, me)
    bpy.context.scene.collection.objects.link(o)
    return o


def _pon(o, pos=(0, 0, 0), gira=(0, 0, 0), escala=1):
    o.location = pos
    o.rotation_euler = [math.radians(a) for a in gira]
    o.scale = (escala,) * 3 if isinstance(escala, (int, float)) else escala
    return o


def rejilla(nombre, P, m):
    """Una superficie desde una matriz filas x columnas x 3."""
    a, b = P.shape[:2]
    return malla(nombre, P.reshape(-1, 3), [(i*b+j, i*b+j+1, (i+1)*b+j+1, (i+1)*b+j) for i in range(a-1) for j in range(b-1)], m)


def caja(tam, m, canto=.01, **k):
    """Todo borde real tiene canto: es lo que agarra la luz."""
    x, y, z = (t / 2 for t in tam)
    o = malla("caja", [(a*x, b*y, c*z) for a in (-1, 1) for b in (-1, 1) for c in (-1, 1)], [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)], m)
    b = o.modifiers.new("canto", "BEVEL"); b.width = min(canto, min(tam) * .45); b.segments = 5
    return _pon(o, **k)


def torno(perfil, m, lados=96, **k):
    """Gira un perfil [(radio, altura), ...] como en un torno: macetas, vasos, lámparas, platos. Para que tenga grosor, el perfil sube por fuera y baja por dentro."""
    n = len(perfil)
    P = [(r*math.cos(a), r*math.sin(a), z) for r, z in perfil for a in (2*math.pi*j/lados for j in range(lados))]
    o = malla("torno", P, [(i*lados+j, i*lados+(j+1) % lados, (i+1)*lados+(j+1) % lados, (i+1)*lados+j) for i in range(n-1) for j in range(lados)], m)
    b = o.modifiers.new("canto", "BEVEL"); b.width = .004; b.segments = 3; b.limit_method = "ANGLE"
    return _pon(o, **k)


def esfera(r, m, **k):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=64, ring_count=40, radius=r)
    o = bpy.context.object
    o.data.polygons.foreach_set("use_smooth", [True] * len(o.data.polygons)); o.data.materials.append(m)
    return _pon(o, **k)


def tubo(puntos, r, m, r2=None):
    """Un tubo que pasa por varios puntos y se afina hasta r2: tallos, cables, asas."""
    c = bpy.data.curves.new("tubo", "CURVE"); c.dimensions = "3D"; c.bevel_depth = 1; c.bevel_resolution = 6; c.use_fill_caps = True
    s = c.splines.new("BEZIER"); s.bezier_points.add(len(puntos) - 1)
    for i, (b, p) in enumerate(zip(s.bezier_points, puntos)):
        b.co = p; b.handle_left_type = b.handle_right_type = "AUTO"; b.radius = r + ((r if r2 is None else r2) - r) * i / (len(puntos) - 1)
    c.materials.append(m)
    o = bpy.data.objects.new("tubo", c)
    bpy.context.scene.collection.objects.link(o)
    return o


def piedra(r, m, aspero=.34, semilla=0, **k):
    """Una forma irregular: piedra, carbón, pan, terrón."""
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=5, radius=r)
    o, s = bpy.context.object, Vector((semilla * 7.3, semilla * 3.1, 0))
    for v in o.data.vertices:
        c = v.co / r
        v.co *= 1 + noise.noise(c*1.3 + s)*aspero + noise.noise(c*3.4 - s)*aspero*.4
    o.data.polygons.foreach_set("use_smooth", [True] * len(o.data.polygons)); o.data.materials.append(m)
    return _pon(o, **k)


def cortina(a, b, z0, z1, m, hondo=.13, paso=.34):
    """Un telón entre dos puntos (x, y) del piso, con pliegues desiguales."""
    a, b = np.array(a, float), np.array(b, float); largo = np.linalg.norm(b - a); d = (b - a) / largo; q = np.array([-d[1], d[0]])
    n = int(largo / .02); s = np.linspace(0, largo, n); g = np.random.default_rng(7)
    fase = np.cumsum(g.normal(1, .16, n)) * (s[1] - s[0]) / paso * 2 * math.pi; amp = np.interp(s, np.linspace(0, largo, 40), g.uniform(.65, 1.2, 40)); P = np.zeros((26, n, 3))
    for i, t in enumerate(np.linspace(0, 1, 26)):
        c = np.cos(fase + .35 * np.sin(fase * .23 + t * 1.7)); o = np.sign(c) * np.abs(c)**.72 * hondo * amp * (1.1 - .3 * t)
        P[i, :, 0] = a[0] + d[0]*s + q[0]*o; P[i, :, 1] = a[1] + d[1]*s + q[1]*o; P[i, :, 2] = z0 + (z1 - z0) * t
    return rejilla("cortina", P, m)


def mat_hoja(color=(.045, .16, .035), nervio=(.20, .34, .10)):
    """Hoja con nervios que deja pasar la luz. Cada copia sale de un verde un poco distinto."""
    m, N, L = _nodos("hoja")
    p = N["Principled BSDF"]; p.inputs["Roughness"].default_value = .30; p.inputs["Coat Weight"].default_value = .4
    uv = N.new("ShaderNodeSeparateXYZ"); L.new(N.new("ShaderNodeUVMap").outputs[0], uv.inputs[0]); azar = N.new("ShaderNodeObjectInfo").outputs["Random"]

    def op(cual, *e):
        n = N.new("ShaderNodeMath"); n.operation = cual
        for i, x in enumerate(e):
            if isinstance(x, (int, float)):
                n.inputs[i].default_value = x
            else:
                L.new(x, n.inputs[i])
        return n.outputs[0]
    lado = op("ABSOLUTE", op("SUBTRACT", uv.outputs[1], .5)); diag = op("PINGPONG", op("MULTIPLY", op("SUBTRACT", uv.outputs[0], op("MULTIPLY", lado, .55)), 13.), .5)
    h = N.new("ShaderNodeHueSaturation"); h.inputs["Color"].default_value = (*color, 1); L.new(op("MULTIPLY_ADD", azar, .05, .475), h.inputs["Hue"]); L.new(op("MULTIPLY_ADD", azar, .7, .65), h.inputs["Value"])
    x = N.new("ShaderNodeMix"); x.data_type = "RGBA"; L.new(op("MAXIMUM", op("LESS_THAN", lado, .012), op("LESS_THAN", diag, .035)), x.inputs[0]); L.new(h.outputs[0], x.inputs[6]); x.inputs[7].default_value = (*nervio, 1); L.new(x.outputs[2], p.inputs["Base Color"])
    b = N.new("ShaderNodeBump"); b.inputs["Strength"].default_value = .5; b.inputs["Distance"].default_value = .01; L.new(diag, b.inputs["Height"]); L.new(b.outputs[0], p.inputs["Normal"])
    q = N.new("ShaderNodeBsdfTranslucent"); L.new(x.outputs[2], q.inputs[0]); g = N.new("ShaderNodeMixShader"); g.inputs[0].default_value = .5; L.new(p.outputs[0], g.inputs[1]); L.new(q.outputs[0], g.inputs[2]); L.new(g.outputs[0], N["Material Output"].inputs[0])
    return m


def hoja(largo, ancho, m, cae=.8, onda=.6, punta=.78, **k):
    """Sale del origen hacia +x. cae: cuánto se dobla; con 1,6 se ve marchita. punta: .5 redonda, .78 de lanza."""
    ni, nj, V, F, U = 34, 13, [], [], []
    for i in range(ni):
        t = i / (ni - 1); w = ancho * math.sin(math.pi * t**punta)**.85 * (1 - .12*t)
        for j in range(nj):
            s = j / (nj - 1) * 2 - 1
            V.append((largo*t*(1 - .12*cae*t), s*w, -cae*largo*t*t*.62 + .10*largo*t + abs(s)*w*.34 + onda*math.sin(t*15 + s*2)*abs(s)*w*.10)); U.append((t, j / (nj - 1)))
    F = [(i*nj+j, i*nj+j+1, (i+1)*nj+j+1, (i+1)*nj+j) for i in range(ni-1) for j in range(nj-1)]
    o = malla("hoja", V, F, m); uv = o.data.uv_layers.new(name="UVMap")
    for lo in o.data.loops:
        uv.data[lo.index].uv = U[lo.vertex_index]
    return _pon(o, **k)


def copia(o, **k):
    """Otra igual sin gastar memoria. Para una planta, una fila de butacas, un mosaico."""
    n = o.copy()
    bpy.context.scene.collection.objects.link(n)
    return _pon(n, **k)


def letrero(texto, m, alto=.3, hondo=.03, letra=None, **k):
    c = bpy.data.curves.new("letra", "FONT"); c.body = texto; c.size = alto; c.extrude = hondo; c.bevel_depth = hondo * .15; c.align_x = "CENTER"
    if letra:
        c.font = bpy.data.fonts.load(letra)
    c.materials.append(m)
    o = bpy.data.objects.new("letra", c); bpy.context.scene.collection.objects.link(o)
    return _pon(o, **{"gira": (90, 0, 0), **k})


# ---- luces: cada nombre es una imagen aparte, que la página prende, apaga y tiñe ----

def _grupo(o, nombre):
    if nombre not in [g.name for g in bpy.context.view_layer.lightgroups]:
        bpy.context.view_layer.lightgroups.add(name=nombre)
    o.lightgroup = nombre
    return o


def panel(nombre, pos, mira, tam=1., fuerza=100, color=(1, 1, 1)):
    """Una ventana o un difusor. Grande y cerca, sombra suave; chica y lejos, sombra dura."""
    d = bpy.data.lights.new(nombre, "AREA"); d.energy = fuerza; d.color = color; d.size = tam
    o = bpy.data.objects.new(nombre, d); bpy.context.scene.collection.objects.link(o)
    o.location = pos; o.rotation_euler = (Vector(mira) - Vector(pos)).to_track_quat("-Z", "Y").to_euler()
    return _grupo(o, nombre)


def sol(nombre, viene_de, fuerza=3, color=(1, .86, .68), blando=2):
    d = bpy.data.lights.new(nombre, "SUN"); d.energy = fuerza; d.color = color; d.angle = math.radians(blando)
    o = bpy.data.objects.new(nombre, d); bpy.context.scene.collection.objects.link(o)
    o.rotation_euler = (-Vector(viene_de)).to_track_quat("-Z", "Y").to_euler()
    return _grupo(o, nombre)


def brilla(nombre, objeto, fuerza=20, color=(1, .6, .3), se_ve=True):
    """Vuelve luz a un objeto: un foco, una brasa, una pantalla. se_ve=False alumbra sin salir en la foto."""
    m, N, L = _nodos("luz"); N.clear(); e = N.new("ShaderNodeEmission"); e.inputs[0].default_value = (*color, 1); e.inputs[1].default_value = fuerza
    L.new(e.outputs[0], N.new("ShaderNodeOutputMaterial").inputs[0]); objeto.data.materials.clear(); objeto.data.materials.append(m); objeto.visible_camera = se_ve
    return _grupo(objeto, nombre)


def camara(nombre, pos, mira, lente=35, ancho=1600, alto=900, foco=None, apertura=2.8, sube=0):
    """nombre: «pc» y «cel», una por encuadre. foco: distancia nítida en metros; sin él, todo nítido. apertura: más chica, más desenfoque.
    Para que lo vertical quede vertical, pon pos y mira a la misma altura y corre el encuadre con sube."""
    c = bpy.data.cameras.new(nombre); o = bpy.data.objects.new(nombre, c); bpy.context.scene.collection.objects.link(o)
    o.location = pos; o.rotation_euler = (Vector(mira) - Vector(pos)).to_track_quat("-Z", "Y").to_euler(); c.lens = lente; c.sensor_fit = "HORIZONTAL"; c.shift_y = sube
    if foco:
        c.dof.use_dof = True; c.dof.focus_distance = foco; c.dof.aperture_fstop = apertura
    CAMARAS[nombre] = (o, ancho, alto)


def toca(nombre, *objetos):
    """Lo que se podrá tocar en la foto. La página recibe este nombre."""
    n = TOCA.setdefault(nombre, len(TOCA) + 1)
    for o in objetos:
        o.pass_index = n


# ---- cálculo ----

def _limpia():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    S = bpy.context.scene; CAMARAS.clear(); TOCA.clear(); AZAR.seed(7)
    w = bpy.data.worlds.new("w"); S.world = w; w.use_nodes = True; w.node_tree.nodes["Background"].inputs[0].default_value = (1, 1, 1, 1); w.node_tree.nodes["Background"].inputs[1].default_value = 0
    S.render.engine = "CYCLES"; S.cycles.device = "CPU"; S.cycles.max_bounces = 6; S.cycles.transparent_max_bounces = 12; S.cycles.caustics_reflective = False; S.cycles.sample_clamp_indirect = 5; S.cycles.use_adaptive_sampling = False  # si no, deja a medias la luz que se ve débil en la suma, y la página la usa sola
    V = S.view_layers[0]; V.use_pass_z = True; V.use_pass_normal = True; V.use_pass_object_index = True; V.cycles.denoising_store_passes = True
    S.render.image_settings.media_type = "MULTI_LAYER_IMAGE"; S.render.image_settings.file_format = "OPEN_EXR_MULTILAYER"
    return S


def _saca(S, ruta, ancho, alto, muestras):
    S.render.resolution_x, S.render.resolution_y, S.cycles.samples, S.render.filepath = ancho, alto, muestras, ruta
    bpy.ops.render.render(write_still=True)


def main():
    import importlib.util
    archivo, modo, salida, escala, muestras, cuadros = sys.argv[1], sys.argv[2], sys.argv[3], float(sys.argv[4]), int(sys.argv[5]), int(sys.argv[6])
    spec = importlib.util.spec_from_file_location("obra", archivo); obra = importlib.util.module_from_spec(spec); spec.loader.exec_module(obra)
    yo = sys.modules[__name__]
    S = _limpia()
    if modo == "escena":
        obra.escena(yo)
        if not CAMARAS or not len(bpy.context.view_layer.lightgroups):
            sys.exit("a la escena le falta una t.camara(...) o una luz: t.panel, t.sol o t.brilla")
        ficha = {"luces": [g.name for g in bpy.context.view_layer.lightgroups], "toca": TOCA, "camaras": {}}
        for n, (o, an, al) in CAMARAS.items():
            S.camera, c = o, o.data; w, h = max(64, round(an*escala)), max(64, round(al*escala)); foco, filtro, reb = c.dof.use_dof, S.cycles.filter_width, S.cycles.max_bounces
            c.dof.use_dof = False; S.cycles.filter_width = .01; S.cycles.max_bounces = 0; _saca(S, f"{salida}/{n}-plano.exr", w, h, 1)
            c.dof.use_dof = foco; S.cycles.filter_width = filtro; S.cycles.max_bounces = reb; _saca(S, f"{salida}/{n}.exr", w, h, muestras)
            ficha["camaras"][n] = {"w": w, "h": h, "f": c.lens / 36, "fuga": [.5, .5 - c.shift_y * w / h]}
        json.dump(ficha, open(f"{salida}/ficha.json", "w", encoding="utf-8"), ensure_ascii=False)
    else:   # objeto: parejo de luz, sin fondo, para que lo ilumine la página
        for k in range(cuadros):
            S = _limpia(); S.world.node_tree.nodes["Background"].inputs[1].default_value = 1; S.render.film_transparent = True; S.view_settings.view_transform = "Standard"
            obra.cuadro(yo, k, cuadros)
            if not CAMARAS:
                sys.exit("falta t.camara(\"objeto\", ...) dentro de cuadro(t, k, n)")
            o, an, al = next(iter(CAMARAS.values())); S.camera = o; _saca(S, f"{salida}/c{k:03d}.exr", max(48, round(an*escala)), max(48, round(al*escala)), muestras)


if __name__ == "__main__":
    main()
