# Guía de CI/CD: GitHub Actions

Para crear skills que revisan, diagnostican o preparan workflows. Es material para quien construye: pasa a la skill solo las reglas que el caso necesita, con su valor. Lo que ya sabe cualquier modelo sobra; lo que cambió en 2026 y lo que decidió el equipo, no.

Comprobado el 28 de diciembre de 2026. Las fuentes y sus fechas están en `forge/fuentes.json`, con id `gha-`.

## Lo que cambió en 2026

Un consejo correcto en 2025 hoy puede ser una falsa alarma o quedarse corto.

| Cambio | Consecuencia al revisar |
|---|---|
| Desde el 28 de octubre existe `.github/workflows/actions.lock`. Guarda el commit exacto de cada acción, también las que otra acción usa por dentro. GitHub lo considera más fuerte que fijar por SHA | Un tag como `@v4` no es un hallazgo si el workflow está cubierto por el lockfile. Sin lockfile, una acción de terceros se fija al SHA completo. El lockfile dice qué commit corre, no que sea seguro |
| Desde el 20 de julio, `actions/checkout` se niega a traer el código de un fork en `pull_request_target`, y en `workflow_run` si lo inició un PR. Vale para `v4` en adelante | Un SHA anterior a junio no trae esa protección. `allow-unsafe-pr-checkout: true` la apaga: es un hallazgo si después se ejecuta algo. `git fetch` o `gh pr checkout` la esquivan |
| Desde el 2 de diciembre, `pull_request_target` está bloqueado por defecto en repositorios públicos | En privados, internos y Enterprise Server no hay bloqueo: ahí el riesgo sigue igual |
| `pull_request_target` toma el workflow de la rama por defecto | Corregirlo en una rama no protege hasta que se une |

## Qué mirar

Cada fila es un hallazgo solo si se cumple la condición completa.

| Tema | Es un problema cuando | Arreglo |
|---|---|---|
| Código ajeno con llaves | Un disparador con secretos (`pull_request_target`, `workflow_run`, `issue_comment`) trae código o artefactos de un PR **y luego los ejecuta** (instalar dependencias también ejecuta) | `pull_request`, o separar en dos workflows |
| Inyección | `${{ }}` con texto que otro escribe (título, cuerpo, nombre de rama, comentario) va directo en `run:` | Pasarlo por `env:` y usar `"$VARIABLE"` |
| Permisos | No hay `permissions:`, o hay escritura que ningún paso usa | `contents: read` arriba y ampliar solo en el job que lo necesita |
| Llaves de nube | Claves de larga duración guardadas como secreto | OIDC, con la confianza limitada al repositorio y al ambiente o la rama. Una confianza con `*` anula la ventaja |
| Secretos expuestos | Van como argumento de un comando, se imprimen (`set -x` también), se transforman, o quedan en un artefacto o en caché. GitHub oculta en el log los secretos registrados, pero avisa que no lo garantiza: un token obtenido durante la ejecución, o una versión codificada, sale si nadie la registró | `env:` solo en el paso que lo usa; quitar la traza; registrar lo derivado con `::add-mask::` |
| Runner propio | Corre código de PR, o se reutiliza entre ejecuciones con acceso a la red interna | Efímero, con grupo propio |
| Despliegue sin freno | Llega a un ambiente que se trata como producción sin una persona que lo apruebe | `environment:` con revisores, o disparo manual |
| Dos despliegues a la vez | Dos ejecuciones pueden pisarse en el mismo ambiente | `concurrency:` con `cancel-in-progress: false` al desplegar |
| Pruebas que no frenan | `continue-on-error`, `|| true` o un `if: always()` dejan pasar un fallo hacia el despliegue | Quitarlo, o que el despliegue dependa del resultado |

## Lo que no se ve en el archivo

Un workflow no muestra todo. Di «no se ve aquí» y dónde mirarlo, en vez de darlo por malo o por bueno:

- Si `environment:` tiene revisores. Está en la configuración del repositorio. En repositorios privados, los revisores obligatorios piden GitHub Enterprise.
- El permiso por defecto de `GITHUB_TOKEN`, la política de acciones permitidas y si se exige lockfile.
- A quién deja entrar el rol de nube: está en la política de confianza, no en el workflow.
- Qué hace por dentro un workflow reutilizable o una acción propia.
- Si un runner propio se destruye después de cada job y a qué red llega.
- Si `actions.lock` cubre el workflow. Está en otro archivo.

## Qué preguntarle al equipo

Son las respuestas que cambian el veredicto y ningún archivo trae:

1. ¿Qué rama o ambiente se trata como producción, aunque no se llame así?
2. ¿Qué excepciones ya aceptaron, y hasta cuándo? Por ejemplo, acciones de su propia organización por tag.
3. ¿El repositorio es público o privado, y qué plan de GitHub tiene?
4. ¿Quién puede aprobar un despliegue, y puede ser la misma persona que lo lanzó?

## Herramientas

`zizmor` y `actionlint` encuentran en segundos, y siempre igual, buena parte de la lista. Si el equipo puede instalarlos, van en el pipeline y la skill se queda con lo que no ven: el contexto, la prioridad y las excepciones. `encaminamiento.md` explica por qué.
