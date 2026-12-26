"""Comportement vocal à sec, sans périphérique, action Windows ou modèle chargé."""
import threading
import time
from types import SimpleNamespace as N

import numpy as np

import app
import reflexes
import regles
import son
from noms import Noms
from yeux import Ecran, Element


NOMS = Noms({"Steam": "Steam", "Discord": "Discord", "DuckDuckGo": "DuckDuckGo"})
CFG = {"micro": "", "silence_ms": 550, "hesitation_ms": 1150, "conversation_s": 12}


def test_appels():
    assert regles.adresse("Dis Claude !", False) == ""
    assert regles.adresse("Oui, Claude, euh...", False) == ""
    assert regles.adresse("Claude, ouvre Discord", True) == "ouvre Discord"
    assert regles.adresse("Sky Dive, tu es là ?", False) == "tu es là ?"
    assert regles.adresse("On en parle avec Claude demain.", False) is None
    assert regles.adresse("ouvre Claude", True) == "ouvre Claude"
    assert regles.adresse("écris Claude", False) is None
    assert regles.adresse("dicte merci Claude", True) == "dicte merci Claude"


def test_formulations_orales():
    for t, attendu in [
        ("en fait, euh, tu vois, tu pourrais ouvrir Discord, s'il te plaît ?", "OUVRE Discord"),
        ("tu peux baisser un peu le son ?", "VOLUME -15"),
        ("mets le volume de Steam à vingt et un pour cent", "VOLUME Steam | 21"),
        ("mets le son à quatre-vingt-dix-sept", "VOLUME 97"),
        ("mets la luminosité à soixante et onze", "LUMINOSITE 71"),
        ("mets le son à trente, euh non, à vingt", "VOLUME 20"),
        ("mets le volume de Discord à 52, non plutôt 25 %", "VOLUME Discord | 25"),
        ("lance Steam, non, ouvre Discord plutôt", "OUVRE Discord"),
        ("ouvre Steam, non plutôt Discord", "OUVRE Discord"),
        ("lance Steam, non finalement laisse tomber", "DIS D'accord, je laisse."),
        ("tu m'entends ?", "DIS Oui, je t'écoute."),
    ]:
        assert reflexes.trouver(t, NOMS.connu) == [attendu], t
    assert reflexes.question("Est-ce que tu pourrais me dire combien ça fait quinze fois trois ?") == "savoir"
    assert reflexes.question("La livraison elle est gratuite à partir de combien ?") == "savoir"
    assert reflexes.question("Est-ce que tu pourrais ouvrir Discord ?") is None


def test_pas_de_commande_dans_une_dictee():
    t = "écris ouvre Steam, non, ouvre Discord et ferme le navigateur"
    assert reflexes.segments(t) == [t]
    champ = Element(1, "Edit", "Message", "", False, 0, 0)
    assert reflexes.trouver(t, NOMS.connu, Ecran(elements=[champ])) == ["ECRIS 1 | " + t[6:]]
    assert NOMS.corriger("Claude, note que je dois ouvrir le Duc du Gros.") == "Claude, note que je dois ouvrir le Duc du Gros."
    assert NOMS.corriger("ouvre le Duc du Gros puis va sur YouTube et cherche trois recettes pour des crêpes") == (
        "ouvre DuckDuckGo puis va sur YouTube et cherche trois recettes pour des crêpes")
    assert reflexes.dictee("Dicte : Salut, tu viens ou pas ?") == "Salut, tu viens ou pas ?"


def test_camera_identifiee():
    camera = "Tu peux mettre en plein écran la caméra de Hélio ?"
    assert not reflexes.sans_ecran(reflexes.nettoyer(camera))
    ecran = Ecran(proc="Discord", elements=[Element(1, "Button", "Turn On Camera", "", False, 0, 0)])
    assert reflexes.trouver(camera, NOMS.connu, ecran)[0].startswith("DIS ")
    assert reflexes.trouver("Non, la caméra de ÉLIO.", NOMS.connu, ecran)[0].startswith("DIS ")
    ecran.elements.append(Element(7, "Button", "ÉLIO — Plein écran", "", False, 0, 0))
    assert reflexes.trouver(camera, NOMS.connu, ecran) == ["CLIC 7"]


