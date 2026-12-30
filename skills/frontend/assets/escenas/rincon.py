"""Ejemplo de escena: un rincón con tres luces que la página podrá prender por separado.
Cámbialo todo menos la forma: cosas con canto y material, dos cámaras, una luz por momento, algo que se toca."""


def escena(t):
    yeso, madera, barro, tela = t.mat("yeso", (.50, .43, .37)), t.mat("madera"), t.mat("barro"), t.mat("tela", (.55, .47, .36), deja_pasar=.35)
    # el lugar: pared, mesa y una cortina que corta la luz
    t.caja((8, .1, 7), yeso, pos=(0, 1.0, 2.9)); t.caja((3.4, 1.1, .07), madera, .018, pos=(0, .35, 0)); t.cortina((-2.5, .82), (-1.15, .86), -.6, 3.2, tela, .06, .19)
    # las cosas: un cuenco, una botella de vidrio, unos libros y una lámpara
    cuenco = t.torno([(.001, .036), (.09, .036), (.10, .040), (.155, .10), (.185, .19), (.178, .19), (.145, .105), (.09, .055), (.001, .05)], barro, pos=(.38, .12, 0))
    for i in range(4):
        t.esfera(.058, t.mat("goma", (.75, .30, .035), .5, .30, por_dentro=.15), pos=(.38 + .062*(-1)**i, .12 + .062*(i > 1) - .03, .125 + .035*(i % 3)))
    botella = t.torno([(.001, .036), (.072, .036), (.078, .05), (.078, .25), (.060, .32), (.024, .37), (.024, .45), (.029, .455), (.018, .455), (.018, .36), (.070, .24), (.070, .05), (.001, .045)], t.vidrio((.55, .80, .66)), pos=(.80, .34, 0))
    for i, (c, g) in enumerate((((.10, .20, .24), 4), ((.52, .13, .07), -7), ((.66, .55, .36), 2))):
        t.caja((.34, .24, .042), t.mat("papel", c, uso=.15), .004, pos=(-.42, .16, .057 + .043*i), gira=(0, 0, g))
    pie = t.torno([(.001, .165), (.085, .165), (.09, .178), (.03, .19), (.013, .21), (.012, .50), (.001, .50)], t.mat("laton"), pos=(-.42, .16, 0))
    pantalla = t.torno([(.17, .42), (.105, .64), (.102, .64), (.166, .42)], t.mat("papel", (.80, .66, .46), deja_pasar=.6), pos=(-.42, .16, 0))
    # tres momentos: cada nombre sale en su propia imagen
    t.panel("tarde", (-3.6, -1.2, 2.5), (0, .4, .2), .7, 330, (1, .66, .38))
    t.brilla("lampara", t.esfera(.034, None, pos=(-.42, .16, .53)), 230, (1, .60, .28))
    t.panel("noche", (2.8, -2.2, 3.4), (0, .4, .2), 2.6, 38, (.36, .55, 1))
    t.toca("lampara", pie, pantalla); t.toca("cuenco", cuenco); t.toca("botella", botella)
    t.camara("pc", (.12, -2.9, .46), (.12, 0, .46), 50, 1600, 900, foco=3.05, apertura=1.2, sube=-.03)
    t.camara("cel", (.02, -3.5, .55), (.02, 0, .55), 74, 820, 1640, foco=3.65, apertura=1.4, sube=.52)
