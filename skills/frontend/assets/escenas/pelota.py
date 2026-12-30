"""Otro objeto suelto: algo redondo que rueda. La página lo gira; con un cuadro alcanza."""


def cuadro(t, k, n):
    t.esfera(.5, t.mat("goma", (.78, .10, .05), .5, .10, uso=.16))
    for g in (0, 90):
        t.torno([(.497, -.055), (.506, -.045), (.506, .045), (.497, .055)], t.mat("goma", (.88, .84, .74), .55, .10, uso=.12), pos=(0, 0, 0), gira=(64, g * .9, g + 20))
    t.camara("objeto", (0, -6, 0), (0, 0, 0), 200, 360, 360)
