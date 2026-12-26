"""Niveau de chaque micro, tous écoutés en même temps. Rien n'est enregistré."""
import sys, time, numpy as np, sounddevice as sd
sys.stdout.reconfigure(encoding="utf-8")
api = sd.query_hostapis(); D = sd.query_devices(); flux = []; niv = {}
print("défaut :", D[sd.default.device[0]]["name"])
for i, d in enumerate(D):
    if d["max_input_channels"] < 1 or api[d["hostapi"]]["name"] != "Windows WASAPI": continue
    niv[i] = []
    try:
        s = sd.InputStream(device=i, channels=d["max_input_channels"], samplerate=int(d["default_samplerate"]), dtype="float32",
                           callback=lambda b, n, t, st, i=i: niv[i].append(float(np.sqrt(np.mean(b * b)))))
        s.start(); flux.append(s)
    except Exception as e: niv[i] = str(e)[:80]
time.sleep(float(sys.argv[1]) if len(sys.argv) > 1 else 10)
for i, v in niv.items():
    db = lambda x: round(20 * np.log10(max(x, 1e-7)))
    print(i, D[i]["name"], int(D[i]["default_samplerate"]), "Hz |", v if isinstance(v, str) else f"fond {db(np.percentile(v,20))} dB, max {db(max(v))} dB" if v else "aucun son reçu")
