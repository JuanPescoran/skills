# Una aplicación nueva, de punta a punta

Un cambio se mide contra lo que ya hay. Una aplicación nueva no tiene contra qué, y lo que nadie pide se queda sin hacer. En una prueba con tres versiones de la misma aplicación, ocho de cada diez puntos perdidos eran cosas que ninguna de las tres tenía, y casi todas eran de esta hoja.

**Esto es cómo está hecha, no qué hace.** No agregues funciones para quien la usa que no estén en el pedido.

## 1. Primero, qué quiere decir «terminada»

Copia `assets/decisiones.md` a `docs/DECISIONES.md`, llénala y haz con ella el primer commit. Va antes del código porque después cualquier número se cumple. Las metas que nadie pidió también se escriben: cuánto puede estar caída, qué datos se pueden perder y cuánto cuesta tenerla. Un número sin su motivo es un número inventado. En el plan, «Metas» y «Por qué así» apuntan a esta hoja en vez de repetirla.

## 2. El esqueleto, con la primera pieza que corra

Licencia, formateador y analizador, y el CI. Parte de `assets/ci-node.yml` o `assets/ci-python.yml` y quita lo que tu aplicación no tiene.

## 3. Cómo se arma

La forma sale de `references/diseno.md`. En una aplicación, además:

- **Una prueba vigila que las reglas no importen nada de afuera,** y corre en el CI:

```ts
// test/limites.test.ts
for (const f of readdirSync('src/reglas')) {
  const ajenos = [...readFileSync(`src/reglas/${f}`, 'utf8').matchAll(/from '([^']+)'/g)].map((m) => m[1]).filter((x) => !x.startsWith('./'));
  assert.deepEqual(ajenos, [], f);
}
```

- **El archivo de arranque solo arma las piezas.** Cada grupo de rutas tiene el suyo.
- Lo que cambia de una instalación a otra es una variable, se comprueba al arrancar y el error la nombra.

## 4. Si queda corriendo

- `/salud` responde si puede trabajar, no solo si está prendida, y cuántos pedidos, errores y demora lleva.
- Si otros programas la llaman, publica su contrato (OpenAPI) y una prueba que lo compare con lo que de verdad responde.
- Cada pedido lleva un número que sale en todos sus registros y en la respuesta.
- La base guarda la versión de su esquema, y los cambios se aplican en orden al arrancar.
- Hay un tope de trabajo a la vez. Lo que sobra espera o recibe un «intenta luego».
- Si dos personas editan lo mismo, la segunda se entera antes de pisar a la primera.
- Di cómo vuelve a prenderse sola: una línea de `docker compose`, `systemd` o el servicio que uses.

## 5. Cada defensa también es un arma

Pregúntate a quién deja fuera. Contar los intentos solo por cuenta frena a quien adivina claves, y también le permite a cualquiera que sepa el correo dejar afuera al dueño. Lo que cuesta caro, como cifrar una clave o armar una descarga, tiene un tope para quien lo pide. **Si te apartas de una guía, dilo con su motivo:** vale más que cumplirla sin pensar.

## 6. Antes de decir que está

```
python scripts/listo.py <repo>
```

Corrige cada FALTA y decide cada MIRA. Lo que de verdad no toca se descarta en «No aplica» con su motivo; que falte tiempo no es un motivo. El programa ve si algo está, no si está bien: para eso va el paso 5 de la skill, con otro agente.
