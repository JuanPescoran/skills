# De un requerimiento a un contrato

Un requerimiento casi siempre llega como solución («quiero una skill para…»). El trabajo aquí es encontrar el problema, ponerle un borde y acordar cómo se sabrá que quedó resuelto.

## 1. Saca lo que ya está dicho

Antes de preguntar, recorre la conversación y los archivos permitidos. Busca los pasos que la persona ya hizo, las correcciones que te dio, el formato de lo que recibió y de lo que entregó. Una corrección («no, así no, porque…») vale más que cualquier respuesta de entrevista: es conocimiento que el modelo no tenía.

Devuelve en dos o tres líneas lo que entendiste. Es más fácil corregir una frase equivocada que llenar un formulario.

## Cuando ya te dieron una base

Una carpeta, un borrador o unas skills viejas ahorran preguntas sobre el diseño, no sobre la necesidad. Léelas y devuelve tres cosas: qué entendiste, qué se contradice y qué no dicen. Después pregunta por lo que ningún archivo contesta:

- ¿Qué parte usas de verdad y cuál quedó en el papel?
- ¿Qué te falló la última vez que la usaste, o que intentaste hacerlo sin ella?
- ¿Lo escribiste tú, otra persona o una IA? Lo que nadie recuerda por qué está ahí se pregunta antes de conservarlo.

Lo que sale de un archivo sirve de `conocimiento_propio`, con el archivo como origen. No llena `entrevista`.

## 2. Pregunta lo que cambia el diseño

Elige de la tabla solo lo que siga sin respuesta y cambie lo que vas a construir. Hasta cuatro por ronda, de arriba hacia abajo, y dos rondas como máximo. Con la segunda ronda manda ya el resumen del contrato: una regla concreta y equivocada se corrige al leerla, y saca más datos que otra lista de preguntas. Lo que siga sin respuesta, supónlo y anótalo. Usa las palabras de la persona y escribe cada pregunta así, para que baste con decir sí:

```
1. ¿Dónde la vas a usar? Si no me dices, la preparo para la app de Claude.
```

Una sola pregunta por número: dos juntas cuentan como dos. Todas llevan su «Si no me dices», también la del saber propio: «Si no me dices, empiezo sin eso y saldrá más genérica».

| Qué averiguar | Cómo preguntarlo | Por qué importa | Si no responde | Campo |
|---|---|---|---|---|
| Problema real | «Cuéntame la última vez que te hizo falta: ¿qué te llegó, qué hiciste y qué entregaste?» | Un caso real muestra pasos que nadie menciona en abstracto | Pide un ejemplo, aunque sea inventado por la persona | `objetivo`, `entradas`, `salida` |
| Qué falla hoy | «¿Qué sale mal cuando se lo pides a la IA sin ayuda?» | Es el contenido de la skill | Mídelo tú en la línea base | `motivo_decision` |
| Si vale la pena | «¿Cada cuánto pasa y cuánto te toma hoy?» | Algo que ocurre dos veces al año no paga su mantenimiento | Estima con el caso que contó | `valor` |
| Prueba del minuto | «¿Qué miras primero para saber si quedó bien?» | Da los criterios de verdad | Propón dos y que elija | `criterios` |
| Borde | «¿Qué pedido parecido no debería resolver?» | Evita que se active de más y que crezca sin fin | Propón tres y que corrija | `fuera`, `activacion.no_debe` |
| Saber propio | «¿Qué haría mal alguien nuevo en tu puesto?» | Es lo que ninguna skill de internet trae | Búscalo en sus correcciones | `conocimiento_propio` |
| Datos | «¿Qué archivos usa y quién puede verlos?» | Decide permisos, ejemplos y dónde puede correr | Trátalos como confidenciales | `datos` |
| Acciones | «¿Tiene que enviar, publicar o borrar algo, o solo preparar el borrador?» | Lo que sale no se puede retirar | Solo borrador | `permisos.acciones_externas` |
| Uso | «¿Qué haces con el resultado, y dónde lo lees o lo usas?» | Cambia el largo, el formato y qué vale la pena señalar. Va siempre | Lo lee en el chat y decide con eso | `salida`, `criterios` |
| Entorno | «¿Dónde la vas a usar?» | Hay entornos sin terminal ni archivos | El entorno actual | `entornos` |
| Destino | «¿Va a un repositorio o equipo con sus propias reglas para skills?» | El lugar ya decidió carpeta, formato y registros | Es de uso propio | `destino` |
| Usuarios | «¿Es para ti o la usará tu equipo?» | Sube el nivel de revisión | Solo la persona | `usuarios`, `compartida` |
| Cambio | «¿Qué de esto cambia con el tiempo, y quién se entera?» | Sin responsable, envejece sin que nadie lo note | La persona, en tres meses | `mantenimiento`, `depende_de` |

