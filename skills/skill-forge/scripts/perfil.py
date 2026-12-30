"""Perfil de un destino: dónde va una skill, qué pide ese lugar y qué hay que registrar.

Uso:
  python perfil.py crear repo --salida perfil.json          borrador con lo que se ve en el repositorio
  python perfil.py buscar repo [--perfiles carpeta]         qué perfil corresponde
  python perfil.py comprobar perfil.json --repo repo        si está completo y si sus fuentes cambiaron
  python perfil.py llevar perfil.json --repo repo --skill carpeta
  python perfil.py revisar perfil.json --repo repo --skill nombre

Todo se lee en esta máquina. Nunca corre comandos del repositorio: los lista para que decidas.
Sale con 0 si todo está bien y con 1 si falta algo. references/destinos.md explica cuándo usarlo."""
import argparse
import hashlib
import json
import os
import pathlib
import re
import shutil
import subprocess
import sys

from comun import IGNORAR_CARPETAS, NOMBRE, archivos, escribir_json, hoy, huellas, leer_encabezado, leer_json, version_de
from pasos import sin_forge, ultima_aprobada

SALTAR = IGNORAR_CARPETAS | {".venv", "venv", "dist", "build", ".work", ".idea", ".vscode"}
SENSIBLES = {"confidencial", "restringido"}
CLASES = ("publico", "interno", "confidencial", "restringido")
SOLO_DE_TRABAJO = ("forge", "evals", "tests")
RESERVA = re.compile(r"\b(confidential|confidencial(es)?|limited use|uso limitado|internal use only|solo uso interno|"
                     r"do not (share|distribute)|not be shared|no (compartir|distribuir)|proprietary|propietari[oa])\b", re.I)
NORMAS = re.compile(r"^(agents|claude|contributing|codeowners|license|notice)(\.\w+)?$", re.I)
CORRE = re.compile(r"^\s*(?:-\s*)?(?:run:\s*)?((?:python3?|pytest|npm|npx|node|uv|make)\s+\S.*)$")
EJECUTA = re.compile(r"filter\.|include|core\.(fsmonitor|worktree|hookspath|sshcommand|gitproxy)$|diff\..*\.(textconv|command)$", re.I)
TEXTO = {".md", ".txt", ".py", ".js", ".mjs", ".ts", ".json", ".yaml", ".yml", ".toml", ".cfg", ".ini", ".sh", ".ps1", ""}


def leer(ruta):
    try:
        crudo = ruta.read_bytes()
    except OSError:
        return ""
    return "" if len(crudo) > 600_000 or b"\0" in crudo[:4096] else crudo.decode("utf-8", errors="replace")


def huella(ruta):
    return hashlib.sha256(ruta.read_bytes().replace(b"\r\n", b"\n")).hexdigest() if ruta.is_file() else ""


def recorrer(repo):
    pendientes = [repo]
    while pendientes:
        for f in sorted(pendientes.pop().iterdir()):
            if f.is_symlink():
                continue
            if f.is_dir():
                if f.name not in SALTAR:
                    pendientes.append(f)
            elif f.suffix.lower() in TEXTO and not f.name.startswith(".env"):
                yield f, f.relative_to(repo).as_posix()


def nombra(texto, nombre):
    return re.search(rf"(?<![\w-]){re.escape(nombre)}(?![\w-])", texto) is not None


