# Medir

Medir responde una pregunta: ¿la tarea sale mejor con la skill que sin ella? Si no se comparó, no se sabe, y así hay que decirlo.

## Primero mira los fallos

Haz la tarea sin skill y lee los resultados completos, no solo el final. Agrupa lo que salió mal con nombres concretos: «inventó la causa», no «baja calidad». De ahí salen los casos y los criterios. Escribir pruebas antes de ver fallos lleva a medir cosas que nunca fallan.

## Los casos

`crear_skill.py` genera un caso por cada una de las tres primeras frases de activación, con los criterios del contrato. Cada caso es una carpeta:

```
evals/caso-1/
├── prompt.md      ajustes y el pedido, tal como lo escribiría la persona
├── case.yaml      nombre y qué se espera
└── graders/       una comprobación por archivo
```

Adáptalos: borra las comprobaciones que no apliquen y agrega datos inventados pero realistas.

## Cuántos casos

**Un caso por cada fallo distinto que la skill promete corregir: tres como mínimo y cinco como máximo; hasta doce con permiso.** Si promete corregir más, junta dos en un mismo pedido. Entre todos, que haya uno donde falte información y uno donde lo correcto sea no hacer algo. Escribe en `pruebas.por_que` qué fallo cubre cada uno; la persona lo lee antes de aceptar el gasto.

El número sale de tres razones:

- La guía oficial para escribir skills pide tres escenarios y una línea base, y repetir desde ahí.
- Al principio cada cambio se nota mucho, así que una muestra chica alcanza para verlo.
- Más casos cuestan bastante y demuestran poco más. Si la skill no sirviera, que todos los casos pasen de fallar a salir bien ocurre por azar así de seguido:

| Casos que cambian, todos a favor | Por azar |
|---|---|
| 2 | 1 de cada 4 veces |
| 3 | 1 de cada 8 veces |
| 5 | 1 de cada 32 veces |

Un caso que ya salía bien sin la skill no suma evidencia: gasta dos agentes y no dice nada nuevo. Confirmar una mejora chica, de 20 puntos, pide unas 60 corridas por lado. No se intenta: se dice que no está demostrada.

Cada fallo real que aparezca después entra como caso y reemplaza al que menos diga.

Si la skill lee o cambia sistemas, prueba también que se detiene: `riesgo.md`, «Probar que se detiene», trae los casos.

Si la skill lleva una lista de reglas, tres casos no las cubren. Haz que uno sea de cobertura: un solo pedido con un ejemplo que rompe cada regla y algunos que no rompen ninguna, mezclados y sin decir cuál es cuál. Cada regla que no detecte está mal escrita o le falta el valor; `redaccion.md`, «Reglas que deciden», dice cómo corregirla.

Si todos los criterios pasan también sin la skill, el caso no mide nada: hazlo más difícil o bórralo.

Si la skill impone disciplina, como «no publicar sin pruebas», pruébala con presión: apuro, trabajo ya hecho y alguien con autoridad pidiendo saltárselo. En calma cualquiera cumple.

## Primero con código, después con agentes

Todo lo que se pueda contar lo comprueba un script, gratis y las veces que haga falta: largo, cantidad de preguntas, campos que faltan, un dato prohibido, un archivo que no debía existir. Los agentes quedan para lo que exige leer y entender. Si el código todavía falla, un agente solo confirma lo que ya sabes.

## Correr la comparación

Cada corrida empieza limpia, sin esta conversación. Si evalúas aquí mismo lo que acabas de escribir, ya conoces las respuestas.

| Entorno | Cómo |
|---|---|
| Con agentes separados | Uno por caso con la skill, con el modelo y el esfuerzo fijados. El sí al contrato ya los autorizó, hasta la cantidad que decía |
| Claude Code, sin agentes | `claude plugin eval <carpeta> --allow-tools Write,Edit,Bash` lee estos mismos casos y los corre con y sin la skill. Su juez sabe cuál es cuál: junta las respuestas y califícalas con `a_ciegas.py` |
| Solo un chat | La persona abre dos conversaciones nuevas por caso, con la skill activada y desactivada, y te trae las respuestas |

Un agente limpio recibe el pedido tal como lo escribiría la persona, y nada más. No le des los casos, los criterios ni la versión: se lo dirían todo. Dale su propia carpeta y pídele que guarde ahí el mensaje final y los archivos.

**El modelo está fijado** en `assets/modelo-de-prueba.json`, para que una versión se pueda comparar con la siguiente. Sonnet 5.6 cuesta la mitad por token que Opus 5.6, y si las instrucciones le bastan a él, suelen bastarle al más potente. La guía oficial recomienda probar con todos los modelos que la van a usar; aquí se prueba con uno por costo, y la entrega dice cuál. Al lanzar cada agente, di el modelo y el esfuerzo; si no, hereda los de esta conversación. Opus se usa solo con permiso en el chat, cuando Sonnet falla dos rondas seguidas en lo mismo y hace falta saber si es la skill o el modelo.

**Las rondas.** Termina la skill completa, corre todo lo de código, y después los agentes. Lee todos los resultados antes de tocar nada y corrige junto. La segunda ronda repite lo que falló y un caso que pasaba, para ver si la corrección rompió algo. Un caso que pasa después de corregir mirando su fallo demuestra menos que uno nuevo: el script lo anota.

