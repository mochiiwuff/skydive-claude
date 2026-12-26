"""Actions qui ne passent pas par un clic : ouvrir, chercher, vidéo, son, fenêtres, minuteur, notes, infos."""
import base64
import ctypes
import datetime
import json
import os
import re
import subprocess
import threading
import time
import urllib.error
import urllib.request
from urllib.parse import quote

import ponts
import viser
from noms import adresse_site
from outil import OUTIL
from regles import plat
from yeux import SANS_FENETRE, ActionRatee

CHEZ = os.path.expanduser("~")
DOSSIERS = {"telechargement": "Downloads", "download": "Downloads", "document": "Documents", "bureau": "Desktop", "image": "Pictures", "photo": "Pictures",
            "video": "Videos", "musique": "Music"}
REGLAGES = {"bluetooth": "bluetooth", "wifi": "network-wifi", "wi-fi": "network-wifi", "reseau": "network", "vpn": "network-vpn", "son": "sound", "audio": "sound", "micro": "sound",
            "affichage": "display", "ecran": "display", "luminosite": "display", "resolution": "display", "nuit": "nightlight", "batterie": "powersleep", "alimentation": "powersleep",
            "veille": "powersleep", "notification": "notifications", "stockage": "storagesense", "application": "appsfeatures", "appli": "appsfeatures", "demarrage": "startupapps",
            "fond": "personalization-background", "theme": "themes", "couleur": "colors", "barre des taches": "taskbar", "souris": "mousetouchpad", "clavier": "typing",
            "langue": "regionlanguage", "date": "dateandtime", "heure": "dateandtime", "mise a jour": "windowsupdate", "update": "windowsupdate", "jeu": "gaming-gamemode", "imprimante": "printers"}
RECHERCHES = {
    "youtube": "https://www.youtube.com/results?search_query={}", "youtube music": "https://music.youtube.com/search?q={}", "google": "https://www.google.com/search?q={}",
    "images": "https://www.google.com/search?tbm=isch&q={}", "actualites": "https://news.google.com/search?q={}&hl=fr", "maps": "https://www.google.com/maps/search/{}",
    "twitch": "https://www.twitch.tv/search?term={}", "tiktok": "https://www.tiktok.com/search?q={}", "twitter": "https://x.com/search?q={}", "x": "https://x.com/search?q={}",
    "reddit": "https://www.reddit.com/search/?q={}", "amazon": "https://www.amazon.fr/s?k={}", "leboncoin": "https://www.leboncoin.fr/recherche?text={}",
    "wikipedia": "https://fr.wikipedia.org/w/index.php?search={}", "pinterest": "https://www.pinterest.fr/search/pins/?q={}", "spotify": "https://open.spotify.com/search/{}",
    "netflix": "https://www.netflix.com/search?q={}", "github": "https://github.com/search?q={}", "steam": "https://store.steampowered.com/search/?term={}",
    "duckduckgo": "https://duckduckgo.com/?q={}", "traduction": "https://translate.google.com/?sl=auto&tl=en&text={}", "chatgpt": "https://chatgpt.com/?q={}",
}
DOMAINE = re.compile(r"^[a-z0-9-]+(\.[a-z0-9-]+)+(/\S*)?$", re.I)


def cible_web(nom):
    """« youtube.com », « https://… » -> adresse complète, sinon None. Un fichier comme « notes.txt » n'est pas un site."""
    nom = nom.strip()
    if re.match(r"https?://", nom, re.I):
        return nom
    if DOMAINE.match(nom) and not re.search(r"\.(txt|pdf|docx?|xlsx?|pptx?|png|jpe?g|gif|mp[34]|mkv|mov|wav|zip|csv|json|md|exe|lnk)$", nom, re.I):
        return "https://" + nom
    return None


def url_recherche(site, mots):
    s = re.sub(r"\.(com|fr|tv|org)$", "", plat(site).strip())
    modele = RECHERCHES.get(s) or next((u for k, u in RECHERCHES.items() if len(k) > 2 and k in s), None)
    return (modele or RECHERCHES["google"]).format(quote(mots)) if modele or s in ("", "web", "internet") else RECHERCHES["google"].format(quote(f"{site} {mots}"))


def secondes(texte):
    """« 1h30 », « 10 min », « 45 secondes », « 5 » (minutes) -> secondes."""
    t = plat(texte).replace("demi-heure", "30 min").replace("une heure", "1 h").replace("une minute", "1 min").replace("et demie", "30")
    m = re.search(r"(\d+)\s*h(?:eures?)?\s*(\d+)?", t)
    if m:
        return int(m[1]) * 3600 + int(m[2] or 0) * 60
    total = sum(int(n) * (60 if u.startswith("m") else 1) for n, u in re.findall(r"(\d+)\s*(m\w*|s\w*)", t))
    if total:
        return total
    m = re.search(r"\d+", t)
    return int(m[0]) * 60 if m else 0


