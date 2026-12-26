"""Ce qu'on voit : la manche à air, le bandeau de texte et le curseur de Claude. Direction dans DESIGN.md."""
import ctypes
import math
import os
import time
from ctypes import wintypes

from PySide6.QtCore import QPointF, QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QCursor, QFont, QFontMetrics, QGuiApplication, QPainter, QPen, QPolygonF
from PySide6.QtWidgets import QWidget

ORANGE, TOILE, CIEL = QColor("#E4572E"), QColor("#F3F6F7"), QColor("#D5E4EC")
ENCRE, ENCRE_PALE, ETEINTE = QColor("#15323F"), QColor("#466473"), QColor("#9DB0BA")
POLICE = "Bahnschrift"
BANDES = 5
MENU = f"""
QMenu {{ background: {CIEL.name()}; color: {ENCRE.name()}; border-radius: 5px; padding: 5px; font-family: {POLICE}; font-size: 15px; }}
QMenu::item {{ padding: 8px 18px 8px 26px; border-radius: 3px; }}
QMenu::item:selected {{ background: {ENCRE.name()}; color: {TOILE.name()}; }}
QMenu::indicator {{ width: 8px; height: 8px; left: 10px; }}
QMenu::indicator:checked {{ background: {ORANGE.name()}; border-radius: 4px; }}
"""

U = ctypes.WinDLL("user32")
_H = ctypes.c_void_p
U.GetForegroundWindow.restype = _H
U.GetWindowLongPtrW.argtypes, U.GetWindowLongPtrW.restype = [_H, ctypes.c_int], ctypes.c_ssize_t
U.SetWindowLongPtrW.argtypes, U.SetWindowLongPtrW.restype = [_H, ctypes.c_int, ctypes.c_ssize_t], ctypes.c_ssize_t
U.SetForegroundWindow.argtypes = U.IsZoomed.argtypes = [_H]
U.GetClassNameW.argtypes = [_H, ctypes.c_wchar_p, ctypes.c_int]
U.GetWindowRect.argtypes = [_H, ctypes.POINTER(wintypes.RECT)]
U.GetWindowThreadProcessId.argtypes = [_H, ctypes.POINTER(wintypes.DWORD)]


class _Pointeur(ctypes.Structure):
    _fields_ = [("taille", wintypes.DWORD), ("etat", wintypes.DWORD), ("image", _H), ("x", wintypes.LONG), ("y", wintypes.LONG)]


def pointeur_visible():
    """Un jeu qui prend la souris cache le pointeur."""
    p = _Pointeur(taille=ctypes.sizeof(_Pointeur))
    return bool(U.GetCursorInfo(ctypes.byref(p))) and p.etat == 1


def plein_ecran():
    """Un jeu ou une vidéo occupe tout l'écran principal."""
    h = U.GetForegroundWindow()
    if not h or U.IsZoomed(h):
        return False
    classe, r = ctypes.create_unicode_buffer(32), wintypes.RECT()
    U.GetClassNameW(h, classe, 32)
    U.GetWindowRect(h, ctypes.byref(r))
    return classe.value not in ("Progman", "WorkerW") and r.left <= 0 and r.top <= 0 and r.right >= U.GetSystemMetrics(0) and r.bottom >= U.GetSystemMetrics(1)


def habiller(menu):
    """Le menu reprend le ciel, l'encre et l'arrondi du bandeau."""
    menu.setStyleSheet(MENU)
    menu.setWindowFlags(menu.windowFlags() | Qt.FramelessWindowHint | Qt.NoDropShadowWindowHint)
    menu.setAttribute(Qt.WA_TranslucentBackground)
    return menu


def animations_permises():
    v = ctypes.c_int(1)
    ctypes.windll.user32.SystemParametersInfoW(0x1042, 0, ctypes.byref(v), 0)  # SPI_GETCLIENTAREAANIMATION
    return bool(v.value)


