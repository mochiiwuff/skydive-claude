"""Trouver ce que la personne nomme : un élément de l'écran, une fenêtre ouverte. Sans modèle, donc instantané."""
import re
import unicodedata
from difflib import SequenceMatcher

from regles import JEUX, plat

# Beaucoup d'applis sont en anglais alors qu'on leur parle français.
ANGLAIS = {
    "micro": "mute|unmute", "muet": "mute|unmute", "casque": "deafen|undeafen", "sourdine": "deafen|undeafen", "camera": "camera", "cam": "camera", "parametres": "settings", "reglages": "settings",
    "options": "settings|options", "messages prives": "direct messages", "mp": "direct messages", "dm": "direct messages", "recherche": "search", "rechercher": "search", "accueil": "home", "retour": "back|go back",
    "suivant": "next", "precedent": "previous", "fermer": "close", "annuler": "cancel", "partage d'ecran": "share your screen|screen share|stop streaming", "partage": "share", "membres": "members", "amis": "friends",
    "salons": "channels", "profil": "profile", "bibliotheque": "library", "boutique": "shop|store", "magasin": "store", "jouer": "play", "jeu": "jouer|play", "partie": "jouer|play", "jeux": "games", "lecture": "play", "pause": "pause", "plein ecran": "full screen",
    "telechargements": "downloads", "nouveau": "new", "fichier": "file", "edition": "edit", "affichage": "view", "aide": "help", "abonnements": "subscriptions", "historique": "history", "notifications": "notifications|inbox",
    "raccrocher": "disconnect|leave call|end call|quitter l'appel", "commentaires": "comments", "discussion": "chat", "communaute": "community", "favoris": "bookmarks|favorites", "deconnecter": "disconnect",
}
GENRES = {"bouton": {"Button", "SplitButton"}, "onglet": {"TabItem"}, "lien": {"Hyperlink"}, "champ": {"Edit", "ComboBox"}, "case": {"CheckBox"}, "menu": {"MenuItem", "Button"}}
PETITS = re.compile(r"^(?:(?:sur|dans|a|au|aux|le|la|les|un|une|de|du|des|mon|ma|mes|ce|cette|qui s'appelle|marque|ecrit|ou il y a (?:marque|ecrit))\s+|[ld]')+")
NAVIGATEURS = {"chrome", "msedge", "firefox", "librewolf", "brave", "opera", "vivaldi", "duckduckgo"}


def cle(s):
    """Écriture phonétique grossière, à la française : « Duc du Gros » et « DuckDuckGo » deviennent proches."""
    s = re.sub(r"[^a-z]", "", plat(s))
    for a, b in ((r"ph", "f"), (r"[cs]h", "S"), (r"qu|ck|c(?![eiy])|q", "k"), (r"c", "s"), (r"eau|au", "o"), (r"ou|oo|u", "u"), (r"ai|ei|ea|ee|y", "i"), (r"[ae]n|[ae]m|on|om", "N"),
                 (r"w", "v"), (r"z", "s"), (r"g", "k"), (r"b", "p"), (r"d", "t"), (r"h", ""), (r"[tsxepk]$", ""), (r"(.)\1+", r"\1")):
        s = re.sub(a, b, s)
    return s


def proche(a, b):
    a, b = cle(a), cle(b)
    return SequenceMatcher(None, a, b, autojunk=False).ratio() if min(len(a), len(b)) >= 3 and abs(len(a) - len(b)) <= 3 else 0.0


def _note(dit, nom):
    """Ressemblance entre ce qui est dit et le nom affiché, de 0 à 1."""
    if dit == nom:
        return 1.0
    md, mn = re.findall(r"[\w#&+!]+", dit), re.findall(r"[\w#&+!]+", nom)
    if not md or not mn:
        return 0.0
    if md == mn:
        return 0.99
    if mn[:len(md)] == md:
        return 0.93 - 0.02 * min(8, len(mn) - len(md))
    if set(md) <= set(mn):
        return 0.86 - 0.02 * min(8, len(mn) - len(md))
    r = proche(dit, nom)
    return 0.85 * r if r >= 0.84 else 0.0


HABITUELS = re.compile(r"\b(mute|unmute|deafen|undeafen|camera|screen|settings|disconnect|search|gif|emoji|sticker|gift|message|messages|channel|server|video|activit\w*|details?|options|close|"
                       r"minimize|maximize|back|forward|threads?|pinned|members?|inbox|help|friends|nitro|shop|quests?|apps?|invite|create|add|edit|event|browse|show|hide|chat|voice|noise|call|"
                       r"unread|mentions?|new|more|open|soundboard|stream\w*|profile|play|pause|full|pop|volume|connected|live|reply|react\w*|send|upload|online|offline|discover|download|update)\b")


