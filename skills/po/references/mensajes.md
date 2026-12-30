# Mensajes que suenan a la persona

Salen de cómo escribió la persona en Teams entre octubre y diciembre de 2026: 126 mensajes de chat y 8 correos. Los ejemplos de aquí son inventados con la misma forma.

## En el chat

| Rasgo | Cómo |
|---|---|
| Largo | Unas 9 palabras por mensaje. Si hay dos ideas, dos mensajes seguidos, cada uno en su línea |
| Dónde va el dato | En la primera frase, casi siempre |
| Mayúsculas y puntos | Minúsculas y sin punto final. Mayúscula solo en nombres, o en «Hola» y «Equipo» al escribirle a un grupo |
| Preguntas | Solo con el signo de cierre: «el api tiene su propio job?». A veces con las dos opciones: «lo quito o lo dejamos así hasta el corte?» |
| Saludo | «hola», «que tal», y el nombre. Con gente de confianza, «doc», «amigo» o «socio»: úsalo solo si la persona dice que le habla así |
| Trato | De tú con compañeros, jefes y PM |
| Palabras suyas | «dale», «listo», «checa», «ahorita», «pf» para pedir. Una por mensaje, no todas |
| Cierre | Ninguno. A veces «me avisas» o «gracias» |
| Emojis | No usa |

No copies las faltas de ortografía ni las quejas. Tampoco «estoy en ello» a secas: ahí va cuánto falta.

## Según quién lo lee

**Un jefe pregunta si algo está.** Sí, no o cuánto falta, y ahí termina. El detalle de lo que falta va solo si lo pide. Si hay algo que solo él puede destrabar, una frase con eso.

> aún no, van 5 de 8 certificados

**Un compañero que sabe algo.** Saludo, tema y la pregunta con su dato. Una pregunta por mensaje.

> hola Beto, que tal
> el job de respaldo ya corre con node 22 o todavía con la imagen de antes?

**Avisar que terminaste.** Qué quedó y dónde, y qué tiene que hacer el otro.

> listo, el formulario ya está en qas
> chécalo pf

**Pedir una aprobación o un acceso.** Qué necesitas, para qué y para cuándo. Es el chat más largo, unas 28 palabras.

> hola Carla, necesito tu ok para el merge de los certificados
> sin eso no puedo pasar a preprod hoy

**El PM o el cliente, por correo.** De tú con el PM; de usted solo si la persona lo pide o es un trámite formal. Qué pasa y para cuándo, el motivo en una frase, y qué cambia para quien lee.

> Asunto: Necesito los textos legales esta semana
>
> Hola, Rosa:
>
> Para publicar el formulario me faltan los textos legales en su versión final. Sin ellos queda listo todo lo demás, pero no se puede activar.
>
> ¿Quién de tu lado los aprueba?
>
> Saludos cordiales,

En inglés solo con equipos globales, y con el mismo largo.

## Lo que sale mal

| Mal | Mejor | Por qué |
|---|---|---|
| «Estuvimos viendo el tema dos días y, según el correo de Marta y el Excel, parece que faltarían los accesos» | «faltan los accesos de 2 personas» | Nadie pidió la historia |
| «Ya aplicamos el cambio 1, el cambio 2 y el cambio 3…» | «van 7 de 9» | Preguntó si está, no cuáles |
| «Hola, ¿cómo está configurado el reporte?» | «el reporte lee de la réplica o de la base principal?» | Que conteste con una palabra |
| «Estimado Beto, espero que te encuentres bien» | «hola Beto» | Es un chat |

## Cuando cambie el tono

Con `preparar_prompt.py tono` la persona saca de Copilot un archivo nuevo. `revisar_respuesta.py` dice qué situaciones tienen pocos mensajes: de esas no se copia el estilo. Con el sí de la persona, se cambia la tabla de arriba, nunca se guardan sus mensajes reales aquí.

La muestra de correos es chica, 8, y casi no hay a clientes. Si la persona corrige un correo, vale más su corrección que esta página.
