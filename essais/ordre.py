"""Montre les ordres du modèle local pour des phrases données, sans rien exécuter."""
import json, os, subprocess, sys, time
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, R); sys.stdout.reconfigure(encoding="utf-8")
from cerveau import Local
from yeux import Yeux
f = subprocess.Popen([sys.executable, R + "/essais/fenetre.py"], stdout=subprocess.DEVNULL); time.sleep(1.5)
y, g = Yeux(), Local(json.load(open(R + "/config.json", encoding="utf-8"))); e = y.voir("Banc d'essai").texte(); g.chauffer()
for d in sys.argv[1:]:
    print(repr(d), "->", "".join(g.demander(f"<ecran>\n{e}\n</ecran>\nLa personne dit : {d}", lambda: False)).split("\n"))
g.fermer(); y.fermer(); f.kill()
