"""Passage du modèle local à Claude, sans réseau ni modèle chargé."""
import threading

import cerveau
from cerveau import Auto, CerveauIndisponible

CFG = {"modele_claude": "claude-haiku-5-5", "modele_local": "modeles/x/modele.gguf", "serveur_local": ""}


class Faux:
    voit, installe = False, ""

    def __init__(self, nom):
        self.nom, self.panne, self.appels = nom, None, 0

    def chauffer(self):
        if self.panne:
            raise CerveauIndisponible(self.panne)

    def demander(self, *a):
        self.appels += 1
        self.chauffer()
        yield "DIS " + self.nom

    def discuter(self, *a):
        yield from self.demander()

    def fermer(self):
        pass


def test_connexion_puis_limite():
    ancien, etat = cerveau.connecte, [False]
    cerveau.connecte = lambda: etat[0]
    try:
        a, change = Auto(CFG), threading.Event()
        assert a.claude.nom == "Claude Haiku"
        a.claude, a.causeur, a.local = Faux("Claude Haiku"), Faux("causeur"), Faux("local")
        a.chauffer()
        lire = lambda: "".join(a.demander("x", lambda: False))
        assert lire() == "DIS local" and a.claude.appels == 0  # rien n'est envoyé sans connexion
        a.sur_changement = lambda nom, raison: change.set()
        etat[0] = True
        a.reessayer.set()
        assert change.wait(2) and lire() == "DIS Claude Haiku"
        assert "".join(a.discuter("x", [], lambda: False)) == "DIS causeur"
        a.claude.panne = "limite"
        assert lire() == "DIS local" and a.raison == "limite"
        a.fermer()
    finally:
        cerveau.connecte = ancien
