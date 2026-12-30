# De dónde sale cada regla

Léelo cuando la persona pregunte por qué se estudia así, o antes de cambiar una regla. Comprobado el 29-12-2026.

## Lo que se midió

| Regla | Quién lo midió | Qué encontró | Hasta dónde llega |
|---|---|---|---|
| Decidir y explicar, en la forma en que se lo pedirán | [Pan y Rickard, 2018](https://sc-pan.github.io/pdf/PR_2018.pdf), 122 experimentos | 0,40 desviaciones más que repasar en preguntas nuevas | Casi desaparece si la respuesta practicada no se parece a la pedida |
| Nada de la solución antes del intento, y medir sin IA | [Bastani y otros, 2025](https://ideas.repec.org/a/nas/journl/v122y2025pe2422633122.html), casi mil alumnos | Con IA libre, 48 % mejor en práctica y 17 % menos en el examen sin ella. Con límites, igual que sin IA | Escolares y matemáticas. Otro ensayo, con 334 universitarios (IZA, documento 18338), vio mejor resultado con acceso libre |
| Clave escrita antes, como parte de un tutor con guía | [Kestin y otros, 2025](https://pmc.ncbi.nlm.nih.gov/articles/PMC12179260/), 194 alumnos | 0,63 desviaciones más que una clase activa | Miden el tutor entero, no solo la clave. Es suyo, y no miraron tareas de síntesis |
| Fecha de repaso según el plazo | [Cepeda y otros, 2008](https://pubmed.ncbi.nlm.nih.gov/19076480/), 1 350 personas | La mejor pausa fue de 20 a 40 % del plazo a una semana y de 5 a 10 % a un año | Datos sueltos, no decisiones |
| Mezclar solo lo que se confunde | [Samani y Pan, 2021](https://pmc.ncbi.nlm.nih.gov/articles/PMC8589969), unos 290 alumnos | 0,40 y 0,91 desviaciones más en pruebas sorpresa | En los parciales no hubo diferencia |
| La nota no la pone una impresión | [Ensayo de 2026](https://arxiv.org/abs/2610.09460), 3 041 respuestas de informática | Los modelos se parecen a los docentes en el promedio, y señalan muchos menos errores de concepto | Son menos fiables justo en arquitectura |
| Un solo caso no alcanza | [Revisión de 2002](https://pmc.ncbi.nlm.nih.gov/articles/PMC1122692), exámenes de medicina | El resultado en un problema predice mal el del siguiente | No dice cuántos hacen falta: tres es una propuesta |
| La hora la pone el script | [Ensayo de 2026](https://arxiv.org/abs/2510.23853) | Los modelos no perciben cuánto tiempo pasó entre mensajes | |

## Lo que se vio en las pruebas de esta skill

- **La explicación y el caso siguiente van en mensajes separados.** Juntos, la explicación contestaba la complicación en cuatro de cinco conversaciones revisadas.
- **Primero la alternativa, después el hecho que la cierra.** Cuando se buscaba el dato en un caso ya escrito, cerca de una de cada siete citaba uno que no la descartaba. Escribiendo antes qué necesita la opción para servir, falló una de 32.
- **Se mejoran las más débiles, no se releen todas.** Al releerlas contestaba que todas estaban bien.
- **Lo que ya leyó no vuelve como caso nuevo.** Si dejó un caso y lo retoma, cuenta con pista.
- **No se dice de qué trata un repaso.** Nombrar el tema ya orientaba la respuesta.
- **Qué decirle a alguien se conversa, no se califica.** Con una guía profesional a mano, el tutor puso resultado a una mala noticia y dio una sola respuesta modelo.
- **La clave dice cómo se comprobó.** Una clave con enlace resultó falsa cuando el tutor la corrió, después de haberla enseñado.

## Lo que se vio y no se midió

- Preguntas que se contestan tapando las opciones, con opciones parejas: [guía de quienes hacen los exámenes de medicina de Estados Unidos](https://ucns.org/common/Uploaded%20files/Help/NBME%20Item%20Writing%20Guide.pdf).
- Revisar también las acertadas y explicar por qué falla cada una: [un ingeniero con 14 certificaciones](https://builder.aws.com/content/3KtFZQGkbbZ8HIwzQXPvnKGbP20/how-i-prepared-for-every-aws-certification-the-method-behind-my-practice-exams), que vende simulacros.
- Caso corto, decisión escrita y discusión: [juegos de decisión de los marines](https://www.usmcu.edu/Outreach/Marine-Corps-University-Press/International-Perspectives-on-Military-Education/IPME-2025-Using-Tactical-Decision-Games/). Sus autores dicen que hay poca evidencia de que se traslade.
- Empezar por el escenario es como la persona aprende mejor. Con alumnos que ya sabían del tema, [un estudio](https://par.nsf.gov/servlets/purl/10639331) vio mejor resultado explicando primero: si se traba, no lo alargues.

## Lo que se descartó

- **Un simulacro parecido al examen sube la nota.** Con [1 090 alumnos](https://par.nsf.gov/servlets/purl/10488172) no hubo diferencia. Se hace para practicar la lectura y el tiempo.
- **Decir qué tan seguro estás mejora la nota.** Con [341 alumnos](https://pmc.ncbi.nlm.nih.gov/articles/PMC8442020/), los de peores notas siguieron igual de confiados. Aquí solo separa lo que sabía de lo que salió a la suerte.
- **Releer y subrayar.** Entre las de menor utilidad de [diez técnicas revisadas](https://doi.org/10.1177/1529100612453266).

## Números propuestos, sin estudio detrás

Se cambian si en el uso no sirven.

| Número | Dónde |
|---|---|
| Tres repasos por sesión, uno si hay menos de 30 minutos | `MAX_HOY` y `hoy` |
| Tres cierres por punto | `CIERRES` |
| Dos casos de aprender seguidos antes de un cierre | `SEGUIDOS` |
| Cinco minutos antes de una pista; un tercio del tiempo para el simulacro; cierre con forma de examen desde la segunda sesión | `SKILL.md` |
| Seis preguntas de cada lado para comparar el reloj | `PAR_RELOJ` |
| Cuatro preguntas por tanda y por sesión con repasos; se mejora una alternativa de cada cuatro | `TANDA` y `POR_DEBIL` |
| Cien palabras del tutor junto al primer caso del día y ninguna después, cuarenta junto a un simulacro y ochenta mientras un caso espera respuesta. En seis rondas de prueba la pista iba en ese texto | `TOPE_CASO`, `TOPE_SIMULACRO` y `TOPE_ABIERTO` |
| De dos a cinco palabras que delatan cada punto; se comparan por sus seis primeras letras | `delata` y `RAIZ` |
| Fracción del plazo: 0,3 hasta 10 días, 0,2 hasta 60, 0,1 hasta 180 y 0,07 después; 21 días sin fecha | `cuando_vuelve`. Cepeda midió una semana y un año; lo de en medio se interpola |
| Dos casos son el mismo si se parecen más de 0,8; la correcta no puede ser 25 % más larga; como máximo 60 % en una misma letra; seis palabras seguidas delatan la clave; una cuarta parte de margen si la guía no da el largo | `sesion.py` |
