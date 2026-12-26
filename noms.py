"""Noms d'applis et de sites : vocabulaire soufflé à Whisper, puis correction de ce qui a été mal entendu."""
import glob
import os
import re
from difflib import SequenceMatcher

from regles import plat
from viser import cle

SITES = ["YouTube", "TikTok", "Twitch", "Netflix", "Google", "Instagram", "Twitter", "WhatsApp", "Gmail", "Spotify", "Reddit", "Amazon", "Pinterest", "Snapchat"]
DOMAINES = {"gmail": "mail.google.com", "whatsapp": "web.whatsapp.com", "twitter": "x.com", "twitch": "www.twitch.tv", "amazon": "www.amazon.fr",
            "github": "github.com", "chatgpt": "chatgpt.com", "linkedin": "www.linkedin.com", "facebook": "www.facebook.com", "disney plus": "www.disneyplus.com", "disney+": "www.disneyplus.com",
            "prime video": "www.primevideo.com", "crunchyroll": "www.crunchyroll.com", "deezer": "www.deezer.com", "soundcloud": "soundcloud.com", "google drive": "drive.google.com", "drive": "drive.google.com",
            "google maps": "www.google.com/maps", "maps": "www.google.com/maps", "google traduction": "translate.google.com", "google docs": "docs.google.com", "google photos": "photos.google.com", "youtube music": "music.youtube.com",
            "youtube studio": "studio.youtube.com", "leboncoin": "www.leboncoin.fr", "le bon coin": "www.leboncoin.fr", "vinted": "www.vinted.fr", "wikipedia": "fr.wikipedia.org", "canva": "www.canva.com", "kick": "kick.com",
            "hugging face": "huggingface.co", "stack overflow": "stackoverflow.com", "allocine": "www.allocine.fr", "outlook": "outlook.live.com", "kahoot": "kahoot.it", "pronote": "www.index-education.com", "speedtest": "www.speedtest.net"}


SURNOMS = {"vs code": "visual studio code", "vscode": "visual studio code", "explorateur": "explorateur de fichiers", "fichiers": "explorateur de fichiers", "task manager": "gestionnaire des taches",
           "gestionnaire de taches": "gestionnaire des taches", "valo": "valorant", "lol": "league of legends", "c4d": "maxon cinema 4d", "cinema 4d": "maxon cinema 4d", "ae": "adobe after effects", "after": "adobe after effects",
           "rivals": "marvel rivals", "marvel": "marvel rivals", "cmd": "invite de commandes", "powershell": "terminal", "power point": "powerpoint", "obs": "obs studio", "epic": "epic games launcher",
           "epic games": "epic games launcher", "riot": "client riot", "riot games": "client riot", "notepad": "bloc-notes", "bloc note": "bloc-notes", "bloc-note": "bloc-notes", "edge": "microsoft edge",
           "chrome": "google chrome", "xbox": "xbox", "poubelle": "corbeille", "capture d'ecran": "outil capture d'ecran", "store": "microsoft store", "geforce": "nvidia app", "nvidia": "nvidia app",
           "torrent": "qbittorrent", "clavier virtuel": "clavier visuel", "tor": "tor browser", "rockstar": "rockstar games launcher", "ubisoft": "ubisoft connect", "hub logitech": "logitech g hub"}


def adresse_site(nom):
    """« YouTube » -> son adresse, ou None si ce n'est pas un site connu."""
    n = plat(nom).strip(" .")
    return f"https://{DOMAINES.get(n, f'www.{n}.com')}" if n in DOMAINES or n in {plat(s) for s in SITES} else None


# Souvent dits à voix haute : ils passent en premier dans la liste, limitée, que Whisper accepte.
FREQUENTS = ["Marvel Rivals", "DuckDuckGo", "Discord", "Steam", "Valorant", "Roblox", "Fortnite", "Minecraft", "League of Legends", "Epic Games", "Riot", "Brawlhalla",
             "Google Chrome", "Firefox", "ChatGPT", "Claude", "Blender", "After Effects", "OBS Studio", "Notepad++", "Excel", "Word", "Parsec", "Paint", "AM Music", "osu!"]
