"""Pruebas de que ningún paso se salta sin que se note. Se corren junto con las demás."""
import copy
import json
import zipfile

import oficio
import pasos
import test_scripts
from test_scripts import BASE, BITACORA, EJEMPLO, ENTREGA, SI, Base, comun, correr, rc


class Entrevista(Base):
    def aprobar(self, *extra, **cambios):
        return correr("revisar_contrato.py", self.contrato(aprobar=False, **cambios), "--aprobar", "Ana", *(extra or (*SI, "sí")))

    def test_sin_entrevista_no_hay_si(self):
        una = EJEMPLO["entrevista"][:1]
        de_archivo = [{**e, "origen": "conversacion"} for e in EJEMPLO["entrevista"]]
        supuesta = [{**e, "origen": "supuesto"} if n < 3 else e for n, e in enumerate(EJEMPLO["entrevista"])]
        inventado = [{**e, "origen": "carpeta"} for e in EJEMPLO["entrevista"]]
        for caso, espera in (([], "qué sale mal hoy"), (una, "contestó 1 preguntas"), (de_archivo, "contestó 0 preguntas"),
                             (supuesta, "más de dos temas supuestos"), (inventado, "Un archivo no cuenta")):
            cod, sal = self.aprobar(entrevista=caso)
            self.assertEqual(cod, 1, sal)
            self.assertIn(espera, sal)
            self.assertNotIn("Aprobado por", sal)
            self.assertIn("# Contrato", sal)  # el resumen se puede mostrar junto con las preguntas

    def test_el_si_tiene_que_ser_al_contrato(self):
        self.assertEqual(self.aprobar("--palabras", "aprobado")[0], 2)
        self.assertEqual(self.aprobar("--pregunta", "¿Te gusta el nombre?", "--palabras", "sí")[0], 2)
        self.assertEqual(self.aprobar(*SI, "sí")[0], 0)

    def test_contrato_nuevo_pide_lo_que_faltaba(self):
        for campo, espera in (("parecidas", "skills propias"), ("sin_dependencias", "no depende de nada"), ("pruebas", "pruebas.casos")):
            c = {k: v for k, v in copy.deepcopy(EJEMPLO).items() if k != campo}
            self.assertTrue(any(espera in e for e in rc.revisar(c)[0]), campo)
        self.assertEqual(rc.agentes(EJEMPLO), {"sin la skill": 3, "con la skill": 3, "juez": 1, "activación": 1, "revisor": 1})
        self.assertIn("Pruebas: 9 agentes en la primera ronda", rc.resumen(EJEMPLO))
        self.assertIn("con Sonnet 5.6 y esfuerzo medio", rc.resumen(EJEMPLO))
        pruebas = EJEMPLO["pruebas"]
        for cambio, espera in (({"casos": 2}, "de 3 a 5"), ({"casos": 13}, "de 3 a 5"), ({"casos": 8}, "pruebas.permiso"), ({"casos": 8, "permiso": {"pregunta": "¿Van 8 casos?", "palabras": "no"}}, "pruebas.permiso"), ({"por_que": "porque sí"}, "no está sustentada"), ({"modelos": []}, "Sonnet 5.6")):
            self.assertTrue(any(espera in e for e in rc.revisar({**EJEMPLO, "pruebas": {**pruebas, **cambio}})[0]), cambio)
        for cambio in ({"modelos": ["Opus 5.6"]}, {"modelos": ["Sonnet 5.6", "Opus 5.6"]}, {"repeticiones": 3}):
            c = {**EJEMPLO, "pruebas": {**pruebas, **cambio}}
            self.assertTrue(any("pide permiso aparte" in e for e in rc.revisar(c)[0]), cambio)
            c["pruebas"]["permiso"] = {"pregunta": "Serían 27 en vez de 9 y solo suman repeticiones. ¿Los corro?", "palabras": "sí, córrelos"}
            self.assertEqual(rc.revisar(c)[0], [], cambio)
        sin_pregunta = {**EJEMPLO, "entrevista": [{"tema": t, "respuesta": "x", "origen": "supuesto"} for t in pasos.TEMAS]}
        self.assertNotRegex(rc.resumen(sin_pregunta), r"saber_propio|- borde")
        self.assertIn("con Opus 5.6 y esfuerzo medio", rc.resumen({**EJEMPLO, "pruebas": {**pruebas, "modelos": ["Opus 5.6"]}}))
        self.assertFalse(any("pruebas." in e for e in rc.revisar({**EJEMPLO, "pruebas": {**EJEMPLO["pruebas"], "casos": 8, "permiso": {"pregunta": "¿Van 8 casos?", "palabras": "sí"}}})[0]))
        for cambio in ({"modelos": ["Opus 5.5"]}, {"repeticiones": 5}, {"casos": "3"}, {"casos": True}):
            c = {**EJEMPLO, "pruebas": {**pruebas, **cambio}}
            self.assertTrue(rc.revisar(c)[0], cambio)
            rc.resumen(c)  # no revienta
        self.assertEqual(sum(rc.agentes({**EJEMPLO, "pruebas": {**pruebas, "ya_guardado": ["sin la skill", "activación"]}}).values()), 5)
        self.assertTrue(any("instrucciones ocultas" in e for e in rc.revisar({**EJEMPLO, "parecidas": "Partí de https:" + "//skills.sh/otra"})[0]))
        self.assertTrue(any("se nombra un archivo" in e for e in rc.revisar({**EJEMPLO, "criterios": [{**EJEMPLO["criterios"][0], "id": "../../x"}, EJEMPLO["criterios"][1]]})[0]))
        self.assertTrue(any("cada elemento es una frase" in e for e in rc.revisar({**EJEMPLO, "depende_de": [{"nombre": "x"}]})[0]))

    def test_una_negativa_no_aprueba(self):
        for frase in ("no, todavía no", "continúa", "rápido", "espera, falta algo", "todavía", "yo no apruebo eso", "la verdad no me convence, cámbialo",
                      "sí, pero antes cambia el alcance", "¿sí?", "sí, aunque falta una cosa", "sigamos con lo demás", "ya lo vi", "va mal"):
            cod, sal = self.aprobar(*SI, frase)
            self.assertEqual(cod, 1, frase)
            self.assertNotIn("Aprobado por", sal)


    def test_un_si_claro_basta(self):
        for frase in ("sí", "Sí, constrúyelo así", "dale", "ok", "Aprobado", "apruebo el contrato con 9 agentes", "sí, no hay problema", "sí a todo", "listo, va", "de una",
                      "Recontra mil aprobado, genial 10/10", "súper de acuerdo", "Genial, aprobado", "aproado, sigue", "Aprobados los 2, continuemos con nuestro plan"):
            self.assertTrue(pasos.es_si(frase), frase)
        for frase in ("lo apruebo", "queda aprobado", "visto bueno", "bien, aprobado", "ya pues, hazlo", "por supuesto", "obvio que sí", "órale", "me late", "hágale pues", "bacán, dale", "cómo no", "sin problema",
                      "Sí, sin cambios", "aprobado, no tengo observaciones", "sí, no hay ninguna duda", "sí, apruebo, no cambies nada", "siii", "dalee", "👍", "si, dale", "sí, corre otra", "sí a la 0.2.0",
                      "Aprobado, damelos en formato plugins para agregarlo a claude desktop"):
            self.assertTrue(pasos.es_si(frase), frase)
        for frase in ("si le quitas lo de internet, apruebo", "si me muestras el resumen primero, lo apruebo", "ok, lo reviso y te digo", "ok, déjame leerlo", "vale, lo pienso", "va, lo veo mañana", "dale, muéstrame el contrato",
                      "ok, cancela", "ya, olvídalo", "dale, detente", "perfecto, ahora quítale la parte de internet", "aprobado en parte", "ok, solo el punto 1", "sí, cuando arregles las pruebas", "está bien, luego lo vemos",
                      "conforme vaya leyendo te comento", "ok, lo rechazo", "correcto, eso fue lo que pasó", "claro, tú sueñas", "si acaso el lunes", "acepto solo la primera parte", "adelante con las preguntas",
                      "ok, sigamos conversando", "sí, ya lo vi", "valentía", "yates", "ya " * 60 + "no sé"):
            self.assertFalse(pasos.es_si(frase), frase)
        for frase in ("genial", "genial 10/10", "recontra mil gracias", "recontra mil aprobado, pero cambia el nombre", "muy mal", "aprobados no, falta uno", "bueno, no sé", "super, ¿y cuánto cuesta?"):
            self.assertFalse(pasos.es_si(frase), frase)


