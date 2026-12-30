# Cómo lo hacen los mejores

Va siempre, después de la entrevista y antes del contrato. La persona cuenta qué le falla; quien vive de ese trabajo sabe por qué falla y qué se hace para que no pase. Sin esto, los números y las reglas del contrato los inventas tú.

No es buscar una skill parecida ni copiar un método. Se aprende de quien hace el trabajo, y la skill se escribe desde cero.

## 1. Escribe la pregunta

Una frase, sin datos de la persona: **cómo hace esta tarea alguien muy bueno, y qué error evita**. «¿Cómo prepara una defensa alguien que las gana, y qué revisa la noche anterior?» trae más que «buenas prácticas para exponer».

Nombra el oficio antes de buscar. Casi toda tarea tiene uno aunque la persona no lo diga: revisar un informe de incidente es de quienes llevan confiabilidad y de quienes investigan accidentes aéreos; preparar preguntas difíciles, de quienes entrenan testigos o voceros. El oficio vecino suele tener lo que el propio no publica.

## 2. Investiga con `investigar`

Pásale la pregunta y pídele el tamaño **a fondo**: recorre seis capas y deja su bitácora. Si no está instalada, dilo y recórrelas tú, con `assets/bitacora.ejemplo.md` de modelo.

| Capa | Qué traes |
|---|---|
| `define` | Quién fija cómo se hace: la norma, el gremio, quien creó el método |
| `ensena` | Su curso o preparación |
| `examina` | El temario o la guía de examen: qué tiene que dominar quien lo hace |
| `hace` | Su trabajo real: manual, lista de control, ejemplos, herramientas que abre |
| `cuenta` | Entrevistas o charlas: qué decidió y qué dejó de hacer |
| `mide` | Quien midió si funciona sin venderlo |

Lo mejor no suele salir en la primera búsqueda. Cuando encuentres a alguien bueno, mira a quién cita, qué herramienta nombra y dónde discute su gremio.

La entrevista no necesita abrir archivos sensibles: investiga antes de leerlos, o en otra conversación. Los nombres de clientes, compañeros y proyectos no van en una búsqueda, ni el de la empresa o la universidad de la persona: si hace falta su rúbrica o su plantilla, se la pides.

**Si la tarea es solo de la persona,** como su formato de minutas o su tono, haz una búsqueda normal, de hasta 15 páginas, sin las seis capas. Si nadie decide eso mejor que ella, `hay` es `false`, y en `por_que_no` va dónde lo buscaste. No inventes expertos para llenar, y no le agregues reglas que no pidió: si algo de afuera le sirve, ofrécelo como pregunta, no en `practicas`.

**En una versión nueva** se investiga lo que se agrega: `oficio.version` es la del contrato, y las prácticas viejas que siguen sirviendo se quedan.

## 3. Juzga cada práctica

| `comprobado` | Cuándo | Qué se puede hacer |
|---|---|---|
| `medido` | Alguien lo midió y publicó cómo | Tomarla con su número: en `medicion` va cuánto cambió y con quiénes |
| `visto` | Está en su manual, su repositorio o un caso con resultado | Tomarla, y probarla en tus casos |
| `coinciden` | Lo cuentan dos que no trabajan juntos | Tomarla como costumbre, no como verdad. El segundo va en `tambien`, con `de_quien` y `url` |
| `solo se repite` | Todos lo dicen y nadie muestra de dónde sale | Se descarta, o se busca su origen |

**Busca los atajos a propósito**: el truco viral, la regla con número redondo, la plantilla mágica. Son lo primero que un modelo repite. Por cada uno: quién lo midió, en qué condición deja de servir y qué cuesta si falla. Si buscaste y no hay ninguno, dilo en `sin_atajos`.

Cada práctica queda en una de tres:

- **se toma**: sirve tal cual para esta persona;
- **se adapta**: sirve cambiándola a su caso. El motivo dice qué cambió;
- **se descarta**: no aguantó, o choca con lo que contó. Lo que ella vivió pesa más que un consejo general.

Van tres o más tomadas o adaptadas, de dos sitios distintos, y al menos una descartada, o `sin_atajos`. Son un piso que elegimos para que no se haga de memoria, no una medida. En GitHub, YouTube o una revista, cada autor cuenta como un sitio.

## 4. Llévalo al contrato

En `oficio`, como `assets/contrato.ejemplo.json`: `version`, `pregunta`, `hay`, `capas` y `practicas`, cada una con `que`, `de_quien`, `url`, `comprobado`, `queda` y `motivo`. Si salió de un libro, en lugar de `url` va `referencia`, con autor, título y página. Un número en un criterio («30 palabras por diapositiva», «margen de 10 %») lleva `numero_de`: qué práctica, la persona, o «propuesta mía».

Llena también:

- **`trabaja_con`**, lo que la skill dicta cada vez que se usa. `usa`: herramientas, conectores y otras skills. `toma`: lo que recibe y de dónde saca datos. `ejecuta`: scripts y comandos. `explora`: sitios, carpetas o repositorios donde mira. Si uno no va, «nada:» y por qué.
- **`sirve_para`**, dos situaciones distintas o más. Si solo sirve en un proyecto o con un cliente, no es una skill: son notas de ese proyecto. Busca lo que se repite en otros y haz la skill de eso.

La persona lee qué se tomó, de quién, qué se descartó y por qué, y recién ahí aprueba. Al construir, cada práctica se vuelve un paso o una regla con su valor exacto. `crear_skill.py` las deja en `forge/fuentes.json` con `sostiene` pendiente: ahí dices en qué paso o regla quedó cada una. Si una no llegó a ninguna, sobra.

La bitácora queda en `forge/oficio.md` y viaja dentro del `.skill`: quien la instale verá qué se buscó. Por eso no lleva nombres ni datos de la persona.

## Errores conocidos

- **Traer teoría en lugar de práctica.** «Conoce a tu audiencia» no dice qué hacer el martes. Busca qué abre primero, qué revisa al final y qué lista usa.
- **Tomar a quien enseña por quien hace.** Mira si muestra su trabajo o solo vende el curso.
- **Juntar veinte prácticas.** La skill se llena de reglas que compiten. Quédate con las que atacan lo que la persona contó que falla.
- **Confirmar lo que ya ibas a escribir.** Si todo lo encontrado te da la razón, falta buscar en contra.