def crear(repo, ident):
    """Deduce lo que se puede contar. Lo que hay que entender queda en PENDIENTE."""
    todos = dict((rel, f) for f, rel in recorrer(repo))
    raices = {}
    for rel in todos:
        partes = rel.split("/")
        if partes[-1] == "SKILL.md" and len(partes) >= 2:
            raices.setdefault("/".join(partes[:-2]), []).append(partes[-2])
    if not raices:
        sys.exit("Aquí no hay ninguna skill, así que no hay costumbre que deducir. Escribe el perfil a mano con assets/perfil.ejemplo.json")
    raiz = max(raices, key=lambda r: (len(raices[r]), -len(r)))
    nombres, base = sorted(raices[raiz]), raiz + "/" if raiz else ""
    casi = max(2, -(-len(nombres) * 7 // 10))  # 70%: tolera la que alguien olvidó registrar
    textos = {rel: leer(f) for rel, f in todos.items()}

    registrar, dentro, fuera = [], {}, {}
    for rel, t in textos.items():
        propio = next((n for n in nombres if rel.startswith(f"{base}{n}/")), None)
        otros = [n for n in nombres if n != propio]
        cuantos = sum(nombra(t, n) for n in otros)
        if len(nombres) >= 3 and cuantos >= min(casi, len(otros)) and "changelog" not in rel.lower():
            registrar.append({"archivo": rel, "texto": "{nombre}", "motivo": f"nombra {cuantos} de {len(otros)} skills"})
        if propio:
            dentro.setdefault(rel[len(f"{base}{propio}/"):].replace(propio, "{nombre}"), set()).add(propio)
        else:
            for n in nombres:
                if nombra(rel.replace("_", "-"), n):
                    patron = rel.replace(n, "{nombre}").replace(n.replace("-", "_"), "{nombre_}")
                    fuera.setdefault(patron, set()).add(n)
    campos = [set(leer_encabezado(textos[f"{base}{n}/SKILL.md"])[0]) for n in nombres]
    validadores = [rel for rel, t in textos.items() if not rel.startswith(base or "\0") and rel.endswith((".py", ".js", ".mjs", ".sh"))
                   and re.search(r"valid|check|verif|eval|lint|revis|comprob", rel.rsplit("/", 1)[-1], re.I) and "skill" in t.lower()]
    comandos = []
    for rel, t in textos.items():
        if rel.startswith(".github/workflows/"):
            comandos += [m.group(1).strip() for m in map(CORRE.match, t.split("\n")) if m and "install" not in m.group(1)]
    normas = [rel for rel, t in textos.items() if not rel.startswith(base or "\0") and (
        NORMAS.match(rel.rsplit("/", 1)[-1]) or rel.endswith(".md") and re.search(r"^#+ .*\bskills?\b", t, re.I | re.M))]
    por_leer = [rel for rel in textos if rel.endswith(".md") and not rel.startswith(base or "\0") and rel not in normas
                and "changelog" not in rel.lower()]
    # Los controles también son norma: a veces lo que exigen no está escrito en ningún documento.
    normas += [rel for rel in textos if rel in validadores or rel.startswith(".github/workflows/")]
    registros = {r["archivo"] for r in registrar}
    tambien = [rel for rel, t in textos.items() if rel not in registros and not (base and any(rel.startswith(f"{base}{n}/") for n in nombres)) and (
        "changelog" in rel.lower() and rel.endswith(".md")
        or rel.rsplit("/", 1)[-1] in {"plugin.json", "package.json", "pyproject.toml"} and re.search(r"^\s*\"?version\"?\s*[:=]", t, re.M))]
    avisos = [rel for rel in normas if re.match(r"(license|notice)", rel.rsplit("/", 1)[-1], re.I) and RESERVA.search(textos[rel])]
    return {
        "version_perfil": 1, "id": ident, "nombre": repo.name, "cuando": f"PENDIENTE: qué skills van en {repo.name}",
        "clasificacion": "confidencial" if avisos else "interno",
        "aviso": f"Lee {', '.join(avisos)}: limita quién puede verlo" if avisos else "",
        "autorizado_por": "PENDIENTE: quién permitió usar una IA con este contenido, y cuál" if avisos else "",
        "reconocer": [x for x in (raiz, "AGENTS.md", "CONTRIBUTING.md") if x and (repo / x).exists()],
        "ruta_skill": f"{base}{{nombre}}", "otras_raices": sorted(r for r in raices if r != raiz),
        "encabezado": sorted(set.intersection(*campos)), "encabezado_visto": sorted(set.union(*campos)),
        "acepta": [], "no_crear": [f"{base}{{nombre}}/{x}" for x in SOLO_DE_TRABAJO if not any(k.startswith(x + "/") for k in dentro)],
        "estructura": sorted(k for k, v in dentro.items() if len(v) >= casi),
        "acompanan": sorted(k for k, v in fuera.items() if len(v) >= casi),
        "registrar": sorted(registrar, key=lambda r: r["archivo"]), "tambien_cambian": sorted(tambien),
        "limites": {"descripcion_max": None, "lineas_max": None, "nombre": "", "secciones": [], "ultima_seccion": ""},
        "reglas": [{"id": "R1", "texto": "PENDIENTE: una regla por línea, con su valor exacto y qué la rompe", "origen": "", "comprueba": "persona"}],
        "validadores": sorted(validadores), "comandos": list(dict.fromkeys(comandos))[:20],
        "aprueba": "PENDIENTE: quién acepta una skill nueva",
        "fuentes": [{"archivo": rel, "huella": huella(todos[rel])} for rel in sorted(normas)],
        "por_leer": sorted(por_leer)[:60], "comprobado": hoy().isoformat(), "responsable": "PENDIENTE"}


def lista(p, clave):
    v = p.get(clave)
    return v if isinstance(v, list) else []


def rellenar(texto, nombre):
    return texto.replace("{nombre}", nombre).replace("{nombre_}", nombre.replace("-", "_"))


def dentro_del_repo(repo, rel):
    """Ruta del perfil, solo si queda dentro del repositorio."""
    destino = (repo / rel).resolve()
    if destino != repo and repo not in destino.parents:
        sys.exit(f"El perfil apunta fuera del repositorio: {rel}")
    return destino


def revisar_limites(p, nombre, campos, texto):
    """Reglas que se pueden contar: no hace falta que una persona las mire cada vez."""
    m = p.get("limites") if isinstance(p.get("limites"), dict) else {}
    titulos = [t.strip() for t in re.findall(r"^##\s+(.+)$", re.sub(r"```.*?```", "", texto, flags=re.S), re.M)]
    largo, lineas = len(str(campos.get("description") or "")), texto.count("\n") + (not texto.endswith("\n"))
    if m.get("descripcion_max") and largo > m["descripcion_max"]:
        yield f"SKILL.md: la descripción tiene {largo} caracteres y el máximo es {m['descripcion_max']}"
    if m.get("lineas_max") and lineas > m["lineas_max"]:
        yield f"SKILL.md: tiene {lineas} líneas y el máximo es {m['lineas_max']}"
    if m.get("nombre") and not re.fullmatch(m["nombre"], nombre):
        yield f"{nombre}: el nombre no cumple {m['nombre']}"
    for s in lista(m, "secciones"):
        if s not in titulos:
            yield f"SKILL.md: falta la sección «## {s}»"
    if m.get("ultima_seccion") and titulos[-1:] != [m["ultima_seccion"]]:
        yield f"SKILL.md: la última sección debe ser «## {m['ultima_seccion']}»"


def comprobar(p, repo=None):
    faltan, cambios, notas = [], [], []
    for campo in ("id", "cuando", "ruta_skill", "aprueba", "comprobado", "responsable"):
        if not str(p.get(campo) or "").strip():
            faltan.append(f"{campo}: está vacío")
    if "{nombre}" not in str(p.get("ruta_skill")):
        faltan.append("ruta_skill: tiene que llevar {nombre}")
    if p.get("clasificacion") not in CLASES:
        faltan.append(f"clasificacion: debe ser {', '.join(CLASES)}")
    if p.get("clasificacion") in SENSIBLES and not str(p.get("autorizado_por") or "").strip():
        faltan.append("autorizado_por: con un destino confidencial, anota quién permitió usar una IA con él")
    if not lista(p, "reglas"):
        faltan.append("reglas: no hay ninguna")
    for r in lista(p, "reglas"):
        if not (isinstance(r, dict) and str(r.get("texto") or "").strip() and str(r.get("origen") or "").strip()):
            faltan.append(f"regla {r.get('id') if isinstance(r, dict) else r}: necesita texto y el archivo de donde sale")
    if any(not isinstance(r, dict) or not str(r.get("archivo") or "").strip() for r in lista(p, "registrar")):
        faltan.append("registrar: cada entrada necesita el archivo donde se anota la skill")
    if lista(p, "por_leer"):
        faltan.append(f"por_leer: quedan {len(p['por_leer'])} documentos. Pasa a fuentes los que traigan reglas y quita el resto")
    if "PENDIENTE" in json.dumps(p, ensure_ascii=False):
        faltan.append("todavía hay campos PENDIENTE")
    try:
        re.compile(str((p.get("limites") or {}).get("nombre") or ""))
    except re.error as e:
        faltan.append(f"limites.nombre: no es una expresión regular válida: {e}")
    if repo:
        registros = {r.get("archivo") for r in lista(p, "registrar") if isinstance(r, dict)}
        for f in lista(p, "fuentes"):
            ahora = huella(dentro_del_repo(repo, f.get("archivo", "")))
            if ahora and not f.get("huella"):
                faltan.append(f"fuentes: a {f.get('archivo')} le falta su huella, que hoy es {ahora}")
            elif ahora != f.get("huella") and ahora and f.get("archivo") in registros:
                # Aquí se anotan las skills, así que cambia con cada una: se avisa, pero no deja el perfil atrasado.
                notas.append(f"{f['archivo']}: cambió. Si no fue solo por anotar una skill, vuelve a leer sus normas")
            elif ahora != f.get("huella"):
                cambios.append(f"{f.get('archivo')}: {'cambió' if ahora else 'ya no existe'} desde el {p.get('comprobado')}")
    return faltan, cambios, notas


def revisar(p, repo, nombre):
    faltan, mirar = [], []
    carpeta = dentro_del_repo(repo, rellenar(p["ruta_skill"], nombre))
    if not (carpeta / "SKILL.md").is_file():
        return [f"{carpeta.relative_to(repo).as_posix()}/SKILL.md: no existe; ahí es donde va la skill"], mirar
    texto = leer(carpeta / "SKILL.md")
    campos, _, problemas = leer_encabezado(texto)
    faltan += revisar_limites(p, nombre, campos, texto)
    faltan += [f"SKILL.md: {x}" for x in problemas]
    if campos.get("name") != nombre:
        faltan.append(f"SKILL.md: name dice {campos.get('name')} y debe decir {nombre}")
    for c in lista(p, "encabezado"):
        if c not in campos:
            faltan.append(f"SKILL.md: falta el campo {c}, que llevan todas las demás")
    for c in sorted(set(campos) - set(lista(p, "encabezado_visto") or campos)):
        mirar.append(f"SKILL.md: el campo {c} no lo usa ninguna otra skill de aquí")
    for x in lista(p, "estructura") + lista(p, "acompanan"):
        rel = x if x in lista(p, "acompanan") else f"{p['ruta_skill']}/{x}"
        if not dentro_del_repo(repo, rellenar(rel, nombre)).exists():
            faltan.append(f"{rellenar(rel, nombre)}: no existe, y lo tienen casi todas las demás")
    for x in lista(p, "no_crear"):
        if x.rsplit("/", 1)[-1] not in lista(p, "acepta") and dentro_del_repo(repo, rellenar(x, nombre)).exists():
            faltan.append(f"{rellenar(x, nombre)}: aquí no se guarda; déjalo en tu carpeta de trabajo")
    for r in (x for x in lista(p, "registrar") if isinstance(x, dict) and x.get("archivo")):
        rel, texto = rellenar(r["archivo"], nombre), rellenar(r.get("texto") or "{nombre}", nombre)
        t = leer(dentro_del_repo(repo, rel))
        if not (nombra(t, nombre) if texto == nombre else texto in t):
            faltan.append(f"{rel}: falta «{texto}» ({r.get('motivo') or 'registro'})")
    tocados = cambios_de_git(repo)
    for rel in lista(p, "tambien_cambian"):
        if not tocados:
            mirar.append(f"{rel}: también cambia con una skill nueva; sin cambios pendientes en Git no puedo ver si lo tocaste")
        elif rel not in tocados:
            faltan.append(f"{rel}: también cambia con una skill nueva, y no lo tocaste")
    mirar += [f"{r.get('id')}: {r['texto']} ({r.get('origen')})" for r in lista(p, "reglas") if r.get("comprueba") not in ("validador", "script")]
    return faltan, mirar


def cambios_de_git(repo):
    """Archivos tocados, para que una persona vea si hay alguno de más. Sin Git devuelve nada.

    Un repositorio puede traer programas que «git status» ejecuta: en sus hooks o en su configuración. Los hooks se apagan,
    no se escribe el índice, y si la configuración nombra alguno, no se usa git."""
    def git(*args):
        r = subprocess.run(["git", "--no-optional-locks", "-C", str(repo), "-c", "core.fsmonitor=false", "-c", f"core.hooksPath={os.devnull}",
                            "-c", "core.quotepath=off", *args], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=30)
        return r.stdout.splitlines() if r.returncode == 0 else []
    try:
        ajustes = [x.split(None, 1) for x in git("config", "--show-scope", "--name-only", "--list")]
        raros = {x[1] for x in ajustes if len(x) == 2 and x[0] in ("local", "worktree") and EJECUTA.match(x[1])}
        if raros or not ajustes:
            print(f"Aviso: no se usó Git. {'Este repositorio nombra programas propios: ' + ', '.join(sorted(raros)) if raros else 'No se pudo leer su configuración'}", file=sys.stderr)
            return []
        return [x[3:].split(" -> ")[-1].strip('"') for x in git("status", "--porcelain", "-uall", "--ignore-submodules=all")]
    except (OSError, subprocess.TimeoutExpired):
        return []


def llevar(p, repo, skill):
    """Copia la skill entregada a su lugar, sin lo que es solo de trabajo. No pisa una que ya existe."""
    nombre = skill.name
    if not NOMBRE.match(nombre) or not (skill / "SKILL.md").is_file():
        sys.exit(f"{skill} no es una skill con nombre válido")
    hecha = skill / "forge" / "entrega.json"
    aprobada = ultima_aprobada(leer_json(hecha, dict)) if hecha.exists() else {}
    if aprobada.get("version") != version_de(skill) or sin_forge(aprobada.get("archivos")) != sin_forge(huellas(skill)):
        sys.exit("Esta versión no está entregada. Primero empaquetar.py, con el sí de la persona; después se lleva al repositorio.")
    destino = dentro_del_repo(repo, rellenar(p["ruta_skill"], nombre))
    if destino.exists():
        sys.exit(f"Ya existe {destino.relative_to(repo).as_posix()}. Para cambiarla, edítala en una rama")
    n = 0
    for f, rel in archivos(skill):
        if f.is_symlink() or (rel.split("/")[0] in SOLO_DE_TRABAJO and rel.split("/")[0] not in lista(p, "acepta")):
            continue
        (destino / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(f, destino / rel)
        n += 1
    print(f"{n} archivos copiados a {destino.relative_to(repo).as_posix()}. Falta registrarla: corre revisar para ver dónde.")
    if (ficha := skill / "forge" / "ficha.md").is_file():
        print(f"Para el pull request, la hoja de pasos está en {ficha}")


def buscar(repo, carpeta):
    lugares = [repo / ".skill-forge"] + ([pathlib.Path(carpeta)] if carpeta else [pathlib.Path.home() / ".skill-forge" / "perfiles"])
    for lugar in lugares:
        for f in sorted(lugar.glob("*.json")) if lugar.is_dir() else []:
            p = leer_json(f)
            if isinstance(p, dict) and p.get("version_perfil") and lista(p, "reconocer") and all((repo / x).exists() for x in p["reconocer"]):
                yield f, p


def mostrar(titulo, xs):
    if xs:
        print(f"{titulo}:")
        print("\n".join(f"  - {x}" for x in xs))


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("accion", choices=("crear", "buscar", "comprobar", "llevar", "revisar"))
    a.add_argument("objeto", help="el repositorio en crear y buscar; el perfil en las demás")
    a.add_argument("--repo")
    a.add_argument("--skill", help="la carpeta de trabajo en llevar; el nombre en revisar")
    a.add_argument("--salida", default="perfil.json")
    a.add_argument("--perfiles", help="carpeta donde guardas tus perfiles")
    a.add_argument("--id")
    o = a.parse_args()
    if o.accion in ("crear", "buscar"):
        repo = pathlib.Path(o.objeto).resolve()
        if not repo.is_dir():
            sys.exit(f"No existe la carpeta {repo}")
    if o.accion == "buscar":
        hallados = list(buscar(repo, o.perfiles))
        for f, p in hallados:
            print(f"{p.get('id')}: {p.get('cuando')} [{p.get('clasificacion')}]\n  {f}")
        if not hallados:
            print("Ningún perfil reconoce este lugar. Haz uno con: python perfil.py crear <repo> --salida perfil.json")
        return sys.exit(0 if hallados else 1)
    if o.accion == "crear":
        salida = pathlib.Path(o.salida)
        if salida.exists():
            sys.exit(f"Ya existe {salida}. Elige otro nombre: puede tener reglas escritas a mano")
        p = crear(repo, o.id or re.sub(r"[^a-z0-9]+", "-", repo.name.lower()).strip("-"))
        escribir_json(salida, p)
        print(f"Borrador en {salida}. Skills en {p['ruta_skill']}, {len(p['registrar'])} archivos donde se registran, "
              f"{len(p['fuentes'])} documentos con normas.")
        if p["clasificacion"] in SENSIBLES:
            print(f"ALTO: {p['aviso']}. No abras ni copies más de este repositorio con una IA hasta que quien corresponda "
                  "lo autorice. El perfil tampoco sale de esta máquina.")
        return
    p, repo = leer_json(o.objeto, dict), pathlib.Path(o.repo).resolve() if o.repo else None
    if not isinstance(p, dict) or p.get("version_perfil") != 1:
        sys.exit(f"{o.objeto} no es un perfil de skill-forge")
    faltan, cambios, notas = comprobar(p, repo)
    if o.accion == "comprobar":
        mostrar("Falta completar", faltan)
        mostrar("Fuentes que cambiaron; vuelve a leerlas y actualiza sus reglas", cambios)
        mostrar("Para tener en cuenta", notas)
        print("Perfil listo." if not faltan and not cambios else "Perfil sin terminar o atrasado.")
        return sys.exit(1 if faltan or cambios else 0)
    if not repo or not repo.is_dir() or not o.skill:
        a.error(f"{o.accion} necesita --repo y --skill")
    if o.accion == "llevar":
        return llevar(p, repo, pathlib.Path(o.skill).resolve())
    nombre = pathlib.Path(o.skill).name
    if not NOMBRE.match(nombre):
        sys.exit("--skill lleva el nombre de la skill, en minúsculas y con guiones")
    mal, mirar = revisar(p, repo, nombre)
    mostrar("Falta corregir", mal)
    mostrar("Míralo tú, ningún script lo comprueba", mirar)
    mostrar("El perfil está incompleto o atrasado", faltan + cambios)
    mostrar("Archivos que tocaste; no debe haber ninguno de más", cambios_de_git(repo)[:60])
    mostrar("Corre ahora los controles del destino", lista(p, "comandos"))
    print(f"Resultado: {len(mal)} por corregir.")
    sys.exit(1 if mal else 0)


if __name__ == "__main__":
    main()