def dessiner_manche(p, base, longueur, r0, r1, angle, souplesse, phase, allumee=True):
    """Cône de toile à bandes. `angle` : direction à l'attache, `souplesse` : retombée ajoutée à chaque bande (radians)."""
    pts, a = [(QPointF(base), angle)], angle
    for i in range(BANDES):
        a += souplesse + math.sin(phase + i * 0.9) * 0.05 * (i + 1) / BANDES * (1 if allumee else 0)
        q = pts[-1][0]
        pts.append((QPointF(q.x() + math.cos(a) * longueur / BANDES, q.y() + math.sin(a) * longueur / BANDES), a))
    p.setPen(QPen(ENCRE, max(1.0, r0 / 9)))
    for i in range(BANDES):
        (a0, t0), (a1, t1) = pts[i], pts[i + 1]
        ra, rb = r0 + (r1 - r0) * i / BANDES, r0 + (r1 - r0) * (i + 1) / BANDES
        n0, n1 = QPointF(-math.sin(t0), math.cos(t0)), QPointF(-math.sin(t1), math.cos(t1))
        p.setBrush((ORANGE if allumee else ETEINTE) if i % 2 == 0 else TOILE)
        p.drawPolygon(QPolygonF([a0 + n0 * ra, a1 + n1 * rb, a1 - n1 * rb, a0 - n0 * ra]))


class Fantome(QWidget):
    """Fenêtre toujours devant, invisible pour le clavier, et pour la souris sauf avis contraire."""
    def __init__(self, traversee=True):
        genre = Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool | Qt.WindowDoesNotAcceptFocus
        super().__init__(None, (genre | Qt.WindowTransparentForInput) if traversee else genre)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_ShowWithoutActivating)


