"""La boucle d'actions avec un cerveau scénarisé et de faux yeux : enchaînement, échec rattrapé, abandon propre."""
import json, os, time
from types import SimpleNamespace as N
import app
from noms import Noms
from yeux import ActionRatee, Ecran, Element, Fenetre

class Cerveau:
    voit = False
    def __init__(s, *tours): s.tours, s.messages = list(tours), []
    def demander(s, m, annule, image=None, ecran=None, question=None):
        s.messages.append(m); yield from (s.tours.pop(0) if s.tours else "DIS fini")

class Yeux:
    def __init__(s): s.actes, s.n = [], 0
    def voir(s, c=""):
        s.n += 1; a = "vlc" if s.actes else "chrome"
        return Ecran(gen=s.n, proc=a, titre=a, quand=time.time(), fenetres=[Fenetre(5 if s.actes else 6, a, a), Fenetre(7, "Discord", "général - Discord")], elements=[Element(i, "Button", f"{a} {i}", "", False, 9, 9) for i in range(6)])
    def ou(s, e, el): return 9, 9, 40, 20, True
    def clic(s, e, el): s.actes.append("clic " + el.nom); return True
    def vise(s, points, mode): s.actes.append(f"souris {mode} {points[-1][1:]}")
    def onglet(s, m): raise ActionRatee("aucun onglet")
    def va(s, main): s.actes.append(f"va {main}")
    def lancer(s, c): s.actes.append(f"lance {c}")
    def ouvrir_fichier(s, v, c):
        if "absent" in c: raise ActionRatee("aucune app à ce nom")
        s.actes.append(f"{v} {c}")

def joue(phrase, *tours):
    c, y, v = Cerveau(*tours), Yeux(), app.VoixMuette(); dits = []; v.dire = dits.append
    s = N(**{k: N(emit=lambda *a: None) for k in ("niveau", "bandeau", "suivre", "clic", "fini")})
    ch = app.Chef({"conversation_s": 8}, s, c, y, v, Noms({"VLC": "vlc!", "Discord": "discord!"})); ch.demandes.put((phrase, time.time())); t = time.time(); time.sleep(.05)
    while (ch.occupe or not ch.demandes.empty()) and time.time() - t < 15: time.sleep(.02)
    return y.actes, dits, c.messages

def test_enchaine_apres_ouverture():
    a, d, m = joue("fais-moi démarrer vlc", "OUVRE vlc\nCLIC 2\nDIS trop tôt", "CLIC 3\nDIS voilà")
    assert a == ["lance vlc!", "clic vlc 3"] and d == ["voilà"], (a, d)  # le CLIC 2 visait l'ancienne fenêtre
    assert "Déjà fait : VLC lancé" in m[1]

def test_reflexe_puis_modele():
    a, d, m = joue("ouvre vlc et clique sur le deuxième truc", "CLIC 2")
    assert a == ["lance vlc!", "clic vlc 2"] and len(m) == 1 and "Il reste à faire : clique sur le deuxième truc" in m[0] and "vlc 2" in m[0], (a, m)

def test_reflexes_seuls():
    assert joue("retourne sur Discord")[::2] == (["va 7"], []) and joue("ouvre vlc et clique sur vlc 4")[0] == ["lance vlc!", "clic vlc 4"]
    assert joue("ouvre Discord")[0] == ["va 7"]  # déjà ouvert : on y retourne au lieu de le relancer

def test_se_rattrape():
    a, d, m = joue("ouvre absent", "OUVRE absent\nDIS C'est ouvert", "OUVRE https://absence.fr\n")
    assert "ÉCHEC de OUVRE absent" in m[1] and "C'est ouvert" not in d, (d, m)

def test_abandonne_proprement():
    a, d, m = joue("ouvre absent", *["OUVRE absent"] * 6)
    assert a == [] and len(m) == 3 and d[-1].startswith("Je n'y arrive pas"), (a, d, len(m))
