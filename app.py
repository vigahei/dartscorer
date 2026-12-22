"""
Dart-Scorer App
Start:   python3.13 app.py                  (alle Ringkameras, Kalibrierung im Browser: Einstellungen > Kameras)
         python3.13 app.py --kameras 1,2,3  (nur diese Kameras benutzen)
         python3.13 app.py --ohne-kamera    (nur Handeingabe, z. B. zum Testen)
         python3.13 app.py --stumm          (ohne Ansagen)

Danach im Browser oeffnen:
  Fernseher/Laptop:  http://localhost:8080
  Handy (gleiches WLAN): die Adresse, die beim Start angezeigt wird (…/remote)

"""
import copy
import shutil
import json
import os
import pickle
import random
import socket
import subprocess
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from ansage import Ansage
import bot
import audio
import musik
import wm
import pairs
import liga
import beat_ricky
import licht
import modi
import treffer
import schatten
import checkout_persoenlich
import sicherung
import karriere
import spielstaende
import online
import spielerprofile as profile_db
from spiel import Match, dart, checkout, bild_id

HIER = os.path.dirname(os.path.abspath(__file__))
WEB = os.path.join(HIER, "web")
PORT = 8080
# Aendert sich bei jedem Neustart der App: offene Seiten (TV, Handy) laden sich dann neu und holen so die
# aktuelle Oberflaeche (sonst laeuft in einem alten Tab nach einem Update weiter der alte Code)
SERVER_ID = str(int(time.time()))


# ------------------------------------------------------------------ App-Zustand
EINSTELLUNGEN = os.path.join(HIER, "einstellungen.json")
REKORDE = os.path.join(HIER, "rekorde.json")


SPIEL_OPS = ("dart", "ersetzen", "alternative", "loeschen", "weiter", "fehlt_null", "verlauf_korrigieren")


def _x01(m):
    return getattr(m, "modus", "x01") == "x01"


def json_laden(pfad, standard):
    try:
        return json.load(open(pfad, encoding="utf-8"))
    except Exception:
        return standard


def json_speichern(pfad, daten):
    with open(pfad, "w", encoding="utf-8") as f:
        json.dump(daten, f, ensure_ascii=False, indent=1)


STANDARD_REFRAIN = 45        # Sekunde, an der der Refrain meist laeuft (pro Song in den Einstellungen anpassbar)



# besondere Walk-on-Bildschirme
WALKON_THEMEN = {"Phil Taylor": "blitz",
                 # eigene Designs fuer die Top 10 der Welt (web/walkon_top10*.js)
                 "Luke Littler": "t10_littler", "Gian van Veen": "t10_vanveen", "Gerwyn Price": "t10_price",
                 "Luke Humphries": "t10_humphries", "Jonny Clayton": "t10_clayton", "Michael van Gerwen": "t10_mvg",
                 "Ross Smith": "t10_smith", "James Wade": "t10_wade", "Nathan Aspinall": "t10_aspinall",
                 "Stephen Bunting": "t10_bunting"}

