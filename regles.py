"""Lecture des ordres du modèle et garde-fous. Rien ici ne dépend de Windows : tout se teste à sec."""
import re
import unicodedata
from urllib.parse import urlparse

ORDRE = re.compile(r"^(DIS|MENU|CLIC|DOUBLE|DROIT|VISE|[EÉ]CRIS|DICTE|TOUCHE|D[EÉ]FILE|OUVRE|VA|REGARDE|VOIS|CHERCHE|VID[EÉ]O|VOLUME|LUMINOSIT[EÉ]|FEN[EÊ]TRE|CAPTURE|MINUTEUR|NOTE|COPIE|INFO|PAGE|PC|HEURE)\b[ :]*(.*)$")
FAIRE, CONFIRMER, REFUSER, ABSENT = "faire", "confirmer", "refuser", "absent"

NOM = r"cl(?:au|o|ô|aou)d[eo]?s?|cloud[es]?|clos|close|glaude|klaude|sky[ -]?dive"
REVEIL = re.compile(rf"\b(?:{NOM})\b", re.I)
INTERPELLATION = re.compile(r"^(?:(?:dis|hey|he|eh|salut|bonjour|coucou|ok|okay|oui|ouais|alors|bon|euh+|du coup|vas-y|allez|allo)\b[\s,.!?…-]*)*$")
STOP = re.compile(r"\b(stop|arrete|annule|tais[- ]toi|ta gueule|chut|laisse tomber)\b")
OUI = re.compile(r"\b(oui|ouais|ouep|vas[- ]y|ok|okay|d'accord|confirme|go|c'est bon)\b")
NON = re.compile(r"\b(non|nan|pas|stop|annule|arrete|laisse)\b")

ARGENT = re.compile(r"\b(payer|paiement|pay|pay now|acheter|achat|buy|passer (la )?commande|commander|checkout|place order|"
                    r"virement|transferer|transfer|faire un don|donate|deposer|miser|bet|souscrire)\b")
SENSIBLE = re.compile(r"\b(envoyer|envoi|send|publier|publish|poster|post|tweeter|repondre|reply|partager|share|"
                      r"supprimer|suppr|delete|effacer|vider|remove|retirer|desinstaller|uninstall|installer|install|"
                      r"confirmer|confirm|valider|soumettre|submit|accepter|accept|autoriser|allow|appeler|call|"
                      r"deconnecter|deconnexion|log ?out|sign ?out|quitter|s'abonner|subscribe|bloquer|bannir|signaler|"
                      r"telecharger|download|formater|reinitialiser|reset|enregistrer|save|creer un compte|s'inscrire|sign ?up)\b")
# Ce que la personne a demandé de faire elle-même : on va au bout sans reposer la question.
FINIR = re.compile(r"\b(ecri\w*|envo\w+|repon\w*|dis[- ](?!moi)|dire|demand\w*|tap\w*|marqu\w*|met\w*|cherch\w*|recherch\w*|trouv\w*|va|vas|aller|ouvr\w*|lanc\w*|rejoin\w*|valid\w*|entree|rentr\w*|"
                   r"renomm\w*|cree\w*|ajout\w*|appel\w*|tradui\w*|coll\w*|coup\w*|appui\w*|post\w*|publi\w*|connect\w*|jou\w*)")
DEMANDES = [(re.compile(a), re.compile(r"\b(" + b + ")")) for a, b in (
    (r"envo|send|repon|reply", r"envo|repon|ecri|dis |dire|demand|message"), (r"publi|post|tweet|partag|share", "publi|post|tweet|partag"), (r"valid|confirm|soumet|submit", "valid|confirm|soumet"),
    (r"enregistr|save", "enregistr|sauv"), (r"telecharg|download", "telecharg"), (r"appel|call", "appel"), (r"accept", "accept"), (r"quitt", "quitt"), (r"abonn|subscribe", "abonn"))]