JETER = re.compile(r"\b(help|documentation|docs?|manuals?|readme|read me|release notes|website|uninstall|desinstaller|install|license|eula|faqs?|changelog|sdk|command|"
                   r"debug\w*|flags|verifier|redistributable|reference|updates?|updater|learn more|more|directx|msys2|idle|python|reset|remove|homepage|feedback|on the web|web page|support center|certificate|dedicated server|hyper-v|nsight|iscsi)\b|^\.|\.\.\.")
DEMANDE = re.compile(r"\b(ouvre[sz]?|ouvrir|lance[sz]?|lancer|demarre[rz]?|mets?|va(?:s)? sur|va(?:s)? dans|passe sur|affiche|(?:retourne|reviens|repasse|bascule|remets)[- ]?(?:moi )?(?:sur|dans)|ferme[sz]?|reduis|réduis|agrandis)\b\s*", re.I)
VIDES = {"le", "la", "les", "l", "un", "une", "du", "de", "des", "moi", "mon", "ma", "sur", "dans", "app", "appli", "application", "jeu", "site", "vas", "y", "stp", "genre",
         "et", "tout", "ouais", "maintenant", "vite", "s'il", "te", "plait"}

# Mots de l'écran : « lance la lecture » n'est pas une appli.
COURANTS = re.compile(r"\b(lectures?|videos?|musiques?|sons?|onglets?|pages?|messages?|photos?|images?|fichiers?|dossiers?|liens?|fenetres?|menus?|parametres|reglages|recherches?|"
                      r"premiere?s?|dernier\w*|suivante?s?|precedente?s?|nouve\w+|volume|fort|pause|partie|discussions?|conversations?|salons?|profils?|commentaires?|boutons?|"
                      r"mails?|emails?|notifications?|telechargements?|bureau|ecran|chaines?|series?|films?|episodes?|chansons?|titres?|playlists?|stop|muet)\b")


def liste_apps():
    """{nom: ce qu'il faut lancer} pour tout le menu Démarrer, applis du Store et jeux Steam compris."""
    import pythoncom
    import win32com.client
    pythoncom.CoInitialize()
    apps = {}
    try:
        for i in win32com.client.Dispatch("Shell.Application").NameSpace("shell:AppsFolder").Items():
            if len(i.Name) > 2 and not JETER.search(plat(i.Name)) and not re.match(r"https?:", i.Path):
                apps.setdefault(i.Name, i.Path if "://" in i.Path else "shell:AppsFolder\\" + i.Path)
    except Exception as e:
        print("liste des applis incomplète :", str(e)[:80], flush=True)
    for d in _bibliotheques_steam():
        for f in glob.glob(os.path.join(d, "steamapps", "appmanifest_*.acf")):
            with open(f, encoding="utf-8", errors="replace") as h:
                t = h.read()
            no, nom = re.search(r'"appid"\s+"(\d+)"', t), re.search(r'"name"\s+"(.+?)"', t)
            if no and nom and len(plat(nom[1]).strip("* ")) > 2 and not JETER.search(plat(nom[1])):
                apps.setdefault(re.sub("[®™]", "", nom[1]), f"steam://rungameid/{no[1]}")
    return apps


def _bibliotheques_steam():
    base = r"C:\Program Files (x86)\Steam"
    try:
        with open(os.path.join(base, "steamapps", "libraryfolders.vdf"), encoding="utf-8", errors="replace") as h:
            return [p.replace("\\\\", "\\") for p in re.findall(r'"path"\s+"(.+?)"', h.read())]
    except OSError:
        return []


