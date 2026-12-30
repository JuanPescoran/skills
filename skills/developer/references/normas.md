# Normas vigentes

Sirve para citar bien y para saber si algo envejeció. No es una lista de lo que hay que revisar en cada cambio.

Comprobado el 28 de diciembre de 2026. Las fuentes y la fecha de la próxima revisión están en `forge/fuentes.json`.

| Norma | Edición vigente | Para qué usarla aquí |
|---|---|---|
| OWASP Top 10 | 2025. Entraron la cadena de suministro (A03) y el mal manejo de errores (A10) | Nombrar un riesgo web ante alguien que no es de seguridad |
| OWASP ASVS | 5.0.0, de mayo de 2025. Los números de la 4 ya no coinciden | Requisitos verificables. Cita la versión junto al número, como `v5.0.0-1.2.5` |
| CWE Top 25 | 2026, publicado el 16 de diciembre. Subieron mucho falta de autenticación (CWE-306, del 21 al 4) y control de acceso (CWE-284, del 19 al 5) | Clasificar una falla concreta en un informe |
| CWE | 5.1, del 16 de diciembre de 2026 | El identificador exacto |
| ISO/IEC 25010 | 2023. Son nueve características, no las ocho de 2011 | Hablar de calidad del producto |
| ISO/IEC 27001 y 27002 | 2022. El control 8.28 es código seguro y el 8.29, pruebas de seguridad | Explicar a un auditor qué control cubre el cambio |
| NIST SSDF | 1.1, final. La 1.2 sigue en borrador desde diciembre de 2025 | Prácticas de desarrollo seguro. No cites la 1.2 como vigente |
| Kubernetes | 1.38, del 16 de diciembre de 2026. La 1.35 deja de tener soporte el 28 de febrero de 2027 | Saber si el clúster y sus manifiestos siguen al día |

## La vara de SonarQube

La puerta «Sonar way» mira solo el código nuevo: ningún problema nuevo, 80 % o más de cobertura y 3 % o menos de duplicación. Cobertura y duplicación no cuentan si hay menos de 20 líneas nuevas. Los «security hotspots» se están retirando: ahora salen como vulnerabilidades o problemas de seguridad. Hay otra puerta para código hecho con agentes, que usa los mismos umbrales y deja pasar los problemas menores de mantenimiento.

## GitHub Actions, lo que cambió en 2026

- `.github/workflows/actions.lock` fija el commit de cada acción desde octubre. Si el workflow está cubierto, un tag como `@v4` no es un hallazgo.
- `actions/checkout` ya no trae código de un fork en `pull_request_target`, salvo con `allow-unsafe-pr-checkout: true`.
- `pull_request_target` viene bloqueado en repositorios públicos desde el 2 de diciembre. En los privados, no.
- `actions/checkout` trae un solo commit. Un paso que compara con la rama base necesita más historial con `fetch-depth`.

## Cuando una norma cambia

La guía no se actualiza sola. Si alguien avisa que salió una edición nueva, o si la fecha de arriba tiene más de tres meses, dilo en una línea y no la busques con el código abierto. Se hace en otra conversación, sin el repositorio: abrir la página oficial, comparar la edición con esta tabla, y corregir la fila y lo que dependa de ella.
