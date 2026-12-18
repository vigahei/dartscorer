"""Computergegner: wirft mit einer zufaelligen Streuung um seinen Zielpunkt.
Je kleiner die Streuung, desto besser der Bot. Er spielt wie ein Mensch:
T20 fuer Punkte, im Finish-Bereich den ueblichen Checkout-Weg."""
import math
import random

from spiel import ORDER, checkout, dart

# Level -> Streuung in mm (ausgemessen per Simulation, siehe LEVEL_AVG)
STREUUNG = {1: 35, 2: 24.5, 3: 18.2, 4: 14.9, 5: 12.4, 6: 10.2, 7: 8.4, 8: 7.0, 9: 5.6, 10: 5.0}
LEVEL_AVG = {1: 25, 2: 35, 3: 45, 4: 55, 5: 65, 6: 75, 7: 85, 8: 95, 9: 105, 10: 112}   # per Simulation gemessen
LEVEL_TEXT = {1: "Anfänger", 2: "Hobby", 3: "Kneipe", 4: "Vereinsspieler", 5: "Ligaspieler",
              6: "Starker Ligaspieler", 7: "Regionale Spitze", 8: "Halbprofi", 9: "Profi", 10: "Weltklasse"}


def ziel_punkt(label):
    """Zielpunkt (x, y in mm, y nach unten) fuer ein Feld."""
    t = label.upper()
    if t == "BULL":
        return 0.0, 0.0
    if t == "25":
        return 0.0, -11.0
    r = 134.0
    if t[0] == "T":
        r, t = 103.0, t[1:]
    elif t[0] == "D":
        r, t = 166.0, t[1:]
    s = int(t)
    a = math.radians(ORDER.index(s) * 18)
    return r * math.sin(a), -r * math.cos(a)


def treffer(x, y):
    """Board-Koordinaten in mm -> Dart (mit Position fuer das Mini-Dartboard)."""
    d = _treffer(x, y)
    d["pos"] = [round(x, 1), round(y, 1)]
    return d


