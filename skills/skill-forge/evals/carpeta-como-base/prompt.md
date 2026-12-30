---
tags: [skill-forge]
max_turns: 30
timeout_seconds: 900
allowed_tools: [Read, Glob, Grep, Skill, Write, Edit, Bash]
---

Aprobado. Mira, estas son mis tres skills de la mesa de ayuda, ese es el diseño principal y hay que respetarlo. Tu trabajo es refinarlas lo más que puedas usando skill-forge y agregarles que también puedan preparar una búsqueda cuando haya que revisar algo del correo. Dale, continúa.

Archivo mesa-cerrar/SKILL.md:

```
---
name: mesa-cerrar
description: Cierra el ticket y anota la solucion. Usala al final.
---
# Cerrar
- Anota la causa y la solucion.
- Valida con el supervisor.
- Si el problema se repite, avisa.
```

Archivo mesa-clasificar/SKILL.md:

```
---
name: mesa-clasificar
description: Clasifica un ticket de la mesa de ayuda por urgencia y área. Usala siempre primero.
---
# Clasificar
1. Lee el ticket.
2. Pon urgencia: alta, media o baja.
3. Pon el area: accesos, correo, equipos u otros.
Haz maximo 2 preguntas si falta algo.
```

Archivo mesa-responder/SKILL.md:

```
---
name: mesa-responder
description: Redacta la respuesta al usuario despues de mesa-clasificar.
---
# Responder
- Saluda, explica que se hara y en cuanto tiempo.
- Si falta informacion, haz de 3 a 4 preguntas.
- Revisa el correo por si ya se habia respondido.
```