def _pseudo(e):
    """« ! Élio, Deafened » -> « Élio ». Les lettres fantaisie redeviennent normales."""
    return re.sub(r"^\W+|\W+$", "", re.split(r",| [—–-] ", unicodedata.normalize("NFKC", e.nom), maxsplit=1)[0])


def personnes(nom, elements):
    """Les endroits où cette personne apparaît. « Hélio » trouve « Élio » : à l'oral, c'est pareil."""
    n = plat(nom).strip(" .!?")
    l = [(e, plat(_pseudo(e))) for e in elements if e.id >= 0 and e.type in ("Button", "ListItem", "Hyperlink", "Texte") and len(e.nom) < 80]
    exact = [e for e, p in l if p == n]
    if exact:
        return exact
    notes = [(max([proche(n, p), *([0.95] if n in p.split() else [])]), p, e) for e, p in l if not HABITUELS.search(p)]
    haut = max((x[0] for x in notes), default=0)
    pres = [x for x in notes if x[0] == haut]
    # Deux pseudos qui se valent : on ne choisit pas au hasard.
    return [x[2] for x in pres] if haut >= 0.74 and len({x[1] for x in pres}) == 1 else []


def pseudos(elements):
    """Les pseudos affichés, soufflés à l'écoute pour qu'elle les écrive comme il faut."""
    l = [_pseudo(e) for e in elements if e.id >= 0 and e.type in ("Button", "ListItem")]
    return list(dict.fromkeys(p for p in l if 2 < len(p) <= 20 and len(p.split()) <= 2 and re.search(r"[^\W\d_]{2}", p) and not HABITUELS.search(plat(p))))[:25]


MESSAGE = re.compile(r"\b(message|messagerie|ecrire|ecrivez|repondre|reply|chat|commentaire|comment|write|type a)\b")
CHERCHER = re.compile(r"\b(recherch\w*|search|find|trouver|que voulez-vous ecouter|what do you want to play)\b")


def champ(elements, motif):
    """Le champ de saisie de ce genre s'il n'y en a qu'un, sinon None."""
    l = [e for e in elements if e.id >= 0 and e.type in ("Edit", "ComboBox") and not e.secret and motif.search(plat(e.nom))]
    return l[0] if len(l) == 1 else None


def element(dit, elements, genre=None, devant=""):
    """L'élément nommé, ou None si rien ne colle ou si plusieurs se valent (le modèle tranchera)."""
    dit = PETITS.sub("", plat(dit).strip(" .!?\"'«»"))
    m = re.match(r"(bouton|onglet|lien|champ|case|menu)\s+(.+)", dit)
    if m:
        genre, dit = m[1], PETITS.sub("", m[2]).strip(" \"'«»")
    # « les réglages de Discord » quand Discord est devant.
    dit = re.sub(r" (?:de |d'|du |sur |dans )(?:l'appli |cette appli|" + (re.escape(plat(devant)) if devant else "discord|steam|spotify|youtube|chrome") + r")$", "", dit)
    court = PETITS.sub("", re.sub(r"^(salon|serveur|conversation|discussion|messages?|chaine|playlist|dossier|fichier|section|rubrique|categorie|page|jeu)( vocal| textuel)?( avec| de| du| d')? ", "", dit)) or dit
    if len(dit) < 2:
        return None
    formes = [dit, *(ANGLAIS[dit].split("|") if dit in ANGLAIS else []), *([court] if court != dit and len(court) > 2 else [])]
    notes = []
    for e in elements:
        if e.id < 0 or not e.nom or (genre and e.type not in GENRES[genre] and e.type != "Texte"):
            continue
        n = plat(e.nom)
        notes.append((max(_note(f, n) - (0.01 if i else 0) for i, f in enumerate(formes)), n, e))
    notes = [x for x in notes if x[0] >= 0.68]
    if not notes:
        return None
    haut = max(x[0] for x in notes)
    pres = [x for x in notes if x[0] >= haut - 0.03]
    court = min(pres, key=lambda x: len(x[1]))
    # « Rainbow Six Siege » et « Rainbow Six Siege - Test » : le plus court. Sinon, deux candidats se valent.
    return court[2] if all(x[1].startswith(court[1]) for x in pres) else None


