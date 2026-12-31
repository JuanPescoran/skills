# La forma, antes de escribir

Que funcione no dice nada de la forma: una aplicación pasa sus pruebas y aun así cada pedido cuesta más que el anterior. Lo que decide cuánto cuesta es cuántos sitios saben lo mismo.

## 1. Dos formas y los dos pedidos que siguen

En «Por qué así» del plan van dos formas de armarlo, tres líneas cada una: qué piezas hay y qué sabe cada una que las demás no. Después imagina los dos pedidos más probables sobre esto, como otro formato, otro tipo de usuario u otro proveedor, y cuenta cuántos archivos que ya existen tocaría cada forma. Se queda la que toca menos. Si empatan, la de menos piezas.

No construyas esos dos pedidos. Sirven para elegir.

## 2. Un caso nuevo es una pieza nueva

Con un solo caso, escríbelo directo. **Cuando llega el segundo, lo que cambia de cada caso va a una tabla**, y los demás la leen sin preguntar cuál es:

```ts
// descargas/formatos.ts
export const FORMATOS = {
  csv: { nombre: 'CSV', tipo: 'text/csv', escribir: aCsv },
  excel: { nombre: 'Excel', tipo: TIPO_EXCEL, escribir: aExcel },
} satisfies Record<string, Formato>;
export type NombreDeFormato = keyof typeof FORMATOS;
```

La pantalla arma sus opciones con `FORMATOS`, la entrada comprueba contra sus llaves y la base también saca de ahí su lista. Sumar PDF es un archivo y una línea. Un `if (formato === 'csv')` fuera de esta carpeta es la señal de que falta algo en la tabla. Si cada caso pide datos distintos, la tabla dice también qué campos pide y cómo se comprueban.

## 3. Las reglas no conocen a nadie

Lo que decide el negocio recibe datos y devuelve una decisión: sin base, red, pantalla, reloj ni azar. Quien la llama busca, pregunta y guarda **en la misma transacción**. Una consulta trae datos; el porqué de filtrarlos está en la regla, con su nombre.

## 4. Un dato con reglas tiene su tipo

Dinero, fechas, correos, direcciones: si no cualquier texto vale, tiene su tipo y una sola función que lo crea.

```ts
export type Monto = number & { readonly __monto: true };
export const monto = (texto: string): Monto | null => (/^\d+\.\d{2}$/.test(texto) ? (Math.round(Number(texto) * 100) as Monto) : null);
```

Se convierte al entrar, sea un formulario, un archivo o una fila de la base. De ahí para adentro nadie lo vuelve a comprobar.

## 5. Cada pieza esconde algo que puede cambiar

Di qué esconde en una frase: qué base es, cómo se habla con un proveedor, cómo se ve una página. Si dos piezas saben lo mismo, sobra una. Si una frase pide «y», son dos. Lo que otros ya usan no cambia lo que recibe, lo que devuelve ni el error que da sin decirlo en la entrega.

## 6. Lo que no hace falta

Una interfaz con una sola versión, una capa que solo pasa el recado, una opción que nadie pidió, un archivo `utils`, defenderse de algo que no puede pasar. Antes de escribir una ayuda, mira si la trae el lenguaje o una dependencia ya instalada.

## 7. Se escribe en una página

Las piezas, quién llama a quién, qué forma se descartó y por qué, y qué se rompe primero con diez veces más datos. En una aplicación va en `docs/DECISIONES.md` con un dibujo de texto. **Cambia en el mismo commit que cambia la forma.**