El **saber propio** va a `conocimiento_propio`, cada dato con su origen: una frase de la persona, un caso que mostró o un fallo de la línea base. Es lo que distingue esta skill de cualquiera que haya en internet. Si la persona pide «una como la de tal repositorio», pregunta qué le gustó de ella y qué le falta para su trabajo, y construye con esa respuesta, no con ese archivo.

Lo que la persona cuenta orienta el diagnóstico, no lo reemplaza. Si dice «siempre abuso de palabras abstractas», la skill empieza por ahí y sigue buscando lo que más pesa en cada caso. Escríbelo así en la skill, y prueba con un caso cuyo problema sea otro. Un supuesto que nadie confirmó tampoco se vuelve regla: pregúntalo, o deja que la skill lo compruebe al usarse.

En `entrevista` van cinco temas como mínimo: `problema`, `fallos`, `uso`, `borde` y `saber_propio`. Cada uno dice de dónde salió:

| `origen` | Cuándo |
|---|---|
| `respuesta` | Contestó una pregunta tuya, o aceptó tu «si no me dices» al verlo escrito. Hacen falta dos o más |
| `conversacion` | Lo dijo antes, con sus palabras |
| `supuesto` | No contestó, o solo dio una regla: «no debe inventar fechas» no dice que haya fallado. Dos como máximo, y salen marcados en el resumen que aprueba |

Cuando agregues algo a una skill que ya existe, suma las respuestas nuevas con `"version": "0.2.0"`. Hace falta al menos una sobre lo que se agrega: las de la primera vez no la contestan.

No preguntes lo que puedes comprobar, lo que tiene una respuesta obvia, ni detalles de formato. Decide, anótalo en `supuestos` y sigue.

## 3. Ponle borde al alcance

Una skill es **un resultado que alguien pediría con una sola frase**. Señales de que el borde está mal:

- **Demasiado grande.** El objetivo une dos resultados con «y». Las frases de activación no se parecen entre sí. Cada parte necesita datos o permisos distintos. Sepáralo.
- **Demasiado chico.** Solo sirve si antes corre otra skill, o cabe en una línea de configuración. Júntalo o cámbialo por otra cosa.
- **Borroso.** No puedes escribir tres pedidos parecidos que queden fuera. Falta una pregunta.

Cuando pidan «que haga todo», escribe la lista completa, marca la parte que más se repite y propón empezar por esa. Lo demás va a `fuera` con la nota «más adelante». Así queda a la vista y no se pierde.

## 4. Escribe criterios que se puedan responder con sí o no

Cada criterio necesita quién lo comprueba y qué mira.

| Lo que dicen | Pregunta que lo aterriza | Criterio |
|---|---|---|
| «Que quede claro» | ¿Qué no entendías en el último? | Cada sigla aparece explicada la primera vez |
| «Que no invente» | ¿Qué inventó antes? | Toda cifra lleva su archivo de origen |
| «Que sea rápido» | ¿Qué es lento hoy? | No hace preguntas si el mensaje trae los tres datos |

Usa `script` cuando se pueda contar o comparar, `persona` cuando sea gusto o decisión, y `juez` solo para lo que exige leer y entender.

## 5. Busca contradicciones antes de aprobar

- Dos criterios que no pueden cumplirse a la vez, como «incluye todo» y «una página».
- Un permiso que el objetivo no necesita.
- Un entorno que no puede hacer lo que pide el objetivo.
- Datos sensibles, contenido de terceros y salida a internet en la misma skill. El script lo rechaza: quita una de las tres o divide.

Si aparece una, muéstrala con las dos opciones. No la resuelvas en silencio.

## Ejemplo completo

**Llega:** «quiero algo que me ayude cuando mi jefe me manda cosas tipo "arregla lo del login" y no sé qué quiere».

**Lo que ya dice:** hay un mensaje vago, llega de una persona, y el dolor es no saber qué hacer.

**Lo que entendiste, dicho en voz alta:** «Quieres pegar el mensaje y recibir un requerimiento que puedas empezar a trabajar, con lo que falta preguntar. No quieres que escriba el código ni que le responda a tu jefe. ¿Voy bien?»

**Primera ronda:**
1. Cuéntame la última vez que te hizo falta: ¿qué te llegó y qué hiciste? Si no me dices, uso el ejemplo del login.
2. ¿Qué sale mal cuando se lo pides a la IA sin ayuda? Si no me dices, lo mido yo con dos mensajes inventados.
3. ¿Qué haces con el resultado? Si no me dices, supongo que lo lees y le mandas las preguntas a tu jefe.
4. ¿Qué haría mal alguien nuevo en tu puesto? Si no me dices, empiezo sin eso y saldrá más genérica.

**Segunda, junto con el resumen del contrato:**
1. ¿Qué pedido parecido no debería resolver? Si no me dices, dejo fuera escribir el código y responderle a tu jefe.

**Resultado:** el contrato de `assets/contrato.ejemplo.json`.
