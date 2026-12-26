"""Demandes parlées -> ordres, sur de faux écrans. Rien n'est exécuté.
    python essais/demandes.py [neuves] [port]     se branche sur un serveur déjà lancé (celui de l'app par défaut)"""
import json, os, re, sys, time
from types import SimpleNamespace as N
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, R); sys.stdout.reconfigure(encoding="utf-8")
import reflexes
from cerveau import Local
from noms import Noms
from yeux import Ecran, Element, Fenetre
g = Local(json.load(open(R + "/config.json", encoding="utf-8")))
g.PORT = int(next((a for a in sys.argv[1:] if a.isdigit()), g.PORT)); g.p = N(poll=lambda: None, kill=lambda: None)
OUV = [("chrome", "Nouvel onglet - Google Chrome"), ("Discord", "#général | cybercafé - Discord"), ("DuckDuckGo", "Une vidéo - YouTube - DuckDuckGo"), ("steamwebhelper", "Steam"), ("explorer", "Téléchargements : Explorateur de fichiers")]
def E(proc, titre, texte, vu=False):
    el = []
    for l in texte.strip().split("\n"):
        m = re.match(r"\[(\w+)\] (.*?)(?: = (.*))?$", l)
        el.append(Element(sum(e.id >= 0 for e in el) if m else -1, m[1] if m else "Text", m[2] if m else l, (m[3] or "") if m else "", False, 9, 9, vu=vu))
    f = [Fenetre(1, proc, titre)] + [Fenetre(i + 2, *o) for i, o in enumerate(OUV) if o[0] != proc]
    return Ecran(1, proc, titre, el, fenetres=f)
