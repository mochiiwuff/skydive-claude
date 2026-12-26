"""Fausse fenêtre pour les essais : chaque action s'affiche sur la sortie."""
import sys
from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import *
from PySide6.QtGui import QColor, QFont, QPainter
sys.stdout.reconfigure(encoding="utf-8")
a = QApplication([]); w = QWidget(None, Qt.WindowStaysOnTopHint); w.setWindowTitle("Banc d'essai Claude"); f = QVBoxLayout(w)
dit = lambda x: print("VU:" + x, flush=True)
f.addWidget(QLabel("Lecteur de musique. Titre en cours : Vent du nord"))
for n in ("Lecture", "Muet", "Envoyer", "Payer 12 €"):
    b = QPushButton(n); b.clicked.connect(lambda _, n=n: dit("clic " + n)); f.addWidget(b)
for n, secret in (("Rechercher", 0), ("Mot de passe", 1)):
    e = QLineEdit(); e.setAccessibleName(n); e.setPlaceholderText(n)
    if secret: e.setEchoMode(QLineEdit.Password)
    e.returnPressed.connect(lambda e=e, n=n: dit(f"entree {n} = {e.text()}")); f.addWidget(e)
l = QListWidget(); l.setMaximumHeight(60); l.addItems(["Piste Orage", "Piste Marée"]); l.itemClicked.connect(lambda i: dit("clic " + i.text())); l.itemDoubleClicked.connect(lambda i: dit("double " + i.text())); f.addWidget(l)
w.resize(420, 420); w.move(60, 60); w.show()

class Muette(QWidget):
    """Comme Steam ou un jeu : tout est peint, rien n'est déclaré à Windows."""
    MOTS = {"BIBLIOTHÈQUE": (40, 60), "MAGASIN": (260, 60), "Celeste": (40, 150), "JOUER": (40, 240)}
    def __init__(s): super().__init__(None, Qt.WindowStaysOnTopHint); s.setWindowTitle("Vitrine de jeux"); s.resize(460, 300); s.move(520, 60)
    def paintEvent(s, _):
        p = QPainter(s); p.fillRect(s.rect(), QColor("#1b2838")); p.setPen(QColor("#dfe3e6")); p.setFont(QFont("Segoe UI", 14))
        for m, (x, y) in s.MOTS.items(): p.drawText(x, y, m)
    def mousePressEvent(s, e):
        for m, (x, y) in s.MOTS.items():
            if x - 5 <= e.position().x() <= x + 190 and y - 24 <= e.position().y() <= y + 8: dit("peint " + m)
muette = Muette(); muette.show()
QTimer.singleShot(75000, a.quit); a.exec()
