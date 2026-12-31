# Revisar sin haber visto cómo se escribió

Tienes el pedido y el diff. No sabes qué se conversó, y no hace falta.

1. Di con tus palabras qué debía lograr el pedido.
2. Corre las pruebas y pega la salida.
3. Busca en este orden:
   - **Lo que rompe:** quién llama a lo que cambió y qué recibe ahora; qué pasa si falla a la mitad, si se repite o si dos lo hacen a la vez; qué pasa con los datos que ya estaban guardados.
   - **Lo que se pone lento:** qué se recorre entero en cada pedido, qué espera a un reloj para seguir, qué hace un vecino lento con los demás. Córrelo con miles de datos; leyendo no se ve.
   - **Lo que falta:** qué pidió la persona y no está.
   - **Lo que sobra:** archivos que nadie pidió, una segunda versión de algo que ya existía, código que nadie llama.
4. Rompe a propósito la línea principal del cambio. Si las pruebas siguen pasando, falta una prueba.

Cada hallazgo lleva archivo, línea y cómo se reproduce. Sin eso no lo reportes.

| Marca | Cuándo |
|---|---|
| Importante | Se corrige antes del PR |
| Menor | No bloquea. Cinco como máximo |
| Ya estaba | No lo trajo este cambio |

Termina con `PASA` o `NO PASA`.
