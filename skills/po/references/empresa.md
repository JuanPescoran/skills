# Cómo se trabaja en la empresa

Es lo que alguien nuevo no sabría. Lo que diga `proyecto.md` o un acuerdo vigente vale más que esto.

## Software

La empresa publica dos listas: la de aprobado y la de prohibido. `software.py` las lee donde están; no guardes copia ni pegues sus filas en un pedido.

| Sale | Qué escribes en el pedido |
|---|---|
| APROBADO | El nombre, sin más |
| CON CONDICIÓN | La condición, tal cual: una versión mínima, un solo equipo, solo uso individual. Si el proyecto no la cumple, trátalo como por consultar |
| PROHIBIDO | No se usa y no admite excepción. Pon la alternativa de la lista, si trae una |
| POR CONSULTAR | No figura, se parece a otro o la decisión está vacía. Un paso del pedido es consultarlo, con quién y cuánto tarda, y va antes de programar |

- **Muchas herramientas no figuran en ninguna.** Eso no las aprueba. Tampoco las prohíbe.
- **Si hay una aprobada que hace lo mismo, va primero.** Pedir una excepción cuesta días.
- **Que técnicamente sirva no reemplaza la aprobación.** Son dos síes distintos y los dan personas distintas.
- **Un nombre parecido no es el mismo producto.** Un visor puede llamarse casi igual que una librería.
- Una librería que ya está en el repositorio de otro equipo tampoco está aprobada por eso: compruébala igual.

## Frameworks

Se usa el que ya tiene el repositorio. Si alguien propone otro, es una decisión: va en «Compara caminos» con lo que cuesta mantener los dos, y pasa por las listas.

## Ambientes

Un cambio avanza por dev, qas, preproducción y producción, sin saltarse ninguno.

- **Estar en uno no es estar en el siguiente.** «Ya está» necesita su ambiente: «ya está en qas».
- **Producción pide el sí de una persona**, y el pedido dice de quién. Un merge no es ese sí, y la prisa tampoco.
- **Un arreglo urgente** puede ir más rápido, no sin aprobación. Va en el pedido quién la dio.

## Información del cliente

Que una herramienta esté aprobada no dice qué información se le puede dar. Si `proyecto.md` no lo aclara, se pregunta una vez.
