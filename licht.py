"""LED-Licht an der Dartwand ueber WLED (JSON-API im WLAN).

Ein Hintergrund-Thread beobachtet den App-Zustand (Effekte wie 180/Bust/Leg, Walk-ons, Bildschirm)
und schickt passende Lichtbefehle an den WLED-Controller. Kurze Effekte laufen ein paar Sekunden
und kehren dann zum Grundlicht zurueck. Effekte werden ueber ihren WLED-Namen gesucht, nicht ueber
feste Nummern (die unterscheiden sich je nach WLED-Version).
"""
import json
import queue
import threading
import time
import urllib.request

# Farben als (r, g, b)
WEISS_WARM = (255, 190, 120)
GRUEN = (61, 255, 138)
ROT = (255, 20, 30)
GOLD = (255, 190, 40)
BLAU = (40, 120, 255)

# Grundfarbe je Turnier-Design (wie am Scoreboard)
DESIGN_FARBE = {None: GRUEN, "wm": (215, 249, 75), "pw": (63, 208, 255), "pl": (255, 63, 209),
                "xmas": (215, 38, 61), "gs": GOLD, "wc": (63, 208, 255)}

# Farben der eigenen Walk-on-Designs (Top 10 der Welt), wie in web/walkon_top10*
WALKON_FARBEN = {
    "t10_littler": ((140, 40, 255), (255, 212, 0)), "t10_vanveen": ((255, 110, 0), (255, 200, 120)),
    "t10_price": ((150, 220, 255), (200, 16, 46)), "t10_humphries": ((30, 91, 184), (255, 255, 255)),
    "t10_clayton": ((200, 16, 46), (0, 166, 81)), "t10_mvg": ((124, 255, 79), (20, 120, 20)),
    "t10_smith": ((255, 255, 255), (255, 20, 20)), "t10_wade": ((30, 50, 110), (242, 193, 78)),
    "t10_aspinall": ((31, 79, 200), (227, 32, 46)), "t10_bunting": ((227, 16, 30), (200, 210, 220)),
    "blitz": ((60, 140, 255), (255, 255, 255)), "gruen": ((124, 255, 79), (20, 120, 20)),
    "xmas": ((215, 38, 61), (46, 143, 100)), "xmas_spieler": ((215, 38, 61), (244, 201, 93)),
}


