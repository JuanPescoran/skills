# Para Android

Aquí no se compila. Se entregan dos cosas, y se dice cuál no se probó:

1. **El prototipo**, en HTML a 360 × 800, con lo que pasa al tocar. Es lo que se decide y se mide.
2. **El tema en Compose**, `Tema.kt`, con los mismos colores, letras, formas y resortes. Va marcado como sin compilar.

Dentro del prototipo no se dibuja un teléfono alrededor ni barra de estado: la persona lo abre en el suyo. Deja libres 24 píxeles arriba y 48 abajo, que son del sistema.

## Equivalencias

| En el prototipo | En Compose |
|---|---|
| Colores en `:root` | `lightColorScheme(...)` y `darkColorScheme(...)` de Material 3 |
| Toque que se hunde y vuelve | `animateFloatAsState(if (pulsado) .95f else 1f, spring(dampingRatio = .4f, stiffness = 900f))` y `Modifier.graphicsLayer` |
| Botón que cambia de forma y texto | El texto en 160 ms y la forma en 320, para que se lea antes de terminar |
| Sombras de color | `Modifier.dropShadow` e `innerShadow` |
| Patrón o luz con sombra WebGL | `RuntimeShader` con AGSL, desde Android 13. Antes de eso, un degradado |
| Forma que se transforma | `MorphPolygonShape`, desde Compose 1.13 |
| Piezas con física | `Animatable` por pieza, o el prototipo dentro de la app no: se reescribe |
| Desenfoque que crece | El desenfoque progresivo de Compose 1.13 |
| Menos movimiento | `Settings.Global.ANIMATOR_DURATION_SCALE` en 0: muestra el estado final |

## En una app diaria

- Lo de hoy arriba; lo que se toca, en la mitad de abajo.
- El premio es la respuesta a la acción: algo pasa en el mismo lugar que se tocó, dura menos de 700 milésimas y no bloquea lo siguiente.
- Menú, nombres y botón de volver, los de siempre. Quitar etiquetas para que se vea limpio empeora el uso.
- Dibuja también el día sin nada que hacer y la primera vez, que son las pantallas que siempre faltan.
