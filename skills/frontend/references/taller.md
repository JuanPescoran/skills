# El taller

La luz y el material se calculan antes, en Blender, y la página los mezcla y los mueve. Es lo que hacen los sitios premiados, y es la diferencia entre un objeto y un dibujo de un objeto. Un círculo con degradado en CSS siempre parece un círculo con degradado.

## Los pasos

```
python scripts/taller.py instala
python scripts/taller.py prueba  mi_escena.py --salida prueba
python scripts/taller.py calcula mi_escena.py --salida fotos
python scripts/taller.py mete    index.html fotos
```

1. **Instala** una vez, unos 1,2 GB. Necesita Python 3.13 exacto. En un equipo de trabajo, antes comprueba que Blender esté permitido: eso lo sabe `po`. Sin permiso o sin espacio, usa un motor que no necesita fotos: `tela`, `fluido` o `pared`.
2. **Prueba** tarda de 5 a 20 segundos y deja `prueba.png`: la foto con todas las luces y cada luz por separado. Ábrela, corrige y repite. Aquí se gana o se pierde la imagen; cinco pruebas es lo normal.
3. **Calcula** deja una imagen por luz, limpia de grano: un objeto, de 5 segundos a un minuto con 12 cuadros; una escena de celular a pantalla completa, unos 4 minutos. Usa el tiempo: mientras calcula, escribe la página.
4. **Mete** deja las fotos en `fotos.js`, junto a la página, para que el código siga siendo corto. Para mandar un solo archivo, `--junta`, y solo al final.

Los ejemplos están en `assets/escenas/`: `rincon.py` es un lugar con tres luces, `pato.py` y `pelota.py` son objetos sueltos. Cópialos para ver la forma, no para usarlos.

## Las piezas

Están en `scripts/materia.py`, con su explicación. En metros, con z hacia arriba; lo que está lejos tiene y grande.

| Para | Pieza |
|---|---|
| Vasos, macetas, focos, relojes, platos | `torno([(radio, altura), …])`: sube por fuera y baja por dentro, para que tenga grosor |
| Mesas, libros, cajas, muros | `caja`, siempre con canto: el canto agarra la luz |
| Frutas, cuerpos, pelotas | `esfera`, `piedra` si es irregular |
| Tallos, cables, asas | `tubo` |
| Plantas | `hoja` con `mat_hoja`, y `copia` para repetirla sin gastar memoria |
| Telas que cuelgan | `cortina` |
| Letras en relieve | `letrero` |
| Material | `mat("terciopelo")`, `madera`, `barro`, `yeso`, `cuero`, `goma`, `ceramica`, `papel`, `piedra`, `laton`…; `vidrio()` |
| Luces | `panel` es una ventana, `sol` da sombra dura, `brilla` vuelve luz a un objeto |
| Lo que se podrá tocar | `toca("lampara", pie, pantalla)` |

**Una escena** es `escena(t)`, con dos cámaras: `pc` y `cel`. La de celular es otro encuadre, no un recorte. Deja una zona pareja para el texto: una pared, el cielo, una mesa vacía.

**Un objeto suelto** es `cuadro(t, k, n)` con `--objeto`. Sale parejo de luz y con su relieve, y la página lo ilumina: así gira y la luz no gira con él. Con `--cuadros 12` guarda un ciclo, como una remada o un aleteo.

## Qué hace que parezca de verdad

- **Una luz por momento, cada una con su nombre.** La página las sube y baja, y con tres luces hace la tarde, la lámpara y la noche sin cargar nada más.
- **Una luz grande y de costado, y otra débil y fría del otro lado.** De frente, todo se aplana.
- **Nada perfecto:** objetos girados unos grados, un libro corrido, `uso` para que el color varíe por gastado, y un tamaño real.
- **Madera, metal y tela, mates.** Un piso con brillo deja rayas de luz que se leen como error.
- **Lo que solo existe con su luz se calcula aparte.** Un haz de faro modelado como objeto se ve también con las otras luces, y el faro parece prendido cuando está apagado. Calcula la escena dos veces, sin el haz y con él, y toma de la segunda solo la imagen de esa luz.
- **Lo que brilla tiñe lo que tiene al lado.** Si hay una pantalla o un fuego, divídelo en tercios, calcula una luz por tercio y píntalas con el color que tenga en ese instante.
- **Verticales rectas:** `pos` y `mira` a la misma altura, y el encuadre se corre con `sube`.

## Qué se rompe

| Se ve | Pasa porque | Se arregla |
|---|---|---|
| Arrugas o manchas en una luz débil | Pocas muestras en esa luz | `--muestras 256` |
| Una trama de cuadritos en lo oscuro | La foto se comprimió de más | `revela.py` ya guarda con calidad 95; no la vuelvas a comprimir |
| El objeto flota | La sombra no llega al punto donde toca | La ficha trae `apoyo`; no la borres ni recortes la imagen |
| Rayas en la sombra de algo delgado | La sombra se hace con pocas copias | `objeto.html` ya usa 25 copias borrosas; no las bajes |
| Una estrella blanca en un vidrio | Rebote directo de la luz | Luz más grande, o vidrio con `rugoso=.08` |

## Licencia

Lo que sale de Blender es de quien lo hizo: la licencia GPL es del programa, no de las imágenes. Lo dice su manual. No importes modelos de internet sin mirar la licencia de cada uno; con estas piezas no hace falta.