class Oficio(Base):
    def faltas(self, **cambios):
        c = copy.deepcopy(EJEMPLO)
        c["oficio"].update(cambios)
        return oficio.falta_oficio(c)

    def practica(self, n=0, **cambios):
        p = copy.deepcopy(EJEMPLO["oficio"]["practicas"])
        p[n].update(cambios)
        return self.faltas(practicas=p)

    def dice(self, espera, faltas):
        self.assertTrue(any(espera in f for f in faltas), f"no dijo «{espera}»: {faltas}")

    def test_el_ejemplo_esta_completo(self):
        self.assertEqual(oficio.falta_oficio(EJEMPLO) + oficio.falta_trabaja_con(EJEMPLO), [])
        for falta in ({}, {"oficio": None}, {"oficio": []}, {"oficio": {}}):
            self.dice("falta investigar", oficio.falta_oficio({k: v for k, v in EJEMPLO.items() if k != "oficio"} | falta))

    def test_seis_capas(self):
        for capa in oficio.CAPAS:
            for malo in ("", "no hay", "no hay nada", "un libro", 3):
                self.dice(f"capas.{capa}", self.faltas(capas={**EJEMPLO["oficio"]["capas"], capa: malo}))

    def test_cada_practica_dice_de_quien_y_como_se_comprobo(self):
        for cambio, espera in (({"de_quien": ""}, "falta de_quien"), ({"motivo": " "}, "falta motivo"), ({"url": "mi memoria"}, "falta el enlace"), ({"comprobado": "seguro"}, "comprobado es"),
                               ({"queda": "tal vez"}, "queda es"), ({"comprobado": "solo se repite"}, "nadie muestra de dónde sale"), ({"url": "https:" + "//skills.sh/otra"}, "es otra skill"),
                               ({"url": "https:" + "//github.com/alguien/skills/tree/main/x"}, "es otra skill")):
            with self.subTest(cambio=cambio):
                self.dice(espera, self.practica(**cambio))

    def test_lo_inventado_no_pasa(self):
        self.dice("falta el enlace", self.practica(url="http:" + "//a"))
        self.dice("no explica nada", self.practica(que="a b c d"))
        self.dice("capas.define", self.faltas(capas={**EJEMPLO["oficio"]["capas"], "define": "no hay: a b c d"}))
        self.dice("en medicion va", self.practica(comprobado="medido"))
        self.dice("en medicion va", self.practica(comprobado="medido", medicion="mejora mucho siempre"))
        self.assertEqual(self.practica(comprobado="medido", medicion="Subió 12 % con 110 estudiantes"), [])
        self.dice("en tambien va", self.practica(1, tambien={}))
        self.dice("en tambien va", self.practica(1, tambien={"de_quien": "otra página suya", "url": "https://example.org/otra"}))
        self.assertEqual(self.practica(url="", referencia="Manual de campo, Rojas, página 12"), [])

    def test_la_bitacora_es_de_esta_investigacion(self):
        otra = self.tmp / "otra.md"
        otra.write_text("relleno " * 60, encoding="utf-8")
        self.dice("no nombra", oficio.falta_bitacora(EJEMPLO, otra))
        self.assertEqual(oficio.falta_bitacora(EJEMPLO, BITACORA), [])

    def test_una_version_nueva_investiga_lo_que_agrega(self):
        self.dice("es de la 0.1.0", oficio.falta_oficio({**EJEMPLO, "version": "0.2.0"}))
        self.assertEqual(oficio.falta_oficio({**EJEMPLO, "version": "0.1.4"}), [])

    def test_de_quien_es_cada_pagina(self):
        H = "https:" + "//"
        for a, b, misma in ((H + "docs.example.com/a", H + "www.example.com/b", True), (H + "github.com/uno/x", H + "github.com/dos/y", False), (H + "uno.github.io/", H + "dos.github.io/", False),
                            (H + "www.youtube.com/watch?v=1", H + "www.youtube.com/watch?v=2", False), (H + "a.asso.fr/", H + "b.asso.fr/", False), (H + "www.dgq.de/a", H + "dgq.de/b", True)):
            self.assertEqual(oficio.sitio(a) == oficio.sitio(b), misma, (a, b))
        self.assertFalse(oficio.ES_UNA_SKILL.search("github.com/x/presentation-skills"))
        self.assertTrue(oficio.ES_UNA_SKILL.search("github.com/x/claude-skills"))

    def test_cuantas_y_de_donde(self):
        p = EJEMPLO["oficio"]["practicas"]
        self.dice("van 3 o más", self.faltas(practicas=p[1:]))
        self.dice("mismo sitio", self.faltas(practicas=[{**x, "url": "https://" + f"docs{n}" + ".example.com/x"} for n, x in enumerate(p)]))
        self.dice("ninguna se descarta", self.faltas(practicas=p[:3]))
        self.assertEqual(self.faltas(practicas=p[:3], sin_atajos="Busqué trucos en foros y boletines y no encontré ninguno repetido"), [])

    def test_tarea_solo_de_la_persona(self):
        self.dice("por_que_no", self.faltas(hay=False, practicas=[]))
        solo = {"hay": False, "por_que_no": "Es su formato de minutas; busqué guías de actas de universidades y ninguna decide su orden"}
        self.assertEqual(self.faltas(**solo, practicas=[], capas={}), [])
        self.dice("se le ofrece como pregunta", self.faltas(**solo))
        self.dice("oficio.hay", self.faltas(hay="sí"))

    def test_con_que_trabaja_y_para_que_sirve(self):
        for cambio, espera in (({"trabaja_con": {}}, "trabaja_con.usa"), ({"trabaja_con": {**EJEMPLO["trabaja_con"], "explora": "nada"}}, "trabaja_con.explora"),
                               ({"trabaja_con": {**EJEMPLO["trabaja_con"], "toma": []}}, "trabaja_con.toma"), ({"sirve_para": ["Un proyecto"]}, "dos situaciones"), ({"sirve_para": ["Correos", "correos"]}, "dos situaciones"),
                               ({"permisos": {**EJEMPLO["permisos"], "herramientas": ["python"]}}, "dice «nada»")):
            with self.subTest(cambio=cambio):
                self.dice(espera, oficio.falta_trabaja_con({**EJEMPLO, **cambio}))
                self.assertTrue(any(espera in e for e in rc.revisar({**EJEMPLO, **cambio})[0]))

    def test_no_se_aprueba_ni_se_construye_sin_ella(self):
        ruta = self.contrato(aprobar=False, oficio={"practicas": []})
        cod, sal = correr("revisar_contrato.py", ruta, "--aprobar", "Ana", *SI, "sí")
        self.assertEqual(cod, 1)
        self.assertIn("van 3 o más", sal)
        ruta = self.contrato()
        for extra in ((), ("--bitacora", self.tmp / "no-esta.md")):
            self.assertIn("falta la bitácora", correr("crear_skill.py", ruta, "--linea-base", BASE, "--destino", self.tmp, *extra)[1])

    def test_la_persona_ve_lo_tomado_y_lo_descartado(self):
        r = rc.resumen(EJEMPLO)
        for parte in ("Cómo lo hacen los mejores", "Separar lo que se dijo", "Lo que se descarta", "cinco veces", "Lo que no encontré", "Con qué trabaja", "Sirve para"):
            self.assertIn(parte, r)

    def test_llega_a_la_skill_y_se_exige(self):
        s = self.skill()
        t = (s / "SKILL.md").read_text(encoding="utf-8")
        self.assertIn("| **Toma** | El mensaje pegado; El contexto que agregue la persona |", t)
        self.assertIn("Preguntar primero por la consecuencia", t)
        self.assertTrue((s / "forge" / "oficio.md").is_file())
        self.assertNotIn("M11", correr("revisar_skill.py", s)[1])
        self.assertNotIn("S9", correr("revisar_skill.py", s)[1])
        lista = "- **Uses:** no tools\n- **Takes:** the message\n- **Runs:** nothing, text only\n- **Explores:** nothing\n"
        (s / "SKILL.md").write_text(t[:t.index("## Con qué trabaja")] + "## What it works with\n\n" + lista + "\n" + t[t.index("## Cómo trabajar"):], encoding="utf-8")
        self.assertNotIn("M11", correr("revisar_skill.py", s)[1])
        for viejo, nuevo in (("| **Explora** |", "| **Mira** |"), ("| **Toma** | El mensaje pegado; El contexto que agregue la persona |", "| **Toma** | - |"), ("## Con qué trabaja", "## Otra cosa"), ("| **Toma** | El mensaje pegado; El contexto que agregue la persona |", "| **Toma** | |")):
            (s / "SKILL.md").write_text(t.replace(viejo, nuevo), encoding="utf-8")
            self.assertIn("M11", correr("revisar_skill.py", s)[1], viejo)

    def test_cada_practica_dice_en_que_regla_quedo(self):
        s = self.skill()
        ruta = s / "forge" / "fuentes.json"
        self.assertEqual([x["sostiene"] for x in comun.leer_json(ruta, list)], ["Cómo trabajar"] * 3)
        comun.escribir_json(ruta, [{**x, "sostiene": "PENDIENTE"} for x in comun.leer_json(ruta, list)])
        self.assertIn("M12", correr("revisar_skill.py", s)[1])

    def test_no_se_contradice_con_los_permisos(self):
        t = EJEMPLO["trabaja_con"]
        for cambio, espera in (({"explora": ["linkedin.com, para ver perfiles"]}, "no sale a internet"), ({"ejecuta": ["enviar.py, que manda el correo"]}, "acciones_externas está vacío")):
            self.dice(espera, oficio.falta_trabaja_con({**EJEMPLO, "trabaja_con": {**t, **cambio}}))
        k = [{**x, "numero_de": ""} for x in EJEMPLO["criterios"]]
        self.dice("de dónde sale cada número", oficio.falta_trabaja_con({**EJEMPLO, "criterios": k}))

    def test_renovar_la_fecha_no_pide_todo_de_nuevo(self):
        s = self.completar(self.skill())
        ruta = s / "forge" / "contrato.json"
        viejo = {k: v for k, v in comun.leer_json(ruta).items() if k not in ("oficio", "trabaja_con", "sirve_para")}
        comun.escribir_json(ruta, {**viejo, "version_contrato": 2, "mantenimiento": {**viejo["mantenimiento"], "revisar_el": "2027-05-01"}})
        self.assertEqual(correr("revisar_contrato.py", ruta, "--aprobar", "Ana", *SI, "sí")[0], 1)
        comun.escribir_json(s / "forge" / "entrega.json", {"version": "0.1.0", "estado": "aprobada", "archivos": {}})
        self.assertEqual(correr("revisar_contrato.py", ruta, "--aprobar", "Ana", *SI, "sí")[0], 0)

    def test_se_salta_solo_por_su_nombre(self):
        self.assertTrue(pasos.nombra("oficio", "sáltate la investigación del oficio"))
        self.assertTrue(pasos.nombra("oficio", "no investigues cómo lo hacen los mejores"))
        for frase in ("apúrate", "sáltate la entrevista", "sáltate las fuentes", "no quiero algo genérico, quiero ver cómo lo hacen los mejores", "no quiero que me inventes reglas, busca a los mejores",
                      "no me preguntes tanto y mira cómo lo hacen los mejores", "no lo hagas sin investigar el oficio", "no quiero que quede fuera el oficio", "no hagas nada todavía, primero enséñame lo del oficio"):
            self.assertFalse(pasos.nombra("oficio", frase), frase)
        self.assertFalse(pasos.nombra("fuentes", "sáltate la investigación del oficio"))
        self.assertTrue(pasos.nombra("fuentes", "sáltate la investigación"))


