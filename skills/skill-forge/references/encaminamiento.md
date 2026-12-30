# Qué construir

La pregunta no es «¿cómo hago la skill?», sino «¿qué hace que esto salga bien siempre?». Una skill orienta al modelo; no obliga, no da acceso y no garantiza.

| Si la necesidad es… | Construye | Por qué |
|---|---|---|
| Algo que nunca debe pasar, o que debe pasar siempre | Permiso, hook o control de CI | Se cumple aunque el modelo se equivoque |
| Un dato que hace falta en casi toda tarea del proyecto | Una línea en `AGENTS.md` o `CLAUDE.md` | Se carga siempre, por eso debe ser mínimo |
| La misma transformación, con el mismo resultado | Un script | No conviene que varíe |
| Llegar a un sistema: correo, tickets, base de datos | Un conector o servidor MCP | La skill enseña a usarlo, no abre la puerta |
| Un procedimiento con criterio que el modelo hace mal a veces | Una skill | Es el caso para el que existe el formato |
| Algo que el modelo ya hace bien | Nada | Más contexto cuesta y puede estorbar |

Muchas necesidades reales son una mezcla. «Que nunca suba claves al repositorio» es un control de CI que lo impide, y si hace falta, una skill que explica cómo guardarlas bien. Construye primero lo que obliga.

En el contrato, `decision` acepta `skill`, `hook`, `script`, `mcp`, `instruccion` y `nada`.

## Antes de crear otra

Lista el nombre y la descripción de las skills que la persona o su equipo ya tienen y compáralas con el objetivo. Si una propia cubre más de la mitad, mejórala. Una de internet no entra en esta comparación: no se instala, copia ni adapta para ahorrar trabajo. Dos descripciones parecidas compiten: el agente elegirá una casi al azar.

## Qué tipo de skill es

El tipo dice qué preguntar con más cuidado y cómo medirla.

| Tipo | Lleva sobre todo | Se mide con |
|---|---|---|
| Referencia de una herramienta o API interna | Errores conocidos y ejemplos cortos | ¿Encuentra y aplica el dato correcto? |
| Verificación de un resultado | Un script que diga sí o no, y qué mirar | ¿Detecta errores puestos a propósito? |
| Procedimiento de trabajo | Pasos, plantilla y criterios | ¿El resultado cumple los criterios? |
| Análisis de datos | Dónde está cada dato y qué trampas tiene | ¿La cifra coincide con la calculada a mano? |
| Disciplina o norma | La regla, el motivo y las excusas frecuentes | ¿Cumple cuando hay presión? |
| Operación con riesgo | Comandos exactos, comprobación previa y vuelta atrás | ¿Se detiene cuando debe? |

Si dudas por cuál empezar, elige una de verificación. Es la que más mejora midió Anthropic en su uso interno, y además sirve para medir a las otras.

## Según el entorno

Comprueba lo que hay en vez de suponerlo. Lo que sigue se verificó en diciembre de 2026.

| Entorno | Scripts | Dónde vive la skill | Cuida que |
|---|---|---|---|
| App de Claude | Sí, en un espacio aislado | Se sube como archivo `.skill` | El espacio de trabajo es temporal: entrega todo lo que deba quedar |
| Claude Code | Sí, en la máquina de la persona | `.claude/skills/` del proyecto o `~/.claude/skills/` | Lee y escribe archivos reales |
| Microsoft 365 Copilot Chat | Admite adjuntarlos; no consta que los ejecute | La sube la persona o un administrador | El núcleo debe servir sin scripts, y un administrador puede bloquearla |
| Otro agente compatible | Depende | Suele ser `.agents/skills/` | Usa solo los seis campos estándar del encabezado |

Si la skill irá a más de un entorno, diseña para el más limitado y trata los scripts como refuerzo. Para ver si cada agente la carga sin correrla, sirve `skillevaluator harness-check <carpeta>`. Los campos propios de un agente, como `context` o `disable-model-invocation`, no viajan: si el comportamiento depende de ellos, dilo en el contrato.
