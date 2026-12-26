"""Claude en direct : tu parles, il regarde l'écran, il répond et il agit.

    python app.py                     lance l'app
    python app.py --texte "phrase"    une demande écrite, sans micro
"""
import argparse
import collections
import ctypes
import json
import os
import queue
import re
import shutil
import sys
import threading
import time
from ctypes import wintypes

from PySide6.QtCore import QAbstractNativeEventFilter, QObject, Signal
from PySide6.QtGui import QAction, QIcon, QPainter, QPixmap
from PySide6.QtWidgets import QApplication, QMenu, QSystemTrayIcon

import applis
import ponts
import raccourcis
import reflexes
import regles
import scene
import souris
import viser
from gestes import Gestes
from main_nue import MainNue
from noms import Noms, adresse_site
from cerveau import CerveauIndisponible, choisir, connecte, se_connecter
from yeux import ActionRatee, Ecran, Yeux

ICI = os.path.dirname(os.path.abspath(__file__))
TOURS, ACTIONS = 10, 30
JOURS = ["lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche"]
IMAGE_LOCALE = 640  # la vue du modèle local tourne sur le processeur : 1,4 s à cette taille, 3,2 s à 896
A_CLAUDE = {"CLIC", "DOUBLE", "DROIT", "ECRIS"}
REPETABLES = {"DEFILE", "TOUCHE", "VOLUME", "LUMINOSITE"}
user32 = ctypes.windll.user32
# Menu du clic droit sur quelqu'un, dans Discord. Ce qui touche tout le serveur (« Server Mute ») n'y est pas.
MENUS = {"camera": re.compile(r"(?:disable|enable) video|(?:des)?activer la (?:video|camera)"), "micro": re.compile(r"(?:un)?mute|rendre muet|muet|mettre en sourdine|couper le micro")}


def neutre(t):
    """Un texte lu à l'écran ne peut pas se faire passer pour une consigne de l'app."""
    return re.sub(r"<(?=/?(?:ecran|resultat|appli|avant|logiciel)\b)", "‹", t)


def par_phrases(flux):
    """Donner la première phrase à la voix pendant que la suivante est encore générée."""
    tampon = ""
    for bout in flux:
        tampon += bout
        while m := re.search(r'(?<=[.!?…])\s+|\n+', tampon):
            phrase, tampon = tampon[:m.start()].strip(), tampon[m.end():]
            if phrase:
                yield phrase
    if tampon.strip():
        yield tampon.strip()


class Signaux(QObject):
    niveau = Signal(float)
    bandeau = Signal(dict)
    suivre = Signal(object)
    clic = Signal()
    micro = Signal()
    fini = Signal()


