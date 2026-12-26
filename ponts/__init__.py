"""Donner un script à Blender ou à After Effects déjà ouvert, et récupérer ce qu'il a répondu."""
import ast
import ctypes
import json
import os
import re
import subprocess
import time
import uuid
from ctypes import wintypes

from yeux import SANS_FENETRE, ActionRatee

ICI = os.path.dirname(os.path.abspath(__file__))
_f = lambda n: os.path.join(ICI, n)
LOGICIELS = {"BLENDER": "blender", "AFTER": "afterfx"}

# --- ce qu'un script a le droit de faire : agir dans la scène, jamais sur les fichiers ni sur Windows ---
MODULES = {"bpy", "bmesh", "math", "mathutils", "random", "colorsys"}
NOMS_INTERDITS = {"open", "exec", "eval", "compile", "globals", "locals", "vars", "getattr", "delattr", "input", "breakpoint", "help"}
ATTRIBUTS_INTERDITS = {"os", "sys", "handlers", "timers", "driver_namespace", "utils", "preferences", "libraries", "texts", "script", "text", "file", "wm", "extensions",
                       "save", "save_render", "save_as", "unpack", "unpack_all", "filepath", "filepath_raw", "path", "as_module", "write", "load", "register_class", "export_scene",
                       "import_scene", "export_mesh", "import_mesh", "user_preferences", "msgbus"}


def verifier_blender(code):
    """La raison du refus, ou None."""
    try:
        arbre = ast.parse(code)
    except SyntaxError as e:
        return f"erreur de syntaxe ligne {e.lineno} : {e.msg}"
    for n in ast.walk(arbre):
        if isinstance(n, ast.Import) and any(a.name.split(".")[0] not in MODULES for a in n.names) or isinstance(n, ast.ImportFrom) and (n.module or "").split(".")[0] not in MODULES:
            return "seuls bpy, bmesh, math, mathutils, random et colorsys sont permis"
        if isinstance(n, ast.ImportFrom) and any(a.name in ATTRIBUTS_INTERDITS for a in n.names):
            return "cet import n'est pas permis"
        if isinstance(n, ast.While):
            return "pas de boucle while, elle peut figer Blender : prends for"
        if isinstance(n, ast.Name) and (n.id in NOMS_INTERDITS or n.id.startswith("__")):
            return f"{n.id} n'est pas permis"
        if isinstance(n, ast.Attribute) and (n.attr in ATTRIBUTS_INTERDITS or n.attr.startswith("__")):
            return f".{n.attr} n'est pas permis : pas de fichiers ni de réglages de Blender"
        if isinstance(n, ast.Constant) and isinstance(n.value, str) and ("__" in n.value or re.search(r"\bimport\b", n.value)):
            return "ce texte n'est pas permis dans un script"
    return None


AE_INTERDIT = re.compile(r"\b(File|Folder|Socket|BridgeTalk|ExternalObject|eval|Function|system|while|do|constructor|prototype|reflect|importFile|renderQueue|outputModule|executeCommand|scheduleTask|preferences|settings|"
                         r"quit|newProject|open|close|save|saveWithDialog|activate|exitCode|watchFolder|parseSwatchFile|removeUnusedFootage|reduceProject|replace(?:Source|With\w+)|include)\b|\$|__|\bapp\s*\[|\bthis\s*\[|\bproject\s*\[")
TEXTES_JS = re.compile(r'"(?:[^"\\\n]|\\.)*"|\'(?:[^\'\\\n]|\\.)*\'')


def verifier_after(code):
    if "#include" in code or "//@" in code or "#target" in code:
        return "les directives ne sont pas permises"
    m = AE_INTERDIT.search(TEXTES_JS.sub('""', code))
    return f"« {m[0]} » n'est pas permis : pas de fichiers, de réglages ni de boucle while" if m else None