class Licht:
    def __init__(self, app):
        self.app = app
        self._q = queue.Queue()
        self._effekte = {}          # Name -> Nummer, vom Controller gelesen
        self._segmente = [0]
        self.status = "aus"          # aus / verbunden / keine Verbindung
        self._zurueck_um = 0         # wann ein kurzer Effekt endet
        self._letzt = dict(effekt=None, walkon=None, walkon_phase=None, grund=None)
        threading.Thread(target=self._sender, daemon=True).start()
        threading.Thread(target=self._beobachter, daemon=True).start()

    # ---------------------------------------------------------------- Einstellungen
    def cfg(self):
        c = self.app.einstellungen.get("licht") or {}
        return dict(an=bool(c.get("an")), ip=(c.get("ip") or "").strip(), hell=int(c.get("hell") or 160))

    def uebersicht(self):
        c = self.cfg()
        return dict(an=c["an"], ip=c["ip"], hell=c["hell"], status=self.status)

    # ---------------------------------------------------------------- HTTP
    def _http(self, pfad, daten=None, timeout=1.5):
        ip = self.cfg()["ip"]
        if not ip:
            raise OSError("keine IP")
        url = "http://%s%s" % (ip, pfad)
        if daten is None:
            req = urllib.request.Request(url)
        else:
            req = urllib.request.Request(url, data=json.dumps(daten).encode(), method="POST",
                                         headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read().decode() or "{}")

    def verbinden(self):
        """Effektliste und Segmente vom Controller lesen. Gibt True zurueck, wenn er erreichbar ist."""
        try:
            namen = self._http("/json/eff", timeout=2.5)
            self._effekte = {n.lower(): i for i, n in enumerate(namen)}
            st = self._http("/json/state", timeout=2.5)
            self._segmente = [s.get("id", i) for i, s in enumerate(st.get("seg") or [{}])] or [0]
            self.status = "verbunden"
            return True
        except Exception as e:
            print("Licht: keine Verbindung zu WLED:", e)
            self.status = "keine Verbindung"
            return False

    def _fx(self, *namen):
        for n in namen:
            if n.lower() in self._effekte:
                return self._effekte[n.lower()]
        return 0

    def _sender(self):
        """Schickt immer nur den neuesten Befehl (alte, noch nicht gesendete werden verworfen)."""
        while True:
            daten = self._q.get()
            while not self._q.empty():
                try:
                    daten = self._q.get_nowait()
                except queue.Empty:
                    break
            if not self.cfg()["an"]:
                continue
            try:
                if not self._effekte:
                    if not self.verbinden():
                        continue
                self._http("/json/state", daten)
                self.status = "verbunden"
            except Exception as e:
                self.status = "keine Verbindung"
                print("Licht: Befehl ging nicht durch:", e)

    # ---------------------------------------------------------------- Bausteine
    def setzen(self, fx, farben, bri=None, sx=128, ix=128, dauer=None, uebergang=4):
        """fx: Effektname(n); farben: bis zu 3 Farben. dauer: Sekunden, danach zurueck zum Grundlicht."""
        if isinstance(fx, str):
            fx = (fx,)
        cols = [list(f) for f in farben][:3]
        seg = dict(fx=self._fx(*fx), sx=sx, ix=ix, col=cols, pal=0)
        daten = dict(on=True, bri=int(bri if bri is not None else self.cfg()["hell"]), transition=uebergang,
                     seg=[dict(seg, id=i) for i in self._segmente])
        self._q.put(daten)
        self._zurueck_um = time.time() + dauer if dauer else 0

    def grundlicht(self):
        a = self.app
        im_spiel = a.match is not None and a.bildschirm in ("spiel", "ende")
        farbe = DESIGN_FARBE.get(a._design(), GRUEN)
        if a._design() == "xmas":
            self.setzen(("Chase 2", "Running", "Chase"), [ROT, (46, 143, 100)], bri=int(self.cfg()["hell"] * .5), sx=40, uebergang=10)
        elif im_spiel:
            self.setzen("Solid", [farbe], bri=int(self.cfg()["hell"] * .45), uebergang=10)
        else:
            self.setzen("Solid", [WEISS_WARM], bri=int(self.cfg()["hell"] * .5), uebergang=10)

    def testen(self):
        if not self.verbinden():
            return False
        self.setzen(("Rainbow", "Colorloop"), [GRUEN], sx=180, dauer=4)
        return True

    # ---------------------------------------------------------------- Reaktionen
    def _effekt(self, e):
        typ = e.get("typ")
        if typ == "180":
            self.setzen(("Strobe Mega", "Strobe"), [ROT, (255, 255, 255)], bri=255, sx=200, dauer=3.5, uebergang=0)
        elif typ == "bust":
            self.setzen("Blink", [ROT], bri=200, sx=230, dauer=1.6, uebergang=0)
        elif typ in ("leg", "set"):
            if e.get("big_fish"):
                self.setzen(("Fireworks", "Sparkle+"), [GOLD, (255, 255, 255)], bri=255, sx=200, ix=200, dauer=5, uebergang=0)
            else:
                self.setzen(("Chase", "Running"), [GRUEN, (0, 0, 0)], bri=255, sx=220, dauer=3, uebergang=0)
        elif typ == "match":
            if e.get("neun"):
                self.setzen(("Fireworks", "Sparkle+"), [GOLD, (255, 255, 255)], bri=255, sx=220, ix=255, dauer=12, uebergang=0)
            else:
                self.setzen(("Rainbow", "Colorloop"), [GRUEN], bri=255, sx=230, dauer=8, uebergang=0)
        elif typ == "ricky_level":
            self.setzen(("Twinkle", "Sparkle"), [ROT, (46, 143, 100), GOLD], bri=230, sx=180, dauer=3.4, uebergang=0)

    def _walkon(self, w, phase):
        f1, f2 = WALKON_FARBEN.get(w.get("thema") or "", (GRUEN, (255, 255, 255)))
        if phase == "warten":
            self.setzen("Solid", [(0, 0, 0)], bri=1, uebergang=6)          # Halle dunkel, gleich geht's los
        elif phase == "intro":
            self.setzen("Breathe", [f1], bri=self.cfg()["hell"], sx=90, uebergang=8)
        elif phase == "refrain":
            if w.get("thema") == "blitz":
                self.setzen(("Lightning", "Strobe"), [f1, f2], bri=255, sx=200, ix=200, uebergang=0)
            else:
                self.setzen(("Chase 2", "Running", "Chase"), [f1, f2], bri=255, sx=200, uebergang=0)

    def _beobachter(self):
        while True:
            time.sleep(0.1)
            try:
                if not self.cfg()["an"]:
                    continue
                a = self.app
                w = a.walkon
                if w and w.get("nr"):
                    phase = "refrain" if w.get("refrain") else "intro" if w.get("laeuft") else "warten"
                    if (w["nr"], phase) != (self._letzt["walkon"], self._letzt["walkon_phase"]):
                        self._letzt.update(walkon=w["nr"], walkon_phase=phase)
                        self._walkon(w, phase)
                    continue
                if self._letzt["walkon"] is not None:           # Walk-on vorbei
                    self._letzt.update(walkon=None, walkon_phase=None, grund=None)
                e = a.effekt
                if e and e.get("id") and e["id"] != self._letzt["effekt"]:
                    self._letzt["effekt"] = e["id"]
                    if time.time() - float(e["id"]) < 3:
                        self._effekt(e)
                        continue
                if self._zurueck_um and time.time() >= self._zurueck_um:
                    self._zurueck_um = 0
                    self._letzt["grund"] = None
                if self._zurueck_um:
                    continue
                grund = (a._design(), a.match is not None and a.bildschirm in ("spiel", "ende"), self.cfg()["hell"])
                if grund != self._letzt["grund"]:
                    self._letzt["grund"] = grund
                    self.grundlicht()
            except Exception as e:
                print("Licht:", e)
                time.sleep(1)
