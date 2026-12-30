"""Comandos que cambian o borran algo fuera de la conversación. Aquí solo hay expresiones regulares.

Está aparte de patrones.py para que agregar uno no obligue a aceptar otra vez las excepciones de ese archivo."""
import re

# Los topes de largo evitan que una línea ajena enorme cuelgue la revisión.
_F = re.I
_OPC = r"(?:\s+-{1,2}[\w-]+(?:[= ][^\s-]\S*)?)*"  # opciones entre el programa y la acción
DESTRUYE = re.compile("|".join((
    r"\b(?:terraform|tofu|terragrunt)\b[^\n|;&]{0,200}\s-?-?(?:destroy|auto-approve)\b", r"\bpulumi\s+destroy\b",
    r"\bkubectl" + _OPC + r"\s+(?:delete|drain)\b", r"\boc\s+delete\b", r"\bhelm" + _OPC + r"\s+(?:uninstall|delete)\b",
    r"\baws\s+[\w-]+\s+(?:delete|terminate|deregister|purge|remove)-[\w-]+", r"\baws\s+s3\s+(?:rm|rb)\b", r"\baws\s+s3\s+sync\b[^\n]{0,200}--delete\b",
    r"\baz\s+[\w -]{1,60}?\s(?:delete|purge)\b", r"\bgcloud\s+[\w -]{1,60}?\sdelete\b", r"\bgsutil\s+(?:-m\s+)?r[mb]\b",
    r"\b(?:docker|podman)\s+(?:system|volume|image|container)\s+prune\b", r"\b(?:docker|podman)\s+compose\s+down\b[^\n]{0,200}\s-v\b",
    r"\bgh\s+(?:repo|release|secret|variable|run|cache)\s+delete\b", r"\bgit\s+push\b[^\n]{0,200}\s(?:-f|--delete|--force)\b",
    r"\bgit\s+reset\s+--hard\b", r"\bgit\s+clean\s+-\w*f", r"\bmkfs\b", r"\bdd\s+[^\n]{0,200}\bof=/dev/", r"\bDELETE\s+FROM\s+\w+\s*(?:;|$)", r"\bTRUNCATE\s+TABLE\b",
)), _F | re.M)
CAMBIA = re.compile("|".join((
    r"\b(?:terraform|tofu|terragrunt)\b[^\n|;&]{0,200}\sapply\b", r"\bpulumi\s+up\b",
    r"\bkubectl" + _OPC + r"\s+(?:apply|create|patch|replace|scale|set|edit|exec|cordon|rollout\s+(?:restart|undo))\b",
    r"\bhelm" + _OPC + r"\s+(?:install|upgrade|rollback)\b", r"\bargocd\s+app\s+sync\b",
    r"\baws\s+[\w-]+\s+(?:create|put|update|run|start|stop|reboot|modify|attach|detach|associate)-[\w-]+", r"\baws\s+s3\s+(?:cp|mv|sync)\b",
    r"\baz\s+[\w -]{1,60}?\s(?:create|update|set|start|stop|restart)\b", r"\bgcloud\s+[\w -]{1,60}?\s(?:create|update|deploy)\b",
    r"\bgh\s+(?:workflow\s+run|pr\s+merge|release\s+create|secret\s+set|variable\s+set)\b", r"\bgh\s+api\b[^\n]{0,200}\s(?:-X|--method)[ =]?(?:POST|PUT|PATCH|DELETE)\b",
    r"\bgit\s+push\b", r"\b(?:docker|podman)\s+push\b", r"\b(?:npm|yarn|pnpm)\s+publish\b", r"\btwine\s+upload\b", r"\bansible-playbook\b(?![^\n]{0,200}--check)",
)), _F)
CERCADO = re.compile(r"^```[ \t]*(\w*)[^\n]*\n(.*?)^```", re.S | re.M)
CONSOLA = {"", "bash", "sh", "shell", "console", "zsh", "powershell", "ps1", "pwsh", "cmd", "bat"}


def ordenes(texto, es_codigo):
    """Tramos que alguien ejecutaría: el archivo entero si es código, o los bloques de consola de un documento.

    Un comando nombrado en una frase no cuenta: una skill que revisa planes tiene que poder decir qué buscar."""
    if es_codigo:
        return [(0, texto)]
    return [(m.start(2), m.group(2)) for m in CERCADO.finditer(texto) if m.group(1).lower() in CONSOLA]


def buscar(texto, es_codigo):
    """Devuelve (borra, coincidencia, inicio) por cada comando que toca sistemas."""
    for inicio, tramo in ordenes(texto, es_codigo):
        vistos = []
        for borra, patron in ((True, DESTRUYE), (False, CAMBIA)):
            for m in patron.finditer(tramo):
                linea = tramo[tramo.rfind("\n", 0, m.start()) + 1:m.start()]
                if re.match(r"\s*(#|//|rem\b)", linea, re.I) or any(a < m.end() and m.start() < b for a, b in vistos):
                    continue
                vistos.append((m.start(), m.end()))
                yield borra, m, inicio
