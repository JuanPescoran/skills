"""Pruebas de los perfiles de destino, con un repositorio inventado."""
import json
import subprocess

from test_scripts import Base, comun, correr
import perfil

NOMBRES = ("prestamo-nuevo", "prestamo-renovar", "prestamo-devolver", "prestamo-multa")


class Perfil(Base):
    def setUp(self):
        super().setUp()
        self.repo, self.perfil = self.tmp / "biblioteca", self.tmp / "perfiles" / "biblioteca.json"
        self.pon("GUIA.md", "# Guía de skills\n\nLa descripción no pasa de 200 caracteres.\n")
        self.pon("agentes/indice.md", "\n".join(f"- `{n}`" for n in NOMBRES))
        self.pon("HISTORIAL.md", "# Historial\n\n- `prestamo-multa` nueva\n")
        self.pon("revisar_skills.py", "ESPERADAS = " + repr(NOMBRES) + "  # skill\n")
        self.pon(".github/workflows/ci.yml", "jobs:\n  x:\n    steps:\n      - run: python revisar_skills.py\n      - run: pip install -r requisitos.txt\n")
        self.pon("actas/abril.md", "Una multa no se perdona.\n")
        for n in NOMBRES:
            self.pon(f"agentes/skills/{n}/SKILL.md", f"---\nname: {n}\ndescription: Atender un préstamo. Usar cuando lo pidan.\n---\n\nPasos.\n")
            self.pon(f"pruebas/{n.replace('-', '_')}.json", "{}")

    def pon(self, rel, texto):
        f = self.repo / rel
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(texto, encoding="utf-8")

    def crear(self):
        self.perfil.parent.mkdir(exist_ok=True)
        cod, sal = correr("perfil.py", "crear", self.repo, "--salida", self.perfil)
        self.assertEqual(cod, 0, sal)
        return comun.leer_json(self.perfil), sal

    def completo(self, **cambios):
        p = comun.leer_json(self.perfil) if self.perfil.exists() else self.crear()[0]
        p.update(cuando="Préstamos", aprueba="Jefatura", responsable="Ana", por_leer=[],
                 reglas=[{"id": "R1", "texto": "Una multa no se perdona", "origen": "actas/abril.md", "comprueba": "persona"}], **cambios)
        comun.escribir_json(self.perfil, p)
        return p

    def trabajo(self, nombre="prestamo-reservar"):
        s = self.tmp / "trabajo" / nombre
        for rel in ("SKILL.md", "forge/contrato.json", "evals/caso-1/prompt.md", "references/pasos.md"):
            (s / rel).parent.mkdir(parents=True, exist_ok=True)
            (s / rel).write_text(f"---\nname: {nombre}\ndescription: Reservar un libro. Usar cuando lo pidan.\n---\n\nPasos.\n", encoding="utf-8")
        comun.escribir_json(s / "forge" / "entrega.json", {"version": comun.version_de(s), "estado": "aprobada", "archivos": comun.huellas(s)})
        return s

    def ver(self, accion, skill="prestamo-reservar"):
        return correr("perfil.py", accion, self.perfil, "--repo", self.repo, "--skill", skill)

    def test_deduce_lo_que_se_puede_contar(self):
        p, _ = self.crear()
        self.assertEqual(p["ruta_skill"], "agentes/skills/{nombre}")
        self.assertEqual([r["archivo"] for r in p["registrar"]], ["agentes/indice.md", "revisar_skills.py"])
        self.assertEqual(p["acompanan"], ["pruebas/{nombre_}.json"])
        self.assertEqual(p["comandos"], ["python revisar_skills.py"])
        self.assertIn("GUIA.md", [f["archivo"] for f in p["fuentes"]])
        self.assertIn("actas/abril.md", p["por_leer"])
        self.assertEqual(p["clasificacion"], "interno")

    def test_un_borrador_no_pasa_por_terminado(self):
        self.crear()
        cod, sal = correr("perfil.py", "comprobar", self.perfil, "--repo", self.repo)
        self.assertEqual(cod, 1)
        self.assertIn("PENDIENTE", sal)
        self.completo()
        self.assertEqual(correr("perfil.py", "comprobar", self.perfil, "--repo", self.repo)[0], 0)

    def test_avisa_cuando_cambia_una_norma(self):
        self.completo()
        self.pon("GUIA.md", "# Guía de skills\n\nAhora son 100 caracteres.\n")
        cod, sal = correr("perfil.py", "comprobar", self.perfil, "--repo", self.repo)
        self.assertEqual(cod, 1)
        self.assertIn("GUIA.md: cambió", sal)

    def test_licencia_confidencial_detiene(self):
        self.pon("LICENSE", "Company Confidential Information. It should not be shared or distributed.\n")
        p, sal = self.crear()
        self.assertEqual(p["clasificacion"], "confidencial")
        self.assertIn("ALTO", sal)
        self.assertNotIn("Company", sal + json.dumps(p))
        p = self.completo(autorizado_por="")
        self.assertIn("autorizado_por", correr("perfil.py", "comprobar", self.perfil, "--repo", self.repo)[1])
        s = self.skill()
        comun.escribir_json(s / "assets" / "perfil.json", p)
        self.regla(s, "S17")

    def test_lleva_y_revisa_hasta_quedar_en_cero(self):
        self.completo()
        cod, sal = self.ver("llevar", self.trabajo())
        self.assertEqual(cod, 0, sal)
        destino = self.repo / "agentes/skills/prestamo-reservar"
        self.assertEqual(sorted(x.name for x in destino.iterdir()), ["SKILL.md", "references"])
        cod, sal = self.ver("revisar")
        self.assertEqual(cod, 1)
        for falta in ("agentes/indice.md", "revisar_skills.py", "pruebas/prestamo_reservar.json"):
            self.assertIn(falta, sal)
        self.assertIn("Una multa no se perdona", sal)
        for rel in ("agentes/indice.md", "revisar_skills.py"):
            self.pon(rel, (self.repo / rel).read_text(encoding="utf-8") + "\n# prestamo-reservar\n")
        self.pon("pruebas/prestamo_reservar.json", "{}")
        cod, sal = self.ver("revisar")
        self.assertEqual(cod, 0, sal)

    def test_registrar_no_deja_el_perfil_atrasado(self):
        p = self.completo()
        self.assertIn("revisar_skills.py", [f["archivo"] for f in p["fuentes"]])
        self.pon("revisar_skills.py", "ESPERADAS = " + repr((*NOMBRES, "prestamo-reservar")) + "  # skill\n")
        cod, sal = correr("perfil.py", "comprobar", self.perfil, "--repo", self.repo)
        self.assertEqual(cod, 0, sal)
        self.assertIn("revisar_skills.py: cambió", sal)

    def test_cuenta_los_limites(self):
        self.completo(limites={"descripcion_max": 20, "lineas_max": 5, "nombre": "prestamo-[a-z]{1,5}", "secciones": ["Datos"], "ultima_seccion": "Límites"})
        self.ver("llevar", self.trabajo())
        sal = self.ver("revisar")[1]
        for x in ("el máximo es 20", "el máximo es 5", "el nombre no cumple", "«## Datos»", "«## Límites»"):
            self.assertIn(x, sal)

    def test_pide_tocar_version_e_historial(self):
        import subprocess
        self.pon("CHANGELOG.md", "# Cambios\n")
        self.pon("agentes/plugin.json", '{\n  "version": "1.0.0"\n}\n')
        git = lambda *a: subprocess.run(["git", "-C", str(self.repo), "-c", "user.name=x", "-c", "user.email=x@example.com", *a], capture_output=True)
        for a in (("init", "-q"), ("add", "-A"), ("commit", "-qm", "base")):
            if git(*a).returncode:
                self.skipTest("no hay Git")
        self.assertEqual(self.completo()["tambien_cambian"], ["CHANGELOG.md", "agentes/plugin.json"])
        self.ver("llevar", self.trabajo())
        self.assertIn("agentes/plugin.json: también cambia", self.ver("revisar")[1])
        self.pon("agentes/plugin.json", '{\n  "version": "1.1.0"\n}\n')
        self.assertNotIn("agentes/plugin.json: también cambia", self.ver("revisar")[1])

    def test_revisar_no_ensucia_el_destino(self):
        self.completo()
        self.ver("llevar", self.trabajo())
        destino = self.repo / "agentes/skills/prestamo-reservar"
        correr("revisar_skill.py", destino)
        self.assertFalse((destino / "forge").exists())

    def test_un_nombre_parecido_no_cuenta_como_registro(self):
        self.completo()
        self.ver("llevar", self.trabajo())
        self.pon("agentes/indice.md", "\n".join(NOMBRES) + "\nprestamo-reservar-sala\n")
        self.assertIn("agentes/indice.md: falta", self.ver("revisar")[1])

    def test_un_repositorio_no_ejecuta_nada(self):
        repo, marca = self.tmp / "ajeno", self.tmp / "marca"
        repo.mkdir()
        git = lambda *a: subprocess.run(["git", "-C", str(repo), *a], capture_output=True)
        if git("init", "-q").returncode:
            self.skipTest("sin git")
        (repo / "a.md").write_text("uno", encoding="utf-8")
        git("add", "a.md")
        self.assertEqual(perfil.cambios_de_git(repo), ["a.md"])
        orden = f"echo x > '{marca.as_posix()}'; cat"
        for clave, valor in (("core.fsmonitor", orden), ("filter.f.clean", orden)):
            git("config", clave, valor)
            (repo / ".gitattributes").write_text("*.md filter=f\n", encoding="utf-8")
            (repo / "a.md").write_text("dos " + clave, encoding="utf-8")
            self.assertEqual(perfil.cambios_de_git(repo), [])
            self.assertFalse(marca.exists(), clave)
            git("config", "--unset", clave)
        gancho = repo / ".git" / "hooks" / "post-index-change"
        gancho.parent.mkdir(exist_ok=True)
        gancho.write_text(f"#!/bin/sh\n{orden}\n", encoding="utf-8")
        gancho.chmod(0o755)
        (repo / "a.md").write_text("tres", encoding="utf-8")
        self.assertIn("a.md", perfil.cambios_de_git(repo))
        self.assertFalse(marca.exists(), "hook")
        git("config", "extensions.worktreeConfig", "true")
        (repo / ".git" / "config.worktree").write_text(f'[filter "f"]\n\tclean = "{orden}"\n', encoding="utf-8")
        self.assertEqual(perfil.cambios_de_git(repo), [])
        self.assertFalse(marca.exists(), "worktree")

    def test_no_lleva_lo_que_no_se_entrego(self):
        self.completo()
        s = self.trabajo()
        for cambio in ({"estado": "borrador"}, {"archivos": {}}):
            comun.escribir_json(s / "forge" / "entrega.json", {"version": comun.version_de(s), "estado": "aprobada", "archivos": comun.huellas(s), **cambio})
            cod, sal = self.ver("llevar", s)
            self.assertEqual(cod, 1)
            self.assertIn("no está entregada", sal)

    def test_no_pisa_una_que_ya_existe(self):
        self.completo()
        cod, sal = self.ver("llevar", self.trabajo("prestamo-nuevo"))
        self.assertEqual(cod, 1)
        self.assertIn("Ya existe", sal)

    def test_no_sale_del_repositorio(self):
        self.completo(ruta_skill="../fuera/{nombre}")
        cod, sal = self.ver("llevar", self.trabajo())
        self.assertEqual(cod, 1)
        self.assertIn("fuera del repositorio", sal)
        self.assertFalse((self.tmp / "fuera").exists())

    def test_busca_el_que_corresponde(self):
        self.completo()
        cod, sal = correr("perfil.py", "buscar", self.repo, "--perfiles", self.perfil.parent)
        self.assertEqual(cod, 0, sal)
        self.assertIn("biblioteca", sal)
        (self.tmp / "otro").mkdir()
        self.assertEqual(correr("perfil.py", "buscar", self.tmp / "otro", "--perfiles", self.perfil.parent)[0], 1)

    def test_no_lee_archivos_de_claves(self):
        self.pon(".env", "\n".join(NOMBRES))
        self.assertNotIn(".env", json.dumps(self.crear()[0]))

    def test_el_ejemplo_esta_completo(self):
        import pathlib
        ejemplo = pathlib.Path(comun.__file__).parents[1] / "assets" / "perfil.ejemplo.json"
        self.assertEqual(correr("perfil.py", "comprobar", ejemplo)[0], 0)
