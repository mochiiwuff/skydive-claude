"""python lance_tests.py [module...] : lance les fonctions test_* de chaque module et résume."""
import glob, importlib, os, sys, traceback
sys.stdout.reconfigure(encoding="utf-8"); rate = total = 0
for m in sys.argv[1:] or sorted(f[:-3] for f in glob.glob("test_*.py")):
    M = importlib.import_module(m)
    for k, f in list(vars(M).items()):
        if k.startswith("test_") and callable(f):
            total += 1
            try: f()
            except Exception as e: rate += 1; print("RATE", m, k, "|", str(e)[:400] or traceback.format_exc()[-300:])
print(total - rate, "/", total, "tests"); sys.stdout.flush(); os._exit(bool(rate))
