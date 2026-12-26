"""Voix françaises Windows → Whisper → intention. Sans micro, haut-parleur ni action Windows."""
import argparse
import json
import re
import statistics
import sys
import tempfile
import threading
import time
import wave
from pathlib import Path

import numpy as np
import win32com.client

RACINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RACINE))
import reflexes
import regles
from noms import Noms
from son import BLOC, Oreille, TAUX


CAS = [
    ("Claude, ouvre Discord.", r"OUVRE Discord"),
    ("Claude, ouvre Steam.", r"OUVRE Steam"),
    ("Claude, ouvre le navigateur DuckDuckGo.", r"OUVRE DuckDuckGo"),
    ("Claude, est-ce que tu peux baisser un peu le son ?", r"VOLUME -15"),
    ("Claude, mets le volume à vingt-cinq pour cent.", r"VOLUME 25"),
    ("Claude, mets le son à trente, euh non, à vingt pour cent.", r"VOLUME 20"),
    ("Claude, en fait, est-ce que tu pourrais me dire combien ça fait quinze fois trois ?", r"savoir"),
    ("Ouais Claude, du coup, euh, tu peux ouvrir YouTube s'il te plaît ?", r"OUVRE YouTube"),
    ("Claude, lance Steam, non, ouvre Discord plutôt.", r"OUVRE Discord"),
    ("Claude, tu m'entends ?", r"DIS Oui.*"),
    ("On se retrouve ce soir à vingt heures.", r"ignoré"),
    ("J'ai oublié de fermer la porte.", r"ignoré"),
]

PAROLES = [
    "Tu sais, en fait, j'aimerais que tu m'expliques pourquoi le ciel devient orange quand le soleil se couche.",
    "Je suis passé chez ma sœur ce matin, et du coup on a prévu d'aller au cinéma ensemble samedi soir.",
    "Je voudrais une idée de recette avec ce qui reste dans mon frigo, des œufs, des carottes et un peu de fromage.",
    "Alors, pour la réunion de demain, tu me conseilles de commencer par les résultats ou par les difficultés ?",
    "Je te parle à voix haute et j'aimerais que tu comprennes ce que je dis même si je parle vite.",
    "En gros, ce que je veux, c'est un résumé assez court, mais qui garde les détails importants.",
    "Je pensais partir en train, et puis finalement je crois que je vais prendre le bus.",
    "Dis donc, tu peux me redire le nom du personnage dont on parlait tout à l'heure ?",
]


def synthese(voix, phrase, chemin):
    flux = win32com.client.Dispatch("SAPI.SpFileStream")
    flux.Format.Type = 18
    flux.Open(str(chemin), 3)
    try:
        voix.AudioOutputStream = flux
        voix.Speak(phrase, 16)
    finally:
        flux.Close()
    with wave.open(str(chemin)) as f:
        assert (f.getframerate(), f.getnchannels(), f.getsampwidth()) == (TAUX, 1, 2)
        return np.frombuffer(f.readframes(f.getnframes()), np.int16).astype(np.float32) / 32768