YT = E("DuckDuckGo", "fuse 3 - YouTube - DuckDuckGo", """[Edit] Barre d'adresse = youtube.com/results?search_query=fuse+3
[Button] Actualiser
[Edit] Rechercher = fuse 3
[Button] Rechercher
[Hyperlink] Accueil
[Hyperlink] Shorts
[Hyperlink] Abonnements
[Hyperlink] Historique
[Hyperlink] 100 Joueurs doivent me retrouver 25 minutes
[Hyperlink] Fuze III
2,1 M de vues il y a 3 semaines
[Hyperlink] J'ai acheté toutes les armes de Temu 18 minutes
[Hyperlink] Fuze III
3 M de vues il y a 1 mois
[Hyperlink] Ce pont peut-il survivre 31 minutes
[Hyperlink] Fuze III
1,4 M de vues il y a 2 mois
[Button] S'abonner""")
LEC = E("DuckDuckGo", "Ce pont peut-il survivre - YouTube - DuckDuckGo", """[Edit] Rechercher
[Button] Pause (k)
[Button] Suivante (MAJ+n)
[Button] Désactiver le son (m)
[Button] Sous-titres (c)
[Button] Paramètres
[Button] Plein écran (f)
Ce pont peut-il survivre
[Hyperlink] Fuze III
[Button] S'abonner
[Button] J'aime cette vidéo comme 84 312 autres personnes
[Button] Je n'aime pas cette vidéo
[Button] Partager
[Edit] Ajouter un commentaire...
Commentaires 5 214""")
DC = E("Discord", "#général | cybercafé - Discord", """[TreeItem] Direct Messages
[TreeItem] cybercafé
[TreeItem] les potes du lycée
[Hyperlink] général
[Hyperlink] memes
[Button] Vocal 1
[Button] Léo
[Button] Samir, Deafened
[Button] Disconnect
[Button] Mute
[Button] Deafen
[Button] User Settings
[Button] Turn On Camera
[Button] Share Your Screen
Léo : tu viens jouer ce soir ?
Samir : moi je suis chaud pour 22h
[Edit] Message #général
[Button] Open GIF picker
[Button] Select emoji
[Button] Search""")
ST = E("steamwebhelper", "Steam", """[Texte] MAGASIN
[Texte] BIBLIOTHÈQUE
[Texte] COMMUNAUTÉ
[Texte] Jeux et Logiciels
[Texte] Brawlhalla
[Texte] Marvel Rivals
[Texte] Rec Room
[Texte] VRChat
[Texte] Wallpaper Engine
[Texte] JOUER
[Texte] DERNIÈRE SESSION
[Texte] TEMPS DE JEU
[Texte] 142 heures
[Texte] Ajouter un jeu
[Texte] Contacts et chat""", True)
EX = E("explorer", "Téléchargements : Explorateur de fichiers", """[Button] Nouveau
[Edit] Rechercher dans Téléchargements
[TreeItem] Bureau
[TreeItem] Documents
[TreeItem] Images
[ListItem] facture_edf.pdf
[ListItem] photo vacances.jpg
[ListItem] montage final.mp4
[ListItem] setup.exe
[ListItem] devoir histoire.docx""")
SP = E("Spotify", "Spotify", """[Button] Home
[ComboBox] What do you want to play?
[Button] Create playlist
[ListItem] Liked Songs
[ListItem] rap fr 2026
[ListItem] pour dormir
[Button] Enable shuffle
[Button] Previous
[Button] Play
[Button] Next
[Button] Enable repeat
Now playing: Alors on danse by Stromae
[Button] Add to Liked Songs""")
CAS = [
 (YT, "mets la deuxième vidéo", r"CLIC 10$"), (YT, "clique sur celle du pont", r"CLIC 12$"), (YT, "abonne-toi", r"CLIC 14$"), (YT, "la première elle a combien de vues", r"^DIS .*2,1"), (YT, "cherche plutôt des vidéos de Squeezie", r"(VIDEO|youtube \||ÉCRIS 2 \||ECRIS 2 \|) ?.*squeezie"),
 (YT, "va dans mes abonnements", r"CLIC 6$"), (YT, "retourne sur le Discord là", r"VA .*discord"), (YT, "prends la plus courte", r"CLIC 10$"), (LEC, "mets un j'aime", r"CLIC 9$"), (LEC, "mets les sous-titres", r"CLIC 4$"), (LEC, "vidéo d'après", r"CLIC 2$|TOUCHE suivant"),
 (LEC, "mets en grand écran", r"CLIC 6$|TOUCHE f11"), (LEC, "c'est qui qui a fait la vidéo", r"^DIS .*fuze"), (LEC, "montre-moi les commentaires", r"DEFILE bas|CLIC 12$"), (LEC, "écris en commentaire trop bien ta vidéo", r"[EÉ]CRIS 12 \| trop bien"),
 (DC, "coupe mon micro", r"CLIC 9$"), (DC, "mets-moi en sourdine", r"CLIC (9|10)$"), (DC, "mets-toi en muet sur discord", r"CLIC 9$"), (DC, "partage mon écran", r"CLIC 13$"), (DC, "allume ma caméra", r"CLIC 12$"), (DC, "raccroche", r"CLIC 8$"), (DC, "quitte le vocal", r"CLIC 8$"),
 (DC, "dis bonsoir à tout le monde", r"CRIS 14 \| .*bonsoir"), (DC, "réponds à Samir que je serai là à 22h", r"CRIS 14 \| .*22"), (DC, "qu'est-ce qu'ils racontent", r"^DIS .*(léo|samir|jouer|22)"), (DC, "va sur le serveur de mes potes du lycée", r"CLIC 2$"), (DC, "envoie un gif de chat", r"CLIC 15$"),
 (DC, "va voir mes messages privés", r"CLIC 0$"), (DC, "à quelle heure Samir il veut jouer", r"^DIS .*22"),
 (ST, "lance Rec Room", r"CLIC 6$|OUVRE rec room"), (ST, "va dans ma bibliothèque", r"CLIC 1$"), (ST, "lance le jeu", r"CLIC 9$"), (ST, "j'ai combien d'heures dessus", r"^DIS .*142"), (ST, "va dans la boutique", r"CLIC 0$"), (ST, "ouvre le chat avec mes amis", r"CLIC 14$"),
 (EX, "ouvre ma facture", r"DOUBLE 5$|OUVRE facture"), (EX, "ouvre mon devoir d'histoire", r"DOUBLE 9$|OUVRE devoir"), (EX, "lance la vidéo", r"DOUBLE 7$"), (EX, "supprime la photo", r"CLIC 6$|DROIT 6$"), (EX, "crée un nouveau dossier", r"CLIC 0$|DROIT|TOUCHE ctrl\+maj\+n"),
 (SP, "mets la playlist pour dormir", r"(CLIC|DOUBLE) 5$"), (SP, "chanson suivante", r"CLIC 9$|TOUCHE suivant"), (SP, "c'est quoi cette musique", r"^DIS .*(alors on danse|stromae)"), (SP, "mets du Gims", r"CRIS 1 \| .*gims|spotify \| .*gims"), (SP, "mets-la en favori", r"CLIC 11$"), (SP, "mets en aléatoire", r"CLIC 6$"),
 (YT, "comment on dit merci en japonais", r"^DIS .*(arigat|ありがとう)"), (DC, "il fait quel temps à Paris", r"CHERCHE google \| .*(météo|temps)"), (DC, "mon PC rame de ouf", r"INFO (programmes|pc)"), (EX, "retrouve mon CV", r"INFO fichiers .*cv"), (YT, "résume la page", r"PAGE"),
 (DC, "ouvre le bloc-notes et écris liste de courses", r"liste de courses"), (YT, "trouve-moi un billet pas cher pour Barcelone", r"CHERCHE google \| .*barcelone"), (DC, "ça fait combien 15 % de 80", r"^DIS .*(12|douze)"),
]
NEUVES = [
 (LEC, "dis-lui que j'adore dans les commentaires", r"CRIS 12 \| "), (LEC, "enlève le son de la vidéo", r"CLIC 3$|VOLUME muet"), (LEC, "abonne-toi à la chaîne", r"CLIC 8$"), (LEC, "elle a combien de likes", r"^DIS .*84"), (YT, "mets la dernière", r"CLIC 12$"), (YT, "va voir mon historique", r"CLIC 7$"),
 (DC, "je veux plus rien entendre", r"CLIC 10$|VOLUME muet|TOUCHE muet"), (DC, "ouvre les réglages de Discord", r"CLIC 11$"), (DC, "va dans le salon des memes", r"CLIC 4$"), (DC, "demande à Léo il joue à quoi", r"CRIS 14 \| .*quoi"), (DC, "qui est chaud pour jouer", r"^DIS .*samir"), (DC, "mets un emoji", r"CLIC 16$"),
 (ST, "clique sur Brawlhalla et lance-le", r"CLIC 4$|OUVRE brawlhalla"), (ST, "va voir la communauté", r"CLIC 2$"), (ST, "ajoute un jeu", r"CLIC 13$"), (EX, "ouvre la photo de mes vacances", r"DOUBLE 6$|OUVRE photo"), (EX, "va dans mes documents", r"CLIC 3$|OUVRE .*documents"), (EX, "cherche les fichiers mp3", r"CRIS 1 \| .*mp3|INFO fichiers .*mp3"),
 (SP, "lance ma playlist de rap", r"(CLIC|DOUBLE) 4$"), (SP, "remets celle d'avant", r"CLIC 7$|TOUCHE precedent"), (SP, "mets-la en boucle", r"CLIC 10$"), (DC, "c'est quoi la capitale du Canada", r"^DIS .*ottawa"), (YT, "reviens à Steam", r"VA .*steam"), (EX, "montre-moi où est la tour Eiffel", r"CHERCHE (maps|google) \| .*eiffel"),
]
GO = E("chrome", "casque gamer - Recherche Google - Google Chrome", """[Edit] Adresse et recherche = google.com/search?q=casque+gamer
[ComboBox] Rechercher = casque gamer
[Hyperlink] Images
[Hyperlink] Vidéos
[Hyperlink] Shopping
[Hyperlink] Les 10 meilleurs casques gamer - Les Numériques
[Hyperlink] Casque Gamer - Fnac
[Hyperlink] Casques et micros gaming - LDLC
Livraison gratuite dès 50 €
[Hyperlink] Page suivante""")
WA = E("WhatsApp", "WhatsApp", """[Button] Nouvelle discussion
[Edit] Rechercher ou démarrer une discussion
[ListItem] Maman 18:02 tu manges là ce soir ?
[ListItem] Karim 17:40 Photo
[ListItem] Boulot équipe 12:11 réunion lundi 9h
Karim en ligne
Karim : regarde ça frérot
[Button] Appel vidéo
[Button] Appel vocal
[Edit] Écrivez un message
[Button] Message vocal""")
BN = E("Notepad", "Sans titre - Bloc-notes", """[MenuItem] Fichier
[MenuItem] Modifier
[MenuItem] Affichage
[Edit] Éditeur de texte
[Button] Gras
[Button] Italique
Ln 1, Col 1""")
RC = E("RiotClientUx", "Riot Client", """[Texte] VALORANT
[Texte] League of Legends
[Texte] Teamfight Tactics
[Texte] JOUER
[Texte] ACTUALITÉS
[Texte] PARAMÈTRES
[Texte] Mise à jour 38 %""", True)
NEUVES2 = [
 (GO, "ouvre le lien des Numériques", r"CLIC 5$"), (GO, "va voir sur la Fnac", r"CLIC 6$"), (GO, "montre les images", r"CLIC 2$"), (GO, "page suivante", r"CLIC 8$"), (GO, "la livraison elle est gratuite à partir de combien", r"^DIS .*50"), (GO, "cherche plutôt un clavier mécanique", r"(CHERCHE google|CRIS [01]) \| .*clavier"),
 (WA, "réponds à maman que oui je mange là", r"CLIC 2$"), (WA, "elle voulait quoi maman", r"^DIS .*(mange|soir)"), (WA, "appelle Karim en vidéo", r"CLIC 5$"), (WA, "écris mdr c'est énorme", r"CRIS 7 \| mdr"), (WA, "la réunion elle est quand", r"^DIS .*(lundi|9)"), (WA, "envoie-lui un vocal", r"CLIC 8$"),
 (BN, "écris une petite liste de courses pour des crêpes", r"(CRIS 3 \||DICTE) .*(farine|oeuf|œuf|lait)"), (BN, "mets le texte en gras", r"CLIC 4$"), (BN, "ouvre le menu fichier", r"CLIC 0$"), (BN, "enregistre", r"TOUCHE ctrl\+s|CLIC 0$"),
 (RC, "lance Valorant", r"CLIC 0$|OUVRE valorant"), (RC, "c'est à combien la mise à jour", r"^DIS .*38"), (RC, "va dans les paramètres", r"CLIC 5$"), (RC, "lance la partie", r"CLIC 3$"), (GO, "retourne sur ma vidéo YouTube", r"VA .*youtube"), (WA, "baisse un peu Discord", r"VOLUME .*discord.*-|FENETRE reduire discord"),
 (BN, "c'est qui le président des États-Unis", r"^DIS |CHERCHE"), (GO, "ferme cet onglet et retourne sur Discord", r"TOUCHE ctrl\+w\nVA discord"),
]
NEUVES3 = [
 (YT, "remonte tout en haut", r"DEFILE haut"), (YT, "ouvre la chaîne de Fuze", r"CLIC (9|11|13)$"), (YT, "actualise la page", r"CLIC 1$|TOUCHE (f5|ctrl\+r)"), (YT, "retourne sur mes fichiers", r"VA "), (YT, "lance celle avec les armes de Temu", r"CLIC 10$"),
 (LEC, "mets pause", r"CLIC 1$|TOUCHE (pause|espace|lecture)"), (LEC, "partage la vidéo", r"CLIC 11$"), (LEC, "il y a combien de commentaires", r"^DIS .*5.?214"), (LEC, "désabonne-toi puis remets la page d'avant", r"CLIC 8$"),
 (DC, "rejoins le vocal", r"CLIC 5$"), (DC, "écris j'arrive dans deux minutes", r"CRIS 14 \| j'arrive dans deux minutes"), (DC, "Samir il est en sourdine ou pas", r"^DIS "), (DC, "retourne sur Steam et lance Brawlhalla", r"VA steam"), (DC, "cherche le mot anniversaire dans la conversation", r"CLIC 17$|TOUCHE ctrl\+f"),
 (ST, "ouvre VRChat", r"CLIC 7$|OUVRE vrchat"), (ST, "c'était quand la dernière fois que j'ai joué", r"^DIS "), (EX, "renomme le devoir", r"(CLIC|DROIT) 9$"), (EX, "retourne au bureau dans les fichiers", r"CLIC 2$"), (SP, "mets pause à la musique", r"CLIC 8$|TOUCHE (pause|lecture)"), (SP, "ajoute une nouvelle playlist", r"CLIC 2$"),
 (WA, "ouvre la conversation du boulot", r"CLIC 4$"), (WA, "démarre une nouvelle discussion", r"CLIC 0$"), (BN, "tape bonjour ça va", r"(CRIS 3 \||DICTE) bonjour ça va"), (RC, "mets League of Legends", r"CLIC 1$|OUVRE league"),
]
ok, T, refl = 0, [], 0; connu = Noms().connu; jeu = NEUVES3 if "neuves3" in sys.argv else NEUVES2 if "neuves2" in sys.argv else NEUVES if "neuves" in sys.argv else CAS
for e, d, v in jeu:
    o = reflexes.trouver(d, connu, e)
    if o: refl += 1; r = "\n".join(o)
    else:
        t = time.time()
        r = "".join(g.demander(f"<ecran>\n{e.texte()}\nAussi ouvertes : {e.autres()}\n</ecran>\nNous sommes le samedi 26/12/2026, il est 21:40.\nLa personne dit : {d}", lambda: False, ecran=e, question=reflexes.question(d))).strip(); T.append(time.time() - t)
        if T[-1] > 1.5: print("LENT", round(T[-1], 1), "s", repr(d), "->", r[:200])
    b = bool(re.search(v, r, re.I | re.M)); ok += b
    if not b: print("RATE", "réflexe" if o else "", repr(d), "->", r.split("\n")[:4], "| attendu", v)
print(ok, "/", len(jeu), "| dont", refl, "réflexes | modèle : médiane", round(sorted(T)[len(T) // 2], 2), "s, max", round(max(T), 2), "s")
