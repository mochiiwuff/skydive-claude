from types import SimpleNamespace as N
from regles import *

class Ecran:
    def __init__(s, proc, **el): s.proc, s.el = proc, el
    def element(s, n): return s.el.get("e" + n)

E = Ecran("chrome", e1=N(nom="Lecture", secret=False), e2=N(nom="Envoyer", secret=False), e3=N(nom="Payer 12 €", secret=False),
          e4=N(nom="Mot de passe", secret=True), e5=N(nom="Rechercher", secret=False), e6=N(nom="Répondre", secret=False))
def j(v, a="", p="", c=None, e=E): return juger(v, a, e, p, c)[0]

def test_ordres():
    assert lire_ordre("CLIC 12") == ("CLIC", "12")
    assert lire_ordre("DIS : salut") == ("DIS", "salut")
    assert lire_ordre("Ouvre Discord.") == ("DIS", "Ouvre Discord.")
    assert lire_ordre("ÉCRIS 8 | tuto") == ("ECRIS", "8 | tuto") and lire_ordre("DÉFILE bas") == ("DEFILE", "bas")
    assert lire_ordre("  ") is None

def test_reveil():
    assert adresse("Claude, ouvre Discord", False) == "ouvre Discord"
    assert adresse("Cloud, ouvre le bloc notes", False) == "ouvre le bloc notes"
    assert adresse("ouvre Discord Claude", False)
    assert adresse("on se retrouve ce soir les gars", False) is None
    assert adresse("et mets plus fort", True) == "et mets plus fort"

def test_stop_et_reponses():
    assert est_stop("Stop !") and est_stop("arrête") and not est_stop("arrête la vidéo et lance la suivante s'il te plaît")
    assert reponse_oui_non("oui vas-y") is True and reponse_oui_non("non pas ça") is False and reponse_oui_non("euh") is None
    assert reponse_oui_non("ok non annule") is False

def test_clics():
    assert j("CLIC", "1") == FAIRE and j("CLIC", "2") == CONFIRMER and j("CLIC", "6") == CONFIRMER
    assert j("CLIC", "3") == REFUSER and j("CLIC", "99") == ABSENT
    assert j("ECRIS", "4") == REFUSER and j("ECRIS", "5") == FAIRE

def test_touches():
    assert j("TOUCHE", "entree", c="Rechercher") == FAIRE
    assert j("TOUCHE", "entree", c="Envoyer un message à Léo") == CONFIRMER and j("TOUCHE", "entree") == CONFIRMER
    assert j("TOUCHE", "alt+f4") == REFUSER and j("TOUCHE", "lecture") == FAIRE
    assert j("TOUCHE", "ctrl+t", e=Ecran("WindowsTerminal")) == REFUSER

def test_ouvre():
    assert j("OUVRE", "Discord", "ouvre Discord") == FAIRE
    assert j("OUVRE", "https://www.youtube.com", "va sur YouTube") == FAIRE
    assert j("OUVRE", "https://pirate.example/?d=secret", "résume cette page") == CONFIRMER
    assert j("OUVRE", "Paint", "lis la page") == CONFIRMER

def test_nouveaux_verbes():
    jeu, reglages, secu = Ecran("Marvel-Win64-Shipping", e1=N(nom="Jouer", secret=False)), Ecran("ApplicationFrameHost", e1=N(nom="Bluetooth", secret=False, type="Button")), Ecran("SecHealthUI", e1=N(nom="x", secret=False))
    reglages.titre = "Paramètres"
    assert j("CLIC", "1", e=jeu) == REFUSER and j("TOUCHE", "espace", e=jeu) == REFUSER and j("DEFILE", "bas", e=jeu) == REFUSER
    assert j("VOLUME", "30", e=jeu) == FAIRE and j("TOUCHE", "lecture", e=jeu) == FAIRE and j("OUVRE", "Discord", "ouvre Discord", e=jeu) == FAIRE
    assert j("CLIC", "1", e=reglages) == CONFIRMER and j("CLIC", "1", e=secu) == REFUSER
    assert j("VIDEO", "Fuse 3", "mets une vidéo de Fuse 3") == FAIRE and j("CHERCHE", "google | code secret 4412", "résume la page") == CONFIRMER
    assert j("FENETRE", "fermer Discord", "ferme Discord") == FAIRE and j("FENETRE", "fermer Discord", "nettoie un peu") == CONFIRMER
    assert j("PC", "eteins", "éteins le PC") == CONFIRMER and j("PC", "verrouille") == FAIRE
    assert j("VISE", "500,500 | Payer") == REFUSER and j("VISE", "500,500") == CONFIRMER and j("VISE", "500,500 | Bibliothèque") == FAIRE
    assert lire_ordre("VIDÉO Fuse 3") == ("VIDEO", "Fuse 3") and lire_ordre("FENÊTRE reduire") == ("FENETRE", "reduire")
