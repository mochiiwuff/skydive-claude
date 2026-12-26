"""Fait les choses comme une main : barre des tâches, menu Démarrer, barre d'adresse, champ de recherche. La vraie souris, à l'écran.
Chaque méthode rend vrai si ça a marché ; sinon l'appelant ouvre directement par Windows."""
import re
import time
from urllib.parse import urlparse

import viser
from regles import JEUX, plat
from yeux import ActionRatee

MENU = {"searchhost", "startmenuexperiencehost", "searchapp"}
ETAT = re.compile(r"( - \d+ (fenetres?|running windows?).*| epinglee?| pinned)$")
CHERCHER = re.compile(r"^(?!.*(adresse|address|url|onglet|tab)).*(recherch|search)")
A_LA_MAIN = {"youtube", "amazon", "twitch", "wikipedia", "github", "reddit", "leboncoin"}
BOUTONS = {"fermer": r"fermer|close", "reduire": r"reduire|minimi[sz]e\w*", "agrandir": r"agrandir|maximi[sz]e\w*|niveau superieur|restaurer|restore"}


class MainNue:
    def __init__(self, yeux, cliquer, survoler, annule, navigateur):
        self.yeux, self.cliquer, self.survoler, self.annule, self.navigateur = yeux, cliquer, survoler, annule, navigateur

    def _attendre(self, essai, limite, pas=0.12):
        """Le premier résultat vrai de `essai`, ou None."""
        fin = time.time() + limite
        while True:
            if self.annule.is_set():
                raise ActionRatee("arrêté")
            r = essai()
            if r or time.time() > fin:
                return r or None
            self.annule.wait(pas)

    def _devant(self):
        return self.yeux.devant()

    def libre(self):
        """Pas de souris pendant une partie : l'anti-triche la verrait bouger toute seule."""
        return not JEUX.search(self._devant()[0].lower())

    # --- barre des tâches et menu Démarrer ---
    def _bouton(self, app):
        a = plat(app)
        l = [(ETAT.sub("", ETAT.sub("", plat(b[0]))), b) for b in self.yeux.barre()]
        return next((b for n, b in l if n == a), None) or next((b for n, b in l if len(n) > 3 and len(a) > 3 and (n.startswith(a) or a.startswith(n))), None)

    def aller(self, f, app=""):
        """Passe sur une fenêtre ouverte en cliquant son bouton dans la barre des tâches."""
        import applis
        if not self.libre():
            return False
        if self._devant()[2] == f.main:
            return True
        b = next((b for n in (app, applis.nom(f.proc, f.titre), f.titre) if n and (b := self._bouton(n))), None)
        if not b:
            return False
        self.cliquer((b[1], b[2]), b[3], "barre")
        if self._attendre(lambda: self._devant()[2] == f.main, 0.7):
            return True
        self.yeux.va(f.main)  # plusieurs fenêtres : Windows montre des vignettes, on prend la bonne
        return True

    def lancer(self, app):
        """Bouton épinglé, sinon menu Démarrer : on tape le nom et on clique sur le résultat."""
        if not self.libre():
            return False
        b = self._bouton(app)
        if b:
            self.cliquer((b[1], b[2]), b[3], "barre")
            return True
        d = next((b for b in self.yeux.barre() if b[5] == "StartButton"), None)
        if not d:
            return False
        self.cliquer((d[1], d[2]), d[3], "barre")
        if not self._attendre(lambda: self._devant()[0].lower() in MENU, 1.5):
            return False
        self.annule.wait(0.15)
        self.yeux.tape(app)
        a = plat(app)

        def resultat():
            return next((r for r in self.yeux.resultats() if re.match(re.escape(a) + r"\b", plat(r[0])) and not re.search(r"\bweb\b|internet", plat(r[0]))), None)
        r = self._attendre(resultat, 2.5, 0.2)
        if not r:
            self.yeux.quitte_menu()
            return False
        self.cliquer((r[1], r[2]), min(r[3], 200), "barre")
        return True

    # --- navigateur ---
    def _navigateur(self, fenetres):
        """Le navigateur devant, prêt à recevoir une adresse. -> (écran, vrai s'il vient de s'ouvrir)"""
        navs = [f for f in fenetres if f.proc.lower() in viser.NAVIGATEURS and not f.fille]
        voulu = plat(self.navigateur).replace(" ", "")
        f = navs[0] if navs and fenetres[0] is navs[0] else next((f for f in navs if f.proc.lower() in voulu), None)
        neuf = f is None
        if neuf:
            if not self.lancer(self.navigateur) or not self._attendre(lambda: self._devant()[0].lower() in viser.NAVIGATEURS, 8, 0.2):
                raise ActionRatee("le navigateur ne s'ouvre pas")
            self.annule.wait(0.5)
        elif not self.aller(f):
            self.yeux.va(f.main)
        if f and not self._attendre(lambda: self._devant()[0].lower() in viser.NAVIGATEURS, 1, 0.05):
            self.yeux.va(f.main)
        ecran = self.yeux.voir()
        if ecran.proc.lower() not in viser.NAVIGATEURS:
            raise ActionRatee("le navigateur n'est pas passé devant")
        return ecran, neuf

    def adresse(self, texte, ecran, onglet=True):
        """Nouvel onglet, clic dans la barre d'adresse, frappe, Entrée."""
        if onglet:
            plus = next((e for e in ecran.elements if e.type == "Button" and re.fullmatch(r"(ouvrir un )?nouvel onglet|new tab|open a new tab", plat(e.nom))), None)
            if plus:
                self.cliquer((plus.x, plus.y), plus.l)
            else:
                self.yeux.touche("ctrl+t")
            self.annule.wait(0.22)
        self.yeux.touche("ctrl+l")
        self.annule.wait(0.08)
        x0, y0, w, _ = ecran.cadre
        r = self.yeux.foyer()
        if r and y0 <= r[1] <= y0 + 160 and r[3] < 70:
            self.cliquer((r[0] - r[2] // 4, r[1]), 60)
        else:
            self.survoler((x0 + w * 2 // 5, y0 + 62), 60)
            self.yeux.touche("ctrl+l")
        self.annule.wait(0.08)
        self.yeux.dicte(texte, True, confiance=True)
        self.yeux.touche("suppr")  # sinon le navigateur complète avec une ancienne page
        self.yeux.touche("entree")

    def site(self, url, fenetres):
        if not self.libre():
            return False
        ecran, neuf = self._navigateur(fenetres)
        self.adresse(re.sub(r"^https?://(www\.)?|/$", "", url), ecran, not neuf)
        return True

    def _champ(self):
        ecran = self.yeux.voir()
        haut = ecran.cadre[1] + 60
        e = next((e for e in ecran.elements if e.id >= 0 and not e.secret and e.y > haut and CHERCHER.search(plat(e.nom))
                  and (e.type in ("Edit", "ComboBox") or (e.vu and len(e.nom) < 22))), None)
        return (ecran, e) if e else None

    def chercher(self, site, mots, url, fenetres, video=False):
        """Va sur le site, clique dans son champ de recherche, tape, valide. Pour une vidéo, clique sur la première."""
        if not self.libre():
            return False
        s = plat(site)
        if s in ("", "google", "web", "internet", "duckduckgo"):
            return self.site(mots if " " in mots else mots + " ", fenetres)
        if s not in A_LA_MAIN:
            return self.site(url, fenetres)
        sur_place = fenetres and fenetres[0].proc.lower() in viser.NAVIGATEURS and s in plat(fenetres[0].titre)
        if not sur_place:
            self.site("https://" + urlparse(url).netloc, fenetres)
            self._attendre(lambda: s in plat(self._devant()[1]), 6, 0.2)
        trouve = self._attendre(self._champ, 4, 0.25)
        if trouve:
            _, e = trouve
            self.cliquer((e.x, e.y), min(e.l, 160))
            self.annule.wait(0.15)
            self.yeux.dicte(mots, True, confiance=True)
            self.yeux.touche("entree")
        else:
            self.adresse(re.sub(r"^https?://(www\.)?", "", url), self.yeux.voir(), False)
        if not video:
            return True
        cle = plat(mots).split()[0]

        def premiere():
            ecran = self.yeux.voir()
            l = viser.videos(ecran.elements) if cle in plat(ecran.titre) else []
            return l and l[0]
        v = self._attendre(premiere, 7, 0.3)
        if not v:
            return "résultats"
        self.annule.wait(0.15)
        v = premiere() or v  # la page a pu bouger en finissant de charger
        self.cliquer((v.x, v.y), min(v.l, 160))
        return v.nom

    # --- fenêtres ---
    def fenetre(self, action, f=None):
        """Clique sur la croix, le tiret ou le carré en haut à droite."""
        if action not in BOUTONS or not self.libre() or (f and not self.aller(f)):
            return False
        ecran = self.yeux.voir()
        x0, y0, w, _ = ecran.cadre
        l = [e for e in ecran.elements if e.type == "Button" and not e.vu and re.fullmatch(BOUTONS[action], plat(e.nom)) and e.x > x0 + w - 190 and e.y < y0 + 60]
        if not l:
            return False
        e = max(l, key=lambda e: e.x)
        self.cliquer((e.x, e.y), min(e.l, 40))
        return True