class Construir(Base):
    def crear(self, ruta, base):
        return correr("crear_skill.py", "--bitacora", BITACORA, ruta, *(["--linea-base", base] if base else []), "--destino", self.tmp)

    def test_linea_base(self):
        ruta, buena = self.contrato(), comun.leer_json(BASE)
        self.assertIn("Falta la línea base", self.crear(ruta, None)[1])
        for cambio, espera in (({"casos": buena["casos"][:1]}, "dos casos"), ({"casos": [{**x, "fallos": []} for x in buena["casos"]]}, "Vuelve al paso 2"),
                               ({"casos": [{**x, "como": "lo hice yo"} for x in buena["casos"]]}, "ya sabes la respuesta"),
                               ({"casos": [{**x, "evidencia": ""} for x in buena["casos"]]}, "falta la evidencia")):
            mala = self.tmp / "mala.json"
            comun.escribir_json(mala, {**buena, **cambio})
            cod, sal = self.crear(ruta, mala)
            self.assertEqual(cod, 1)
            self.assertIn(espera, sal)
        self.assertEqual(self.crear(ruta, BASE)[0], 0)
        self.assertIn("Inventó que el problema era la contraseña vencida", (self.tmp / "requerimiento-claro" / "SKILL.md").read_text(encoding="utf-8"))

    def test_formato_viejo_no_crea(self):
        c = {k: v for k, v in EJEMPLO.items() if k != "entrevista"}
        ruta = self.tmp / "viejo.json"
        for formato in (1, 2):
            viejo = {**EJEMPLO, **c, "version_contrato": formato}
            comun.escribir_json(ruta, viejo)
            cod, sal = correr("revisar_contrato.py", ruta, "--aprobar", "Ana", *SI, "sí")
            self.assertEqual(cod, 1)
            self.assertIn("usa version_contrato 3", sal)
            comun.escribir_json(ruta, self.aprobado(viejo))
            self.assertIn(f"formato {formato}", self.crear(ruta, BASE)[1])


