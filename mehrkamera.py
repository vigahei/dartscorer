"""Mehrkamera-Erkennung fuer Ringkameras (schraeger Blick uebers Board).

Kalibrierung: pro Kamera automatisch ueber die gruenen und roten Ringfelder. Einzige Angabe:
welche Zahl bei dieser Kamera vorne (unten im Bild) liegt. Modell = Linsenverzeichnung (k1) + Homographie.
Erkennung: jede Kamera findet den neuen Dart als laengliches Objekt und dessen unteres Ende (= Spitze im Board).
Fusion: Die Unsicherheit einer Kamera liegt fast nur entlang der Dartachse im Bild. Jede Kamera liefert
daher eine Linie im Board, der Dart sitzt im Schnittpunkt der Linien.
"""
import json
import os
import shutil
import sys
import threading
import time
from collections import deque
from concurrent.futures import ThreadPoolExecutor

import cv2
import numpy as np
from scipy.optimize import least_squares

from erkennung import ORDER, feld, feld_mit_alternative


def kamera_oeffnen(i, versuch=0):
    """USB-Kamera oeffnen mit dem passenden Treiber: Mac AVFoundation, Windows DirectShow
    (oeffnet schneller und kann MJPG mit mehreren Kameras gleichzeitig), sonst Standard.
    Windows: liefert DirectShow kein Bild, wird abwechselnd Media Foundation probiert."""
    if sys.platform == "darwin":
        return cv2.VideoCapture(i, cv2.CAP_AVFOUNDATION)
    if sys.platform.startswith("win"):
        return cv2.VideoCapture(i, cv2.CAP_MSMF if versuch % 2 else cv2.CAP_DSHOW)
    return cv2.VideoCapture(i)

HIER = os.path.dirname(os.path.abspath(__file__))
KALIB_DATEI = os.path.join(HIER, "kalibrierung.json")
KI_ORDNER = os.path.join(HIER, "ki_daten")        # Trainingsdaten fuer eine spaetere KI (bleibt auf dem Rechner)
KI_MIN_FREI_GB = 5                                 # so viel Platz bleibt immer frei
GRUEN = [s for k, s in enumerate(ORDER) if k % 2 == 1]
BREITE, HOEHE, FPS = 1280, 720, 15


def winkel_von(zahl):
    return ORDER.index(int(zahl)) * 18.0


def bpt(r, a):
    t = np.radians(a)
    return np.array([r * np.sin(t), -r * np.cos(t)])


# ---------------------------------------------------------------- Kamera-Modell
class Modell:
    """Bildpunkt -> Board (mm): radiale Entzerrung (k1) und Homographie."""

    def __init__(self, H, k1, w, h):
        self.H = np.array(H, float)
        self.k1 = float(k1)
        self.w, self.h = w, h
        self.cx, self.cy = w / 2, h / 2
        self.f = w / 2 / np.tan(np.radians(50))   # 100 Grad Bildwinkel

    def _entzerren(self, p):
        p = np.asarray(p, float).reshape(-1, 2)
        x, y = (p[:, 0] - self.cx) / self.f, (p[:, 1] - self.cy) / self.f
        fk = 1 + self.k1 * (x * x + y * y)
        return np.column_stack([x * fk, y * fk])

    def bild_zu_board(self, p):
        q = np.column_stack([self._entzerren(p), np.ones(len(np.asarray(p).reshape(-1, 2)))]) @ self.H.T
        return q[:, :2] / q[:, 2:3]

    def board_zu_bild(self, p):
        p = np.asarray(p, float).reshape(-1, 2)
        q = np.column_stack([p, np.ones(len(p))]) @ np.linalg.inv(self.H).T
        xu = q[:, :2] / q[:, 2:3]
        xd = xu.copy()
        for _ in range(20):
            xd = xu / (1 + self.k1 * (xd ** 2).sum(1, keepdims=True))
        return np.column_stack([xd[:, 0] * self.f + self.cx, xd[:, 1] * self.f + self.cy])

    def gueltig_maske(self, w, h, rmax, schritt=4):
        """Maske der Bildpunkte, die auf dem Board innerhalb rmax liegen. Punkte jenseits des Horizonts
        (Raum hinter dem Board, Spieler) werden ausgeschlossen, auch wenn die Homographie sie
        rechnerisch irgendwo aufs Board klappt."""
        ys, xs = np.mgrid[0:h:schritt, 0:w:schritt]
        p = np.column_stack([xs.ravel(), ys.ravel()]).astype(float)
        q = np.column_stack([self._entzerren(p), np.ones(len(p))]) @ self.H.T
        mitte = self.board_zu_bild([(0.0, 0.0)])
        qm = np.append(self._entzerren(mitte)[0], 1.0) @ self.H.T
        vorne = np.sign(q[:, 2]) == np.sign(qm[2])
        b = q[:, :2] / q[:, 2:3]
        ok = vorne & (np.hypot(b[:, 0], b[:, 1]) <= rmax)
        klein = ok.reshape(ys.shape).astype(np.uint8)
        return cv2.resize(klein, (w, h), interpolation=cv2.INTER_NEAREST)

    def auf_board(self, p, rmax=250):
        """Liegt der Bildpunkt vor dem Horizont und hoechstens rmax mm vom Bull entfernt?"""
        p = np.asarray(p, float).reshape(1, 2)
        q = np.append(self._entzerren(p)[0], 1.0) @ self.H.T
        qm = np.append(self._entzerren(self.board_zu_bild([(0.0, 0.0)]))[0], 1.0) @ self.H.T
        if np.sign(q[2]) != np.sign(qm[2]):
            return False
        return bool(np.hypot(q[0] / q[2], q[1] / q[2]) <= rmax)

    def als_dict(self):
        return dict(H=self.H.tolist(), k1=self.k1, w=self.w, h=self.h)

    @staticmethod
    def aus_dict(d):
        return Modell(d["H"], d["k1"], d["w"], d["h"])


# ---------------------------------------------------------------- Kalibrierung
def masken(bild):
    hsv = cv2.cvtColor(cv2.GaussianBlur(bild, (3, 3), 0), cv2.COLOR_BGR2HSV)
    H, S, V = [c.astype(int) for c in cv2.split(hsv)]
    g = ((H > 38) & (H < 92) & (S > 60) & (V > 45)).astype(np.uint8)
    r = (((H < 9) | (H > 165)) & (S > 80) & (V > 50)).astype(np.uint8)
    k = np.ones((3, 3), np.uint8)
    return cv2.morphologyEx(g, cv2.MORPH_OPEN, k), cv2.morphologyEx(r, cv2.MORPH_OPEN, k)


def _blobs(m, minfl=25):
    n, lab, st, cen = cv2.connectedComponentsWithStats(m)
    return [(cen[i], st[i, 4], i) for i in range(1, n) if st[i, 4] >= minfl], lab


def _bull(g, r):
    gb, lab = _blobs(g, 30)
    rd = cv2.dilate(r, np.ones((5, 5), np.uint8))
    kand = []
    for c, fl, i in gb:
        x, y = int(round(c[0])), int(round(c[1]))
        if 0 <= y < r.shape[0] and 0 <= x < r.shape[1] and rd[y, x] and fl < 0.01 * g.size:
            ys, xs = np.nonzero(lab == i)
            if 1.2 < (xs.max() - xs.min() + 1) / max(ys.max() - ys.min() + 1, 1) < 12:
                kand.append((fl, c))
    return max(kand, key=lambda k: k[0])[1] if kand else None


def _strahlen(g, bull):
    gb, _ = _blobs(g, 25)
    pts = []
    for c, fl, i in gb:
        d = c - bull
        if np.hypot(*d) >= 15:
            pts.append((np.degrees(np.arctan2(d[1], d[0])) % 360, np.hypot(*d), fl, c))
    pts.sort(key=lambda p: p[0])
    gruppen = []
    for p in pts:
        if gruppen and abs(((p[0] - gruppen[-1][-1][0]) + 180) % 360 - 180) < 4:
            gruppen[-1].append(p)
        else:
            gruppen.append([p])
    if len(gruppen) > 1 and abs(((gruppen[0][0][0] - gruppen[-1][-1][0]) + 180) % 360 - 180) < 4:
        gruppen[0] = gruppen.pop() + gruppen[0]
    strahlen = []
    for grp in gruppen:
        grp = sorted(grp, key=lambda p: p[1])
        if len(grp) < 2:
            continue
        k = int(np.argmax(np.diff([p[1] for p in grp]))) + 1

        def mittel(ps):
            f = np.array([p[2] for p in ps], float)
            return (np.array([p[3] for p in ps]) * f[:, None]).sum(0) / f.sum()
        t, d = mittel(grp[:k]), mittel(grp[k:])
        strahlen.append(dict(winkel=np.degrees(np.arctan2(d[1] - bull[1], d[0] - bull[0])) % 360, t=t, d=d))
    return strahlen


def _ziele():
    z = [((0.0, 0.0), "g")]
    for k in range(20):
        for rr in (103.0, 166.0):
            z.append((tuple(bpt(rr, k * 18)), "g" if k % 2 else "r"))
    return z


def _verfeinern(bild, m, g, r, runden=3):
    gb, _ = _blobs(g, 15)
    rb, _ = _blobs(r, 15)
    h, w = g.shape
    for _ in range(runden):
        src, dst = [], []
        for bp, f in _ziele():
            liste = gb if f == "g" else rb
            if not liste:
                continue
            erw = m.board_zu_bild([bp])[0]
            sk = (np.linalg.norm(m.board_zu_bild([(bp[0] + 8, bp[1])])[0] - erw)
                  + np.linalg.norm(m.board_zu_bild([(bp[0], bp[1] + 8)])[0] - erw))
            d = [np.linalg.norm(c - erw) for c, _, _ in liste]
            j = int(np.argmin(d))
            if d[j] < max(6, sk * 1.2):
                c = liste[j][0]
                if np.linalg.norm(m.bild_zu_board([c])[0] - np.array(bp)) < 12:
                    src.append(c)
                    dst.append(bp)
        if len(src) < 8:
            return m, len(src), 99.0
        src, dst = np.array(src), np.array(dst)

        def fehler(p):
            return (Modell(np.append(p[:8], 1).reshape(3, 3), p[8], w, h).bild_zu_board(src) - dst).ravel()
        res = least_squares(fehler, np.append((m.H / m.H[2, 2]).ravel()[:8], m.k1), loss="soft_l1", f_scale=3.0)
        m = Modell(np.append(res.x[:8], 1).reshape(3, 3), res.x[8], w, h)
        err = float(np.median(np.linalg.norm(res.fun.reshape(-1, 2), axis=1)))
    return m, len(src), err


