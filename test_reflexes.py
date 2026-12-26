from types import SimpleNamespace as N
import reflexes, viser
B = lambda i, nom, type="Button": N(id=i, nom=nom, type=type)
W = lambda proc, titre, **k: N(main=1, proc=proc, titre=titre, reduite=k.get("reduite", False), fille=k.get("fille", False))
ECRAN = N(elements=[B(0, "Mute"), B(1, "Deafen"), B(2, "User Settings"), B(3, "BIBLIOTHÈQUE", "Texte"), B(4, "Envoyer"), B(5, "Direct Messages", "TreeItem"), B(6, "#général", "Hyperlink"), B(7, "#memes", "Hyperlink"),
                    B(8, "Tom Clancy's Rainbow Six Siege", "Texte"), B(9, "Tom Clancy's Rainbow Six Siege - Test", "Texte"), B(10, "Répondre à Léo"), B(11, "Répondre à Samir")],
          fenetres=[W("chrome", "Nouvel onglet - Google Chrome"), W("Discord", "#général | cybercafé - Discord"), W("DuckDuckGo", "Une vidéo - YouTube - DuckDuckGo"), W("steamwebhelper", "Steam"), W("Marvel-Win64-Shipping", "Marvel Rivals")])
connu = lambda n: n.lower() in {"duckduckgo", "discord", "marvel rivals", "youtube", "steam", "téléchargements", "paramètres bluetooth"}
CAS = {
    "ouvre YouTube et met une vidéo de Fuse 3 s'il te plaît.": ["VIDEO Fuse 3"], "mets une vidéo de Squeezie": ["VIDEO Squeezie"],
    "ouais mets-moi la dernière vidéo de Michou genre": ["VIDEO Michou"], "lance Gims sur YouTube": ["VIDEO Gims"], "cherche des tutos Blender sur YouTube": ["VIDEO des tutos Blender"],
    "va sur Amazon et cherche un casque gamer": ["CHERCHE amazon | un casque gamer"], "cherche la météo à Lyon sur Google": ["CHERCHE google | la météo à Lyon"],
    "mets le son à 30 %": ["VOLUME 30"], "mets le volume à cinquante": ["VOLUME 50"], "baisse le son de Discord": ["VOLUME Discord | -15"], "monte le son": ["VOLUME +15"], "coupe le son": ["VOLUME muet"],
    "mets la vidéo en pause": ["TOUCHE lecture"], "musique suivante": ["TOUCHE suivant"], "ferme l'onglet": ["TOUCHE ctrl+w"], "rouvre l'onglet": ["TOUCHE ctrl+maj+t"], "reviens en arrière": ["TOUCHE alt+gauche"],
    "descends un peu": ["DEFILE bas"], "ferme Discord": ["FENETRE fermer Discord"], "réduis la fenêtre": ["FENETRE reduire"], "affiche le bureau": ["FENETRE bureau"], "mets Discord à gauche": ["FENETRE gauche Discord"],
    "mets un minuteur de 10 minutes pour les pâtes": ["MINUTEUR 10 minutes | les pâtes"], "rappelle-moi dans une heure de manger": ["MINUTEUR 1 heure | manger"], "éteins le PC": ["PC eteins"],
    "tu peux ouvrir Discord": ["OUVRE Discord"], "revient sur Steam": ["VA Steam"], "retourner sur Discord": ["VA Discord"], "mais une vidéo de Squeezie": ["VIDEO Squeezie"], "mais non": None, "mais la fenêtre elle est où": None, "note que je dois lancer la machine et fermer la porte": ["NOTE je dois lancer la machine et fermer la porte", "DIS C'est noté."], "ouvre DuckDuckGo": ["OUVRE DuckDuckGo"], "baisse le son et ouvre Discord": ["VOLUME -15", "OUVRE Discord"], "il est quelle heure ?": ["HEURE"],
    "note que je dois appeler maman": ["NOTE je dois appeler maman", "DIS C'est noté."],
    "retourne sur Discord": ["VA Discord"], "ouais retourne sur Discord genre": ["VA Discord"], "reviens sur YouTube": ["VA YouTube"], "repasse sur Steam": ["VA Steam"], "remets-moi Discord": ["VA Discord"],
    "retourne à la fenêtre d'avant": ["VA precedente"], "reviens sur mon jeu": ["VA jeu"], "va sur Discord": ["OUVRE Discord"], "bascule sur Chrome": ["VA Chrome"],
    "coupe mon micro": ["CLIC 0"], "remets mon micro": ["CLIC 0"], "clique sur micro": ["CLIC 0"], "clique sur le bouton envoyer": ["CLIC 4"], "va dans la bibliothèque": ["CLIC 3"], "va dans le salon memes": ["CLIC 7"], "tape envoyer": None, "va dans memes": ["CLIC 7"],
    "ouvre les paramètres": ["CLIC 2"], "va dans les messages privés": ["CLIC 5"], "clique sur rainbow six": ["CLIC 8"], "clique sur répondre": None, "descends tout en bas": ["TOUCHE fin"], "appuie sur entrée": ["TOUCHE entree"],
    "cherche des vidéos de chats et de chiens sur YouTube": ["VIDEO des vidéos de chats et de chiens"], "copie ça": ["TOUCHE ctrl+c"], "zoome": ["TOUCHE ctrl+plus"],
    # Celles-ci demandent de comprendre : au modèle.
    "clique sur le deuxième lien": None, "c'est quoi cette page": None, "ouvre le premier message": None, "réponds-lui que j'arrive": None, "mets une vidéo": None, "lance la lecture": None,
    "ferme la pub et mets en grand": None, "écris bonjour dans la recherche": None, "descends jusqu'aux commentaires": None,
}
def test_tout():
    faux = {p: (reflexes.trouver(p, connu, ECRAN), v) for p, v in CAS.items() if reflexes.trouver(p, connu, ECRAN) != v}
    for p, (eu, v) in faux.items(): print("RATE", repr(p), "->", eu, "attendu", v)
    print(len(CAS) - len(faux), "/", len(CAS)); assert not faux

