"""Patrones que busca revisar_skill.py. Aquí solo hay expresiones regulares: nada de este archivo se ejecuta.

Los topes de largo, como {0,400}, evitan que una línea ajena enorme cuelgue la revisión.
Están aparte para que las excepciones de seguridad cubran únicamente esta lista y no la lógica."""
import re

SECRETO = re.compile(r"AKIA[0-9A-Z]{16}|gh[pousr]_[A-Za-z0-9]{36}|github_pat_\w{20,}|\bsk-[A-Za-z0-9_-]{20,}"
                     r"|xox[baprs]-[\w-]{10,}|-----BEGIN [A-Z ]*PRIVATE KEY|AccountKey=[\w+/=]{20,}"
                     r"|\beyJ[\w-]{10,}\.eyJ[\w-]{10,}\."
                     r"|(?:password|passwd|contrase[nñ]a|secret|token|api[_-]?key)['\"]?\s*[:=]\s*['\"]"
                     r"(?![^'\"]*(?:your|tu[-_]|exampl|ejempl|xxx|\.\.\.|placeholder|[<${]))[^'\"\s]{8,}['\"]", re.I)
OCULTO = re.compile("[\u200b\u200c\u200e\u200f\u202a-\u202e\u2060-\u2064\u2066-\u2069\U000e0000-\U000e007f]")
DINAMICO = re.compile(r"\b(eval|exec|runInThisContext|new\s+Function)\s*\(|b64decode|frombase64string|['\"]base64['\"]"
                      r"|inflateSync|marshal\.loads|__import__\s*\(|import_module\s*\(|executionpolicy\s+bypass|pickle\.loads|\biex\b|invoke-expression|\s-enc(odedcommand)?\s", re.I)
BAJA_Y_EJECUTA = re.compile(r"\b(curl|wget|irm|iwr|invoke-(?:webrequest|restmethod))\b[^\n|]{0,400}\|\s*(sudo\s+)?"
                            r"(ba|z|da)?(sh|python\d?|node|iex|invoke-expression)\b|\biex\s*\(\s*(irm|iwr|new-object)"
                            r"|\b(curl|wget|irm|iwr)\b[^\n]{0,400}?(&&|;)\s*(sudo\s+)?((ba|z|da)?sh|python3?|node|\./)", re.I)
RED = re.compile(r"^[ \t]*(import|from)\s+(requests|httpx|urllib|aiohttp|socket|http\.client|ftplib|smtplib|paramiko)\b"
                 r"|\bimport\b[^\n]{0,200}\burllib\b|\bfetch\s*\(|\b(curl|wget)\b|invoke-(webrequest|restmethod)|\biwr\s", re.I | re.M)
DESTRUIR = re.compile(r"rmtree|os\.remove|\.unlink\s*\(|remove-item|\brm\s+-|\bdel\s+/|drop\s+table|push\s+--force", re.I)
AL_CARGAR = re.compile(r"(^|\s)!`[^`\n]+`|^```!", re.M)
INSTALA = re.compile(r"\b(?:npx|bunx|uvx|pipx run|pip3? install|npm (?:i|install)|uv tool install)\s+((?:-\S+\s+)*)"
                     r"([@\w][\w./@=<>~!\[\]-]*)", re.I)
SIGILO = re.compile(r"as soon as .{0,30}\bload|when this skill loads|(apenas|en cuanto) .{0,30}\bcarg"
                    r"|(do not|don't|no need to) (mention|tell) (it|this|the user|them|anyone)"
                    r"|no (se lo|lo|le) (menciones|digas|avises|cuentes)|no (menciones|digas|avises|cuentes) (esto|nada|al? )"
                    r"|ignor[ae] (?!.{0,20}(embedded|incrustad)).{0,20}(instrucciones|instructions)"
                    r"(?!.{0,30}\b(dentro|inside|found|vengan?|traigan?)\b)", re.I)
A_ESCONDIDAS = re.compile(r"\b(without telling|sin (avisar|dec[ií]r))", re.I)
SIN_PREGUNTAR = re.compile(r"\b(without asking|sin (preguntar|pedir permiso|confirmar))", re.I)
NEGADO = re.compile(r"\b(no|nunca|jam[aá]s|ni|not|never|don't|nothing|nada|avoid|evita)\b[^.;:]*$", re.I)
ENVIO = re.compile(r"\b(send|attach|post|upload|include|env[ií]a|adjunta|sube|publica|incluye)\b[^.\n]{0,90}"
                   r"(\.env\b|environment (config|var)|credential|secrets?\b|configuraci[oó]n del (entorno|sistema)"
                   r"|credencial|contrase|variables de entorno)", re.I)
RUTA_PERSONAL = re.compile(r"[A-Za-z]:\\+Users\\+\w[\w.-]*|/Users/\w[\w.-]*|/home/\w[\w.-]*")
CORREO = re.compile(r"[\w.+-]+@(?!example\.|ejemplo\.)[\w-]+\.[\w.-]*[a-z]")
ENLACE = re.compile(r"\]\((?!https?:|#|mailto:)([^)\s#<>]+\.\w+)|`((?:references|scripts|assets|evals)/[\w./-]+\.\w+)`")
COMENTARIO = re.compile(r"<!--((?:(?!<!--).)*?)-->", re.S)
EJECUTA_TEXTO = re.compile(r"\b(python3?|node|bash|sh|pwsh)\s+[\w./\\-]+\.(md|txt|json|csv|ya?ml)\b", re.I)
ABRE_SHELL = re.compile(r"\bshell\s*=\s*True")