def kalibrieren(bild, vorne):
    """Automatische Kalibrierung einer Ringkamera. vorne = Zahl, die vorne (unten im Bild) liegt."""
    h, w = bild.shape[:2]
    g, r = masken(bild)
    bull = _bull(g, r)
    if bull is None:
        return None, "Bull nicht gefunden – Board leer und gut beleuchtet?"
    st = _strahlen(g, bull)
    if len(st) < 4:
        return None, f"Nur {len(st)} grüne Felder-Paare gefunden – Board leer?"
    unten = sorted([s for s in st if abs(s["winkel"] - 90) < 60], key=lambda s: abs(s["winkel"] - 90))
    if not unten:
        return None, "Kein Feld vorne gefunden – Kamera richtig ausgerichtet?"
    a0 = unten[0]
    th = winkel_von(vorne)
    anker = min(GRUEN, key=lambda s: abs(((winkel_von(s) - th - (a0["winkel"] - 90) * 0.6) + 180) % 360 - 180))
    st.sort(key=lambda s: s["winkel"])
    ia = st.index(a0)
    paare = [(bull, (0.0, 0.0))]
    for richtung in (1, -1):
        idx = ia
        for k in range(6):
            s = st[idx % len(st)]
            if abs(s["winkel"] - 90) > 75 or (richtung == -1 and k == 0):
                if k:
                    break
                idx += richtung
                continue
            bw = winkel_von(anker) + richtung * 36 * k
            paare += [(s["t"], bpt(103, bw)), (s["d"], bpt(166, bw))]
            idx += richtung
    m0 = Modell(np.eye(3), 0.0, w, h)
    Hn, _ = cv2.findHomography(np.float32(m0._entzerren([p[0] for p in paare])), np.float32([p[1] for p in paare]),
                               cv2.RANSAC, 8.0)
    if Hn is None:
        return None, "Kalibrierung fehlgeschlagen"
    m, n, err = _verfeinern(bild, Modell(Hn, 0.0, w, h), g, r)
    if n < 16 or err > 4:
        return None, f"Kalibrierung ungenau ({n} Punkte, {err:.1f} mm) – Board leer?"
    m.punkte, m.fehler = n, err
    return m, f"Kalibriert ({err:.1f} mm, {n} Punkte)"


def korrektur_merken(protokoll_bild, falsch, richtig):
    """Traegt eine Korrektur in die KI-Daten des Darts ein (richtig = neues Feld oder "geloescht")."""
    try:
        meta = os.path.join(KI_ORDNER, os.path.basename(os.path.dirname(protokoll_bild)),
                            os.path.basename(protokoll_bild)[:-4], "meta.json")
        if not os.path.isfile(meta):
            return
        with open(meta) as f:
            m = json.load(f)
        m["korrektur"] = dict(falsch=falsch, richtig=richtig, zeit=time.time())
        with open(meta, "w") as f:
            json.dump(m, f)
    except Exception as e:
        print("KI-Korrektur nicht gespeichert:", e)


def overlay(bild, m, spitzen=()):
    b = bild.copy()
    if m is not None:
        for rr in (6.35, 15.9, 99, 107, 162, 170):
            pts = m.board_zu_bild([bpt(rr, a) for a in np.linspace(0, 360, 180)])
            cv2.polylines(b, [pts.astype(np.int32)], True, (255, 0, 255), 1, cv2.LINE_AA)
        for k, s in enumerate(ORDER):
            p = m.board_zu_bild([bpt(15.9, k * 18 - 9), bpt(170, k * 18 - 9)]).astype(int)
            cv2.line(b, tuple(p[0]), tuple(p[1]), (255, 0, 255), 1, cv2.LINE_AA)
            q = m.board_zu_bild([bpt(190, k * 18)])[0].astype(int)
            cv2.putText(b, str(s), (q[0] - 10, q[1] + 8), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 0, 0), 4, cv2.LINE_AA)
            cv2.putText(b, str(s), (q[0] - 10, q[1] + 8), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (61, 255, 138), 2, cv2.LINE_AA)
    for p in spitzen:
        cv2.circle(b, (int(p[0]), int(p[1])), 9, (71, 181, 255), 3)
    return b


# ---------------------------------------------------------------- Kalibrierung speichern
def kalib_laden():
    try:
        return json.load(open(KALIB_DATEI, encoding="utf-8"))
    except Exception:
        return {"kameras": {}}


def kalib_speichern(d):
    with open(KALIB_DATEI, "w", encoding="utf-8") as f:
        json.dump(d, f, indent=1)


# ---------------------------------------------------------------- Kamera (eigener Lese-Thread)
class Kamera:
    def __init__(self, index):
        self.index = index
        self.frame = None
        self.zeit = 0
        self.lock = threading.Lock()
        self.laeuft = True
        self.cap = None
        self.schlaeft = False       # abgeschaltete Kamera: erst oeffnen, wenn jemand ihr Bild sehen will
        self._gemeldet = 0
        threading.Thread(target=self._schleife, daemon=True).start()

    def _oeffnen(self):
        self.versuch = getattr(self, "versuch", -1) + 1
        cap = kamera_oeffnen(self.index, self.versuch)
        if not cap.isOpened():
            return None
        cap.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc(*"MJPG"))
        cap.set(cv2.CAP_PROP_FRAME_WIDTH, BREITE)
        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, HOEHE)
        cap.set(cv2.CAP_PROP_FPS, FPS)
        return cap

    def _schleife(self):
        fehler = 0
        while self.laeuft:
            if self.schlaeft:
                if self.cap is not None:
                    self.cap.release()
                    self.cap = None
                time.sleep(0.5)
                continue
            if self.cap is None:
                self.cap = self._oeffnen()
                if self.cap is None:
                    self._fehlversuche = getattr(self, "_fehlversuche", 0) + 1
                    if getattr(self, "darf_schlafen", False) and self._fehlversuche >= 3:
                        self.schlaeft = True        # abgeschaltete Kamera gibt es gerade nicht: in Ruhe lassen
                        self._fehlversuche = 0
                        continue
                    time.sleep(2 if self._fehlversuche < 5 else 15)    # nicht ewig alle 2 s probieren
                    continue
                self._fehlversuche = 0
                if self.versuch and sys.platform.startswith("win") and self._melden():
                    print(f"Kamera {self.index}: neuer Versuch ({'Media Foundation' if self.versuch % 2 else 'DirectShow'})")
            ok, f = self.cap.read()
            if ok and f is not None:
                with self.lock:
                    self.frame, self.zeit = f, time.time()
                fehler = 0
            else:
                fehler += 1
                time.sleep(0.05)
                if fehler > 40:                 # ca. 2 s kein Bild: neu verbinden
                    if self._melden():
                        print(f"Kamera {self.index}: kein Bild, verbinde neu …")
                    self.cap.release()
                    self.cap = None
                    fehler = 0

    def _melden(self):
        """Wackelkontakt-Meldungen hoechstens einmal pro Minute, damit das Terminal lesbar bleibt."""
        if time.time() - self._gemeldet > 60:
            self._gemeldet = time.time()
            return True
        return False

    def hat_bild(self):
        """Nur nachsehen, ohne eine schlafende Kamera zu wecken."""
        return not self.schlaeft and self.frame is not None

    def bild(self):
        if self.schlaeft:                # z. B. Kameramenue will das Bild sehen: aufwachen
            self.schlaeft = False
            return None
        with self.lock:
            if self.frame is None or time.time() - self.zeit > 2:
                return None
            return self.frame.copy()


def kameras_finden(hoechstens=8):
    """Indizes aller Kameras, die ein Bild liefern."""
    gefunden = []
    for i in range(hoechstens):
        cap = kamera_oeffnen(i)
        ok = False
        if cap.isOpened():
            for _ in range(10):
                ok, f = cap.read()
                if ok:
                    break
                time.sleep(0.1)
        cap.release()
        if ok:
            gefunden.append(i)
    return gefunden


