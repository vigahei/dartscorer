"""Sprachdateien abspielen, auf jedem System.
Mac: Bordmittel (afplay/afinfo/say). Windows/Linux: pygame (pip install pygame).
Jede Wiedergabe ist ein Objekt mit poll() (None = laeuft noch) und terminate(), wie ein Prozess."""
import os
import subprocess
import sys
import threading

MAC = sys.platform == "darwin"
_pg = None
_pg_fehler = None
_laengen = {}


def _pygame():
    global _pg, _pg_fehler
    if _pg is None and _pg_fehler is None:
        try:
            os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")
            import pygame
            pygame.mixer.init(frequency=44100)
            pygame.mixer.set_num_channels(8)
            _pg = pygame
        except Exception as e:
            _pg_fehler = str(e)
            print("Ton nicht verfuegbar (pygame fehlt? -> python -m pip install pygame):", e)
    return _pg


def verfuegbar():
    return MAC or _pygame() is not None


class _Folge:
    """Spielt Dateien nacheinander in einem Hintergrund-Thread (pygame)."""

    def __init__(self, pfade, verzoegerung=0.0, lautst=1.0):
        self._stop = threading.Event()
        self._t = threading.Thread(target=self._lauf, args=(list(pfade), verzoegerung, lautst), daemon=True)
        self._t.start()

    def _lauf(self, pfade, verzoegerung, lautst):
        pg = _pygame()
        if not pg or self._stop.wait(verzoegerung):
            return
        for p in pfade:
            try:
                snd = pg.mixer.Sound(p)
            except Exception as e:
                print("Kann nicht abspielen:", p, e)
                continue
            snd.set_volume(max(0.0, min(1.0, lautst)))
            kanal = snd.play()
            while kanal is not None and kanal.get_busy():
                if self._stop.wait(0.02):
                    kanal.stop()
                    return
            if self._stop.is_set():
                return

    def poll(self):
        return None if self._t.is_alive() else 0

    def terminate(self):
        self._stop.set()


def folge(pfade, verzoegerung=0.0, lautst=1.0):
    """Dateien nacheinander abspielen (optional verzoegert und leiser). Gibt ein Wiedergabe-Objekt zurueck."""
    if MAC:
        if verzoegerung or lautst != 1.0:
            return subprocess.Popen(["sh", "-c", 'sleep "$1"; v="$2"; shift 2; for f in "$@"; do afplay -v "$v" "$f"; done',
                                     "sh", str(verzoegerung), str(lautst)] + list(pfade))
        return subprocess.Popen(["sh", "-c", 'for f in "$@"; do afplay "$f"; done', "sh"] + list(pfade))
    return _Folge(pfade, verzoegerung, lautst)


def sprechen(text):
    """Notfall-Stimme, wenn keine Sprachdatei da ist (nur Mac). Gibt ein Wiedergabe-Objekt oder None zurueck."""
    if MAC:
        return subprocess.Popen(["say", "-v", "Daniel", text])
    return None


def dauer(datei):
    """Laenge einer Audiodatei in Sekunden oder None."""
    if datei in _laengen:
        return _laengen[datei]
    d = None
    try:
        if MAC:
            import re
            out = subprocess.run(["afinfo", datei], capture_output=True, text=True, timeout=5).stdout
            m = re.search(r"estimated duration:\s*([0-9.]+)", out)
            d = float(m.group(1)) if m else None
        else:
            pg = _pygame()
            d = pg.mixer.Sound(datei).get_length() if pg else None
    except Exception:
        d = None
    if d:
        _laengen[datei] = d
    return d


def abspielen_und_warten(datei):
    w = folge([datei])
    if MAC:
        w.wait()
    else:
        w._t.join()
