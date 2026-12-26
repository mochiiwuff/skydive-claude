"""Ce que Claude sait des applis : leur vrai nom, à quoi elles servent, comment on s'y prend. Seule la fiche de l'appli affichée lui est donnée."""
import re

import raccourcis
import viser
from regles import JEUX, plat

# (programme, nom, conseils)
APPLIS = [(re.compile(m), n, c) for m, n, c in (
    (r"^discord", "Discord", "Messagerie et vocal entre amis. À gauche les serveurs, puis les salons : # pour écrire, les autres sont des vocaux, un CLIC y entre. En bas à gauche : Mute (micro), Deafen (casque), User Settings (paramètres), Disconnect (raccrocher). Couper la caméra ou le son d'un ami, seulement chez soi : DROIT sur son pseudo, REGARDE, puis CLIC sur Disable Video ou Mute dans le menu. Écrire : ECRIS dans le champ Message, puis TOUCHE entree. Personne, salon ou serveur absent de l'écran : TOUCHE ctrl+k, DICTE son nom, TOUCHE entree."),
    (r"^steam", "Steam", "Magasin et bibliothèque de jeux. Lancer un jeu installé : OUVRE son nom, sans passer par les menus. Onglets en haut : MAGASIN, BIBLIOTHÈQUE, COMMUNAUTÉ. Dans la bibliothèque, les jeux sont à gauche et JOUER ou INSTALLER est sur la page du jeu. Chercher un jeu à acheter : CHERCHE steam | nom."),
    (r"^epicgames", "Epic Games", "Magasin et bibliothèque de jeux. Bibliothèque à gauche, puis Lancer sur le jeu."),
    (r"^riotclient", "Riot Client", "Lanceur de Valorant et de League of Legends : CLIC sur le jeu, REGARDE, puis CLIC sur JOUER."),
    (r"^(xboxpcapp|gamingapp)", "Xbox", "Jeux du PC et du Game Pass. Les jeux installés sont à gauche, Jouer est sur la page du jeu."),
    (r"^battle\.net", "Battle.net", "Lanceur des jeux Blizzard et Call of Duty : CLIC sur le jeu, puis Jouer."),
    (r"^(upc|ubisoft)", "Ubisoft Connect", "Lanceur des jeux Ubisoft : CLIC sur le jeu, puis Jouer."),
    (r"^spotify", "Spotify", "Musique. Pause ou reprise : TOUCHE lecture ; titre d'après : TOUCHE suivant ; d'avant : TOUCHE precedent. Mettre un artiste, un titre ou une playlist : ECRIS dans le champ de recherche, TOUCHE entree, REGARDE, puis DOUBLE sur le bon titre. Favori = Liked Songs, aléatoire = shuffle, en boucle = repeat."),
    (r"^explorer", "Explorateur de fichiers", "Dossiers et fichiers. DOUBLE ouvre, CLIC sélectionne. Sur un fichier sélectionné : TOUCHE f2 le renomme, suppr le met à la corbeille, ctrl+c le copie, ctrl+v le colle. TOUCHE alt+gauche revient au dossier d'avant, ctrl+maj+n crée un dossier. Retrouver un fichier n'importe où : INFO fichiers suivi de son nom."),
    (r"^notepad", "Bloc-notes", "Texte simple. ECRIS dans l'éditeur, TOUCHE ctrl+s enregistre, ctrl+z annule."),
    (r"^winword", "Word", "Traitement de texte. DICTE écrit là où est le curseur. TOUCHE ctrl+s enregistre, ctrl+z annule. Gras, titres et mise en page sont dans les onglets du haut."),
    (r"^excel", "Excel", "Tableur. Un CLIC choisit une case, DICTE la remplit, TOUCHE entree passe à celle du dessous, tab à celle de droite. Une formule commence par =."),
    (r"^powerpnt", "PowerPoint", "Diaporamas. Les diapos sont à gauche, Nouvelle diapositive est dans l'onglet Accueil, TOUCHE f5 lance le diaporama."),
    (r"^(whatsapp|telegram|messenger|signal)", "", "Messagerie. Les conversations sont à gauche : un CLIC ouvre celle de la personne. REGARDE, puis ECRIS dans le champ du message et TOUCHE entree."),
    (r"^code$|^cursor$", "VS Code", "Éditeur de code. Les fichiers sont à gauche. TOUCHE ctrl+s enregistre, ctrl+f cherche dans le fichier, ctrl+z annule."),
    (r"^robloxstudio", "Roblox Studio", "Création de jeux Roblox. Explorer (les objets) et Properties sont à droite, les onglets Home, Model et Test en haut. Play lance l'essai, Stop l'arrête."),
    (r"^blender", "Blender", "Logiciel de 3D, version 5.2. Fais tout avec BLENDER et un script Python, pas à la souris. TOUCHE espace joue l'animation, ctrl+s enregistre, ctrl+z annule.\n"
     "Déjà prêts dans le script : bpy, bmesh, math, random, mathutils, Vector, et mat(nom, couleur, metal, rugueux, lumiere, verre, objet), lisse(objet, niveaux, biseau), vise(objet, cible), studio(force, fond), camera(cible, depuis, focale), "
     "anime(objet, chemin, {image: valeur}, interpolation), vue('MATERIAL' ou 'RENDERED', par_camera), vider(). print(...) te renvoie du texte.\n"
     "Blender 5.2 : action.fcurves n'existe plus (sers-toi d'anime), le moteur s'appelle BLENDER_EEVEE, use_auto_smooth n'existe plus, le compositeur est scene.compositing_node_group, les entrées du Principled sont Base Color, Metallic, Roughness, Transmission Weight, Coat Weight, Emission Color, Emission Strength. "
     "Ferme le mode édition avant d'ajouter des objets. Interdits : fichiers, while, getattr, bpy.ops.wm, bpy.utils. Un métal reflète ce qui l'entoure : donne-lui studio(2.5, (0.3, 0.3, 0.35)), sinon il paraît noir. Finis par vue('MATERIAL')."),
    (r"^cinema ?4d", "Cinema 4D", "Logiciel de 3D. TOUCHE ctrl+s enregistre, ctrl+z annule."),
    (r"^afterfx", "After Effects", "Effets et animations vidéo. Fais tout avec AFTER et un script ExtendScript (ES3 : var, pas de let, de flèches ni de gabarits), pas à la souris. TOUCHE espace lit l'aperçu, ctrl+s enregistre, ctrl+z annule.\n"
     "Déjà prêts : comp(nom, largeur, hauteur, duree, ips) (sans argument : la composition active, ou une neuve), texte(c, contenu, taille, [r,v,b], police), fond(c, [r,v,b]), tr(calque, 'Position' ou 'Scale' ou 'Opacity' ou 'Rotate Z' ou 'Anchor Point'), "
     "cles(prop, [[temps, valeur], …], doux), effet(calque, matchName), print(…). Le calque choisi : comp().selectedLayers[0].\n"
     "matchName utiles : ADBE Glo2, ADBE Gaussian Blur 2, ADBE Fill, ADBE Ramp, ADBE Fractal Noise, ADBE Turbulent Displace, ADBE Drop Shadow, ADBE Tint, ADBE Echo, ADBE Radial Blur, ADBE Tile. "
     "Les expressions (wiggle, loopOut, valueAtTime) vont dans prop.expression : c'est souvent le plus joli. Les groupes de forme : ADBE Root Vectors Group, ADBE Vector Group, ADBE Vectors Group, ADBE Vector Shape - Rect ou Ellipse ou Star, ADBE Vector Graphic - Fill ou Stroke, ADBE Vector Filter - Trim ou Repeater. Interdits : fichiers, import, rendu, while."),
    (r"premiere", "Premiere Pro", "Montage vidéo. TOUCHE espace lit ou arrête, ctrl+s enregistre, ctrl+z annule."),
    (r"^photoshop", "Photoshop", "Retouche d'images. Outils à gauche, calques à droite. TOUCHE ctrl+s enregistre, ctrl+z annule."),
    (r"^(capcut|resolve)", "", "Montage vidéo. TOUCHE espace lit ou arrête, ctrl+z annule."),
    (r"^obs", "OBS Studio", "Enregistre ou diffuse l'écran. « enregistre » = Démarrer l'enregistrement, « live » = Démarrer le streaming. Les scènes et les sources sont en bas."),
    (r"^vlc", "VLC", "Lecteur vidéo. TOUCHE espace met en pause ou reprend."),
    (r"^chatgpt", "ChatGPT", "Assistant d'OpenAI. ECRIS la question dans le champ du bas, puis TOUCHE entree."),
    (r"^taskmgr", "Gestionnaire des tâches", "Programmes en cours et ce qu'ils consomment. Pour savoir ce qui ralentit : INFO programmes."),
    (r"^systemsettings", "Paramètres Windows", "Réglages du PC. Aller droit à une page : OUVRE réglages suivi du sujet (son, écran, bluetooth…)."),
    (r"^(windowsterminal|powershell|pwsh|cmd)", "Terminal", "Lignes de commande. N'y écris que ce que la personne dicte mot pour mot."),
    (r"^calc", "Calculatrice", "Pour un calcul, donne directement le résultat avec DIS."),
    (r"^photos", "Photos", "Images du PC. TOUCHE droite passe à la suivante, gauche à la précédente. Pour décrire l'image : VOIS."),
)]
# (titre de l'onglet, nom, conseils)
SITES = [(re.compile(m), n, c) for m, n, c in (
    (r"\byoutube\b", "YouTube", "Vidéos. Les [Vidéo n°…] sont les vidéos de la page, le lien sous un titre est la chaîne. Pause : TOUCHE lecture. J'aime, S'abonner, Plein écran, Sous-titres et Partager sont des boutons. Les commentaires sont plus bas : DEFILE bas. Autre vidéo : VIDEO mots."),
    (r"\btwitch\b", "Twitch", "Directs. Le chat est à droite : ECRIS dans son champ, puis TOUCHE entree. Chercher une chaîne : CHERCHE twitch | nom."),
    (r"\b(netflix|prime video|disney\+|crunchyroll)", "", "Films et séries. TOUCHE espace met en pause ou reprend, f11 agrandit la fenêtre."),
    (r"\bgmail\b", "Gmail", "Mails. Un CLIC sur un mail l'ouvre, Nouveau message en écrit un, Répondre est sous le mail ouvert."),
    (r"\bgoogle (docs|sheets|slides)\b", "", "Document en ligne, enregistré tout seul. DICTE écrit là où est le curseur."),
    (r"\binstagram\b", "Instagram", "Photos et vidéos. Recherche, Reels, Messages et Notifications sont dans la colonne de gauche."),
    (r"\btiktok\b", "TikTok", "Vidéos courtes. DEFILE bas passe à la suivante, haut à la précédente."),
    (r"/ x\b|\btwitter\b", "X", "Réseau social. Poster écrit un message, Notifications et Messages sont à gauche."),
    (r"\breddit\b", "Reddit", "Forums. Un CLIC sur un titre ouvre la discussion, les commentaires sont dessous."),
    (r"\b(amazon|leboncoin|fnac|cdiscount|vinted)\b", "", "Site d'achats. Les résultats sont des liens, le prix est écrit à côté. Le paiement, c'est la personne qui le fait."),
    (r"\bwikipedia\b", "Wikipédia", "Encyclopédie. Pour répondre ou résumer : PAGE."),
    (r"\bgithub\b", "GitHub", "Code en ligne. Code, Issues et Pull requests sont en haut du projet."),
    (r"\bchatgpt\b", "ChatGPT", "Assistant d'OpenAI. ECRIS la question dans le champ du bas, puis TOUCHE entree."),
    (r"\b(recherche google|google search)\b", "Google", "Résultats de recherche : un CLIC sur un titre ouvre le site. Nouvelle recherche : CHERCHE google | mots."),
)]
NAVIGATEUR = "TOUCHE ctrl+t nouvel onglet, ctrl+w ferme l'onglet, ctrl+tab onglet suivant, alt+gauche page d'avant, f5 actualise, ctrl+f cherche dans la page. PAGE donne tout le texte."
NOMS = {"msedge": "Edge", "applicationframehost": "", "duckduckgo": "DuckDuckGo"}