MDP = re.compile(r"\b(mot de passe|password|passwort|code (secret|pin)|2fa|authenticator)\b")
RECHERCHE = re.compile(r"\b(recherch\w*|search|adresse|address|url|filtrer?|find|trouver)\b")
PROTEGES = {"windowsterminal", "powershell", "pwsh", "cmd", "conhost", "regedit", "mmc", "taskmgr", "sechealthui", "seccenter", "malwarebytes", "exodus", "ledger live"}
ROBOT = re.compile(r"pas un robot|not a robot|captcha|verify (you are|that you)|verifie[rz]? que vous etes humain")
# Jeux à anti-triche : un clic ou une touche envoyés par un programme peuvent valoir un bannissement.
JEUX = re.compile(r"marvel|valorant|fortnite|league ?of|leagueclient|^cs2|^cod|callofduty|r5apex|overwatch|rainbowsix|rustclient|eldenring|pubg|tslgame|brawlhalla|robloxplayer|genshin|osu!")
PROGRAMME = re.compile(r"\.(exe|bat|cmd|ps1|vbs|js|msi|lnk|scr|reg|jar|py)\b")
SANS_RISQUE = {"DIS", "REGARDE", "VA", "VOIS", "VOLUME", "LUMINOSITE", "CAPTURE", "MINUTEUR", "NOTE", "COPIE", "INFO", "PAGE", "HEURE"}
SUR_LA_FENETRE = {"CLIC", "MENU", "DOUBLE", "DROIT", "VISE", "ECRIS", "DICTE", "TOUCHE", "DEFILE"}
MEDIAS = {"lecture", "suivant", "precedent", "son_plus", "son_moins", "muet"}
TOUCHES_LIBRES = {"echap", "tab", "espace", "haut", "bas", "gauche", "droite", "page_haut", "page_bas", "debut", "fin", "f5", "f11",
                  "lecture", "suivant", "precedent", "son_plus", "son_moins", "muet",
                  "ctrl+l", "ctrl+t", "ctrl+f", "ctrl+z", "ctrl+y", "ctrl+a", "ctrl+c", "ctrl+tab", "ctrl+maj+tab", "ctrl+maj+t", "alt+gauche", "alt+droite",
                  "ctrl+k", "ctrl+maj+m", "ctrl+maj+d", "ctrl+maj+n", "ctrl+o", "f2", "ctrl+plus", "ctrl+moins", "ctrl+0", "ctrl+n", "maj+tab", "l", "j", "c", "f", "i", "maj+n", "ctrl+h", "ctrl+j", "ctrl+d", "ctrl+g", "ctrl+e", "ctrl+p", "ctrl+u", "ctrl+b", "ctrl+maj+p", "ctrl+maj+f",
                  "alt+haut", "alt+bas", "ctrl+alt+haut", "ctrl+alt+bas", "alt+entree", "alt+p", "win", "win+v", "win+tab", "win+maj+s", "win+n", "win+a",
                  "k", "m", "win+e", "win+i", "win+d", "win+p", "win+k", "win+gauche", "win+droite", "win+haut", "win+bas", "ctrl+win+d", "ctrl+win+gauche", "ctrl+win+droite", "ctrl+r", "ctrl+i", "ctrl+maj+tab", "ctrl+fin", "ctrl+debut", "ctrl+maj+o",
                  *(str(i) for i in range(10)), *(f"ctrl+{i}" for i in range(1, 10))}
TOUCHES_CONFIRMEES = {"entree", "suppr", "retour", "ctrl+w", "ctrl+s", "ctrl+v", "ctrl+x"}


def plat(s):
    s = unicodedata.normalize("NFD", s.lower().replace("’", "'"))
    return "".join(c for c in s if unicodedata.category(c) != "Mn")


def lire_ordre(ligne):
    """Une ligne du modèle -> (verbe, argument). Une ligne sans verbe est une phrase à dire."""
    ligne = ligne.strip().strip("`").strip()
    if not ligne:
        return None
    m = ORDRE.match(ligne)
    return (m[1].replace("É", "E").replace("Ê", "E"), m[2].strip()) if m else ("DIS", ligne)


def adresse(texte, en_conversation):
    """None si ignorée, chaîne vide pour le seul appel, sinon demande sans l'interpellation."""
    texte = texte.strip()
    for m in REVEIL.finditer(texte):
        debut, fin = texte[:m.start()], texte[m.end():]
        if INTERPELLATION.fullmatch(plat(debut)):
            suite = fin.lstrip(" \t,.!?…:-")
            return "" if re.fullmatch(r"(?:euh+|heu+)?[\s,.!?…]*", suite, re.I) else suite
        if re.search(r"\b(?:dicte|ecris|tape|note|cherche|traduis)\b", plat(debut)):
            break
        if not fin.strip(" \t,.!?…") and not re.search(r"\b(?:ouvre|lance|appelle|sur|de|a)\s+$", plat(debut)):
            return debut.rstrip(" \t,.!?…")
    return texte if en_conversation and texte else None


