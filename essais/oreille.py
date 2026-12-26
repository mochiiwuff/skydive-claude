"""Voix de synthèse -> détection -> Whisper, au rythme réel. Mesure le délai après le dernier son."""
import json, os, sys, threading, time, wave
import numpy as np, win32com.client
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, R); sys.stdout.reconfigure(encoding="utf-8")
import son, regles, reflexes
cfg = json.load(open(R + "/config.json", encoding="utf-8")); recu = []
from noms import Noms
o = son.Oreille(cfg, Noms(), lambda n: None, lambda: None, lambda t, f: recu.append((t, time.time())))
# Même règle que dans l'app : une phrase complète n'attend pas la fin du silence.
o.immediat = lambda t: bool(regles.adresse(t, False)) and reflexes.immediat(regles.adresse(t, False))
t = time.time(); o.charger(); print("chargement", round(time.time() - t, 1), "s")
threading.Thread(target=o._boucle, daemon=True).start()
cat = win32com.client.Dispatch("SAPI.SpObjectTokenCategory"); cat.SetId(r"HKEY_LOCAL_MACHINE\SOFTWARE\Microsoft\Speech_OneCore\Voices", False)
for nom, p in (("Paul", "Claude, ouvre Marvel Rivals."), ("Julie", "Claude, ouvre DuckDuckGo."), ("Paul", "Ouais Claude, ouvre DuckDuckGo et tout."), ("Julie", "Claude, coupe le son de la vidéo."), ("Paul", "Claude, retourne sur Discord."), ("Julie", "Claude, reviens sur Steam."), ("Paul", "Claude, ouvre YouTube et mets une vidéo de Squeezie."), ("Julie", "Claude, clique sur la deuxième vidéo."), ("Julie", "On se retrouve ce soir vers vingt heures."), ("Paul", "Stop !")):
    s = win32com.client.Dispatch("SAPI.SpVoice"); s.Voice = [v for v in cat.EnumerateTokens() if nom in v.GetDescription()][0]
    f = win32com.client.Dispatch("SAPI.SpFileStream"); f.Format.Type = 18; w = os.path.join(os.environ["TEMP"], "essai_oreille.wav"); f.Open(w, 3); s.AudioOutputStream = f; s.Speak(p); f.Close()
    a = np.frombuffer(wave.open(w).readframes(10**8), np.int16).astype(np.float32) / 32768
    der = np.nonzero(np.abs(a) > .01)[0][-1]; a = np.concatenate([np.zeros(8000, np.float32), a[:der], np.zeros(24000, np.float32)]) + np.random.randn(der + 32000).astype(np.float32) * .001
    recu.clear(); fin = None
    for i in range(0, len(a) - 1024, 1024):
        o.file.put(a[i:i + 1024]); time.sleep(.064)
        if fin is None and i >= 8000 + der: fin = time.time()
    time.sleep(.3); print(repr(p), "->", [x for x, _ in recu], "| délai", [round(z - fin, 2) for _, z in recu], "| pour Claude :", [regles.adresse(x, False) for x, _ in recu], "| stop", [regles.est_stop(x) for x, _ in recu])