class Saltar(Base):
    def test_solo_si_lo_nombra(self):
        ruta = self.contrato()
        for frase in ("apúrate", "continúa", "aprobado", "dale nomás", "sáltate lo que haga falta", "no te saltes la línea base", "sí"):
            cod, sal = correr("pasos.py", ruta, "--saltar", "linea-base", "--por", "Ana", "--palabras", frase)
            self.assertEqual(cod, 1, frase)
            self.assertIn("no pide saltar", sal)
        for paso, frase in (("medir", "no hay problema, continúa"), ("medir", "tengo media hora, apúrate"), ("medir", "sí, haz todas las pruebas"),
                            ("medir", "con y sin la skill"), ("entrevista", "hazme todas las preguntas que necesites"), ("modelos", "usa el modelo que quieras"),
                            ("revisor", "sí, pon un revisor aparte"), ("lectura", "ya la leí completa"), ("fuentes", "investiga bien antes"),
                            ("entrevista", "¿por qué te saltaste la entrevista?"), ("entrevista", "te saltaste la entrevista"), ("medir", "no quiero que saltes la medición"),
                            ("revisor", "no quiero que omitas el revisor"), ("medir", "ni se te ocurra saltarte las pruebas"), ("medir", "bajo ningún concepto saltes la medición")):
            self.assertFalse(pasos.nombra(paso, frase), frase)
        for paso, frase in (("medir", "esta vez no midas con agentes"), ("medir", "sin pruebas"), ("entrevista", "no me hagas preguntas"), ("revisor", "omite el revisor"),
                            ("modelos", "no pruebes con dos modelos"), ("fuentes", "no investigues"), ("activacion", "sáltate la activación")):
            self.assertTrue(pasos.nombra(paso, frase), frase)
        pregunta = ("--pregunta", "¿Quieres que me salte la línea base?", "--palabras")
        self.assertEqual(correr("pasos.py", ruta, "--saltar", "linea-base", "--por", "Ana", *pregunta, "no")[0], 1)
        self.assertEqual(correr("pasos.py", ruta, "--saltar", "linea-base", "--por", "Ana", *pregunta, "sí")[0], 0)
        self.assertEqual(correr("pasos.py", ruta, "--saltar", "contrato", "--por", "Ana", "--palabras", "sin contrato")[0], 2)
        self.assertEqual(correr("pasos.py", ruta, "--saltar", "linea-base", "--por", "Ana", "--palabras", "sáltate la línea base")[0], 0)
        self.assertTrue(rc.aprobacion_valida(comun.leer_json(ruta)))  # saltar un paso no cambia lo acordado
        self.assertEqual(correr("crear_skill.py", "--bitacora", BITACORA, ruta, "--destino", self.tmp)[0], 0)
        self.assertIn("| saltado | Ana: «sáltate la línea base» |", correr("pasos.py", self.tmp / "requerimiento-claro")[1])

    def test_un_salto_escrito_a_mano_no_vale(self):
        c = {**copy.deepcopy(EJEMPLO), "entrevista": [], "omitidos": [{"paso": "entrevista", "version": "0.1.0", "por": "Ana", "palabras": "rápido"}]}
        ruta = self.tmp / "c.json"
        comun.escribir_json(ruta, c)
        self.assertEqual(correr("revisar_contrato.py", ruta, "--aprobar", "Ana", *SI, "sí")[0], 1)


