"""Trefferbild: speichert, wo jeder Dart eines Spielers steckt (aus der Kamera-Erkennung), und wertet es aus.
Koordinaten in mm, x nach rechts, y nach unten, Mitte = Bull (wie bei der Erkennung)."""
import json
import math
import os
import threading
import time

import bot

HIER = os.path.dirname(os.path.abspath(__file__))
DATEI = os.path.join(HIER, "treffer.json")
MAX_PRO_SPIELER = 6000
_lock = threading.Lock()
_daten = None


def _laden():
    global _daten
    if _daten is None:
        try:
            with open(DATEI, encoding="utf-8") as f:
                _daten = json.load(f)
        except Exception:
            _daten = {}
    return _daten


def _speichern():
    tmp = DATEI + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(_daten, f, separators=(",", ":"))
    os.replace(tmp, DATEI)


def ziel_raten(rest):
    """Worauf hat der Spieler wohl gezielt? (X01: Rest vor dem Dart)"""
    if rest is None:
        return None
    if rest > 170 or rest >= 100:
        return "t20"                    # Punkte machen
    if rest <= 40 and rest % 2 == 0:
        return "d"                      # Doppel zum Auschecken
    return None


def eintragen(name, pos, rest=None):
    if not name or not pos:
        return
    with _lock:
        d = _laden()
        liste = d.setdefault(name, [])
        liste.append([round(pos[0], 1), round(pos[1], 1), ziel_raten(rest), int(time.time())])
        if len(liste) > MAX_PRO_SPIELER:
            del liste[:len(liste) - MAX_PRO_SPIELER]
        try:
            _speichern()
        except Exception as e:
            print("Trefferbild nicht gespeichert:", e)


def umbenennen(alt, neu):
    with _lock:
        d = _laden()
        if alt in d:
            d.setdefault(neu, []).extend(d.pop(alt))
            _speichern()


def loeschen(name):
    with _lock:
        d = _laden()
        if d.pop(name, None) is not None:
            _speichern()


def auswertung(name, tage=None, filt="alle"):
    with _lock:
        liste = list(_laden().get(name, []))
    if tage:
        grenze = time.time() - tage * 86400
        liste = [p for p in liste if p[3] >= grenze]
    gesamt = len(liste)
    if filt == "t20":
        liste = [p for p in liste if p[2] == "t20"]
    elif filt == "doppel":
        liste = [p for p in liste if p[2] == "d"]
    punkte = [[p[0], p[1]] for p in liste[-2500:]]
    aus = dict(punkte=punkte, anzahl=len(liste), gesamt=gesamt)
    t20 = [p for p in liste if p[2] == "t20"] if filt != "doppel" else []
    if len(t20) >= 15:
        zx, zy = bot.ziel_punkt("T20")
        zaehl = {"T20": 0, "20": 0, "5": 0, "1": 0, "rest": 0}
        for x, y, *_ in t20:
            lab = bot._treffer(x, y)["label"]
            seg = lab.lstrip("TD")
            if lab == "T20":
                zaehl["T20"] += 1
            elif seg == "20":
                zaehl["20"] += 1
            elif seg in ("5", "12"):
                zaehl["5"] += 1
            elif seg in ("1", "18"):
                zaehl["1"] += 1
            else:
                zaehl["rest"] += 1
        n = len(t20)
        dx = sum(p[0] for p in t20) / n - zx
        dy = sum(p[1] for p in t20) / n - zy
        abst = sum(math.hypot(p[0] - zx, p[1] - zy) for p in t20) / n
        richtung = []
        if abs(dx) >= 3:
            richtung.append("nach links" if dx < 0 else "nach rechts")
        if abs(dy) >= 3:
            richtung.append("etwas zu tief" if dy > 0 else "etwas zu hoch")
        aus["t20"] = dict(anzahl=n, anteile={k: round(100 * v / n) for k, v in zaehl.items()},
                          abstand=round(abst), richtung=richtung)
    return aus