def _treffer(x, y):
    r = math.hypot(x, y)
    if r <= 6.35:
        return dart("BULL")
    if r <= 15.9:
        return dart("25")
    if r > 170:
        return dart("0")
    a = math.degrees(math.atan2(x, -y)) % 360
    s = ORDER[int(((a + 9) % 360) // 18)]
    if 99 <= r <= 107:
        return dart(f"T{s}")
    if 162 <= r <= 170:
        return dart(f"D{s}")
    return dart(str(s), "innen" if r < 99 else "aussen")


def ziel_waehlen(rest, darts_uebrig, inn_offen, out):
    if inn_offen:
        return "D20" if out != "straight" else "T20"
    weg = checkout(rest, darts_uebrig, out)
    if weg:
        return weg[0]
    # zu viel Rest: Punkte machen, aber nicht ueberwerfen
    if rest - 60 >= (2 if out != "straight" else 0) or rest > 60:
        return "T20"
    for s in range(20, 0, -1):
        if rest - s >= 2:
            return str(s)
    return "1"


def wurf(level, rest, darts_uebrig, inn_offen=False, out="double", rng=random):
    sigma = STREUUNG[max(1, min(10, int(level)))]
    zx, zy = ziel_punkt(ziel_waehlen(rest, darts_uebrig, inn_offen, out))
    return treffer(rng.gauss(zx, sigma), rng.gauss(zy, sigma))


# Average -> Streuung (per Simulation ausgemessen), fuer frei waehlbare Staerken (z. B. WM-Profis)
_KURVE = [(15.1, 60), (20.6, 45), (24.8, 35), (31.5, 28), (38.3, 22), (47.3, 18), (56.4, 15), (66.2, 12.5),
          (73.1, 10.5), (82.8, 9.0), (91.2, 7.5), (98.7, 6.5), (105.9, 5.5), (113.0, 4.8), (116.6, 4.5)]


def streuung_fuer_avg(avg):
    avg = max(_KURVE[0][0], min(_KURVE[-1][0], float(avg)))
    for (a1, s1), (a2, s2) in zip(_KURVE, _KURVE[1:]):
        if a1 <= avg <= a2:
            t = (avg - a1) / (a2 - a1)
            return s1 + (s2 - s1) * t
    return _KURVE[-1][1]


def wurf_avg(avg, rest, darts_uebrig, inn_offen=False, out="double", rng=random):
    sigma = streuung_fuer_avg(avg)
    zx, zy = ziel_punkt(ziel_waehlen(rest, darts_uebrig, inn_offen, out))
    return treffer(rng.gauss(zx, sigma), rng.gauss(zy, sigma))


def bull_wurf(avg, rng=random):
    """Ausbullen: ein Dart aufs Bull. Gibt (x, y) in mm zurueck."""
    sigma = streuung_fuer_avg(avg) if avg else STREUUNG[5]
    return round(rng.gauss(0, sigma), 1), round(rng.gauss(0, sigma), 1)


# ------------------------------------------------------------ Persoenlichkeiten
def _faktor(wert, staerke, mitte=7.5):
    """Wert 1..10 -> Streuungsfaktor (mitte = neutral, hoeher = besser). Bezogen auf den
    typischen Profi, damit der Gesamt-Average etwa bei seinem Listenwert bleibt."""
    return 1.0 - (float(wert) - mitte) * staerke


def form_wuerfeln(profil, rng=random):
    """Tagesform pro Match: < 1 = heiss (weniger Streuung), > 1 = kalt."""
    k = (profil or {}).get("konstanz", 7)
    f = rng.gauss(1.0, 0.012 * (11 - k))
    return max(0.86, min(1.14, f))


def form_text(f):
    if f is None:
        return None
    return "heiß" if f < 0.96 else ("kalt" if f > 1.04 else "normal")


def ziel_profil(rest, darts_uebrig, inn_offen, out, lieblingsdoppel=None):
    """Wie ziel_waehlen, bevorzugt aber das Lieblingsdoppel, wenn es sich mit einem Dart stellen laesst."""
    if lieblingsdoppel and not inn_offen and out != "straight" and darts_uebrig >= 2 and lieblingsdoppel.startswith("D"):
        wert = 2 * int(lieblingsdoppel[1:])
        if rest == wert:
            return lieblingsdoppel
        diff = rest - wert
        if 1 <= diff <= 20:
            return str(diff)
    return ziel_waehlen(rest, darts_uebrig, inn_offen, out)


def wurf_profil(avg, profil, form, rest, darts_uebrig, inn_offen=False, out="double", druck=False, nervoes=False,
                rng=random):
    """Wurf eines Profis mit Persoenlichkeit: Scoring, Doppel, Nerven, Tagesform."""
    profil = profil or {}
    ziel = ziel_profil(rest, darts_uebrig, inn_offen, out, profil.get("lieblingsdoppel"))
    sigma = streuung_fuer_avg(avg) * (form or 1.0)
    if ziel.startswith("D") or ziel == "BULL":
        sigma *= _faktor(profil.get("doppel", 7.5), 0.04)
        if druck:
            sigma *= _faktor(profil.get("nerven", 7.5), 0.06)
    else:
        sigma *= _faktor(profil.get("scoring", 7.5), 0.02)
    if nervoes:
        sigma *= 1.08
    zx, zy = ziel_punkt(ziel)
    return treffer(rng.gauss(zx, sigma), rng.gauss(zy, sigma))


def wurf_auf(ziel, avg=None, level=None, form=None, rng=random):
    """Ein Dart auf ein beliebiges Feld (fuer Cricket, Killer, Bob's 27 …)."""
    sigma = streuung_fuer_avg(avg) if avg else STREUUNG[max(1, min(10, int(level or 5)))]
    sigma *= form or 1.0
    zx, zy = ziel_punkt(ziel)
    return treffer(rng.gauss(zx, sigma), rng.gauss(zy, sigma))