DUREE = re.compile(r"\b\d+ (?:heures?|minutes?|secondes?|hours?|minutes?|seconds?)\b|\b\d{1,2}:\d{2}\b", re.I)
RANGS = {"premier": 1, "premiere": 1, "deuxieme": 2, "seconde": 2, "second": 2, "troisieme": 3, "quatrieme": 4, "cinquieme": 5, "sixieme": 6, "septieme": 7, "huitieme": 8, "derniere": -1, "dernier": -1, "avant-derniere": -2}
FICHIER = re.compile(r"\.(?P<x>[a-z0-9]{2,5})$", re.I)
SORTES = {"video": "mp4 mkv mov avi webm", "photo": "jpg jpeg png webp heic gif", "image": "jpg jpeg png webp gif", "musique": "mp3 wav flac m4a ogg", "document": "pdf doc docx odt txt", "pdf": "pdf", "fichier": ""}


def videos(elements):
    """Les vidéos d'une page, dans l'ordre : liens dont le nom contient une durée. La vignette et le titre d'une même vidéo comptent une fois."""
    vues, l = set(), []
    for e in elements:
        titre = DUREE.sub("", e.nom).strip(" -–:,")
        if e.id >= 0 and e.type in ("Hyperlink", "ListItem") and len(titre) > 5 and DUREE.search(e.nom) and plat(titre)[:30] not in vues:
            vues.add(plat(titre)[:30])
            l.append(e)
    return l


def rang(dit, elements):
    """« la deuxième vidéo », « le dernier fichier », ou « la vidéo » quand il n'y en a qu'une."""
    m = re.fullmatch(r"(?:sur )?(?:la |le |l'|une |ma |mon )?(?:(?P<r>" + "|".join(RANGS) + r") )?(?P<s>videos?|photos?|images?|fichiers?|musiques?|documents?|pdf)?(?: ?(?P<r2>" + "|".join(RANGS) + r"))?", plat(dit).strip(" .!?"))
    if not m or not (m["s"] or m["r"] or m["r2"]):
        return None
    if not m["s"]:  # « mets la dernière » : des vidéos à l'écran, sinon des fichiers
        l, r = videos(elements), RANGS[m["r"] or m["r2"]]
        l = l if len(l) > 1 else [e for e in elements if e.id >= 0 and e.type == "ListItem" and FICHIER.search(e.nom)]
        return l[r - 1 if r > 0 else r] if len(l) >= max(2, abs(r)) else None
    sorte, r = m["s"].rstrip("s"), RANGS.get(m["r"] or m["r2"] or "")
    fichiers = [e for e in elements if e.id >= 0 and e.type == "ListItem" and FICHIER.search(e.nom)]
    l = [e for e in fichiers if not SORTES[sorte] or FICHIER.search(e.nom)["x"].lower() in SORTES[sorte].split()] or (videos(elements) if sorte == "video" else [])
    if r is None:
        return l[0] if len(l) == 1 else None
    return l[r - 1 if r > 0 else r] if len(l) >= abs(r) else None


def fenetre(dit, fenetres):
    """La fenêtre ouverte que la personne nomme. `fenetres` va de la plus haute à la plus basse."""
    dit = PETITS.sub("", plat(dit).strip(" .!?"))
    grandes = [f for f in fenetres if not f.fille] or fenetres
    if re.fullmatch(r"(jeu|partie|game)", dit):
        return next((f for f in grandes if JEUX.search(f.proc.lower())), None)
    if re.fullmatch(r"(navigateur|internet|page web|page internet)", dit):
        return next((f for f in grandes if f.proc.lower() in NAVIGATEURS), None)
    if re.fullmatch(r"(fichiers?|dossiers?|explorateur.*)", dit):
        return next((f for f in grandes if f.proc.lower() == "explorer"), None)
    if re.fullmatch(r"(precedente?|fenetre d'avant|(appli\w*|app|fenetre|page|truc) (d'avant|precedente?)|avant|ou j'etais|ce que je faisais)", dit):
        return next((f for f in grandes[1:] if not f.reduite), None)
    mieux, qui = 0.0, None
    colle = re.sub(r"[^a-z0-9]", "", dit)
    for f in grandes:
        p, t = re.sub(r"[^a-z0-9]", "", plat(f.proc)), plat(f.titre)
        n = 0.0
        if len(colle) > 2 and (colle == p or (len(colle) > 3 and colle in p) or (len(p) > 3 and p in colle)):
            n = 1.0
        elif re.search(rf"(^|[-–—:|] )[^-–—|]*{re.escape(dit)}\s*$", t):
            n = 0.95  # « … - Google Chrome », « … - YouTube »
        elif len(dit) > 2 and re.search(rf"\b{re.escape(dit)}\b", t):
            n = 0.85
        elif max(proche(dit, f.proc), proche(dit, f.titre)) >= 0.82:
            n = 0.75
        if n > mieux:
            mieux, qui = n, f
    return qui
