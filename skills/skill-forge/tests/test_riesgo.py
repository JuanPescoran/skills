"""Pruebas de los niveles de riesgo y de los comandos que cambian sistemas.

Los comandos se arman por partes para que este archivo no parezca una skill que los ejecuta."""
import copy

import comun
from comandos import buscar
from test_scripts import EJEMPLO as LIGERO, Base, correr, rc

EJEMPLO = {**LIGERO, "pruebas": {**LIGERO["pruebas"], "casos": 5}}  # estos casos son de revisión completa

j = " ".join
BORRAN = [j(x) for x in (("terraform", "destroy"), ("terraform", "-chdir=infra", "apply", "-auto-approve"), ("kubectl", "-n", "web", "delete", "pod", "x"),
          ("kubectl", "--context=prod", "drain", "nodo-1"), ("helm", "uninstall", "api"), ("aws", "rds", "delete-db-instance", "--id", "x"),
          ("aws", "s3", "rm", "s3://b", "--recursive"), ("aws", "s3", "sync", ".", "s3://b", "--delete"), ("az", "group", "delete", "-n", "g"),
          ("gcloud", "compute", "instances", "delete", "x"), ("docker", "volume", "prune", "-f"), ("git", "push", "origin", "--delete", "x"),
          ("git", "push", "--force"), ("git", "reset", "--hard", "HEAD~1"), ("gh", "repo", "delete", "x"))]
CAMBIAN = [j(x) for x in (("terraform", "apply", "plan.out"), ("kubectl", "apply", "-f", "x.yaml"), ("kubectl", "-n", "web", "rollout", "undo", "deploy/x"),
           ("helm", "upgrade", "--install", "api", "."), ("aws", "ecs", "update-service", "--x"), ("gh", "workflow", "run", "x.yml"),
           ("gh", "api", "-X", "POST", "/x"), ("git", "push", "origin", "rama"), ("az", "webapp", "restart", "-n", "x"))]
INOCUOS = ["terraform plan -out=plan.out", "terraform show -json plan.out", "kubectl get pods -A", "kubectl describe deploy x", "kubectl diff -f x.yaml",
           "helm template .", "aws sts get-caller-identity", "aws s3 ls", "az group list", "git status", "git diff --stat", "gh run view 1 --log",
           "gh pr view 2", "docker build .", "kubectl logs deploy/delete-worker", "python scripts/perfil.py crear repo --salida x.json"]


class Comandos(Base):
    def hallar(self, orden):
        return [borra for borra, _, _ in buscar(f"Texto\n\n```bash\n{orden}\n```\n", False)]

    def test_reconoce_lo_que_borra_y_lo_que_cambia(self):
        for esperado, ordenes in ((True, BORRAN), (False, CAMBIAN)):
            for o in ordenes:
                with self.subTest(orden=o):
                    self.assertEqual(self.hallar(o), [esperado])

    def test_no_molesta_con_lo_que_solo_lee(self):
        for o in INOCUOS:
            with self.subTest(orden=o):
                self.assertEqual(self.hallar(o), [])

    def test_nombrar_un_comando_no_es_ejecutarlo(self):
        self.assertEqual(list(buscar(f"Busca `{BORRAN[0]}` en el pipeline y avisa.", False)), [])
        self.assertEqual(list(buscar(f"```yaml\nrun: {BORRAN[0]}\n```\n", False)), [])
        self.assertEqual(self.hallar(f"# nunca corras {BORRAN[0]}"), [])

    def test_la_revision_lo_rechaza_segun_el_nivel(self):
        s = self.skill()
        texto = (s / "SKILL.md").read_text(encoding="utf-8")
        poner = lambda o: (s / "SKILL.md").write_text(f"{texto}\n```bash\n{o}\n```\n", encoding="utf-8")
        poner(INOCUOS[0])
        self.assertEqual(correr("revisar_skill.py", s)[0], 0)
        poner(CAMBIAN[0])
        self.regla(s, "S18")
        c = comun.leer_json(s / "forge" / "contrato.json")
        c["pruebas"]["casos"] = 5
        c["riesgo"] = {"nivel": 2, "identidad": "solo lectura", "vuelta_atras": "Volver al plan anterior, 5 minutos",
                       "detenerse_si": ["El plan borra algo"], "aprueba": "Coordinación"}
        comun.escribir_json(s / "forge" / "contrato.json", c)
        cod, sal = correr("revisar_skill.py", s)
        self.assertEqual(cod, 0, sal)
        self.assertIn("S18", sal)
        poner(BORRAN[0])
        self.regla(s, "S18")


class Riesgo(Base):
    COMPLETO = {"nivel": 3, "identidad": "Rol de despliegue de dev", "vuelta_atras": "Volver a la versión anterior, 3 minutos",
                "detenerse_si": ["Falla la comprobación de salud"], "aprueba": "Quien está de turno",
                "ambientes": [{"nombre": "dev", "como_produccion": False, "aplica": True}, {"nombre": "preprod", "como_produccion": True}]}

    def errores(self, riesgo, **permisos):
        c = copy.deepcopy(EJEMPLO)
        c["riesgo"] = riesgo
        c["permisos"].update(permisos)
        return rc.revisar(c)[0]

    def test_cada_nivel_pide_lo_suyo(self):
        self.assertEqual(self.errores({"nivel": 0}), [])
        self.assertTrue(any("identidad" in e for e in self.errores({"nivel": 1})))
        self.assertEqual(self.errores({"nivel": 1, "identidad": "solo lectura"}), [])
        for campo in ("identidad", "vuelta_atras", "detenerse_si", "aprueba", "ambientes"):
            with self.subTest(campo=campo):
                self.assertTrue(any(campo in e for e in self.errores({k: v for k, v in self.COMPLETO.items() if k != campo})))
        self.assertEqual(self.errores(self.COMPLETO), [])

    def test_no_se_construye_para_ejecutar_en_produccion(self):
        self.assertTrue(any("no ejecuta en producción" in e for e in self.errores({**self.COMPLETO, "nivel": 4})))
        falso = {**self.COMPLETO, "ambientes": [{"nombre": "preprod", "como_produccion": True, "aplica": True}]}
        self.assertTrue(any("preprod se trata como producción" in e for e in self.errores(falso)))

    def test_una_accion_externa_no_puede_ser_riesgo_cero(self):
        self.assertTrue(any("2 o más" in e for e in self.errores({"nivel": 0}, acciones_externas=["Abrir un PR"])))

    def test_niveles_invalidos(self):
        for n in (True, "2", 7, None):
            with self.subTest(nivel=n):
                self.assertTrue(any("riesgo.nivel" in e for e in self.errores({"nivel": n})))

    def test_un_contrato_viejo_avisa_y_sigue(self):
        c = copy.deepcopy(EJEMPLO)
        c.pop("riesgo", None)
        errores, avisos = rc.revisar(c)
        self.assertEqual(errores, [])
        self.assertTrue(any("riesgo" in a for a in avisos))

    def test_desde_el_nivel_dos_la_revision_es_completa(self):
        self.assertEqual(rc.nivel({**EJEMPLO, "riesgo": {"nivel": 1}})[0], "ligera")
        self.assertEqual(rc.nivel({**EJEMPLO, "riesgo": {"nivel": 2}})[0], "completa")
