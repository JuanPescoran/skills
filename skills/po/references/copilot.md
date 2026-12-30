# Usar lo que responde Copilot

Copilot busca, tú juzgas. Esto salió de pruebas reales.

## En qué se equivoca

| Qué hizo | Qué haces |
|---|---|
| Dejó casi todo en «no se sabe» cuando se le pidió el estado de cada mensaje | Lee los registros en orden y decide tú qué quedó abierto |
| Nombró en el tema una cosa que nunca volvió a aparecer, y no lo avisó | Mira «nadie habló de…» en el revisor. Eso es un pendiente, no una omisión sin importancia |
| Se le pidió dos veces un mensaje que existía y no lo trajo | Si la persona recuerda un mensaje que no llegó, créele a ella y pídele la captura |
| Dio horas corridas cinco horas | Compara con Teams la hora que propone el revisor antes de citar una |
| Listó chats privados como fuente sin leer ninguno | Lo que se habló en privado cuenta como no visto |
| Llamó contradicción a dos mensajes que dicen cosas distintas de momentos distintos | Aplica las reglas de abajo antes de copiarla al pedido |
| Escribió a la misma persona con dos apellidos | Si los mensajes calzan, dilo como probable y no los cuentes como dos fuentes |

## Decidir con los registros

- **Cerrado** es que un registro posterior lo responde o muestra que se hizo. Si nadie contestó, está abierto, aunque hayan pasado días.
- **Es una contradicción** si los dos mensajes hablan del mismo punto y no pueden ser ciertos a la vez. Si el segundo cuenta un cambio, es historia: vale el último.
- **Lo más nuevo no gana solo por ser nuevo.** Gana si es la misma persona corrigiéndose, o quien decide ese punto. En lo demás van las dos versiones y quién puede decidir.
- **Busca las que Copilot no vio.** Ordena por tema y mira si cambió el criterio: qué dirección, qué ambiente, qué fecha, quién.
- **Una suposición deja la pregunta abierta.**

## El archivo

- `revisar_respuesta.py` une las partes en `todo.json` y tapa las claves que reconoce. Trabaja desde ahí, y si ves otra, tampoco la repitas.
- Si llega cifrado o con una etiqueta de protección, no busques cómo abrirlo: pide lo que la persona sí pueda compartir.
- Si Copilot no puede crear archivos, el prompt ya le pide el mismo contenido en un bloque de código. Guárdalo como texto y pásalo igual por el script.

## Elegir los datos del prompt

- **Un tema por prompt.** Dos asuntos juntos salen incompletos los dos.
- **La pista va con las palabras de la persona**, aunque tengan errores: así están escritas en el chat.
- **Lo que un modo encuentra alimenta al siguiente:** los nombres exactos de chats del mapa van en `--fuente`.
- **Una afirmación por línea en `auditar`**, con lo que se cree: quién, qué y cuándo. Lo que faltó va en `--hueco`, con el chat y las horas.

Preguntarle a un compañero es lo último. Si hace falta, deja escrita la pregunta con lo que ya se comprobó, y la manda la persona.

## Sin ejecución de código

El prompt se arma juntando textos de `assets/`, en este orden: el del modo, `estructura-registros.txt` si es `rastrear`, `extraer` o `terminar`, `reglas.txt` menos en `tono`, y `entrega.txt`. Se cambian todas las marcas entre llaves, y la de huecos se borra si no hay. Antes de pegar el mensaje de la persona, quítale las claves.

Lo que comprobaría un script se hace a mano y se dice: las palabras se cuentan, el software va como «sin comprobar» y la respuesta de Copilot se lee entera.
