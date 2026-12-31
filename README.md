# Skills de trabajo

[![CI](https://github.com/JuanPescoran/skills/actions/workflows/ci.yml/badge.svg)](https://github.com/JuanPescoran/skills/actions/workflows/ci.yml)

Ocho skills en español para trabajar con agentes de IA sin perder el control de lo que hacen. Cada una pregunta lo que falta, comprueba con scripts lo que se puede comprobar y dice qué no probó.

**In English:** eight agent skills, written in Spanish, for working with AI agents without losing control. Each one asks for what is missing, checks with scripts what can be checked, and says what it did not test. They ship with 426 automated tests that run offline.

| Skill | Versión | Qué hace | Cuándo usarla |
|---|---|---|---|
| [`developer`](skills/developer/SKILL.md) | 0.3.0 | Desarrolla un cambio de código y lo deja explicado archivo por archivo. Hace commits solo donde el repositorio lo permite. | Un cambio de código, un error, una vulnerabilidad o una PoC |
| [`po`](skills/po/SKILL.md) | 0.3.0 | Convierte un pedido vago en uno claro, busca si ya está hecho y registra lo acordado con su fuente. | Llega un pedido que no se entiende |
| [`investigar`](skills/investigar/SKILL.md) | 0.2.0 | Dice si algo va o no va hoy, con lo que está a favor, lo que está en contra y sus fuentes comprobadas. | ¿Vale la pena esta herramienta?, buscar papers, citar |
| [`tribunal`](skills/tribunal/SKILL.md) | 0.1.0 | Pone a prueba una idea o una decisión cara de deshacer y dice si pasa. | Antes de una decisión que cuesta deshacer |
| [`exponer`](skills/exponer/SKILL.md) | 0.1.0 | Prepara una exposición: láminas, guion con tiempo y preguntas difíciles. | Hay que presentar o sustentar algo |
| [`estudiar`](skills/estudiar/SKILL.md) | 0.1.0 | Enseña un tema con casos y lleva el registro de qué toca repasar. | Un examen, una certificación o un tema difícil |
| [`frontend`](skills/frontend/SKILL.md) | 0.2.0 | Diseña y construye páginas y pantallas con una idea propia, y las mide en el celular. | Una web, una landing o algo que se ve plano |
| [`skill-forge`](skills/skill-forge/SKILL.md) | 0.7.0 | Convierte un requerimiento en una skill probada, o decide que no hace falta una. | Un procedimiento que se repite |

## Instalar

En Claude Code 2.1.275 o posterior, escribe la línea de la que quieras:

```
/plugin install developer --marketplace JuanPescoran/skills
/plugin install po --marketplace JuanPescoran/skills
/plugin install investigar --marketplace JuanPescoran/skills
/plugin install tribunal --marketplace JuanPescoran/skills
/plugin install exponer --marketplace JuanPescoran/skills
/plugin install estudiar --marketplace JuanPescoran/skills
/plugin install frontend --marketplace JuanPescoran/skills
/plugin install skill-forge --marketplace JuanPescoran/skills
```

En la aplicación de Claude, comprime la carpeta de una skill, por ejemplo `skills/developer`, y súbela desde la configuración de skills. Tu plan o tu empresa tienen que permitirlo.

## Cuánta autonomía tiene `developer`

La decide cada repositorio, no la skill. Sin nada escrito, propone un plan y espera. Si el `AGENTS.md` de la rama principal dice `Autonomía: 1`, hace commits en una rama aparte y deja listo el PR. Nunca fusiona.

## Antes de usarlas en tu empresa

- Lee la skill que vas a instalar: es texto y scripts cortos de Python.
- Comprueba que tu empresa permita la herramienta y qué información se le puede dar.
- No le des a una skill archivos con claves.

## Probar

Cada skill trae sus pruebas, sin red. Python 3.11 o superior:

```
python herramientas/probar.py
```

`exponer` necesita `pip install python-pptx`, y `frontend`, `pip install playwright pillow` y Chrome. Sin eso se saltan y lo avisan.

## Límites

- Las mediciones de cada skill son pocas corridas, en casos inventados. Dicen que no está rota, no que sea la mejor.
- Los textos y las pruebas están en español.
- `po` prepara prompts para Microsoft 365 Copilot, pero no los envía.

## Licencia

[MIT](LICENSE). Úsalas, cámbialas y compártelas; solo conserva el aviso.
