"""Trajets de souris comme ceux d'une main : départ vif, arrivée freinée, légère courbe, petit dépassement sur les longs gestes."""
import ctypes
import math
import random
from ctypes import wintypes


def position():
    p = wintypes.POINT()
    ctypes.windll.user32.GetCursorPos(ctypes.byref(p))
    return p.x, p.y


def duree(distance, large):
    """Loi de Fitts : plus c'est loin et petit, plus c'est long. Bornée pour rester vif."""
    return min(0.32, 0.07 + 0.042 * math.log2(distance / max(large, 14) + 1))


def dans(x, y, l, h, r=random):
    """Un point près du centre de l'élément : une main ne tombe jamais pile au milieu."""
    ecart = lambda taille: max(-0.28, min(0.28, r.gauss(0, 0.10))) * min(taille, 160)
    return round(x + ecart(l)), round(y + ecart(h))


def _geste(a, b, t0, dur, courbe, points):
    dx, dy = b[0] - a[0], b[1] - a[1]
    n = max(2, round(dur / 0.007))
    for i in range(1, n + 1):
        u = (i / n) ** 0.82  # la vitesse culmine avant la moitié du trajet
        s = u * u * u * (10 - 15 * u + 6 * u * u)
        bombe = courbe * math.sin(math.pi * s)
        points.append((t0 + dur * i / n, a[0] + dx * s - dy * bombe, a[1] + dy * s + dx * bombe))


def trajet(a, b, large=40, r=random):
    """[(secondes, x, y)] de a vers b. Finit exactement sur b."""
    d = math.hypot(b[0] - a[0], b[1] - a[1])
    if d < 3:
        return [(0.0, *b)]
    points, dur = [(0.0, *a)], duree(d, large)
    courbe = max(-0.10, min(0.10, r.gauss(0, 0.045))) * min(1, 500 / d)
    if d > 450 and r.random() < 0.45:
        # On dépasse un peu, puis on corrige.
        trop = r.uniform(4, 10) / d
        c = (b[0] + (b[0] - a[0]) * trop + r.uniform(-3, 3), b[1] + (b[1] - a[1]) * trop + r.uniform(-3, 3))
        _geste(a, c, 0.0, dur * 0.86, courbe, points)
        _geste(c, b, dur * 0.86 + 0.015, 0.075, 0.0, points)
    else:
        _geste(a, b, 0.0, dur, courbe, points)
    points[-1] = (points[-1][0], *b)
    return [(t, round(x), round(y)) for t, x, y in points]


def en_ordre(points):
    """Écriture attendue par mains.exe."""
    return ";".join(f"{round(t * 1000)},{x},{y}" for t, x, y in points)
