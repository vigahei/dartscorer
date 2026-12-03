"""Kamera-Erkennung: Board-Kalibrierung und Dart-Erkennung."""
import time
import cv2
import numpy as np

ORDER = [20, 1, 18, 4, 13, 6, 10, 15, 2, 17, 3, 19, 7, 16, 8, 11, 14, 9, 12, 5]

# ----------------------------------------------------------------- Board-Geometrie

def gruen_maske(bild):
    hsv = cv2.cvtColor(bild, cv2.COLOR_BGR2HSV)
    H, S, V = cv2.split(hsv)
    m = ((H > 40) & (H < 90) & (S > 80) & (V > 60)).astype(np.uint8)
    return cv2.morphologyEx(m, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))


def kalibrieren(bild):
    m = gruen_maske(bild)
    n, lab, st, cen = cv2.connectedComponentsWithStats(m)
    min_fl = bild.shape[0] * bild.shape[1] * 0.00002
    blobs = [i for i in range(1, n) if st[i, 4] > min_fl]
    if len(blobs) < 21:
        return None, f"Nur {len(blobs)} gruene Felder gefunden (brauche 21)"
    pts, fl = cen[blobs], st[blobs, 4]
    top = np.argsort(fl)[::-1][:21]
    pts, fl = pts[top], fl[top]
    mitte = np.average(pts, axis=0, weights=fl)
    bi = np.argmin(np.linalg.norm(pts - mitte, axis=1))
    bull = pts[bi]
    rest = [i for i in range(21) if i != bi]
    srt = np.argsort(np.linalg.norm(pts[rest] - bull, axis=1))
    triple = [rest[i] for i in srt[:10]]
    double = [rest[i] for i in srt[10:]]
    src, dst = [bull], [(0, 0)]
    for gruppe, r in ((triple, 103.0), (double, 166.0)):
        w = [np.degrees(np.arctan2(pts[i][0] - bull[0], -(pts[i][1] - bull[1]))) % 360 for i in gruppe]
        for k, j in enumerate(np.argsort(w)):
            t = np.radians((2 * k + 1) * 18)
            src.append(pts[gruppe[j]])
            dst.append((r * np.sin(t), -r * np.cos(t)))
    H, _ = cv2.findHomography(np.float32(src), np.float32(dst))
    if H is None:
        return None, "Kalibrierung fehlgeschlagen"
    err = np.linalg.norm(cv2.perspectiveTransform(np.float32(src)[None], H)[0] - np.float32(dst), axis=1)
    if err.mean() > 4:
        return None, f"Kalibrierung ungenau ({err.mean():.1f} mm) - Board leer?"
    return H, f"Kalibriert ({err.mean():.1f} mm)"


