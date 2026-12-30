# Dónde buscar

Lee solo la fila de tu tema. La columna «Trampa» dice qué aparece primero y no sirve.

## Software e IA

| Tema | Empieza aquí | Después | Trampa |
|---|---|---|---|
| **IA y agentes** | Anthropic: `anthropic.com/engineering`, `claude.com/resources` (guías y «Notes from the Field»). OpenAI: `developers.openai.com/tracks/building-agents` y su cookbook. Google: `docs.cloud.google.com/architecture/agentic-ai-overview` | arXiv, las notas de versión de cada herramienta, informes de incidentes | Consultoras y vendedores que definen el término para venderlo. Rankings de «mejores frameworks» |
| **Aprender IA** | Cursos abiertos de Anthropic: `academy.claude.com` y `anthropic.skilljar.com` | `references/donde-se-estudia.md`: cursos, guías de examen y entrevistas, con lo que está cerrado | Cursos de terceros y bancos de preguntas «reales» |
| **Lenguaje o framework** | La documentación de la versión que usan y su lista de cambios | El repositorio: versiones, problemas abiertos, avisos de seguridad | Tutoriales de una versión anterior |
| **Nube y contenedores** | Los centros de arquitectura de AWS, Azure y Google Cloud; `kubernetes.io/docs` | Informes de incidentes con fecha y causa | Comparativas escritas por un proveedor |
| **CI/CD** | `docs.github.com` o la del sistema que usen | Avisos de seguridad de las acciones que se usan | Recetas que fijan versiones por etiqueta |
| **Seguridad** | OWASP, CWE, NIST y el aviso del fabricante | CISA KEV, para saber si ya se explota | Blogs que venden un escáner |
| **Fin de soporte** | El calendario del fabricante | `endoflife.date` | «Obsoleto» dicho por quien vende el reemplazo |

Para lo emergente: las notas de versión, el blog de ingeniería de quien lo construye y arXiv de los últimos 12 meses. Las redes sirven para enterarse de un nombre; después ve a la fuente. Que algo sea nuevo y rápido de adoptar no dice que sirva para este caso: busca una medición que no sea de quien lo hizo.

## Ciencia y todo lo demás

| Tema | Empieza aquí | Después | Trampa |
|---|---|---|---|
| **Papers de cualquier campo** | OpenAlex: `api.openalex.org/works?search=<tema en inglés>`, ordenado por relevancia | Crossref, Semantic Scholar, y los que citan al mejor que encontraste | Ordenar por citas: trae artículos famosos que no tienen que ver |
| **Salud** | Cochrane, OMS, guías nacionales, PubMed | MedlinePlus, para explicarlo simple | Un solo estudio chico; suplementos |
| **Educación y psicología** | ERIC, revisiones y metaanálisis | SciELO y Redalyc, en español | Escuelas que venden el método |
| **Leyes y trámites en Perú** | `gob.pe` y El Peruano | La página de la entidad que lo aplica | Estudios de abogados con normas ya cambiadas |
| **Dinero en Perú** | SBS, BCRP, SUNAT, Indecopi | El contrato y el tarifario del producto | Comparadores que cobran por recomendar |
| **Compras** | El manual y la garantía del fabricante | Pruebas de laboratorio independientes; quejas repetidas de dueños con meses de uso | Reseñas de la semana del lanzamiento y enlaces con comisión |
| **Datos de un país** | Su instituto de estadística | Banco Mundial | Una cifra sin año ni método |

**Cerrados que suelen valer la pena:** Scopus, Web of Science, IEEE Xplore, ACM y las revistas de Elsevier, Springer, Wiley, Sage y Taylor & Francis. Una universidad casi siempre da acceso con su cuenta.

Si tu tema no está, arma la fila antes de buscar: quién hace la regla, quién lo mide sin ganar nada con el resultado, quién lo usa y cuenta qué falló, y quién lo vende.

## Buscar papers

1. Escribe la pregunta en una frase y saca dos o tres palabras en inglés por cada parte, con sus sinónimos.
2. Busca primero una revisión sistemática o un metaanálisis de los últimos años.
3. Desde el mejor, mira hacia atrás (a quién cita) y hacia adelante (quién lo cita). Suele encontrar lo que las palabras no.
4. Anota de cada uno: qué probaron, con cuánta gente, contra qué y qué no prueba.
5. Incluye el que contradice a la mayoría, si existe. Si todos dicen lo mismo, dilo.
6. Un preprint va marcado como preprint.

## Aprender un oficio

Para saber cómo trabaja alguien muy bueno en algo, y no la versión de portada:

1. **La norma o el manual del gremio**, el que usan para formar o para auditar.
2. **Un estudio que compare expertos con novatos.** Dice qué hacen distinto, no lo que creen que hacen.
3. **Alguien que lo cuenta con pruebas:** antes y después, cantidades, qué falló.
4. **Sus herramientas:** qué abren primero, qué revisan al final, qué lista usan.
5. **Dónde se enseña y quién lo cuenta:** las seis capas de `references/donde-se-estudia.md`.
6. **Los atajos.** Por cada uno: quién lo midió, en qué condición deja de servir, y qué cuesta si falla.

Entrega qué se toma de cada fuente y qué se descarta, con el motivo.