class App:
    def __init__(self, ansage):
        self.lock = threading.RLock()
        self.ansage = ansage
        self.match = None
        self.bildschirm = "menue"
        self.config = None
        self.banner = None          # z. B. {"typ": "fehlt", "text": ...}
        self.alternative = None     # Vorschlag bei knappen Wuerfen
        self.kamera = "Kamera wird gestartet …"
        self.kamera_laeuft = False
        self._aufnahme_nr = 0
        self.version = 0
        self.kalibrieren_angefordert = False
        self.kam_aus_spiel = False       # Kameras wurden aus der Pause heraus geoeffnet
        self.system = None          # MehrkameraSystem, wenn Kameras laufen
        self.remote_url = ""
        self.bot_pause_bis = 0.0     # Bot wartet z. B. waehrend Vorstellung/Game Shot
        self.walkon = None           # gerade laufender Walk-on (fuer die Anzeige)
        self.walkon_laeuft = False
        self.walkon_abbruch = False
        self.walkon_test = None      # Probe aus den Einstellungen: {name, phase: laden|intro|refrain}
        self.bot_naechster = 0.0
        self.tv_stat = None          # Statistik-Tafel zwischen den Saetzen
        self.statwert = None         # einzelner Wert neben dem Rest
        self.effekt = None           # Vollbild-Effekt (180, No Score, Game Shot, Big Fish, Matchsieg)
        self.wm = wm.laden()         # laufendes Turnier (Speicherstand) oder None
        self.ausbullen = None        # {werfer, wuerfe:[{name,x,y,mm}], ergebnis, danach}
        self.remotes = {}            # Handy-Fernbedienungen: Adresse -> letzter Kontakt
        self.pause = False
        self.endsong = False
        self._intros = {}
        self.einstellungen = json_laden(EINSTELLUNGEN, dict(thema="klassik", auto_thema=True))
        musik.quelle_setzen(self.einstellungen.get("musik_quelle"))
        musik.aufwaermen()
        self.rekorde = json_laden(REKORDE, {})
        self.wm_match = None         # {runde, index, ids} wenn gerade ein WM-Match laeuft
        self.liga = liga.laden()     # laufende Liga (Speicherstand) oder None
        self.liga_match = None       # {index, ids, titel} wenn gerade ein Liga-Match laeuft
        self.einblendung = None      # Caller-Text unten auf dem Scoreboard
        self.karriere_match = None   # {titel, rundenname, beendet} wenn gerade ein Karriere-Match laeuft
        self.slot_art = "wm"         # welche Spielstand-Liste gerade offen ist
        self.karriere = karriere.laden()
        self.mc_vorspann = {}        # Name -> Karriere-Erfolge fuer die MC-Ansage beim Walk-on
        self.online = None           # online.Duell, wenn ein Online-Duell laeuft
        self.replay = None           # Siegdart des letzten Legs (Kamerabilder fuers TV, "Checkout falsch?" am Handy)
        self.meldung = None          # kurze Rueckmeldung nach einer Korrektur (TV und Handy)
        self._online_replay_wartet = {}  # (leg, set) -> Bilder vom Gegner, die vor seinem Checkout-Zug ankamen
        self.pairs = pairs.laden()   # laufende Pairs-WM oder None
        self.pairs_match = None      # {runde, index, teil, rundenname, art} waehrend eines Pairs-WM-Matches
        # Weihnachtsmodus "Beat Rapid Ricky"
        self.ricky = beat_ricky.laden()
        self.ricky_lauf = None       # laufender Versuch: {name, level, im_set, walkon, ergebnis}
        self.ricky_match = None      # waehrend eines Ricky-Legs: {name, level, avg, im_set, beendet}
        self.ricky_song_fehlt = False
        self._ricky_profile = []
        self.ricky_online = beat_ricky.Bestenliste(self.ricky, self._geaendert)
        self.licht = licht.Licht(self)          # LED-Wand ueber WLED
        self.ricky_online.starten()

    def _geaendert(self):
        self.version += 1

    # ---------------------------------------------- Zustand fuer den Browser
    def zustand(self):
        with self.lock:
            z = dict(version=self.version, bildschirm=self.bildschirm, config=self.config, banner=self.banner,
                     walkon=self.walkon, walkon_test=self.walkon_test, kam_aus_spiel=self.kam_aus_spiel, musik_quelle=musik.quelle(), effekt=self.effekt, einblendung=self.einblendung, tv_stat=self.tv_stat, statwert=self.statwert,
                     wm=wm.uebersicht(self.wm) if self.wm else None, wm_match=self.wm_match,
                     liga=liga.uebersicht(self.liga) if self.liga else None, liga_match=self.liga_match,
                     karriere=karriere.uebersicht(self.karriere) if self.karriere else None,
                     karriere_match=self.karriere_match,
                     pairs=pairs.uebersicht(self.pairs) if self.pairs else None, pairs_match=self.pairs_match,
                     replay=self.replay, meldung=self.meldung, server_id=SERVER_ID,
                     ende_korrigierbar=bool(self.bildschirm == "ende" and self.match and getattr(self, "_vor_ende", None)),
                     online=self.online.zustand() if self.online else None,
                     ausbullen=self._ausbullen_zustand(), pause=self.pause, gespeichert=self._spielstand_info(),
                     einstellungen=self.einstellungen, rekorde=self.rekorde, licht=self.licht.uebersicht(),
                     ki=(self.system.ki_uebersicht() if getattr(self, "system", None) is not None and hasattr(self.system, "ki_uebersicht") else None),
                     kameras=self._kamera_info(),
                     handys=sum(1 for t in self.remotes.values() if time.time() - t < 6),
                     ansagen=self.ansage.an, status=dict(
                         caller=os.path.isdir(os.path.join(HIER, "sounds", "caller", "scores")),
                         mc=os.path.isdir(os.path.join(HIER, "sounds", "mc", "saetze"))),
                     alternative=self.alternative, kamera=self.kamera, remote_url=self.remote_url,
                     design=self._design(), slots=self._slots_info(),
                     ricky=beat_ricky.uebersicht(self.ricky, self.ricky_lauf, self._ricky_profile, self.ricky_song_fehlt,
                                                 self.ricky_online.status, self.ricky_online.online),
                     ricky_match=self.ricky_match)
            if self.match:
                z["spiel"] = self.match.zustand()
                cp = self._checkout_persoenlich()
                if cp and cp.get("komplett") and z["spiel"].get("checkout"):
                    # Checkout-Weg, der zur echten Streuung des Spielers passt, statt des Standardwegs
                    z["spiel"]["checkout"] = cp["weg"]
                    z["spiel"]["checkout_grund"] = None
                if self.bildschirm == "ende":
                    z["statistik"] = self.match.statistik()
            return z

    def _checkout_persoenlich(self):
        """Checkout-Weg und Chance nach der echten Streuung des Spielers am Zug (siehe checkout_persoenlich.py)."""
        m = self.match
        try:
            if not _x01(m) or m.sieger is not None or getattr(m, "team", None) or m.bot_am_zug():
                return None
            sp = m.spieler[m.dran]
            e = m.ergebnis
            uebrig = 3 - len(m.aufnahme)
            if not e["drin"] or e["bust"] or e["gewonnen"] or uebrig < 1:
                return None
            return checkout_persoenlich.empfehlung(sp["name"], m.aktueller_rest(), uebrig, sp["out"])
        except Exception:
            return None

    def _design(self):
        """Welches Turnier-Design gerade gilt (Scoreboard, Statistik, Turnierbaum)."""
        if self.einstellungen.get("turnier_designs") is False:
            return None
        b = self.bildschirm
        if self.ricky_match or b.startswith("ricky"):
            return "xmas"
        if self.wm_match or b == "wm":
            return "wm"
        if self.pairs_match or b == "pairs":
            return "pw"
        if self.karriere_match:
            return karriere.design(self.karriere_match.get("art"), self.karriere_match.get("tid"))
        if b == "karriere" and self.karriere:
            t = self.karriere.get("turnier")
            if t:
                return karriere.design(t.get("art"), t.get("id"))
        return None

    def _slots_info(self):
        if self.bildschirm != "spielstaende":
            return None
        art = self.slot_art if self.slot_art in ("wm", "karriere") else "wm"
        return dict(art=art, liste=spielstaende.liste(art))

    def _slots_oeffnen(self, art):
        """WM- bzw. Karriere-Kachel: bei mehreren Spielstaenden die Liste, sonst direkt hinein."""
        n = spielstaende.anzahl(art)
        offen = self.wm if art == "wm" else self.karriere
        if n == 0:
            self.bildschirm = "wm_setup" if art == "wm" else "karriere_setup"
        elif n == 1:
            if not offen:
                spielstaende.aktivieren(art, spielstaende.liste(art)[0]["id"])
                self._slot_laden(art)
            self.bildschirm = art
        else:
            self.slot_art = art
            self.bildschirm = "spielstaende"

    def _slot_laden(self, art):
        if art == "wm":
            self.wm, self.wm_match = wm.laden(), None
            if self.wm:
                wm.naechstes(self.wm)
        else:
            self.karriere, self.karriere_match = karriere.laden(), None

    # ---------------------------------------------- Spielablauf
    def neues_spiel(self, cfg):
        if not self.karriere_match:
            self.mc_vorspann = {}
        self._vor_ende = None
        spieler = [p for p in cfg.get("spieler", []) if isinstance(p, dict)] or [{}]
        profis = {p["name"]: p for p in wm.profis(True)}
        for p in spieler:
            if p.get("profi") and p.get("name") in profis:
                pr = profis[p["name"]]
                p["bot_avg"] = float(p.get("bot_avg") or pr["avg"])
                p["profil"] = wm.profil(pr)
                p["form"] = bot.form_wuerfeln(p["profil"])
                p.setdefault("spitzname", pr.get("spitzname", ""))
                p.setdefault("land", pr.get("land", ""))
                p.pop("bot", None)
                if cfg.get("walkons_an", True):        # immer frisch (Revanche hatte sonst alte Einstellungen)
                    p["walkon"] = self._wm_walkon(dict(name=pr["name"], mensch=False, song=pr.get("song"),
                                                       artist=pr.get("artist", "")))
        for p in spieler:
            if p.get("schatten_von"):
                # Schattenduell: dieser Platz spielt die Aufnahmen eines frueheren Matches nach
                e = schatten.waehlen(p["schatten_von"], p.get("schatten_art") or "bestes", int(cfg.get("start") or 501))
                name = p["schatten_von"]
                p.clear()
                if e:
                    p.update(schatten.spieler_fuer_match(e))
                else:                       # (noch) keine Aufzeichnung: normaler Computer in etwa gleicher Staerke
                    p.update(name=f"{name} (Schatten)", bot_avg=45.0)
        for p in spieler:
            if not p.get("bot") and not p.get("bot_avg") and p.get("name"):
                try:
                    p["lieblingsdoppel"] = profile_db.lieblingsdoppel(p["name"])     # fuer die Checkout-Hilfe
                except Exception:
                    p["lieblingsdoppel"] = None
        modus = cfg.get("modus") or "x01"
        teams = None
        if cfg.get("team") and modus == "x01" and len(spieler) == 4:
            # Doppel: Team 1 = Spieler 1+2, Team 2 = Spieler 3+4
            teams = [spieler[:2], spieler[2:]]
            tn = cfg.get("teamnamen") or ["", ""]
            spieler = [dict(name=(tn[k] or "").strip() or " & ".join(p.get("name") or "?" for p in t),
                            inn=t[0].get("inn", "straight"), out=t[0].get("out", "double"),
                            land=t[0].get("land") or "") for k, t in enumerate(teams)]
            cfg["beginn"] = "reihenfolge"
        if modus in modi.KLASSEN:
            self.match = modi.neu(modus, spieler, cfg)
        else:
            self.match = Match(spieler, teams=teams, start=cfg.get("start", 501), fmt=cfg.get("fmt", "best"),
                               einheit=cfg.get("einheit", "legs"), anzahl=cfg.get("anzahl", 3),
                               legs_pro_set=cfg.get("lps", 3), tiebreak=cfg.get("tiebreak"),
                               tb_sudden=cfg.get("tb_sudden", True))
        self.config = cfg
        self.bildschirm = "spiel"
        self.pause = False
        self.banner = self.alternative = None
        m = self.match
        self.bot_pause_bis = time.time() + 9.0
        erster = m.spieler[m.dran]["name"]

        def intro(starter):
            if self.match is not m:      # Spiel wurde inzwischen abgebrochen
                return
            self.bot_pause_bis = time.time() + 9.0
            runde = self.wm_match["rundenname"] if self.wm_match else (
                self.liga_match["titel"] if self.liga_match and self.liga_match["titel"] in ("Finale", "Halbfinale") else None)
            if self.pairs_match and self.pairs_match["rundenname"] in ("Finale", "Halbfinale"):
                runde = self.pairs_match["rundenname"]
            if self.karriere_match and self.karriere_match["rundenname"] in ("Finale", "Halbfinale", "Viertelfinale"):
                runde = self.karriere_match["rundenname"]
            if _x01(m) or m.anzahl > 1:
                self.ansage.match_start(_ruf(m, starter), m.fmt, m.einheit, m.anzahl, runde)
            else:
                self.ansage.leg_start(_ruf(m, starter))

        def vorstellung():
            if self.match is not m:
                return
            if cfg.get("beginn") == "ausbullen" and len(m.spieler) > 1:
                self._ausbullen_starten(m, intro)
            else:
                intro(m.dran)

        self.effekt = self.einblendung = None
        self.tv_stat = self.statwert = None
        walkons = [(p["name"], (p.get("spitzname") or "").strip(),
                    p["walkon"] if p["walkon"].get("start") else dict(p["walkon"], start=STANDARD_REFRAIN))
                   for p in cfg.get("spieler", [])
                   if isinstance(p, dict) and p.get("walkon") and cfg.get("walkons_an", True)]
        import ansagen_erzeugen as _gen
        leute = [w for t in m.team["mitglieder"] for w in t] if getattr(m, "team", None) else m.spieler
        eigene_intros = {p["name"]: p["mc_intro"] for p in cfg.get("spieler", []) if isinstance(p, dict) and p.get("mc_intro")}
        namen = [(p["name"], p["spitzname"], eigene_intros.get(p["name"]) or (
                  _gen.mc_intro(p["name"]) if (p["bot_avg"] or p["bot"]) else None)) for p in leute]
        intros = {n: i for n, _, i in namen}
        self._intros = intros
        if walkons:
            self.walkon_laeuft, self.walkon_abbruch = True, False
            self.ansage.namen_sicherstellen(namen, danach=lambda: self._walkons_abspielen(walkons, vorstellung))
        else:
            self.ansage.namen_sicherstellen(namen, danach=vorstellung)

    def _walkons_abspielen(self, walkons, danach, zeigen=True, bis=None):
        """Walk-ons wie im TV: Das Intro laeuft, waehrend der MC vorstellt, genau mit dem Namen springt die
        Musik zum Refrain (bzw. zur gewaehlten Stelle), am Ende wird ausgeblendet.
        zeigen=False: Probe aus den Einstellungen (kein Walk-on-Bildschirm). bis="intro": nach dem MC Schluss."""
        if zeigen and self.wm_match and self.wm_match.get("rundenname") == "Finale" and not self.walkon_abbruch:
            # Wie im Ally Pally: "Thirty-two players came... only two remain..."
            import ansagen_erzeugen as _gen
            if _gen.mc_satz_sicherstellen("finale"):
                with self.lock:
                    self.walkon = dict(name="Finale", spitzname="", titel="Darts-WM", artist="Die Finalisten",
                                       ansage="Thirty-two players came … only two remain. Ladies and gentlemen … "
                                              "it's time to meet our finalists!")
                    self._geaendert()
                if self.ansage.mc_satz("finale"):
                    time.sleep(0.5)
                    self.ansage.warten(15.0)
                    time.sleep(0.8)

        def phase(name, ph):
            if not zeigen:
                with self.lock:
                    self.walkon_test = dict(name=name, phase=ph) if ph else None
                    self._geaendert()

        for name, spitz, w in walkons:
            if self.walkon_abbruch:
                break
            if zeigen:
                with self.lock:
                    self.walkon = dict(name=name, spitzname=spitz, titel=w.get("titel", ""), artist=w.get("artist", ""),
                                       erfolg=" · ".join(t.replace("the ", "", 1) if t.startswith("the ") else t
                                                         for t in self.mc_vorspann.get(name, [])).upper(),
                                       ansage=((" … and ".join(self.mc_vorspann[name]) + " … ").capitalize()
                                               if self.mc_vorspann.get(name) else "") + self._ansage_text(name, spitz),
                                       thema=w.get("thema") or WALKON_THEMEN.get(name),
                                       mc_dauer=self.ansage.mc_dauer(name, spitz, self._intros.get(name)),
                                       nr=random.randint(1, 10**9))
                    self._geaendert()
            refrain = float(w.get("start") or 0)
            gesamt = float(w.get("dauer", 22))
            modus = w.get("intro_modus", "laufen")
            intro_ab = float(w.get("intro_start") or 0)
            lied = modus == "lied" and w.get("intro_id")
            # mit Intro, wenn zwischen Intro-Start und Refrain genug Musik liegt (oder Schleife/eigenes Lied)
            durch = modus == "durch"           # kein separates Intro: Song laeuft ab intro_start einfach weiter
            mit_intro = not durch and (bool(lied) or modus == "schleife" or (refrain - intro_ab) >= 8)
            if lied:
                ok = musik.abspielen(w["intro_id"], intro_ab)
                if not ok:      # Intro-Lied will nicht: dann direkt der Walk-on-Song ab dem Refrain
                    print("Intro-Lied startet nicht, nehme direkt den Walk-on-Song:", name)
                    lied, mit_intro = False, False
                    ok = musik.abspielen(w.get("id"), refrain)
            else:
                ok = musik.abspielen(w.get("id"), intro_ab if (mit_intro or durch) else refrain)
            if not ok:
                print("Walk-on konnte nicht abgespielt werden:", name, "-", w.get("titel", ""))
                continue
            if zeigen and self.walkon and self.walkon.get("name") == name:
                with self.lock:     # erst jetzt laeuft die Musik wirklich: Animation darf starten
                    self.walkon = dict(self.walkon, laeuft=time.time())
                    self._geaendert()
            phase(name, "intro")
            time.sleep(1.2)
            if not self.walkon_abbruch:
                vs = self.mc_vorspann.get(name)
                vs_datei = None
                if vs:
                    import ansagen_erzeugen as _gen
                    vs_datei = _gen.mc_titel_datei(vs, not self._intros.get(name))
                self.ansage.mc_vorstellung(name, spitz, self._intros.get(name), vs_datei)
                if zeigen and self.walkon and getattr(self.ansage, "mc_effekte", None):
                    with self.lock:
                        self.walkon = dict(self.walkon, blitze=list(self.ansage.mc_effekte))
                        self._geaendert()
                if modus == "schleife" and mit_intro:
                    # Anfang des Songs wiederholen, bis der MC (fast) fertig ist
                    schleife = max(4.0, float(w.get("schleife") or 8))
                    ende_mc = getattr(self.ansage, "mc_ende", None) or (time.time() + 35)
                    time.sleep(0.4)
                    while (self.ansage.spricht() and time.time() < ende_mc - 0.6 and not self.walkon_abbruch):
                        if musik.position() >= intro_ab + schleife:
                            musik.springen(intro_ab)
                        time.sleep(0.2)
                else:
                    # kurz vor dem Ende des Namens ausblenden, damit der Refrain genau danach einsetzt
                    # beim Wechsel auf ein anderes Lied frueher anfangen: das Laden des neuen Songs dauert
                    self.ansage.warten_bis_kurz_vor_ende(1.1 if lied else 0.6 if mit_intro else 0.0)
            if bis == "intro":
                if not self.walkon_abbruch:
                    self.ansage.warten(5.0)
                musik.ausblenden(1.0)
                continue
            if not self.walkon_abbruch and mit_intro:
                if lied:
                    musik.wechseln_weich(w.get("id"), refrain)   # Intro-Lied -> Walk-on-Song
                else:
                    musik.springen_weich(refrain)      # Intro vorbei -> Refrain
            phase(name, "refrain")
            if zeigen and self.walkon and self.walkon.get("name") == name:
                with self.lock:     # Name gesagt: Walk-on-Design schaltet auf den grossen Effekt
                    self.walkon = dict(self.walkon, refrain=time.time(), rest=max(8.0, gesamt))
                    self._geaendert()
            ende = time.time() + max(8.0, gesamt)
            while time.time() < ende and not self.walkon_abbruch:
                time.sleep(0.2)
            if self.walkon_abbruch:
                musik.stopp()
            else:
                musik.ausblenden()
        if zeigen:
            with self.lock:
                self.walkon, self.walkon_laeuft = None, False
                self._geaendert()
        else:
            phase("", None)
        danach()

    def walkon_testen(self, name, spitz, w, profi=False, bis=None):
        """Probe eines Walk-ons aus den Einstellungen: Intro, MC-Ansage, Sprung zum Refrain."""
        if self.walkon_laeuft or self.bildschirm == "spiel":
            return
        self.walkon_abbruch = True
        time.sleep(0.4)                     # eine laufende Probe beendet sich
        self.walkon_abbruch = False
        import ansagen_erzeugen as _gen
        intro = beat_ricky.MC_INTRO if profi == "ricky" else _gen.mc_intro(name) if profi else None
        self._intros = dict(getattr(self, "_intros", None) or {}, **{name: intro})
        with self.lock:
            self.walkon_test = dict(name=name, phase="laden")
            self._geaendert()
        if not w.get("start"):
            w = dict(w, start=STANDARD_REFRAIN)
        self.ansage.namen_sicherstellen([(name, spitz, intro)],
                                        danach=lambda: self._walkons_abspielen([(name, spitz, w)], lambda: None,
                                                                              zeigen=False, bis=bis))

    def _ansage_text(self, name, spitz):
        """Untertitel der MC-Vorstellung (ohne Regieanweisungen)."""
        import re as _re
        import ansagen_erzeugen as gen
        intro = self._intros.get(name)
        if isinstance(intro, dict):
            text = (f"{intro.get('intro', '')} … {intro.get('name', name)}" if intro.get("ohne_ladies") else
                    f"Ladies and gentlemen … {intro.get('intro', '')} … {intro.get('name', name)}")
        elif intro:
            text = f"Ladies and gentlemen … {intro} … {gen.mc_name(name, spitz)}"
        else:
            text = f"Ladies and gentlemen … please welcome to the stage … {gen.mc_name(name, spitz)}"
        text = _re.sub(r"o{3,}", "oo", text).replace("...", " …")
        return _re.sub(r"\s+", " ", text).strip()

    def _nach_aenderung(self, vorher_fertig):
        """Nach jedem neuen/geaenderten Dart: Ansage und ggf. Leg abschliessen."""
        m = self.match
        e = m.ergebnis
        if e["gewonnen"]:
            self._abschliessen()
            return
        if not _x01(m):
            if m.aufnahme_fertig() and not vorher_fertig and e["bust"] and not self.kamera_laeuft and not m.bot_am_zug():
                nr = self._aufnahme_nr
                threading.Thread(target=self._auto_weiter, args=(m, nr), daemon=True).start()
            return
        if m.aufnahme_fertig() and not vorher_fertig:
            self.ansage.aufnahme(e["punkte"], e["bust"])
            self._effekt_aufnahme(e["punkte"], e["bust"])
            if e["bust"] and not self.kamera_laeuft and not m.bot_am_zug():
                nr = self._aufnahme_nr
                threading.Thread(target=self._auto_weiter, args=(m, nr), daemon=True).start()

    @staticmethod
    def _finish_variante(weg, finish):
        if finish == 170:
            return "bigfish"
        if len(weg) == 3:
            segs = {w.lstrip("TD") for w in weg}
            mults = {("T" if w.startswith("T") else "D" if w.startswith("D") else "S") for w in weg}
            if len(segs) == 1 and mults == {"S", "D", "T"} and "BULL" not in weg:
                return "shanghai"
        if weg and weg[-1] == "BULL":
            return "bullseye"
        if finish >= 100:
            return "high"
        return None

    def _auto_weiter(self, m, nr, warten=2.6):
        """Nach No Score ohne Kamera automatisch zum naechsten Spieler (nach kurzer Anzeige)."""
        time.sleep(warten)
        with self.lock:
            if self.match is m and self._aufnahme_nr == nr and m.aufnahme and m.ergebnis["bust"] and not self.pause:
                if self.online:
                    if not self._mein_zug():
                        return
                    self.online.zug(dict(typ="weiter"))
                self._abschliessen()
                self._geaendert()

    def _tv_statistik(self, m, nach):
        """Grosse Statistik-Tafel wie im TV (nach jedem Satz bzw. jedem dritten Leg)."""
        ks = [m.kennzahlen(i) for i in range(2)]
        def z(lab, key, fmt=lambda v: str(v), roh=None):
            return dict(label=lab, werte=[fmt(k[key]) for k in ks], roh=[(roh or (lambda k: k[key]))(k) for k in ks])
        zahl = lambda v: ("%.2f" % v).replace(".", ",")
        zeilen = [z("3-Dart-Average", "avg", zahl), z("First 9 Average", "f9", zahl), z("180er", "n180"),
                  z("140+", "n140"), z("100+", "n100"),
                  dict(label="Checkout-Quote", werte=["%d %%" % round(k["checkout_quote"]) if k["darts_auf_doppel"] else "–" for k in ks],
                       roh=[k["checkout_quote"] for k in ks]),
                  dict(label="Höchstes Finish", werte=[str(k["hoechstes_finish"] or "–") for k in ks], roh=[k["hoechstes_finish"] for k in ks])]
        stand = " : ".join(str(x) for x in (m.sets if m.einheit == "sets" else m.legs))
        self.tv_stat = dict(id=time.time(), nach=nach, stand=stand, einheit="Sätze" if m.einheit == "sets" else "Legs",
                            namen=[sp["name"] for sp in m.spieler], laender=[sp.get("land", "") for sp in m.spieler],
                            zeilen=zeilen)

    def _statwert_pruefen(self, m, i):
        """Ab und zu einen einzelnen Wert neben dem Rest einblenden (wie im TV)."""
        if m.stats[i]["visits"] % 4 != 3:        # pro Spieler ungefaehr jede vierte Aufnahme
            return
        k = m.kennzahlen(i)
        rest = m.rest[i]
        lv = m.leg_visits[i]
        if 2 <= rest <= 170 and k["darts_auf_doppel"] >= 3:
            lab, wert = "Checkout-Quote", "%d / %d · %d %%" % (k["checkouts"], k["darts_auf_doppel"], round(k["checkout_quote"]))
        elif m.serie[1 - i] >= 2:
            lab, wert = "Legs in Folge", str(m.serie[1 - i])
        elif len(lv) >= 3 and sum(v["darts"] for v in lv):
            la = 3 * sum(v["punkte"] for v in lv) / sum(v["darts"] for v in lv)
            if la >= k["avg"] + 8:
                lab, wert = "Leg-Average", ("%.1f" % la).replace(".", ",")
            else:
                lab, wert = "Match-Average", ("%.2f" % k["avg"]).replace(".", ",")
        elif k["n180"] >= 2:
            lab, wert = "180er im Match", str(k["n180"])
        elif k["darts"] >= 9:
            lab, wert = "Match-Average", ("%.2f" % k["avg"]).replace(".", ",")
        else:
            return
        self.statwert = dict(id=time.time(), spieler=i, label=lab, wert=wert)

    def _effekt_aufnahme(self, punkte, bust):
        m = self.match
        sp = m.spieler[m.dran]
        if bust:
            self.effekt = dict(id=time.time(), typ="bust", name=sp.get("werfer") or sp["name"], darts=[d["label"] for d in m.aufnahme],
                               rest=m.rest[m.dran])
        elif punkte == 180:
            self.effekt = dict(id=time.time(), typ="180", name=sp.get("werfer") or sp["name"], spitzname=sp["spitzname"],
                               anzahl=m.stats[m.dran]["n180"] + 1)
        elif punkte == 26 and sorted((d.get("seg"), d.get("mult")) for d in m.aufnahme) == [(1, 1), (5, 1), (20, 1)]:
            self.effekt = dict(id=time.time(), typ="26", name=sp.get("werfer") or sp["name"], darts=[d["label"] for d in m.aufnahme])

    def _abschliessen(self):
        m = self.match
        e = m.ergebnis
        if not m.aufnahme and not e["gewonnen"]:
            return
        if not m.aufnahme_fertig():
            # Aufnahme wird mit Fehlwuerfen aufgefuellt -> Punktzahl ansagen
            pass
        punkte, bust, voll = e["punkte"], e["bust"], m.aufnahme_fertig()
        werfer = m.dran
        self._aufnahme_nr += 1
        typ = m.abschliessen()
        if _x01(m) and len(m.spieler) == 2 and not getattr(m, "team", None):
            if typ is None:
                self._statwert_pruefen(m, werfer)
            elif typ == "set" or (typ == "leg" and m.einheit == "legs" and m.leg_nr > 1 and (m.leg_nr - 1) % 3 == 0):
                self._tv_statistik(m, "Satz %d" % (m.set_nr - 1) if typ == "set" else "Leg %d" % (m.leg_nr - 1))
        if typ == "match":
            self._match_buchen(m)
        elif not self.wm_match and not self.liga_match and not self.karriere_match and not self.online and not self.pairs_match \
                and not self.ricky_match:
            self._spielstand_speichern()
        self.banner = None
        self.alternative = None
        if typ:
            if not self.ricky_match:
                self._replay_merken(m, typ)
            self.ansage.game_shot(typ)
            ov = m.overlay or {}
            self.effekt = dict(id=time.time(), typ=typ, name=ov.get("name"), finish=ov.get("finish"),
                               weg=ov.get("weg"), stand=ov.get("stand"), big_fish=ov.get("finish") == 170,
                               variante=self._finish_variante(ov.get("weg") or [], ov.get("finish") or 0))
            if not _x01(m):
                self.effekt.update(modus=m.modus, variante=None, big_fish=False, finish=None,
                                   text=modi.MODI[m.modus]["titel"])
            elif ov.get("neun_darts"):
                self.effekt.update(neun=ov["neun_darts"], spitzname=m.spieler[m.sieger if m.sieger is not None else 0].get("spitzname", ""))
                self._hall_of_fame(m, ov)
            if typ == "match":
                i = m.sieger
                k = m.kennzahlen(i)
                gegner = [p["name"] for j, p in enumerate(m.spieler) if j != i]
                if m.einheit == "sets":
                    weiss = all(m.sets[j] == 0 for j in range(len(m.spieler)) if j != i)
                else:
                    weiss = all(m.legs_gesamt[j] == 0 for j in range(len(m.spieler)) if j != i)
                self.effekt.update(whitewash=weiss and m.legs_gesamt[i] > 1 and _x01(m))
                self.effekt.update(spitzname=m.spieler[i]["spitzname"], gegner=gegner,
                                   statistik=dict(avg=k["avg"], quote=k["checkout_quote"], n180=k["n180"],
                                                  finish=k["hoechstes_finish"]))
                if not _x01(m):
                    self.effekt["statistik"] = dict(zeilen=m.stat_kurz(i))
                if self.wm_match and self.wm and self.wm.get("fertig") and self.wm.get("champion"):
                    ch = wm.spieler(self.wm, self.wm["champion"])
                    if ch and ch["mensch"]:
                        self.effekt.update(typ="weltmeister", turnier=wm.turnier_stats(self.wm, ch["id"]))
                if self.ricky_match:
                    self._ricky_ergebnis(m)
                else:
                    self.bildschirm = "ende"
            else:
                self.bot_pause_bis = time.time() + (8.0 if typ == "leg" else 10.0)
                naechster = _ruf(m, m.dran)
                threading.Timer(4.5 if typ == "leg" else 6.0, lambda: self.ansage.leg_start(naechster)).start()
        elif _x01(m):
            if not voll:
                self.ansage.aufnahme(punkte, bust)
            sp = m.spieler[m.dran]
            rest = m.rest[m.dran]
            if m.drin[m.dran] and checkout(rest, 3, sp["out"]):
                ruf = _ruf(m, m.dran)
                self.einblendung = dict(id=time.time() + 1.6, text=f"{ruf}, you require {rest}")
                threading.Timer(1.6, lambda: self.ansage.require(ruf, rest)).start()

    def _replay_merken(self, m, typ):
        """Siegdart merken: das TV zeigt seine Kamerabilder, das Handy bietet direkt 'Checkout falsch?' an."""
        self.replay = None
        try:
            L = getattr(m, "_letztes_leg", None)
            if not L or not L.get("historie") or not isinstance(m, Match):
                return
            e = L["historie"][-1]
            if not e.get("darts"):
                return
            sp = m.spieler[e["spieler"]]
            d = e["darts"][-1]
            self.replay = dict(id=time.time(), typ=typ, name=e.get("werfer") or sp["name"], feld=d["label"],
                               leg_nr=L["leg_nr"], set_nr=L.get("set_nr", 1), index=len(L["historie"]) - 1,
                               dart=len(e["darts"]) - 1, darts=[x["label"] for x in e["darts"]],
                               finish=e["zustand"]["rest"][e["spieler"]], bild=bild_id(d.get("bild")),
                               unsicher=d.get("unsicher"), korrigiert=bool(d.get("korrigiert")),
                               mensch=not (sp.get("bot") or sp.get("bot_avg")),
                               einsehen=not (self.online and e["spieler"] != self.online.ich))
            if self.online and e["spieler"] == self.online.ich and d.get("bild"):
                threading.Thread(target=self._replay_senden, args=(d["bild"], L["leg_nr"], L.get("set_nr", 1)),
                                 daemon=True).start()
            elif self.online:
                ok = self._online_replay_wartet.pop((L["leg_nr"], L.get("set_nr", 1)), None)
                if ok:
                    self.replay["bild"] = ok
        except Exception as ex:
            print("Replay nicht gemerkt:", ex)

    def _replay_senden(self, bilddatei, leg_nr, set_nr):
        """Online: Kamerabilder des eigenen Siegdarts an den Gegner schicken (eine Nachricht pro Kamera),
        damit sein TV das Replay auch zeigt."""
        import base64
        import cv2
        import mehrkamera as _mk
        roh = bilddatei[:-4] + "_roh"
        for _ in range(25):
            if os.path.isfile(os.path.join(roh, "info.json")):
                break
            time.sleep(0.2)
        try:
            with open(os.path.join(roh, "info.json")) as f:
                info = json.load(f)
            kams = []
            for k, e in sorted(info.get("kalibrierung", {}).items()):
                if e.get("modell") and os.path.isfile(os.path.join(roh, f"kam{k}_nachher.jpg")):
                    mo = _mk.Modell.aus_dict(e["modell"])
                    x, y = mo.board_zu_bild([info["punkt"]])[0]
                    kams.append(dict(k=int(k), x=float(x) / mo.w, y=float(y) / mo.h))
            kams.sort(key=lambda c: not (0.05 < c["x"] < 0.95 and 0.05 < c["y"] < 0.95))
            kams = kams[:3]
            rid = "%d_%s" % (int(time.time()), os.urandom(3).hex())
            for kam in kams:
                bilder = {}
                for art in ("vorher", "nachher"):
                    b = cv2.imread(os.path.join(roh, f"kam{kam['k']}_{art}.jpg"))
                    b = cv2.resize(b, (768, 432), interpolation=cv2.INTER_AREA)
                    ok, jpg = cv2.imencode(".jpg", b, [cv2.IMWRITE_JPEG_QUALITY, 74])
                    bilder[art] = base64.b64encode(jpg.tobytes()).decode()
                if not self.online:
                    return
                self.online.senden("replaybild", rid=rid, leg_nr=leg_nr, set_nr=set_nr, kam=kam, anzahl=len(kams),
                                   feld=info.get("feld"), **bilder)
        except Exception as ex:
            print("Online: Replay-Bilder nicht gesendet:", ex)

    def online_replaybild(self, d):
        """Online: Kamerabilder vom Checkout des Gegners empfangen und fuers Replay ablegen."""
        import base64
        import re as _re
        try:
            rid = str(d.get("rid", ""))
            if not _re.fullmatch(r"[0-9]+_[0-9a-f]{6}", rid):
                return
            basis = os.path.join(HIER, "protokoll_kameras", "online")
            ordner = os.path.join(basis, rid + "_roh")
            os.makedirs(ordner, exist_ok=True)
            kam = d.get("kam") or {}
            k = int(kam.get("k", 0))
            if not 0 <= k <= 9:
                return
            for art in ("vorher", "nachher"):
                with open(os.path.join(ordner, f"kam{k}_{art}.jpg"), "wb") as f:
                    f.write(base64.b64decode(d.get(art) or ""))
            with self.lock:
                pfad = os.path.join(ordner, "info.json")
                info = json.load(open(pfad)) if os.path.isfile(pfad) else dict(kams=[], feld=d.get("feld"))
                info["kams"] = [c for c in info["kams"] if c["k"] != k] + [dict(k=k, x=float(kam.get("x", .5)), y=float(kam.get("y", .5)))]
                with open(pfad, "w") as f:
                    json.dump(info, f)
                if len(info["kams"]) < int(d.get("anzahl", 1)):
                    return
                bild = "online/" + rid
                r = self.replay
                schluessel = (d.get("leg_nr"), d.get("set_nr", 1))
                if r and (r.get("leg_nr"), r.get("set_nr", 1)) == schluessel and not r.get("bild"):
                    self.replay = dict(r, bild=bild, id=time.time())     # neue id: TV startet das Replay
                    self._geaendert()
                else:
                    self._online_replay_wartet[schluessel] = bild        # Zug kommt noch
            alte = sorted(x for x in os.listdir(basis) if x.endswith("_roh"))
            for x in alte[:-12]:
                shutil.rmtree(os.path.join(basis, x), ignore_errors=True)
        except Exception as ex:
            print("Online: Replay-Bilder nicht empfangen:", ex)

    def _meldung_korrektur(self, alte, neue, ok, vorher_leg=None, war_ende=False):
        """Klare Rueckmeldung nach einer Korrektur, auf TV und Handy (und online bei beiden)."""
        m = self.match
        if not ok:
            self.meldung = dict(id=time.time(), ok=False, text="Korrektur hat nicht geklappt – Aufnahme nicht gefunden")
            return
        alt_s = " · ".join(d["label"] for d in alte or []) or "–"
        neu_s = " · ".join(d["label"] for d in neue or []) or "–"
        geaendert = [f"{a['label']} → {b['label']}" for a, b in zip(alte or [], neue or []) if a["label"] != b["label"]]
        text = "Geändert: " + (", ".join(geaendert) if geaendert and len(alte or []) == len(neue or []) else f"{alt_s} → {neu_s}")
        if vorher_leg is not None:
            if m.sieger is not None:
                text += " · Match ist trotzdem gewonnen"
            elif getattr(m, "leg_nr", None) == vorher_leg:
                text += f" · Leg {vorher_leg} läuft weiter" + (" (Match wieder offen)" if war_ende else "")
        self.meldung = dict(id=time.time(), ok=True, text=text)

    # ---------------------------------------------- Spielstand, Pause, Endsong
    SPIELSTAND = os.path.join(HIER, "spielstand.pkl")

    def _kamera_info(self):
        s = self.system
        if not s:
            return None
        aus = []
        for i in sorted(s.kameras):
            e = s.kalib["kameras"].get(str(i), {})
            aus.append(dict(index=i, status=s.status.get(i, ""), vorne=e.get("vorne"), aus=bool(e.get("aus")),
                            aktiv=i in s.erk, bild=s.kameras[i].hat_bild()))
        return aus

    def _spielstand_speichern(self):
        try:
            with open(self.SPIELSTAND, "wb") as f:
                pickle.dump(dict(match=self.match, config=self.config, zeit=time.time()), f)
        except Exception as e:
            print("Spielstand konnte nicht gespeichert werden:", e)

    def _spielstand_loeschen(self):
        if os.path.exists(self.SPIELSTAND):
            os.remove(self.SPIELSTAND)

    def _spielstand_info(self):
        if not os.path.exists(self.SPIELSTAND) or self.bildschirm == "spiel":
            return None
        try:
            with open(self.SPIELSTAND, "rb") as f:
                d = pickle.load(f)
            m = d["match"]
            return dict(namen=[s["name"] for s in m.spieler], stand=m.stand_text(), format=m.format_text(),
                        zeit=time.strftime("%d.%m. %H:%M", time.localtime(d["zeit"])))
        except Exception:
            return None

    def fortsetzen(self):
        try:
            with open(self.SPIELSTAND, "rb") as f:
                d = pickle.load(f)
        except Exception:
            return
        self.match, self.config = d["match"], d["config"]
        self.wm_match, self.banner, self.effekt, self.einblendung, self.ausbullen = None, None, None, None, None
        self.pairs_match = None
        self.pause = False
        self.bildschirm = "spiel"
        self.bot_pause_bis = time.time() + 4.0
        self.ansage.leg_start(self.match.spieler[self.match.dran]["name"])

    def _hall_of_fame(self, m, ov):
        """Neun-Darter fuer immer festhalten (Menschen und Profis)."""
        try:
            name = ov.get("team") or ov.get("name")
            sp = next((x for x in m.spieler if x["name"] == name), {})
            gegner = ", ".join(x["name"] for x in m.spieler if x["name"] != name)
            anlass = ("WM · " + self.wm_match["rundenname"]) if self.wm_match else ("Liga" if self.liga_match else (
                "Karriere" if self.karriere_match else ("Online-Duell" if self.online else ("Doppel" if getattr(m, "team", None) else ""))))
            self.rekorde.setdefault("hall_of_fame", []).append(dict(
                name=name, gegner=gegner, darts=ov.get("neun_darts"), datum=time.strftime("%d.%m.%Y"),
                leg=m.leg_nr - (0 if m.sieger is not None else 1), anlass=anlass,
                cpu=bool(sp.get("bot") or sp.get("bot_avg"))))
            json_speichern(REKORDE, self.rekorde)
        except Exception as e:
            print("Hall of Fame nicht gespeichert:", e)

    def _rekorde_aktualisieren(self, m):
        """Rekorde fuer den Bildschirmschoner (nur Menschen)."""
        try:
            r = self.rekorde
            datum = time.strftime("%d.%m.%Y")
            namen = [s["name"] for s in m.spieler]
            if getattr(m, "team", None):        # Doppel: jedes Mitglied mit seinen eigenen Zahlen
                eintraege = [(t, w, m._kennzahlen(m.team["stats"][t][k])) for t, mg in enumerate(m.team["mitglieder"])
                             for k, w in enumerate(mg)]
            else:
                eintraege = [(i, s, m.kennzahlen(i)) for i, s in enumerate(m.spieler)]
            for i, s, k in eintraege:
                if s.get("bot") or s.get("bot_avg") or s.get("schatten"):
                    continue
                gegner = ", ".join(n for j, n in enumerate(namen) if j != i)
                if k["hoechstes_finish"] and k["hoechstes_finish"] > r.get("finish", {}).get("wert", 0):
                    r["finish"] = dict(wert=k["hoechstes_finish"], name=s["name"], gegner=gegner, datum=datum)
                if k["n180"] and k["n180"] > r.get("n180", {}).get("wert", 0):
                    r["n180"] = dict(wert=k["n180"], name=s["name"], gegner=gegner, datum=datum)
                if k["darts"] >= 30 and k["avg"] > r.get("avg", {}).get("wert", 0):
                    r["avg"] = dict(wert=round(k["avg"], 2), name=s["name"], gegner=gegner, datum=datum)
            r["letztes"] = dict(namen=namen, stand=m.stand_text(), sieger=namen[m.sieger] if m.sieger is not None else "",
                                avgs=[round(m.kennzahlen(i)["avg"], 1) for i in range(len(namen))], datum=datum)
            json_speichern(REKORDE, r)
        except Exception as e:
            print("Rekorde konnten nicht gespeichert werden:", e)

    def _endsong_starten(self):
        time.sleep(3.0)
        if self.bildschirm == "ende" and musik.endsong():
            self.endsong = True

    def _endsong_stoppen(self):
        if self.endsong:
            self.endsong = False
            threading.Thread(target=musik.ausblenden, args=(1.5,), daemon=True).start()

    # ---------------------------------------------- Ausbullen
    def _ausbullen_starten(self, m, danach):
        with self.lock:
            self.ausbullen = dict(werfer=0, wuerfe=[None] * len(m.spieler), ergebnis=None, danach=danach,
                                  naechster=time.time() + 1.5, match=m)
            self._geaendert()

    def _ausbullen_zustand(self):
        ab = self.ausbullen
        if not ab or not self.match:
            return None
        return dict(werfer=ab["werfer"], ergebnis=ab["ergebnis"],
                    spieler=[dict(name=p["name"], land=p["land"], bot=bool(p["bot"] or p["bot_avg"]), wurf=ab["wuerfe"][k])
                             for k, p in enumerate(self.match.spieler)])

    def ausbullen_wurf(self, x, y):
        """Ein Dart beim Ausbullen (x, y in mm vom Bull-Mittelpunkt)."""
        import math
        with self.lock:
            ab = self.ausbullen
            if not ab or ab["ergebnis"] is not None:
                return
            k = ab["werfer"]
            ab["wuerfe"][k] = dict(x=round(x, 1), y=round(y, 1), mm=round(math.hypot(x, y), 1))
            if k + 1 < len(ab["wuerfe"]):
                ab["werfer"] = k + 1
                ab["naechster"] = time.time() + 1.8
            else:
                abst = [w["mm"] for w in ab["wuerfe"]]
                bester = min(abst)
                if abst.count(bester) > 1:     # Gleichstand: alle nochmal
                    ab["wuerfe"] = [None] * len(abst)
                    ab["werfer"] = 0
                    ab["naechster"] = time.time() + 2.0
                    self.banner = dict(typ="info", text="Gleichstand beim Ausbullen – nochmal!")
                else:
                    sieger = abst.index(bester)
                    ab["ergebnis"] = sieger
                    m = ab["match"]
                    m.leg_starter = m.set_starter = sieger
                    m._neues_leg(sieger)
                    danach = ab["danach"]

                    def weiter():
                        time.sleep(3.5)
                        with self.lock:
                            if self.ausbullen is ab:
                                self.ausbullen = None
                                self._geaendert()
                        danach(sieger)
                    threading.Thread(target=weiter, daemon=True).start()
            self._geaendert()

    # ---------------------------------------------- Darts-WM
    def _match_buchen(self, m):
        """Ergebnis eines beendeten Matches eintragen: Profile, Rekorde, WM, Pairs, Karriere, Liga.
        Vorher wird alles gemerkt, damit sich die Siegeraufnahme auf dem Endbildschirm noch korrigieren laesst."""
        self._vor_ende = self._daten_merken()
        self._spielstand_loeschen()
        if not _x01(m):
            try:
                profile_db.modus_eintragen(m, getattr(self, "online", None) is not None)
            except Exception as e:
                print("Profil konnte nicht aktualisiert werden:", e)
        else:                                         # Einzel und Doppel (pro Mitglied)
            self._rekorde_aktualisieren(m)
            try:
                modus = "WM" if self.wm_match else "Pairs-WM" if self.pairs_match else ("Liga" if self.liga_match else (
                    "Karriere" if self.karriere_match else ("Online" if self.online else "Spiel")))
                finale = bool(self.wm_match and self.wm_match.get("rundenname") == "Finale")
                profile_db.match_eintragen(m, modus, {p["name"] for p in wm.profis(True)}, wm_finale=finale)
                schatten.eintragen(m, modus)
                threading.Thread(target=sicherung.automatisch, args=("match",), daemon=True).start()
                if finale and m.spieler[m.sieger]["bot"] is None and not m.spieler[m.sieger]["bot_avg"]:
                    profile_db.titel_eintragen(m.spieler[m.sieger]["name"], "weltmeister")
            except Exception as e:
                print("Profil konnte nicht aktualisiert werden:", e)
        if not self.ricky_match:
            threading.Thread(target=self._endsong_starten, daemon=True).start()
        if self.wm_match and self.wm and not self.wm_match.get("beendet"):
            self._wm_ergebnis()
        if self.pairs_match and self.pairs and not self.pairs_match.get("beendet"):
            self._pairs_ergebnis()
        if self.karriere_match and self.karriere and not self.karriere_match.get("beendet"):
            karriere.eintragen(self.karriere, m.sieger == 0, [m.legs_gesamt[0], m.legs_gesamt[1]])
            self.karriere_match["beendet"] = True
        if self.liga_match and self.liga and not self.liga_match.get("beendet"):
            stand, stats = wm.ergebnis_aus_match(m)
            liga.eintragen(self.liga, self.liga_match["index"], self.liga_match["ids"][m.sieger], stand, stats)
            self.liga_match["beendet"] = True

    _MERK_OBJEKTE = ("wm", "pairs", "karriere", "liga", "rekorde", "wm_match", "pairs_match", "karriere_match", "liga_match",
                     "ricky", "ricky_lauf", "ricky_match", "effekt")

    def _daten_merken(self):
        dateien = {}
        for n in sicherung.DATEIEN:
            p = os.path.join(HIER, n)
            try:
                dateien[n] = open(p, "rb").read() if os.path.exists(p) else None
            except Exception:
                pass
        return dict(dateien=dateien, objekte={k: copy.deepcopy(getattr(self, k, None)) for k in self._MERK_OBJEKTE})

    def _daten_zurueck(self, d):
        for n, inhalt in d["dateien"].items():
            p = os.path.join(HIER, n)
            try:
                if inhalt is None:
                    if os.path.exists(p):
                        os.remove(p)
                else:
                    with open(p, "wb") as f:
                        f.write(inhalt)
            except Exception as e:
                print("Konnte nicht zurücksetzen:", n, e)
        for k, v in d["objekte"].items():
            setattr(self, k, v)

    def _wm_ergebnis(self):
        m, info = self.match, self.wm_match
        stand, stats = wm.ergebnis_aus_match(m)
        ids = info["ids"]
        wm.eintragen(self.wm, info["runde"], info["index"], ids[m.sieger], stand, stats)
        final = info["runde"] == len(wm.rundennamen(self.wm)) - 1
        self.wm_match["beendet"] = True
        if final:
            wm.naechstes(self.wm)   # setzt Weltmeister

    def _pairs_ergebnis(self):
        m, info = self.match, self.pairs_match
        pairs.eintragen(self.pairs, info["runde"], info["index"], info["teil"], m.sieger, m.legs_gesamt)
        info["beendet"] = True
        if info["rundenname"] == "Finale" and self.pairs["runden"][info["runde"]][info["index"]]["sieger"]:
            pairs.naechstes(self.pairs)      # setzt den Weltmeister

    def pairs_match_starten(self):
        t = self.pairs
        nx = pairs.naechstes(t)
        if not nx:
            self.bildschirm = "pairs"
            return
        r, i, teil = nx
        s = t["runden"][r][i]
        sp, teams = pairs.match_spieler(t, s, teil)

        def eintrag(p, land):
            e = dict(name=p["name"], spitzname=p.get("spitzname", ""), inn="straight", out="double", land=land)
            if not p.get("mensch"):
                e.update(bot_avg=p["avg"], profil=p.get("profil"), form=bot.form_wuerfeln(p.get("profil")))
            return e
        A, B = pairs.team(t, s["a"]), pairs.team(t, s["b"])
        cfg = dict(start=501, fmt="first", einheit="legs", anzahl=pairs.ziel(t, r), lps=3, walkons_an=False)
        if teams:
            cfg.update(team=True, teamnamen=[A["name"], B["name"]], beginn="reihenfolge",
                       spieler=[eintrag(p, T["land"]) for T, tm in ((A, teams[0]), (B, teams[1])) for p in tm])
        else:
            cfg.update(beginn="ausbullen", spieler=[eintrag(sp[0], A["land"]), eintrag(sp[1], B["land"])])
        self.wm_match = self.liga_match = self.karriere_match = None
        self.pairs_match = dict(runde=r, index=i, teil=teil, rundenname=pairs.RUNDEN[r], art=pairs.teil_text(s, teil),
                                beendet=False)
        self.neues_spiel(cfg)
        self.config = None

    def _wm_walkon(self, sp):
        """Walk-on fuer einen WM-/Liga-Spieler: Menschen ihren eigenen, Profis ihren Song aus der Playlist."""
        if sp.get("mensch"):
            w = sp.get("walkon")
            if w and not w.get("start"):
                w = dict(w, start=STANDARD_REFRAIN)
            return w
        songs, _ = musik.liste()
        so = musik.song_finden(songs, sp.get("song"), sp.get("artist", ""))
        if not so:
            if sp.get("song"):
                print(f"Walk-on fuer {sp['name']} nicht in der Playlist gefunden: {sp['song']} – {sp.get('artist', '')}")
            return None
        info = next((p for p in wm.profis(True) if p["name"] == sp["name"]), {})
        w = dict(id=so["id"], titel=so["titel"], artist=so["artist"],
                 start=info.get("refrain", STANDARD_REFRAIN), dauer=info.get("walkon_dauer", 24),
                 intro_modus=info.get("intro_modus", "laufen"), schleife=info.get("schleife", 8),
                 intro_start=info.get("intro_start", 0))
        if w["intro_modus"] == "lied":
            it = musik.song_finden(songs, info.get("intro_song"), info.get("intro_artist", ""))
            if it:
                w.update(intro_id=it["id"], intro_titel=it["titel"])
            else:
                print(f"Intro-Lied fuer {sp['name']} nicht in der Playlist: {info.get('intro_song')} – {info.get('intro_artist', '')}")
                w["intro_modus"] = "laufen"
        return w

    def wm_match_starten(self):
        t = self.wm
        nx = wm.naechstes(t)
        if not nx:
            self.bildschirm = "wm"
            return
        r, i = nx
        s = t["runden"][r][i]
        a, b = wm.spieler(t, s["a"]), wm.spieler(t, s["b"])
        f = wm.FORMATE[t["format"]]
        spieler = []
        for sp in (a, b):
            eintrag = dict(name=sp["name"], spitzname=sp.get("spitzname", ""), inn="straight", out="double",
                           walkon=self._wm_walkon(sp), land=sp.get("land", "GER" if sp["mensch"] else ""))
            if not sp["mensch"]:
                eintrag["bot_avg"] = sp["avg"]
                eintrag["profil"] = sp.get("profil")
                eintrag["form"] = bot.form_wuerfeln(sp.get("profil"))
            spieler.append(eintrag)
        finale = r == len(wm.rundennamen(t)) - 1
        cfg = dict(start=501, fmt="first", einheit=f["einheit"], anzahl=wm.ziel(t, r), lps=f.get("lps", 3),
                   walkons_an=True, spieler=spieler, beginn="ausbullen",
                   tiebreak="letzter" if finale else None)       # WM-Finale: Tiebreak im letzten Satz wie im Original
        self.wm_match = dict(runde=r, index=i, ids=[s["a"], s["b"]], rundenname=wm.rundenname(t, r), beendet=False)
        self.neues_spiel(cfg)
        self.config = None    # Revanche/Neues Spiel gelten nicht fuer WM-Matches

    # ---------------------------------------------- Online-Duell
    def _online_ich(self, ich):
        name = (ich.get("name") or "").strip() or "Spieler"
        info = dict(name=name, spitzname=(ich.get("spitzname") or "").strip(), land=ich.get("land") or "")
        try:
            pr = profile_db.detail(name) or {}
            w = pr.get("walkon")
            if w:
                info["walkon"] = {k: v for k, v in w.items() if k not in ("id", "intro_id")}
            info["spitzname"] = info["spitzname"] or pr.get("spitzname", "")
            info["land"] = info["land"] or pr.get("land", "")
        except Exception:
            pass
        return info

    def _online_beenden(self):
        o, self.online = self.online, None
        if o:
            threading.Thread(target=o.beenden, daemon=True).start()
        self.walkon_abbruch = True

    def _online_host_start(self):
        o = self.online
        e = o.einstellungen
        cfg = dict(modus=e.get("modus", "x01"), start=e.get("start", 501), fmt="best", einheit="legs",
                   anzahl=e.get("anzahl", 5), lps=3, walkons_an=True, beginn=e.get("beginn", "ausbullen"),
                   seed=random.randrange(10 ** 9), optionen={},
                   spieler=[dict(o.ich_info, inn="straight", out="double"), dict(o.gegner, inn="straight", out="double")])
        o.cfg, o.log, o.eingang, o.status = cfg, [], [], "spiel"
        o.senden("start", cfg=cfg)
        self.online_spiel_starten(cfg)

    def _online_cfg_lokal(self, cfg):
        """Walk-on-Songs auf die eigene Playlist abbilden (Song-IDs sind je Rechner verschieden)."""
        cfg = json.loads(json.dumps(cfg))
        songs = None
        for p in cfg["spieler"]:
            w = p.get("walkon")
            if not w:
                continue
            if songs is None:
                songs, _ = musik.liste()
            so = musik.song_finden(songs or [], w.get("titel"), w.get("artist", ""))
            if not so:
                p.pop("walkon", None)
                continue
            w["id"] = so["id"]
            if w.get("intro_modus") == "lied" and w.get("intro_titel"):
                it = musik.song_finden(songs or [], w.get("intro_titel"), w.get("intro_artist", ""))
                if it:
                    w["intro_id"] = it["id"]
                else:
                    w["intro_modus"] = "laufen"
        return cfg

    def online_spiel_starten(self, cfg):
        with self.lock:
            self.wm_match = self.liga_match = self.karriere_match = self.pairs_match = None
            self.walkon_abbruch = True
            self.neues_spiel(self._online_cfg_lokal(cfg))

    def online_anwenden(self, op):
        """Zug des Gegners anwenden. False = jetzt noch nicht moeglich (z. B. Ausbullen laeuft noch)."""
        with self.lock:
            if not self.match:
                return False
            if op.get("typ") == "bull":
                ab = self.ausbullen
                if not ab or ab["ergebnis"] is not None:
                    return False
                threading.Thread(target=self.ausbullen_wurf, args=(op["x"], op["y"]), daemon=True).start()
                return True
            if self.ausbullen or (self.bildschirm != "spiel" and not
                                  (op.get("typ") == "vorleg_korrigieren" and self.bildschirm == "ende")):
                return False
            self.aktion(dict(op, _online=True))
            return True

    def online_neuaufbau(self, cfg, log):
        """Nach einem Verbindungsabbruch: Spielstand aus dem kompletten Verlauf nachrechnen."""
        with self.lock:
            an, self.ansage.an = self.ansage.an, False
            try:
                c = self._online_cfg_lokal(cfg)
                spieler = [dict(p) for p in c["spieler"]]
                if c.get("modus", "x01") in modi.KLASSEN:
                    m = modi.neu(c["modus"], spieler, c)
                else:
                    m = Match(spieler, start=c.get("start", 501), fmt=c.get("fmt", "best"), einheit="legs",
                              anzahl=c.get("anzahl", 5))
                self.match, self.config = m, c
                self.walkon_abbruch, self.walkon, self.walkon_laeuft = True, None, False
                self.ausbullen, self.pause = None, False
                self.bildschirm = "spiel"
                bulls = [o for o in log if o.get("typ") == "bull"]
                if bulls:
                    s0 = online.bull_sieger(bulls, len(m.spieler))
                    m.leg_starter = m.set_starter = s0
                    m._neues_leg(s0)
                for o in log:
                    if o.get("typ") != "bull" and (self.bildschirm == "spiel" or
                                                   (o.get("typ") == "vorleg_korrigieren" and self.bildschirm == "ende")):
                        self.aktion(dict(o, _online=True))
                self.effekt = self.einblendung = None
                self.tv_stat = self.statwert = None
            finally:
                self.ansage.an = an
            self._geaendert()

    def _karriere_match_starten(self):
        k = self.karriere
        nm = karriere.naechstes_match(k)
        if not nm:
            return
        ich = dict(name=k["name"], spitzname=k["spitzname"], land=k["land"], inn="straight", out="double")
        try:
            pr = profile_db.detail(k["name"]) or {}
            if k.get("walkon") or pr.get("walkon"):
                ich["walkon"] = k.get("walkon") or pr["walkon"]
        except Exception:
            pass
        inf = karriere.info(k, nm["gegner"])
        gegner = dict(name=nm["gegner"], spitzname=inf.get("spitzname", ""), land=inf.get("land", ""),
                      inn="straight", out="double", bot_avg=nm["staerke"])
        if inf.get("profi"):
            gegner["profi"] = True
        if nm.get("double_in"):
            ich["inn"] = gegner["inn"] = "double"
        cfg = dict(modus="x01", start=501, fmt="first", einheit="legs", anzahl=nm["ziel"], lps=3, walkons_an=True,
                   beginn="ausbullen", spieler=[ich, gegner])
        # Karriere-Erfolge fuer den MC ("the world number one ...")
        pl_abend = nm.get("art") in ("pl", "plo")
        self.mc_vorspann = {n: t for n in (k["name"], nm["gegner"]) if (t := karriere.mc_titel(k, n, pl_abend))}
        if self.mc_vorspann:
            import ansagen_erzeugen as _gen
            intros = {n: _gen.mc_intro(n) for n in self.mc_vorspann}
            threading.Thread(target=lambda: [_gen.mc_titel_sicherstellen(t, not intros.get(n))
                                             for n, t in self.mc_vorspann.items()], daemon=True).start()
        self.wm_match = self.liga_match = self.pairs_match = None
        self.karriere_match = dict(titel=f"{nm['turnier']} · {nm['rundenname']}", rundenname=nm["rundenname"],
                                   turnier=nm["turnier"], beendet=False, art=nm.get("art"),
                                   tid=(self.karriere.get("turnier") or {}).get("id"))
        self.neues_spiel(cfg)

    def liga_match_starten(self):
        L = self.liga
        i = liga.naechstes(L)
        if i is None:
            self.bildschirm = "liga"
            return
        s = liga._spiele(L)[i]
        u = liga.uebersicht(L)
        f = liga.FORMATE[L["format"]]
        spieler = []
        for sid in (s["a"], s["b"]):
            sp = liga.spieler(L, sid)
            eintrag = dict(name=sp["name"], spitzname=sp.get("spitzname", ""), inn="straight", out="double",
                           walkon=self._wm_walkon(sp), land=sp.get("land", ""))
            if not sp["mensch"]:
                eintrag.update(bot_avg=sp["avg"], profil=sp.get("profil"), form=bot.form_wuerfeln(sp.get("profil")))
            spieler.append(eintrag)
        cfg = dict(start=501, fmt="first", einheit=f["einheit"], anzahl=f["anzahl"], lps=f.get("lps", 3),
                   walkons_an=True, spieler=spieler, beginn="ausbullen")
        self.liga_match = dict(index=i, ids=[s["a"], s["b"]], titel=u["naechst"]["titel"] if u["naechst"] else "",
                               liga=L["name"], beendet=False)
        self.neues_spiel(cfg)
        self.config = None

    # ---------------------------------------------- Weihnachtsmodus "Beat Rapid Ricky"
    def _ricky_vorbereiten(self):
        """Beim Oeffnen: Spielerliste holen, pruefen, ob "Merry Christmas Everyone" in der Walk-on-Playlist liegt
        (Spotify: sonst automatisch hinzufuegen), Bestenliste verbinden."""
        try:
            self._ricky_profile = [p["name"] for p in profile_db.uebersicht()]
        except Exception:
            self._ricky_profile = []
        self.ricky_online.starten()

        def pruefen():
            try:
                songs, _ = musik.liste()
                eigen = (self.ricky.get("walkon") or {}).get("id")
                if eigen and any(x["id"] == eigen for x in songs or []):
                    self.ricky_song_fehlt = False      # eigener Ricky-Song gewaehlt und vorhanden
                    self._geaendert()
                    return
                gefunden = musik.song_finden(songs, *beat_ricky.SONG)
                if not gefunden and musik.quelle() == "spotify":
                    import musik_spotify
                    musik_spotify.playlist_auffuellen([beat_ricky.SONG])
                    songs, _ = musik.liste()
                    gefunden = musik.song_finden(songs, *beat_ricky.SONG)
                self.ricky_song_fehlt = not gefunden
            except Exception as e:
                print("Beat Ricky: Playlist nicht geprueft:", e)
            self._geaendert()
        threading.Thread(target=pruefen, daemon=True).start()

    def _ricky_walkon(self):
        songs, _ = musik.liste()
        eigen = self.ricky.get("walkon")          # in der App bearbeitet
        if isinstance(eigen, dict) and eigen.get("id") and any(x["id"] == eigen["id"] for x in songs or []):
            return dict(eigen, thema="xmas")
        so = musik.song_finden(songs, *beat_ricky.SONG)
        if not so:
            self.ricky_song_fehlt = True
            return None
        return dict(beat_ricky.WALKON_STANDARD, id=so["id"], titel=so["titel"], artist=so["artist"], thema="xmas")

    def _ricky_match_starten(self):
        L = self.ricky_lauf
        if not L:
            return
        level = L["level"]
        mensch = dict(name=L["name"], inn="straight", out="double")
        pr = None
        try:
            pr = next((p for p in profile_db.uebersicht() if p["name"] == L["name"]), None)
            if pr:
                mensch.update(spitzname=pr.get("spitzname", ""), land=pr.get("land", ""))
        except Exception:
            pass
        r = dict(beat_ricky.RICKY, inn="straight", out="double", bot_avg=float(beat_ricky.avg(level)),
                 mc_intro=beat_ricky.MC_INTRO)
        walkon = None
        if not L.get("walkon"):                   # Walk-ons nur am Anfang eines Versuchs: erst der Spieler, dann Ricky
            walkon = self._ricky_walkon()
            L["walkon"] = True
            eigen = (pr or {}).get("walkon")
            if isinstance(eigen, dict) and eigen.get("id"):
                mensch["walkon"] = dict(eigen, thema="xmas_spieler")
        if walkon:
            r["walkon"] = walkon
        cfg = dict(start=501, fmt="first", einheit="legs", anzahl=1, lps=3,
                   walkons_an=bool(walkon or mensch.get("walkon")),
                   spieler=[mensch, r])
        self.wm_match = self.liga_match = self.karriere_match = self.pairs_match = None
        self.ricky_match = dict(name=L["name"], level=level, avg=beat_ricky.avg(level), im_set=L["im_set"],
                                level_max=beat_ricky.LEVEL_MAX, set=beat_ricky.SET, beendet=False)
        L["ergebnis"] = None
        self.effekt = None
        self.neues_spiel(cfg)
        self.config = None

    def _ricky_ergebnis(self, m):
        """Leg vorbei: Sieg = naechstes Level (ohne Pause), alle 3 Siege Speicherpunkt, Niederlage = Level 1."""
        L, R = self.ricky_lauf, self.ricky_match
        if not L or not R or R.get("beendet"):
            return
        R["beendet"] = True
        name, level = L["name"], L["level"]
        e = beat_ricky.eintrag(self.ricky, name)
        if m.sieger == 0:
            if level >= beat_ricky.LEVEL_MAX:
                neu = beat_ricky.rekord_setzen(self.ricky, name, beat_ricky.LEVEL_MAX, sieg=True)
                e["level"] = 1
                L["ergebnis"] = dict(art="gesamtsieg", level=level, neuer_rekord=neu)
                self.bildschirm = "ricky_sieg"
                self.effekt = None
                threading.Thread(target=lambda: (time.sleep(2.0), musik.endsong() and setattr(self, "endsong", True)),
                                 daemon=True).start()
            else:
                L["level"] = level + 1
                L["im_set"] += 1
                beat_ricky.rekord_setzen(self.ricky, name, L["level"])
                neu = L["level"] > L.get("rekord_vorher", 0)
                if L["im_set"] >= beat_ricky.SET:
                    L["im_set"] = 0
                    e["level"] = L["level"]            # Speicherpunkt
                    L["ergebnis"] = dict(art="speicherpunkt", level=level, neuer_rekord=neu,
                                         geschafft=[level - 2, level - 1, level])
                    self.bildschirm = "ricky_pause"
                    self.effekt = None
                else:
                    L["ergebnis"] = dict(art="level", level=level, neuer_rekord=neu)
                    self.effekt = dict(id=time.time(), typ="ricky_level", level=L["level"], avg=beat_ricky.avg(L["level"]),
                                       geschafft=level, level_max=beat_ricky.LEVEL_MAX, im_set=L["im_set"])
                    lauf = L

                    def weiter():
                        time.sleep(3.6)
                        with self.lock:
                            if self.ricky_lauf is lauf and self.ricky_match and self.ricky_match.get("beendet") \
                                    and self.bildschirm == "spiel":
                                self._ricky_match_starten()
                                self._geaendert()
                    threading.Thread(target=weiter, daemon=True).start()
        else:
            beat_ricky.rekord_setzen(self.ricky, name, level)
            neu = level > L.get("rekord_vorher", 0)
            e["level"] = 1
            L["ergebnis"] = dict(art="verloren", level=level, avg=beat_ricky.avg(level), neuer_rekord=neu,
                                 platz=beat_ricky.platz(self.ricky, name, self.ricky_online.online))
            self.bildschirm = "ricky_verloren"
            self.effekt = None
        beat_ricky.speichern(self.ricky)
        self.ricky_online.senden(name)

    def _mein_zug(self):
        """Im Online-Duell: ist der Spieler an diesem Board dran?"""
        o = self.online
        return not o or not self.match or self.match.dran == o.ich

    def _bull(self, x, y):
        if self.online:
            if self.ausbullen["werfer"] != self.online.ich:
                return
            self.online.zug(dict(typ="bull", x=x, y=y))
        self.ausbullen_wurf(x, y)

    @staticmethod
    def _ausrichten(alte, neue):
        """Ordnet korrigierte Darts den alten zu (nach Feldern, nicht nur nach Position): Wird ein Phantom-Dart
        aus der Mitte geloescht, ruecken die anderen nach vorn, sind aber nicht falsch erkannt worden.
        Gibt [(index_alt, neuer_dart oder None)] fuer jeden alten Dart zurueck."""
        import difflib
        la = [(d or {}).get("label") for d in alte]
        ln = [(d or {}).get("label") for d in neue]
        ops = difflib.SequenceMatcher(None, la, ln, autojunk=False).get_opcodes()
        gleich = sum(a2 - a1 for op, a1, a2, _, _ in ops if op == "equal")
        if len(la) == len(ln) and gleich <= sum(x == y for x, y in zip(la, ln)):
            return list(zip(range(len(alte)), neue))      # nur Felder korrigiert, nichts geloescht
        paare = []
        for op, a1, a2, b1, b2 in ops:
            for k in range(a2 - a1):
                if op == "equal" or (op == "replace" and k < b2 - b1):
                    paare.append((a1 + k, neue[b1 + k]))
                else:
                    paare.append((a1 + k, None))
        return paare

    def _fehlerbilder(self, alte, neue):
        """Korrigierte Darts: das Kamerabild dazu in protokoll_kameras/korrigiert ablegen, mit falschem und
        richtigem Wert im Namen. So laesst sich spaeter genau sehen, was die Kameras falsch erkannt haben."""
        try:
            neue = list(neue or [])
            alte = list(alte or [])
            for j, n in self._ausrichten(alte, neue):
                d = alte[j]
                quelle = (d or {}).get("bild")
                if not quelle or not os.path.isfile(quelle):
                    continue
                richtig = n["label"] if n else "geloescht"
                if n and n["label"] == d["label"]:
                    continue
                ordner = os.path.join(os.path.dirname(os.path.abspath(__file__)), "protokoll_kameras", "korrigiert")
                os.makedirs(ordner, exist_ok=True)
                ziel = os.path.join(ordner, os.path.basename(quelle)[:-4] + f"__falsch-{d['label']}_richtig-{richtig}.jpg")
                shutil.copyfile(quelle, ziel)
                roh = quelle[:-4] + "_roh"
                if os.path.isdir(roh):
                    shutil.copytree(roh, ziel[:-4] + "_roh", dirs_exist_ok=True)
                print(f"Korrektur gemerkt: {d['label']} -> {richtig} ({os.path.basename(ziel)})")
                import mehrkamera as _mk
                _mk.korrektur_merken(quelle, d["label"], richtig)
        except Exception as e:
            print("Fehlerbild nicht gespeichert:", e)

    def ereignis_dart(self, d):
        if self.ausbullen and self.ausbullen["ergebnis"] is None:
            sp = self.match.spieler[self.ausbullen["werfer"]] if self.match else None
            if sp and not (sp["bot"] or sp["bot_avg"]) and d.get("pos"):
                self._bull(*d["pos"])
            return
        if not self._mein_zug():
            return
        with self.lock:
            if self.bildschirm != "spiel" or not self.match or self.match.aufnahme_fertig():
                return
            if self.match.bot_am_zug() or self.walkon_laeuft or self.ausbullen or self.pause:
                return
            vorher = self.match.aufnahme_fertig()
            if self.online:
                self.online.zug(dict(typ="dart", wert=d["label"], pos=d.get("pos")))
            werfer = self.match.spieler[self.match.dran]["name"]
            rest_vorher = self.match.aktueller_rest() if _x01(self.match) else None
            if self.match.wurf(d):
                if d.get("pos"):
                    treffer.eintragen(werfer, d["pos"], rest_vorher)     # fuers Trefferbild
                self.banner = None
                self.replay = None
                self._nach_aenderung(vorher)
                self._geaendert()

    def ereignis_rausgefallen(self, bilddatei, pos):
        """Ein schon gezaehlter Dart ist aus dem Board gefallen: zaehlt 0 (wie im echten Spiel)."""
        with self.lock:
            m = self.match
            fertig = bool(m and m.aufnahme_fertig())
        if fertig:
            self.ereignis_gezogen()     # Aufnahme war schon vorbei: das war Ziehen, kein Rausfallen
            return
        with self.lock:
            m = self.match
            if self.bildschirm != "spiel" or not m or not m.aufnahme or not self._mein_zug():
                return
            treffer_i = None
            for i, d in enumerate(m.aufnahme):
                if (bilddatei and d.get("bild") == bilddatei) or \
                        (not bilddatei and d.get("pos") and abs(d["pos"][0] - pos[0]) < 1 and abs(d["pos"][1] - pos[1]) < 1):
                    treffer_i = i
            if treffer_i is None or m.aufnahme[treffer_i].get("label") == "0":
                return
            vorher = m.aufnahme_fertig()
            null = dart("0")
            if self.online:
                self.online.zug(dict(typ="ersetzen", index=treffer_i, wert="0"))
            if m.ersetzen(treffer_i, null):
                print(f"Dart {treffer_i + 1} der Aufnahme zaehlt 0 (rausgefallen)")
                if m.ergebnis["gewonnen"]:
                    self._abschliessen()
                else:
                    self._nach_aenderung(vorher)
                self._geaendert()

    def ereignis_gezogen(self):
        with self.lock:
            m = self.match
            if self.bildschirm != "spiel" or not m:
                return
            if not m.aufnahme or m.bot_am_zug() or self.ausbullen or self.pause or not self._mein_zug():
                return
            if m.aufnahme_fertig():
                if self.online:
                    self.online.zug(dict(typ="weiter"))
                self._abschliessen()
            else:
                n = len(m.aufnahme)
                self.banner = dict(typ="fehlt", text=f"Nur {n} von 3 Darts erkannt. Fehlt einer?")
            self._geaendert()

    def aktion(self, a):
        typ = a.get("typ")
        if typ in ("menue", "neues_spiel", "revanche", "setup_oeffnen", "wm_zurueck", "setup", "wm_spielen", "pairs_zurueck", "pairs_spielen",
                   "liga_zurueck", "liga_spielen", "karriere_zurueck", "karriere_spielen", "karriere_turnier",
                   "online_verlassen", "online_starten", "abbrechen", "ricky_revanche", "ricky_menue", "ricky_zurueck"):
            self._endsong_stoppen()
        if typ == "vorhoeren":
            threading.Thread(target=musik.vorhoeren, args=(a.get("id"), a.get("start", 0), a.get("dauer", 22)),
                             daemon=True).start()
            return
        if typ == "vorhoeren_stopp":
            threading.Thread(target=musik.vorhoeren_stopp, daemon=True).start()
            if self.walkon_test:
                self.walkon_abbruch = True
                self.ansage.stopp()
            return
        if typ == "walkon_testen":
            musik_w = a.get("walkon") or {}
            if musik_w.get("id"):
                threading.Thread(target=self.walkon_testen, args=(a.get("name", "Spieler"), a.get("spitzname", ""),
                                 musik_w, a.get("profi"), a.get("bis")), daemon=True).start()
            return
        with self.lock:
            m = self.match
            if typ == "setup":
                self.neues_spiel(a.get("config") or {})
            elif typ == "neues_spiel":
                self.walkon_abbruch = True
                self.wm_match = self.liga_match = self.pairs_match = None
                self.bildschirm, self.match, self.banner = "setup", None, None
                musik.aufwaermen()
            elif typ == "revanche" and self.config:
                self.neues_spiel(self.config)
            elif typ == "kalibrieren":
                self.bildschirm = "kameras" if self.bildschirm != "spiel" else self.bildschirm
            elif typ == "kameras_oeffnen":
                self.bildschirm = "kameras"
            elif typ == "tutorial_sprechen":
                from ansage import MC as _MC
                datei = os.path.join(_MC, "tutorial", f"s{int(a.get('schritt', 1))}.mp3")
                if os.path.exists(datei):
                    self.ansage._spiele([datei], None)
                else:
                    self.ansage.stopp()
            elif typ == "sicherung_jetzt":
                sicherung.automatisch("hand", 0)
            elif typ == "sicherung_wiederherstellen":
                sicherung.wiederherstellen(a.get("name", ""))
                treffer._daten = None
            elif typ == "tutorial_stopp":
                self.ansage.stopp()
            elif typ == "kameras_aus_spiel" and self.bildschirm == "spiel" and self.match:
                # aus der Pause kalibrieren: Spiel bleibt stehen, danach geht es genau dort weiter
                self.pause, self.kam_aus_spiel, self.bildschirm = True, True, "kameras"
            elif typ == "kamera_kalibrieren" and self.system:
                sys_, idx, vorne = self.system, int(a.get("index", -1)), a.get("vorne")

                def kal():
                    if vorne in (None, "", "aus"):
                        sys_.nicht_benutzen(idx)
                    else:
                        sys_.kalibrieren(idx, int(vorne))
                    with self.lock:
                        self.kamera = sys_.zusammenfassung()
                        self._geaendert()
                threading.Thread(target=kal, daemon=True).start()
            elif typ == "walkon_skip":
                self.walkon_abbruch = True
            elif typ == "menue" and self.bildschirm == "kameras" and self.kam_aus_spiel and self.match:
                self.bildschirm, self.kam_aus_spiel = "spiel", False      # zurueck ins pausierte Spiel
            elif typ == "menue":
                self.kam_aus_spiel = False
                if self.bildschirm != "spiel" and self.online:
                    self._online_beenden()
                if self.bildschirm != "spiel":
                    self.walkon_abbruch = True
                    self.bildschirm, self.match, self.wm_match, self.banner = "menue", None, None, None
                    self.liga_match = self.karriere_match = self.pairs_match = None
            elif typ == "verlauf_korrigieren" and self.match and self.bildschirm == "spiel":
                if self.online and not a.get("_online"):
                    # Korrigieren darf jeder, auch wenn gerade der andere wirft (meist ist es die eigene,
                    # eben beendete Aufnahme) – der Zug geht an beide Rechner
                    self.online.zug(dict(typ=typ, index=a.get("index"), darts=a.get("darts", [])))
                neue = [dart(w) for w in a.get("darts", []) if dart(w)]
                k_ = int(a.get("index", -1))
                hist = getattr(self.match, "_historie", None) or []
                alte_d = hist[k_]["darts"] if 0 <= k_ < len(hist) and isinstance(hist[k_], dict) else []
                for j_, d_ in self._ausrichten(alte_d, neue):   # Kamerabilder behalten (fuers Replay)
                    if d_ is not None and alte_d[j_].get("bild"):
                        d_["bild"] = alte_d[j_]["bild"]
                        if d_["label"] != alte_d[j_]["label"]:
                            d_["korrigiert"] = True
                leg_vorher = (getattr(self.match, "set_nr", 1), getattr(self.match, "leg_nr", 0))
                ok_ = self.match.aufnahme_korrigieren(k_, neue)
                if ok_ and isinstance(self.match, Match) and \
                        (getattr(self.match, "set_nr", 1), getattr(self.match, "leg_nr", 0)) != leg_vorher:
                    # Erst die Korrektur hat das Leg entschieden (Checkout nicht erkannt): Replay trotzdem zeigen
                    self._replay_merken(self.match, "match" if self.match.sieger is not None else "leg")
                if ok_ and not self.wm_match and not self.online and not self.karriere_match:
                    self._spielstand_speichern()
                self._fehlerbilder(alte_d, neue)
                self._meldung_korrektur(alte_d, neue, ok_)
                if self.match.sieger is not None:
                    self._match_buchen(self.match)
                    if self.ricky_match:
                        self._ricky_ergebnis(self.match)
                    else:
                        self.bildschirm = "ende"
            elif typ == "vorleg_korrigieren" and self.match and isinstance(self.match, Match) \
                    and self.bildschirm in ("spiel", "ende", "ricky_verloren"):
                m = self.match
                neue = [dart(w) for w in a.get("darts", []) if dart(w)]
                war_ende = self.bildschirm in ("ende", "ricky_verloren") and m.sieger is not None
                if war_ende and not getattr(self, "_vor_ende", None):
                    self.meldung = dict(id=time.time(), ok=False, text="Dieses Match ist schon abgeschlossen und lässt sich nicht mehr ändern")
                    return
                if self.online and not a.get("_online"):
                    self.online.zug(dict(typ=typ, index=a.get("index"), darts=a.get("darts", [])))
                ll = getattr(m, "_letztes_leg", None) or {}
                k_ = int(a.get("index", -1))
                alte_d = ll["historie"][k_].get("darts", []) if 0 <= k_ < len(ll.get("historie") or []) else []
                vorher_leg = ll.get("leg_nr")
                ok_ = m.vorleg_korrigieren(k_, neue)
                self._meldung_korrektur(alte_d, neue, ok_, vorher_leg, war_ende)
                if ok_:
                    self.replay = None
                    self._fehlerbilder(alte_d, neue)
                    if war_ende:
                        # Match war schon gebucht: alles zuruecknehmen, Endsong aus
                        self._daten_zurueck(self._vor_ende)
                        self._vor_ende = None
                        threading.Thread(target=self._endsong_stoppen, daemon=True).start()
                        if self.ricky_match:
                            beat_ricky.speichern(self.ricky)
                    self.effekt = self.banner = None
                    if m.sieger is not None:
                        self._match_buchen(m)
                        if self.ricky_match:
                            self._ricky_ergebnis(m)
                        else:
                            self.bildschirm = "ende"
                    else:
                        self.bildschirm = "spiel"
                        if not self.wm_match and not self.liga_match and not self.karriere_match and not self.pairs_match \
                                and not self.ricky_match:
                            self._spielstand_speichern()
            elif typ == "abbrechen":
                # laufendes Spiel beenden, ohne Ergebnis (WM-Match kann spaeter neu gestartet werden)
                war_wm = self.wm_match is not None and self.wm is not None
                war_liga = self.liga_match is not None and self.liga is not None
                war_karriere = self.karriere_match is not None
                war_pairs = self.pairs_match is not None and self.pairs is not None
                self.pairs_match = None
                war_online = self.online is not None
                if war_online:
                    self._online_beenden()
                self.walkon_abbruch = True
                if self.walkon_laeuft:
                    threading.Thread(target=musik.stopp, daemon=True).start()
                self.match, self.wm_match, self.banner, self.effekt, self.einblendung = None, None, None, None, None
                self.ausbullen = None
                self.pause = False
                war_ricky = self.ricky_match is not None
                if not war_wm and not war_liga and not war_karriere and not war_pairs and not war_ricky:
                    self._spielstand_loeschen()
                self.bildschirm = "pairs" if war_pairs else "wm" if war_wm else ("liga" if war_liga else ("karriere" if war_karriere else (
                    "online" if war_online else ("ricky" if war_ricky else "menue"))))
                self.liga_match = self.karriere_match = None
                if war_ricky:                    # zurueck zum letzten Speicherpunkt
                    self.ricky_match = self.ricky_lauf = None
            elif typ == "bull_hand" and self.ausbullen:
                import math, random as _r
                mm = {"bull": 3.0, "25": 11.0, "knapp": 26.0, "weit": 70.0}.get(a.get("wert"), 40.0)
                w = _r.uniform(0, 2 * math.pi)
                threading.Thread(target=self._bull, args=(round(mm * math.cos(w), 1), round(mm * math.sin(w), 1)),
                                 daemon=True).start()
            elif typ == "einstellung" and a.get("schluessel") in ("thema", "auto_thema", "musik_quelle", "replay", "ki_daten"):
                self.einstellungen[a["schluessel"]] = a.get("wert")
                json_speichern(EINSTELLUNGEN, self.einstellungen)
                if a["schluessel"] == "musik_quelle":
                    musik.quelle_setzen(a.get("wert"))
            elif typ == "licht":
                c = dict(self.einstellungen.get("licht") or {})
                for k in ("an", "ip", "hell"):
                    if k in a:
                        c[k] = a[k]
                self.einstellungen["licht"] = c
                json_speichern(EINSTELLUNGEN, self.einstellungen)
                self.licht._eingeschaltet = 0     # neu verbinden (IP evtl. geaendert)
                if not c.get("an"):
                    self.licht.status = "aus"
            elif typ == "licht_test":
                threading.Thread(target=self.licht.testen, daemon=True).start()
            elif typ == "spotify_client_id":
                import musik_spotify
                musik_spotify.client_id_setzen(a.get("wert", ""))
            elif typ == "spotify_hinzufuegen" and a.get("id"):
                import musik_spotify
                threading.Thread(target=musik_spotify.hinzufuegen, args=([a["id"]],), daemon=True).start()
            elif typ == "spotify_auffuellen":
                import musik_spotify
                threading.Thread(target=lambda: musik_spotify.playlist_auffuellen(walkon_wunschliste()),
                                 daemon=True).start()
            elif typ == "profile_oeffnen":
                self.bildschirm = "profile"
            elif typ == "statistik_oeffnen":
                self.bildschirm = "statistik"
            elif typ == "profil_aendern":
                profile_db.aendern(a.get("name", ""), a.get("felder") or {})
            elif typ == "profil_loeschen":
                profile_db.loeschen(a.get("name", ""))
                treffer.loeschen(a.get("name", ""))
            elif typ == "profi_intro":
                wm.intro_setzen(a.get("name", ""), a.get("felder") or {})
            elif typ == "profi_refrain":
                wm.refrain_setzen(a.get("name", ""), int(a.get("sekunde", STANDARD_REFRAIN)))
            elif typ == "pause":
                self.pause = bool(a.get("an", not self.pause)) and self.bildschirm == "spiel"
                if not self.pause:
                    self.bot_pause_bis = time.time() + 1.5
            elif typ == "speichern_verlassen" and self.match and not self.wm_match and not self.liga_match and not self.pairs_match \
                    and not self.karriere_match and not self.online and not self.ricky_match:
                self._spielstand_speichern()
                self.match, self.banner, self.effekt, self.pause = None, None, None, False
                self.bildschirm = "menue"
            elif typ == "fortsetzen":
                self.fortsetzen()
            elif typ == "setup_oeffnen":
                self.bildschirm, self.match, self.wm_match = "setup", None, None
                self.liga_match = self.karriere_match = self.pairs_match = None
            elif typ == "online_oeffnen":
                self.bildschirm = "online"
            elif typ == "online_erstellen" and not self.online:
                e = a.get("einstellungen") or {}
                e = dict(modus=e.get("modus") if e.get("modus") in ("x01", "cricket") else "x01",
                         start=int(e.get("start") or 501), anzahl=max(1, min(21, int(e.get("anzahl") or 5))),
                         beginn="ausbullen" if e.get("beginn") == "ausbullen" else "reihenfolge")
                self.online = online.Duell(self, "host", online.code_neu(), self._online_ich(a.get("ich") or {}), e)
                self.bildschirm = "online"
            elif typ == "online_beitreten" and not self.online:
                code = online.code_normal(a.get("code", ""))
                if code:
                    self.online = online.Duell(self, "gast", code, self._online_ich(a.get("ich") or {}))
                    self.bildschirm = "online"
            elif typ == "online_starten" and self.online and self.online.rolle == "host" and self.online.gegner:
                self._online_host_start()
            elif typ == "online_verlassen":
                self._online_beenden()
                self.match = None
                self.bildschirm = "online"
            elif typ == "online_reaktion" and self.online:
                self.online.senden("reaktion", text=str(a.get("text", ""))[:40])
            elif typ == "karriere_oeffnen":
                self._slots_oeffnen("karriere")
            elif typ == "spielstaende":
                self.slot_art = a.get("art") if a.get("art") in ("wm", "karriere") else "wm"
                self.bildschirm = "spielstaende"
            elif typ == "slot_fortsetzen" and a.get("art") in ("wm", "karriere"):
                art = a["art"]
                if a.get("id") != "aktiv":
                    spielstaende.aktivieren(art, a.get("id"))
                    self._slot_laden(art)
                self.bildschirm = art if (self.wm if art == "wm" else self.karriere) else "menue"
            elif typ == "slot_loeschen" and a.get("art") in ("wm", "karriere"):
                art = a["art"]
                spielstaende.loeschen(art, a.get("id"))
                if a.get("id") == "aktiv":
                    if art == "wm":
                        self.wm, self.wm_match = None, None
                    else:
                        self.karriere, self.karriere_match = None, None
                self.slot_art = art
                self.bildschirm = "spielstaende" if spielstaende.anzahl(art) else "menue"
            elif typ == "karriere_setup":
                self.bildschirm = "karriere_setup"
            elif typ == "karriere_neu":
                c = a.get("config") or {}
                spielstaende.parken("karriere")      # die bisherige Karriere bleibt als Spielstand erhalten
                self.karriere = karriere.neu(c)
                try:   # Walk-on, Spitzname und Land auch im Spielerprofil merken
                    profile_db.aendern(self.karriere["name"], {x: c[x] for x in ("walkon", "spitzname", "land") if c.get(x)})
                except Exception as e:
                    print("Profil nicht aktualisiert:", e)
                self.bildschirm = "karriere"
            elif typ == "karriere_loeschen":
                karriere.loeschen()
                self.karriere, self.karriere_match = None, None
                self.bildschirm = "menue"
            elif typ == "karriere_turnier" and self.karriere:
                t = self.karriere.get("turnier")
                if t and t["fertig"]:
                    karriere.naechstes_turnier(self.karriere)
                elif t and t["raus"]:
                    karriere.weiter(self.karriere)
                    karriere.speichern(self.karriere)
                elif not t:
                    self.karriere["meldungen"] = []
                    karriere.turnier_starten(self.karriere)
            elif typ == "karriere_einstellen" and self.karriere:
                if "niveau" in a:
                    self.karriere["niveau"] = max(20, min(110, int(a["niveau"])))
                if a.get("stufe") in karriere.SCHWIERIGKEIT:
                    self.karriere["schwierigkeit"] = a["stufe"]
                if "walkon" in a:
                    self.karriere["walkon"] = a["walkon"] or None
                karriere.speichern(self.karriere)
            elif typ == "karriere_spielen" and self.karriere:
                self._karriere_match_starten()
            elif typ == "karriere_zurueck":
                self.karriere_match, self.match = None, None
                self.bildschirm = "karriere" if self.karriere else "menue"
            elif typ == "ansagen":
                self.ansage.an = bool(a.get("an")) and audio.verfuegbar()
            elif typ == "wm_oeffnen":
                self._slots_oeffnen("wm")
            elif typ == "wm_setup":
                self.bildschirm = "wm_setup"
            elif typ == "wm_neu":
                spielstaende.parken("wm")            # die bisherige WM bleibt als Spielstand erhalten
                self.wm = wm.neu(a.get("config") or {})
                self.wm_match = None
                self.bildschirm = "wm"
            elif typ == "pairs_oeffnen":
                self.bildschirm = "pairs" if self.pairs else "pairs_setup"
            elif typ == "pairs_setup":
                self.bildschirm = "pairs_setup"
            elif typ == "pairs_neu":
                self.pairs = pairs.neu(a.get("config") or {})
                self.pairs_match = None
                self.bildschirm = "pairs"
            elif typ == "pairs_spielen" and self.pairs:
                self.pairs_match_starten()
            elif typ == "pairs_zurueck":
                if self.pairs and not self.pairs["fertig"]:
                    pairs.naechstes(self.pairs)
                self.pairs_match, self.match = None, None
                self.bildschirm = "pairs" if self.pairs else "menue"
            elif typ == "pairs_loeschen":
                pairs.loeschen()
                self.pairs, self.pairs_match = None, None
                self.bildschirm = "menue"
            elif typ == "ricky_oeffnen" or typ == "ricky_menue":
                if self.ricky_lauf and not self.ricky_match:
                    self.ricky_lauf = None
                self.ricky_match = None if self.bildschirm != "spiel" else self.ricky_match
                self._ricky_vorbereiten()
                self.bildschirm = "ricky"
            elif typ == "ricky_walkon":
                w = a.get("walkon")
                if isinstance(w, dict) and w.get("id"):
                    self.ricky["walkon"] = {k: w.get(k) for k in ("id", "titel", "artist", "start", "dauer", "intro_modus",
                                                                 "intro_start", "schleife", "intro_id", "intro_titel", "intro_artist")}
                    self.ricky_song_fehlt = False
                else:
                    self.ricky.pop("walkon", None)
                beat_ricky.speichern(self.ricky)
            elif typ == "ricky_spieler" and a.get("name"):
                self.ricky["letzter"] = str(a["name"])[:40]
                beat_ricky.speichern(self.ricky)
            elif typ == "ricky_start":
                name = (a.get("name") or self.ricky.get("letzter") or "").strip()[:40]
                if name:
                    e = beat_ricky.eintrag(self.ricky, name)
                    if a.get("neu"):
                        e["level"] = 1
                    self.ricky["letzter"] = name
                    beat_ricky.speichern(self.ricky)
                    self.ricky_lauf = dict(name=name, level=e.get("level", 1), im_set=0, walkon=False, ergebnis=None,
                                           rekord_vorher=e.get("rekord", 0))
                    self.ricky_match = None
                    self.bildschirm = "ricky_baum"
            elif typ == "ricky_los" and self.ricky_lauf:
                self._ricky_match_starten()
            elif typ == "ricky_weiter" and self.ricky_lauf and self.bildschirm == "ricky_pause":
                self._ricky_match_starten()
            elif typ == "ricky_revanche" and self.ricky_lauf:
                alt_name = self.ricky_lauf["name"]
                self.ricky_lauf = dict(name=alt_name, level=1, im_set=0, walkon=False, ergebnis=None,
                                       rekord_vorher=beat_ricky.eintrag(self.ricky, alt_name).get("rekord", 0))
                self.ricky_match = None
                self.match = None
                self._ricky_match_starten()
            elif typ == "ricky_zurueck":
                self.ricky_lauf = self.ricky_match = None
                self.match = None
                self.bildschirm = "menue" if a.get("ziel") == "menue" else "ricky"
            elif typ == "liga_oeffnen":
                self.bildschirm = "liga" if self.liga else "liga_setup"
            elif typ == "liga_setup":
                self.bildschirm = "liga_setup"
            elif typ == "liga_neu":
                self.liga = liga.neu(a.get("config") or {})
                self.liga_match = None
                self.bildschirm = "liga"
            elif typ == "liga_auslosen" and self.liga:
                liga.neu_auslosen(self.liga)
            elif typ == "liga_spielen" and self.liga:
                self.liga_match_starten()
            elif typ == "liga_zurueck":
                if self.liga and self.liga["phase"] != "fertig":
                    liga.naechstes(self.liga)
                    if self.liga["phase"] == "fertig" and self.liga.get("champion"):
                        ch = liga.spieler(self.liga, self.liga["champion"])
                        if ch and ch["mensch"]:
                            profile_db.titel_eintragen(ch["name"], "ligameister")
                self.liga_match, self.match = None, None
                self.bildschirm = "liga" if self.liga else "menue"
            elif typ == "liga_loeschen":
                liga.loeschen()
                self.liga, self.liga_match = None, None
                self.bildschirm = "menue"
            elif typ == "wm_auslosen" and self.wm:
                wm.neu_auslosen(self.wm)
            elif typ == "wm_spielen" and self.wm:
                self.wm_match_starten()
            elif typ == "wm_zurueck":
                if self.wm and not self.wm["fertig"]:
                    wm.naechstes(self.wm)      # restliche Computer-Spiele der Runde simulieren
                self.wm_match, self.match = None, None
                self.bildschirm = "wm" if self.wm else "menue"
            elif typ == "wm_aufgeben" and self.wm_match and self.match:
                # Match abbrechen: Gegner gewinnt kampflos
                info = self.wm_match
                wm.eintragen(self.wm, info["runde"], info["index"], info["ids"][1] if wm.spieler(self.wm, info["ids"][0])["mensch"] else info["ids"][0], [0, 0], [dict(avg=0, darts=0, punkte=0, n180=0, finish=0, checkouts=0, auf_doppel=0)] * 2)
                self.wm_match, self.match = None, None
                wm.naechstes(self.wm)
                self.bildschirm = "wm"
            elif typ == "wm_loeschen":
                wm.loeschen()
                self.wm, self.wm_match = None, None
                self.bildschirm = "menue"
            elif m and self.bildschirm == "spiel":
                vorher = m.aufnahme_fertig()
                if self.online and typ in SPIEL_OPS and not a.get("_online"):
                    if not self._mein_zug() or (self.ausbullen and typ != "verlauf_korrigieren"):
                        self._geaendert()
                        return
                    if typ == "alternative":
                        if not (self.alternative and m.aufnahme):
                            return
                        a = dict(typ="ersetzen", index=len(m.aufnahme) - 1, wert=self.alternative)
                        typ = "ersetzen"
                    self.online.zug({k: v for k, v in a.items() if k in ("typ", "wert", "index", "darts", "pos")})
                if typ == "dart":
                    d = dart(a.get("wert", ""))
                    if d and a.get("pos"):
                        d["pos"] = a["pos"]
                    if m.wurf(d):
                        self.banner = None
                        self._nach_aenderung(vorher)
                elif typ == "ersetzen":
                    alt_d = m.aufnahme[int(a.get("index", -1))] if 0 <= int(a.get("index", -1)) < len(m.aufnahme) else None
                    neu_d = dart(a.get("wert", ""))
                    if m.ersetzen(int(a.get("index", -1)), neu_d):
                        self._fehlerbilder([alt_d], [neu_d])
                        self.alternative = None
                        if m.ergebnis["gewonnen"]:
                            self._abschliessen()
                elif typ == "alternative" and self.alternative and m.aufnahme:
                    self._fehlerbilder([m.aufnahme[-1]], [dart(self.alternative)])
                    m.ersetzen(len(m.aufnahme) - 1, dart(self.alternative))
                    self.alternative = None
                    if m.ergebnis["gewonnen"]:
                        self._abschliessen()
                elif typ == "loeschen":
                    if m.aufnahme:
                        self._fehlerbilder([m.aufnahme[-1]], [])
                    m.loeschen()
                    self.alternative = None
                elif typ in ("weiter", "fehlt_null"):
                    if m.aufnahme or typ == "weiter":
                        if not m.aufnahme:
                            m.wurf(dart("0"))
                        self._abschliessen()
                elif typ == "banner_weg":
                    self.banner = None
            self._geaendert()


    # ---------------------------------------------- Computergegner
    def bot_schritt(self):
        """Wird regelmaessig aufgerufen: laesst den Bot werfen, wenn er dran ist."""
        ab = self.ausbullen
        if ab and ab["ergebnis"] is None and self.match and time.time() >= ab["naechster"]:
            sp = self.match.spieler[ab["werfer"]]
            if sp["bot"] or sp["bot_avg"]:
                avg = sp["bot_avg"] or bot.LEVEL_AVG.get(sp["bot"], 65)
                self.ausbullen_wurf(*bot.bull_wurf(avg))
            return
        if ab or self.pause:
            return
        with self.lock:
            m = self.match
            jetzt = time.time()
            if (self.bildschirm != "spiel" or not m or not m.bot_am_zug() or jetzt < self.bot_pause_bis
                    or self.walkon_laeuft):
                return
            if jetzt < self.bot_naechster:
                return
            sp = m.spieler[m.dran]
            if not m.aufnahme_fertig():
                lab = schatten.naechster_dart(m) if sp.get("schatten") and _x01(m) else None
                if lab is not None:
                    d = dart(lab)               # Schattenduell: genau der Dart von damals
                elif not _x01(m):
                    d = bot.wurf_auf(m.bot_ziel(), avg=sp["bot_avg"], level=sp["bot"], form=sp.get("form"))
                elif sp["bot_avg"] and sp.get("profil"):
                    d = bot.wurf_profil(sp["bot_avg"], sp["profil"], sp.get("form"), m.aktueller_rest(),
                                        3 - len(m.aufnahme), inn_offen=not m.ergebnis["drin"], out=sp["out"],
                                        druck=m.matchdart(m.dran), nervoes=m.serie[m.dran] >= 3)
                elif sp["bot_avg"]:
                    d = bot.wurf_avg(sp["bot_avg"], m.aktueller_rest(), 3 - len(m.aufnahme),
                                     inn_offen=not m.ergebnis["drin"], out=sp["out"])
                else:
                    d = bot.wurf(sp["bot"], m.aktueller_rest(), 3 - len(m.aufnahme),
                                 inn_offen=not m.ergebnis["drin"], out=sp["out"])
                m.wurf(d)
                self._nach_aenderung(False)
                schnell = 0.55 if self.ricky_match else 1.0     # "Rapid" Ricky wirft schneller
                self.bot_naechster = jetzt + (2.8 if m.aufnahme_fertig() else 1.4) * schnell
            else:
                self._abschliessen()
                self.bot_naechster = jetzt + 2.5
            self._geaendert()


