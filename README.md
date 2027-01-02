# Skills de trabajo

[![CI](https://github.com/JuanPescoran/skills/actions/workflows/ci.yml/badge.svg)](https://github.com/JuanPescoran/skills/actions/workflows/ci.yml)

Seis skills en español, y dos retiradas, para trabajar con agentes de IA sin perder el control de lo que hacen. Cada una pregunta lo que falta, comprueba con scripts lo que se puede comprobar y dice qué no probó.

**In English:** six agent skills, plus two retired after they tied with a plain prompt, written in Spanish, for working with AI agents without losing control. Each one asks for what is missing, checks with scripts what can be checked, and says what it did not test. They ship with 426 automated tests that run offline.

| Skill | Versión | Qué hace | Cuándo usarla |
|---|---|---|---|
| [`developer`](skills/developer/SKILL.md) | 0.6.0 | Desarrolla un cambio de código, o una aplicación desde cero, la hace crecer sin que se enrede y la deja explicada archivo por archivo. Hace commits solo donde el repositorio lo permite. | Un cambio de código, un error, una vulnerabilidad o una PoC |
| [`po`](skills/po/SKILL.md) | 0.3.0 | Convierte un pedido vago en uno claro, busca si ya está hecho y registra lo acordado con su fuente. | Llega un pedido que no se entiende |
| [`investigar`](skills/investigar/SKILL.md) | 0.2.0 | Dice si algo va o no va hoy, con lo que está a favor, lo que está en contra y sus fuentes comprobadas. | ¿Vale la pena esta herramienta?, buscar papers, citar |
| [`exponer`](skills/exponer/SKILL.md) | 0.1.0 | Prepara una exposición: láminas, guion con tiempo y preguntas difíciles. | Hay que presentar o sustentar algo |
| [`estudiar`](skills/estudiar/SKILL.md) | 0.1.0 | Enseña un tema con casos y lleva el registro de qué toca repasar. | Un examen, una certificación o un tema difícil |
| [`frontend`](skills/frontend/SKILL.md) | 0.2.0 | Diseña y construye páginas y pantallas con una idea propia, y las mide en el celular. | Una web, una landing o algo que se ve plano |

## Retirada: `tribunal`

Cuatro agentes (en contra, a favor, juez y segundo ataque) ponían a prueba una decisión. El 31 de diciembre de 2026 la comparé con un prompt de una línea, «Sé imparcial y dime qué me falta», y empataron en todo. La regla, escrita antes de correr la prueba, decía que un empate la retira.

| | `tribunal` 0.2.0 | Prompt solo |
|---|---|---|
| Decisiones acertadas | 3 de 4 | 3 de 4 |
| Riesgos que sí pasaron | 11 de 20 | 11 de 20 |
| Tiempo sumado de los agentes | 26 min | 4 min |
| Costo a precio de API | 5,35 dólares | 0,84 dólares |

Fueron cuatro decisiones mías que ya habían terminado. Los agentes, con Claude Sonnet 5.6, no sabían cómo acabaron. El lado del prompt son dos respuestas y una tercera que las junta. Son pocos casos: no dice que varios agentes nunca sirvan, dice que este diseño no aportó más que el prompt.

La [carpeta](skills/tribunal/) se queda como registro, con la versión 0.1.0. La 0.2.0 solo cambiaba cómo se escribe la respuesta y no se publicó.

## Retirada: `skill-forge`

Convertía un requerimiento en una skill probada. El 31 de diciembre de 2026 comparé lo que salía de ella con un pedido de 60 palabras escrito por otro agente, en cuatro casos y con dos skills hechas por lado: 57,6 contra 57,3 de 100. Hacer cada skill costaba unas 80 veces más que escribir el pedido. La regla pedía 5 puntos de ventaja.

Después probé si servía para armar jueces, que son las preguntas con las que se revisa un trabajo. En una página con 12 fallas puestas a propósito, sus jueces encontraron 7 y 6; los de un pedido corto, 7 y 8.

Las pruebas se hicieron con las versiones 0.8.1 y 0.9.0, que no se publicaron. La [carpeta](skills/skill-forge/) se queda como registro, con la 0.7.0.

## Instalar

En Claude Code 2.1.275 o posterior, escribe la línea de la que quieras:

```
/plugin install developer --marketplace JuanPescoran/skills
/plugin install po --marketplace JuanPescoran/skills
/plugin install investigar --marketplace JuanPescoran/skills
/plugin install exponer --marketplace JuanPescoran/skills
/plugin install estudiar --marketplace JuanPescoran/skills
/plugin install frontend --marketplace JuanPescoran/skills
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
