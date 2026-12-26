"""Oreille (micro, détection de voix, Whisper sur la carte graphique) et voix (synthèse Windows). Tout reste sur le PC."""
import collections
import queue
import re
import threading
import time
from concurrent.futures import ThreadPoolExecutor

import numpy as np
import sounddevice as sd

import reflexes

TAUX, BLOC = 16000, 1024
# Phrases que Whisper invente sur du bruit.
INVENTE = re.compile(r"sous-titr|amara\.org|merci d'avoir regard|abonnez-vous|^\W*(merci|\.\.\.)?\W*$", re.I)


def micros():
    """[(index, nom)] des micros branchés, vus par WASAPI (un seul exemplaire de chacun)."""
    wasapi = next(i for i, a in enumerate(sd.query_hostapis()) if "WASAPI" in a["name"])
    return [(i, d["name"]) for i, d in enumerate(sd.query_devices()) if d["hostapi"] == wasapi and d["max_input_channels"] > 0]


def niveaux(liste, duree=1.5):
    """Volume de chaque micro. Un micro virtuel sans source, comme Camo éteint, renvoie exactement zéro."""
    mesure, flux = {i: 0.0 for i, _ in liste}, []
    for i, _ in liste:
        def suivre(b, n, t, etat, i=i):
            mesure[i] = max(mesure[i], float(np.sqrt(np.mean(b * b))))
        try:
            f = _ouvrir(i, suivre)
            f.start()
            flux.append(f)
        except sd.PortAudioError:
            pass
    time.sleep(duree)
    for f in flux:
        f.close()
    return mesure


def _ouvrir(i, rappel):
    # Windows convertit vers 16 kHz : certains casques tournent à 192 kHz.
    return sd.InputStream(samplerate=TAUX, channels=1, dtype="float32", blocksize=BLOC, device=i, callback=rappel,
                          extra_settings=sd.WasapiSettings(auto_convert=True))


