# La entrega

200 palabras o menos fuera de la tabla.

```
<Una frase: qué quedó hecho y qué falta>

## Por qué
## Qué cambió
| Archivo | Qué | Por qué |
|---|---|---|
## Cómo se probó
<los cuatro niveles, con la salida o el comando pendiente>
## Decisiones y desvíos
<lo que decidiste tú, lo que aprobó la persona, «Riesgo alto» si toca>
## Cómo se revierte
## No lo toqué
<hasta cinco, primero las claves expuestas>
```

**Lo que tomaste de una guía va con la frase que lo dice.** Que un enlace abra no prueba que hable de eso. Una fila por cosa, en el PR o en `docs/SUSTENTO.md` si es una aplicación, y compruébalas con `python scripts/sustento.py <archivo> --repo <repo>`:

`| Qué se aplicó | archivo | [guía](enlace) | «frase copiada» |`. Lo que decidiste tú dice «decisión propia», sin enlace. Si te apartaste de una guía, la fila dice por qué: copiarla sin mirar tu caso también es un error.

Lo que no corriste dice «pendiente», con su comando. Un PR de más de 400 líneas, sin contar datos, se parte: un paso del plan, un PR.

**Si es una PoC**, el plan dice también qué pregunta responde, hasta cuándo se intenta y qué pasa después con el código. Termina cuando la pregunta tiene respuesta, aunque sea que no.