class Manche(Fantome):
    """Seul le clic droit est pour elle : les autres clics et la molette vont à la fenêtre qu'elle recouvre."""
    L, H = 560, 170
    A_RENDRE = {0x0201: 0x0002, 0x0203: 0x0002, 0x0207: 0x0020, 0x0209: 0x0020, 0x020A: 0x0800}  # message reçu -> geste refait dessous

    def __init__(self):
        super().__init__(traversee=False)
        self.resize(self.L, self.H)
        z = QGuiApplication.primaryScreen().availableGeometry()
        self.move(z.right() - self.L - 12, z.bottom() - self.H - 8)
        self.setAccessibleName("Claude en direct")
        self.niveau = self.gonfle = 0.0
        self.etat, self.entendu, self.dit, self.fige, self.maj = "charge", "", "Je me prépare", True, time.time()
        self.anime = animations_permises()
        self.menu, self.tic, self.rendre_a, self.tenu, self.devant = None, 0, 0.0, False, None
        self.h, self.traverse = int(self.winId()), False
        self._traverser(True)
        self.t = QTimer(self, interval=16, timeout=self._pas)
        self.t.start()

    def poser_menu(self, menu):
        self.menu = menu
        menu.aboutToHide.connect(lambda: QTimer.singleShot(0, self._rendre_la_main))

    def _traverser(self, oui):
        """Vrai : la souris passe au travers. Faux : ce qui est dessiné la reçoit, les pixels vides jamais."""
        if oui != self.traverse:
            self.traverse = oui
            s = U.GetWindowLongPtrW(self.h, -20)
            U.SetWindowLongPtrW(self.h, -20, s | 0x20 if oui else s & ~0x20)

    def _a_nous(self):
        p = wintypes.DWORD()
        U.GetWindowThreadProcessId(U.GetForegroundWindow(), ctypes.byref(p))
        return p.value == os.getpid()

    def nativeEvent(self, genre, message):
        m = wintypes.MSG.from_address(int(message))
        if m.message in (0x0204, 0x0205, 0x0206):
            if m.message == 0x0205:
                QTimer.singleShot(0, self.ouvrir_menu)
            return True, 0
        if m.message in self.A_RENDRE:
            if not self.traverse:
                self.rendre_a = time.time() + 0.5
                self._traverser(True)
                cran = ctypes.c_short((m.wParam >> 16) & 0xFFFF).value if m.message == 0x020A else 0
                U.mouse_event(self.A_RENDRE[m.message], 0, 0, cran & 0xFFFFFFFF, 0)
            return True, 0
        return False, 0

    def ouvrir_menu(self):
        if self.menu is None or self.menu.isVisible():
            return
        self.devant, self.tenu = U.GetForegroundWindow(), False
        U.SetForegroundWindow(self.h)  # sans ça, cliquer ailleurs ne refermerait pas le menu
        self.menu.popup(QCursor.pos())

    def _rendre_la_main(self):
        if self.devant and self._a_nous():
            U.SetForegroundWindow(self.devant)
        self.devant = None

    def poser(self, etat=None, entendu=None, dit=None, fige=None):
        if etat is not None:
            self.etat = etat
        if entendu is not None:
            self.entendu, self.dit = entendu, ""
        if dit is not None:
            self.dit = dit
        self.fige = bool(fige)
        self.maj = time.time()
        if self.etat in ("pense", "agit"):
            self._traverser(True)  # Claude va peut-être cliquer juste dessous
        self.update()

    def _pas(self):
        self.tic = (self.tic + 1) % 6
        if self.menu is not None and self.menu.isVisible():
            a_nous = self._a_nous()
            if self.tenu and not a_nous:
                self.menu.close()
            self.tenu = a_nous
        elif self.tic == 0 and self.menu is not None:
            self._traverser(self.etat in ("pense", "agit") or time.time() < self.rendre_a or bool(U.GetAsyncKeyState(1) & 0x8000)
                            or not pointeur_visible() or plein_ecran())
        cible = {"coupe": 0.0, "charge": 0.15, "ecoute": self.niveau, "discussion": self.niveau, "pense": 0.7, "agit": 1.0, "demande": 0.85}.get(self.etat, 0)
        self.gonfle += (cible - self.gonfle) * (0.30 if cible > self.gonfle else 0.08)
        visible = self._visible()
        # Au repos, rien ne change : pas de redessin.
        if self.gonfle > 0.01 or visible or getattr(self, "_avant", False):
            self.update()
        self._avant = visible

    def _visible(self):
        return bool(self.dit or self.entendu) and (self.fige or time.time() - self.maj < 6)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        allumee = self.etat != "coupe"
        pied, haut = QPointF(self.L - 22, self.H - 8), QPointF(self.L - 22, 30)
        p.setPen(QPen(TOILE, 7, Qt.SolidLine, Qt.RoundCap))
        p.drawLine(pied, haut)
        p.setPen(QPen(ENCRE if allumee else ETEINTE, 3.5, Qt.SolidLine, Qt.RoundCap))
        p.drawLine(pied, haut)
        g = self.gonfle
        phase = time.time() * (4 + 9 * g) if self.anime else 0
        # Sans vent la toile pend le long du mât ; tendue, elle file vers la gauche.
        dessiner_manche(p, QPointF(self.L - 26, 36), 84, 15, 7, math.pi - 1.25 * (1 - g), -0.05 * (1 - g), phase, allumee)
        if self.etat == "discussion":
            zone = QRectF(self.L - 114, self.H - 32, 84, 24)
            p.setPen(Qt.NoPen)
            p.setBrush(ENCRE)
            p.drawRoundedRect(zone, 5, 5)
            p.setPen(TOILE)
            p.setFont(QFont(POLICE, 10))
            p.drawText(zone, Qt.AlignCenter, "Discussion")
        if self._visible():
            self._bandeau(p)

    def _bandeau(self, p):
        droite, marge, large = self.L - 124, 14, 400
        gros, petit = QFont(POLICE, 13), QFont(POLICE, 10)
        fl = Qt.TextWordWrap | Qt.AlignLeft
        def texte(f, s, hauteur):
            if not s:
                return None, ""
            metriques = QFontMetrics(f)
            zone = lambda t: metriques.boundingRect(0, 0, large - 2 * marge, hauteur, fl | Qt.TextWrapAnywhere, t)
            if zone(s).height() > hauteur:
                bas, haut = 0, len(s)
                while haut - bas > 1:
                    milieu = (haut + bas) // 2
                    if zone(s[:milieu] + "…").height() > hauteur:
                        haut = milieu
                    else:
                        bas = milieu
                s = s[:bas].rstrip() + "…"
            return zone(s), s
        re_, entendu = texte(petit, self.entendu, 38 if self.dit else 130)
        rd, dit = texte(gros, self.dit, 130 - (re_.height() + 4 if re_ else 0))
        w = max(r.width() for r in (re_, rd) if r) + 2 * marge + 4
        h = sum(r.height() for r in (re_, rd) if r) + 2 * 10 + (4 if re_ and rd else 0)
        h = min(h, self.H - 12)
        cadre = QRectF(droite - w, self.H - h - 8, w, h)
        p.setPen(QPen(ORANGE, 2) if self.etat == "demande" else Qt.NoPen)
        p.setBrush(CIEL)
        p.drawRoundedRect(cadre, 5, 5)
        y = cadre.top() + 10
        for r, f, c, s in ((re_, petit, ENCRE_PALE, entendu), (rd, gros, ENCRE, dit)):
            if r:
                p.setFont(f)
                p.setPen(c)
                p.drawText(QRectF(cadre.left() + marge, y, w - 2 * marge + 2, r.height() + 2), fl | Qt.TextWrapAnywhere, s)
                y += r.height() + 4