def test_camera_d_un_autre():
    B = lambda i, n: Element(i, "Button", n, "", False, 0, 0)
    ecran = Ecran(proc="Discord", elements=[Element(1, "TreeItem", "salon Élio, Screenshare active", "", False, 0, 0), B(2, "Élio, Deafened"), B(3, "Zoblik"), B(4, "Mute"), B(5, "Turn On Camera"), B(6, "Élio")])
    t = lambda p: reflexes.trouver(p, NOMS.connu, ecran)
    for p in ("désactive la caméra de Élio", "Tu peux désactiver la caméra de Hélio de ton côté ?", "coupe la cam d'élio", "enlève la vidéo de Élio pour moi", "active la caméra de Hélio"):
        o = t(p)
        assert o and o[0].startswith("MENU ") and "| camera | " in o[0], (p, o)
    assert t("mute local Zoblik, s'il te plaît")[0] == "MENU Zoblik | micro | coupe"
    assert t("mute Élio")[0] == "MENU Élio | micro | coupe"
    assert t("démute Élio")[0] == "MENU Élio | micro | remet" and t("active la caméra de Élio")[0].endswith("remet")
    assert t("Bah tu peux désactiver la caméra de Élio du coup ?") == ["MENU Élio | camera | coupe"]
    assert [e.id for e in app.viser.personnes("Élio", [B(1, "! Élio")])] == [1]
    assert t("désactive la caméra de Bernard") is None
    assert t("mute mon micro") == ["CLIC 4"] and t("active ma caméra") == ["CLIC 5"]
    assert t("désactive la caméra")[0].startswith("DIS Ta caméra est déjà éteinte")
    assert [e.id for e in app.viser.personnes("Hélio", ecran.elements)] == [2, 6]
    assert regles.juger("CLIC", "5", ecran, "désactive la caméra de Élio", None)[0] == regles.ABSENT
    assert regles.juger("CLIC", "5", ecran, "allume ma caméra", None)[0] == regles.FAIRE
    assert regles.juger("CLIC", "4", ecran, "mute-le de mon côté", None)[0] == regles.ABSENT
    assert regles.juger("CLIC", "4", ecran, "mute-moi", None)[0] == regles.FAIRE
    assert app.viser.pseudos(ecran.elements) == ["Élio", "Zoblik"]


def test_deuxieme_ecran():
    from yeux import Fenetre
    ecran = Ecran(proc="Discord", fenetres=[Fenetre(1, "Discord", "Discord"), Fenetre(2, "Spotify", "Spotify")])
    t = lambda p: reflexes.trouver(p, NOMS.connu, ecran)
    for p, o in [("mets Spotify sur mon deuxième écran", "ecran2 Spotify"), ("mets-le sur mon 2e écran", "ecran2"), ("Tu peux mettre Discord sur l'écran 2 du coup", "ecran2 Discord"), ("envoie Spotify sur l'autre écran", "ecran_autre Spotify"),
                 ("déplace la fenêtre sur l'écran de gauche", "ecran_gauche"), ("remets ça sur mon écran principal", "ecran1"), ("mets ça sur le second écran", "ecran2")]:
        assert t(p) == ["FENETRE " + o], (p, t(p))
    for p in ("mets une vidéo de Squeezie sur mon deuxième écran", "ouvre YouTube sur mon 2e écran", "mets Steam sur mon deuxième écran"):
        assert t(p) is None, (p, t(p))
    assert t("mets Spotify à gauche") == ["FENETRE gauche Spotify"]


