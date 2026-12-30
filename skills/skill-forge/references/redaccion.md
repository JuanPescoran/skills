# Cómo escribir la skill

Escribe para un colega muy capaz que llega hoy: sabe programar y redactar, pero no conoce tu proyecto. Explicarle lo que ya sabe gasta su atención; no contarle lo que solo tú sabes lo hace fallar.

## La descripción

Es lo único que el agente lee antes de decidir si abre la skill. Di qué hace en una frase y cuándo usarla, con situaciones y no con sinónimos.

- Mal: «Ayuda con requerimientos.»
- Bien: «Convierte un pedido vago en un requerimiento con supuestos y preguntas. Úsala cuando llegue un mensaje o correo que no deja claro qué hay que hacer, aunque no pidan un requerimiento.»

No resumas ahí los pasos: hay evidencia de agentes que siguen el resumen y no leen el resto. Si no se activa cuando debe, amplía la situación que describe en vez de sumar frases sueltas. Evita «: » dentro del texto sin comillas, porque rompe el encabezado.

## Cuánta libertad dar

| Si equivocarse… | Escribe | Ejemplo |
|---|---|---|
| Se nota y se corrige fácil | El objetivo y lo que se valora | «Busca primero los riesgos que detienen el proyecto» |
| Cuesta rehacer | Un camino recomendado y cuándo desviarse | «Usa esta plantilla; cambia el orden si el lector es técnico» |
| No se puede deshacer | El comando exacto y una comprobación previa | «Corre `migrar.py --verificar` y no sigas si falla» |

Da el motivo junto a la regla. Con el motivo, el agente resuelve bien los casos que no previste. Las mayúsculas y los «NUNCA» repetidos hacen que los modelos actuales se pasen de estrictos; basta con decirlo una vez.

## Elige la forma según el fallo

La misma regla funciona o estorba según qué salió mal en la línea base. Mira el fallo y elige:

| Lo que hizo el agente | Forma que funciona | Forma que falla |
|---|---|---|
| Conoce la regla y se la salta cuando hay apuro | La prohibición, el motivo y las excusas que usó, respondidas una por una | «Procura…», «idealmente…» |
| Cumple, pero el resultado tiene mala forma | Una receta de cómo debe quedar, parte por parte | Una lista de lo que no debe hacer |
| Olvida un elemento obligatorio | Un campo fijo en la plantilla que tiene que llenar | Un recordatorio en un párrafo |
| Actúa igual en casos distintos | Una condición que se pueda observar: «si el mensaje trae fecha…» | Una regla general con excepciones |

Las excepciones sueltas («salvo que importe») reabren la discusión en cada corrida. Si hay una excepción real, escríbela como su propia condición.

## Reglas que deciden

Cuando la skill aprueba, rechaza o clasifica, cada regla tiene que alcanzar por sí sola para decir sí o no. Escríbela con tres datos: el valor exacto, qué la rompe y de dónde sale.

- Mal: «Los adjuntos tienen un tamaño máximo.» Quien ve un cambio de 10 a 50 MB no puede decidir, y responde «no se puede saber».
- Bien: «Un adjunto pesa hasta 10 MB. Rompe: subir ese número o quitar la comprobación. (Política de correo, punto 4)»

Una línea por regla. Dos reglas unidas en una frase se leen como una, y la segunda se pierde. Todas van en `SKILL.md`, con su valor: si el valor queda en una referencia, el agente la lee como detalle y no como motivo para rechazar. Lo que se recorta es la explicación, no la regla ni su número.

Para comprobarlo, tapa el resto de la skill y mira una sola línea junto a un caso que la rompe. Si no alcanza para rechazarlo, le falta algo.

## Qué poner

1. **Errores conocidos.** Suele ser lo más valioso. Hechos concretos que contradicen lo razonable: «la tabla guarda versiones; la vigente es la de número más alto, no la más reciente».
2. **El procedimiento**, solo donde el orden importa.
3. **Una plantilla o un ejemplo completo**, si el formato importa. El agente lo imitará de cerca, incluidos sus defectos.
4. **Cómo comprobar el resultado** antes de entregar.

Si usa herramientas de un conector, nómbralas completas, como `Servidor:herramienta`; con varios conectores, el agente puede no encontrar la correcta.

Fuera: datos que caducan sin una fecha en `forge/fuentes.json`, definiciones generales, consejos como «sé preciso», historia de cómo se llegó a una regla, y alternativas sin una recomendada.

## Cómo repartirlo

- `SKILL.md`: lo que hace falta en cada uso. Menos de 500 líneas; lo habitual es que sobre con 150. Pon arriba lo que no puede fallar: en conversaciones largas, Claude Code conserva solo los primeros 5000 tokens de cada skill.
- `references/`: lo que hace falta a veces, nunca una regla que decide. Di cuándo leer cada archivo: «si la respuesta no es 200, lee `errores.md`».
- `scripts/`: lo que debe salir igual siempre, o lo que viste que el agente reescribe en cada corrida.
- `assets/`: plantillas y archivos que se copian al resultado.

Un nivel de profundidad basta. Si una referencia manda a otra, el agente suele no llegar.

## Scripts que un agente pueda usar

- Sin preguntas interactivas: todo entra por argumentos.
- `--help` con un ejemplo, y mensajes de error que digan cómo arreglarlo: «falta `--mes`; usa AAAA-MM».
- Biblioteca estándar cuando se pueda. Si no, versión fija y declarada en `compatibility`.
- Repetirlos no debe romper nada. Lo que borra o envía pide una opción explícita.
- Prueba cada script con un caso bueno, uno vacío y uno roto antes de incluirlo.

## Un ejemplo terminado

`assets/ejemplo-terminado.md` muestra cómo queda una skill pequeña lista. Úsalo para calibrar el tamaño y el tono, no como plantilla: la tuya lleva los fallos que tú viste.

## Relectura final

Léela como si no supieras nada del proyecto. Por cada párrafo pregunta: ¿el agente se equivocaría sin esto? Si la respuesta es no, bórralo. Con las reglas que deciden haz lo contrario: vuelve a la fuente y confirma que no falta ninguna ni perdió su valor al resumirla.
