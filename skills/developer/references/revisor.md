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

## Si es una aplicación completa

Empieza por `docs/DECISIONES.md`. Cada meta, cada protección y cada motivo es una afirmación: compruébala en el código o corriéndola. Lo que un archivo dice de sí mismo no es una prueba. Después:

- **Úsala como tres personas:** quien se equivoca, quien repite y quien quiere hacer daño.
- **Con cada defensa, pregunta a quién deja fuera** y si alguien puede provocarlo a propósito.
- **Busca la misma regla, límite o consulta escrita en dos lugares.** El día que cambie una, la otra mentirá.
- **Agrega de mentira un caso nuevo,** como un estado más, y cuenta cuántos archivos hay que tocar.

## Cómo reportas

Cada hallazgo lleva `archivo:línea`, el texto de esa línea copiado tal cual y cómo se reproduce. Sin eso no lo reportes. Antes de escribirlo, busca lo mejor que se puede decir a favor del código; si te convence, no es un hallazgo.

| Marca | Cuándo |
|---|---|
| Importante | Se corrige antes del PR |
| Menor | No bloquea. Cinco como máximo |
| Ya estaba | No lo trajo este cambio |

Termina con `PASA` o `NO PASA`.