def test_menu_du_clic_droit():
    chef, fini, vus, dits = banc()
    B = lambda i, n, g="Button": Element(i, g, n, "", False, 0, 0)
    vue = [Ecran(proc="Discord", elements=[B(2, "Élio"), B(5, "Turn On Camera")]), Ecran(proc="Discord", elements=[B(2, "Élio"), B(5, "Turn On Camera"), B(8, "Server Mute", "CheckBox"), Element(9, "CheckBox", "Disable Video", "décoché", False, 0, 0)])]
    ouvert, gestes = [0], []
    def toucher(ecran, e, mode="simple"):
        gestes.append((mode, e.nom))
        ouvert[0] = 1
    chef.yeux.voir = lambda: vue[ouvert[0]]
    chef.yeux.touche = lambda t: gestes.append(t)
    chef._toucher = toucher
    chef.phrase("Claude, désactive la caméra de Hélio", time.time())
    assert fini.wait(3)
    assert gestes == [("droit", "Élio"), ("simple", "Disable Video"), "echap"] and dits == ["C'est fait."], (gestes, dits)
    ouvert[0], vue[1].elements[-1].valeur = 0, "coché"
    gestes.clear(), dits.clear(), fini.clear()
    chef.phrase("Claude, désactive la caméra de Hélio du coup", time.time())
    assert fini.wait(3) and gestes == [("droit", "Élio"), "echap"] and dits == ["C'est déjà fait."], (gestes, dits)


def test_dossier_dans_explorateur():
    ecran = Ecran(proc="explorer", elements=[Element(9, "TreeItem", "Bureau", "", False, 0, 0)])
    assert reflexes.trouver("retourne au bureau dans les fichiers", NOMS.connu, ecran) == ["CLIC 9"]


def test_parole_progressive():
    def flux():
        yield "Ça fait 2."
        yield "5 secondes. La "
        yield "suite !"
    assert list(app.par_phrases(flux())) == ["Ça fait 2.5 secondes.", "La suite !"]


def banc():
    fini, vus, reponses = threading.Event(), [], []
    def discuter(texte, historique, annule):
        vus.append((texte, historique))
        yield "OUVRE Discord\n"
        yield "CLIC 1"
    signaux = N(**{k: N(emit=lambda *a: None) for k in ("bandeau", "suivre", "clic")}, fini=N(emit=fini.set))
    voix = app.VoixMuette()
    voix.dire = reponses.append
    yeux = N(voir=lambda: vus.append("écran") or Ecran())
    return app.Chef(CFG, signaux, N(discuter=discuter), yeux, voix, NOMS), fini, vus, reponses


def test_appel_puis_question():
    chef, fini, vus, dits = banc()
    chef.phrase("Claude ?", time.time())
    assert chef._libre() and not chef.occupe and not dits and not vus
    chef.phrase("Tu m'entends ?", time.time())
    assert fini.wait(2)
    assert dits == ["Oui, je t'écoute."] and not vus


def test_discussion_isolee():
    chef, fini, vus, dits = banc()
    chef.mode_discussion(True)
    chef.debut_parole()
    chef.phrase("Ouvre Steam", time.time())
    assert fini.wait(2)
    assert vus == [("Ouvre Steam", [])] and dits == ["OUVRE Discord", "CLIC 1"]
    fini.clear()
    chef.phrase("Et après ?", time.time())
    assert fini.wait(2)
    assert vus[-1] == ("Et après ?", [("Ouvre Steam", "OUVRE Discord CLIC 1")])
    chef.mode_discussion(False)
    assert not chef._libre() and not chef.recents


def test_dictee_litterale():
    chef, fini, vus, dits = banc()
    chef.yeux.voir = lambda: Ecran(proc="Notepad")
    chef.yeux.dicte = lambda texte, confiance: vus.append(texte)
    chef.phrase("Claude, dicte : Salut, ouvre Steam, non, ferme Discord !", time.time())
    assert fini.wait(2)
    assert vus == ["Salut, ouvre Steam, non, ferme Discord !"] and not dits