def _ruf(m, i):
    """Name fuer Caller/Einblendung: im Doppel der Spieler, der gerade wirft."""
    sp = m.spieler[i]
    return sp.get("werfer") or sp["name"]


def bot_schleife(app):
    while True:
        try:
            if app.online:
                app.online.verarbeiten()
            app.bot_schritt()
        except Exception as e:
            print("Bot-Fehler:", e)
        time.sleep(0.2)


# ------------------------------------------------------------------ Webserver
def server_starten(app):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def _senden(self, code, daten, art):
            try:
                self.send_response(code)
                self.send_header("Content-Type", art)
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                self.wfile.write(daten)
            except (BrokenPipeError, ConnectionResetError):
                pass    # Browser hat die Verbindung vorher geschlossen (z. B. Seite neu geladen) - harmlos

        def _dartbild(self, pfad):
            """Kamerabilder eines Darts (aus seinem _roh-Ordner) fuer Replay und Korrektur:
            /api/dartbild/<tag>/<name>/info  -> {kams: [{k, x, y}]} (Spitze in 0..1 des Bildes)
            /api/dartbild/<tag>/<name>/<k>_<vorher|nachher>.jpg"""
            import re as _re
            mt = _re.fullmatch(r"/api/dartbild/(\d{4}-\d{2}-\d{2}|online)/([A-Za-z0-9_\-]+)/(info|(\d)_(vorher|nachher)\.jpg)", pfad)
            if not mt:
                return self._senden(404, b"", "text/plain")
            basis = os.path.join(HIER, "protokoll_kameras")
            roh = os.path.join(basis, mt.group(1), mt.group(2) + "_roh")
            if not os.path.isdir(roh):          # schon korrigiert: liegt dann (auch) im Ordner "korrigiert"
                import glob as _g
                treffer = sorted(_g.glob(os.path.join(basis, "korrigiert", mt.group(2) + "__*_roh")))
                roh = treffer[-1] if treffer else roh
            for _ in range(15):                 # Rohbilder werden im Hintergrund geschrieben: kurz warten
                if os.path.isfile(os.path.join(roh, "info.json")):
                    break
                time.sleep(0.2)
            try:
                if mt.group(3) == "info":
                    with open(os.path.join(roh, "info.json")) as f:
                        info = json.load(f)
                    if "kams" in info:          # Bilder vom Gegner (online): Spitze schon umgerechnet
                        kams = sorted(info["kams"], key=lambda c: not (0.05 < c["x"] < 0.95 and 0.05 < c["y"] < 0.95))
                        return self._senden(200, json.dumps(dict(kams=kams, feld=info.get("feld"))).encode(), "application/json")
                    import mehrkamera as _mk
                    kams = []
                    for k, e in sorted(info.get("kalibrierung", {}).items()):
                        if not e.get("modell") or not os.path.isfile(os.path.join(roh, f"kam{k}_nachher.jpg")):
                            continue
                        mo = _mk.Modell.aus_dict(e["modell"])
                        x, y = mo.board_zu_bild([info["punkt"]])[0]
                        kams.append(dict(k=int(k), x=float(x) / mo.w, y=float(y) / mo.h))
                    kams.sort(key=lambda c: not (0.05 < c["x"] < 0.95 and 0.05 < c["y"] < 0.95))   # Spitze im Bild zuerst
                    return self._senden(200, json.dumps(dict(kams=kams, feld=info.get("feld"))).encode(), "application/json")
                import cv2
                bild = cv2.imread(os.path.join(roh, f"kam{mt.group(4)}_{mt.group(5)}.jpg"))
                if bild is None:
                    return self._senden(404, b"", "text/plain")
                bild = cv2.resize(bild, (960, int(960 * bild.shape[0] / bild.shape[1])), interpolation=cv2.INTER_AREA)
                ok, jpg = cv2.imencode(".jpg", bild, [cv2.IMWRITE_JPEG_QUALITY, 84])
                return self._senden(200, jpg.tobytes(), "image/jpeg")
            except Exception as e:
                print("Dartbild:", e)
                return self._senden(404, b"", "text/plain")

        def do_GET(self):
            pfad = self.path.split("?")[0]
            if pfad.startswith("/api/spotify_suche"):
                import musik_spotify
                from urllib.parse import urlparse, parse_qs
                text = parse_qs(urlparse(self.path).query).get("q", [""])[0]
                return self._senden(200, json.dumps(musik_spotify.suche(text)).encode(), "application/json")
            if pfad == "/api/musik":
                import musik_spotify
                return self._senden(200, json.dumps(dict(quelle=musik.quelle(), mac=sys.platform == "darwin",
                                                         spotify=musik_spotify.status(),
                                                         redirect=musik_spotify.REDIRECT)).encode(), "application/json")
            if pfad == "/spotify/login":
                import musik_spotify
                url = musik_spotify.login_url()
                if not url:
                    return self._senden(200, "Bitte zuerst in den Einstellungen die Spotify-Client-ID eintragen.".encode(),
                                        "text/plain; charset=utf-8")
                self.send_response(302)
                self.send_header("Location", url)
                self.end_headers()
                return
            if pfad == "/spotify/callback":
                import musik_spotify
                from urllib.parse import urlparse, parse_qs
                q = {k: v[0] for k, v in parse_qs(urlparse(self.path).query).items()}
                if q.get("code"):
                    ok, text = musik_spotify.login_abschliessen(q["code"])
                    if ok:
                        # Playlist "Walk-ons" mit allen Profi-Songs anlegen bzw. ergaenzen (dauert etwas)
                        threading.Thread(target=lambda: musik_spotify.playlist_auffuellen(walkon_wunschliste()),
                                         daemon=True).start()
                        text += " Die Playlist „Walk-ons“ wird jetzt im Hintergrund mit allen Profi-Songs gefüllt."
                else:
                    ok, text = False, "Spotify-Anmeldung abgebrochen: " + q.get("error", "unbekannt")
                seite = (f'<!doctype html><meta charset="utf-8"><title>Spotify</title><body style="background:#0A0F0D;'
                         f'color:#F2F5F3;font-family:sans-serif;padding:60px;font-size:22px"><p>{"✓ " if ok else ""}{text}</p>'
                         f'<p><a style="color:#3DFF8A" href="http://localhost:8080/">Zurück zum Dart-Scorer</a></p></body>')
                return self._senden(200, seite.encode(), "text/html; charset=utf-8")
            if pfad == "/api/schatten":
                from urllib.parse import urlparse, parse_qs
                name = parse_qs(urlparse(self.path).query).get("name", [""])[0]
                return self._senden(200, json.dumps(schatten.liste(name)).encode(), "application/json")
            if pfad == "/api/zustand":
                if "r=1" in self.path:
                    app.remotes[self.client_address[0]] = time.time()
                return self._senden(200, json.dumps(app.zustand()).encode(), "application/json")
            if pfad.startswith("/api/kamera/") and app.system:
                import cv2
                try:
                    idx = int(pfad.rsplit("/", 1)[1].split(".")[0])
                except ValueError:
                    return self._senden(404, b"", "text/plain")
                bild = app.system.ansicht(idx)
                if bild is None:
                    return self._senden(404, b"", "text/plain")
                ok, jpg = cv2.imencode(".jpg", cv2.resize(bild, (960, int(960 * bild.shape[0] / bild.shape[1]))),
                                       [cv2.IMWRITE_JPEG_QUALITY, 80])
                return self._senden(200, jpg.tobytes(), "image/jpeg")
            if pfad.startswith("/api/dartbild/"):
                return self._dartbild(pfad)
            if pfad == "/api/sicherungen":
                return self._senden(200, json.dumps(sicherung.liste()).encode(), "application/json")
            if pfad == "/api/export":
                daten = sicherung.exportieren()
                try:
                    self.send_response(200)
                    self.send_header("Content-Type", "application/zip")
                    self.send_header("Content-Disposition",
                                     f'attachment; filename="dartscorer-sicherung-{time.strftime("%Y-%m-%d")}.zip"')
                    self.send_header("Content-Length", str(len(daten)))
                    self.end_headers()
                    self.wfile.write(daten)
                except (BrokenPipeError, ConnectionResetError):
                    pass
                return
            if pfad.startswith("/api/treffer"):
                from urllib.parse import urlparse, parse_qs
                q = {k: v[0] for k, v in parse_qs(urlparse(self.path).query).items()}
                tage = int(q["tage"]) if q.get("tage", "").isdigit() else None
                daten = treffer.auswertung(q.get("name", ""), tage, q.get("filter", "alle"))
                return self._senden(200, json.dumps(daten).encode(), "application/json")
            if pfad.startswith("/api/statistik"):
                from urllib.parse import urlparse, parse_qs
                q = {k: v[0] for k, v in parse_qs(urlparse(self.path).query).items()}
                tage = int(q["tage"]) if q.get("tage", "").isdigit() else None
                daten = dict(a=profile_db.statistik(q.get("name", ""), tage))
                if q.get("gegen"):
                    daten["b"] = profile_db.statistik(q["gegen"], tage)
                    daten["bilanz"] = profile_db.direktvergleich(q.get("name", ""), q["gegen"])
                return self._senden(200, json.dumps(daten, ensure_ascii=False).encode(), "application/json")
            if pfad == "/api/profile":
                return self._senden(200, json.dumps(profile_db.uebersicht(), ensure_ascii=False).encode(), "application/json")
            if pfad.startswith("/api/profil/"):
                from urllib.parse import unquote
                return self._senden(200, json.dumps(profile_db.detail(unquote(pfad[len("/api/profil/"):])),
                                                     ensure_ascii=False).encode(), "application/json")
            if pfad == "/api/profi_walkons":
                songs, fehler = musik.liste()
                liste = []
                for pr in wm.profis(True):
                    so = musik.song_finden(songs, pr.get("song"), pr.get("artist", "")) if songs else None
                    it = musik.song_finden(songs, pr.get("intro_song"), pr.get("intro_artist", "")) if songs and pr.get("intro_song") else None
                    liste.append(dict(name=pr["name"], land=pr.get("land", ""), song=pr.get("song", ""),
                                      artist=pr.get("artist", ""), gefunden=bool(so), id=so["id"] if so else None,
                                      dauer=so["dauer"] if so else 0, refrain=pr.get("refrain", STANDARD_REFRAIN),
                                      intro_modus=pr.get("intro_modus", "laufen"), schleife=pr.get("schleife", 8),
                                      intro_song=pr.get("intro_song", ""), intro_artist=pr.get("intro_artist", ""),
                                      intro_gefunden=bool(it), intro_id=it["id"] if it else None,
                                      intro_start=pr.get("intro_start", 0), walkon_dauer=pr.get("walkon_dauer", 24),
                                      spitzname=pr.get("spitzname", "")))
                songs_kurz = [dict(id=s["id"], titel=s["titel"], artist=s["artist"]) for s in (songs or [])]
                return self._senden(200, json.dumps(dict(spieler=liste, fehler=fehler, songs=songs_kurz), ensure_ascii=False).encode(),
                                    "application/json")
            if pfad.startswith("/api/mc_dauer"):
                from urllib.parse import urlparse, parse_qs
                q = {k: v[0] for k, v in parse_qs(urlparse(self.path).query).items()}
                import ansagen_erzeugen as _gen
                name = q.get("name", "")
                intro = (beat_ricky.MC_INTRO if q.get("profi") == "ricky" else
                         _gen.mc_intro(name) if q.get("profi") == "1" else None)
                d = app.ansage.mc_dauer(name, q.get("spitz", ""), intro)
                return self._senden(200, json.dumps(dict(dauer=d)).encode(), "application/json")
            if pfad == "/api/wm_spieler":
                return self._senden(200, json.dumps(dict(spieler=wm.profis(), reserve=wm.profis(True)[len(wm.profis()):]),
                                                     ensure_ascii=False).encode(), "application/json")
            if pfad == "/api/walkons":
                songs, fehler = musik.liste()
                return self._senden(200, json.dumps(dict(songs=songs or [], fehler=fehler)).encode(), "application/json")
            if pfad in ("/", "/remote"):
                pfad = "/index.html"
            datei = os.path.normpath(os.path.join(WEB, pfad.lstrip("/")))
            if not datei.startswith(WEB) or not os.path.isfile(datei):
                return self._senden(404, b"Nicht gefunden", "text/plain")
            art = {"html": "text/html; charset=utf-8", "js": "text/javascript; charset=utf-8",
                   "css": "text/css; charset=utf-8", "svg": "image/svg+xml", "png": "image/png",
                   "ico": "image/x-icon", "mp3": "audio/mpeg", "mp4": "video/mp4", "woff2": "font/woff2", "txt": "text/plain; charset=utf-8"}.get(datei.rsplit(".", 1)[-1], "application/octet-stream")
            with open(datei, "rb") as f:
                self._senden(200, f.read(), art)

        def do_POST(self):
            if self.path == "/api/import":
                laenge = int(self.headers.get("Content-Length", 0))
                try:
                    n = sicherung.importieren(self.rfile.read(laenge))
                    treffer._daten = None
                    return self._senden(200, json.dumps({"ok": True, "dateien": n}).encode(), "application/json")
                except Exception as e:
                    return self._senden(400, json.dumps({"fehler": str(e)}).encode(), "application/json")
            if self.path != "/api/aktion":
                return self._senden(404, b"", "text/plain")
            laenge = int(self.headers.get("Content-Length", 0))
            try:
                a = json.loads(self.rfile.read(laenge) or b"{}")
                app.aktion(a)
                self._senden(200, json.dumps(app.zustand()).encode(), "application/json")
            except Exception as e:
                self._senden(400, json.dumps({"fehler": str(e)}).encode(), "application/json")

    srv = ThreadingHTTPServer(("0.0.0.0", PORT), Handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv


def lokale_ip():
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        return "localhost"


# ------------------------------------------------------------------ Kamera-Schleife
def kamera_schleife(app, indizes=None):
    """Ringkameras: Bilder lesen, Darts erkennen, Ereignisse an die App geben."""
    import mehrkamera as mk
    from spiel import dart
    if not indizes:
        k = mk.kalib_laden()["kameras"]
        # Immer neu suchen: so taucht auch eine Kamera auf, die beim ersten Kalibrieren noch fehlte
        print("Suche Kameras ...")
        gefunden = mk.kameras_finden(6)
        indizes = sorted(set(int(i) for i in k) | set(gefunden))
        print("Gefundene Kameras:", gefunden or "keine",
              "| kalibriert:", sorted(int(i) for i in k) or "keine")
    system = mk.MehrkameraSystem(indizes)
    app.system = system
    with app.lock:
        app.kamera = "Kameras werden gestartet …"
        app._geaendert()
    system.starten()
    app.kamera_laeuft = bool(system.erk)
    with app.lock:
        app.kamera = system.zusammenfassung()
        app._geaendert()
    print(app.kamera, "|", ", ".join(f"Kamera {i}: {s}" for i, s in system.status.items()))
    while True:
        try:
            ereignis = system.schritt()
        except Exception as e:
            print("Fehler in der Erkennung:", e)
            ereignis = None
            time.sleep(0.5)
        app.kamera_laeuft = bool(system.erk)
        system.ki_sammeln = bool(app.einstellungen.get("ki_daten"))
        z = system.zusammenfassung()
        if z != app.kamera and not app.kamera.startswith("Ohne"):
            with app.lock:
                app.kamera = z
                app._geaendert()
        if ereignis:
            if ereignis[0] == "dart":
                _, mm, (haupt, alt), n = ereignis[:4]
                bilddatei = ereignis[4] if len(ereignis) > 4 else None
                unsicher = ereignis[5] if len(ereignis) > 5 else None
                name = haupt[0]
                ring = None
                if name.isdigit():
                    import math
                    ring = "innen" if math.hypot(*mm) < 99 else "aussen"
                d = dart(name, ring)
                d["pos"] = [round(mm[0], 1), round(mm[1], 1)]
                if bilddatei:
                    d["bild"] = bilddatei
                if unsicher:
                    d["unsicher"] = unsicher
                if alt:
                    d["alt"] = alt[0]
                with app.lock:
                    app.alternative = alt[0] if alt else None
                print(f"Dart: {name} bei ({mm[0]:.0f}, {mm[1]:.0f}) mm, gesehen von {n} Kamera(s)")
                app.ereignis_dart(d)
            elif ereignis[0] == "gezogen":
                print("Darts gezogen")
                app.ereignis_gezogen()
            elif ereignis[0] == "rausgefallen":
                app.ereignis_rausgefallen(ereignis[1], ereignis[2])
            elif ereignis[0] == "unklar":
                print("Unklar (Hand vor dem Board?)")
        # Waehrend Walk-ons wird nicht geworfen: Kameras langsamer, damit die Musik-App (AppleScript) schnell reagiert
        time.sleep(0.3 if (app.walkon_laeuft or app.walkon_test) else 1 / 20)


def walkon_wunschliste():
    """Alle Songs, die in der Walk-on-Playlist liegen sollten: Profi-Walk-ons, Intro-Lieder, Endlied."""
    wunsch = []
    for p in wm.profis(True):
        wunsch.append((p.get("song"), p.get("artist", "")))
        if p.get("intro_song"):
            wunsch.append((p.get("intro_song"), p.get("intro_artist", "")))
    wunsch.append((musik.ENDSONG, "Planet Funk"))
    wunsch.append(beat_ricky.SONG)                  # Weihnachtsmodus: Ricky Evans' Walk-on
    gesehen, ergebnis = set(), []
    for t, a in wunsch:
        if t and (t.lower(), (a or "").lower()) not in gesehen:
            gesehen.add((t.lower(), (a or "").lower()))
            ergebnis.append((t, a or ""))
    return ergebnis


_strg_c = None


def strg_c_einrichten():
    """Windows: Strg + C beendet die App sofort, auch wenn gerade eine Kamera ein Bild liest
    (sonst kommt das Signal erst an, wenn der Hauptthread wieder Python ausfuehrt)."""
    global _strg_c
    if sys.platform != "win32":
        return
    try:
        import ctypes

        @ctypes.WINFUNCTYPE(ctypes.c_int, ctypes.c_uint)
        def handler(art):
            print("\nDart-Scorer wird beendet ...", flush=True)
            os._exit(0)
        _strg_c = handler        # Referenz halten, sonst raeumt Python den Callback weg
        ctypes.windll.kernel32.SetConsoleCtrlHandler(_strg_c, True)
    except Exception as e:
        print("Strg + C-Handler nicht moeglich:", e)


def wach_halten():
    """Solange die App laeuft, gehen Rechner und Bildschirm nicht in den Ruhezustand."""
    try:
        if sys.platform == "darwin":
            subprocess.Popen(["caffeinate", "-dims", "-w", str(os.getpid())],
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        elif sys.platform == "win32":
            import ctypes
            # ES_CONTINUOUS | ES_SYSTEM_REQUIRED | ES_DISPLAY_REQUIRED (gilt bis die App beendet wird)
            ctypes.windll.kernel32.SetThreadExecutionState(0x80000000 | 0x00000001 | 0x00000002)
    except Exception as e:
        print("Ruhezustand-Sperre nicht moeglich:", e)


def main():
    wach_halten()
    strg_c_einrichten()
    # Windows-Konsolen koennen nicht jedes Zeichen darstellen: lieber ersetzen als abstuerzen
    for strom in (sys.stdout, sys.stderr):
        try:
            strom.reconfigure(errors="replace")
        except Exception:
            pass
    args = sys.argv[1:]
    kams = None
    if "--kameras" in args:
        kams = [int(x) for x in args[args.index("--kameras") + 1].split(",") if x.strip()]
    elif "--kamera" in args:
        kams = [int(args[args.index("--kamera") + 1])]
    global PORT
    if "--port" in args:
        PORT = int(args[args.index("--port") + 1])     # z. B. zweites Fenster zum Testen des Online-Duells
    app = App(Ansage(an="--stumm" not in args))

    server_starten(app)
    threading.Thread(target=bot_schleife, args=(app,), daemon=True).start()
    ip = lokale_ip()
    app.remote_url = f"http://{ip}:{PORT}/remote"
    threading.Thread(target=sicherung.automatisch, args=("start",), daemon=True).start()

    def _spotify_auffuellen():
        # Fehlen Walk-on- oder Intro-Lieder in der Spotify-Playlist, werden sie beim Start automatisch ergaenzt
        time.sleep(8)
        try:
            if musik.quelle() == "spotify":
                import musik_spotify
                if musik_spotify.status().get("verbunden"):
                    musik_spotify.playlist_auffuellen(walkon_wunschliste())
        except Exception as e:
            print("Spotify-Playlist nicht ergaenzt:", e)
    threading.Thread(target=_spotify_auffuellen, daemon=True).start()
    print("\nDart-Scorer laeuft!")
    print(f"  Fernseher/Laptop:  http://localhost:{PORT}")
    print(f"  Handy-Fernbedienung (gleiches WLAN):  {app.remote_url}\n")
    if "--ohne-kamera" not in args:
        try:
            import cv2  # noqa: F401  (Bilderkennung; auf manchen aelteren Macs laeuft OpenCV nicht)
        except Exception as e:
            print(f"\nKamera-Erkennung nicht verfuegbar ({str(e).splitlines()[0][:120]})")
            print("Starte ohne Kameras – Eingabe per Handy oder Laptop.\n")
            args.append("--ohne-kamera")
    if "--ohne-kamera" in args:
        app.kamera = "Ohne Kamera (nur Handeingabe)"
        print("Ohne Kamera gestartet. Beenden mit Ctrl + C.")
        try:
            while True:
                time.sleep(1)
        except KeyboardInterrupt:
            pass
    else:
        try:
            kamera_schleife(app, kams)
        except KeyboardInterrupt:
            pass
    print("Dart-Scorer wird beendet ...")
    os._exit(0)          # auch laufende Hintergrund-Threads (Server, Kameras, Musik) sofort beenden


if __name__ == "__main__":
    main()