class Noms:
    def __init__(self, apps=None):
        self.cibles = liste_apps() if apps is None else apps
        self.apps = list(self.cibles)
        connus = {plat(a): a for a in self.apps}
        self.tous = list(dict.fromkeys(self.apps + SITES))
        self.cles = {n: cle(n) for n in self.tous}
        presents = [f for f in FREQUENTS if any(plat(f) in a for a in connus)]
        self.surs = {a for a in self.apps if any(plat(f) in plat(a) for f in FREQUENTS)} | set(SITES)
        self.affiches = []  # les pseudos à l'écran, remis à jour quand la personne commence à parler
        self.base = ", ".join(dict.fromkeys(["Claude", "Skydive", *presents, *SITES]))

    @property
    def vocabulaire(self):
        return ", ".join([*self.affiches, self.base])

    def corriger(self, phrase):
        """« ouvre le Duc du Gros » -> « ouvre DuckDuckGo ». Ne touche qu'à la cible d'une demande d'ouverture."""
        m = DEMANDE.search(phrase)
        if not m or re.search(r"\b(?:[eé]cri\w*|tape|note|dicte|marque|dis[- ]lui|traduis|message|cherche|rappelle)\b", phrase[:m.start()], re.I):
            return phrase
        suite = phrase[m.end():]
        cible = re.split(r"[,!?…]|\s+(?:et|puis|ensuite|non)\s+", suite, maxsplit=1, flags=re.I)[0]
        morceaux = list(re.finditer(r"[\w'+!-]+", cible))[:7]
        mots = [x[0] for x in morceaux]
        bas = plat(cible)
        if COURANTS.search(bas) or any(plat(n) in bas for n in self.tous if len(n) > 3):
            return phrase
        mieux = (0.0, None, 0)
        debut = 0
        while debut < len(mots) and plat(mots[debut]) in VIDES:
            debut += 1
        for i in range(min(debut, 1) if debut else 0, debut + 1):
            for j in range(max(i, debut) + 1, min(len(mots), i + 5) + 1):
                c = cle("".join(mots[i:j]))
                if len(c) < 3:
                    continue
                for n, k in self.cles.items():
                    if abs(len(k) - len(c)) > 3 or len(k) < 3:
                        continue
                    r = SequenceMatcher(None, c, k, autojunk=False).ratio() + 0.001 * (j - i)
                    if r >= (0.72 if n in self.surs else 0.88) and r > mieux[0]:
                        mieux = (r, n, j)
        if mieux[1] is None:
            return phrase
        return phrase[:m.end()].rstrip() + " " + mieux[1] + suite[morceaux[mieux[2]-1].end():]

    def connu(self, nom):
        """Vrai si « ouvre nom » a une cible sûre : appli installée, site connu, dossier usuel ou page de réglages."""
        from gestes import DOSSIERS, REGLAGES, cible_web
        p = plat(nom).strip(" .")
        if cible_web(nom) or adresse_site(nom) or (p.endswith("s") and p[:-1] in DOSSIERS) or p in ("bureau", "musique") or p.startswith("dossier "):
            return True
        if p.startswith(("parametre", "reglage")):
            return any(k in p for k in REGLAGES)
        return self.trouver(nom) is not None

    def trouver(self, nom):
        """Le nom exact de l'appli que la personne demande, ou None. Entre deux versions, la plus récente."""
        p = re.sub(r"^(?:l'|le |la |les |mon |ma |mes |jeu |appli(?:cation)? )+", "", plat(nom).strip(" .!?"))
        p = SURNOMS.get(p, p)
        if len(p) < 2:
            return None
        plats = {a: re.sub(r"[^a-z0-9+&! ]", " ", plat(a)).strip() for a in self.apps}
        p = re.sub(r"[^a-z0-9+&! ]", " ", p).strip()
        for test in (lambda a: a == p, lambda a: a.rstrip("!") == p, lambda a: a.replace(" ", "") == p.replace(" ", ""),
                     lambda a: len(p) > 2 and a.startswith(p + " "), lambda a: len(p) > 3 and a.startswith(p),
                     lambda a: len(p) > 2 and set(p.split()) <= set(a.split())):
            c = [a for a, b in plats.items() if test(b)]
            if c:
                # « After Effects 2022 » et « After Effects 2026 » : même nom, on prend le plus grand numéro.
                nu = lambda a: re.sub(r"[\d. ]+$", "", plats[a])
                court = min(c, key=lambda a: len(nu(a)))
                return max((a for a in c if nu(a) == nu(court)), key=lambda a: [int(x) for x in re.findall(r"\d+", plats[a])])
        return None

    def proches(self, nom, n=3):
        c = cle(nom)
        return [a for r, a in sorted(((SequenceMatcher(None, c, k, autojunk=False).ratio(), a) for a, k in self.cles.items() if k), reverse=True)[:n] if r > 0.6]