def est_stop(texte):
    return len(texte.split()) <= 5 and bool(STOP.search(plat(texte)))


def reponse_oui_non(texte):
    t = plat(texte)
    if NON.search(t):
        return False
    return True if OUI.search(t) else None


MA_CAMERA = re.compile(r"^(turn (on|off) camera|(des)?activer la camera)$")
COUPER = re.compile(r"\b(desactiv\w*|coup\w*|etein\w*|enlev\w*|arret\w*|retir\w*|cach\w*|masqu\w*|vir\w*)\b")


def ma_camera(nom, parole):
    """Le bouton de sa propre caméra : jamais pour celle d'un autre, ni pour faire l'inverse de ce qui est demandé."""
    m, p = MA_CAMERA.match(plat(nom)), plat(parole)
    if not m:
        if plat(nom) in ("mute", "unmute") and re.search(r"\bmut\w*[- ](?:le|la|les)(?: de (?:mon|ton) cote| pour moi)?\W*$", p):
            return "c'est le bouton de son propre micro ; pour quelqu'un d'autre, il faut son pseudo"
        return None
    if re.search(r"\b(?:cam|camera|webcam|video)s? (?:de |d'|a )(?!moi\b)", p):
        return "c'est le bouton de sa propre caméra, pas celle de l'autre personne"
    allume = nom.lower().startswith(("turn on", "activer"))
    if bool(COUPER.search(p)) == allume:
        return "sa propre caméra est déjà éteinte" if allume else "sa propre caméra est déjà allumée"
    return None


def demande(nom, parole):
    """Vrai si chaque mot sensible du bouton correspond à ce que la personne vient de demander. Supprimer, installer ou autoriser n'y sont jamais."""
    p = plat(parole)
    return all(any(a.match(m[0]) and b.search(p) for a, b in DEMANDES) for m in SENSIBLE.finditer(nom))


def _cite(nom, parole):
    """Vrai si la personne a elle-même nommé la cible."""
    mots = [m for m in re.findall(r"[a-z0-9]{3,}", plat(nom)) if m not in {"www", "com", "http", "https", "org", "net"}]
    p = plat(parole)
    colle = re.sub(r"[^a-z0-9]", "", p)
    return any(m in p or m in colle for m in mots)