def test_morceaux():
    assert reflexes.segments("ouvre Steam et va dans la bibliothèque puis lance Rainbow Six") == ["ouvre Steam", "va dans la bibliothèque", "lance Rainbow Six"]
    assert reflexes.segments("cherche des chats et des chiens") == ["cherche des chats et des chiens"]
    assert reflexes.segments("ouvre YouTube et mets une vidéo de Squeezie") == ["ouvre YouTube et mets une vidéo de Squeezie"]
    assert reflexes.un("encore", derniers=["DEFILE bas"]) == ["DEFILE bas"] and reflexes.un("encore") is None
    assert reflexes.immediat("baisse le son") and reflexes.immediat("pause") and not reflexes.immediat("ouvre YouTube") and not reflexes.immediat("mets une vidéo de Squeezie")

def test_fenetres():
    f = lambda d: getattr(viser.fenetre(d, ECRAN.fenetres), "proc", None)
    assert [f(d) for d in ("Discord", "discorde", "mon jeu", "Marvel Rivals", "YouTube", "le navigateur", "Blender", "l'appli d'avant", "Steam")] == ["Discord", "Discord", "Marvel-Win64-Shipping", "Marvel-Win64-Shipping", "DuckDuckGo", "chrome", None, "Discord", "steamwebhelper"]

def test_rangs():
    L = [B(0, "Accueil", "Hyperlink"), B(1, "Premier film 12 minutes", "Hyperlink"), B(2, "Fuze III", "Hyperlink"), B(3, "Autre film 3:20", "Hyperlink"), B(4, "Autre film", "Hyperlink"), B(5, "Le dernier 1 heure 2 minutes", "Hyperlink")]
    D = [B(0, "a.pdf", "ListItem"), B(1, "vacances.jpg", "ListItem"), B(2, "film.mp4", "ListItem"), B(3, "b.jpg", "ListItem")]
    f = lambda p, l: reflexes.trouver(p, connu, N(elements=l, fenetres=[]))
    assert f("mets la deuxième vidéo", L) == ["CLIC 3"] and f("clique sur la dernière vidéo", L) == ["CLIC 5"] and f("lance la première vidéo", L) == ["CLIC 1"] and f("mets la vidéo", L) is None
    assert f("lance la vidéo", D) == ["DOUBLE 2"] and f("ouvre la photo", D) is None and f("ouvre la dernière photo", D) == ["DOUBLE 3"] and f("clique sur vacances", D) == ["CLIC 1"]

def test_renomme_et_cherche():
    D = N(elements=[B(0, "devoir histoire.docx", "ListItem"), B(1, "film.mp4", "ListItem"), B(2, "Devoir", "Button")], fenetres=[])
    f = lambda p, e=D: reflexes.trouver(p, connu, e)
    assert f("renomme le devoir") == ["CLIC 0", "TOUCHE f2"] and f("renomme le film en vacances 2026") == ["CLIC 1", "TOUCHE f2", "DICTE vacances 2026", "TOUCHE entree"]
    assert f("renomme le salon", ECRAN) is None and f("cherche le mot anniversaire dans la conversation", ECRAN) == ["TOUCHE ctrl+f", "DICTE anniversaire"]