def en_clair(s):
    h, m, s = s // 3600, s % 3600 // 60, s % 60
    return " ".join(f"{n} {u}{'s' if n > 1 else ''}" for n, u in ((h, "heure"), (m, "minute"), (s, "seconde")) if n)


PREMIERE = re.compile(rb'"videoRenderer":\{"videoId":"([\w-]{11})".{0,900}?"title":\{"runs":\[\{"text":("(?:[^"\\]|\\.)*")', re.S)


class Gestes:
    def __init__(self, yeux, dire, noms):
        self.yeux, self.dire, self.noms, self.minuteurs = yeux, dire, noms, []
        self.main = None  # MainNue : tout faire à la souris, visible
        self.fenetres, self.attendue, self.avant = [], None, set()  # fenêtres vues à la dernière lecture ; appli lancée dont la fenêtre n'est pas encore là

    def arrivee(self, fenetres):
        """Vrai quand la fenêtre de l'appli lancée est devant, même si elle ne porte pas son nom (« Client Riot », « Riot Client »)."""
        return bool(fenetres) and (fenetres[0].main not in self.avant or viser.fenetre(self.attendue, fenetres[:1]) is not None)

    def faire(self, verbe, arg):
        """-> (phrase pour l'historique, texte à rendre au modèle ou None)"""
        return getattr(self, "_" + verbe.lower())(arg)

    def _a_la_main(self, geste, *args, **kw):
        """Le résultat du geste à la souris, ou faux : l'appelant passe alors par Windows."""
        if self.main is None:
            return False
        try:
            return getattr(self.main, geste)(*args, **kw)
        except ActionRatee as e:
            if self.main.annule.is_set():
                raise
            print("souris, plan B :", geste, "-", str(e)[:60], flush=True)
            return False

    def _aller(self, f, app=""):
        if not self._a_la_main("aller", f, app):
            self.yeux.va(f.main)

    def _site(self, url):
        if not self._a_la_main("site", url, self.fenetres):
            self.yeux.lancer(url)

    # --- ouvrir ---
    def _ouvre(self, nom):
        nom = nom.strip(" .\"'")
        p = plat(nom)
        web = cible_web(nom)
        if web:
            self._site(web)
            return f"ouvert {web}", None
        m = re.match(r"(?:les |l[ae] )?(?:parametres?|reglages?)\b(.*)", p)
        if m and m[1].strip():
            page = next((v for k, v in REGLAGES.items() if k in m[1]), None)
            if page:
                os.startfile("ms-settings:" + page)
                return f"ouvert les réglages {page}", None
        m = re.match(r"(?:(?:le |les |mon |mes )?dossier )?(?:de |des |mes |les |le |mon |ma )?(\w+?)s?$", p)
        if m and m[1] in DOSSIERS:
            d = os.path.join(CHEZ, DOSSIERS[m[1]])
            if os.path.isdir(d):
                self.yeux.ouvrir_fichier("ouvre", d)
                return f"ouvert le dossier {nom}", None
        app = self.noms.trouver(nom)
        if app:
            deja = viser.fenetre(app, self.fenetres)
            if deja and plat(deja.proc)[:4] in re.sub(r"[^a-z0-9]", "", plat(app) + plat(nom)):
                self._aller(deja, app)
                return f"{app} était déjà ouvert, passé dessus", None
            if "blender" in plat(app) and ponts.ouvrir_blender(self.noms.cibles[app]):
                pass  # ouvert avec le pont, pour pouvoir y travailler ensuite
            elif self.noms.cibles[app].startswith("steam:") or not self._a_la_main("lancer", app):
                self.yeux.lancer(self.noms.cibles[app])
            self.attendue, self.avant = app, {f.main for f in self.fenetres}
            return f"{app} lancé", None
        site = adresse_site(nom)
        if site:
            self._site(site)
            return f"ouvert {site}", None
        f = viser.fenetre(nom, self.fenetres)
        if f:
            self._aller(f)
            return f"passé sur {f.titre[:40]}", None
        if os.path.exists(os.path.expandvars(nom)):
            self.yeux.ouvrir_fichier("ouvre", nom)
            return f"ouvert {nom}", None
        proches = self.noms.proches(nom)
        raise ActionRatee(f"« {nom} » n'est pas installé" + (f", noms proches : {', '.join(proches)}" if proches else ""))

    def _va(self, titre):
        """Fenêtre ouverte, sinon onglet de navigateur, sinon on l'ouvre."""
        f = viser.fenetre(titre, self.fenetres)
        if f:
            self._aller(f)
            return f"passé sur {f.titre[:40]}", None
        if self.noms.trouver(titre) is None:
            try:
                self.yeux.onglet(titre)
                return f"passé sur l'onglet {titre}", None
            except ActionRatee:
                if not self.noms.connu(titre):
                    raise ActionRatee(f"rien d'ouvert ne s'appelle « {titre} »")
        return self._ouvre(titre)

    def _cherche(self, arg):
        site, sep, mots = arg.partition("|")
        if not sep:
            site, mots = "google", arg
        if site.strip().isdigit():
            raise ActionRatee(f"CHERCHE attend un nom de site ; pour remplir un champ, écris ECRIS {site.strip()} | {mots.strip()}")
        url = url_recherche(site.strip(), mots.strip())
        if not self._a_la_main("chercher", site.strip(), mots.strip(), url, self.fenetres):
            self.yeux.lancer(url)
        return f"résultats de « {mots.strip()} » ouverts sur {site.strip()}", None

    def _video(self, mots):
        """Première vidéo YouTube pour ces mots. Si YouTube ne répond pas simplement, on ouvre la page de résultats."""
        page = RECHERCHES["youtube"].format(quote(mots))
        r = self._a_la_main("chercher", "youtube", mots, page, self.fenetres, video=True)
        if r == "résultats":
            return f"résultats YouTube de « {mots} » affichés, il reste à cliquer sur une vidéo", ""
        if r:
            return f"vidéo lancée : {r}", None
        try:
            r = urllib.request.Request(page, headers={"User-Agent": "Mozilla/5.0", "Accept-Language": "fr"})
            with urllib.request.urlopen(r, timeout=4) as f:
                h, m = b"", None
                # La première vidéo arrive bien avant la fin de la page : on s'arrête dès qu'on l'a.
                while m is None and len(h) < 3_000_000:
                    bout = f.read(65536)
                    if not bout:
                        break
                    h += bout
                    m = PREMIERE.search(h, max(0, len(h) - len(bout) - 2000))
        except (urllib.error.URLError, TimeoutError, OSError):
            m = None
        if not m:
            self.yeux.lancer(page)
            return f"résultats YouTube de « {mots} » ouverts, il reste à cliquer sur une vidéo", ""
        titre = json.loads(m[2].decode("utf-8", "replace"))
        self.yeux.lancer("https://www.youtube.com/watch?v=" + m[1].decode())
        self.dire(f"Je lance « {titre[:70]} »")
        return f"vidéo lancée : {titre}", None

    # --- son, écran, fenêtres ---
    def _volume(self, arg):
        app, sep, v = arg.partition("|")
        if not sep:
            app, v = "", arg
        v = plat(v).replace("%", "").replace(" ", "")
        v = {"plus": "+10", "moins": "-10", "coupe": "muet", "max": "100"}.get(v, v)
        if not re.fullmatch(r"[+-]?\d{1,3}|muet|son", v):
            raise ActionRatee("volume incompris")
        n = self.yeux.volume(app.strip(), v)
        return f"volume {app.strip() or 'général'} à {n} %" if v not in ("muet", "son") else f"son {'coupé' if v == 'muet' else 'remis'}", None

    def _luminosite(self, arg):
        import win32com.client
        m = re.search(r"[+-]?\d+", arg)
        if not m:
            raise ActionRatee("luminosité incomprise")
        try:
            w = win32com.client.GetObject(r"winmgmts:\\.\root\wmi")
            n = int(m[0])
            if m[0][0] in "+-":
                n += next(iter(w.ExecQuery("SELECT CurrentBrightness FROM WmiMonitorBrightness"))).CurrentBrightness
            n = max(5, min(100, n))
            for e in w.ExecQuery("SELECT * FROM WmiMonitorBrightnessMethods"):
                e.WmiSetBrightness(0, n)
        except Exception:
            raise ActionRatee("cet écran ne se règle pas depuis Windows")
        return f"luminosité à {n} %", None

    def _fenetre(self, arg):
        action, _, titre = plat(arg).partition(" ")
        titre = arg[len(action):].strip(" |")
        action = {"ferme": "fermer", "reduis": "reduire", "minimiser": "reduire", "agrandis": "agrandir", "maximiser": "agrandir", "restaure": "restaurer"}.get(action, action)
        if action == "bureau":
            import win32com.client
            win32com.client.Dispatch("Shell.Application").ToggleDesktop()
            return "bureau affiché", None
        if not titre:
            if self._a_la_main("fenetre", action):
                return f"{action} la fenêtre", None
            return f"{action} {self.yeux.fenetre(action)}", None
        f = viser.fenetre(titre, self.fenetres)
        if not f:
            raise ActionRatee(f"aucune fenêtre « {titre} » n'est ouverte")
        if self._a_la_main("fenetre", action, f):
            return f"{action} {titre}", None
        return f"{action} {self.yeux.fenetre(action, f.main)}", None

    def _capture(self, _):
        import mss
        import mss.tools
        d = os.path.join(CHEZ, "Pictures", "Captures Claude")
        os.makedirs(d, exist_ok=True)
        f = os.path.join(d, time.strftime("%Y-%m-%d %Hh%M %S.png"))
        with mss.mss() as s:
            i = s.grab(s.monitors[1])
            mss.tools.to_png(i.rgb, i.size, output=f)
        return "capture enregistrée dans Images, Captures Claude", None

    # --- mémoire et temps ---
    def _minuteur(self, arg):
        if re.search(r"annul|stop|arret", plat(arg)):
            n = len(self.minuteurs)
            for m in self.minuteurs:
                m.cancel()
            self.minuteurs.clear()
            self.dire("Minuteur annulé." if n else "Il n'y avait pas de minuteur.")
            return "minuteurs annulés", None
        duree, _, quoi = arg.partition("|")
        s = secondes(duree)
        if not 0 < s <= 24 * 3600:
            raise ActionRatee("durée incomprise")
        quoi = quoi.strip()
        m = threading.Timer(s, self._sonne, [quoi])
        m.daemon = True
        m.start()
        self.minuteurs.append(m)
        self.dire(f"C'est parti pour {en_clair(s)}.")
        return f"minuteur de {en_clair(s)} lancé", None

    def _sonne(self, quoi):
        import winsound
        self.minuteurs = [m for m in self.minuteurs if m.is_alive() and m is not threading.current_thread()]
        for _ in range(3):
            winsound.MessageBeep(winsound.MB_ICONASTERISK)
            time.sleep(0.5)
        self.dire(f"C'est l'heure : {quoi}." if quoi else "Le minuteur est terminé.")

    def _note(self, texte):
        f = os.path.join(CHEZ, "Documents", "Notes de Claude.txt")
        with open(f, "a", encoding="utf-8") as h:
            h.write(f"{datetime.datetime.now():%d/%m/%Y %H:%M}  {texte}\n")
        return "noté dans Documents, Notes de Claude", None

    def _copie(self, texte):
        import win32clipboard
        win32clipboard.OpenClipboard()
        try:
            win32clipboard.EmptyClipboard()
            win32clipboard.SetClipboardText(texte, win32clipboard.CF_UNICODETEXT)
        finally:
            win32clipboard.CloseClipboard()
        return "texte copié", None

    # --- lire ---
    def _info(self, arg):
        quoi, _, reste = plat(arg).partition(" ")
        cmd = {"pc": ["pc"], "programmes": ["procs", "8"], "fenetres": ["fenetres"], "recents": ["recents", "12"], "espace": ["pc", "+", "gros", "10"], "gros": ["gros", "10"],
               "fichiers": ["cherche", reste], "contenu": ["contenu", reste], "apps": ["apps", reste]}.get(quoi)
        if not cmd or (quoi in ("fichiers", "contenu") and not reste):
            raise ActionRatee("information inconnue")
        try:
            r = subprocess.run([OUTIL, *[c for c in cmd if c]], capture_output=True, encoding="utf-8", errors="replace", timeout=20, creationflags=SANS_FENETRE).stdout
        except (OSError, subprocess.TimeoutExpired):
            raise ActionRatee("lecture trop longue")
        return f"lu : {arg}", r[:4000]

    def _page(self, _):
        t = base64.b64decode(self.yeux.page()).decode("utf-8", "replace")
        t = re.sub(r"[ \t\r\ufffc]+", " ", re.sub(r"\n\s*\n+", "\n", t)).strip()
        return "page lue en entier", t[:9000] + (" (suite coupée)" if len(t) > 9000 else "")

    # --- ordinateur ---
    def _pc(self, arg):
        a = plat(arg).strip()
        if a.startswith("verrou"):
            ctypes.windll.user32.LockWorkStation()
        elif a.startswith("veille"):
            ctypes.windll.powrprof.SetSuspendState(0, 0, 0)
        elif a.startswith("annul"):
            subprocess.run(["shutdown", "/a"], creationflags=SANS_FENETRE)
        elif a.startswith(("etein", "redem")):
            subprocess.run(["shutdown", "/r" if a.startswith("redem") else "/s", "/t", "30"], creationflags=SANS_FENETRE)
            self.dire("Dans trente secondes. Dis « Claude, annule l'extinction » pour arrêter.")
        else:
            raise ActionRatee("action inconnue")
        return f"pc : {a}", None
