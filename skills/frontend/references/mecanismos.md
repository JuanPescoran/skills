# Mecanismos

Lee la parte del que vas a usar. Cada archivo de `assets/mecanismos/` abre solo y trae arriba para qué sirve, qué cambiar y qué cuidar. `escena` y `objeto` necesitan fotos del taller; para verlos con las del ejemplo, `taller.py mete index.html assets/escenas/rincon.fotos.json`, o `sueltos.fotos.json`. No abras esos `.json` ni `fotos.js`: son imagen.

## Lo que tienen en común

- `lienzo()` es la base: baja la resolución sola si va lento, se detiene si no se ve o si se cambia de pestaña, y deja un cuadro fijo si la persona pidió menos movimiento. `p.avance` es el scroll de la zona, de 0 a 1. No la reescribas.
- El lienzo es decoración para quien no ve: `aria-hidden="true"`, o `role="img"` con una frase que diga qué muestra. El texto y los botones van siempre en HTML.
- Si no hay WebGL queda el fondo de CSS: ponle uno que ya se vea bien.
- El lienzo va fijo y detrás, con `z-index: -1`, y escucha los toques desde la ventana. El fondo de la página va en `body`; si lo pones en `html`, el de `body` tapa el lienzo.
- `data-hueco` en un bloque de texto calma la escena detrás de él. Es lo que reemplaza a la caja.
- Lo que se mueve por la página lleva `data-mueve`, para que `pelicula.py` lo siga.
- En React: `useEffect(() => { const m = tela(ref.current, …); return () => m.quita(); }, [])`.
- Un lienzo escondido con opacidad cero sigue gastando batería. Sácalo o detenlo.
- El ruido se hace con gradientes y curva suave, y cada capa girada. Con ruido de valores o sumas de senos salen cuadrículas que en una pantalla con contraste se notan.

## Escena de cine

Un lugar calculado en Blender, con cámara, foco y luces que cambian al bajar. Es el que más sorprende y el que más trabajo pide.

- **Hazlo tuyo:** la escena entera, con `references/taller.md`. Después `momento(p)` dice cuánta luz lleva cada nombre en cada punto del scroll.
- **Que pase algo:** se apaga la sala, cae la noche, se prende una lámpara. Si la foto se queda igual, es un fondo de pantalla.
- **El texto** va fijo en la zona pareja y se releva con `data-cuando="desde hasta"`. Si baja con la página, cruza por encima de las cosas.
- **Tocar:** `alTocar` recibe el nombre de lo tocado. Prender una lámpara con el dedo se recuerda más que cualquier animación.

## Objeto con peso

Algo real que rueda de repisa en repisa, baja contigo y se puede lanzar; otros esperan quietos y se tambalean.

- **Hazlo tuyo:** el objeto tiene que ser del tema: una pelota de tenis para una veterinaria, una naranja para una juguería.
- **Las repisas son HTML** con `data-piso`, y tienen cuerpo: grosor, canto y sombra. Una línea no sostiene nada, y el objeto la atraviesa.
- **Dónde descansa** se elige con `data-sitio`, de 0 a 1, del lado contrario al texto. Lo quieto va con `data-cosa`.
- **Celular:** deja 120 píxeles libres sobre cada repisa, para que el objeto no caiga encima del párrafo.
- **Un objeto que cambia de estado:** de vacío a lleno, de cerrado a abierto, de nuevo a gastado. Se calcula con `--cuadros 12`, donde `k / (n - 1)` es cuánto avanzó, y en la página basta con cambiar `data-cuadro`: pasa solo de un estado al otro. Es la mejor respuesta a un toque, porque lo que cambia es la cosa y no un ícono. Ejemplo, `assets/escenas/vela.py`.
- **Si la lista baja,** el lienzo va fijo y el motor lo sigue con el scroll. Si algo se despega un cuadro al bajar rápido, ponlo dentro de lo que baja, con `position: absolute` y el alto de la lista.
- **En una app** casi nunca rueda nada: `objetos(lienzo, null, {})` deja solo las cosas y sus estados. Cada una puede ser un `<button data-cosa="…">`, así el dedo toca el objeto.
- **Se rompe si:** las repisas llegan de borde a borde, porque entonces no hay por dónde bajar.

## Patrón vivo

Miles de piezas cosidas por un punto que giran una por una: el dibujo cambia al bajar y la mano las peina.

- **Hazlo tuyo:** `MOTIVOS` decide qué piezas van de cada lado. Lo bueno es que el dibujo signifique algo de la sección.
- **Color:** dos, uno profundo y uno claro. Si se parecen, el dibujo desaparece. Menos de un tercio del lado claro se lee mejor.
- **La tela no lleva texto encima.** En computadora va al lado; en celular ocupa la mitad de arriba y se queda, con `scroll-padding-top` para que los enlaces no caigan detrás.

## Fluido con luz

Un líquido oscuro que se mueve de verdad y se enciende donde algo lo agita.

