"""Ejemplo de objeto suelto: sale con su relieve y sin fondo, y la página lo ilumina, lo sombrea y lo mueve.
Para un movimiento, usa k y n: con --cuadros 12, el tiempo del ciclo es k / n."""


def cuadro(t, k, n):
    goma, pico, negro = t.mat("goma", (.95, .62, .04), .38, .06, uso=.10, por_dentro=.25), t.mat("goma", (.88, .20, .03), .42, uso=.1), t.mat("ceramica", (.01, .01, .012), .08)
    t.esfera(.30, goma, pos=(0, 0, .25), escala=(1.22, .98, .80)); t.esfera(.13, goma, pos=(-.36, 0, .36), gira=(0, 38, 0), escala=(1.25, .75, .55))
    t.esfera(.205, goma, pos=(.20, 0, .60)); t.torno([(.001, .30), (.17, .33), (.20, .40), (.15, .47), (.001, .50)], goma, pos=(.17, 0, 0))
    for s in (-1, 1):
        t.esfera(.15, goma, pos=(-.05, s*.265, .29), gira=(s*14, -16, 0), escala=(1.35, .42, .78)); t.esfera(.030, negro, pos=(.335, s*.108, .665)); t.esfera(.009, t.mat("papel", (1, 1, 1)), pos=(.360, s*.100 - .010, .678))
    t.esfera(.095, pico, pos=(.40, 0, .575), escala=(1.05, .92, .30), gira=(0, -8, 0)); t.esfera(.085, pico, pos=(.385, 0, .548), escala=(.95, .85, .26), gira=(0, 10, 0))
    t.camara("objeto", (.02, -3.2, .52), (.02, 0, .40), 118, 420, 420)
