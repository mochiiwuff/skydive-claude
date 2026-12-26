"""Pont vers mains.exe : lire l'écran, agir dessus."""
import base64
import os
import re
import subprocess
import threading
import time
from dataclasses import dataclass, field

import applis
import viser
from regles import JEUX, plat
from outil import OUTIL
from souris import en_ordre

ICI = os.path.dirname(os.path.abspath(__file__))
SANS_FENETRE = 0x08000000
MAX_LIGNES, MAX_CAR = 230, 9000
HABILLAGE = re.compile(r"(Réduire|Agrandir|Restaurer|Fermer|Niveau inférieur|Système|Minimize|Maximize|Restore|Close|System|Chrome Legacy Window)?$", re.I)
LIENS = {"Hyperlink", "ListItem", "TreeItem", "DataItem"}


@dataclass
class Element:
    id: int
    type: str
    nom: str
    valeur: str
    secret: bool
    x: int
    y: int
    l: int = 40
    h: int = 20
    vu: bool = False  # lu dans l'image : seule la souris peut l'atteindre


@dataclass
class Fenetre:
    main: int
    proc: str
    titre: str
    reduite: bool = False
    fille: bool = False


@dataclass
class Ecran:
    gen: int = 0
    proc: str = ""
    titre: str = ""
    elements: list = field(default_factory=list)
    interdit: bool = False
    quand: float = 0
    cadre: tuple = (0, 0, 0, 0)
    fenetres: list = field(default_factory=list)

    def element(self, n):
        try:
            n = int(str(n).strip().rstrip("."))
        except ValueError:
            return None
        return next((e for e in self.elements if e.id == n), None) if n >= 0 else None

    @property
    def pauvre(self):
        """Presque rien à lire : l'appli dessine tout elle-même, il faut regarder l'image."""
        return sum(1 for e in self.elements if not HABILLAGE.match(e.nom)) < 7

    @property
    def par_image(self):
        return any(e.vu for e in self.elements)

    def autres(self):
        """Fenêtres ouvertes derrière, pour que le modèle sache où il peut retourner."""
        vus = []
        for f in self.fenetres[1:]:
            n = applis.nom(f.proc, f.titre)
            t = f.titre if plat(n) in plat(f.titre) else f"{n} : {f.titre}"
            if not f.fille and t[:60] not in vus:
                vus.append(t[:60])
        return " ; ".join(vus[:10])

    def par_nom(self, nom):
        """L'élément cliquable qui porte ce nom, à l'extension près."""
        n = os.path.splitext(nom.strip().lower())[0]
        return next((e for e in self.elements if e.id >= 0 and e.type != "Edit" and n and os.path.splitext(e.nom.lower())[0] == n), None)

    def texte(self):
        if not self.proc:
            return "Aucune fenêtre ouverte."
        if self.interdit:
            return f"Fenêtre {self.proc} : contenu protégé, non lu."
        # Trop long pour le modèle : les listes de liens cèdent la place aux champs et aux boutons.
        garde = self.elements
        if len(garde) > MAX_LIGNES:
            forts = [e for e in garde if e.id >= 0 and e.type not in LIENS][:MAX_LIGNES * 2 // 3]
            vus = {id(e) for e in forts}
            reste = [e for e in garde if id(e) not in vus][:MAX_LIGNES - len(forts)]
            vus |= {id(e) for e in reste}
            garde = [e for e in garde if id(e) in vus]
        lignes, car = [f"Fenêtre {applis.nom(self.proc, self.titre)} : {self.titre}"], 0
        rangs = {e.id: i for i, e in enumerate(viser.videos(self.elements), 1)}
        for e in garde:
            genre = f"Vidéo n°{rangs[e.id]}" if e.id in rangs else e.type
            v = " (mot de passe)" if e.secret else f" = {e.valeur}" if e.valeur and e.valeur != e.nom else ""
            l = f"{e.id} [{genre}] {e.nom}{v}" if e.id >= 0 else e.nom
            car += len(l)
            if car > MAX_CAR:
                lignes.append("(suite non affichée)")
                break
            lignes.append(l)
        return "\n".join(lignes)


class ActionRatee(Exception):
    pass


class Yeux:
    def __init__(self):
        self.verrou = threading.Lock()
        self.p = None

    def _ordre(self, *champs, limite=6):
        with self.verrou:
            if self.p is None or self.p.poll() is not None:
                self.p = subprocess.Popen([os.environ.get("SKYDIVE_MAINS") or os.path.join(ICI, "mains.exe")], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                          stderr=subprocess.DEVNULL, encoding="utf-8", errors="replace", creationflags=SANS_FENETRE)
            # Une fenêtre figée peut bloquer l'automatisation : on coupe le processus.
            garde = threading.Timer(limite, self.p.kill)
            garde.start()
            try:
                self.p.stdin.write("\t".join(str(c) for c in champs) + "\n")
                self.p.stdin.flush()
                lignes = []
                for l in self.p.stdout:
                    l = l.rstrip("\n")
                    if l == ".":
                        break
                    lignes.append(l.split("\t"))
                else:
                    raise OSError
            except OSError:
                self.p.kill()
                self.p = None  # le prochain ordre en relance un neuf
                raise ActionRatee("la fenêtre ne répond pas")
            finally:
                garde.cancel()
        for l in lignes:
            if l[0] == "ERR":
                raise ActionRatee(l[1])
        return lignes

    def voir(self, cherche=""):
        e = Ecran(quand=time.time())
        try:
            lignes = self._ordre("voir", os.getpid(), cherche, limite=3.5)
        except ActionRatee:
            # La fenêtre ne répond pas aux questions : on se contente de la regarder.
            lignes = self._ordre("voir", os.getpid(), cherche, "1")
        for l in lignes:
            if l[0] == "F":
                e.gen, e.proc, e.titre = int(l[1]), l[2], l[3]
                e.cadre = tuple(int(v) for v in l[4:8]) if len(l) >= 8 else e.cadre
            elif l[0] == "INTERDIT":
                e.interdit = True
            elif l[0] == "W":
                e.fenetres.append(Fenetre(int(l[1]), l[2], l[3], l[4] == "1", l[5] == "1"))
            elif l[0] == "E":
                e.elements.append(Element(int(l[1]), l[2], l[3], l[4], l[5] == "1", int(l[6]), int(l[7]), int(l[8]), int(l[9])))
        if e.proc and not e.interdit and e.pauvre and not JEUX.search(e.proc.lower()):
            self._lire_image(e)
        return e

    def _lire_image(self, e):
        try:
            vus = self._ordre("lire")
        except ActionRatee:
            return
        n = max((x.id for x in e.elements), default=-1) + 1
        for l in vus:
            if l[0] == "O":
                e.elements.append(Element(n, "Texte", l[5], "", False, int(l[1]), int(l[2]), int(l[3]), int(l[4]), True))
                n += 1

    def ou(self, ecran, el):
        """-> x, y, largeur, hauteur, et vrai si l'élément s'actionne sans la souris."""
        if el.vu:
            return el.x, el.y, el.l, el.h, False
        l = self._ordre("ou", ecran.gen, el.id)[0]
        return int(l[1]), int(l[2]), int(l[3]), int(l[4]), l[5] == "direct"

    def clic(self, ecran, el):
        """-> vrai si l'élément a réagi, faux s'il faut un clic de souris."""
        return self._ordre("clic", ecran.gen, el.id)[0][0] == "OK"

    def ecris(self, ecran, el, texte, remplace):
        """-> faux si l'appli n'a rien reçu."""
        return self._ordre("ecris", ecran.gen, el.id, base64.b64encode(texte.encode()).decode(), "1" if remplace else "0")[0][1] != "vide"

    def colle(self, texte):
        """Pour les applis sourdes à la frappe. Le presse-papiers retrouve son texte ensuite."""
        import win32clipboard as w

        def poser(t):
            w.OpenClipboard()
            try:
                ancien = w.GetClipboardData(w.CF_UNICODETEXT) if w.IsClipboardFormatAvailable(w.CF_UNICODETEXT) else None
                w.EmptyClipboard()
                if t is not None:
                    w.SetClipboardText(t, w.CF_UNICODETEXT)
                return ancien
            finally:
                w.CloseClipboard()
        ancien = poser(texte)
        self.touche("ctrl+v")
        time.sleep(0.25)
        poser(ancien)

    def vise(self, points, mode="simple", ecran=None, el=None):
        """La vraie souris suit le trajet, puis clique au bout."""
        self._ordre("vise", en_ordre(points), mode, *((ecran.gen, el.id) if el is not None and not el.vu else ()))

    def dicte(self, texte, remplace=False, confiance=False):
        self._ordre("dicte", base64.b64encode(texte.encode()).decode(), "1" if remplace else "0", "1" if confiance else "0")

    def barre(self):
        """Boutons de la barre des tâches : (nom, x, y, largeur, hauteur, identifiant)."""
        return [(l[1], int(l[2]), int(l[3]), int(l[4]), int(l[5]), l[6] if len(l) > 6 else "") for l in self._ordre("barre") if l[0] == "B"]

    def resultats(self):
        return [(l[1], int(l[2]), int(l[3]), int(l[4]), int(l[5])) for l in self._ordre("resultats") if l[0] == "B"]

    def devant(self):
        """-> programme, titre, identifiant de la fenêtre active"""
        l = self._ordre("devant")[0]
        return l[1], l[2], int(l[3])

    def tape(self, texte):
        self._ordre("tape", base64.b64encode(texte.encode()).decode())

    def quitte_menu(self):
        self._ordre("quittemenu")

    def foyer(self):
        l = self._ordre("foyer")
        return tuple(int(v) for v in l[0][1:5]) if l else None

    def va(self, main):
        self._ordre("va", main)

    def onglet(self, mots):
        self._ordre("onglet", mots)

    def page(self):
        return self._ordre("page")[0][1]

    def fenetre(self, action, main=0):
        return self._ordre("fenetre", os.getpid(), action, main)[0][1]

    def volume(self, app, valeur):
        return self._ordre("volume", app, valeur)[0][1]

    @staticmethod
    def image(ecran, large=1280):
        """Photo de la fenêtre en JPEG base64, pour les applis qui ne donnent pas leur texte."""
        import mss
        from PySide6.QtCore import QBuffer, Qt
        from PySide6.QtGui import QImage
        x, y, w, h = ecran.cadre
        if ecran.interdit or w < 20 or h < 20:
            raise ActionRatee("rien à regarder")
        with mss.mss() as s:
            g = s.grab({"left": x, "top": y, "width": w, "height": h})
        q = QImage(bytes(g.bgra), g.width, g.height, QImage.Format_RGB32)
        if q.width() > large:
            q = q.scaledToWidth(large, Qt.SmoothTransformation)
        b = QBuffer()
        b.open(QBuffer.WriteOnly)
        q.save(b, "JPG", 80)
        return base64.b64encode(bytes(b.data())).decode()

    def touche(self, combo):
        self._ordre("touche", combo)

    def defile(self, sens, crans=5):
        self._ordre("defile", sens, crans)

    @staticmethod
    def lancer(cible):
        """Site, jeu ou appli du menu Démarrer : Windows sait l'ouvrir sans passer par un autre programme."""
        try:
            os.startfile(cible)
        except OSError:
            raise ActionRatee("Windows n'a pas réussi à l'ouvrir")

    @staticmethod
    def ouvrir_fichier(verbe, cible):
        """`ouvre` et `va` passent par le skill, qui refuse déjà programmes et scripts."""
        if os.path.isdir(cible):
            os.startfile(cible)
            return
        if not os.path.isfile(OUTIL):
            raise ActionRatee("l'outil de fichiers n'est pas installé")
        r = subprocess.run([OUTIL, verbe, cible], capture_output=True, encoding="utf-8", errors="replace", timeout=15, creationflags=SANS_FENETRE)
        if r.returncode:
            lignes = [l for l in r.stdout.splitlines() if l and not l.startswith(("#", "("))]
            raise ActionRatee(lignes[0].rstrip(".") if lignes else "impossible à ouvrir")

    def fermer(self):
        if self.p and self.p.poll() is None:
            self.p.kill()
