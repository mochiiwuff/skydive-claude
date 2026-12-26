"""Commandes toutes prêtes, par appli. Chaque ligne sert deux fois : en réflexe si la phrase colle, et dans la fiche que Claude lit s'il faut interpréter.
Les commandes personnelles sont dans commandes.json."""
import json
import os
import re

from regles import plat

NAV = r"^(chrome|msedge|firefox|librewolf|brave|opera|vivaldi|duckduckgo)$"
# (programme, titre, [(ce qui peut être dit, sans accents, touche, à quoi ça sert)])
APPLIS = [
    (NAV, r"youtube", [
        (r"(avance|passe)( la video)?( un peu| de (10|dix)( secondes)?)?", "l", "avancer de 10 s"),
        (r"(recule|reviens en arriere)( la video)?( un peu| de (10|dix)( secondes)?)?", "j", "reculer de 10 s"),
        (r"(video suivante|passe a la video suivante|mets la suivante)", "maj+n", "vidéo suivante"),
        (r"((mets|active|enleve|desactive|affiche|coupe) )?(les |des )?sous[- ]titres", "c", "sous-titres oui ou non"),
        (r"(mets )?(la video )?(en )?plein ecran|quitte le plein ecran|enleve le plein ecran", "f", "plein écran oui ou non"),
        (r"(mets )?(la video )?en (petit|mini|mini[- ]?lecteur)", "i", "mini-lecteur"),
        (r"(remets|recommence|relance)( la video)? (au|du|depuis le) debut", "debut", "revenir au début"),
        ('(mets |fais )?pause|(mets|remets)( la video)? (en )?(pause|lecture)|(relance|reprends|arrete|stoppe)( la video)?', 'k', 'pause ou lecture'),
        ('(coupe|remets) le son( de la video)?', 'm', 'son de la vidéo'),
        ('(va |mets(-toi)? )?(a |au )(la )?(moitie|milieu)( de la video)?', '5', 'aller à la moitié'),
        ('(va |mets(-toi)? )?(a |vers )(la )?fin( de la video)?', '9', 'aller vers la fin'),
    ]),
    (NAV, r"", [
        (r"onglet (suivant|d'apres|a droite)|change d'onglet", "ctrl+tab", "onglet suivant"),
        (r"onglet (precedent|d'avant|a gauche)", "ctrl+maj+tab", "onglet précédent"),
        (r"(ouvre |fais )?(un )?nouvel onglet", "ctrl+t", "nouvel onglet"),
        (r"(rouvre|remets|reouvre) (l'onglet|le dernier onglet|l'onglet ferme|l'onglet d'avant)", "ctrl+maj+t", "rouvrir l'onglet fermé"),
        (r"(ouvre |mets )?(une )?(fenetre|navigation) privee|mode incognito", "ctrl+maj+n", "fenêtre privée"),
        (r"(ouvre |montre |affiche )?(mon |l'|les )?historique", "ctrl+h", "historique"),
        (r"(montre |affiche )(mes |les )?telechargements", "ctrl+j", "téléchargements"),
        (r"(mets|ajoute)( cette page| ca| la page)? (en|aux|dans (les|mes)) favoris?", "ctrl+d", "ajouter aux favoris"),
        (r"(va dans |clique sur )?la barre d'adresse", "ctrl+l", "barre d'adresse"),
        (r"page (d'avant|precedente)|reviens en arriere|retour( en arriere)?", "alt+gauche", "page d'avant"),
        (r"page (d'apres|suivante du navigateur)", "alt+droite", "page d'après"),
        (r"(remets le |zoom )(zoom )?normal", "ctrl+0", "zoom normal"),
        ("(va (a|sur|dans) (l')?|l')?(onglet 1|premier onglet)", 'ctrl+1', 'onglet 1'),
        ("(va (a|sur|dans) (l')?|l')?(onglet 2|(deuxieme|second) onglet)", 'ctrl+2', 'onglet 2'),
        ("(va (a|sur|dans) (l')?|l')?(onglet 3|troisieme onglet)", 'ctrl+3', 'onglet 3'),
        ("(va (a|sur|dans) (l')?|l')?(onglet 4|quatrieme onglet)", 'ctrl+4', 'onglet 4'),
        ("(va (a|sur|dans) (l')?|l')?(onglet 5|cinquieme onglet)", 'ctrl+5', 'onglet 5'),
        ('(va (a|sur|dans) (le )?)?dernier onglet', 'ctrl+9', 'dernier onglet'),
        ('(tout en haut|haut de (la )?page|remonte tout( en haut)?)', 'debut', 'haut de page'),
        ('(tout en bas|bas de (la )?page|descends tout( en bas)?)', 'fin', 'bas de page'),
        ('(ouvre |montre )?(les |mes )?favoris', 'ctrl+maj+o', 'favoris'),
        ("(ferme|enleve) (l'|cet )onglet", 'ctrl+w', "fermer l'onglet"),
    ]),
    (r"^discord", r"", [
        (r"(ouvre |lance )?(la )?recherche( rapide)?|change de (conversation|salon|serveur)", "ctrl+k", "aller à une personne, un salon ou un serveur"),
        (r"(ouvre |montre )?(les |des )?gifs?", "ctrl+g", "choisir un GIF"),
        (r"(ouvre |montre )?(les |des )?emojis?", "ctrl+e", "choisir un emoji"),
        (r"(montre |affiche |ouvre )?(les )?messages? epingles?", "ctrl+p", "messages épinglés"),
        (r"(montre |affiche |cache |enleve )(la liste des |les )membres", "ctrl+u", "liste des membres oui ou non"),
        (r"salon (suivant|d'apres|en dessous)", "alt+bas", "salon suivant"),
        (r"salon (precedent|d'avant|au[- ]dessus)", "alt+haut", "salon précédent"),
        (r"serveur (suivant|d'apres|en dessous)", "ctrl+alt+bas", "serveur suivant"),
        (r"serveur (precedent|d'avant|au[- ]dessus)", "ctrl+alt+haut", "serveur précédent"),
        ('(coupe|remets|active|desactive) mon micro|(mute|demute)[- ]moi', 'ctrl+maj+m', 'son propre micro'),
        ('(coupe|remets) (mon casque|le son de discord)|(mets|enleve)[- ]moi (en )?sourdine|rends[- ]moi sourd', 'ctrl+maj+d', 'son propre casque'),
    ]),
    (r"^explorer$", r"", [
        (r"(cree |fais |ajoute )?(un )?nouveau dossier|cree un dossier", "ctrl+maj+n", "nouveau dossier"),
        (r"(remonte|dossier parent|va au dossier (parent|du dessus))( d'un dossier)?", "alt+haut", "dossier parent"),
        (r"(montre |affiche |ouvre )?(les |ses )?proprietes", "alt+entree", "propriétés du fichier choisi"),
        (r"(dossier d'avant|reviens en arriere|retour)", "alt+gauche", "dossier d'avant"),
        (r"(montre |affiche |cache |enleve )(l'|le volet d')apercu", "alt+p", "volet d'aperçu"),
        ('(renomme|renommer)( le| ce| ca)?( fichier| dossier)?', 'f2', 'renommer'),
        ('(cherche|recherche) (dans )?(ce |le )?dossier', 'ctrl+f', 'chercher dans le dossier'),
    ]),
    (r"^code$|^cursor$", r"", [
        (r"(ouvre |montre )?(la )?palette( de commandes)?", "ctrl+maj+p", "palette de commandes"),
        (r"(ouvre |cherche )(un )?fichier", "ctrl+p", "ouvrir un fichier par son nom"),
        (r"(cherche|recherche) partout", "ctrl+maj+f", "chercher dans tout le projet"),
        (r"(montre |cache |affiche )?(la )?barre (laterale|de gauche)", "ctrl+b", "barre latérale"),
    ]),
    (r"^(notepad|winword|wordpad|onenote|soffice\\.bin)", r"", [
        (r"(mets |passe )?(ca |le texte )?en gras", "ctrl+b", "gras"),
        (r"(mets |passe )?(ca |le texte )?en italique", "ctrl+i", "italique"),
        (r"souligne( ca| le texte)?", "ctrl+u", "souligner"),
        (r"(enregistre|sauvegarde)( ca| le (fichier|document))?", "ctrl+s", "enregistrer"),
        (r"(imprime|imprimer)( ca| le document)?", "ctrl+p", "fenêtre d'impression"),
        (r"(va )?(a|au) (la )?(fin|bout)( du (texte|document))?", "ctrl+fin", "fin du texte"),
        (r"(va )?au debut( du (texte|document))?", "ctrl+debut", "début du texte"),
    ]),
    (r"", r"", [  # partout dans Windows
        (r"(ouvre |montre |affiche )?(l'historique du |mon |le )presse[- ]papiers?", "win+v", "historique du presse-papiers"),
        (r"(montre|affiche) (toutes )?(les|mes) fenetres( ouvertes)?|vue des taches", "win+tab", "toutes les fenêtres"),
        (r"(ouvre |fais )?(une )?capture (d'une |de )?(zone|partie)( de l'ecran)?", "win+maj+s", "capturer une zone"),
        (r"(ouvre |montre |affiche )(les |mes )?notifications?", "win+n", "notifications de Windows"),
        (r"(ouvre |montre |affiche )?(les )?(reglages|parametres) rapides", "win+a", "réglages rapides"),
        (r"(ouvre |montre )?(le )?menu demarrer", "win", "menu Démarrer"),
        (r"(copie|copier)( ca| la selection)?", "ctrl+c", "copier"),
        (r"(refais|retablis)( ca| la derniere action)", "ctrl+y", "rétablir"),
        ('(colle|coller)( ca)?', 'ctrl+v', 'coller'),
        ('(coupe|couper) (ca|la selection|le texte)', 'ctrl+x', 'couper'),
        ("(ouvre |montre )?(les |mes )(fichiers|dossiers)|ouvre l'explorateur", 'win+e', 'fichiers'),
        ('(ouvre )?(les )?(parametres|reglages) (de )?windows', 'win+i', 'réglages de Windows'),
        ('(cree |ouvre |fais )?(un )?nouveau bureau( virtuel)?', 'ctrl+win+d', 'nouveau bureau virtuel'),
        ("bureau (suivant|d'apres|de droite)", 'ctrl+win+droite', 'bureau virtuel suivant'),
        ("bureau (precedent|d'avant|de gauche)", 'ctrl+win+gauche', 'bureau virtuel précédent'),
        ("(change le mode d'affichage|duplique (l'|mon )ecran|etends (l'|mon )ecran|projette)( .*)?", 'win+p', 'mode des deux écrans'),
        ("(connecte (un|mon) (casque|ecran|appareil)|caste( l'ecran)?)", 'win+k', 'connecter un appareil sans fil'),
        ('(mets |cale )?(la fenetre )?(en haut|dans la moitie haute)', 'win+haut', 'fenêtre en haut'),
        ('(appuie sur |fais )?entree|rentrer?|valide', 'entree', 'Entrée'),
        (r"(enleve|quitte|ferme) (le |ce )(menu|popup|truc ouvert)|echappe?", "echap", "fermer un menu"),
    ]),
]
APPLIS = [(re.compile(p), re.compile(t), [(re.compile(m), k, d) for m, k, d in l]) for p, t, l in APPLIS]
TOUCHES = {k for _, _, l in APPLIS for _, k, _ in l}


