# Escribir en acuerdos.yaml

`assets/acuerdos.yaml` es el modelo: un dato por línea, el texto entre comillas y el proyecto al inicio.

| Dato | Qué lleva |
|---|---|
| `id` | El siguiente que dice `acuerdos.py revisar` |
| `clave` | Qué se decidió, con el mismo nombre siempre: `sesiones.duracion` |
| `alcance`, `ambiente` | A qué pieza y a qué ambiente aplica. Dos valores distintos pueden estar vigentes si cambia uno de los dos |
| `valor` | El valor exacto, no su explicación |
| `fuente` | Medio, chat o asunto, persona, y fecha con hora |
| `cita` | Las palabras del mensaje, para poder buscarlo |
| `responsable` | Quien puede cambiarlo, que no siempre es quien lo escribió |
| `estado` | `vigente` o `reemplazado` |
| `reemplaza`, `reemplazado_por` | El id del otro |
| `condicion` | Solo si vale hasta que pase algo: «mientras haya una sola réplica» |
| `verificacion` | Con qué se comprueba hoy: un comando de lectura, un archivo, una pantalla |

## Antes de registrar

1. ¿Está el mensaje, con persona, fecha y cita? Si no, `auditar`.
2. ¿Hay otro posterior que lo cambie? La auditoría lo busca primero.
3. ¿Quien lo dijo puede decidirlo? Si no, es una propuesta.
4. ¿Ya hay uno vigente con la misma clave, pieza y ambiente? Entonces es un reemplazo.
5. ¿Se puede comprobar? Si nadie sabe cómo, todavía no está claro qué se acordó.

## Lo que ya pasó

Alguien afirmó que un responsable había pedido una estrategia de despliegue en una fecha. El mensaje no existía, y días después esa misma persona pedía la contraria, con una condición. Lo correcto fue no registrar nada y mostrar los dos hallazgos.

## Un acuerdo con condición

Cuando la condición se cumple, el acuerdo deja de valer aunque diga vigente. Al leer el archivo, revisa primero los que tienen `condicion` y pregunta si ya cambió.

## No va aquí

Claves, tokens ni datos personales. Tampoco tareas, ideas ni preferencias que nadie aprobó.