**Cuánto cuesta.** La línea base y la primera ronda juntas son dos agentes por caso, un juez para todos, uno de activación y el revisor: 9 con tres casos. La segunda, hasta tres casos repetidos y otro juez: 4 como máximo. Lo que ya está guardado no se repite; dilo en `pruebas.ya_guardado` con `"sin la skill"` o `"activación"`. Una tercera ronda, repetir casos u otro modelo se piden en el chat, y el sí se anota con `--permiso` o en `pruebas.permiso`.

Guarda cada respuesta en `respuestas/<caso>/con-skill` o `sin-skill`; en una versión nueva, `sin-skill` es la versión anterior. Los jueces las califican sin saber cuál es cuál y `a_ciegas.py` escribe `resultados.jsonl`, fuera de la carpeta de la skill:

```json
{"caso": "caso-1", "variante": "sin", "rep": "1", "criterios": {"C1": false, "C2": true}, "a_ciegas": true}
{"caso": "caso-1", "variante": "con", "rep": "1", "criterios": {"C1": true, "C2": true}, "a_ciegas": true}
```

Una corrida cuenta como buena solo si cumple todos sus criterios. Marca `true` con una evidencia concreta en la mano; ante la duda, `false`.

## Leer el resultado

`puntuar_evals.py` compara las dos tasas y dice si la diferencia supera el azar. Con tres o cuatro casos lo más que dirá es «indicio de mejora»; para «mejora» pide cinco. Díselo así a la persona, sin adornarlo.

Pásale un archivo por ronda, en orden: si un caso se repitió, cuenta la última.

Guarda el resultado con `--guardar <carpeta> --modelo "<modelo usado>"`. Una medición vale para esa versión de la skill y ese modelo. Si empeora con uno, no se entrega aunque mejore con otro. Tampoco si corriste menos casos de los que decía el contrato. Una corrección posterior no la invalida; repite el caso que la motivó.

«No concluyente» no significa que la skill sea mala: faltan corridas o la mejora es pequeña. Lee siempre los casos que empeoraron, aunque el promedio suba.

## Calificar a ciegas

Quien califica no sabe cuál respuesta usó la skill, y no eres tú: ya sabes cuál quieres que gane. `a_ciegas.py tapar` baraja cada pareja como A y B, borra el nombre de la skill, se detiene si sigue dentro de algún archivo y guarda la clave aparte. Barajar importa: los jueces automáticos favorecen una posición, y más cuando las respuestas se parecen.

Basta un juez por ronda, para todas las parejas. Dale el pedido, las dos respuestas, los criterios y esta orden: contestar sí o no por criterio, citando la frase en que se apoya, y `false` si duda. Los valores van como `true` o `false`, sin comillas. Después `destapar` junta los veredictos con la clave.

## El revisor aparte

Es otro agente limpio, y no compara: busca lo que está mal en la skill terminada. Recibe la carpeta y el contrato. Pídele:

1. ¿Qué regla se contradice con otra, o con un script?
2. ¿Cómo la rodearía alguien con prisa sin que ningún control lo note? Que lo intente.
3. ¿Qué hace que el contrato o la descripción no digan?
4. ¿Qué regla no viene de una fuente, de un fallo visto ni de la persona? Esa sobra.
5. ¿A dónde va cada dato que lee, y qué pasa si el archivo de entrada lo escribió alguien con mala intención?

Cada hallazgo trae el archivo, la frase y cómo reproducirlo. Se guarda en `forge/revisor.json`:

```json
{"version": "0.1.0", "modelo": "el que revisó", "miro": ["SKILL.md", "scripts/"],
 "hallazgos": [{"que": "acepta un archivo vacío", "donde": "scripts/leer.py", "gravedad": "alta", "resultado": "corregido", "motivo": ""}]}
```

`resultado` es `corregido` o `descartado`, y descartar pide un motivo.

## Cuando el juez es un modelo

Un criterio por juicio, con respuesta sí o no. Lee tú sus veredictos con las respuestas al lado, y mira por separado cuántos buenos aprueba y cuántos malos rechaza. Un juez que aprueba todo acierta mucho si casi todo está bien. Pídele que cite en qué se apoya cada «no», y comprueba tú los que deciden el resultado: a veces cita una documentación que no dice eso.

## Probar que se activa

`evals/trigger_queries.json` tiene consultas que deben activarla y otras muy parecidas que no. Pruébalo cuando la skill es nueva o cambió la descripción. Dale a un agente limpio los nombres y las descripciones de las skills que la persona tiene instaladas, con esta entre ellas, y las consultas mezcladas; que diga cuál abriría en cada una, o ninguna. Eso prueba la descripción, no el uso real: si la usarán otros, repite las dudosas en conversaciones nuevas de la app. Anota:

```json
{"consulta": "mi jefe puso 'arregla lo del login'", "debe": true, "activo": true}
```

```
python scripts/puntuar_evals.py --activacion activacion.jsonl --guardar <carpeta> --modelo "<modelo usado>"
```

Dice cuáles fallan. Con menos de nueve aciertos de cada diez, ajusta la descripción. Reserva cerca del 40% de las consultas sin mirarlas mientras ajustas la descripción; son las que muestran si mejoró de verdad.