def _pour(ecran):
    p, t = plat(getattr(ecran, "proc", "")), plat(getattr(ecran, "titre", ""))
    return [l for a, b, l in APPLIS if a.search(p) and b.search(t)]


def trouver(phrase, ecran):
    p = plat(phrase).strip(" .!?,…")
    return next(([f"TOUCHE {k}"] for l in _pour(ecran) for m, k, _ in l if m.fullmatch(p)), None)


def fiche(ecran):
    """« TOUCHE ctrl+g choisir un GIF ; … »"""
    return " ; ".join(f"TOUCHE {k} : {d}" for l in _pour(ecran) for _, k, d in l)


def personnelles(phrase):
    """Les ordres d'une commande de commandes.json, relu à chaque fois : pas besoin de relancer l'app après une modification."""
    try:
        with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "commandes.json"), encoding="utf-8") as f:
            l = json.load(f)
        p = re.sub(r"^(?:(?:active|lance|mets|passe|passe en|mets[- ]toi en|le)\s+)+", "", plat(phrase).strip(" .!?,…"))
        return next((list(c["ordres"]) for c in l if p in [plat(x) for x in c["phrases"]]), None)
    except (OSError, ValueError, KeyError, TypeError) as e:
        print("commandes.json illisible :", str(e)[:100], flush=True)
        return None