def corpus(cas):
    cat = win32com.client.Dispatch("SAPI.SpObjectTokenCategory")
    cat.SetId(r"HKEY_LOCAL_MACHINE\SOFTWARE\Microsoft\Speech_OneCore\Voices", False)
    voix = win32com.client.Dispatch("SAPI.SpVoice")
    voix.Rate = 2
    bruit = np.random.default_rng(42)
    with tempfile.TemporaryDirectory() as dossier:
        for nom in ("Paul", "Julie"):
            voix.Voice = next(v for v in cat.EnumerateTokens() if nom in v.GetDescription())
            for phrase, attendu in cas:
                # La barre marque une hésitation de 640 ms, sans compter le silence produit par SAPI.
                parties = []
                for morceau in phrase.split("|"):
                    a = synthese(voix, morceau, Path(dossier) / "phrase.wav")
                    if "|" in phrase:
                        signal = np.flatnonzero(np.abs(a) > .005)
                        a = a[signal[0]:signal[-1] + 1]
                    if parties:
                        parties.append(np.zeros(TAUX * 640 // 1000, np.float32))
                    parties.append(a)
                a = np.concatenate(parties)
                yield nom, phrase, a + bruit.normal(0, .003, len(a)).astype(np.float32), attendu


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    cfg = json.loads((RACINE / "config.json").read_text(encoding="utf-8"))
    noms = Noms()
    options = argparse.ArgumentParser()
    options.add_argument("--modeles", nargs="+", default=[cfg["modele_ecoute"]])
    options.add_argument("--faisceaux", type=int, nargs="+", default=[cfg["faisceau"]])
    options.add_argument("--longues", action="store_true")
    options.add_argument("--pauses", action="store_true")
    args = options.parse_args()
    exemples = list(corpus(CAS))
    longues = list(corpus([(t, "") for t in PAROLES])) if args.longues else []
    pauses = list(corpus([("Claude, est-ce que tu peux | ouvrir Discord ?", "OUVRE Discord"),
                          ("Claude, mets le son à | trente pour cent.", "VOLUME 30")])) if args.pauses else []
    oreille = Oreille(cfg, noms, None, None, None)
    for modele in args.modeles:
        cfg["modele_ecoute"] = modele
        t = time.perf_counter()
        oreille.charger()
        if oreille.modele_actif != modele:
            raise RuntimeError(f"modèle demandé indisponible : {modele}")
        print(f"prêt en {time.perf_counter() - t:.2f} s")
        comparer(oreille, noms, exemples, args.faisceaux)
        if longues:
            discussion(oreille, longues)
        if pauses:
            avec_pauses(oreille, pauses)


def comparer(oreille, noms, exemples, faisceaux):
    for faisceau in faisceaux:
        oreille.cfg["faisceau"] = faisceau
        temps, bons = [], 0
        for voix, phrase, audio, attendu in exemples:
            t = time.perf_counter()
            texte = oreille.transcrire(audio)
            temps.append(time.perf_counter() - t)
            demande = regles.adresse(texte, False)
            if demande is None:
                resultat = "ignoré"
            else:
                ordres = reflexes.trouver(demande, noms.connu)
                resultat = " / ".join(ordres) if ordres else reflexes.question(demande) or "modèle"
            if re.fullmatch(attendu, resultat, re.I):
                bons += 1
            else:
                print(voix, phrase, "→", repr(texte), "→", resultat)
        print(f"faisceau {faisceau} | {bons}/{len(temps)} intentions | transcription médiane {statistics.median(temps):.3f} s")


def discussion(oreille, exemples):
    oreille.discussion = True
    mots = lambda t: re.findall(r"\w+", regles.plat(t))
    erreurs = total = 0
    temps = []
    for _, phrase, audio, _ in exemples:
        t = time.perf_counter()
        obtenu = mots(oreille.transcrire(audio))
        temps.append(time.perf_counter() - t)
        reference = mots(phrase)
        ligne = list(range(len(obtenu) + 1))
        for i, mot in enumerate(reference, 1):
            suite = [i]
            for j, x in enumerate(obtenu, 1):
                suite.append(min(ligne[j] + 1, suite[j - 1] + 1, ligne[j - 1] + (x != mot)))
            ligne = suite
        erreurs += ligne[-1]
        total += len(reference)
    print(f"discussion | {erreurs}/{total} erreurs de mots après normalisation | médiane {statistics.median(temps):.3f} s")
    oreille.discussion = False


def avec_pauses(oreille, exemples):
    recu = []
    oreille.sur_niveau = lambda n: None
    oreille.sur_debut = lambda: None
    oreille.sur_phrase = lambda t, fin: recu.append((t, time.time() - fin))
    oreille.immediat = lambda t: reflexes.immediat(regles.adresse(t, False) or "")
    fil = threading.Thread(target=oreille._boucle, daemon=True)
    fil.start()
    try:
        for voix, phrase, audio, attendu in exemples:
            recu.clear()
            a = np.pad(audio, (TAUX // 2, TAUX * 2))
            debut = time.monotonic()
            for i in range(0, len(a) - BLOC, BLOC):
                time.sleep(max(0, debut + (i + BLOC) / TAUX - time.monotonic()))
                oreille.file.put((a[i:i+BLOC], time.time()))
            ordre = reflexes.trouver(regles.adresse(recu[0][0], False) or "", oreille.noms.connu) if len(recu) == 1 else None
            print("OK" if ordre == [attendu] else "ÉCHEC", voix, phrase, [(t, round(d, 3)) for t, d in recu])
    finally:
        oreille.vivante = False
        fil.join(2)
        oreille.vivante = True


if __name__ == "__main__":
    main()
