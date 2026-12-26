from noms import Noms
N = Noms()

def test_mal_entendus():
    for dit, voulu in (("ouvre le Duc du Gros", "DuckDuckGo"), ("ouvre Duc Duc Go", "DuckDuckGo"), ("Claude, ouvre-moi Dodo Go", None), ("Claude, ouvre Marvél Rival", "Marvel Rivals"),
                       ("ouvre Marvel Rival et tout", "Marvel Rivals"), ("Claude, lance Discorde", "Discord"), ("lance Stime", "Steam"), ("ouvre Blendeur", "Blender")):
        r = N.corriger(dit)
        print(f"{dit!r} -> {r!r}")
        assert voulu is None or voulu in r, (dit, r)

def test_ne_touche_pas_au_reste():
    for t in ("Claude, coupe le son", "ouvre la première vidéo", "mets la vidéo en pause", "ouvre le dernier message", "va sur YouTube", "ouvre DuckDuckGo", "lance la lecture",
              "ouvre un nouvel onglet", "mets plus fort", "ouvre les paramètres", "lance une partie", "ouvre la boîte de réception", "mets le jeu en grand", "ouvre ça", "va sur le site de la mairie",
              "ouvre la porte", "mets du rap", "lance le truc là", "affiche la météo", "va dans mes documents"):
        assert N.corriger(t) == t, (t, N.corriger(t))
