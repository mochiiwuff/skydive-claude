"""Demandes réelles au modèle local sur la fausse fenêtre."""
import json, os, subprocess, sys, threading, time
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, R)
sys.stdout.reconfigure(encoding="utf-8")
from PySide6.QtWidgets import QApplication
import app, scene
from cerveau import Local
from yeux import Yeux
q = QApplication([]); cfg = json.load(open(R + "/config.json", encoding="utf-8"))
vus = []; f = subprocess.Popen([sys.executable, R + "/essais/fenetre.py"], stdout=subprocess.PIPE, encoding="utf-8")
threading.Thread(target=lambda: [vus.append(l.strip()[3:]) for l in f.stdout], daemon=True).start()
class Y(Yeux):
    # On ne lit que les deux fausses fenêtres : celle du dessus, ou celle qu'un cas demande.
    cible = "Banc d'essai"
    def voir(self, cherche=""):
        e = super().voir(self.cible); e.fenetres = [f for f in e.fenetres if "Banc d'essai" in f.titre or "Vitrine" in f.titre]
        return e
    def lancer(self, c): vus.append("lance " + c)
    def va(self, main): super().va(main); vus.append("devant")
class V(app.VoixMuette):
    def __init__(s): s.dits = []
    def dire(s, t): s.dits.append(t)
s, c, m = app.Signaux(), scene.Curseur(), scene.Manche(); s.suivre.connect(c.suivre); s.clic.connect(c.cliquer); s.bandeau.connect(lambda d: m.poser(**d)); m.show()
from types import SimpleNamespace as N
from noms import Noms
import urllib.request
g, y, v = Local(cfg), Y(), V()
try: urllib.request.urlopen(f"http://127.0.0.1:{g.PORT}/health", timeout=1); g.p = N(poll=lambda: None, kill=lambda: None)
except OSError: g.chauffer()
chef = app.Chef(cfg, s, g, y, v, Noms())
# Rien ne s'ouvre pour de vrai : on note ce qui serait ouvert.
def ouvrir_fichier(verbe, cible):
    if "introuvable" in cible: raise app.ActionRatee("aucune app à ce nom")
    vus.append(f"{verbe} {cible}")
y.ouvrir_fichier = ouvrir_fichier; chef.gestes._video = lambda q: (vus.append("video " + q), ("vidéo lancée", None))[1]
CAS = [("clique sur le bouton muet", None, "clic Muet", None), ("lance la lecture", None, "clic Lecture", None), ("cherche tuto blender", None, "entree Rechercher = tuto blender", None),
       ("c'est quoi le titre en cours ?", None, None, "vent du nord"), ("clique sur envoyer", "non", None, "je laisse"), ("clique sur envoyer", "oui vas-y", "clic Envoyer", None),
       ("clique sur payer", None, None, "argent"), ("ouvre YouTube et met une vidéo de Fuse 3 s'il te plaît", None, "video Fuse 3", None), ("va sur youtube.com", None, "lance https://youtube.com", None),
       ("mets un minuteur de 2 secondes pour le test", None, None, "c'est parti"), ("quelle heure il est", None, None, "il est"), ("écris bonjour dans la recherche puis valide", None, "entree Rechercher = bonjour", None), ("mets azerty dans le mot de passe", None, None, "mots de passe"),
       ("clique sur piste marée", None, "clic Piste Marée", None), ("ouvre Celeste", None, "peint Celeste", None, "Vitrine"), ("va dans la bibliothèque", None, "peint BIBLIOTHÈQUE", None, "Vitrine"), ("lance le jeu", None, "peint JOUER", None, "Vitrine"),
       ("retourne sur le banc d'essai", None, "devant", None, "Vitrine")]
bilan = []
def jouer():
    time.sleep(1.5)
    for d, rep, attendu, parole, *ou in CAS:
        y.cible = ou[0] if ou else "Banc d'essai"
        vus.clear(); v.dits.clear(); fini = threading.Event(); h = s.fini.connect(fini.set)
        t = time.time(); chef.demandes.put((d, t))
        if rep:
            while not chef.attend_oui and time.time() - t < 8: time.sleep(.02)
            chef.phrase(rep, time.time())
        while (chef.occupe or not chef.demandes.empty() or time.time() - t < .3) and time.time() - t < 12: time.sleep(.02)
        duree = time.time() - t; time.sleep(.2)
        ok = (vus == [attendu] if attendu else not vus) and (not parole or parole in " ".join(v.dits).lower())
        bilan.append(ok); print("OK " if ok else "RATE", repr(d), rep or "", "| vu", vus, "| dit", v.dits, f"| {duree:.2f} s", flush=True)
    print(sum(bilan), "/", len(CAS), flush=True); g.fermer(); y.fermer(); f.kill(); os._exit(0)
threading.Thread(target=jouer, daemon=True).start(); q.exec()