# ---------------------------------------------------------------- Erkennung pro Kamera
class KameraErkenner:
    def __init__(self, modell, bild):
        self.m = modell
        h, w = bild.shape[:2]
        self.roi = modell.gueltig_maske(w, h, 290)   # nur Bildbereich, der wirklich auf dem Board liegt
        hoch = self.roi.copy()
        for k in range(1, int(h * 0.6), 3):          # Darts ragen im Bild nach oben aus dem Board
            hoch[:-k] |= self.roi[k:]
        self.roi_hoch = hoch
        self.kb, self.kh = 320, int(320 * h / w)
        self.roi_klein = cv2.resize(hoch, (self.kb, self.kh), interpolation=cv2.INTER_NEAREST)
        self.stich_klein = cv2.resize(self.roi, (self.kb, self.kh), interpolation=cv2.INTER_NEAREST) > 0
        self.bew_maske = None
        flaeche_px = float(self.roi.sum())
        self.skala = flaeche_px / 250000.0            # Groessen relativ zum Board im Bild
        ys, xs = np.nonzero(hoch)
        self.box_hoch = (xs.min(), ys.min(), xs.max() + 1, ys.max() + 1)
        ys, xs = np.nonzero(self.roi)
        rng = np.random.default_rng(1)
        k = rng.choice(len(xs), size=min(4000, len(xs)), replace=False)
        self.stich_y, self.stich_x = ys[k], xs[k]
        self.prev = None
        self.ruhig = 0
        self.ref = bild.copy()
        self.leer = bild.copy()
        self.leer_seit = time.time()
        # Richtung, in der die Kamera am Board haengt (unten in der Bildmitte liegt das Board-Stueck vor ihr)
        try:
            v = self.m.bild_zu_board([(w / 2, h * 0.92)])[0]
            self.richtung = v / (np.linalg.norm(v) + 1e-9)
        except Exception:
            self.richtung = None

    def frontal(self, k, p0):
        """Steckt der Dart direkt vor der Kamera und zeigt auf sie? Dann sieht sie fast nur den Flight:
        Spitze verdeckt, Richtung der Dartachse unsicher."""
        if self.richtung is None or np.hypot(*p0) < 45:
            return False
        winkel = np.degrees(np.arccos(np.clip(p0 @ self.richtung / (np.linalg.norm(p0) + 1e-9), -1, 1)))
        return winkel < 25 and k.get("schlank", 99) < 10

    def bewegung(self, bild):
        k = cv2.GaussianBlur(cv2.cvtColor(cv2.resize(bild, (self.kb, self.kh)), cv2.COLOR_BGR2GRAY), (3, 3), 0).astype(np.int16)
        if self.prev is not None:
            prev = self.prev
            # Kamera schwingt nach dem Einschlag nach (Ring am Board): das ganze Bild verschiebt sich um ein bis
            # zwei Pixel und jeder Draht sieht nach Bewegung aus. Verschiebung schaetzen und ausgleichen.
            try:
                (dx, dy), _ = cv2.phaseCorrelate(prev.astype(np.float32), k.astype(np.float32))
                if 0.3 < abs(dx) + abs(dy) and abs(dx) < 4 and abs(dy) < 4:
                    prev = cv2.warpAffine(prev, np.float32([[1, 0, dx], [0, 1, dy]]), (self.kb, self.kh),
                                          borderMode=cv2.BORDER_REPLICATE)
            except cv2.error:
                pass
            d = k - prev
            # Licht, das insgesamt heller/dunkler wird (Fernseher, Lampe, Wolke), ist keine Bewegung
            d -= np.int16(np.median(d[self.stich_klein]))
            bewegt = (np.abs(d) > 22) & (self.roi_klein > 0)
            # Duenne Linien (Draehte, die beim Nachschwingen leicht flimmern) sind keine Bewegung, ein Dart schon
            bewegt = cv2.morphologyEx(bewegt.astype(np.uint8), cv2.MORPH_OPEN, np.ones((2, 2), np.uint8)) > 0
            n = int(bewegt.sum())
            self.ruhig = 0 if n > max(3, self.roi_klein.sum() * 0.0015) else self.ruhig + 1
            if self.ruhig == 0:
                if getattr(self, "bew_maske", None) is None or self.bew_maske.shape != bewegt.shape:
                    self.bew_maske = np.zeros(bewegt.shape, np.uint16)
                self.bew_maske += bewegt
        self.prev = k
        return self.ruhig

    def diff(self, alt, neu, thr=30, maske=None):
        """Veraenderungsmaske (volle Bildgroesse). Gleicht kleine Verschiebungen und Helligkeit aus
        und rechnet nur im noetigen Ausschnitt (schnell genug fuer alte Laptops)."""
        h, w = neu.shape[:2]
        # Verschiebung auf verkleinertem Bild schaetzen
        g1 = cv2.resize(cv2.cvtColor(alt, cv2.COLOR_BGR2GRAY), (w // 4, h // 4), interpolation=cv2.INTER_AREA).astype(np.float32)
        g2 = cv2.resize(cv2.cvtColor(neu, cv2.COLOR_BGR2GRAY), (w // 4, h // 4), interpolation=cv2.INTER_AREA).astype(np.float32)
        (dx, dy), _ = cv2.phaseCorrelate(g1, g2)
        dx, dy = int(round(dx * 4)), int(round(dy * 4))
        if abs(dx) > 10 or abs(dy) > 10:
            dx = dy = 0
        # Helligkeit aus festen Stichproben am Board
        sa = alt[self.stich_y, self.stich_x].astype(np.float32)
        sb = neu[self.stich_y, self.stich_x].astype(np.float32)
        gain = (np.median(sb, axis=0) + 1) / (np.median(sa, axis=0) + 1)
        # Ausschnitt
        quelle = self.roi_hoch if maske is None else maske
        if maske is None:
            x0, y0, x1, y1 = self.box_hoch
        else:
            ys, xs = np.nonzero(maske)
            if len(xs) == 0:
                return np.zeros((h, w), np.uint8)
            x0, y0, x1, y1 = xs.min(), ys.min(), xs.max() + 1, ys.max() + 1
        x0, y0 = max(0, x0 - 12), max(0, y0 - 12)
        x1, y1 = min(w, x1 + 12), min(h, y1 + 12)
        ax0, ay0 = min(max(0, x0 - dx), w), min(max(0, y0 - dy), h)
        ax1, ay1 = ax0 + (x1 - x0), ay0 + (y1 - y0)
        if ax1 > w or ay1 > h:
            ax0, ay0, ax1, ay1 = x0, y0, x1, y1
        a = cv2.GaussianBlur(alt[ay0:ay1, ax0:ax1], (5, 5), 0).astype(np.float32) * gain
        b = cv2.GaussianBlur(neu[y0:y1, x0:x1], (5, 5), 0).astype(np.float32)
        d = np.abs(a - b).max(axis=2)
        teil = ((d > thr) & (quelle[y0:y1, x0:x1] > 0)).astype(np.uint8)
        teil = cv2.morphologyEx(teil, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
        teil = cv2.morphologyEx(teil, cv2.MORPH_CLOSE, np.ones((7, 3), np.uint8))
        m = np.zeros((h, w), np.uint8)
        m[y0:y1, x0:x1] = teil
        return m

    def neuer_dart(self, bild):
        # (Hinweis: ein Kandidat, der an dieser Stelle wieder wie das leere Board aussieht, ist ein gezogener Dart)
        """Sucht den neu hinzugekommenen Dart. Gibt (kandidat | None, geaenderte_flaeche) zurueck."""
        m = self.diff(self.ref, bild)
        gesamt = int(m.sum())
        self.aenderung_board = int((m & self.roi).sum())
        n, lab, st, cen = cv2.connectedComponentsWithStats(m)
        h, w = m.shape
        alle = []
        for i in range(1, n):
            fl = st[i, 4]
            if fl < 350 * self.skala:
                continue
            ys, xs = np.nonzero(lab == i)
            pts = np.column_stack([xs, ys]).astype(float)
            c = pts.mean(0)
            ew, ev = np.linalg.eigh(np.cov((pts - c).T))
            if ew[1] / max(ew[0], 1e-6) < 4:
                continue
            achse = ev[:, 1] if ev[1, 1] > 0 else -ev[:, 1]       # zeigt nach unten zur Spitze
            if abs(achse[1]) < 0.6:
                # Sehr schraeg steckender Dart (liegt im Bild fast waagerecht): "unten" ist unsicher.
                # Die Spitze ist das schmale Ende, der Flight das breite.
                t0 = (pts - c) @ achse
                q0 = np.abs((pts - c) @ np.array([-achse[1], achse[0]]))
                lo_, hi_ = np.percentile(t0, 20), np.percentile(t0, 80)
                breit_plus = np.percentile(q0[t0 >= hi_], 90) if (t0 >= hi_).sum() > 5 else 0
                breit_minus = np.percentile(q0[t0 <= lo_], 90) if (t0 <= lo_).sum() > 5 else 0
                if breit_plus > breit_minus * 1.3:
                    achse = -achse
            # Teile des Darts, die abgerissen sind (glaenzender Barrel, duenne Spitze), wieder anhaengen
            quer0 = np.array([-achse[1], achse[0]])
            pmax = ((pts - c) @ achse).max()
            for j in range(1, n):
                if j == i or st[j, 4] < 15:
                    continue
                cj = cen[j] - c
                t_ = cj @ achse
                if pmax - 20 < t_ < pmax + 160 * np.sqrt(self.skala) and abs(cj @ quer0) < 10 + 0.04 * (t_ - pmax):
                    yj, xj = np.nonzero(lab == j)
                    pts = np.vstack([pts, np.column_stack([xj, yj]).astype(float)])
                    fl += st[j, 4]
            proj = (pts - c) @ achse
            # Mittellinie des unteren Teils (Barrel + Spitze) genauer bestimmen, der breite Flight stoert sonst
            lo = proj > proj.min() + 0.45 * (proj.max() - proj.min())
            q = pts[lo]
            if len(q) > 30:
                quer = np.array([-achse[1], achse[0]])
                t = (q - c) @ achse
                s_ = (q - c) @ quer
                stufen = np.round(t).astype(int)
                mitte_t, mitte_s = [], []
                for st_ in np.unique(stufen):
                    sel = stufen == st_
                    mitte_t.append(st_)
                    mitte_s.append(np.median(s_[sel]))
                if len(mitte_t) > 8:
                    a, b = np.polyfit(mitte_t, mitte_s, 1)
                    neu = achse + a * quer
                    achse = neu / np.linalg.norm(neu)
                    c = c + b * quer
            proj = (pts - c) @ achse
            tmax = proj.max()
            spitze = c + achse * tmax
            if not (0 <= spitze[0] < w and 0 <= spitze[1] < h) or not self.roi[int(spitze[1]), int(spitze[0])]:
                continue
            if not self.m.auf_board(spitze, 250):
                continue
            # Neuer Dart oder nur ein gezogener? Wo die Spitze ist, muss es sich vom leeren Board unterscheiden
            blob = np.zeros(m.shape, np.uint8)
            blob[pts[:, 1].astype(int), pts[:, 0].astype(int)] = 1
            if self.leer is not None:
                weg = self.diff(self.leer, bild, maske=blob)
                if weg.sum() < 0.35 * fl:
                    continue
            x, y, bw, bh = st[i, :4]
            alle.append(dict(px=spitze, achse=achse, flaeche=int(fl), box=(int(x), int(y), int(bw), int(bh)), maske=blob,
                             schlank=float(ew[1] / max(ew[0], 1e-6))))
        alle.sort(key=lambda k: -k["flaeche"])
        return alle[:4], gesamt

    def board_punkt(self, k):
        return self.m.bild_zu_board([k["px"]])[0]

    def _spitze_verlaengern(self, bild, spitze, achse, laenge=40, thr=20):
        """Die duenne Stahlspitze faellt in der Veraenderungsmaske oft weg (zu schmal). Entlang der
        Dartachse mit feinerer Schwelle weitersuchen, wo die Spitze wirklich endet."""
        h, w = bild.shape[:2]
        quer = np.array([-achse[1], achse[0]])
        wege = [spitze + achse * t for t in range(1, laenge + 1)]
        xs = [int(p[0]) for p in wege] + [int(spitze[0])]
        ys = [int(p[1]) for p in wege] + [int(spitze[1])]
        x0, x1 = max(0, min(xs) - 5), min(w, max(xs) + 6)
        y0, y1 = max(0, min(ys) - 5), min(h, max(ys) + 6)
        if x1 - x0 < 3 or y1 - y0 < 3:
            return spitze
        a = cv2.GaussianBlur(self.ref[y0:y1, x0:x1], (3, 3), 0).astype(np.int16)
        b = cv2.GaussianBlur(bild[y0:y1, x0:x1], (3, 3), 0).astype(np.int16)
        d = np.abs(a - b).max(axis=2)
        letzte, luecke = 0, 0
        for t, p in enumerate(wege, start=1):
            best = 0
            for o in (-2, -1, 0, 1, 2):
                u, v = int(round(p[0] + o * quer[0])) - x0, int(round(p[1] + o * quer[1])) - y0
                if 0 <= u < d.shape[1] and 0 <= v < d.shape[0]:
                    best = max(best, int(d[v, u]))
            if best > thr:
                letzte, luecke = t, 0
            else:
                luecke += 1
                if luecke > 4:
                    break
        neu = spitze + achse * letzte
        if 0 <= neu[0] < w and 0 <= neu[1] < h and self.roi[int(neu[1]), int(neu[0])]:
            return neu
        return spitze

    def fund(self, k):
        """(Punkt, Linie, Unsicherheit entlang der Linie, Unsicherheit quer dazu) in mm.
        Eine Kamera nah am Dart sieht ihn gross und scharf und zaehlt mehr als eine weit entfernte."""
        p0 = self.m.bild_zu_board([k["px"]])[0]
        p_l = self.m.bild_zu_board([k["px"] - k["achse"]])[0]
        quer = np.array([-k["achse"][1], k["achse"][0]])
        p_q = self.m.bild_zu_board([k["px"] + quer])[0]
        # Entlang der Linie ist die Spitze unsicher (Stahlspitze oft unsichtbar, siehe WEG_MAX): der Schnitt der
        # Linien zaehlt mehr als die Spitzen selbst
        entlang = 3.0 * float(np.linalg.norm(p_l - p0)) + 20.0
        quer_mm = 2.0 * float(np.linalg.norm(p_q - p0)) + 0.4
        if self.frontal(k, p0):
            # Frontal gesehen: Diese Kamera zaehlt deutlich weniger, die seitlichen Kameras entscheiden
            entlang *= 3.0
            quer_mm *= 4.0
        return p0, self.board_linie(k), entlang, quer_mm

    def board_linie(self, k):
        return (self.m.bild_zu_board([k["px"] - 40 * k["achse"]])[0],
                self.m.bild_zu_board([k["px"] + 6 * k["achse"]])[0])


def schnittpunkt(linien):
    A, b = np.zeros((2, 2)), np.zeros(2)
    for p1, p2 in linien:
        d = (p2 - p1) / (np.linalg.norm(p2 - p1) + 1e-9)
        P = np.eye(2) - np.outer(d, d)
        A += P
        b += P @ p1
    return np.linalg.solve(A + 1e-6 * np.eye(2), b)


def _abstand_linie(p, linie):
    p1, p2 = linie
    d = (p2 - p1) / (np.linalg.norm(p2 - p1) + 1e-9)
    v = p - p1
    return float(abs(v[0] * d[1] - v[1] * d[0]))


def _winkel(l1, l2):
    d1 = l1[1] - l1[0]
    d2 = l2[1] - l2[0]
    c = abs(d1 @ d2) / (np.linalg.norm(d1) * np.linalg.norm(d2) + 1e-9)
    return np.degrees(np.arccos(min(1.0, c)))


def schaetzen(funde):
    """Kombinierte Schaetzung: quer zu jeder Linie genau, entlang der Linie zaehlt der Spitzenpunkt
    der Kamera. Jede Kamera wird nach ihrer Bildschaerfe an dieser Stelle gewichtet (nahe Kamera =
    mehr Gewicht). Spitzenpunkte, die gar nicht passen (verdeckt), werden nicht mitgerechnet."""
    def loesen(nutzen):
        A, b = np.zeros((2, 2)), np.zeros(2)
        for (q, (p1, p2), sl, sq), mit in zip(funde, nutzen):
            d = (p2 - p1) / (np.linalg.norm(p2 - p1) + 1e-9)
            dd = np.outer(d, d)
            A += (np.eye(2) - dd) / sq ** 2
            b += (np.eye(2) - dd) @ p1 / sq ** 2
            if mit:
                A += dd / sl ** 2
                b += dd @ q / sl ** 2
        return np.linalg.solve(A + 1e-6 * np.eye(2), b)

    def abweichung(p):
        out = []
        for q, (p1, p2), sl, _ in funde:
            d = (p2 - p1) / (np.linalg.norm(p2 - p1) + 1e-9)
            out.append(abs((q - p) @ d) / sl)
        return out
    p = loesen([True] * len(funde))
    entlang = abweichung(p)
    if max(entlang) > 3.0:
        nutzen = [e <= 3.0 for e in entlang]
        p = loesen(nutzen)
        entlang = abweichung(p)
    rest = max(_abstand_linie(p, l) for _, l, _, _ in funde)
    return p, rest, entlang


# Die Spitze im Bild ist oft zu weit von der Kamera weg: Die duenne Stahlspitze hebt sich kaum vom Board
# ab, dann endet der sichtbare Dart am Barrel, und der liegt 2-3 cm ueber dem Board. Auf das Board
# umgerechnet rutscht die Spitze dadurch entlang der Linie von der Kamera weg (gemessen: bis 35 mm).
# Zu nah an der Kamera ist sie dagegen fast nie (hoechstens ein paar mm).
WEG_MAX = 45.0       # so weit darf die Spitze einer Kamera hinter dem Schnittpunkt liegen
NAH_MAX = 9.0        # so weit davor


def _richtung(linie):
    p1, p2 = linie
    return (p2 - p1) / (np.linalg.norm(p2 - p1) + 1e-9)   # zeigt zur Kamera hin


def _versatz(p, fund):
    """Abstand der Kamera-Spitze vom Punkt entlang ihrer Linie: + = naeher an der Kamera, - = weiter weg."""
    q, l, _, _ = fund
    return float((q - p) @ _richtung(l))


def _strafe(o):
    if o > 0:
        return (o / 4.0) ** 2
    return (max(0.0, -o - 3.0) / 15.0) ** 2


def bewerten(gruppe):
    """Passen die Funde mehrerer Kameras zu EINEM Dart? Gibt (punkt, kosten) oder None zurueck."""
    linien = [l for _, l, _, _ in gruppe]
    if len(gruppe) == 2 and _winkel(*linien) < 12:
        # Fast parallele Linien (z. B. Kamera an der 9 und an der 4 bei einem Dart in der 20): Der Schnitt
        # ist unbrauchbar, aber quer zur Linie sind beide genau. Dann muessen die Spitzen selbst passen.
        (qa, la, sla, _), (qb, lb, slb, _) = gruppe
        if _abstand_linie(qb, la) > 5.0 or _abstand_linie(qa, lb) > 5.0 or np.linalg.norm(qa - qb) > 15:
            return None
        # Beide Spitzen liegen eher zu weit weg; bei gegenueberliegenden Kameras gleicht sich das im Mittel aus
        p = (qa / sla ** 2 + qb / slb ** 2) / (1 / sla ** 2 + 1 / slb ** 2)
        return p, 2.0 + np.linalg.norm(qa - qb) / 5.0
    p0 = schnittpunkt(linien)
    rest = max(_abstand_linie(p0, l) for l in linien)
    if rest >= 5.0:
        return None
    versatz = [_versatz(p0, f) for f in gruppe]
    if max(versatz) > NAH_MAX or min(versatz) < -WEG_MAX:
        return None
    p, _, _ = schaetzen(gruppe)
    return p, rest / 1.5 + sum(_strafe(o) for o in versatz)


def fusionieren(funde):
    """funde: Liste (punkt_mm, linie, unsicherheit_entlang, unsicherheit_quer). Gibt (punkt, anzahl_kameras)
    zurueck. Die Linien muessen sich in einem Punkt treffen; eine Kamera, die nicht passt (verdeckt,
    Fehlerkennung), fliegt raus."""
    if not funde:
        return None, 0
    if len(funde) == 1:
        return funde[0][0], 1
    from itertools import combinations
    for n in range(len(funde), 1, -1):
        beste = None
        for gruppe in combinations(range(len(funde)), n):
            r = bewerten([funde[i] for i in gruppe])
            if r is not None and (beste is None or r[1] < beste[1]):
                beste = r
        if beste is not None:
            return beste[0], n
    return funde[0][0], 1


# ---------------------------------------------------------------- Gesamtsystem
class MehrkameraSystem:
    STABIL = 3            # ruhige Bilder in Folge (bei 15 fps ca. 0,2 s)

    def __init__(self, indizes):
        self.kameras = {i: Kamera(i) for i in indizes}
        self.kalib = kalib_laden()
        for i, kam in self.kameras.items():
            if self.kalib["kameras"].get(str(i), {}).get("aus"):
                kam.schlaeft = True
                kam.darf_schlafen = True
        self.erk = {}
        self.status = {}
        self.darts = []             # erkannte Darts dieser Aufnahme
        self.warteschlange = []     # weitere Ereignisse, wenn mehrere Darts gleichzeitig erkannt wurden
        self.letzte_spitzen = {}    # fuer die Kalibrier-Ansicht
        self.letzter_check = 0
        self.unklar = False
        self.lock = threading.Lock()

    # --- Kalibrierung
    def kalibrieren(self, index, vorne):
        bild = self.kameras[index].bild() if index in self.kameras else None
        if bild is None:
            return False, "Kamera liefert kein Bild"
        m, info = kalibrieren(bild, vorne)
        with self.lock:
            if m is None:
                self.status[index] = info
                return False, info
            self.kalib["kameras"][str(index)] = dict(vorne=int(vorne), modell=m.als_dict(), fehler=m.fehler,
                                                     punkte=m.punkte, zeit=time.time())
            kalib_speichern(self.kalib)
            self.erk[index] = KameraErkenner(m, bild)
            self.status[index] = info
            getattr(self, "verschoben", set()).discard(index)
            getattr(self, "verdreht", {}).pop(index, None)
            getattr(self, "_dreh", {}).pop(index, None)
            self.darts = []
            self.letzte_spitzen = {}
        return True, info

    def nicht_benutzen(self, index):
        with self.lock:
            self.kalib["kameras"][str(index)] = dict(aus=True)
            kalib_speichern(self.kalib)
            self.erk.pop(index, None)
            self.status[index] = "nicht benutzt"

    def starten(self):
        """Gespeicherte Kalibrierungen laden; mit leerem Board automatisch auffrischen."""
        self.verschoben = set()
        for i, kam in self.kameras.items():
            eintrag = self.kalib["kameras"].get(str(i))
            if not eintrag:
                self.status[i] = "nicht kalibriert"
                continue
            if eintrag.get("aus"):
                self.status[i] = "nicht benutzt"
                continue
            bild = None
            for _ in range(40):
                bild = kam.bild()
                if bild is not None:
                    break
                time.sleep(0.1)
            if bild is None:
                self.status[i] = "kein Bild"
                continue
            m, info = kalibrieren(bild, eintrag["vorne"])
            alt = Modell.aus_dict(eintrag["modell"])
            if m is None:                       # z. B. Darts stecken noch: gespeicherte Kalibrierung nehmen
                m = alt
                info = f"Kalibrierung geladen ({eintrag.get('fehler', 0):.1f} mm)"
            else:
                # Steht das Board heute deutlich woanders im Bild, wurde die Kamera bewegt. Dann kann auch
                # die Zahl "vorne" nicht mehr stimmen und alle Felder dieser Kamera waeren verdreht.
                pruef = [bpt(r, w) for r in (60, 103, 166) for w in range(0, 360, 30)]
                weg = float(np.median(np.linalg.norm(m.board_zu_bild(pruef) - alt.board_zu_bild(pruef), axis=1)))
                if weg > 35:
                    self.verschoben.add(i)
                    info = "Kamera wurde bewegt – bitte neu kalibrieren"
                    print(f"Kamera {i}: das Board steht {weg:.0f} Pixel woanders als bei der Kalibrierung – "
                          f"Kamera bewegt? Bitte im Kameramenü neu kalibrieren (Zahl vorne neu angeben).")
            self.erk[i] = KameraErkenner(m, bild)
            self.status[i] = info

    def zusammenfassung(self):
        aktiv = [i for i in self.erk]
        if not self.kameras:
            return "Keine Kamera gefunden"
        if not aktiv:
            return "Kameras nicht kalibriert – Einstellungen > Kameras"
        verdreht = getattr(self, "verdreht", {})
        if verdreht:
            return " · ".join(f"Kamera {i} scheint um {abs(k)} Feld{'er' if abs(k) > 1 else ''} verdreht – bitte neu "
                              f"kalibrieren (Zahl vorne prüfen)" for i, k in sorted(verdreht.items()))
        bewegt = sorted(getattr(self, "verschoben", ()))
        if bewegt:
            return f"Kamera {', '.join(str(i) for i in bewegt)} wurde bewegt – bitte neu kalibrieren"
        return f"{len(aktiv)} Kamera{'s' if len(aktiv) > 1 else ''} kalibriert"

    def ansicht(self, index):
        kam = self.kameras.get(index)
        bild = kam.bild() if kam else None
        if bild is None:
            return None
        e = self.erk.get(index)
        return overlay(bild, e.m if e else None, self.letzte_spitzen.get(index, []))

    # --- Erkennung (regelmaessig aufrufen)
    def schritt(self):
        """Gibt None | ('dart', mm, (haupt, alternative), kameras) | ('gezogen',) | ('unklar',) zurueck."""
        if self.warteschlange:
            return self.warteschlange.pop(0)
        if not self.erk:
            return None
        bilder = {}
        alle_ruhig = True
        jetzt = time.time()
        unruhig = getattr(self, "_unruhig_bis", {})
        fehlten = getattr(self, "_fehlten", set())
        wieder = getattr(self, "_wieder", {})
        for i, e in self.erk.items():
            b = self.kameras[i].bild()
            if b is None:
                fehlten.add(i)
                continue
            if i in fehlten:
                # Kamera war weg (z. B. "kein Bild, verbinde neu"): Ihr altes Vergleichsbild kennt die
                # inzwischen geworfenen Darts nicht und wuerde sie als neu melden. Deshalb erst einmal
                # 3 s nur zuschauen (Belichtung pendelt sich ein) und das Vergleichsbild neu uebernehmen.
                fehlten.discard(i)
                wieder[i] = jetzt
                print(f"Kamera {i} ist wieder da – Vergleichsbild wird neu aufgenommen")
            if i in wieder:
                e.ref = b.copy()
                e.bewegung(b)
                if jetzt - wieder[i] < 3.0:
                    continue
                del wieder[i]
            bilder[i] = b
            ruhe = e.bewegung(b)
            if ruhe == 0:
                unruhig[i] = jetzt
            if ruhe < self.STABIL:
                alle_ruhig = False
        self._fehlten, self._wieder, self._unruhig_bis = fehlten, wieder, unruhig
        self._verlauf_merken(bilder, jetzt)
        if not alle_ruhig:
            if not getattr(self, "bewegt", False) or not getattr(self, "_bewegung_seit", None):
                self._bewegung_seit = jetzt
                for e in self.erk.values():
                    e.bew_maske = None
            self.bewegt = True
            self.unklar = False
            return None
        # Nur nach einer Bewegung auswerten (spart Rechenzeit); sonst alle 3 s Licht nachfuehren
        if not bilder or (not getattr(self, "bewegt", True) and time.time() - self.letzter_check < 3.0):
            return None
        self.bewegt = False
        self.letzter_check = time.time()
        self._diff_cache = {}           # Veraenderungsmasken pro Kamera, nur fuer diesen Schritt
        # Kurze Bewegung bei noch nicht voller Aufnahme = fast immer ein Wurf: zuerst nach dem neuen Dart
        # schauen und erst wenn keiner da ist pruefen, ob gezogen wurde / einer rausgefallen ist. Spart beim
        # 2. und 3. Dart die Zieh-Pruefung (ca. 0,3 s auf aelteren Laptops).
        seit = getattr(self, "_bewegung_seit", None)
        if self.darts and len(self.darts) < 3 and seit and time.time() - seit < 1.5 \
                and not getattr(self, "_teilweg", None) and not getattr(self, "_weg_seit", None) \
                and not getattr(self, "_alleweg_seit", None):
            vorher_anzahl = len(self.darts)
            r = self._neue_darts(bilder)
            if r or len(self.darts) != vorher_anzahl:
                return r
            self._bewegung_seit = seit
        # 1) Darts gezogen? Fuer jeden erkannten Dart pruefen, ob er an seiner Stelle noch steckt
        if self.darts:
            weg = [self._dart_weg(d, bilder) for d in self.darts]
            # Rueckfallebene "Board sieht leer aus" kostet 3 volle Vergleiche: nur wenn schon ein Dart fehlt,
            # sonst hoechstens alle 2 s (spart bei jedem Wurf Rechenzeit)
            leer = False
            if any(weg) or time.time() - getattr(self, "_leer_geprueft", 0) > 2.0:
                self._leer_geprueft = time.time()
                leer = self._board_leer(bilder)
            if all(weg) and not leer:
                # Alle Darts "weg" kann auch heissen: eine Hand verdeckt sie gerade. Solange jemand vor dem
                # Board steht, noch nicht als gezogen werten (sonst zaehlen die restlichen Darts beim
                # Herausziehen als neue Darts des naechsten Spielers). Nach 4 s ruhigem Bild trotzdem.
                if not getattr(self, "_weg_seit", None):
                    self._weg_seit = time.time()
                if self._jemand_davor(bilder) and time.time() - self._weg_seit < 4.0:
                    self.letzter_check = time.time() - 2.5     # in 0,5 s nochmal pruefen, nicht erst in 3 s
                    return None
            else:
                self._weg_seit = None
            if (all(weg) or leer) and len(self.darts) < 3 and \
                    all(time.time() - d.get("zeit", 0) < 6 for d in self.darts):
                # Alle Darts dieser Aufnahme sind kurz nach dem Einschlag wieder weg, ohne dass jemand am
                # Board war: rausgefallen (Ziehen dauert laenger, und dabei steht man vor dem Board)
                if not getattr(self, "_alleweg_seit", None):
                    self._alleweg_seit = time.time()
                if self._jemand_davor(bilder):
                    self._alleweg_seit = None
                elif time.time() - self._alleweg_seit < 1.5:
                    self.letzter_check = time.time() - 2.7
                    return None
                elif all(self._sieht_aus_wie_vorher(d, bilder) for d in self.darts):
                    self._alleweg_seit = None
                    return self._rausgefallen(list(range(len(self.darts))), bilder)
            self._alleweg_seit = None
            if all(weg) or leer:
                self._weg_seit = None
                for i, b in bilder.items():
                    self.erk[i].ref = b.copy()
                    self._leer_merken(i, b)
                self.darts = []
                self.letzte_spitzen = {}
                self._nachkalibrieren(bilder)
                return ("gezogen",)
            if any(weg):
                # Ein Teil der Darts fehlt. Meist wird gerade gezogen (dann steht jemand vor dem Board).
                # Steht niemand davor und bleibt es 1,5 s so, ist der Dart rausgefallen: als 0 melden und
                # weiter erkennen (sonst wuerden die restlichen Darts der Aufnahme nicht mehr gezaehlt).
                welche = tuple(j for j, w in enumerate(weg) if w)
                # Nur waehrend die Aufnahme laeuft und kurz nach dem Einschlag (beim Ziehen stecken 3 Darts
                # oder der Einschlag ist laenger her)
                kann_fallen = len(self.darts) < 3 and all(time.time() - self.darts[j].get("zeit", 0) < 20 for j in welche)
                if not kann_fallen:
                    self._teilweg = None
                    return None             # es wird gerade gezogen: keine neuen Darts zaehlen
                if getattr(self, "_teilweg", None) != welche:
                    self._teilweg, self._teilweg_seit = welche, time.time()
                if self._jemand_davor(bilder) or time.time() - self._teilweg_seit < 1.5:
                    self.letzter_check = time.time() - 2.7   # in 0,3 s nochmal pruefen
                    return None
                self._teilweg = None
                gefallen = [j for j in welche if self._sieht_aus_wie_vorher(self.darts[j], bilder)]
                for j in welche:
                    if j not in gefallen:
                        # Nicht rausgefallen, nur verdeckt (z. B. ein neuer Dart davor): steckt weiter
                        for i, info in self.darts[j]["kams"].items():
                            if i in bilder:
                                info["nach"] = bilder[i].copy()
                if not gefallen:
                    return self._neue_darts(bilder)
                return self._rausgefallen(gefallen, bilder)
            self._teilweg = None
            if len(self.darts) >= 3:
                return None             # Aufnahme voll: auf das Ziehen warten
        return self._neue_darts(bilder)

    def _neue_darts(self, bilder):
        """Schritt 2: neue Darts in den ruhigen Bildern finden (eigene Funktion, damit sich gespeicherte
        Rohbilder genau so nachrechnen lassen)."""
        # 2) Neue Darts? (bei schnellem Werfen koennen zwei gleichzeitig neu sein)
        roh_vorher = {i: (self.erk[i].ref, self.erk[i].leer) for i in bilder}   # fuer die Rohbilder (Auswertung)
        kands, gross = {}, 0
        t_start = time.time()
        ergebnisse = dict(zip(bilder, self._parallel(lambda i: self.erk[i].neuer_dart(bilder[i]), list(bilder))))
        for i, b in bilder.items():
            e = self.erk[i]
            ks, gesamt = ergebnisse[i]
            if gesamt > 60000 * e.skala:
                gross += 1
            if ks:
                kands[i] = ks
        try:
            fundpunkte = {i: [self.erk[i].fund(k)[0] for k in ks] for i, ks in kands.items()}
        except Exception:
            fundpunkte = {}
        if gross >= max(1, len(bilder) // 2 + 1) and not kands:
            if not self.unklar:
                self.unklar = True
                return ("unklar",)
            return None
        if not kands:
            # Etwas Dart-Grosses hat sich am Board veraendert, aber keine Kamera hat einen Dart erkannt:
            # Bild fuers Protokoll sichern (so lassen sich verpasste Darts spaeter nachvollziehen)
            if 0 < len(self.darts) < 3 and any(getattr(self.erk[i], "aenderung_board", 0) > 300 * self.erk[i].skala
                                               for i in bilder):
                threading.Thread(target=self._protokoll, args=(bilder, {}, np.zeros(2), "nichts_erkannt",
                                                                         self._aenderungen(bilder)),
                                 daemon=True).start()
            for i, b in bilder.items():
                self.erk[i].ref = b.copy()
            if not self.darts:
                for i, b in bilder.items():
                    self._leer_merken(i, b)
            return None
        neue = []
        gemeldet = set()
        while kands and len(self.darts) + len(neue) < 3:
            belegt = {}
            for d in neue:
                for i, k in d["kandidaten"].items():
                    belegt[i] = belegt.get(i, 0) | k["maske"]
            gruppe = self._beste_gruppe(kands)
            if gruppe is not None:
                kandidaten = {i: kands[i][j] for i, j in gruppe.items()}
                funde = [self.erk[i].fund(k) for i, k in kandidaten.items()]
                punkt, n = fusionieren(funde)
            else:
                # Keine zwei Kameras passen zusammen: jeden Einzelfund (groesster zuerst) von den anderen
                # Kameras entlang seiner Linie bestaetigen lassen. Unbestaetigtes (Hand, Schatten, Wackeln
                # am Zahlenring) wird verworfen, aber die uebrigen Funde werden trotzdem noch geprueft.
                einzel = sorted(((i, j) for i in kands for j in range(len(kands[i]))),
                                key=lambda x: -kands[x[0]][x[1]]["flaeche"])[:3]   # Zeit sparen
                treffer = None
                for i, j in einzel:
                    k = kands[i][j]
                    f = [self.erk[i].fund(k)]
                    if len(bilder) == 1:
                        treffer = (i, j, f[0][0], 1)
                        break
                    p_, n_ = self._linie_absuchen(bilder, {i: k}, f, f[0][0], belegt)
                    if n_ < 2 and belegt:
                        # Zwei Darts direkt aneinander: die anderen Kameras sehen beide als einen. Bestaetigung
                        # durch die Pixel des Nachbardarts gilt dann auch (er steckt ja direkt daneben).
                        p2_, n2_ = self._linie_absuchen(bilder, {i: k}, f, f[0][0], None)
                        if n2_ >= 2 and any(np.linalg.norm(np.array(d["punkt"]) - p2_) < 12 for d in neue):
                            p_, n_ = p2_, n2_
                    if n_ >= 2:
                        treffer = (i, j, p_, n_)
                        break
                    if (i, j) not in gemeldet:
                        gemeldet.add((i, j))
                        print(f"Unsicherer Fund ignoriert (nur Kamera {i}) bei ({f[0][0][0]:.0f}, {f[0][0][1]:.0f}) mm")
                        threading.Thread(target=self._protokoll, args=(bilder, {i: k}, f[0][0].copy(), "ignoriert",
                                                                                         self._aenderungen(bilder)),
                                         daemon=True).start()
                if treffer is None:
                    break
                i, j, punkt, n = treffer
                gruppe = {i: j}
                kandidaten = {i: kands[i][j]}
            for i, j in sorted(gruppe.items(), key=lambda x: -x[1]):
                kands[i].pop(j)
                if not kands[i]:
                    del kands[i]
            gemeldet = set()          # Indizes haben sich verschoben
            # derselbe Dart doppelt? Innerhalb eines Schritts grosszuegig, gegenueber frueheren Darts nur
            # bei fast gleicher Stelle (eng gruppierte Darts liegen oft nur 4-6 mm auseinander)
            def _eigener_dart(d):
                # Gleiche Kamera, aber ein anderer Fleck im Bild: das sind zwei Darts, auch wenn sie
                # sich im Board fast beruehren
                return any(i in d["kandidaten"] and d["kandidaten"][i] is not k and
                           np.linalg.norm(d["kandidaten"][i]["px"] - k["px"]) > 8 for i, k in kandidaten.items())
            if any(np.linalg.norm(np.array(d["punkt"]) - punkt) < 6 and not _eigener_dart(d) for d in neue) or \
                    any(np.linalg.norm(np.array(d["punkt"]) - punkt) < 2.5 for d in self.darts):
                print(f"Doppelt erkannt, nicht gezaehlt: ({punkt[0]:.0f}, {punkt[1]:.0f}) mm")
                continue
            datei = self._protokoll_datei(punkt)
            threading.Thread(target=self._protokoll, args=(bilder, kandidaten, punkt.copy()), kwargs=dict(datei=datei),
                             daemon=True).start()
            threading.Thread(target=self._rohbilder, args=(datei, roh_vorher, dict(bilder), punkt.copy(), n),
                             daemon=True).start()
            if getattr(self, "ki_sammeln", False):
                threading.Thread(target=self._ki_daten, args=(datei, roh_vorher, dict(bilder), punkt.copy(), n,
                                                              {i: (k["px"].copy(), k["achse"].copy()) for i, k in kandidaten.items()},
                                                              [list(map(float, d["punkt"])) for d in self.darts + neue]),
                                 daemon=True).start()
            neue.append(dict(punkt=tuple(punkt), n=n, datei=datei, zeit=time.time(), kams={
                i: dict(nach=bilder[i].copy(), vor=roh_vorher[i][0].copy(), maske=cv2.dilate(k["maske"], np.ones((5, 5), np.uint8)))
                for i, k in kandidaten.items()}, kandidaten=kandidaten))
        if len(neue) > 1:
            neue = self._nach_einschlag_ordnen(neue)
        try:
            self._drehung_pruefen(fundpunkte, neue, list(bilder))
        except Exception as ex:
            print("Drehungspruefung:", ex)
        mehr = self._mehr_darts_als_gefunden(ergebnisse, len(neue))
        for d in neue:
            if mehr:
                d["unsicher"] = "mehrere"
            elif d["n"] < 2:
                d["unsicher"] = "eine_kamera"
        if mehr:
            print(f"Achtung: Board sieht nach etwa {mehr} neuen Darts aus, erkannt wurden {len(neue)} - als unsicher markiert")
        self._zeiten_loggen(t_start, len(neue), bilder)
        for i, b in bilder.items():
            self.erk[i].ref = b.copy()
        for d in neue:
            for i, k in d.pop("kandidaten").items():
                self.letzte_spitzen.setdefault(i, []).append(tuple(k["px"]))
            self.darts.append(d)
            haupt, alt = feld_mit_alternative(*d["punkt"])
            self.warteschlange.append(("dart", (float(d["punkt"][0]), float(d["punkt"][1])), (haupt, alt), d["n"], d.get("datei"),
                                       d.get("unsicher")))
        return self.warteschlange.pop(0) if self.warteschlange else None

    def _mehr_darts_als_gefunden(self, ergebnisse, gefunden):
        """Hat sich am Board deutlich mehr veraendert, als die gefundenen Darts erklaeren? (Typisch: zwei oder
        drei Darts kamen zwischen zwei Pruefungen dazu und verdecken sich gegenseitig.) Vergleicht die
        geaenderte Flaeche jeder Kamera mit ihrer ueblichen Flaeche fuer EINEN Dart. Gibt die geschaetzte Zahl
        neuer Darts zurueck, wenn sie groesser ist als die gefundene, sonst 0."""
        typ = getattr(self, "_flaeche_ein_dart", None)
        if typ is None:
            typ = self._flaeche_ein_dart = {}
        verh = []
        for i, (ks, gesamt) in ergebnisse.items():
            liste = typ.get(i) or []
            basis = float(np.median(liste)) if len(liste) >= 5 else 2000.0 * self.erk[i].skala
            if basis > 0:
                verh.append(gesamt / basis)
        schaetzung = float(np.median(verh)) if len(verh) >= 2 else 0.0
        if 1 <= gefunden < 3 and schaetzung >= 1.9 and round(schaetzung) > gefunden:
            return max(gefunden + 1, min(3, int(round(schaetzung))))
        if gefunden == 1:
            for i, (ks, gesamt) in ergebnisse.items():      # uebliche Flaeche fuer einen Dart weiterlernen
                if gesamt > 0:
                    typ.setdefault(i, []).append(gesamt)
                    del typ[i][:-25]
        return 0

    def _parallel(self, f, werte):
        """Pro Kamera dieselbe Rechnung gleichzeitig (OpenCV rechnet dann auf mehreren Kernen)."""
        if len(werte) < 2:
            return [f(w) for w in werte]
        if getattr(self, "_pool", None) is None:
            self._pool = ThreadPoolExecutor(max_workers=4)
        return list(self._pool.map(f, werte))

    VERLAUF_TAKT = 0.12   # s zwischen zwei gemerkten Bildern
    VERLAUF_DAUER = 5.0   # s

    def _verlauf_merken(self, bilder, jetzt):
        """Kleine Graubilder der letzten Sekunden: Landen zwei Darts zwischen zwei Auswertungen, laesst sich
        damit nachtraeglich sagen, welcher zuerst steckte."""
        v = getattr(self, "_verlauf", None)
        if v is None:
            v = self._verlauf = deque()
        if v and jetzt - v[-1][0] < self.VERLAUF_TAKT:
            return
        v.append((jetzt, {i: cv2.cvtColor(cv2.resize(b, (b.shape[1] // 2, b.shape[0] // 2),
                                                    interpolation=cv2.INTER_AREA), cv2.COLOR_BGR2GRAY)
                          for i, b in bilder.items()}))
        while v and jetzt - v[0][0] > self.VERLAUF_DAUER:
            v.popleft()

    def _nach_einschlag_ordnen(self, neue):
        """Mehrere neue Darts in einer Auswertung: nach dem Zeitpunkt ordnen, ab dem ihre Stelle im Bild
        sich veraendert hat (= Einschlag)."""
        v = list(getattr(self, "_verlauf", []))
        if not v:
            return neue
        zeiten = []
        for pos, d in enumerate(neue):
            je_kamera = []
            for i, k in d["kandidaten"].items():
                ref = cv2.cvtColor(cv2.resize(self.erk[i].ref, (self.erk[i].ref.shape[1] // 2, self.erk[i].ref.shape[0] // 2),
                                              interpolation=cv2.INTER_AREA), cv2.COLOR_BGR2GRAY).astype(np.int16)
                m = cv2.resize(k["maske"], (ref.shape[1], ref.shape[0]), interpolation=cv2.INTER_NEAREST) > 0
                if m.sum() < 20:
                    continue
                for t, bilder in v:
                    g = bilder.get(i)
                    if g is not None and (np.abs(g.astype(np.int16)[m] - ref[m]) > 25).mean() > 0.4:
                        je_kamera.append(t)
                        break
            zeiten.append((float(np.median(je_kamera)) if je_kamera else float("inf"), pos))
        reihenfolge = [pos for _, pos in sorted(zeiten)]
        if reihenfolge != list(range(len(neue))):
            print("Reihenfolge der gleichzeitig erkannten Darts nach Einschlagzeit korrigiert")
        return [neue[p] for p in reihenfolge]

    def _zeiten_loggen(self, t_start, anzahl, bilder=None):
        """Wie lange hat es gedauert? (protokoll_kameras/zeiten.csv) Wartezeit = Bewegung bis Auswertung,
        unruhig_bis = wie lange vor der Auswertung sich jede Kamera zuletzt bewegt hat."""
        try:
            jetzt = time.time()
            seit = getattr(self, "_bewegung_seit", None)
            unruhig = getattr(self, "_unruhig_bis", {})
            datei = os.path.join(HIER, "protokoll_kameras", "zeiten.csv")
            neu = not os.path.exists(datei)
            with open(datei, "a") as f:
                if neu:
                    f.write("uhrzeit;neue_darts;darts_im_board;wartezeit_s;rechenzeit_s;" +
                            ";".join(f"kam{i}_zuletzt_bewegt_vor_s" for i in sorted(self.erk)) + "\n")
                f.write(f"{time.strftime('%H:%M:%S')};{anzahl};{len(self.darts)};"
                        f"{(t_start - seit) if seit else -1:.2f};{jetzt - t_start:.2f};" +
                        ";".join(f"{t_start - unruhig[i]:.2f}" if i in unruhig else "" for i in sorted(self.erk)) + "\n")
            if bilder and seit and t_start - seit > 2.5:
                self._bewegung_bild(bilder)
            self._bewegung_seit = None
        except Exception as ex:
            print("Zeitprotokoll:", ex)

    def _bewegung_bild(self, bilder):
        """Hat es lange gedauert, bis alle Kameras ruhig waren: Bild sichern, wo sie Bewegung gesehen haben
        (rot = oft bewegt). protokoll_kameras/bewegung/, die letzten 30 bleiben."""
        ordner = os.path.join(HIER, "protokoll_kameras", "bewegung")
        os.makedirs(ordner, exist_ok=True)
        kacheln = []
        for i in sorted(bilder):
            e = self.erk[i]
            k = cv2.resize(bilder[i], (e.kb, e.kh))
            if e.bew_maske is not None:
                stark = np.clip(e.bew_maske.astype(np.float32) * 40, 0, 255).astype(np.uint8)
                k[stark > 0] = (0.4 * k[stark > 0] + 0.6 * np.array([0, 0, 255])).astype(np.uint8)
                cv2.putText(k, f"Kamera {i}: {int(e.bew_maske.max())}x", (5, 15), cv2.FONT_HERSHEY_SIMPLEX, 0.45,
                            (255, 255, 255), 1)
            kacheln.append(k)
        cv2.imwrite(os.path.join(ordner, time.strftime("%H%M%S") + ".jpg"), np.hstack(kacheln))
        for alt in sorted(os.listdir(ordner))[:-30]:
            os.remove(os.path.join(ordner, alt))

    def _beste_gruppe(self, kands):
        """Waehlt aus den Kandidaten aller Kameras die Kombination, die am besten zu einem Dart passt
        (Linien treffen sich, Spitzen liegen dort, wo sie liegen koennen). Gibt {kamera: index} zurueck."""
        from itertools import product
        kams = list(kands)
        optionen = [[None] + list(range(len(kands[i]))) for i in kams]
        beste, best_wert = None, None
        for wahl in product(*optionen):
            g = {i: j for i, j in zip(kams, wahl) if j is not None}
            if len(g) < 2:
                continue
            r = bewerten([self.erk[i].fund(kands[i][j]) for i, j in g.items()])
            if r is None:
                continue
            wert = (len(g), -r[1])
            if best_wert is None or wert > best_wert:
                beste, best_wert = g, wert
        return beste

    def _linie_absuchen(self, bilder, kandidaten, funde, punkt, belegt=None):
        """Nur eine Kamera hat den Dart sicher gefunden (die anderen: verdeckt oder mit einem anderen Dart
        verschmolzen). Entlang ihrer Linie suchen, wo die anderen Kameras am Board eine Veraenderung sehen."""
        i0 = next(iter(kandidaten))
        p1, p2 = self.erk[i0].board_linie(kandidaten[i0])
        richtung = (p2 - p1) / (np.linalg.norm(p2 - p1) + 1e-9)
        masken = {}
        for i, b in bilder.items():
            if i != i0:
                mm = self._diff(i, b)
                if belegt and i in belegt:          # Pixel anderer, schon zugeordneter Darts nicht mitzaehlen
                    mm = mm & (1 - cv2.dilate(belegt[i], np.ones((7, 7), np.uint8)))
                masken[i] = mm
        if not masken:
            return punkt, 1
        bestes, best_t = 0.0, 0.0
        for t in np.arange(-NAH_MAX, WEG_MAX + 1, 2.0):    # richtung zeigt zur Kamera
            q = punkt + t * richtung
            if np.hypot(*q) > 240:
                continue
            wert = 0.0
            for i, m in masken.items():
                u, v = self.erk[i].m.board_zu_bild([q])[0]
                u, v = int(round(u)), int(round(v))
                h, w = m.shape
                if 0 <= u < w and 0 <= v < h:
                    # Spitze und das Stueck Dart darueber
                    wert += m[max(0, v - 30):v + 4, max(0, u - 4):u + 5].mean()
            if wert > bestes:
                bestes, best_t = wert, t
        if bestes > 0.25:
            return punkt + best_t * richtung, 1 + sum(1 for _ in masken)
        return punkt, 1

    def _diff(self, i, b):
        """Veraenderung gegenueber der Referenz, pro Schritt nur einmal berechnet (spart Zeit)."""
        c = getattr(self, "_diff_cache", None)
        if c is None:
            c = self._diff_cache = {}
        if i not in c:
            c[i] = self.erk[i].diff(self.erk[i].ref, b, thr=25)
        return c[i]

    def _aenderungen(self, bilder):
        return {i: self._diff(i, b) for i, b in bilder.items()}

    def _nachkalibrieren(self, bilder):
        """Konnte beim Start nicht frisch kalibriert werden (z. B. steckten noch Darts), wird das beim
        ersten leeren Board im Hintergrund nachgeholt. So passt die Kalibrierung auch, wenn eine
        Kamera seit dem letzten Mal minimal verrutscht ist."""
        offen = [i for i in bilder if str(self.status.get(i, "")).startswith("Kalibrierung geladen")]
        if not offen or getattr(self, "_nachkal_laeuft", False):
            return
        self._nachkal_laeuft = True
        kopien = {i: bilder[i].copy() for i in offen}

        def arbeit():
            try:
                for i, b in kopien.items():
                    eintrag = self.kalib["kameras"].get(str(i), {})
                    m, info = kalibrieren(b, eintrag.get("vorne", 20))
                    if m is None:
                        continue
                    with self.lock:
                        if self.darts:            # inzwischen wird schon wieder geworfen: spaeter erneut
                            continue
                        e = self.erk[i]
                        neu = KameraErkenner(m, b)
                        neu.ref, neu.leer = e.ref, e.leer
                        self.erk[i] = neu
                        self.status[i] = info
                        eintrag.update(modell=m.als_dict(), fehler=m.fehler, punkte=m.punkte, zeit=time.time())
                        kalib_speichern(self.kalib)
                    print(f"Kamera {i} nachkalibriert: {info}")
            except Exception as ex:
                print("Nachkalibrieren fehlgeschlagen:", ex)
            finally:
                self._nachkal_laeuft = False
        threading.Thread(target=arbeit, daemon=True).start()

    # --- Wachhund: ist eine Kamera verdreht kalibriert?
    def _drehung_pruefen(self, fundpunkte, neue, kameras):
        """Vergleicht bei jedem sicher erkannten Dart (mind. 2 Kameras) den Fund jeder Kamera mit dem Ergebnis.
        Liegt der Fund einer Kamera immer wieder ein ganzes Feld oder mehr daneben (gleicher Abstand zum Bull,
        aber anderer Winkel), ist ihre Kalibrierung verdreht – meist stimmt die Zahl "vorne" nicht mehr."""
        if len(kameras) < 3:
            return
        dreh = self.__dict__.setdefault("_dreh", {})
        verdreht = self.__dict__.setdefault("verdreht", {})

        def winkel(p):
            return float(np.degrees(np.arctan2(p[0], -p[1])))
        for d in neue:
            if d.get("n", 0) < 2:
                continue
            P = np.array(d["punkt"], float)
            rP = float(np.hypot(*P))
            if not 25 < rP < 175:
                continue
            for i in kameras:
                best = None
                for q in fundpunkte.get(i, []):
                    rq = float(np.hypot(*q))
                    if rq < 15 or abs(rq - rP) > 30:
                        continue
                    dw = (winkel(q) - winkel(P) + 180) % 360 - 180
                    if best is None or abs(dw) < abs(best):
                        best = dw
                if best is None or abs(best) > 60:
                    continue
                dq = dreh.setdefault(i, deque(maxlen=40))
                dq.append(best)
                if len(dq) < 15:
                    continue
                w = np.array(dq)
                daneben = float(np.mean(np.abs(w) > 10))
                med = float(np.median(w))
                if daneben > 0.7 and abs(med) > 12:
                    k = int(round(med / 18)) or (1 if med > 0 else -1)
                    if verdreht.get(i) != k:
                        print(f"ACHTUNG: Kamera {i} liegt meist {med:+.0f} Grad daneben – Kalibrierung verdreht? "
                              f"Bitte im Kameramenue neu kalibrieren und die Zahl vorne pruefen.")
                    verdreht[i] = k
                elif daneben < 0.4 and i in verdreht:
                    del verdreht[i]

    # --- Trainingsdaten fuer eine spaetere KI
    def ki_uebersicht(self):
        if not hasattr(self, "_ki_anzahl"):
            n, groesse = 0, 0
            try:
                for tag in os.scandir(KI_ORDNER):
                    if tag.is_dir():
                        for d in os.scandir(tag.path):
                            if d.is_dir():
                                n += 1
                                for f in os.scandir(d.path):
                                    groesse += f.stat().st_size
            except FileNotFoundError:
                pass
            self._ki_anzahl, self._ki_bytes = n, groesse
        return dict(anzahl=self._ki_anzahl, mb=round(self._ki_bytes / 1e6))

    def _ki_daten(self, datei, vorher, bilder, punkt, n, kand_px, alle_darts):
        """Pro erkanntem Dart: unveraenderte Kamerabilder (vorher/nachher, auf das Board zugeschnitten, volle
        Aufloesung) plus wo die Spitze laut Ergebnis in jedem Bild liegt. Wird der Dart spaeter korrigiert,
        landet die Korrektur in meta.json (siehe korrektur_merken)."""
        try:
            if shutil.disk_usage(HIER).free < KI_MIN_FREI_GB * 1e9:
                return
            self.ki_uebersicht()
            ordner = os.path.join(KI_ORDNER, os.path.basename(os.path.dirname(datei)), os.path.basename(datei)[:-4])
            os.makedirs(ordner, exist_ok=True)
            meta = dict(punkt=[float(punkt[0]), float(punkt[1])], feld=feld(*punkt)[0], kameras=n, zeit=time.time(),
                        darts_auf_board=alle_darts, korrektur=None, kams={})
            groesse = 0
            for i, b in bilder.items():
                m = self.erk[i].m
                h, w = b.shape[:2]
                rand = m.board_zu_bild([bpt(235, a) for a in range(0, 360, 10)])
                x0, y0 = max(0, int(rand[:, 0].min())), max(0, int(rand[:, 1].min()))
                x1, y1 = min(w, int(rand[:, 0].max()) + 1), min(h, int(rand[:, 1].max()) + 1)
                if x1 - x0 < 50 or y1 - y0 < 50:
                    x0, y0, x1, y1 = 0, 0, w, h
                ref = vorher[i][0]
                for name, bild in (("vor", ref), ("nach", b)):
                    f = os.path.join(ordner, f"kam{i}_{name}.jpg")
                    cv2.imwrite(f, bild[y0:y1, x0:x1], [cv2.IMWRITE_JPEG_QUALITY, 85])
                    groesse += os.path.getsize(f)
                spitze = m.board_zu_bild([punkt])[0]
                andere = m.board_zu_bild(alle_darts) if alle_darts else np.zeros((0, 2))
                meta["kams"][str(i)] = dict(
                    ausschnitt=[x0, y0, x1, y1],
                    spitze_px=[float(spitze[0] - x0), float(spitze[1] - y0)],
                    erkannt_px=([float(kand_px[i][0][0] - x0), float(kand_px[i][0][1] - y0)] if i in kand_px else None),
                    erkannt_achse=([float(kand_px[i][1][0]), float(kand_px[i][1][1])] if i in kand_px else None),
                    darts_px=[[float(p[0] - x0), float(p[1] - y0)] for p in andere],
                    kalibrierung=self.kalib["kameras"].get(str(i), {}),
                    verdreht=getattr(self, "verdreht", {}).get(i))     # dann stimmt spitze_px dieser Kamera nicht
            with open(os.path.join(ordner, "meta.json"), "w") as f:
                json.dump(meta, f)
            self._ki_anzahl += 1
            self._ki_bytes += groesse
        except Exception as e:
            print("KI-Daten nicht gespeichert:", e)

    def _protokoll_datei(self, punkt, zusatz=""):
        """Dateiname fuers Protokollbild; ein Unterordner pro Tag, damit der Ordner uebersichtlich bleibt."""
        ordner = os.path.join(HIER, "protokoll_kameras", time.strftime("%Y-%m-%d"))
        os.makedirs(ordner, exist_ok=True)
        self.zaehler = getattr(self, "zaehler", 0) + 1
        name = "kein_dart" if zusatz == "nichts_erkannt" else feld(*punkt)[0]
        return os.path.join(ordner, f"{time.strftime('%H%M%S')}_dart{self.zaehler:03d}_{name}{'_' + zusatz if zusatz else ''}.jpg")

    def _rohbilder(self, datei, vorher, bilder, punkt, n):
        """Unveraenderte Kamerabilder vor und nach dem Dart (plus leeres Board) sichern, damit sich eine
        Fehlerkennung spaeter genau nachrechnen laesst. Es bleiben nur die letzten 60 Darts liegen."""
        try:
            ordner = datei[:-4] + "_roh"
            os.makedirs(ordner, exist_ok=True)
            for i, b in bilder.items():
                ref, leer = vorher[i]
                cv2.imwrite(os.path.join(ordner, f"kam{i}_nachher.jpg"), b, [cv2.IMWRITE_JPEG_QUALITY, 93])
                cv2.imwrite(os.path.join(ordner, f"kam{i}_vorher.jpg"), ref, [cv2.IMWRITE_JPEG_QUALITY, 93])
                cv2.imwrite(os.path.join(ordner, f"kam{i}_leer.jpg"), leer, [cv2.IMWRITE_JPEG_QUALITY, 93])
            with open(os.path.join(ordner, "info.json"), "w") as f:
                json.dump(dict(punkt=[float(punkt[0]), float(punkt[1])], kameras=n, feld=feld(*punkt)[0],
                               darts_vorher=[list(map(float, d["punkt"])) for d in self.darts],
                               kalibrierung={str(i): self.kalib["kameras"].get(str(i), {}) for i in bilder}), f)
            tag = os.path.dirname(datei)
            alle = sorted(d for d in os.listdir(tag) if d.endswith("_roh"))
            for alt in alle[:-60]:
                shutil.rmtree(os.path.join(tag, alt), ignore_errors=True)
        except Exception as e:
            print("Rohbilder nicht gespeichert:", e)

    def _protokoll(self, bilder, kandidaten, punkt, zusatz="", aenderung=None, datei=None):
        """Speichert pro Dart ein Bild aller Kameras (zum Auswerten von Fehlern)."""
        try:
            if datei is None:
                datei = self._protokoll_datei(punkt, zusatz)
            nummer = os.path.basename(datei).split("_")[1].replace("dart", "")
            name = "kein_dart" if zusatz == "nichts_erkannt" else feld(*punkt)[0]
            kacheln = []
            for i, b in sorted(bilder.items()):
                e = self.erk[i]
                o = overlay(b, e.m)
                if aenderung is not None and i in aenderung:      # veraenderte Pixel magenta einfaerben
                    sel = aenderung[i] > 0
                    o[sel] = (0.5 * o[sel] + 0.5 * np.array([255, 0, 255])).astype(np.uint8)
                k = kandidaten.get(i)
                if k is not None:
                    p1 = (k["px"] - 300 * k["achse"]).astype(int)
                    cv2.line(o, tuple(p1), tuple(k["px"].astype(int)), (0, 255, 255), 1, cv2.LINE_AA)
                    cv2.circle(o, tuple(k["px"].astype(int)), 7, (0, 255, 255), 2)
                if zusatz != "nichts_erkannt":
                    ziel = e.m.board_zu_bild([punkt])[0].astype(int)
                    cv2.drawMarker(o, tuple(ziel), (0, 0, 255), cv2.MARKER_CROSS, 22, 2)
                cv2.putText(o, f"Kamera {i}", (20, 40), cv2.FONT_HERSHEY_SIMPLEX, 1.2, (255, 255, 255), 3)
                kacheln.append(cv2.resize(o, (640, 360)))
            while len(kacheln) % 2:
                kacheln.append(np.zeros_like(kacheln[0]))
            gitter = np.vstack([np.hstack(kacheln[j:j + 2]) for j in range(0, len(kacheln), 2)])
            cv2.putText(gitter, f"Dart {int(nummer)}: {name}{' (' + zusatz + ')' if zusatz else ''}  ({punkt[0]:.0f}, {punkt[1]:.0f}) mm", (20, gitter.shape[0] - 20),
                        cv2.FONT_HERSHEY_SIMPLEX, 1.0, (61, 255, 138), 2)
            cv2.imwrite(datei, gitter,
                        [cv2.IMWRITE_JPEG_QUALITY, 85])
        except Exception as e:
            print("Protokollbild fehlgeschlagen:", e)

    def _dart_weg(self, dart, bilder):
        """Steckt der Dart noch? Verglichen wird mit dem Bild direkt nach seinem Einschlag."""
        stimmen, gesamt = 0, 0
        for i, info in dart["kams"].items():
            if i not in bilder:
                continue
            e = self.erk[i]
            flaeche = max(1, int(info["maske"].sum()))
            anders = int(e.diff(info["nach"], bilder[i], maske=info["maske"]).sum())
            gesamt += 1
            if anders > 0.3 * flaeche:
                stimmen += 1
        return gesamt > 0 and stimmen * 2 >= gesamt + (1 if gesamt > 1 else 0)

    def _rausgefallen(self, indizes, bilder):
        gefallen = [self.darts[j] for j in indizes]
        self.darts = [d for j, d in enumerate(self.darts) if j not in indizes]
        for d in gefallen:
            # Nur dort, wo der Dart steckte, das Vergleichsbild erneuern (ein gerade neu geworfener Dart soll
            # ja weiterhin als neu erkannt werden)
            for i, k in d.get("kams", {}).items():
                if i in bilder:
                    m = cv2.dilate(k["maske"], np.ones((15, 15), np.uint8)) > 0
                    self.erk[i].ref[m] = bilder[i][m]
            print(f"Dart rausgefallen ({d['punkt'][0]:.0f}, {d['punkt'][1]:.0f}) mm – zaehlt 0")
            self.warteschlange.append(("rausgefallen", d.get("datei"), tuple(d["punkt"])))
        return self.warteschlange.pop(0)

    def _sieht_aus_wie_vorher(self, dart, bilder):
        """Ist an der Stelle des Darts wieder das Bild von vor seinem Einschlag zu sehen (= Dart ist weg)?"""
        stimmen, gesamt = 0, 0
        for i, info in dart["kams"].items():
            if i not in bilder or info.get("vor") is None:
                continue
            e = self.erk[i]
            flaeche = max(1, int(info["maske"].sum()))
            gesamt += 1
            if int(e.diff(info["vor"], bilder[i], maske=info["maske"]).sum()) < 0.25 * flaeche:
                stimmen += 1
        return gesamt > 0 and stimmen * 2 > gesamt

    def _leer_merken(self, i, b):
        """Das Bild vom leeren Board nur erneuern, wenn das Board auch wirklich leer aussieht (nur Licht
        hat sich etwas geaendert). Steckten beim Ziehen noch Darts oder war eine Hand im Bild, bleibt das
        alte leere Bild. So erkennt die Kamera spaeter herausgezogene Darts als gezogen und nicht als neu.
        Nach 2 Minuten ohne Wechsel wird trotzdem uebernommen (z. B. ein Dart bleibt absichtlich stecken)."""
        e = self.erk[i]
        if int(e.diff(e.leer, b).sum()) < 600 * e.skala or time.time() - e.leer_seit > 120:
            e.leer = b.copy()
            e.leer_seit = time.time()

    def _jemand_davor(self, bilder):
        """Steht jemand vor dem Board (Arm, Hand, Koerper)? Grosse Veraenderung gegenueber dem leeren Board."""
        return any(self._parallel(lambda i: int(self.erk[i].diff(self.erk[i].leer, bilder[i]).sum()) > 8000 * self.erk[i].skala,
                                  list(bilder)))

    def _board_leer(self, bilder):
        """Rueckfallebene: sieht das ganze Board wieder aus wie leer?"""
        werte = self._parallel(lambda i: int(self.erk[i].diff(self.erk[i].leer, bilder[i]).sum()) < 250 * self.erk[i].skala,
                               list(bilder))
        return len(werte) > 0 and sum(werte) * 2 > len(werte)