def feld(x, y):
    """Board-Koordinaten in mm -> (Bezeichnung, Punkte, ist_double)"""
    r = np.hypot(x, y)
    if r <= 6.35:
        return "BULL", 50, True
    if r <= 15.9:
        return "25", 25, False
    if r > 170:
        return "0", 0, False
    a = np.degrees(np.arctan2(x, -y)) % 360
    s = ORDER[int(((a + 9) % 360) // 18)]
    if 99 <= r <= 107:
        return f"T{s}", 3 * s, False
    if 162 <= r <= 170:
        return f"D{s}", 2 * s, True
    return str(s), s, False


def feld_mit_alternative(x, y, radius=2.5):
    """Wie feld(), plus das wahrscheinlichste Nachbarfeld, falls der Punkt
    weniger als `radius` mm von einer Feldgrenze entfernt ist."""
    haupt = feld(x, y)
    zaehler = {}
    for r in (radius * 0.5, radius):
        for a in np.linspace(0, 2 * np.pi, 16, endpoint=False):
            f = feld(x + r * np.cos(a), y + r * np.sin(a))
            if f[0] != haupt[0]:
                zaehler[f] = zaehler.get(f, 0) + 1
    alt = max(zaehler, key=zaehler.get) if zaehler else None
    return haupt, alt


def _alt_parse(t):
    t = t.strip().upper()
    if t in ("BULL", "50", "DB"):
        return "BULL", 50, True
    if t in ("25", "SB"):
        return "25", 25, False
    if t in ("0", "MISS"):
        return "0", 0, False
    mult = {"S": 1, "D": 2, "T": 3}
    m = 1
    if t and t[0] in mult:
        m, t = mult[t[0]], t[1:]
    if t.isdigit() and 1 <= int(t) <= 20:
        s = int(t)
        name = {1: "", 2: "D", 3: "T"}[m] + str(s)
        return name, m * s, m == 2
    return None

# ----------------------------------------------------------------- Erkennung

class Erkenner:
    STABIL_FRAMES = 8        # so viele ruhige Bilder hintereinander = Bild steht still

    def __init__(self):
        self.H = None
        self.ref = None       # Bild vor dem letzten Wurf
        self.leer = None      # Bild vom leeren Board
        self.prev_klein = None
        self.ruhig = 0
        self.bewegung = 0
        self.letzte_auswertung = 0
        self.unklar_gemeldet = False
        self.letzter_tipp = []
        self.alternative = None
        self.letzte_mm = None

    def setze_kalibrierung(self, H, bild):
        self.H = H
        self.Hi = np.linalg.inv(H)
        p = cv2.perspectiveTransform(np.float32([[(0, 0), (170, 0), (0, 170), (-170, 0), (0, -170)]]), self.Hi)[0]
        self.radius_px = float(np.mean(np.linalg.norm(p[1:] - p[0], axis=1)))
        self.skala = (self.radius_px / 235.0) ** 2
        kreis = [(230 * np.sin(t), -230 * np.cos(t)) for t in np.linspace(0, 2 * np.pi, 100)]
        poly = cv2.perspectiveTransform(np.float32([kreis]), self.Hi)[0].astype(np.int32)
        self.roi = np.zeros(bild.shape[:2], np.uint8)
        cv2.fillPoly(self.roi, [poly], 1)
        self.kb = 480
        self.kh = int(self.kb * bild.shape[0] / bild.shape[1])
        self.roi_klein = cv2.resize(self.roi, (self.kb, self.kh), interpolation=cv2.INTER_NEAREST)
        self.bew_schwelle = max(4, int(self.roi_klein.sum() * 0.0008))
        self.ref = self._glatt(bild)
        self.leer = self.ref.copy()
        self.letzter_tipp = []
        self.prev_klein = None

    @staticmethod
    def _glatt(bild):
        return cv2.GaussianBlur(bild, (5, 5), 0).astype(np.int16)

    def _diff(self, a, b, thr=35):
        d = np.abs(a - b).max(axis=2).astype(np.uint8)
        m = ((d > thr) & (self.roi > 0)).astype(np.uint8)
        m = cv2.morphologyEx(m, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
        m = cv2.morphologyEx(m, cv2.MORPH_CLOSE, np.ones((9, 9), np.uint8))
        return m

    def bild(self, frame):
        """Bekommt jedes Kamerabild. Gibt Ereignis zurueck:
        None | ('dart', (name, pkt, dbl), tipp_px) | ('gezogen',) | ('unklar',)"""
        if self.H is None or frame.shape[:2] != self.roi.shape:
            return None
        klein = cv2.GaussianBlur(cv2.cvtColor(cv2.resize(frame, (self.kb, self.kh)), cv2.COLOR_BGR2GRAY), (3, 3), 0).astype(np.int16)
        if self.prev_klein is not None:
            # Bewegung = Anzahl Pixel auf dem Board, die sich seit dem letzten Bild deutlich veraendert haben
            self.bewegung = int(((np.abs(klein - self.prev_klein) > 25) & (self.roi_klein > 0)).sum())
            if self.bewegung > self.bew_schwelle:
                self.ruhig = 0
                self.unklar_gemeldet = False
            else:
                self.ruhig += 1
        self.prev_klein = klein
        if self.ruhig < self.STABIL_FRAMES or time.time() - self.letzte_auswertung < 0.3:
            return None
        self.letzte_auswertung = time.time()
        jetzt = self._glatt(frame)
        m = self._diff(self.ref, jetzt)
        flaeche = int(m.sum())
        dart_min, dart_max = 300 * self.skala, 6000 * self.skala
        if flaeche < dart_min:
            self.ref = jetzt            # nichts Neues (nur Licht-Schwankung): Referenz nachziehen
            return None
        if self._diff(self.leer, jetzt).sum() < dart_min:
            self.ref = jetzt
            self.leer = jetzt
            self.letzter_tipp = []
            return ("gezogen",)
        if flaeche > dart_max:
            if self.unklar_gemeldet:
                return None
            self.unklar_gemeldet = True
            return ("unklar",)
        tipp = self._spitze(m, self._diff(self.ref, jetzt, thr=25))
        if tipp is None:
            return None
        x, y = cv2.perspectiveTransform(np.float32([[tipp]]), self.H)[0, 0]
        self.ref = jetzt
        self.letzter_tipp.append(tuple(int(v) for v in tipp))
        self.letzte_mm = (float(x), float(y))
        haupt, alt = feld_mit_alternative(x, y)
        self.alternative = alt
        return ("dart", haupt, tipp)

    def _spitze(self, m, m_fein=None):
        """Findet die Dartspitze. m = grobe Maske (Entscheidung), m_fein = feinere Maske
        (niedrigere Schwelle, erfasst die duenne Metallspitze besser)."""
        n, lab, st, cen = cv2.connectedComponentsWithStats(m)
        if n < 2:
            return None
        gross = max(range(1, n), key=lambda i: st[i, 4])
        behalten = np.zeros_like(m)
        for i in range(1, n):
            if st[i, 4] > 20 * self.skala and np.linalg.norm(cen[i] - cen[gross]) < 150 * np.sqrt(self.skala):
                behalten[lab == i] = 1
        if m_fein is not None:
            umgebung = cv2.dilate(behalten, np.ones((15, 15), np.uint8))
            behalten = ((m_fein > 0) & (umgebung > 0)).astype(np.uint8) | behalten
        ys, xs = np.nonzero(behalten)
        pts = np.column_stack([xs, ys]).astype(float)
        c = pts.mean(axis=0)
        k = np.argmax(((pts - c) ** 2).sum(axis=1))
        grob = (pts[k] - c) / (np.linalg.norm(pts[k] - c) + 1e-6)
        # Hauptachse des Darts bestimmen (Flight -> Spitze)
        w, v = np.linalg.eigh(np.cov((pts - c).T))
        achse = v[:, 1] if v[:, 1] @ grob > 0 else -v[:, 1]
        proj = (pts - c) @ achse
        tipp = pts[proj > proj.max() - 2].mean(axis=0)
        # Spitze ein Stueck verlaengern (die duenne Metallspitze ist oft kaum sichtbar)
        return tipp + 5 * np.sqrt(self.skala) * achse

    def zuruecksetzen(self, frame):
        self.ref = self._glatt(frame)
        self.leer = self.ref.copy()
        self.letzter_tipp = []