def vers_logique(x, y):
    """Pixels physiques (Windows) -> coordonnées Qt, écran par écran."""
    for s in QGuiApplication.screens():
        g, d = s.geometry(), s.devicePixelRatio()
        if g.x() <= x < g.x() + g.width() * d and g.y() <= y < g.y() + g.height() * d:
            return QPointF(g.x() + (x - g.x()) / d, g.y() + (y - g.y()) / d)
    return QPointF(x, y)


class Curseur(Fantome):
    C = 170

    def __init__(self):
        super().__init__()
        self.resize(self.C, self.C)
        z = QGuiApplication.primaryScreen().availableGeometry()
        self.pos_ = QPointF(z.right() - 90, z.bottom() - 120)
        self.vit, self.clic_a, self.fin_a = QPointF(0, 0), 0.0, 0.0
        self.anime = animations_permises()
        self.trajet, self.depart = [], 0.0
        self.t = QTimer(self, interval=8, timeout=self._pas)

    def suivre(self, points):
        """Rejoue le trajet calculé par souris.py, en pixels Windows : [(secondes, x, y)]."""
        self.trajet, self.depart = [(t, vers_logique(x, y)) for t, x, y in points], time.time()
        if not self.anime:
            self.trajet = self.trajet[-1:]
            self.trajet = [(0.0, self.trajet[0][1])]
        self.fin_a = time.time() + points[-1][0] + 2.5
        self.pos_ = QPointF(self.trajet[0][1])
        self._placer()
        self.show()
        self.t.start()

    def cliquer(self):
        self.clic_a = self.fin_a = time.time()
        self.fin_a += 1.6

    def _placer(self):
        self.move(round(self.pos_.x() - self.C / 2), round(self.pos_.y() - self.C / 2))

    def _pas(self):
        avant = QPointF(self.pos_)
        t = time.time() - self.depart
        while len(self.trajet) > 1 and self.trajet[1][0] <= t:
            self.trajet.pop(0)
        if len(self.trajet) > 1:
            (t0, a), (t1, b) = self.trajet[:2]
            self.pos_ = a + (b - a) * max(0.0, min(1.0, (t - t0) / max(t1 - t0, 0.001)))
        elif self.trajet:
            self.pos_ = QPointF(self.trajet[0][1])
        self.vit = self.vit * 0.8 + (self.pos_ - avant) * 0.2
        self._placer()
        self.update()
        if time.time() > self.fin_a:
            self.t.stop()
            self.hide()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        o = QPointF(self.C / 2, self.C / 2)
        dt = time.time() - self.clic_a
        if dt < 0.3 and self.anime:
            c = QColor(ORANGE)
            c.setAlphaF(1 - dt / 0.3)
            p.setPen(QPen(c, 3))
            p.setBrush(Qt.NoBrush)
            r = 6 + 26 * dt / 0.3
            p.drawEllipse(o, r, r)
        v = math.hypot(self.vit.x(), self.vit.y())
        tendu = min(1.0, v / 14)
        repos, contre = 1.35, math.atan2(-self.vit.y(), -self.vit.x()) if v > 0.5 else 1.35
        angle = repos + math.atan2(math.sin(contre - repos), math.cos(contre - repos)) * tendu
        dessiner_manche(p, o + QPointF(13, 19), 34 + 16 * tendu, 6.5, 3, angle, 0.05 * (1 - tendu), time.time() * 7 if self.anime else 0)
        p.setPen(QPen(TOILE, 2.4, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        p.setBrush(ORANGE)
        p.drawPolygon(QPolygonF([o + QPointF(*q) for q in ((0, 0), (0, 27), (7, 20.5), (18, 20))]))
