"""Caller-Ansagen: nutzt das Caller-Paket (sounds/caller), sonst die aelteren englischen Sounds,
sonst die Mac-Stimme. Effekte (Publikum) laufen leiser und setzen nach dem Call ein."""
import glob
import os
import random
import re
import subprocess
import sys
import threading
import time

import audio

ORDNER = os.path.join(os.path.dirname(os.path.abspath(__file__)), "sounds")
CALLER = os.path.join(ORDNER, "caller")
MC = os.path.join(ORDNER, "mc")

EINER = ["zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten", "eleven",
         "twelve", "thirteen", "fourteen", "fifteen", "sixteen", "seventeen", "eighteen", "nineteen"]
ZEHNER = ["", "", "twenty", "thirty", "forty", "fifty", "sixty", "seventy", "eighty", "ninety"]
ANZAHL = ["", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten", "eleven", "twelve",
          "thirteen", "fourteen", "fifteen", "sixteen", "seventeen", "eighteen", "nineteen", "twenty", "twenty-one"]


def zahl_englisch(n):
    if n < 20:
        return EINER[n]
    if n < 100:
        z, e = divmod(n, 10)
        return ZEHNER[z] + ("" if e == 0 else "-" + EINER[e])
    h, r = divmod(n, 100)
    return EINER[h] + " hundred" + ("" if r == 0 else " and " + zahl_englisch(r))


def name_datei(name):
    return re.sub(r"[^a-z0-9äöüß_-]", "_", name.strip().lower())


