"""Checkout-Weg nach der eigenen Trefferquote.

Aus den echten Dartpositionen (Trefferbild, mm genau) wird geschaetzt, wie jemand streut: wie weit und in welche
Richtung die Darts um den Zielpunkt liegen. Damit rechnet ein Durchlauf ueber alle Reste aus, auf welches Feld
man mit dem naechsten Dart zielen sollte, damit die Chance auf das Auschecken in DIESER Aufnahme am groessten
ist, und wie gross sie ist. Ohne genug Daten (unter 60 Darts auf die T20) gibt es keine Empfehlung."""
import math
import threading
import time

import numpy as np

import bot
import treffer
from spiel import ORDER, checkout

MIN_DARTS = 60
PROBEN = 1500
_cache = {}
_lock = threading.Lock()

ZIELE = (["BULL", "25"] + [f"T{s}" for s in range(1, 21)] + [f"D{s}" for s in range(1, 21)] +
         [str(s) for s in range(1, 21)])


def _wert(label):
    if label == "BULL":
        return 50, True
    if label == "25":
        return 25, False
    if label == "0":
        return 0, False
    if label[0] == "T":
        return 3 * int(label[1:]), False
    if label[0] == "D":
        return 2 * int(label[1:]), True
    return int(label), False


def _felder(x, y):
    """Vektorisierte Version von bot._treffer: Arrays x, y (mm) -> Liste von Labels."""
    r = np.hypot(x, y)
    a = np.degrees(np.arctan2(x, -y)) % 360
    seg = np.array(ORDER)[(((a + 9) % 360) // 18).astype(int)]
    aus = []
    for ri, si in zip(r, seg):
        if ri <= 6.35:
            aus.append("BULL")
        elif ri <= 15.9:
            aus.append("25")
        elif ri > 170:
            aus.append("0")
        elif 99 <= ri <= 107:
            aus.append(f"T{si}")
        elif 162 <= ri <= 170:
            aus.append(f"D{si}")
        else:
            aus.append(str(si))
    return aus


def modell(name):
    """(Versatz, Kovarianz, Anzahl) der Wuerfe auf die T20 – oder None bei zu wenig Daten."""
    with treffer._lock:
        liste = [p for p in treffer._laden().get(name, []) if p[2] == "t20"][-1500:]
    if len(liste) < MIN_DARTS:
        return None
    zx, zy = bot.ziel_punkt("T20")
    d = np.array([[p[0] - zx, p[1] - zy] for p in liste], dtype=float)
    # Ausreisser (Fehlerkennung, Abpraller) daempfen: alles ueber 120 mm weg zaehlt nicht
    d = d[np.hypot(d[:, 0], d[:, 1]) < 120]
    if len(d) < MIN_DARTS:
        return None
    return d.mean(axis=0), np.cov(d.T) + np.eye(2) * 1.0, len(d)


def _verteilungen(versatz, kov, seed=7):
    rng = np.random.default_rng(seed)
    proben = rng.multivariate_normal(versatz, kov, PROBEN)
    vert = {}
    for z in ZIELE:
        zx, zy = bot.ziel_punkt(z)
        labels = _felder(proben[:, 0] + zx, proben[:, 1] + zy)
        h = {}
        for l in labels:
            h[l] = h.get(l, 0) + 1
        vert[z] = [(l, n / PROBEN) + _wert(l) for l, n in h.items()]     # (label, p, wert, ist_doppel)
    return vert


def _tabelle(vert, out="double"):
    """P[darts][rest] = beste Chance, in dieser Aufnahme auszuchecken; Z[darts][rest] = Ziel dafuer."""
    P = {0: np.zeros(171)}
    Z = {}
    for k in (1, 2, 3):
        P[k] = np.zeros(171)
        Z[k] = [None] * 171
        for rest in range(2, 171):
            beste, bz = 0.0, None
            for z, ausg in vert.items():
                w = 0.0
                for _, p, wert, doppel in ausg:
                    neu = rest - wert
                    if neu == 0 and (doppel or out != "double"):
                        w += p
                    elif neu >= 2 or (neu == 1 and out != "double"):
                        w += p * P[k - 1][neu]
                if w > beste:
                    beste, bz = w, z
            P[k][rest], Z[k][rest] = beste, bz
    return P, Z, vert


def _rechnen(name):
    m = modell(name)
    if m is None:
        return None
    P, Z, vert = _tabelle(_verteilungen(m[0], m[1]))
    return dict(P=P, Z=Z, vert=vert, n=m[2], zeit=time.time())


def vorbereiten(name):
    """Im Hintergrund rechnen (dauert ein paar Sekunden), Ergebnis haelt 30 Minuten."""
    with _lock:
        e = _cache.get(name)
        if e and (e == "laeuft" or time.time() - e["zeit"] < 1800):
            return
        _cache[name] = "laeuft"

    def los():
        try:
            erg = _rechnen(name)
        except Exception as ex:
            print("Persoenlicher Checkout:", ex)
            erg = None
        with _lock:
            _cache[name] = erg if erg else dict(zeit=time.time(), P=None)
    threading.Thread(target=los, daemon=True).start()


def _chance_mit(t, rest, darts, z):
    w = 0.0
    for _, p, wert, doppel in t["vert"][z]:
        neu = rest - wert
        if neu == 0 and doppel:
            w += p
        elif neu >= 2:
            w += p * t["P"][darts - 1][neu]
    return w


def empfehlung(name, rest, darts, out="double"):
    """dict(weg=[...], chance=Prozent, standard=Prozent des ueblichen Wegs) oder None (noch nicht gerechnet,
    zu wenig Daten, kein Doppel-Out oder kein Unterschied zum ueblichen Weg)."""
    if out != "double" or not 2 <= rest <= 170 or not 1 <= darts <= 3:
        return None
    with _lock:
        t = _cache.get(name)
    if not isinstance(t, dict) or t.get("P") is None:
        vorbereiten(name)
        return None
    if t["P"][darts][rest] <= 0.005:
        return None
    # Geplanter Weg: jeweils das beste Ziel, angenommen es wird getroffen
    weg, r, k = [], rest, darts
    while k > 0 and r >= 2:
        z = t["Z"][k][r]
        if z is None:
            break
        weg.append(z)
        wert, doppel = _wert(z)
        r -= wert
        k -= 1
        if r == 0 and doppel:
            break
    komplett = r == 0
    if not komplett:
        weg = weg[:1]           # kein glatter Weg (z. B. erst Rest stellen): nur das naechste Ziel zeigen
    chance = t["P"][darts][rest]
    std = checkout(rest, darts, out)
    standard = _chance_mit(t, rest, darts, std[0]) if std else None
    return dict(weg=weg, chance=round(100 * chance), standard=round(100 * standard) if standard is not None else None,
                gleich=bool(std) and std[0] == weg[0], komplett=komplett)
