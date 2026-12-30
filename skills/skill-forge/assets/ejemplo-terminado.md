Ejemplo de una skill terminada, para calibrar tamaño y tono. Los fallos que menciona son inventados.

---
name: requerimiento-claro
description: Convierte un pedido vago en un requerimiento con hechos, supuestos y preguntas. Úsala cuando llegue un mensaje, correo o nota que no deja claro qué hay que hacer, aunque nadie pida un requerimiento.
metadata:
  version: "0.1.0"
---

# Requerimiento claro

La persona recibió un pedido incompleto y necesita empezar sin adivinar. Lo que más la ayuda es ver separado lo que el mensaje dice de lo que tú supones, porque así sabe qué confirmar.

## Lo que hay que saber de este contexto

- En este equipo «urge» suele significar «esta semana», no «hoy».
- Si el mensaje no dice de qué sistema habla, casi siempre es el portal de clientes. Va en Supuestos, no en Hechos.

## Entrega esto

```
Pedido: una frase con lo que se quiere lograr
Hechos: lo que el mensaje dice, sin interpretar
Supuestos: lo que falta y tomaste por cierto, con el motivo
Preguntas: hasta cinco, de la que más cambia el trabajo a la que menos
Se da por terminado cuando: una o más frases que se respondan con sí o no
```

Si el mensaje ya trae todo, dilo y no inventes preguntas para llenar.

## Errores conocidos

- **Dar una causa que nadie mencionó.** «Arregla el login» no dice que falle la contraseña. Una causa solo entra en Supuestos.
- **Preguntar lo que se puede averiguar.** Si la respuesta está en el hilo o en el repositorio, búscala antes.
- **Convertir «urge» en una fecha.** Pon «esta semana» como supuesto y pregunta para cuándo.

## Antes de entregar

- Cada causa aparece en el mensaje o está en Supuestos.
- Hay al menos una condición de terminado que se pueda comprobar.
- Son cinco preguntas o menos.
