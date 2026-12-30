"""Lo que comparten mirar.py y diseno.py: servir una carpeta en este equipo y abrirla en Chromium."""
import contextlib
import functools
import http.server
import os
import pathlib
import shutil
import sys
import threading

# «celular bajo» es el mismo teléfono con la barra de direcciones a la vista: ahí se enciman las cosas que en 800 de alto caben
ANCHOS = {"celular": (360, 800), "celular bajo": (360, 640), "tableta": (768, 1024), "computadora": (1440, 900)}
RUTAS = ("/usr/bin/google-chrome", "/usr/bin/chromium", "/usr/bin/chromium-browser",
         r"C:\Program Files\Google\Chrome\Application\chrome.exe",
         r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
         "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome")


PERMITE = {"internet": False}


class Fallo(Exception):
    """Un problema que la persona puede arreglar; se muestra sin rastro."""


class _Servidor(http.server.SimpleHTTPRequestHandler):
    extensions_map = {**http.server.SimpleHTTPRequestHandler.extensions_map, ".js": "text/javascript", ".mjs": "text/javascript",
                      ".wasm": "application/wasm", ".glb": "model/gltf-binary", ".woff2": "font/woff2"}

    def log_message(self, *a):
        pass

    def send_head(self):
        """No entrega archivos ocultos: la página no tiene por qué leer un .env vecino."""
        if any(x.startswith(".") for x in self.path.split("?")[0].split("/")):
            self.send_error(404)
            return None
        return super().send_head()

    def end_headers(self):
        self.send_header("Cache-Control", "no-store")
        super().end_headers()


def pagina(ruta):
    p = pathlib.Path(ruta).resolve()
    if p.is_dir():
        p = p / "index.html"
    if not p.is_file():
        raise Fallo(f"no encuentro {p}; pasa el index.html o su carpeta")
    return p


@contextlib.contextmanager
def servir(html):
    s = http.server.ThreadingHTTPServer(("localhost", 0), functools.partial(_Servidor, directory=str(html.parent)))
    threading.Thread(target=s.serve_forever, daemon=True).start()
    try:
        yield f"http://localhost:{s.server_address[1]}/{html.name}"
    finally:
        s.shutdown()
        s.server_close()


@contextlib.contextmanager
def chromium():
    try:
        from playwright.sync_api import Error, sync_playwright
    except ImportError:
        raise Fallo("falta Playwright: pip install playwright==1.63.0 pillow==13.0.0") from None
    ops = ["--enable-unsafe-swiftshader", "--hide-scrollbars", "--disable-background-networking", "--disable-component-update", "--no-first-run"] + (["--no-sandbox"] if hasattr(os, "geteuid") and os.geteuid() == 0 else [])
    with sync_playwright() as p:
        ruta = next((r for r in RUTAS if pathlib.Path(r).exists()), None) or shutil.which("chromium") or shutil.which("google-chrome")
        try:
            b = p.chromium.launch(executable_path=ruta, args=ops) if ruta else p.chromium.launch(args=ops)
        except Error as x:
            raise Fallo(f"no pude abrir Chromium: {str(x).splitlines()[0]}. Instálalo con: playwright install chromium") from None
        try:
            yield b
        finally:
            b.close()


def contexto(b, cual, quieto=False):
    ancho, alto = ANCHOS[cual]
    movil = cual.startswith("celular")
    return b.new_context(viewport={"width": ancho, "height": alto}, is_mobile=movil, has_touch=cual != "computadora",
                         device_scale_factor=2 if movil else 1, reduced_motion="reduce" if quieto else "no-preference", locale="es-PE")


def abrir(ctx, url, ajenos=None, errores=None):
    """Abre la página sin dejarla salir a otros servidores, salvo con --servida y solo para leer, y anota lo que pidió fuera y los errores de su código."""
    from playwright.sync_api import Error
    pg = ctx.new_page()
    base = url.rsplit("/", 1)[0] + "/"

    def filtro(ruta):
        u = ruta.request.url
        if u.startswith(base) or not u.startswith(("http", "ws")):
            return ruta.continue_()
        if ajenos is not None:
            ajenos.add(u.split("?")[0])
        lee = ruta.request.method == "GET" and not ruta.request.is_navigation_request()  # tocar un botón no puede mandar un formulario de verdad
        return ruta.continue_() if PERMITE["internet"] and lee else ruta.abort()
    pg.route("**/*", filtro)
    if errores is not None:
        pg.on("pageerror", lambda e: errores.append(str(e).splitlines()[0][:200]))
        pg.on("response", lambda r: errores.append(f"no existe {r.url[len(base):]}") if r.status == 404 and "favicon" not in r.url else None)
    try:
        pg.goto(url, wait_until="load", timeout=30000)
    except Error as x:
        raise Fallo(f"la página no terminó de cargar: {str(x).splitlines()[0]}") from None
    pg.evaluate("document.fonts.ready")
    pg.wait_for_timeout(1200)
    return pg


def recorrer(pg):
    """Baja la página entera por pasos, para que aparezca lo que espera el scroll, y vuelve arriba."""
    alto = pg.evaluate("innerHeight")
    for _ in range(60):
        antes = pg.evaluate("scrollY")
        pg.evaluate("a=>scrollBy({top:a,behavior:'instant'})", int(alto * .7))
        pg.wait_for_timeout(180)
        if pg.evaluate("scrollY") <= antes:
            break
    pg.wait_for_timeout(400)
    pg.evaluate("scrollTo({top:0,behavior:'instant'})")
    pg.wait_for_timeout(300)


def salir(funcion):
    for flujo in (sys.stdout, sys.stderr):
        if hasattr(flujo, "reconfigure"):
            flujo.reconfigure(encoding="utf-8")
    try:
        sys.exit(funcion())
    except Fallo as x:
        print(f"No pude: {x}", file=sys.stderr)
        sys.exit(2)