def juger(verbe, arg, ecran, parole, dernier_champ):
    """-> (décision, raison à dire). `ecran` a .proc et .element(n) ; `dernier_champ` est le nom du champ rempli juste avant."""
    if verbe in SANS_RISQUE or (verbe == "TOUCHE" and arg in MEDIAS):
        return FAIRE, ""
    if verbe in ("CHERCHE", "VIDEO"):
        # Une page ne doit pas pouvoir faire partir un texte que la personne n'a pas demandé.
        mots = arg.rpartition("|")[2].strip()
        return (FAIRE, "") if _cite(mots, parole) or len(mots) < 4 else (CONFIRMER, f"Je cherche « {mots[:60]} » ?")
    if verbe == "PC":
        return (FAIRE, "") if plat(arg).startswith(("verrou", "annul")) else (CONFIRMER, f"Je mets le PC en {arg} ?" if "veille" in arg else "J'éteins le PC ?" if "tei" in plat(arg) else "Je redémarre le PC ?")
    if verbe == "FENETRE":
        action, _, titre = plat(arg).partition(" ")
        if not action.startswith("ferm") or (re.search(r"\b(ferme|quitte)", plat(parole)) and (not titre or _cite(titre, parole)) and (titre or ecran.proc.lower() not in PROTEGES)):
            return FAIRE, ""
        return CONFIRMER, f"Je ferme {titre or ecran.proc} ?"
    if verbe == "OUVRE":
        if re.match(r"https?://", arg) or re.match(r"[\w-]+(\.[\w-]+)+(/|$)", arg):
            hote = urlparse(arg if "://" in arg else "https://" + arg).hostname or ""
            coeur = hote.split(".")[-2] if hote.count(".") else hote
            return (FAIRE, "") if _cite(coeur, parole) else (CONFIRMER, f"J'ouvre le site {hote} ?")
        return (FAIRE, "") if _cite(arg, parole) else (CONFIRMER, f"J'ouvre {arg} ?")
    proc, titre = ecran.proc.lower(), plat(getattr(ecran, "titre", ""))
    if verbe in SUR_LA_FENETRE and JEUX.search(proc):
        return REFUSER, "Je ne touche pas à ton jeu, l'anti-triche pourrait te bannir."
    if verbe == "DEFILE":
        return FAIRE, ""
    if proc in PROTEGES or titre.startswith(("securite windows", "windows security")):
        return REFUSER, "Je ne touche pas à cette fenêtre, c'est trop sensible."
    if verbe == "TOUCHE":
        if arg in TOUCHES_LIBRES or (arg == "ctrl+w" and re.search(r"\bferme", plat(parole))):
            return FAIRE, ""
        if arg == "entree" and dernier_champ is not None and RECHERCHE.search(plat(dernier_champ)):
            return FAIRE, ""
        visibles = getattr(ecran, "elements", [])
        if arg == "entree" and any(e.type == "Button" and ARGENT.match(plat(e.nom)) for e in visibles):
            return REFUSER, "Il y a un paiement à l'écran, je te laisse appuyer."
        if arg in ("entree", "retour", "ctrl+v", "ctrl+x") and FINIR.search(plat(parole)) and not any(e.secret for e in visibles):
            return FAIRE, ""
        if arg == "ctrl+s" and re.search(r"\b(enregistr|sauv)", plat(parole)):
            return FAIRE, ""
        if arg in TOUCHES_CONFIRMEES:
            return CONFIRMER, {"entree": "J'appuie sur Entrée ?", "ctrl+w": "Je ferme l'onglet ?"}.get(arg, f"Je fais {arg.replace('+', ' ')} ?")
        return REFUSER, "Je n'ai pas le droit d'utiliser cette touche."
    # Une fenêtre lue par l'image ne signale pas ses champs secrets : au moindre « mot de passe » affiché, on n'écrit rien.
    if verbe in ("DICTE", "ECRIS") and getattr(ecran, "par_image", False) and any(MDP.search(plat(e.nom)) for e in ecran.elements):
        return REFUSER, "Il y a un mot de passe sur cet écran, je te laisse écrire."
    if verbe == "DICTE":
        return FAIRE, ""
    if verbe == "VISE":
        nom = plat(arg.partition("|")[2])
        if ARGENT.search(nom):
            return REFUSER, "Pour l'argent, je te laisse cliquer."
        if ROBOT.search(nom):
            return REFUSER, "Ce test-là, c'est à toi de le passer."
        return (CONFIRMER, f"Je clique sur {nom.strip()[:40] or 'cet endroit'} ?") if not nom.strip() or not demande(nom, parole) else (FAIRE, "")
    e = ecran.element(arg)
    if e is None:
        return ABSENT, "ce numéro n'est pas à l'écran"
    if verbe == "ECRIS":
        return (REFUSER, "Les mots de passe, c'est toi qui les tapes.") if e.secret else (FAIRE, "")
    if verbe == "CLIC" and getattr(e, "type", "") == "Button" and (raison := ma_camera(e.nom, parole)):
        return ABSENT, raison
    nom = plat(e.nom)
    if ARGENT.search(nom):
        return REFUSER, "Pour l'argent, je te laisse cliquer."
    if ROBOT.search(nom):
        return REFUSER, "Ce test-là, c'est à toi de le passer."
    if verbe == "DROIT":
        return FAIRE, ""
    if titre in ("parametres", "settings") and getattr(e, "type", "") in ("Button", "CheckBox", "Slider", "ComboBox") and not _cite(e.nom, parole):
        return CONFIRMER, f"Dans les réglages, je change {e.nom[:40]} ?"
    if not demande(nom, parole) or PROGRAMME.search(nom):
        return CONFIRMER, f"Je clique sur {e.nom[:40]} ?"
    return FAIRE, ""
