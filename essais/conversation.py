"""Rejoue trois tours de discussion à vitesse réelle. Audio synthétique dans les deux sens."""
import json
import re
import threading
import time
from itertools import islice
from types import SimpleNamespace

import numpy as np
import win32com.client

from voix_locale import BLOC, RACINE, TAUX, Noms, Oreille, corpus
from app import Chef
from cerveau import Local
from son import Voix


class VoixMemoire(Voix):
    """Redirige la vraie synthèse SAPI vers la RAM, sans lecture sur les haut-parleurs."""
    def _synthetiseur(self):
        v = super()._synthetiseur()
        memoire = win32com.client.Dispatch("SAPI.SpMemoryStream")
        memoire.Format.Type = 18
        v.AudioOutputStream = memoire
        def attendre(ms):
            termine = v.WaitUntilDone(ms)
            if termine:
                self.octets = len(memoire.GetData())
            return termine
        return SimpleNamespace(Speak=v.Speak, WaitUntilDone=attendre)

    def dire(self, texte):
        self.depart = self.depart or time.monotonic()
        super().dire(texte)


def main():
    cfg = json.loads((RACINE / "config.json").read_text(encoding="utf-8"))
    noms, cerveau = Noms(), Local(cfg)
    cerveau.PORT = 18964
    voix = VoixMemoire(cfg)
    fini = threading.Event()
    signaux = SimpleNamespace(bandeau=SimpleNamespace(emit=lambda d: None), fini=SimpleNamespace(emit=fini.set))
    chef = Chef(cfg, signaux, cerveau, None, voix, noms)
    chef.mode_discussion(True)
    oreille = Oreille(cfg, noms, lambda n: None, chef.debut_parole, chef.phrase)
    oreille.discussion = True
    echanges = [
        ("Mon chat s'appelle Biscotte. Retiens son nom.", r"."),
        ("Comment s'appelle mon chat déjà ?", "biscotte"),
        ("Combien font quinze fois trois ?", r"45|quarante[- ]cinq"),
    ]
    try:
        oreille.charger()
        cerveau.chauffer()
        threading.Thread(target=oreille._boucle, daemon=True).start()
        for tour, (nom, _, audio, attendu) in enumerate(islice(corpus(echanges), len(echanges)), 1):
            fini.clear()
            voix.depart = None
            voix.octets = 0
            dernier = np.flatnonzero(np.abs(audio) > .02)[-1]
            audio = np.pad(audio[:dernier + 1], (TAUX // 2, TAUX * 2))
            debut = time.monotonic()
            fin = debut + (TAUX // 2 + dernier + 1) / TAUX
            for i in range(0, len(audio) - BLOC, BLOC):
                time.sleep(max(0, debut + (i + BLOC) / TAUX - time.monotonic()))
                oreille.file.put((audio[i:i+BLOC], time.time()))
            if not fini.wait(10):
                raise RuntimeError("Aucune réponse à la phrase synthétique")
            limite = time.monotonic() + 10
            while voix.parle_en_cours and time.monotonic() < limite:
                time.sleep(.02)
            assert not voix.parle_en_cours and voix.depart and voix.octets > 0
            texte = " ".join(chef.dits)
            print(nom, repr(chef.demande), "→", texte, f"| première phrase vers SAPI en {voix.depart - fin:.3f} s")
            assert re.search(attendu, texte, re.I) and not chef.ordres
            assert voix.depart >= fin and len(chef.discussion) == tour, "réponse trop tôt ou phrase coupée"
    finally:
        oreille.vivante = False
        cerveau.fermer()


if __name__ == "__main__":
    main()
