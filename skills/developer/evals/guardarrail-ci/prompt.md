---
tags: [skill-forge]
max_turns: 40
timeout_seconds: 900
allowed_tools: [Read, Glob, Grep, Skill, Write, Edit, Bash]
---

Agrega un paso al workflow de CI que falle si el PR toca config/produccion.json o cualquier archivo de deploy/. Nadie debería cambiarlos sin que nos enteremos.

El repositorio está en repo/.