# --- apprises à la voix : « quand je dis bagarre, ouvre Steam et Discord » ---
APPRISES = os.path.join(os.path.dirname(os.path.abspath(__file__)), "mes_commandes.json")
_LECON = re.compile(r"(?:retiens(?: que)?[ ,:]*|apprends(?: que)?[ ,:]*)?(?:quand|si) je (?:te )?dis\s+[«\"]?\s*(?P<p>.{2,50}?)\s*[»\"]?(?:\s*[,:]\s*(?:alors )?(?:tu |je veux que tu )?|\s+(?:alors )?(?:tu |je veux que tu ))(?P<o>.{4,300})", re.I)
_OUBLI = re.compile(r"(?:oublie|supprime|enleve) (?:la |ma )?commande (?P<p>.+)")
_cle = lambda t: plat(t).strip(" .!?,…«»\"")


def _lire():
    try:
        with open(APPRISES, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def _ecrire(d):
    with open(APPRISES + ".tmp", "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False, indent=2)
    os.replace(APPRISES + ".tmp", APPRISES)


def apprendre(phrase):
    """La réponse à dire si la personne enseigne, liste ou retire une commande ; sinon None."""
    p = phrase.strip()
    m = _LECON.fullmatch(p)
    if m and not re.match(r"(?:n[e']|as |es |comprends|fais pas|reponds pas)", plat(m["o"])):
        ordre = m["o"].strip(" .!?")
        _ecrire({**_lire(), _cle(m["p"]): ordre})
        return f"C'est retenu : quand tu dis « {_cle(m['p'])} », je fais « {ordre[:80]} »."
    m = _OUBLI.fullmatch(_cle(p))
    if m:
        d = _lire()
        if d.pop(m["p"], None) is None:
            return f"Je n'ai pas de commande « {m['p']} »."
        _ecrire(d)
        return f"C'est oublié, « {m['p']} » ne fait plus rien."
    if re.fullmatch(r"(?:liste |c'est quoi |quelles sont |dis[- ]moi )?mes commandes(?: a moi)?", _cle(p)):
        return "Tes commandes : " + ", ".join(list(_lire())[:12]) + "." if _lire() else "Tu ne m'as encore rien appris. Dis par exemple : quand je dis bagarre, ouvre Steam et Discord."
    if re.fullmatch(r"(?:qu'est[- ]ce que tu (?:sais|peux) faire|tu (?:sais|peux) faire quoi|aide)", _cle(p)):
        return "J'ouvre tes applis et tes sites, je clique, j'écris, je cherche, je règle le son et je range tes fenêtres. Apprends-moi les tiennes : quand je dis bagarre, ouvre Steam."
    return None


def apprise(phrase):
    """La demande que cette phrase remplace. Elle passe ensuite par le chemin normal, avec les mêmes garde-fous."""
    return _lire().get(_cle(phrase))
