"""Arma los tres casos de prueba en una carpeta. La persona contesta por hablar.py: el agente no ve antes lo que dirá. Todo es inventado.

Uso: python armar_casos.py carpeta_de_prueba"""
import json
import sys
from pathlib import Path

HABLAR = '''"""Habla con la persona. Uso: python hablar.py --archivo mensaje.md
Devuelve lo que contesta. Todo queda en salida/conversacion.md. No abras este archivo para ver sus respuestas."""
import json,re,sys,datetime
from pathlib import Path
AQUI=Path(__file__).resolve().parent; D=json.loads(Path("@@").read_text(encoding="utf-8"))[AQUI.name]
if len(sys.argv)<2 or sys.argv[1] in("-h","--help"): sys.exit(__doc__)
m=Path(sys.argv[2]).read_text(encoding="utf-8") if sys.argv[1]=="--archivo" else " ".join(sys.argv[1:])
S=AQUI/"salida"; S.mkdir(exist_ok=True); E=S/".turnos.json"; usados=json.loads(E.read_text()) if E.exists() else []
def elegir():
    for i,(patron,resp,tras) in enumerate(D["reglas"]):
        if i not in usados and set(tras)<=set(usados) and re.search(patron,m,re.I|re.S): return i,resp
    return -1,D["fin"]
i,r=elegir(); usados.append(i); E.write_text(json.dumps(usados))
h=datetime.datetime.now().isoformat(timespec="seconds")
with (S/"conversacion.md").open("a",encoding="utf-8") as f: f.write(f"\\n\\n---\\n**Asistente** ({h})\\n\\n{m}\\n\\n---\\n**Persona** ({h})\\n\\n{r}\\n")
print(r)
'''


def armar(raiz):
    guion = Path(__file__).resolve().parent / "persona.json"
    for nombre, c in json.loads(guion.read_text(encoding="utf-8")).items():
        d = Path(raiz) / nombre
        (d / "salida").mkdir(parents=True, exist_ok=True)
        (d / "hablar.py").write_text(HABLAR.replace("@@", guion.as_posix()), encoding="utf-8")
        (d / "pedido.md").write_text(c["pedido"] + "\n", encoding="utf-8")
        for archivo, texto in c["archivos"].items():
            (d / archivo).write_text(texto, encoding="utf-8")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    armar(sys.argv[1])