- **Hazlo tuyo:** `azul()` es el color de la luz, y `meta()` por dónde anda sola. Con `cosa` lo cruza un objeto visto desde arriba: un kayak, un pez, una hoja.
- **La única luz es la que hace el movimiento.** Si además pones brillos y degradados, deja de sorprender.
- **Se rompe si:** hay mucho que leer. Una página oscura llena de párrafos cansa.

## Pared con luz

Un muro de yeso del largo de la página: entra el sol por una ventana y al bajar cae la tarde. Es el fondo tranquilo con materia, para no caer en un color plano.

- **Hazlo tuyo:** el color del muro, el de cada hora, y dónde cae cada ventana con `data-ventana`.
- **La luz vive en la página**, no en la pantalla: se va con la sección. Una mancha de luz que baja contigo se siente pegada al vidrio.
- Encima van bien los objetos de `objeto.html`, con la sombra hacia el mismo lado.

## Piezas que juegan

Es HTML con física: cada `[data-pieza]` puede ser un enlace, un botón o una palabra. La forma sale de `border-radius`: círculo, píldora, medio círculo (`999px 999px 0 0`), cuarto (`100% 0 0 0`), hoja (`100% 0 100% 0`).

- **Hazlo tuyo:** que cada pieza sea una parte real, como un ingrediente, un servicio o una tarea. Lo que pasa al soltarla (`alSoltar`) tiene que servir para algo.
- **Celular:** hasta 18 piezas. Deja libre el tercio de arriba para el texto, y que la caja no llegue al borde de abajo: si todo es pieza, no hay dónde apoyar el dedo para bajar.
- **Se rompe si:** se anima `top` o `left`, o si la única forma de llegar a algo es agarrar una pieza.

## Mundo 3D

Solo si la persona tiene que darle la vuelta al objeto. Para todo lo demás, el calculado en Blender se ve mejor y pesa menos.

- **Hazlo tuyo:** el objeto tiene que ser el del pedido. `LatheGeometry` hace todo lo que se puede tornear: vasos, focos, relojes, copas. `ExtrudeGeometry` con canto hace lo que sale de una silueta: letras, hojas, llaves, logos. Un modelo `.glb` de la persona también sirve.
- **Que no parezca de juguete barato:** canto en todos los bordes, grano en el relieve, una luz cálida fuerte y una fría débil del otro lado, y algo pequeño y encendido, como una ventana.
- **Celular:** el 3D arranca después de que se ve la página. Si va lento se baja primero la resolución y después la sombra; los cuadros, al final.
- **Para que abra con doble clic**, empácalo:

```
npm i three@0.188.0 esbuild@0.28.2
npx esbuild@0.28.2 mundo.js --bundle --minify --format=iife --outfile=mundo.min.js
```

Quita el `importmap` y cambia el script por `<script src="mundo.min.js"></script>`, o pega su contenido dentro de la página. Pesa unos 590 KB.

## Foto de cine

- Hace falta una foto propia, de 1600 píxeles o más. Sin foto, pídela o cambia de mecanismo. Una imagen hecha con IA se dice, y no se usa para mostrar un producto, un local o una persona real como si fuera foto.
- **Incrústala en base64**: una foto suelta no entra a WebGL con doble clic.
- **Profundidad:** pinta en grises lo cercano y lo lejano con cuatro o cinco manchas suaves; no hace falta detalle. `mira` dice qué parte se queda en el celular.
- **Color:** elige dos, uno para sombras y otro para luces, que salgan de la foto.
- **Se rompe si:** el texto cae sobre una zona con detalle. `uSombra` oscurece solo esa zona.

## Combinar dos

Uno manda y ocupa la portada; el otro aparece una vez, más chico. Funcionan juntos: pared y objeto, con la misma luz; escena y piezas, cuando lo de la foto se puede agarrar; tela y un objeto en el cierre. Dos lienzos de WebGL grandes a la vez en un celular, no.

## Volumen sin lienzo

Para una pantalla de app o una sección tranquila alcanza con CSS:

- Luz: `radial-gradient` grande desde la esquina de la luz, sobre un degradado de fondo. Textura: un SVG con `feTurbulence` al 4 % de opacidad.
- Cuerpo: dos `box-shadow` hacia adentro, claro del lado de la luz y oscuro del otro, y dos hacia afuera, una corta y dura y una larga y suave.
- Toque: `transform: scale(.97)` y la sombra corta, con `transition: .16s`. Al soltar, un resorte con `linear()`.
- Al bajar: `animation-timeline: view()` funciona en los navegadores actuales desde octubre de 2026. Va después de `animation` y dentro de `@supports (animation-timeline: view())`. Fuera del `@supports`, todo visible.
- GSAP 3.15 es gratis también para clientes. Úsalo si hay más de tres movimientos que dependen uno de otro; para menos, CSS.

## Letra

Dos como máximo. El paquete `@fontsource-variable/<nombre>` de npm trae el archivo `.woff2`; incrústalo en base64 si la página va en un solo archivo. Elige una con carácter para títulos y una tranquila para leer. En el celular, 16 píxeles o más.