class Oreille:
    def __init__(self, cfg, noms, sur_niveau, sur_debut, sur_phrase):
        self.cfg, self.noms, self.sur_niveau, self.sur_debut, self.sur_phrase = cfg, noms, sur_niveau, sur_debut, sur_phrase
        self.allumee, self.vivante, self.file = threading.Event(), True, queue.Queue()
        self.allumee.set()
        self.voulu, self.nom_micro, self.sur_micro = cfg["micro"], "", lambda nom: None
        self.changer, self.avance, self.immediat = threading.Event(), ThreadPoolExecutor(1), lambda t: False
        self.reinitialiser = threading.Event()
        self.discussion = False
        self.sur_partiel = lambda t: None

    def charger(self):
        import torch  # noqa: F401  (charge les bibliothèques CUDA dont Whisper a besoin)
        from faster_whisper import WhisperModel
        from faster_whisper.vad import get_vad_model
        self.vad = get_vad_model()
        # Du plus précis au plus léger : un jeu ouvert peut avoir pris la mémoire de la carte graphique.
        modeles = dict.fromkeys([self.cfg["modele_ecoute"], "large-v3", "large-v3-turbo"])
        candidats = [(nom, "cuda", "int8_float16") for nom in modeles]
        for nom, ou, calcul in candidats + [("small", "cuda", "float16"), ("small", "cpu", "int8")]:
            try:
                self.modele = None
                self.modele = WhisperModel(nom, device=ou, compute_type=calcul, local_files_only=True)
                self.cuda = ou == "cuda"
                self.transcrire(np.zeros(TAUX, np.float32), amorce=True)
                self.modele_actif = nom
                print("écoute :", nom, "sur", ou, flush=True)
                return
            except (RuntimeError, ValueError, OSError) as e:
                print("écoute", nom, ou, "impossible :", str(e)[:100], flush=True)
        raise RuntimeError("aucun modèle d'écoute ne se charge")

    def transcrire(self, audio, amorce=False):
        faisceau = self.cfg.get("faisceau", 1) if self.cuda else 1
        segs, _ = self.modele.transcribe(audio, language="fr", beam_size=faisceau, condition_on_previous_text=False, without_timestamps=True,
                                         hotwords="Claude, Skydive" if self.discussion else self.noms.vocabulaire, temperature=0,
                                         max_new_tokens=2 if amorce else None)
        t = " ".join(s.text.strip() for s in segs if s.no_speech_prob < 0.7 and s.avg_logprob > -1.1).strip()
        if INVENTE.search(t) or self._liste_recitee(t):
            return ""
        return t if self.discussion else self.noms.corriger(t)

    def _liste_recitee(self, t):
        """Sur du bruit, Whisper peut réciter la liste de noms qu'on lui a soufflée."""
        if t.count(",") < 3:
            return False
        noms = set(self.noms.vocabulaire.lower().split(", "))
        parties = [n.strip().lower() for n in t.strip(".").split(",")]
        return sum(n in noms for n in parties) >= max(3, len(parties) - 1)

    def ecouter(self):
        """Boucle principale, à lancer dans un fil dédié."""
        while self.vivante:
            self.allumee.wait()
            self.changer.clear()
            i, self.nom_micro = self._choisir_micro()
            print("micro :", self.nom_micro, flush=True)
            self.sur_micro(self.nom_micro)
            coupe = False
            while not self.changer.is_set():
                self.file = queue.Queue()  # rien de ce qui a été dit avant la coupure n'est gardé
                self.reinitialiser.clear()
                try:
                    with _ouvrir(i, lambda d, *_: self.file.put((d[:, 0].copy(), time.time()))):
                        self._boucle()
                except sd.PortAudioError:
                    if not coupe:
                        raise
                    break  # débranché pendant la coupure : on en choisit un autre
                self.sur_niveau(0.0)
                coupe = not self.allumee.is_set()
                if not coupe and not self.reinitialiser.is_set():
                    break
                self.allumee.wait()

    def activer(self, oui):
        """Désactivée, l'écoute ferme vraiment le micro : Windows n'indique plus qu'il sert."""
        if oui:
            self.allumee.set()
        else:
            self.allumee.clear()
            self.reinitialiser.set()

    def mode_discussion(self, oui):
        self.discussion = oui
        # Une phrase commencée en discussion ne doit jamais devenir un ordre au changement de mode.
        self.reinitialiser.set()

    def _choisir_micro(self):
        liste = micros()
        if not liste:
            raise RuntimeError("aucun micro branché")
        voulu = [x for x in liste if self.voulu and self.voulu.lower() in x[1].lower()]
        if voulu:
            return voulu[0]
        m = niveaux(liste)
        fort = max(liste, key=lambda x: m[x[0]])
        return fort

    def prendre_micro(self, nom):
        self.voulu = nom
        self.changer.set()

    def _delai(self, texte):
        if reflexes.en_suspens(texte):
            return max(self.cfg["silence_ms"], self.cfg.get("hesitation_ms", 1100))
        if self.discussion:
            if texte.rstrip().endswith("?"):
                return self.cfg["silence_ms"]
            return max(self.cfg["silence_ms"], self.cfg.get("discussion_ms", 850))
        if self.immediat(texte):
            return 250
        # Une phrase d'au moins trois mots que Whisper termine par un point est presque toujours finie.
        if len(texte.split()) >= 3 and texte.rstrip()[-1:] in ".?!" and not texte.rstrip().endswith(".."):
            return min(self.cfg["silence_ms"], self.cfg.get("fin_nette_ms", 400))
        return self.cfg["silence_ms"]

    def _boucle(self):
        avant = collections.deque(maxlen=6)
        recent = np.zeros(TAUX, np.float32)
        phrase, silence, parle, signale, muet = [], 0.0, 0, False, 0
        essai, morceaux, apercu = None, [], False
        actif = lambda: self.vivante and self.allumee.is_set() and not self.changer.is_set() and not self.reinitialiser.is_set()
        while actif():
            try:
                b = self.file.get(timeout=0.5)
            except queue.Empty:
                muet += 1
                if muet > 8:  # micro débranché : on en cherche un autre
                    return
                continue
            muet = 0
            b, quand = b if isinstance(b, tuple) else (b, time.time())
            self.sur_niveau(float(min(1.0, np.sqrt(np.mean(b * b)) * 9)))
            recent = np.concatenate([recent[BLOC:], b])
            voix = float(np.max(np.ravel(self.vad(recent[-TAUX // 2 // 512 * 512:]))[-2:])) > (0.35 if phrase else 0.55)
            if voix:
                if not phrase:
                    phrase = list(avant)
                    avant.clear()
                # On ne valide un morceau que si la personne reprend effectivement la parole.
                if essai and len(phrase) * BLOC >= 19 * TAUX:
                    morceaux.append(essai)
                    phrase = phrase[-2:]
                elif essai:
                    essai.cancel()
                parle += 1
                silence, essai, apercu = 0, None, False
                if parle == 3 and not signale:
                    signale = True
                    self.sur_debut()
            elif phrase:
                silence += BLOC / TAUX * 1000
            if voix or phrase:
                phrase.append(b)
            else:
                avant.append(b)
            if not phrase:
                continue
            # Pour les longues demandes, découper l'audio sans jamais exécuter une phrase à moitié.
            duree = len(phrase) * BLOC / TAUX
            if duree >= 26 and not silence:
                morceaux.append(self.avance.submit(self.transcrire, np.concatenate(phrase[:-1])))
                phrase = [b]
                essai = None
                continue
            if essai is None and parle >= 4 and silence >= 120:
                essai = self.avance.submit(self.transcrire, np.concatenate(phrase))
            if essai is None:
                if silence < self.cfg["silence_ms"]:
                    continue
            else:
                if silence < 250 or not essai.done():
                    continue
                t = " ".join(filter(None, (m.result() for m in [*morceaux, essai])))
                if t and silence < self._delai(t):
                    if self.discussion and not apercu and actif():
                        self.sur_partiel(t)
                        apercu = True
                    continue
                if t and actif():
                    self.sur_phrase(t, quand - silence / 1000)
            phrase, silence, parle, signale, essai, morceaux = [], 0.0, 0, False, None, []


class Voix:
    def __init__(self, cfg):
        self.cfg, self.file, self.parle_en_cours = cfg, queue.Queue(), False
        self.derniere_fin, self.generation, self.verrou = 0.0, 0, threading.Lock()
        threading.Thread(target=self._boucle, daemon=True).start()

    def dire(self, texte):
        with self.verrou:
            self.parle_en_cours = True
            self.file.put((self.generation, texte))

    def taire(self):
        with self.verrou:
            self.generation += 1
            self.parle_en_cours = False

    def _synthetiseur(self):
        import win32com.client
        cat = win32com.client.Dispatch("SAPI.SpObjectTokenCategory")
        cat.SetId(r"HKEY_LOCAL_MACHINE\SOFTWARE\Microsoft\Speech_OneCore\Voices", False)
        v = win32com.client.Dispatch("SAPI.SpVoice")
        choix = [t for t in cat.EnumerateTokens() if self.cfg["voix"].lower() in t.GetDescription().lower()]
        if choix:
            v.Voice = choix[0]
        v.Rate = self.cfg["vitesse_voix"]
        return v

    def _boucle(self):
        import pythoncom
        pythoncom.CoInitialize()
        v = None
        while True:
            generation, t = self.file.get()
            if generation != self.generation:
                continue
            try:
                if v is None:
                    v = self._synthetiseur()
                v.Speak(t, 1 | 16)  # asynchrone, texte brut
                while not v.WaitUntilDone(30):
                    if generation != self.generation:
                        v.Speak("", 1 | 2)
                        break
            except pythoncom.com_error as erreur:
                print("Voix Windows indisponible :", erreur, flush=True)
                v = None
            finally:
                with self.verrou:
                    self.derniere_fin = time.time()
                    if generation == self.generation:
                        self.parle_en_cours = not self.file.empty()