def _attendre(chemin, ident, annule, limite):
    fin = time.time() + limite
    while time.time() < fin and not annule.is_set():
        try:
            with open(chemin, encoding="utf-8-sig") as f:
                d = f.read()
            tete, _, texte = d.partition("\n") if not d.startswith("{") else ("", "", "")
            r = json.loads(d) if d.startswith("{") else {"id": tete.split(" ")[0], "ok": tete.endswith(" ok"), "texte": texte}
            if r["id"] == ident:
                return r["ok"], r["texte"]
        except (OSError, ValueError, KeyError):
            pass
        annule.wait(0.05)
    return None


# --- Blender ---
def blender_pret():
    try:
        return time.time() - os.path.getmtime(_f("blender.vivant")) < 6
    except OSError:
        return False


def blender(code, annule, limite=60):
    if not blender_pret():
        raise ActionRatee("Blender n'est pas relié : la personne doit l'enregistrer, le fermer, puis dire « ouvre Blender »")
    ident = uuid.uuid4().hex
    with open(_f("blender.demande.tmp"), "w", encoding="utf-8") as f:
        json.dump({"id": ident, "quand": time.time(), "code": code}, f, ensure_ascii=False)
    os.replace(_f("blender.demande.tmp"), _f("blender.demande.json"))
    r = _attendre(_f("blender.reponse.json"), ident, annule, limite)
    if r is None:
        raise ActionRatee("Blender n'a pas répondu, il calcule peut-être encore")
    return r


def ouvrir_blender(cible):
    """Lance Blender avec le pont. Vrai si le programme a été trouvé."""
    exe = os.path.join(os.environ.get("ProgramFiles", r"C:\Program Files"), cible.partition("}\\")[2])
    if not cible.lower().endswith(("blender-launcher.exe", "blender.exe")) or not os.path.isfile(exe):
        return False
    subprocess.Popen([exe, "--python", _f("pont_blender.py")], cwd=os.path.dirname(exe), creationflags=0x00000008)
    return True


# --- After Effects ---
def _programme(main):
    """Le chemin du programme qui possède cette fenêtre."""
    k, pid, n = ctypes.WinDLL("kernel32", use_last_error=True), wintypes.DWORD(), wintypes.DWORD(1024)
    ctypes.windll.user32.GetWindowThreadProcessId(wintypes.HWND(main), ctypes.byref(pid))
    k.OpenProcess.restype = wintypes.HANDLE
    h = k.OpenProcess(0x1000, False, pid)
    if not h:
        return ""
    t = ctypes.create_unicode_buffer(1024)
    k.QueryFullProcessImageNameW(wintypes.HANDLE(h), 0, t, ctypes.byref(n))
    k.CloseHandle(wintypes.HANDLE(h))
    return t.value


def after(code, annule, fenetres, limite=30):
    f = next((f for f in fenetres if f.proc.lower() == "afterfx"), None)
    exe = _programme(f.main) if f else ""
    if not exe:
        raise ActionRatee("After Effects n'est pas ouvert")
    ident, sortie = uuid.uuid4().hex, _f("after.reponse.txt").replace("\\", "/")
    with open(_f("kit_after.jsx"), encoding="utf-8") as g:
        kit = g.read()
    corps = code if code else "__r = etat();"
    with open(_f("after.jsx"), "w", encoding="utf-8-sig") as g:
        g.write('(function () {\nvar __r = "", __ok = true;\nfunction print(x) { __r += x + "\\n"; }\n' + kit + '\napp.beginUndoGroup("Claude");\ntry {\n' + corps
                + '\n} catch (e) { __ok = false; __r = "Ligne " + (e.line || "?") + " : " + e.toString(); }\napp.endUndoGroup();\n'
                + f'var __f = new File("{sortie}"); __f.encoding = "UTF-8";\nif (__f.open("w")) {{ __f.write("{ident} " + (__ok ? "ok" : "erreur") + "\\n" + __r); __f.close(); }}\n}})();\n')
    subprocess.Popen([exe, "-r", _f("after.jsx")], creationflags=SANS_FENETRE)
    return _attendre(sortie, ident, annule, limite)
