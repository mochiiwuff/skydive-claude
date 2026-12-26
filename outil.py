"""Chemin du programme facultatif qui cherche des fichiers et lit l'état du PC, donné par "outil_fichiers" dans config.json."""
import json
import os

try:
    with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "config.json"), encoding="utf-8") as f:
        OUTIL = os.path.expanduser(json.load(f).get("outil_fichiers", ""))
except (OSError, ValueError):
    OUTIL = ""