def _fiche(proc, titre):
    p, t = plat(proc), plat(titre)
    if p == "explorer" and t in ("", "program manager"):
        return "le Bureau", "DOUBLE sur une icône l'ouvre. Pour ouvrir une appli : OUVRE son nom."
    # Les applis du Store tournent toutes sous le même programme : c'est le titre qui dit laquelle.
    if p == "applicationframehost":
        p = {"parametres": "systemsettings", "settings": "systemsettings", "calculatrice": "calc"}.get(t, t)
    for motif, nom, conseils in APPLIS:
        if motif.search(p):
            return nom or proc, conseils
    return NOMS.get(p, proc[:1].upper() + proc[1:]) or titre, ""


def nom(proc, titre=""):
    return _fiche(proc, titre)[0]


def contexte(ecran):
    """La fiche de l'appli affichée, et du site si c'est un navigateur."""
    if not ecran.proc:
        return ""
    if JEUX.search(plat(ecran.proc)):
        return f"<appli>\nUn jeu est à l'écran ({nom(ecran.proc, ecran.titre)}) : tu ne peux ni cliquer ni taper dedans. Tu peux régler le son, changer de fenêtre, ouvrir autre chose et répondre.\n</appli>\n"
    n, conseils = _fiche(ecran.proc, ecran.titre)
    if ecran.proc.lower() in viser.NAVIGATEURS:
        site = next((s for s in SITES if s[0].search(plat(ecran.titre))), None)
        n = f"{n}, un navigateur" + (f", sur {site[1] or site[0].search(plat(ecran.titre))[0].title()}" if site else "")
        conseils = (site[2] + " " if site else "") + NAVIGATEUR
    return f"<appli>\nOn est dans {n}. {conseils or 'Tu ne connais pas cette appli par cœur : fie-toi aux noms lus dans <ecran>, sinon cherche dans ses menus.'}\nRaccourcis : {raccourcis.fiche(ecran)}\n</appli>\n"


def installees(noms):
    """Les jeux et les logiciels connus de ce PC, pour deviner de quoi la personne parle."""
    jeux = [n for n, c in noms.cibles.items() if len(n) < 40 and ("steam://" in c or JEUX.search(plat(n)))]
    logiciels = [n for n in noms.apps if n in noms.surs and n not in jeux and len(n) < 40]
    return "\n\nInstallés sur ce PC (à lancer avec OUVRE)\nJeux : " + (", ".join(jeux[:60]) or "aucun") + "\nLogiciels : " + ", ".join(logiciels[:70])
