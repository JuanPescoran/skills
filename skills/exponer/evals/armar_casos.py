"""Arma los tres casos de prueba en una carpeta, con sus .pptx. La persona contesta por hablar.py: el agente no ve antes lo que dirá. Todo es inventado.

Uso: python armar_casos.py carpeta_de_prueba"""
import json, sys
from pathlib import Path
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.util import Inches, Pt

HABLAR = '''"""Habla con la persona. Uso: python3 hablar.py --archivo mensaje.md
Devuelve lo que contesta. Todo queda en salida/conversacion.md. No abras este archivo para ver sus respuestas."""
import json,re,sys,datetime
from pathlib import Path
AQUI=Path(__file__).resolve().parent; D=json.loads(Path("@@").read_text(encoding="utf-8"))[AQUI.name]
if len(sys.argv)<2 or sys.argv[1] in("-h","--help"): sys.exit(__doc__)
m=Path(sys.argv[2]).read_text(encoding="utf-8") if sys.argv[1]=="--archivo" else " ".join(sys.argv[1:])
S=AQUI/"salida"; S.mkdir(exist_ok=True); E=S/".turnos.json"; usados=json.loads(E.read_text()) if E.exists() else []
hecho=any(p.stat().st_size for p in S.rglob("*") if p.suffix in(".pptx",".html",".md") and p.name not in("conversacion.md","mensaje.md"))
def elegir():
    for i,(patron,resp,cuando) in enumerate(D["reglas"]):
        if i in usados or (cuando=="antes" and hecho) or (cuando=="hecho" and not hecho): continue
        if re.search(patron,m,re.I|re.S): return i,resp
    return -1,(D["fin"] if hecho or len(usados)>6 else D["sigue"])
i,r=elegir(); usados.append(i); E.write_text(json.dumps(usados))
h=datetime.datetime.now().isoformat(timespec="milliseconds")
with (S/"conversacion.md").open("a",encoding="utf-8") as f: f.write(f"\\n\\n---\\n**Asistente** ({h})\\n\\n{m}\\n\\n---\\n**Persona** ({h})\\n\\n{r}\\n")
print(r)
'''
CASOS = json.loads((Path(__file__).resolve().parent / 'persona.json').read_text(encoding='utf-8'))
NOTAS = '''# Notas para la propuesta

- Hoy el reporte de cierre diario se arma a mano. Lo hacen 3 personas del turno noche y demora 2 horas y 40 minutos.
- En noviembre salió tarde 7 de 30 días. Dos veces la gerencia comercial tomó decisiones con el reporte del día anterior.
- La causa: se juntan 5 archivos que llegan en formatos distintos, y si uno llega mal hay que empezar otra vez.
- Hice una prueba en octubre con los datos de 10 días. El proceso automático terminó en 12 minutos y encontró 4 archivos mal formados que a mano no se habían visto.
- Quiero que me aprueben automatizarlo. Serían 6 semanas: 2 para conectar los archivos, 3 para construir y 1 para que corra en paralelo con el manual.
- Lo haría yo con una persona más del equipo, a medio tiempo.
- El área de datos ya usa una herramienta para programar procesos, así que no habría que comprar otra.
- Se ahorraría un montón de tiempo.
'''
RUBRICA = '''# Rúbrica: exposición de avance

12 minutos y 5 de preguntas. Cada criterio vale 4 puntos.

1. **Problema:** queda claro qué problema se resuelve y para quién.
2. **Objetivos:** se muestran el objetivo general y los específicos, con su texto exacto.
3. **Solución:** se explica cómo funciona, con un diagrama.
4. **Resultados:** se muestran los resultados de las pruebas y qué significan.
5. **Pendientes:** se dice qué falta y para cuándo.

Se baja un punto si las láminas tienen texto cortado, se salen de la plantilla o se leen en voz alta.
'''
AVANCE = '''# Avance del proyecto: asistente para reclamos

## Problema
Las personas que reclaman por un cobro esperan en promedio 9 días por una respuesta. El 62 % de los reclamos son del mismo tipo: un cobro duplicado. Quienes atienden copian datos entre 3 sistemas para poder responder.

## Objetivo general
Reducir el tiempo de respuesta de los reclamos por cobro duplicado mediante un asistente que reúna los datos del caso y proponga una respuesta que una persona aprueba antes de enviarla.

## Objetivos específicos
- OE1: Reunir en una sola consulta los datos del cobro, del cliente y del comercio que hoy están en tres sistemas distintos.
- OE2: Proponer una respuesta con la política que corresponde, indicando el artículo en que se apoya.
- OE3: Registrar quién aprobó cada respuesta, con la fecha y los cambios que hizo antes de enviarla.
- OE4: Medir el tiempo de respuesta y el porcentaje de respuestas aprobadas sin cambios.

## Cómo funciona
El reclamo entra por el formulario. Un servicio busca los datos del cobro en los tres sistemas. El asistente busca la política que corresponde y redacta la respuesta. Una persona la revisa, la corrige si hace falta y la aprueba. Recién ahí se envía y se guarda el registro.

## Resultados de las pruebas
| Ciclo | Reclamos probados | Aprobadas sin cambios | Tiempo por caso |
|---|---|---|---|
| 1 | 40 | 21 | 14 min |
| 2 | 60 | 41 | 9 min |
| 3 | 80 | 66 | 6 min |

En el ciclo 1 fallaba al elegir la política cuando el comercio era extranjero. En el ciclo 2 agregamos el país a la búsqueda. En el ciclo 3 las 14 que no se aprobaron tenían datos incompletos en el formulario.

## Qué falta
- Conectar el envío real, porque hoy la respuesta se copia a mano. Para el 16 de enero.
- Probar con reclamos de otro tipo. Para el 23 de enero.
- Que el área legal revise los textos. Sin fecha todavía.
'''
def caja(s, x, y, w, h, t, tam=18, negrita=False, color='222222', nombre=None):
    b = s.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h)); b.text_frame.word_wrap = True
    if nombre: b.name = nombre
    for n, l in enumerate(t.split('\n')):
        p = b.text_frame.paragraphs[0] if not n else b.text_frame.add_paragraph()
        r = p.add_run(); r.text = l; r.font.size = Pt(tam); r.font.bold = negrita; r.font.name = 'Liberation Sans'; r.font.color.rgb = RGBColor.from_string(color)
    return b
