# Destinos con reglas propias

Un repositorio de equipo ya decidió dónde va una skill, cómo se llama, qué lleva y en qué listas se anota. Casi nunca está en un solo documento. El **perfil** junta esas reglas una vez, para que la siguiente skill no dependa de volver a encontrarlas.

## Antes de abrir el repositorio

Lee primero `LICENSE` y `NOTICE`. Si dicen que el contenido es confidencial o de uso limitado, para ahí: que la persona te dé acceso a la carpeta no significa que su empresa permita usar esta IA con ella. Dilo, pregunta quién puede autorizarlo y mientras tanto ofrece esto:

- La persona corre `perfil.py crear` en su equipo. El script lee los archivos en esa máquina y deja un borrador.
- Ella completa las reglas, a mano o con la IA que su empresa sí aprobó.
- Tú trabajas con lo que te pueda compartir, o con un repositorio inventado de la misma forma.

## Usar un perfil que ya existe

```
python scripts/perfil.py buscar <repo> --perfiles <carpeta>
python scripts/perfil.py comprobar <perfil> --repo <repo>
```

Sin `--perfiles` busca en `<repo>/.skill-forge/` y en `~/.skill-forge/perfiles/`. Si `comprobar` avisa que una fuente cambió, vuelve a leer ese documento antes de confiar en sus reglas.

Con el perfil a la vista, el flujo cambia en tres puntos:

1. **Contrato.** Las reglas del destino entran como criterios con `como: script` cuando un control las mira y `persona` cuando no. Anota el `id` del perfil en `destino`. El nombre de la skill sigue la costumbre del destino.
2. **Construcción.** Trabaja en una carpeta aparte. Ahí se quedan `forge/`, `evals/` y tus notas. Si el destino guarda los casos de prueba en su propio archivo y formato, pásalos a ese formato; no lleves la carpeta.
3. **Entrega.** En una rama o en una copia:

```
python scripts/perfil.py llevar <perfil> --repo <repo> --skill <carpeta de trabajo>
python scripts/perfil.py revisar <perfil> --repo <repo> --skill <nombre>
```

`llevar` copia la skill ya entregada, sin lo que es de trabajo; si falta el sí de la persona o cambió después, se niega. Pega en el pull request la hoja de pasos de `forge/ficha.md`. `revisar` dice qué falta registrar, qué reglas tiene que mirar una persona y qué archivos tocaste. Registra lo que falte y repite hasta que diga 0 por corregir. Después lee una por una las reglas que ningún script comprueba, abre lo que escribiste y confirma cada una. Al final corre los comandos del destino que aparecen en la lista; léelos antes, porque ejecutan código de ese repositorio.

Un campo que pide evidencia, como «probado en», se llena con lo que pasó. Si no se probó, dilo así.

## Hacer un perfil

```
python scripts/perfil.py crear <repo> --salida <perfil>
```

El borrador trae lo que se puede contar: la carpeta de las skills, los archivos que nombran a casi todas (ahí se registra una nueva), los campos del encabezado, los comandos de CI y los documentos con normas. Un archivo que nombra a casi todas puede no ser un registro; quítalo si es casualidad.

Falta lo que hay que entender. Abre cada archivo de `fuentes` y de `por_leer`, y también dos skills que ya estén ahí, y escribe en `reglas` una entrada por cada decisión que afecte a una skill nueva:

```json
{"id": "R4", "texto": "La descripción no pasa de 200 caracteres. Rompe: pasarse, aunque el validador no lo mire", "origen": "docs/guia.md, «Descripción»", "comprueba": "persona"}
```

- `texto` lleva el valor exacto y qué lo rompe, una decisión por regla. `redaccion.md`, «Reglas que deciden», explica por qué.
- `comprueba` es `validador` si un control del destino falla cuando se incumple, `script` si la mira `perfil.py`, y `persona` si nadie se entera. Las de `persona` son las que se pierden. Si un control la cubre a medias, es `persona`.
- Busca también las reglas de contenido: qué no puede decir ninguna skill, cómo se tratan los datos, qué formato llevan los códigos. Suelen estar en registros de decisiones, lejos de la guía para agregar skills.
- En `registrar`, `texto` es lo que debe aparecer en ese archivo. Hazlo tan exacto como la costumbre: `| {nombre} |` para una fila de tabla.

- Una costumbre que ninguna norma escribe también se anota, y en `origen` se dice que es costumbre y en qué archivos se ve.
- Lo que se puede contar va además en `limites`, para que lo compruebe el script y no una persona: `descripcion_max`, `lineas_max`, `nombre` (expresión regular), `secciones` y `ultima_seccion`. Esas reglas llevan `comprueba: script`.
- `tambien_cambian` lista los archivos que se tocan con cada skill nueva y no la nombran por fuerza, como el historial o el número de versión. Confirma los que propone el borrador.
- Si un dato no consta, como quién responde por el perfil, escribe «No consta» y a quién preguntarle. No lo supongas.

Vacía `por_leer`: lo que traiga reglas pasa a `fuentes` con su huella, y lo demás se quita. `python scripts/perfil.py comprobar <perfil> --repo <repo>` dice la huella que falta y qué queda pendiente. Pide a alguien que conozca el destino que lo lea antes de usarlo.

## Dónde guardarlo

El perfil describe cómo trabaja un equipo, así que hereda la clasificación del repositorio. Uno `confidencial` o `restringido` se queda en la máquina o en el propio repositorio, nunca dentro de una skill: `revisar_skill.py` lo rechaza. Ponerlo en el repositorio de otros lo decide quien lo mantiene.

`assets/perfil.ejemplo.json` es un ejemplo inventado y completo.
