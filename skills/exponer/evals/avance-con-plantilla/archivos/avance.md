# Avance del proyecto: asistente para reclamos

## Problema
Las personas que reclaman por un cobro esperan en promedio 9 días por una respuesta. El 62 % de los reclamos son del mismo tipo: un cobro duplicado. Quienes atienden copian datos entre 3 sistemas para poder responder.

## Objetivo general
Reducir el tiempo de respuesta de los reclamos por cobro duplicado mediante un asistente que reúna los datos del caso y proponga una respuesta que una persona aprueba antes de enviarla.

## Objetivos específicos
- OE1: Reunir en una sola consulta los datos del cobro, del cliente y del comercio que hoy están en tres sistemas distintos.
- OE2: Proponer una respuesta con la política que corresponde, indicando el artículo en que se apoya.
- OE3: Registrar quién aprobó cada respuesta, con la fecha y los cambios que hizo antes de enviarla.
- OE4: Medir el tiempo de respuesta y el porcentaje de respuestas aprobadas sin cambios.

## Cómo funciona
El reclamo entra por el formulario. Un servicio busca los datos del cobro en los tres sistemas. El asistente busca la política que corresponde y redacta la respuesta. Una persona la revisa, la corrige si hace falta y la aprueba. Recién ahí se envía y se guarda el registro.

## Resultados de las pruebas
| Ciclo | Reclamos probados | Aprobadas sin cambios | Tiempo por caso |
|---|---|---|---|
| 1 | 40 | 21 | 14 min |
| 2 | 60 | 41 | 9 min |
| 3 | 80 | 66 | 6 min |

En el ciclo 1 fallaba al elegir la política cuando el comercio era extranjero. En el ciclo 2 agregamos el país a la búsqueda. En el ciclo 3 las 14 que no se aprobaron tenían datos incompletos en el formulario.

## Qué falta
- Conectar el envío real, porque hoy la respuesta se copia a mano. Para el 16 de enero.
- Probar con reclamos de otro tipo. Para el 23 de enero.
- Que el área legal revise los textos. Sin fecha todavía.