def test_echo_ne_confirme_pas():
    chef, fini, vus, dits = banc()
    chef.attend_oui = True
    chef.voix.parle_en_cours = True
    chef.phrase("oui", time.time())
    assert chef.reponses.empty()
    chef.voix.parle_en_cours = False
    chef.phrase("non", time.time())
    assert chef.reponses.get_nowait() == "non"


def test_delai_et_micro():
    o = son.Oreille(CFG, NOMS, None, None, None)
    o.immediat = lambda p: p == "pause"
    assert o._delai("pause") == 250
    assert o._delai("Claude, tu peux...") == 1150
    assert o._delai("ouvre Steam") == 550
    o.mode_discussion(True)
    assert o.reinitialiser.is_set() and o._delai("pause") == 850 and o._delai("Ça va ?") == 550
    o.activer(False)
    assert not o.allumee.is_set()


def test_pause_et_demande_longue():
    class Synchrone:
        def submit(self, f, x):
            resultat = f(x)
            return N(done=lambda: True, result=lambda: resultat, cancel=lambda: False)
    for longue in (False, True):
        recu, debuts = [], []
        def recevoir(t, fin):
            recu.append(t)
            o.vivante = False
        o = son.Oreille(CFG, NOMS, lambda n: None, lambda: debuts.append(1), recevoir)
        o.vad = lambda b: [b[-1]]
        o.avance = Synchrone()
        essais = iter(["Claude tu peux", "ouvrir Discord" if longue else "Claude tu peux ouvrir Discord"])
        o.transcrire = lambda audio: next(essais)
        for son_present, blocs in [(0, 6), (1, 320 if longue else 10), (0, 10), (1, 12), (0, 20)]:
            for _ in range(blocs):
                o.file.put(np.full(son.BLOC, son_present, np.float32))
        o._boucle()
        assert recu == ["Claude tu peux ouvrir Discord"] and debuts == [1], (recu, debuts)
        assert o.file.qsize() <= 12, "La suite n'a pas été écoutée."


def test_commande_apprise():
    import os, tempfile
    import raccourcis
    ancien, raccourcis.APPRISES = raccourcis.APPRISES, os.path.join(tempfile.mkdtemp(), "m.json")
    try:
        assert raccourcis.apprendre("Quand je dis bagarre, ouvre Steam et Discord.").startswith("C'est retenu")
        assert raccourcis.apprise("Bagarre !") == "ouvre Steam et Discord" and reflexes.immediat("bagarre")
        assert raccourcis.apprendre("retiens que quand je te dis bonne pause tu mets le volume à dix")
        assert raccourcis.apprise("bonne pause") == "mets le volume à dix"
        assert "bagarre" in raccourcis.apprendre("mes commandes")
        assert raccourcis.apprendre("oublie la commande bagarre").startswith("C'est oublié") and raccourcis.apprise("bagarre") is None
        assert raccourcis.apprendre("ouvre Discord") is None and raccourcis.apprendre("quand je dis ça tu comprends pas") is None
    finally:
        raccourcis.APPRISES = ancien


def test_scripts_surveilles():
    import ponts
    assert ponts.verifier_blender("import math\nmat('Or', (1, .7, .2), 1, objet=bpy.context.object)") is None
    for c in ("import os", "open('x')", "bpy.ops.wm.quit_blender()", "().__class__", "while True: pass", "bpy.data.images[0].save()", "from bpy import utils"):
        assert ponts.verifier_blender(c), c
    assert ponts.verifier_after('var c = comp("Intro"); texte(c, "open the File").position;') is None
    for c in ("app.quit()", "new File('x')", "app['quit']()", "$.evalFile('x')", "system.callSystem('x')", "app.project.save()"):
        assert ponts.verifier_after(c), c