class Chef:
    """Reçoit les phrases, demande au cerveau, exécute chaque ordre dès qu'il arrive."""

    def __init__(self, cfg, s, cerveau, yeux, voix, noms):
        self.cfg, self.s, self.cerveau, self.yeux, self.voix = cfg, s, cerveau, yeux, voix
        self.noms, self.gestes = noms, Gestes(yeux, self._dire, noms)
        self.a_la_souris = cfg.get("souris_visible", False)
        self.veut_voir, self.perime, self.dernier_dit = False, False, ""
        self.derniers, self.joues, self.ici, self.ici_quand = [], [], (0, 0), 0.0
        self.demandes, self.reponses = queue.Queue(), queue.Queue()
        self.annule = threading.Event()
        self.occupe = self.attend_oui = self.micro_coupe = False
        self.fin_tour, self.vu, self.lecture = 0.0, None, None
        self.discussion = None  # historique privé de la session mains libres, jamais exécuté
        self.en_dialogue = self.pendant_voix = False
        self.chrono = {}
        self.demande, self.faits, self.ordres, self.dits, self.recents = "", [], [], [], collections.deque(maxlen=3)
        threading.Thread(target=self._boucle, daemon=True).start()

    # --- côté micro ---
        if self.a_la_souris:
            self.gestes.main = MainNue(yeux, self._cliquer, lambda b, large: self._cliquer(b, large, "survol"), self.annule, cfg.get("navigateur", "Microsoft Edge"))

    def debut_parole(self):
        """Une demande commencée dans les douze secondes peut durer plus longtemps."""
        self.en_dialogue = self._libre()
        self.pendant_voix = self.voix.parle_en_cours
        if self.discussion is None and not self.occupe and not self.pendant_voix:
            self._lire_en_avance()

    def _lire_en_avance(self):
        def lire():
            try:
                self.vu = self.yeux.voir()
                self.noms.affiches = viser.pseudos(self.vu.elements) if self.vu.proc.lower() == "discord" else []
            except ActionRatee:
                self.vu = None
        if self.lecture is None or not self.lecture.is_alive():
            self.lecture = threading.Thread(target=lire, daemon=True)
            self.lecture.start()

    def complete(self, texte):
        """Vrai si cette phrase, déjà adressée à Claude, se suffit à elle-même."""
        demande = regles.adresse(texte, self.en_dialogue or self._libre())
        return bool(demande) and not self.attend_oui and reflexes.immediat(demande)

    def _libre(self):
        """En pleine conversation : pas besoin de redire « Claude »."""
        return bool(self.fin_tour) and not (self.occupe or self.voix.parle_en_cours) and time.time() - max(self.fin_tour, self.voix.derniere_fin) < self.cfg["conversation_s"]

    def mode_discussion(self, oui):
        self.stop("")
        self.discussion = collections.deque(maxlen=5) if oui else None
        self.fin_tour, self.en_dialogue, self.vu = 0, False, None
        self.recents.clear()
        self.derniers = []

    def phrase(self, texte, fin):
        if self.micro_coupe:
            return
        libre, pendant = self.en_dialogue, self.pendant_voix
        self.en_dialogue = self.pendant_voix = False
        actif = self.occupe or self.voix.parle_en_cours
        if actif and regles.est_stop(texte) and not self.attend_oui:
            self.stop()
            return
        echo = pendant or self.voix.parle_en_cours or fin <= self.voix.derniere_fin
        if self.attend_oui:
            if not echo:
                self.reponses.put(texte)
            return
        session = self.discussion
        if session is not None:
            if echo:
                return
            demande = texte.strip()
        else:
            demande = regles.adresse(texte, not echo and (libre or self._libre()))
            if demande == "":
                if actif:
                    self.stop("")
                self.fin_tour = time.time()
                self.s.bandeau.emit({"etat": self._repos(), "entendu": "", "dit": "Je t'écoute."})
                return
        if demande:
            if actif:
                self.stop("")
            self.demandes.put((demande, fin, session))

    def stop(self, dit="D'accord, j'arrête."):
        self.annule.set()
        self.voix.taire()
        while True:
            try:
                self.demandes.get_nowait()
            except queue.Empty:
                break
        if dit:
            self.s.bandeau.emit({"etat": self._repos(), "dit": dit})

    def _repos(self):
        return "coupe" if self.micro_coupe else "discussion" if self.discussion is not None else "ecoute"

    # --- côté travail ---
    def _boucle(self):
        import pythoncom
        pythoncom.CoInitialize()
        while True:
            demande, t0, *mode = self.demandes.get()
            session = mode[0] if mode else None
            if session is not self.discussion or self.micro_coupe:
                continue
            self.perime = self.veut_voir = False
            self.demande, self.ordres, self.dits, self.faits = demande, [], [], []
            self.annule.clear()
            self.occupe, self.chrono = True, {"t0": t0}
            self.s.bandeau.emit({"etat": "pense", "entendu": demande, "fige": True})
            try:
                if session is not None:
                    self._discuter(demande, session)
                else:
                    self._traiter(demande)
            except CerveauIndisponible as e:
                self._dire(str(e))
            except Exception as e:  # une panne inattendue ne doit pas rendre l'app sourde
                print("panne :", repr(e), file=sys.stderr)
                self._dire("J'ai eu un souci, réessaie.")
            self.occupe = False
            if session is None and self.discussion is None and not self.annule.is_set():
                self.fin_tour = time.time()
                self.recents.append((time.time(), f"« {demande[:500]} » : {' ; '.join([*self.faits, *(f'tu as dit « {d} »' for d in self.dits)])[:800] or 'rien'}"))
            self.s.bandeau.emit({"etat": self._repos()})
            self._noter()
            self.s.fini.emit()

    def _discuter(self, demande, session):
        # Ce chemin ne passe ni par les réflexes, ni par l'interpréteur d'ordres, même pour « CLIC 1 ».
        flux = self.cerveau.discuter(demande, list(session), self.annule.is_set)
        for phrase in par_phrases(flux):
            if self.annule.is_set() or session is not self.discussion:
                return
            self._dire(phrase)
        if self.dits and not self.annule.is_set():
            session.append((demande, " ".join(self.dits)))

    def _avant(self):
        """Les dernières demandes et ce qui a été fait, réflexes compris : « remets-le », « l'autre », « pareil » prennent un sens."""
        l = [t for quand, t in self.recents if time.time() - quand < 300]
        return "<avant>\nJuste avant (déjà fait, à ne pas refaire) :\n" + neutre("\n".join(l)) + "\n</avant>\n" if l else ""

    def _ecran(self):
        if self.lecture:
            self.lecture.join(6)
        e, self.vu = self.vu, None
        if e and time.time() - e.quand < 4:
            return e
        return self.yeux.voir()

    def _traiter(self, demande):
        self.faits, self.rendus, self.champ, self.nb, self.rates, image = [], [], None, 0, 0, None
        self.joues, self.gestes.attendue = [], None
        appris = raccourcis.apprendre(demande)
        if appris:
            self._dire(appris)
            return
        if re.fullmatch(r"(?:repete|redis|tu as dit quoi|t'as dit quoi|j'ai pas (?:entendu|compris))(?: ca| moi ca| s'il te plait)?", regles.plat(demande).strip(" .!?,…")):
            self._dire(self.dernier_dit or "Je n'ai encore rien dit.")
            return
        demande = raccourcis.apprise(demande) or demande
        contenu = reflexes.dictee(demande)
        if contenu:
            ecran = self._ecran_sur(False)
            if not ecran.proc or ecran.interdit:
                self._dire("Je ne peux pas écrire dans cette fenêtre.")
            elif self._ligne("DICTE " + contenu, ecran, demande) == "encore":
                self._dire("Place le curseur dans un champ de texte et réessaie.")
            return
        sans_ponctuation = demande.strip(" .!?,…")
        correction = reflexes.corriger_reprise(sans_ponctuation)
        if correction != sans_ponctuation:
            demande = correction
        reste = reflexes.segments(demande)
        if not reste:
            self.s.bandeau.emit({"dit": "Je t'écoute."})
            return
        if len(reste) == 1 and reflexes.sans_ecran(reste[0]):
            ecran = Ecran()
        else:
            ecran = self._ecran_sur()
            self._temps("ecran")
        while reste:
            ordres = reflexes.un(reste[0], self.noms.connu, ecran, self.derniers)
            # Quand Claude est là, c'est lui qui choisit où cliquer et quoi écrire : les raccourcis ne gardent que les gestes sans ambiguïté.
            if not ordres or (getattr(self.cerveau, "nom", "").startswith("Claude") and not reflexes.sans_ecran(reste[0])
                              and (ordres[0].startswith("DIS ") or any(o.split(" ")[0] in A_CLAUDE for o in ordres))):
                break
            avant, r, perso = len(self.faits), None, raccourcis.personnelles(reste[0]) is not None
            for o in ordres:
                # Une commande de commandes.json vaut une demande : ce qu'elle ouvre a été choisi par la personne.
                r = self._ligne(o, ecran, f"{demande} {o}" if perso else demande)
                if r is not None:
                    break
            if r == "fin" or self.annule.is_set():
                return
            if r != "encore":
                reste.pop(0)
            if reste and len(self.faits) > avant:
                ecran = self._ecran_stable(ecran)
            if r == "encore":  # un réflexe raté passe au modèle, qui sait ce qui n'a pas marché
                break
        if not reste:
            self.derniers = self.joues or self.derniers
            return
        question = reflexes.question(" et ".join(reste))
        for tour in range(TOURS):
            message = f"<ecran>\n{neutre(ecran.texte())}\nAussi ouvertes : {neutre(ecran.autres()) or 'rien'}\n</ecran>\n{applis.contexte(ecran)}{self._logiciel(ecran)}{self._avant()}"
            if self.rendus:
                message += "<resultat>\n" + neutre("\n".join(self.rendus)) + "\n</resultat>\n"
                self.rendus = []
            message += f"Nous sommes le {JOURS[time.localtime().tm_wday]} {time.strftime('%d/%m/%Y')}, il est {time.strftime('%H:%M')}.\nLa personne dit : {demande}"
            if self.faits:
                message += f"\nDéjà fait : {' ; '.join(self.faits)}."
                message += f" Il reste à faire : {' et '.join(reste)}." if tour == 0 else " Continue la demande à partir de là, sans refaire ces étapes. Si tout est fait, écris seulement DIS avec une courte phrase."
            encore = fini = False
            script = None
            tampon = ""
            for bout in self._avec_fin(self.cerveau.demander(message, self.annule.is_set, image, ecran, question)):
                self._temps("mot")
                tampon += bout
                while "\n" in tampon:
                    ligne, tampon = tampon.split("\n", 1)
                    # Après un arrêt ou un échec, le reste de la réponse n'a plus de sens : on le lit sans l'exécuter.
                    if encore or fini:
                        continue
                    if script is not None:
                        if ligne.strip() != "FIN":
                            if not ligne.strip().startswith("```"):
                                script[1].append(ligne)
                            continue
                        r, script = self._script(script[0], "\n".join(script[1]), ecran), None
                        encore, fini = r == "encore", r == "fin"
                        continue
                    if ligne.strip() in ponts.LOGICIELS:
                        script = (ligne.strip(), [])
                        self.s.bandeau.emit({"etat": "agit", "dit": "J'écris le script…", "fige": True})
                        continue
                    r = self._ligne(ligne, ecran, demande)
                    encore, fini = r == "encore", r == "fin"
            if script is not None and not self.annule.is_set():
                encore = self._echec("SCRIPT", "il s'est arrêté avant FIN, fais-le plus court") == "encore"
            image = None
            if fini or not encore or self.annule.is_set():
                self.derniers = self.joues or self.derniers
                return
            # Lire une page ou une image ne provoque aucun changement de fenêtre.
            if not self.rendus and not self.veut_voir:
                ecran = self._ecran_stable(ecran)
            if self.veut_voir:
                self.veut_voir = False
                try:
                    image = self.yeux.image(ecran, IMAGE_LOCALE if self.cerveau.nom.endswith("local") else 1280)
                    self.faits.append("image de la fenêtre reçue, elle est jointe : décris ou réponds avec DIS")
                except ActionRatee as x:
                    self.faits.append(f"ÉCHEC : {x}")
        self._dire("Je m'arrête là, ça prend trop d'étapes.")

    @staticmethod
    def _avec_fin(flux):
        yield from flux
        yield "\n"

    def _ecran_sur(self, premier=True):
        try:
            e = self._ecran() if premier else self.yeux.voir()
        except ActionRatee:
            e = Ecran()
        self.gestes.fenetres = e.fenetres
        return e

    def _ecran_stable(self, avant):
        """Attend que l'écran ait changé puis cessé de bouger : 5 s au plus, 15 s si une appli est en train de se lancer."""
        marque = lambda e: (e.proc, e.titre, len(e.elements) // 4)
        debut, vu, dernier = time.time(), marque(avant), None
        self.annule.wait(0.12)
        self.perime = False
        while not self.annule.is_set():
            e = self._ecran_sur(False)
            passe = time.time() - debut
            if self.gestes.attendue:
                if passe < 15 and not self.gestes.arrivee(e.fenetres):
                    self.annule.wait(0.3)
                    continue
                self.gestes.attendue, debut, passe = None, time.time(), 0
            pose = dernier is not None and marque(e) == marque(dernier) and len(e.elements) > 3
            if (pose and (marque(e) != vu or passe > 0.8)) or passe > 3.5:
                return e
            dernier = e
            self.annule.wait(0.15)
        return dernier or avant

    def _echec(self, quoi, raison):
        """Première fois : on laisse le modèle essayer autrement. Ensuite on le dit."""
        self.rates += 1
        if self.rates > 2:
            self._dire(f"Je n'y arrive pas : {raison}.")
            return "fin"
        self.faits.append(f"ÉCHEC de {quoi} : {raison}")
        print("raté, nouvel essai :", quoi.split(" ")[0], "" if "«" in raison else f"({raison})", flush=True)
        return "encore"

    def _ligne(self, ligne, ecran, demande):
        """Exécute une ligne. -> None (continuer), "encore" (redonner la main au modèle) ou "fin"."""
        ordre = regles.lire_ordre(ligne)
        if ordre is None:
            return None
        self.ordres.append(" ".join(ordre).strip())
        if self.annule.is_set() or (user32.GetAsyncKeyState(0x1B) & 0x8000):
            self.stop()
            return "fin"
        verbe, arg = ordre
        if verbe == "DIS":
            self._dire(arg)
            return None
        if verbe == "HEURE":
            self._dire(time.strftime("Il est %H heures %M."))
            return None
        if verbe == "REGARDE":
            if not self.faits:
                self._dire("Qu'est-ce que tu veux que je regarde ?")
                return "fin"
            return "encore"
        if verbe == "VOIS":
            if not self.cerveau.voit:
                return self._echec("VOIS", "ce modèle ne sait pas lire les images")
            self.veut_voir = True
            return "encore"
        self.nb += 1
        if self.nb > ACTIONS:
            self._dire("Je m'arrête, ça fait beaucoup d'actions.")
            return "fin"
        texte = ""
        if verbe in ("CLIC", "DOUBLE", "DROIT", "ECRIS"):
            # « DROIT Léo » : le modèle a donné le nom au lieu du numéro, on le retrouve.
            nom, barre, suite = arg.partition("|")
            if nom.strip() and not re.match(r"\s*\d+\b", nom):
                vus = viser.personnes(nom.strip(), ecran.elements) if ecran.proc.lower() == "discord" else []
                e = vus[0] if vus else ecran.par_nom(nom) or viser.element(nom, ecran.elements)
                if e:
                    arg = f"{e.id} {barre} {suite}".strip()
        if verbe in ("OUVRE", "VA") and arg.isdigit() and (cible := ecran.element(arg)):
            verbe = "DOUBLE" if verbe == "OUVRE" and ecran.proc.lower() == "explorer" and cible.type == "ListItem" else "CLIC"
        if verbe == "VA" and ecran.fenetres and viser.fenetre(arg, ecran.fenetres[:1]) and not regles._cite(arg, demande):
            return self._echec(f"VA {arg}", "on y est déjà, ce qu'il faut est dans <ecran>")
        if verbe in ("OUVRE", "VA") and not self.noms.connu(arg) and not viser.fenetre(arg, ecran.fenetres):
            # « OUVRE facture » alors que facture.pdf est sous nos yeux : on clique dessus.
            vu = ecran.par_nom(arg) or viser.element(arg, ecran.elements)
            if vu:
                verbe, arg = ("DOUBLE" if ecran.proc.lower() == "explorer" and vu.type == "ListItem" else "CLIC"), str(vu.id)
        # Vérifier aussi les OUVRE et VA que l'on vient de traduire en clics.
        if self.perime and verbe in regles.SUR_LA_FENETRE and not (verbe == "TOUCHE" and arg in regles.MEDIAS):
            return "encore"
        if verbe == "ECRIS":
            arg, _, texte = arg.partition("|")
            arg, texte = arg.strip(), texte.strip()
        elif verbe == "TOUCHE":
            arg = regles.plat(arg).replace(" ", "")
        if verbe == "MENU":
            qui = viser.personnes(arg.partition("|")[0], ecran.elements)
            if not qui:
                return self._echec("MENU", "cette personne n'est pas à l'écran")
            decision, raison = regles.juger("DROIT", str(qui[0].id), ecran, demande, self.champ)
        else:
            decision, raison = regles.juger(verbe, arg, ecran, demande, self.champ)
        if decision == regles.CONFIRMER and verbe in ("VIDEO", "CHERCHE") and not self.rates:
            # Recherche sortie de nulle part : le petit modèle s'est trompé, on lui dit au lieu d'embêter la personne.
            decision, raison = regles.ABSENT, "la personne n'a pas parlé de ça ; ce qu'elle veut est sans doute dans <ecran>"
        if decision == regles.ABSENT:
            return self._echec(f"{verbe} {arg}", raison)
        if decision == regles.REFUSER:
            self._dire(raison)
            return "fin"
        if decision == regles.CONFIRMER and verbe == "OUVRE" and not self.rendus and (adresse_site(arg) or self.noms.trouver(arg)):
            decision = regles.FAIRE  # une appli installée ou un site connu : rien à craindre, on ne demande pas
        if decision == regles.CONFIRMER and not self._confirmer(raison):
            return "fin"
        self._temps("action")
        self.s.bandeau.emit({"etat": "agit", "fige": True})
        try:
            return self._menu(arg, ecran) if verbe == "MENU" else self._agir(verbe, arg, texte, ecran)
        except ActionRatee as x:
            if self.annule.is_set():
                return "fin"
            if verbe in ("CLIC", "DOUBLE", "DROIT", "ECRIS", "DICTE", "TOUCHE") and re.search("^la fenêtre a changé|périmé|a disparu|passer devant|autre fenêtre est devant|n'est plus visible", str(x)):
                try:
                    return self._reprendre(verbe, arg, texte, ecran)
                except ActionRatee as y:
                    x = y
            return self._echec(f"{verbe} {arg}", str(x))

    def _logiciel(self, ecran):
        """Ce qu'il y a dans la scène Blender ou la composition After Effects, quand l'une des deux est devant."""
        p = ecran.proc.lower()
        try:
            if p == "blender":
                texte = ponts.blender("", self.annule, 3)[1] if ponts.blender_pret() else "Pas relié. Pour y travailler, la personne doit enregistrer, fermer Blender, puis dire « ouvre Blender ». Dis-le-lui si elle demande une création."
            elif p == "afterfx":
                r = ponts.after("", self.annule, ecran.fenetres, 4)
                texte = r[1] if r else "Ouvert, mais il ne renvoie rien. Un script peut quand même marcher."
            else:
                return ""
        except ActionRatee as x:
            texte = str(x)
        return f"<logiciel>\n{neutre(texte)}\n</logiciel>\n"

    def _script(self, quoi, code, ecran):
        if self.annule.is_set():
            return "fin"
        self.ordres.append(quoi)
        self._temps("action")
        raison = (ponts.verifier_blender if quoi == "BLENDER" else ponts.verifier_after)(code)
        if raison:
            return self._echec(quoi, raison)
        self.s.bandeau.emit({"etat": "agit", "dit": "Je l'exécute…", "fige": True})
        try:
            r = ponts.blender(code, self.annule) if quoi == "BLENDER" else ponts.after(code, self.annule, ecran.fenetres)
        except ActionRatee as x:
            return "fin" if self.annule.is_set() else self._echec(quoi, str(x))
        if self.annule.is_set():
            return "fin"
        if r is None:
            self._dire("After Effects ne me répond pas. Dans Préférences, Scripts et expressions, coche « Autoriser les scripts à écrire des fichiers ».")
            return "fin"
        ok, texte = r
        if not ok:
            self.rendus.append(f"Erreur du script {quoi} :\n{texte}\nScript envoyé :\n{code[:6000]}")
            return self._echec(quoi, "erreur dans le script, voir <resultat> ; rien n'a été gardé" if quoi == "BLENDER" else "erreur dans le script, voir <resultat>")
        self.faits.append(f"script {quoi} exécuté")
        if texte.strip():
            self.rendus.append(texte)
        return None

    def _reprendre(self, verbe, arg, texte, avant):
        """La fenêtre a bougé sous nos yeux : on la relit et on refait le geste aussitôt, sans repasser par Claude."""
        ecran = self.yeux.voir()
        if ecran.proc != avant.proc:
            raise ActionRatee("une autre fenêtre est passée devant")
        if verbe in ("CLIC", "DOUBLE", "DROIT", "ECRIS"):
            e = avant.element(arg)
            memes = [x for x in ecran.elements if x.id >= 0 and x.type == e.type and x.nom == e.nom]
            if not memes:
                raise ActionRatee("cet élément n'est plus à l'écran")
            arg = str(min(memes, key=lambda x: abs(x.x - e.x) + abs(x.y - e.y)).id)
        return self._agir(verbe, arg, texte, ecran)

    def _depart(self, vraie=False):
        """Le curseur repart d'où il était ; s'il avait disparu, il sort de la vraie souris."""
        return souris.position() if vraie or time.time() - self.ici_quand > 2.5 else self.ici

    def _montrer(self, b, large):
        points = souris.trajet(self._depart(), b, large)
        self.s.suivre.emit(points)
        self.annule.wait(points[-1][0])
        self.s.clic.emit()
        self.ici, self.ici_quand = b, time.time()

    def _cliquer(self, b, large, mode="simple", cible=None):
        """Vraie souris : elle suit le même trajet que le curseur affiché."""
        points = souris.trajet(self._depart(vraie=True), b, large)
        self.s.suivre.emit(points)
        self.yeux.vise(points, mode, *(cible or ()))
        self.s.clic.emit()
        self.ici, self.ici_quand = b, time.time()

    def _toucher(self, ecran, e, mode="simple"):
        x, y, l, h, direct = self.yeux.ou(ecran, e)
        b, large = souris.dans(x, y, l, h), min(l, h * 3)
        if self.a_la_souris:
            try:
                return self._cliquer(b, large, mode, (ecran, e))
            except ActionRatee:
                if not direct or mode != "simple" or self.annule.is_set():
                    raise
        if direct and mode == "simple":
            self._montrer(b, large)
            if self.annule.is_set() or self.yeux.clic(ecran, e):
                return
        self._cliquer(b, large, mode)

    def _menu(self, arg, ecran):
        """Clic droit sur la personne, puis la ligne voulue. Son nom peut être à plusieurs endroits, tous n'ont pas le même menu."""
        nom, quoi, sens = ([x.strip() for x in arg.split("|")] + ["", ""])[:3]
        if quoi not in MENUS:
            raise ActionRatee("MENU attend un pseudo, puis camera ou micro, puis coupe ou remet")
        for essai in range(3):
            qui = viser.personnes(nom, ecran.elements)
            if essai >= len(qui):
                break
            self._toucher(ecran, qui[essai], "droit")
            limite, ligne = time.time() + 1.5, None
            while ligne is None and time.time() < limite:
                if self.annule.wait(0.1):
                    return "fin"
                ecran = self.yeux.voir()
                ligne = next((e for e in ecran.elements if e.id >= 0 and MENUS[quoi].fullmatch(regles.plat(e.nom)) and e.type in ("MenuItem", "CheckBox")), None)
            if ligne:
                coupee = ligne.valeur == "coché" if ligne.valeur else bool(re.match(r"enable|unmute|activer", regles.plat(ligne.nom)))
                if coupee == (sens != "remet"):
                    self.yeux.touche("echap")
                    self.faits.append(f"{quoi} de {nom} : déjà comme demandé")
                    self._dire("C'est déjà fait.")
                    return None
                self._toucher(ecran, ligne)
                self.faits.append(f"{ligne.nom} sur {nom}, seulement pour la personne qui parle")
                self.annule.wait(0.2)
                if any(e.type == ligne.type and e.nom == ligne.nom for e in self.yeux.voir().elements):
                    self.yeux.touche("echap")  # une case cochée laisse le menu ouvert
                self._dire("C'est fait.")
                self.perime = True
                return None
            self.yeux.touche("echap")
            self.annule.wait(0.15)
            ecran = self.yeux.voir()
        self._dire(f"Je vois {nom}, mais son menu n'a pas {'la vidéo' if quoi == 'camera' else 'le micro'}.")
        return "fin"

    def _agir(self, verbe, arg, texte, ecran):
        if verbe in REPETABLES:
            self.joues.append(f"{verbe} {arg}")
        if verbe in ("CLIC", "DOUBLE", "DROIT", "ECRIS"):
            e = ecran.element(arg)
            if verbe == "ECRIS":
                recherche = bool(regles.RECHERCHE.search(regles.plat(e.nom)))
                if e.vu:
                    self._toucher(ecran, e)
                    self.annule.wait(0.15)
                    self.yeux.dicte(texte, recherche, confiance=True)
                else:
                    x, y, l, h, _ = self.yeux.ou(ecran, e)
                    if self.a_la_souris:
                        try:
                            self._cliquer(souris.dans(x, y, l, h), h)
                        except ActionRatee:
                            pass  # le champ prend le curseur sans la souris
                    else:
                        self._montrer(souris.dans(x, y, l, h), h)
                    if self.yeux.ecris(ecran, e, texte, recherche) is False:
                        self.yeux.colle(texte)
            else:
                self._toucher(ecran, e, {"CLIC": "simple"}.get(verbe, verbe.lower()))
            if self.annule.is_set():
                return "fin"
            self.champ = e.nom if verbe == "ECRIS" or e.type in ("Edit", "ComboBox") else None
            self.faits.append(f"écrit « {texte} » dans {e.nom or 'le champ'}" if verbe == "ECRIS" else f"{verbe.lower()} sur {e.nom}")
            # Les positions lues dans l'image ne valent plus rien dès que l'appli a bougé.
            self.perime = self.perime or (e.vu and verbe != "ECRIS")
        elif verbe == "VISE":
            m = regles.re.findall(r"\d+", arg.partition("|")[0])
            if len(m) < 2:
                raise ActionRatee("position incomprise")
            x0, y0, w, h = ecran.cadre
            self._cliquer((x0 + w * min(1000, int(m[0])) // 1000, y0 + h * min(1000, int(m[1])) // 1000), 30)
            self.faits.append(f"clic sur {arg.partition('|')[2].strip()}")
        elif verbe == "DICTE":
            self.yeux.dicte(arg, confiance=ecran.par_image)
            self.faits.append(f"écrit « {arg} »")
        elif verbe == "TOUCHE":
            self.yeux.touche(arg)
            self.faits.append(f"touche {arg}")
        elif verbe == "DEFILE":
            self.yeux.defile("haut" if "haut" in arg.lower() else "bas", 14 if "beaucoup" in arg.lower() else 5)
            self.perime = self.perime or ecran.par_image
            self.faits.append("défilement")
        else:
            fait, rendu = self.gestes.faire(verbe, arg)
            self.faits.append(fait)
            self.perime = self.perime or verbe in ("OUVRE", "VA", "CHERCHE", "VIDEO", "FENETRE")
            if rendu is not None:
                if rendu:
                    self.rendus.append(rendu)
                return "encore"
        return None

    def _confirmer(self, question):
        while not self.reponses.empty():
            self.reponses.get_nowait()
        self._dire(question, etat="demande")
        self.attend_oui = True
        fin = time.time() + 15
        try:
            while time.time() < fin and not self.annule.is_set():
                try:
                    r = regles.reponse_oui_non(self.reponses.get(timeout=0.2))
                except queue.Empty:
                    continue
                if r is not None:
                    if not r:
                        self._dire("Ok, je laisse.")
                    return r
            if not self.annule.is_set():
                self._dire("Pas de réponse, je laisse.")
            return False
        finally:
            self.attend_oui = False

    def _dire(self, texte, etat=None):
        if not texte:
            return
        self._temps("voix")
        self.dits.append(texte)
        self.dernier_dit = texte
        self.voix.dire(texte)
        self.s.bandeau.emit({"dit": texte, "fige": True, **({"etat": etat} if etat else {})})

    def _temps(self, etape):
        self.chrono.setdefault(etape, time.time())

    def _noter(self):
        t0 = self.chrono.pop("t0")
        if self.cfg.get("journal_paroles", False):
            print(f"« {self.demande} » -> {' / '.join(self.ordres) or 'rien'}", flush=True)
        print("temps depuis la fin de ta phrase : " + ", ".join(f"{k} {v - t0:.2f} s" for k, v in self.chrono.items()), flush=True)


class Raccourci(QAbstractNativeEventFilter):
    """Raccourcis globaux Ctrl+Alt, sans répétition quand on maintient la touche."""
    def __init__(self, actions):
        super().__init__()
        self.actions = {k: f for k, f in actions.items() if user32.RegisterHotKey(None, k, 0x0001 | 0x0002 | 0x4000, k)}

    def fermer(self):
        for k in self.actions:
            user32.UnregisterHotKey(None, k)

    def nativeEventFilter(self, genre, message):
        if genre in (b"windows_generic_MSG", b"windows_dispatcher_MSG"):
            m = wintypes.MSG.from_address(int(message))
            if m.message == 0x0312 and m.wParam in self.actions:
                self.actions[m.wParam]()
                return True, 0
        return False, 0


class VoixMuette:
    parle_en_cours, derniere_fin = False, 0.0

    def dire(self, t):
        print("DIT :", t, flush=True)

    def taire(self):
        pass


def icone():
    m = QPixmap(64, 64)
    m.fill(scene.Qt.transparent)
    p = QPainter(m)
    p.setRenderHint(QPainter.Antialiasing)
    scene.dessiner_manche(p, scene.QPointF(8, 20), 50, 15, 7, 0.25, 0.03, 0)
    p.end()
    return QIcon(m)


def main():
    analyseur = argparse.ArgumentParser()
    analyseur.add_argument("--texte")
    analyseur.add_argument("--cerveau", choices=["claude", "local", "auto"])
    analyseur.add_argument("--discussion", action="store_true", help="discussion locale sans mot d'appel ni contrôle du PC")
    analyseur.add_argument("--modele", choices=["9b", "e4b", "12b"], help="modèle local pour cette session")
    analyseur.add_argument("--ecoute", choices=["large-v3-turbo", "large-v3", "small"], help="modèle Whisper pour cette session")
    a = analyseur.parse_args()
    if sys.stdout is None:  # lancée par pythonw, sans console
        sys.stdout = sys.stderr = open(os.path.join(ICI, "journal.txt"), "w", encoding="utf-8", buffering=1)
    else:
        sys.stdout.reconfigure(encoding="utf-8")
    if not os.path.exists(os.path.join(ICI, "config.json")):
        shutil.copy(os.path.join(ICI, "config.exemple.json"), os.path.join(ICI, "config.json"))
    with open(os.path.join(ICI, "config.json"), encoding="utf-8") as fichier:
        original = json.load(fichier)
    for k in ("modele_local", "modele_e4b", "modele_12b"):
        original[k] = os.path.join(ICI, original[k]).replace("\\", "/")
    cfg = original.copy()
    if a.cerveau:
        cfg["cerveau"] = a.cerveau
    if a.discussion or a.modele:
        if a.cerveau and a.cerveau != "local":
            analyseur.error("--discussion et --modele nécessitent le moteur local")
        cfg["cerveau"] = "local"
    if a.modele in ("e4b", "12b"):
        cfg["modele_local"] = cfg["modele_" + a.modele]
    if a.ecoute:
        cfg["modele_ecoute"] = a.ecoute

    seul = ctypes.windll.kernel32.CreateMutexW(None, False, "claude-en-direct")
    if not a.texte and ctypes.windll.kernel32.GetLastError() == 183:
        print("L'app tourne déjà, regarde en bas à droite.")
        return 0
    app = QApplication(sys.argv[:1])
    app.setQuitOnLastWindowClosed(False)
    s, manche, curseur = Signaux(), scene.Manche(), scene.Curseur()
    s.niveau.connect(lambda n: setattr(manche, "niveau", n))
    s.bandeau.connect(lambda d: manche.poser(**d))
    s.suivre.connect(curseur.suivre)
    s.clic.connect(curseur.cliquer)
    manche.show()

    cerveau, yeux = choisir(cfg), Yeux()
    def annonce(nom, raison=""):
        if chef.micro_coupe:
            texte = "Micro coupé."
        elif chef.discussion is not None:
            texte = "Parle librement. Je ne contrôle pas le PC."
        else:
            texte = "Dis « Claude » ou « Skydive », puis ta demande."
        if raison:
            texte = raison
        s.bandeau.emit({"etat": chef._repos(), "entendu": nom, "dit": texte})
    if cfg["cerveau"] == "auto":
        cerveau.sur_changement = annonce
    if a.texte:
        voix = VoixMuette()
    else:
        from son import Oreille, Voix, micros
        voix = Voix(cfg)
    noms = Noms()
    for c in (cerveau, getattr(cerveau, "local", None), getattr(cerveau, "claude", None)):
        if c is not None:
            c.installe = applis.installees(noms)
    chef = Chef(cfg, s, cerveau, yeux, voix, noms)
    if a.discussion:
        chef.mode_discussion(True)

    if a.texte:
        s.fini.connect(app.quit)
        chef.demandes.put((a.texte, time.time(), chef.discussion))
    else:
        oreille = Oreille(cfg, noms, s.niveau.emit, chef.debut_parole, chef.phrase)
        oreille.immediat = chef.complete
        oreille.discussion = a.discussion
        def apercu(texte):
            if chef.discussion is not None and not (chef.occupe or chef.micro_coupe or chef.pendant_voix or voix.parle_en_cours):
                s.bandeau.emit({"entendu": texte + "…", "etat": "discussion"})
        oreille.sur_partiel = apercu

        def basculer():
            oui = chef.micro_coupe
            chef.micro_coupe = not oui
            oreille.activer(oui)
            if not oui:
                chef.stop("")
                chef.fin_tour = 0
            annonce(cerveau.nom)
            libelles()

        def changer_mode(oui):
            oreille.mode_discussion(oui)
            chef.mode_discussion(oui)
            annonce(cerveau.nom)

        def libelles():
            coupe.setText(("Réactiver" if chef.micro_coupe else "Désactiver") + " l'écoute" + ("\tCtrl+Alt+Espace" if 0x20 in touche.actions else ""))
            discussion.setText("Discussion mains libres" + ("\tCtrl+Alt+V" if ord("V") in touche.actions else ""))

        def demarrer():
            try:
                oreille.charger()
            except Exception as e:
                s.bandeau.emit({"etat": "coupe", "dit": f"L'écoute n'a pas démarré : {e}", "fige": True})
                return
            try:
                cerveau.chauffer()
                annonce(cerveau.nom)
                print("prêt, cerveau :", cerveau.nom, flush=True)
                if cfg["cerveau"] == "auto" and not cerveau.nom.startswith("Claude") and not original.get("connexion_proposee"):
                    original["connexion_proposee"] = True  # une seule fois : ensuite c'est dans le menu
                    enregistrer()
                    lancer_connexion()
            except CerveauIndisponible as e:
                s.bandeau.emit({"etat": chef._repos(), "dit": str(e), "fige": True})
                print(e, flush=True)
            try:
                oreille.ecouter()
            except Exception as e:
                s.bandeau.emit({"etat": "coupe", "dit": f"Micro inaccessible : {e}", "fige": True})

        def enregistrer():
            with open(os.path.join(ICI, "config.json"), "w", encoding="utf-8") as f:
                json.dump(original, f, ensure_ascii=False, indent=2)

        en_cours = threading.Lock()

        def lancer_connexion():
            def faire():
                if not en_cours.acquire(blocking=False):
                    return
                try:
                    s.bandeau.emit({"etat": chef._repos(), "dit": "Connecte-toi à Claude dans la page qui s'ouvre.", "fige": True})
                    if connecte() or se_connecter():
                        s.bandeau.emit({"etat": chef._repos(), "dit": "Connecté. Je passe sur Claude."})
                        cerveau.reessayer.set()
                    else:
                        annonce(cerveau.nom, "Pas connecté, je reste en local.")
                except CerveauIndisponible as e:
                    annonce(cerveau.nom, str(e))
                finally:
                    en_cours.release()
            threading.Thread(target=faire, daemon=True).start()

        connexion = QAction("Se connecter à Claude", app)
        connexion.triggered.connect(lambda: lancer_connexion())
        coupe = QAction(app)
        coupe.triggered.connect(lambda: basculer())
        discussion = QAction(app)
        discussion.setCheckable(True)
        discussion.setChecked(a.discussion)
        discussion.toggled.connect(changer_mode)
        quitter = QAction("Quitter", app)
        quitter.triggered.connect(app.quit)

        def monter(habit):
            """Le même menu, pour la manche et pour l'icône près de l'horloge."""
            menu = habit(QMenu())
            if cfg["cerveau"] != "claude":
                menu.addAction(discussion)
            menu.addAction(coupe)
            choix = habit(QMenu("Micro", menu))
            choix.aboutToShow.connect(lambda: remplir(choix))
            menu.addMenu(choix)
            if cfg["cerveau"] == "auto":
                menu.addAction(connexion)
                menu.aboutToShow.connect(lambda: connexion.setVisible(not cerveau.nom.startswith("Claude")))
            menu.addAction(quitter)
            return menu

        def remplir(choix):
            choix.clear()
            for _, nom in micros():
                action = choix.addAction(nom)
                action.setCheckable(True)
                action.setChecked(nom == oreille.nom_micro)
                action.triggered.connect(lambda _=False, nom=nom: prendre(nom))

        def prendre(nom):
            oreille.prendre_micro(nom)
            cfg["micro"] = original["micro"] = nom
            enregistrer()
        oreille.sur_micro = lambda nom: annonce(nom)
        menu = monter(lambda m: m)
        manche.poser_menu(monter(scene.habiller))
        plateau = QSystemTrayIcon(icone(), app)
        plateau.setToolTip("Claude en direct")
        plateau.setContextMenu(menu)
        plateau.show()
        actions = {0x20: basculer}
        if cfg["cerveau"] != "claude":
            actions[ord("V")] = discussion.toggle
        touche = Raccourci(actions)
        libelles()
        app.installNativeEventFilter(touche)
        app.aboutToQuit.connect(touche.fermer)
        threading.Thread(target=demarrer, daemon=True).start()

    code = app.exec()
    cerveau.fermer()
    yeux.fermer()
    del seul
    os._exit(code)


if __name__ == "__main__":
    main()