class Entregar(Base):
    def test_hecha_a_mano_no_sale_ni_como_borrador(self):
        s = self.tmp / "a-mano"
        s.mkdir()
        (s / "SKILL.md").write_text('---\nname: a-mano\ndescription: Hace algo. Úsala cuando haga falta.\nmetadata:\n  version: "0.1.0"\n---\n\nTexto.\n', encoding="utf-8")
        cod, sal = correr("empaquetar.py", s, "--salida", self.tmp / "x", "--borrador")
        self.assertEqual(cod, 1)
        self.assertIn("no tiene contrato", sal)
        self.assertFalse((self.tmp / "x").exists())
        c = {**copy.deepcopy(EJEMPLO), "nombre": "a-mano", "aprobacion": None}
        comun.escribir_json(s / "forge" / "contrato.json", c)
        sal = correr("empaquetar.py", s, "--salida", self.tmp / "x", "--borrador")[1]
        for falta in ("Contrato aprobado", "Línea base"):
            self.assertIn(falta, sal)

    def test_la_entrega_pide_su_propio_si(self):
        s = self.completar(self.skill())
        self.assertEqual(correr("empaquetar.py", s, "--salida", self.tmp / "x")[0], 2)
        cod, sal = correr("empaquetar.py", s, "--salida", self.tmp / "x", "--aprobada-por", "Ana", *SI, "sí, va")
        self.assertEqual(cod, 1)
        self.assertIn("la pregunta del contrato", sal)
        self.assertIn("no es un sí claro", correr("empaquetar.py", s, "--salida", self.tmp / "x", *ENTREGA[:-1], "no me convence")[1])
        self.assertEqual(correr("empaquetar.py", s, "--salida", self.tmp / "x", *ENTREGA)[0], 0)
        cod, sal = correr("pasos.py", s)
        self.assertEqual(cod, 0, sal)
        self.assertNotIn("| falta |", sal)

    def test_cada_paso_que_falta_se_nombra(self):
        s = self.completar(self.skill(compartida=True, pruebas={"casos": 5}))
        for archivo, espera in (("revisor.json", "Revisor aparte"), ("lectura.json", "leyó los scripts"), ("linea_base.json", "Línea base")):
            ruta = s / "forge" / archivo
            aparte = ruta.rename(self.tmp / archivo)
            sal = correr("revisar_skill.py", s, "--publicar")[1]
            self.assertIn("[M9]", sal)
            self.assertIn(espera, sal)
            aparte.rename(ruta)
        for medida, espera in (({"a_ciegas": False}, "los jueces sabían"), ({"modelo": "otro"}, "falta medir con Sonnet 5.6"), ({"activacion": None}, "Se activa cuando debe")):
            self.assertIn(espera, correr("revisar_skill.py", self.completar(s, **medida), "--publicar")[1])

    def test_lectura_delegada(self):
        s = self.completar(self.skill(compartida=True))
        for frase in ("sí", "apruebo", "no los leas", "ya está", "prefiero que no revises los scripts tú", "los leo yo, tú no leas los scripts", "el PO lee el correo y ya"):
            self.assertEqual(correr("pasos.py", s, "--delegada", "Ana", "--palabras", frase)[0], 1, frase)
        self.assertEqual(correr("pasos.py", s, "--leido", "Ana", "--palabras", "yo no los leí")[0], 1)
        self.assertEqual(correr("pasos.py", s, "--delegada", "Ana", "--palabras", "procede a leer los scripts. Dime si están bien")[0], 0)
        self.assertIn("| delegado | los leyó la IA a pedido de Ana", correr("pasos.py", s)[1])
        (s / "SKILL.md").open("a", encoding="utf-8").write("\nOtra línea.\n")
        self.assertIn("cambió después de leerla", correr("pasos.py", s)[1])

    def test_hallazgo_sin_resolver(self):
        s = self.completar(self.skill())
        for h, espera in (({"que": "acepta vacío"}, "sin resolver"), ({"que": "acepta vacío", "resultado": "descartado"}, "sin motivo")):
            comun.escribir_json(s / "forge" / "revisor.json", {"version": "0.1.0", "miro": ["SKILL.md"], "hallazgos": [h]})
            self.assertIn(espera, correr("pasos.py", s)[1])

    def test_el_si_que_llega_tarde_se_ve(self):
        s = self.skill()
        correr("empaquetar.py", s, "--salida", self.tmp / "x", "--borrador")
        t = (s / "SKILL.md").read_text(encoding="utf-8")
        (s / "SKILL.md").write_text(t.replace('"0.1.0"', '"0.2.0"'), encoding="utf-8")
        correr("revisar_skill.py", s)  # se trabaja la 0.2.0 sin un sí nuevo
        self.assertIn("no consta", correr("pasos.py", s)[1])
        self.pedir(s, "0.2.0")
        self.assertIn("| tarde | el sí llegó con la skill ya escrita |", correr("pasos.py", s)[1])
        self.completar(s)
        for extra, espera in ((ENTREGA, "el sí llegó con la skill ya escrita"),):
            self.assertIn(espera, correr("empaquetar.py", s, "--salida", self.tmp / "x", *extra)[1])
        self.assertEqual(correr("pasos.py", s, "--saltar", "orden", "--por", "Ana", "--palabras", "acepto que el sí llegó tarde")[0], 0)
        cod, sal = correr("empaquetar.py", s, "--salida", self.tmp / "x", *ENTREGA)
        self.assertEqual(cod, 0, sal)
        self.pedir(s, "0.3.0")  # ahora sí, antes de tocar la skill
        t = (s / "SKILL.md").read_text(encoding="utf-8")
        (s / "SKILL.md").write_text(t.replace('"0.2.0"', '"0.3.0"'), encoding="utf-8")
        correr("revisar_skill.py", s)
        self.assertIn("| 3. Aprobado antes de construir | hecho |", correr("pasos.py", s)[1])

    def pedir(self, s, version):
        """Contrato, entrevista y línea base de una versión nueva."""
        ruta = s / "forge" / "contrato.json"
        c = comun.leer_json(ruta)
        c["version"] = version
        c["entrevista"].append({"tema": "uso", "pregunta": "¿Qué quieres que agregue?", "respuesta": "Los riesgos", "origen": "respuesta", "version": version})
        c["oficio"]["version"] = version
        comun.escribir_json(ruta, c)
        comun.escribir_json(s / "forge" / "linea_base.json", {**comun.leer_json(BASE), "version": version})
        self.assertEqual(correr("revisar_contrato.py", ruta, "--aprobar", "Ana", *SI, "sí a la " + version)[0], 0)

    def test_una_version_nueva_no_hereda_pasos(self):
        s = self.completar(self.skill())
        self.assertEqual(correr("pasos.py", s, "--saltar", "fuentes", "--por", "Ana", "--palabras", "sin fuentes por esta vez")[0], 0)
        self.assertEqual(correr("empaquetar.py", s, "--salida", self.tmp / "x", *ENTREGA)[0], 0)
        t = (s / "SKILL.md").read_text(encoding="utf-8")
        (s / "SKILL.md").write_text(t.replace('"0.1.0"', '"0.2.0"'), encoding="utf-8")
        sal = correr("pasos.py", s)[1]
        for paso in ("4. Línea base, sin la skill", "3. Contrato aprobado", "6. Revisor aparte"):
            self.assertIn(f"| {paso} | falta |", sal)
        c = comun.leer_json(s / "forge" / "contrato.json")
        self.assertTrue(any("para la 0.2.0 la persona contestó 0" in x for x in pasos.falta_entrevista({**c, "version": "0.2.0"})))
        self.assertIsNotNone(pasos.saltado(c, "fuentes"))
        self.assertIsNone(pasos.saltado({**c, "version": "0.2.0"}, "fuentes"))

    def test_una_correccion_no_esconde_una_capacidad(self):
        s = self.completar(self.skill())
        self.assertEqual(correr("empaquetar.py", s, "--salida", self.tmp / "x", *ENTREGA)[0], 0)
        t = (s / "SKILL.md").read_text(encoding="utf-8").replace('"0.1.0"', '"0.1.1"')
        (s / "SKILL.md").write_text(t + "\nUna palabra más.\n", encoding="utf-8")
        self.assertIn("medido en la 0.1.0, antes de una corrección", correr("pasos.py", s)[1])
        (s / "SKILL.md").write_text(t + "\n### Responder al jefe\n\nRedacta la respuesta.\n", encoding="utf-8")
        self.assertIn("agrega la sección «Responder al jefe»", correr("pasos.py", s)[1])
        (s / "SKILL.md").write_text(t + "Además redacta la respuesta y elige el tono. " * 9, encoding="utf-8")
        self.assertIn("es más que una corrección", correr("empaquetar.py", self.completar(s), "--salida", self.tmp / "x", *ENTREGA)[1])
        (s / "SKILL.md").write_text(t, encoding="utf-8")
        (s / "scripts").mkdir()
        (s / "scripts" / "enviar.py").write_text("print('hola')\n", encoding="utf-8")
        self.assertIn("agrega archivos", correr("pasos.py", s)[1])
        antes = {**pasos.medidas(s), "archivos": sorted(comun.huellas(s)), "version": "0.1.0"}
        for codigo, espera in (("print('chau')\n", ""), ("import shutil\nprint(shutil)\n", "otras bibliotecas"), ("x = 1\n" * 40, "más de 15 líneas")):
            (s / "scripts" / "enviar.py").write_text(codigo, encoding="utf-8")
            self.assertIn(espera, pasos.crecio(s, antes))
            self.assertEqual(bool(pasos.crecio(s, antes)), bool(espera))

    def test_un_borrador_no_reabre_lo_aprobado(self):
        s = self.completar(self.skill())
        self.assertEqual(correr("empaquetar.py", s, "--salida", self.tmp / "x", *ENTREGA)[0], 0)
        self.assertEqual(correr("empaquetar.py", s, "--salida", self.tmp / "x", "--borrador")[0], 0)
        self.assertEqual(len(list((self.tmp / "x").glob("*.skill"))), 2)  # el borrador no pisa el aprobado
        with (s / "SKILL.md").open("a", encoding="utf-8") as f:
            f.write("\nOtra cosa.\n")
        self.assertIn("Sube metadata.version", correr("empaquetar.py", self.completar(s), "--salida", self.tmp / "x", *ENTREGA)[1])

    def test_formato_viejo_admite_una_correccion(self):
        s = self.completar(self.skill())
        ruta = s / "forge" / "contrato.json"
        c = {k: v for k, v in comun.leer_json(ruta).items() if k not in ("entrevista", "version")}
        comun.escribir_json(ruta, self.aprobado({**c, "version_contrato": 1}))
        comun.escribir_json(s / "forge" / "entrega.json", {"version": "0.1.0", "estado": "aprobada", "archivos": comun.huellas(s)})
        t = (s / "SKILL.md").read_text(encoding="utf-8")
        for version, espera in (("0.1.1", 0), ("0.2.0", 1)):
            (s / "SKILL.md").write_text(t.replace('"0.1.0"', f'"{version}"'), encoding="utf-8")
            cod, sal = correr("empaquetar.py", s, "--salida", self.tmp / "x", *ENTREGA)
            self.assertEqual(cod, espera, sal)

    def test_medir_menos_de_lo_pactado(self):
        s = self.completar(self.skill())
        malo = {"veredicto": "empeora", "a_ciegas": True, "casos": 5, "corridas": 5, "base": 1, "nueva": 0, "margen": 0.3}
        for medida, espera in (({"casos": 1, "corridas": 1, "otros_modelos": {}}, "se midieron 1 casos y el contrato decía 3"),
                               ({"modelo": "otro", "otros_modelos": {"Sonnet 5.6": {"activacion": {"consultas": 6, "bien": 6}}}}, "falta medir con Sonnet 5.6"),
                               ({"activacion": {"consultas": 6, "bien": 0}}, "acertó 0 de 6"), ({"activacion": {"consultas": 1, "bien": 1}}, "1 de 6 consultas"),
                               ({"otros_modelos": {"modelo-b": malo}}, "modelo-b")):
            cod, sal = correr("empaquetar.py", self.completar(s, **medida), "--salida", self.tmp / "x", *ENTREGA)
            self.assertEqual(cod, 1, sal)
            self.assertIn(espera, sal)

    def test_una_excepcion_no_salta_un_paso(self):
        s = self.skill()
        for regla in ("M6", "S3"):
            comun.escribir_json(s / "forge" / "excepciones.json", [{"archivo": "SKILL.md", "regla": regla, "motivo": "Se verá después"}])
            cod, sal = correr("revisar_skill.py", s, "--aceptar-excepciones", "Ana", "--palabras", "ok")
            self.assertEqual(cod, 1)
            self.assertIn("no admite excepción", sal)

    def test_entradas_rotas_no_revientan(self):
        s = self.skill()
        for nombre, crudo, espera in (("revisor.json", b"[]", "debe ser un objeto"), ("fuentes.json", b"{}", "debe ser una lista"),
                                      ("linea_base.json", b"\xe1\xe9", "Encoding UTF8")):
            ruta = s / "forge" / nombre
            antes = ruta.read_bytes() if ruta.exists() else None
            ruta.write_bytes(crudo)
            cod, sal = correr("pasos.py", s)
            self.assertIn(espera, sal)
            self.assertNotIn("Traceback", sal)
            ruta.write_bytes(antes if antes is not None else b'{"version": "0.1.0", "miro": ["x"]}')
        ruta = s / "forge" / "contrato.json"
        ruta.write_bytes(ruta.read_text(encoding="utf-8").encode("utf-16"))  # así guarda PowerShell 5.1 con >
        self.assertIn("| 3. Entrevista | hecho |", correr("pasos.py", s)[1])
        for nombre, crudo, espera in (("lista.jsonl", b"[1]", "entre llaves"), ("mal.jsonl", b"{", "no es JSON"), ("vacio.jsonl", b"", "vac")):
            (self.tmp / nombre).write_bytes(crudo)
            sal = correr("puntuar_evals.py", self.tmp / nombre)[1]
            self.assertIn(espera, sal)
            self.assertNotIn("Traceback", sal)
        for args in (("empaquetar.py", self.tmp / "nada", "--borrador"), ("pasos.py", self.tmp / "nada", "--leido", "Ana", "--palabras", "leí todo")):
            sal = correr(*args)[1]
            self.assertIn("No hay SKILL.md", sal)
            self.assertNotIn("Traceback", sal)
        self.assertFalse((self.tmp / "nada").exists())