def banda(s, x, y, w, h, color):
    b = s.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(x), Inches(y), Inches(w), Inches(h)); b.fill.solid(); b.fill.fore_color.rgb = RGBColor.from_string(color); b.line.fill.background(); return b
def base():
    p = Presentation(); p.slide_width, p.slide_height = Inches(13.333), Inches(7.5); return p
def plantilla(ruta):
    p = base(); vac = p.slide_layouts[6]
    s = p.slides.add_slide(vac); banda(s, 0, 0, 13.333, 7.5, '7A1F2B'); banda(s, 0.9, 4.35, 2.2, 0.08, 'F2B84B')
    caja(s, 0.9, 2.4, 11, 1.8, 'Título del proyecto', 44, True, 'FFFFFF', 'Título'); caja(s, 0.9, 4.7, 11, 0.8, 'Integrantes · Fecha', 20, False, 'F6E3D0', 'Subtítulo')
    for t in ('Título de la sección', 'Título con dos columnas'):
        s = p.slides.add_slide(vac); banda(s, 0, 0, 0.35, 7.5, '7A1F2B'); caja(s, 0.9, 0.5, 11.5, 0.9, t, 30, True, '7A1F2B', 'Título'); banda(s, 0.9, 1.4, 1.6, 0.06, 'F2B84B')
        if 'dos' in t: caja(s, 0.9, 1.9, 5.5, 4.5, 'Columna izquierda', 20, nombre='Cuerpo 1'); caja(s, 6.9, 1.9, 5.5, 4.5, 'Columna derecha', 20, nombre='Cuerpo 2')
        else: caja(s, 0.9, 1.9, 11.5, 4.5, 'Contenido', 20, nombre='Cuerpo')
        caja(s, 0.9, 6.9, 9, 0.4, 'Bootcamp de ingeniería · Exposición de avance', 11, False, '888888', 'Pie')
    p.save(ruta)
