"""Compare des réglages Whisper sur des noms d'applis dits par les voix françaises, avec du bruit de fond."""
import os, subprocess, sys, time, wave
import numpy as np, win32com.client
sys.stdout.reconfigure(encoding="utf-8")
from faster_whisper import WhisperModel
import torch
PH = ["Claude, ouvre Marvel Rivals.", "Claude, ouvre DuckDuckGo.", "Ouais Claude, lance Discord et tout.", "Claude, va sur YouTube.", "Claude, ouvre Steam.", "Claude, lance Valorant."]
CLE = ["marvel rivals", "duckduckgo", "discord", "youtube", "steam", "valorant"]
cat = win32com.client.Dispatch("SAPI.SpObjectTokenCategory"); cat.SetId(r"HKEY_LOCAL_MACHINE\SOFTWARE\Microsoft\Speech_OneCore\Voices", False)
A = []
for n in ("Paul", "Julie"):
    for p in PH:
        s = win32com.client.Dispatch("SAPI.SpVoice"); s.Voice = [v for v in cat.EnumerateTokens() if n in v.GetDescription()][0]; s.Rate = 2
        f = win32com.client.Dispatch("SAPI.SpFileStream"); f.Format.Type = 18; w = os.path.join(os.environ["TEMP"], "ecoute.wav"); f.Open(w, 3); s.AudioOutputStream = f; s.Speak(p); f.Close()
        a = np.frombuffer(wave.open(w).readframes(10**8), np.int16).astype(np.float32) / 32768
        A.append(a + np.random.default_rng(0).normal(0, .012, len(a)).astype(np.float32))
VOC = "Claude, Marvel Rivals, DuckDuckGo, Discord, YouTube, Steam, Valorant, Spotify, Roblox Studio, Blender, Notepad++, OneNote"
m = sys.argv[1]
M = WhisperModel(m, device="cuda", compute_type="float16" if m == "small" else "int8_float16", local_files_only=True)
print(m, subprocess.run("nvidia-smi --query-gpu=memory.free --format=csv,noheader", capture_output=True, text=True, shell=True).stdout.strip(), "libres")
for nom, o in (("sans liste", dict(hotwords="Claude", beam_size=1)), ("avec liste", dict(hotwords=VOC, beam_size=1)), ("liste+beam5", dict(hotwords=VOC, beam_size=5))):
    bon, rate, T = 0, [], []
    for i, a in enumerate(A):
        t = time.time(); seg, _ = M.transcribe(a, language="fr", condition_on_previous_text=False, without_timestamps=True, temperature=0, **o); x = " ".join(s.text.strip() for s in seg); T.append(time.time() - t)
        k = CLE[i % len(CLE)]; ok = k.replace(" ", "") in x.lower().replace(" ", ""); bon += ok
        if not ok: rate.append(x)
    print(f"  {nom}: {bon}/{len(A)}, médian {np.median(T):.2f} s |", rate)