class Ansage:
    def __init__(self, an=True):
        self.an = an and audio.verfuegbar()
        self.procs = []
        self.lock = threading.Lock()

    # ---------------------------------------------- Dateien finden
    def _caller(self, name):
        """Eine Datei aus dem Caller-Paket; bei mehreren Varianten (v1, v2 …) zufaellig eine."""
        ordner = os.path.join(CALLER, name)
        if os.path.isdir(ordner):
            varianten = sorted(glob.glob(os.path.join(ordner, "*.mp3")))
            return random.choice(varianten) if varianten else None
        p = os.path.join(CALLER, name + ".mp3")
        return p if os.path.exists(p) else None

    def _alt(self, name):
        p = os.path.join(ORDNER, name + ".mp3")
        return p if os.path.exists(p) else None

    # ---------------------------------------------- Abspielen
    def stopp(self):
        with self.lock:
            self._stopp()

    @staticmethod
    def dauer(datei):
        """Laenge einer Audiodatei in Sekunden, sonst None."""
        return audio.dauer(datei)

    def warten_bis_kurz_vor_ende(self, vorlauf=0.6, hoechstens=35.0):
        """Wartet, bis der MC gleich fertig ist (vorlauf Sekunden vor dem Ende), damit die Musik genau mit
        dem Namen in den Refrain springt. Ist die Laenge unbekannt, bis er ganz fertig ist."""
        ende = getattr(self, "mc_ende", None)
        if not ende:
            return self.warten(hoechstens)
        grenze = min(ende - vorlauf, time.time() + hoechstens)
        while time.time() < grenze:
            with self.lock:
                laeuft = any(p.poll() is None for p in self.procs)
            if not laeuft:
                return
            time.sleep(0.05)

    def _stopp(self):
        for p in self.procs:
            if p.poll() is None:
                p.terminate()
        self.procs = []

    def _spiele(self, pfade, text, effekt=None, effekt_start=0.0, effekt_lautst=0.5):
        """Spielt Sprachdateien nacheinander; Effekt leiser und versetzt darunter."""
        if not self.an:
            return
        with self.lock:
            self._stopp()
            try:
                if pfade and all(pfade):
                    self.procs.append(audio.folge(pfade))
                elif text:
                    w = audio.sprechen(text)
                    if w:
                        self.procs.append(w)
                eff = self._alt(effekt) if effekt else None
                if eff:
                    self.procs.append(audio.folge([eff], effekt_start, effekt_lautst))
            except Exception:
                self.an = False

    def _mc(self, name):
        ordner = os.path.join(MC, name)
        if os.path.isdir(ordner):
            v = sorted(glob.glob(os.path.join(ordner, "*.mp3")))
            return random.choice(v) if v else None
        p = os.path.join(MC, name + ".mp3")
        return p if os.path.exists(p) else None

    def spricht(self):
        with self.lock:
            return any(p.poll() is None for p in self.procs)

    def warten(self, hoechstens=9.0):
        """Wartet, bis die laufenden Ansagen fertig gesprochen sind (z. B. der MC beim Walk-on)."""
        ende = time.time() + hoechstens
        while time.time() < ende:
            with self.lock:
                laeuft = any(p.poll() is None for p in self.procs)
            if not laeuft:
                return
            time.sleep(0.15)

    def mc_satz(self, key, text=""):
        """Fester Satz des MC (z. B. die Einleitung vor den Walk-ons im WM-Finale)."""
        datei = self._mc(f"saetze/{key}")
        if datei:
            self._spiele([datei], text)
        return bool(datei)

    def mc_teile(self, name, spitzname="", intro=None):
        """Die Sprachdateien der MC-Vorstellung (Profis: ein durchgehender Text, sonst "Welcome" + Name)."""
        import ansagen_erzeugen as gen
        teile = gen.mc_teil_auftraege(name, spitzname, intro)
        if teile and all(os.path.exists(d) for d, _ in teile):
            eff = intro.get("effekt")
            effdatei = gen.effekt_datei(eff) if eff else None
            folge = []
            for d, _ in teile:
                folge.append(d)
                if effdatei and os.path.exists(effdatei):
                    folge.append(effdatei)      # z. B. Donner nach "Phil", "The Power" und "Taylor"
            return folge
        if intro:
            gefunden = gen.mc_vorhanden(name, spitzname, intro)
            voll = self._mc(gefunden) if gefunden else None
            if voll:
                return [voll]
        w = self._mc("saetze/welcome")
        gefunden = gen.mc_vorhanden(name, spitzname)
        n = ((self._mc(gefunden) if gefunden else None) or self._mc(f"namen/{name_datei(name)}")
             or self._caller(f"namen/{name_datei(name)}"))
        return [p for p in (w, n) if p] if (w and n) else []

    def mc_dauer(self, name, spitzname="", intro=None):
        """Ungefaehre Laenge der MC-Vorstellung in Sekunden (None, wenn noch nicht erzeugt)."""
        teile = self.mc_teile(name, spitzname, intro)
        laengen = [self.dauer(t) for t in teile]
        return round(sum(laengen) + 0.15 * len(laengen), 1) if laengen and all(laengen) else None

    def mc_vorstellung(self, name, spitzname="", intro=None, vorspann=None):
        """Master of Ceremonies stellt einen Spieler vor (laeuft ueber der Walk-on-Musik).
        Profis mit Vorstellungstext: eine durchgehende Ansage wie im TV, sonst "Welcome" + Name."""
        if not self.an:
            self.mc_ende = None
            return
        import ansagen_erzeugen as gen
        teile = self.mc_teile(name, spitzname, intro)
        if teile and vorspann and os.path.exists(vorspann):
            teile = [vorspann] + teile          # Karriere-Erfolge: "the world number one ..."
        if spitzname and not intro and not gen.mc_vorhanden(name, spitzname):
            print(f"Hinweis: Keine MC-Ansage mit Spitzname fuer {name} ('{spitzname}'). "
                  "Ist die MC-Stimme eingerichtet? -> python3.13 ansagen_erzeugen.py --mc \"MC\" --probe")
        laengen = [self.dauer(t) for t in teile] if teile else []
        self.mc_ende = (time.time() + sum(laengen) + 0.15 * len(laengen)) if laengen and all(laengen) else None
        # wann (Sekunden ab jetzt) die Effekte (z. B. Donner) einsetzen -> Blitze auf dem Bildschirm
        self.mc_effekte = []
        if laengen and all(laengen):
            t = 0.0
            for datei, l in zip(teile, laengen):
                if os.sep + "effekte" + os.sep in datei:
                    self.mc_effekte.append(round(t, 2))
                t += l + 0.15
        with self.lock:
            try:
                if teile:
                    self.procs.append(audio.folge(teile))
                else:
                    w = audio.sprechen(f"Ladies and gentlemen, please welcome {name}!")
                    if w:
                        self.procs.append(w)
            except Exception:
                pass

    # ---------------------------------------------- Ansagen
    def match_start(self, name, fmt, einheit, anzahl, runde=None):
        besonders = {"Finale": "saetze/final", "Halbfinale": "saetze/semifinal",
                     "Viertelfinale": "saetze/quarterfinal"}.get(runde or "")
        vorspann = self._caller(besonders) if besonders else None
        intro = self._caller(f"intro/{fmt}_{anzahl}_{einheit}")
        n = self._caller(f"namen/{name_datei(name)}")
        start = self._caller("saetze/to_throw_first_game_on")
        if not n:
            start = None
        teile = [p for p in (intro, n, start) if p]
        wort = einheit[:-1] if anzahl == 1 else einheit
        text = (f"Ladies and gentlemen, this is {'the best of' if fmt == 'best' else 'first to'} "
                f"{ANZAHL[min(anzahl, 21)]} {wort}. {name} to throw first. Game on!")
        if vorspann:
            teile = [vorspann] + teile
            text = {"Finale": "Ladies and gentlemen, this is the final! ", "Halbfinale": "This is the semi-final! ",
                    "Viertelfinale": "This is the quarter-final! "}[runde] + text
        if intro and start:
            self._spiele(teile, text)
        else:
            g = self._caller("saetze/game_on") or self._alt("en/saetze/game_on")
            self._spiele([p for p in (intro, g) if p] if g else [], text)

    def leg_start(self, name):
        """Zu Beginn jedes Legs: "<Name>, to throw first. Game on!" """
        n = self._caller(f"namen/{name_datei(name)}")
        t = self._caller("saetze/to_throw_first_game_on") or self._caller("saetze/to_throw_first")
        self._spiele([n, t] if n and t else [], f"{name} to throw first. Game on!")

    def aufnahme(self, punkte, bust):
        if bust or punkte == 0:
            p = self._caller("saetze/no_score") or self._alt("en/saetze/no_score")
            self._spiele([p] if p else [], "No score!")
            return
        p = self._caller(f"scores/{punkte}") or self._alt(f"en/zahlen/{punkte}")
        if punkte == 180:
            self._spiele([p] if p else [], "One hundred and eighty!")     # ohne Jubel, nur der Caller
        else:
            self._spiele([p] if p else [], zahl_englisch(punkte))

    def game_shot(self, typ):
        p = self._caller(f"saetze/game_shot_{typ}") or self._alt(f"en/saetze/game_shot_{typ}")
        eff = {"leg": "effekte/checkout", "set": "effekte/set", "match": "effekte/match"}[typ]
        self._spiele([p] if p else [], f"Game shot, and the {typ}!", effekt=eff, effekt_start=1.4, effekt_lautst=0.5)

    def require(self, name, rest):
        n = self._caller(f"namen/{name_datei(name)}")
        r = self._caller(f"require/{rest}")
        if r:
            self._spiele([p for p in (n, r) if p], f"{name}, you require {zahl_englisch(rest)}")
            return
        alt = [self._alt(f"en/saetze/you_require"), self._alt(f"en/zahlen/{rest}")]
        self._spiele(alt if all(alt) else [], f"{name}, you require {zahl_englisch(rest)}")

    # ---------------------------------------------- Namen automatisch
    def namen_sicherstellen(self, namen, danach=None):
        """Erzeugt fehlende Namensansagen im Hintergrund (braucht gespeicherten Key + Stimme),
        danach wird 'danach' aufgerufen (z. B. die Vorstellung zum Spielstart).
        namen: Liste von Namen oder (Name, Spitzname)-Paaren."""
        def arbeit():
            try:
                import ansagen_erzeugen as gen
                for eintrag in namen:
                    eintrag = eintrag if isinstance(eintrag, tuple) else (eintrag, "")
                    n, spitz = eintrag[0], eintrag[1]
                    gen.name_erzeugen(n, spitzname=spitz, intro=eintrag[2] if len(eintrag) > 2 else None)
            except Exception as e:
                if "quota of" in str(e) and "API key" in str(e):
                    print("Name konnte nicht erzeugt werden: Das Credit-Limit des ElevenLabs-API-Keys ist erreicht. "
                          "In ElevenLabs unter Developers -> API Keys das Limit des Keys erhoehen.")
                else:
                    print("Name konnte nicht erzeugt werden:", e)
            if danach:
                danach()
        threading.Thread(target=arbeit, daemon=True).start()