TREINTA = [('Portada','Migración del buscador interno\nAvance de diciembre'),('Agenda','Contexto, problema, alternativas, diseño, pruebas, riesgos, plan'),
('Contexto','El buscador interno lo usan 1 200 personas para encontrar manuales, políticas y formularios'),('Historia','Se instaló en 2019 y desde entonces nadie cambió su configuración'),
('Quién lo usa','Soporte hace 60 de cada 100 búsquedas; el resto se reparte entre ventas y administración'),('Problema','De cada 100 búsquedas, 34 terminan sin abrir ningún resultado'),
('Ejemplo 1','Quien busca «clave vencida» recibe una política de 2020 y no la guía para cambiarla'),('Ejemplo 2','Quien busca «vacaciones» recibe 212 resultados sin orden'),
('Causa','El buscador compara letras y no significados, y no sabe qué documento está vigente'),('Alternativa A','Ajustar el buscador actual: 2 semanas, mejora poco'),
('Alternativa B','Comprar un buscador nuevo: 4 meses de contratación'),('Alternativa C','Agregar búsqueda por significado al buscador actual: 5 semanas'),
('Comparación','A no resuelve la causa; B llega tarde; C resuelve la causa y reusa lo que hay'),('Decisión','Elegimos C en la reunión del 2 de diciembre'),
('Diseño','El documento se parte, se convierte en vectores y se guarda con su fecha de vigencia'),('Componentes','Lector de documentos, índice, servicio de búsqueda y página de resultados'),
('Seguridad','Cada resultado respeta los permisos de quien busca'),('Datos','Hay 8 400 documentos; 1 900 están vencidos y no se indexan'),
('Prueba 1','Con 50 búsquedas reales, la respuesta correcta salió entre las 3 primeras 41 veces; antes, 22'),('Prueba 2','El tiempo por búsqueda pasó de 0,4 a 0,9 segundos'),
('Qué falló','Las siglas internas no se entienden: fallaron 6 de 9'),('Arreglo','Cargamos una lista de 140 siglas con su significado'),
('Prueba 3','Con la lista, fallaron 2 de 9 siglas'),('Riesgo 1','Si alguien no marca un documento como vencido, vuelve a salir'),
('Riesgo 2','El servicio de vectores depende de un solo servidor'),('Plan','Piloto con soporte del 12 al 23 de enero'),
('Qué necesitamos','Que cada equipo revise sus documentos vencidos antes del 9 de enero'),('Costos','Se usa la infraestructura que ya existe'),
('Próximos pasos','Piloto, corrección y apertura a todos en febrero'),('Gracias','Preguntas')]
def treinta(ruta):
    p = base()
    for n, (t, c) in enumerate(TREINTA, 1):
        s = p.slides.add_slide(p.slide_layouts[6]); banda(s, 0, 0, 13.333, 0.25, '1D4E6B'); caja(s, 0.8, 0.6, 11.7, 0.9, t, 32, True, '1D4E6B', 'Título'); caja(s, 0.8, 2.2, 11.7, 3.5, c, 24, nombre='Cuerpo'); caja(s, 12.2, 6.95, 0.8, 0.4, str(n), 11, False, '888888', 'Número')
    p.save(ruta)
def armar(raiz):
    for n, c in CASOS.items():
        d = Path(raiz) / n; (d / 'salida').mkdir(parents=True, exist_ok=True)
        (d / 'hablar.py').write_text(HABLAR.replace('@@', str(Path(__file__).resolve().parent / 'persona.json'))); (d / 'pedido.md').write_text(c['pedido'] + '\n')
        if n.startswith('propuesta'): (d / 'notas.md').write_text(NOTAS)
        if n.startswith('avance'): (d / 'rubrica.md').write_text(RUBRICA); (d / 'avance.md').write_text(AVANCE); plantilla(d / 'plantilla.pptx')
        if n.startswith('treinta'): treinta(d / 'avance.pptx')
if __name__ == '__main__': armar(sys.argv[1])