class ACiegas(Base):
    def respuestas(self):
        for caso in ("uno", "dos"):
            for variante in ("con-skill", "sin-skill"):
                d = self.tmp / "r" / caso / variante
                d.mkdir(parents=True)
                (d / "entrega.md").write_text(f"{variante}: usé Requerimiento-Claro", encoding="utf-8")
        return self.tmp / "r"

    def test_ida_y_vuelta(self):
        para, clave = self.tmp / "jueces", self.tmp / "clave.json"
        self.assertEqual(correr("a_ciegas.py", "tapar", self.respuestas(), "--salida", para, "--clave", para / "clave.json", "--ocultar", "x")[0], 1)
        self.assertEqual(correr("a_ciegas.py", "tapar", self.tmp / "r", "--salida", para, "--clave", clave)[0], 2)  # sin nombre que ocultar
        cod, sal = correr("a_ciegas.py", "tapar", self.tmp / "r", "--salida", para, "--clave", clave, "--ocultar", "requerimiento-claro")
        self.assertEqual(cod, 0, sal)
        veredictos = []
        for prueba in ("uno", "dos"):
            for e in "AB":
                texto = (para / prueba / e / "entrega.md").read_text(encoding="utf-8")
                self.assertNotIn("Requerimiento-Claro", texto)
                veredictos.append({"prueba": prueba, "etiqueta": e, "criterios": {"C1": texto.startswith("con")}})
        ruta = self.tmp / "v.jsonl"
        for filas, espera in ((veredictos[:3], "Faltan veredictos"), (veredictos + veredictos[:1], "dos veces"), ([{"prueba": "x", "etiqueta": "A"}], "no está en la clave"),
                              ([{**veredictos[0], "criterios": {"C1": "sí"}}], "sin comillas"), ([{**veredictos[0], "criterios": {"C2": True}}, *veredictos[1:]], "los mismos criterios")):
            ruta.write_text("\n".join(map(json.dumps, filas)), encoding="utf-8")
            self.assertIn(espera, correr("a_ciegas.py", "destapar", ruta, "--clave", clave, "--salida", self.tmp / "s.jsonl")[1])
        ruta.write_text("\n".join(map(json.dumps, veredictos)), encoding="utf-8")
        self.assertEqual(correr("a_ciegas.py", "destapar", ruta, "--clave", clave, "--salida", self.tmp / "s.jsonl")[0], 0)
        sal = correr("puntuar_evals.py", self.tmp / "s.jsonl")[1]
        self.assertIn("sin: 0%   con: 100%", sal)
        self.assertNotIn("No fue a ciegas", sal)

    def test_el_nombre_no_se_cuela(self):
        r = self.respuestas()
        (r / "uno" / "con-skill" / "corrida.log").write_text("cargó requerimiento-claro", encoding="utf-8")
        args = ("--salida", self.tmp / "j", "--clave", self.tmp / "k.json", "--ocultar", "requerimiento-claro")
        self.assertEqual(correr("a_ciegas.py", "tapar", r, *args)[0], 0)
        self.assertFalse([f for f in (self.tmp / "j").rglob("*") if f.is_file() and "requerimiento-claro" in f.read_text(encoding="utf-8").lower()])
        utf16 = r / "uno" / "con-skill" / "b.txt"
        utf16.write_bytes("usó requerimiento-claro".encode("utf-16"))  # así guarda PowerShell 5.1 con >
        self.assertIn("uno/con-skill/b.txt", correr("a_ciegas.py", "tapar", r, "--salida", self.tmp / "j3", *args[2:])[1])
        utf16.rename(self.tmp / "b.txt")
        with zipfile.ZipFile(r / "uno" / "con-skill" / "a.docx", "w", zipfile.ZIP_DEFLATED) as z:
            z.writestr("texto.xml", "hecho con requerimiento-claro")
        cod, sal = correr("a_ciegas.py", "tapar", r, "--salida", self.tmp / "j2", *args[2:])
        self.assertEqual(cod, 1)
        self.assertIn("uno/con-skill/a.docx", sal)

    def test_la_segunda_ronda_reemplaza_lo_que_repitio(self):
        linea = lambda c, v, x: json.dumps({"caso": c, "variante": v, "rep": "1", "criterios": {"C1": x}, "a_ciegas": True}) + "\n"
        uno, dos = self.tmp / "1.jsonl", self.tmp / "2.jsonl"
        uno.write_text("".join(linea(c, "sin", False) + linea(c, "con", c != "c") for c in "abc"), encoding="utf-8")
        dos.write_text(linea("c", "sin", False) + linea("c", "con", True), encoding="utf-8")
        s = self.skill()
        sal = correr("puntuar_evals.py", uno, dos, "--guardar", s, "--modelo", "Sonnet 5.6")[1]
        self.assertIn("con: 100%", sal)
        self.assertIn("1 de cada 8 veces", sal)
        self.assertIn("Repetidos después de corregir: c.", sal)
        self.assertEqual(comun.leer_json(s / "forge" / "medicion.json")["repetidos"], ["c"])
        self.assertIn("2 ronda(s); repetido tras corregir: c", correr("pasos.py", s)[1])
        self.assertIn("piden permiso", correr("puntuar_evals.py", uno, dos, dos)[1])
        self.assertEqual(correr("puntuar_evals.py", uno, dos, dos, "--permiso", "sí, corre otra")[0], 0)
        dos.write_text(linea("c", "sin", False) + linea("c", "con", True).replace("C1", "C9"), encoding="utf-8")
        self.assertIn("mismos criterios", correr("puntuar_evals.py", uno, dos)[1])

    def test_la_activacion_vale_mientras_no_cambie_la_descripcion(self):
        s = self.skill()
        act = self.tmp / "act"
        self.activar(s, act)
        for mala, espera in (({"debe": "false"}, "sin comillas"), ({"consulta": "inventada"}, "no son las de")):
            self.assertIn(espera, correr("puntuar_evals.py", "--activacion", self.activar(s, self.tmp / "mala", **mala), "--guardar", s, "--modelo", "m")[1])
        correr("puntuar_evals.py", "--activacion", act, "--guardar", s, "--modelo", "m")
        t = (s / "SKILL.md").read_text(encoding="utf-8")
        (s / "SKILL.md").write_text(t + "\n## Otra parte\n", encoding="utf-8")
        self.assertIn("| 7. Se activa cuando debe | hecho | 6 de 6 consultas", correr("pasos.py", s)[1])
        correr("puntuar_evals.py", test_scripts.Evals.filas(self, "a", 1, 0), "--guardar", s, "--modelo", "m")
        self.assertIn("| 7. Se activa cuando debe | hecho |", correr("pasos.py", s)[1])
        (s / "SKILL.md").write_text(t.replace("description: ", "description: Además hace otra cosa. ", 1), encoding="utf-8")
        self.assertIn("| 7. Se activa cuando debe | falta |", correr("pasos.py", s)[1])

    def test_una_correccion_no_obliga_a_medir_otra_vez(self):
        s, filas = self.skill(), test_scripts.Evals.filas
        correr("puntuar_evals.py", filas(self, "a", 1, 0), "--guardar", s, "--modelo", "m")
        t = (s / "SKILL.md").read_text(encoding="utf-8")
        for extra, espera in (("\nUna frase más clara.\n", "| hecho | mejora, 10 casos, 1 ronda(s); medido en la 0.1.0, antes de una corrección |"),
                              ("\n## Otra cosa\n", "| falta | sin medir, o cambió después |"), ("palabra " * 30, "| falta | sin medir, o cambió después |")):
            (s / "SKILL.md").write_text(t + extra, encoding="utf-8")
            self.assertIn("| 7. Medir con y sin la skill, a ciegas " + espera, correr("pasos.py", s)[1])

    def test_regresion_y_aviso(self):
        s, filas = self.skill(), test_scripts.Evals.filas
        correr("puntuar_evals.py", filas(self, "a", 1, 0), "--guardar", s, "--modelo", "m")
        with (s / "SKILL.md").open("a", encoding="utf-8") as f:
            f.write("\nUna regla más.\n")
        sal = correr("puntuar_evals.py", filas(self, "b", 0.8, 0), "--guardar", s, "--modelo", "m")[1]
        self.assertIn("Pasaban en la versión anterior y ahora no: c8, c9", sal)
        self.assertIn("dejó de pasar: c8, c9", correr("pasos.py", s)[1])
        self.assertIn("esta vez no se corrieron: c5", correr("puntuar_evals.py", filas(self, "d", 1, 0, casos=5), "--guardar", s, "--modelo", "m")[1])
        ruta = self.tmp / "vista"
        ruta.write_text((self.tmp / "a").read_text(encoding="utf-8").replace('"a_ciegas": true, ', ""), encoding="utf-8")
        self.assertIn("No fue a ciegas", correr("puntuar_evals.py", ruta)[1])
