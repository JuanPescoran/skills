"""Un objeto que cambia de estado: una vela que se consume. Con --cuadros 12, la página pasa de un cuadro a otro sola.
k / (n - 1) va de 0, nueva, a 1, gastada. Lo que cambia es la forma, no un color encima."""


def cuadro(t, k, n):
    g = k / max(1, n - 1); alto = .86 - .58 * g; cera = t.mat("goma", (.90, .80, .62), .5, .06, por_dentro=.4, uso=.12)
    t.torno([(.001, 0), (.30, 0), (.33, .03), (.30, .05), (.20, .055), (.001, .055)], t.mat("barro"), pos=(0, 0, 0))
    # el borde se hunde y se ensancha a medida que se gasta
    t.torno([(.001, .05), (.15 + .03 * g, .05), (.145 + .02 * g, .12), (.14, alto - .02), (.13, alto), (.10, alto - .02 - .03 * g), (.001, alto - .03 - .04 * g)], cera, pos=(0, 0, 0))
    for i in range(int(2 + 6 * g)):
        a = i * 2.4; x, y = .126 * t.math.cos(a), .126 * t.math.sin(a); largo = .06 + .05 * (i % 3) + .10 * g
        t.tubo([(x, y, alto - .015), (x * 1.07, y * 1.07, alto - largo * .6), (x * 1.11, y * 1.11, max(.07, alto - largo))], .018, cera, .026)
    t.tubo([(0, 0, alto - .06), (.004, 0, alto + .02), (.016, 0, alto + .055)], .007, t.mat("negro"))
    t.camara("objeto", (0, -4, .42), (0, 0, .42), 128, 300, 300)
