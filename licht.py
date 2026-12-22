"""LED-Licht an der Dartwand ueber WLED.

Die App berechnet jedes Bild selbst (25 Bilder pro Sekunde) und schickt die Farben aller LEDs per
UDP-Echtzeit (WLED "DRGB", Port 21324) an den Controller. So sieht das Licht genau so aus wie in der
abgesegneten Vorschau (licht_vorschau.html) und laesst sich exakt auf Walk-ons abstimmen.

Aufbau der Nische (WLED haengt die Ausgaenge hintereinander):
  LED 0-159   links  (GPIO16, unten -> oben)
  LED 160-319 rechts (GPIO12, unten -> oben)
  LED 320-399 unterm Schrank (GPIO4)
"""
import json
import math
import socket
import threading
import time
import urllib.request

L, R, T = 160, 160, 80
N = L + R + T
FPS = 25

SCHWARZ = (0, 0, 0)
WEISS = (255, 255, 255)
GRUEN = (61, 255, 138)
ROT = (255, 20, 30)
GOLD = (255, 190, 40)
WARM = (255, 190, 120)
TANNE = (46, 143, 100)

SPIEL_FARBE = (255, 170, 50)       # abgesegnet: warmes Goldgelb in allen Spielen
THEMA_FARBE = {"klassik": GRUEN, "gold": (255, 181, 71), "lila": (185, 140, 255), "eis": (90, 200, 255)}
TURNIER_FARBE = {"pl": (255, 63, 209), "wm": (215, 249, 75), "mp": (232, 52, 63), "et": (255, 210, 31),
                 "wgp": (255, 212, 0), "gs": (60, 255, 110), "uko": (255, 255, 255), "pc": (255, 255, 255),
                 "pcf": (229, 38, 46), "qs": (211, 18, 46), "pw": (63, 208, 255)}
DESIGN_FARBE = {None: GRUEN, "wm": (215, 249, 75), "pw": (63, 208, 255), "pl": (255, 63, 209),
                "gs": GOLD, "wc": (63, 208, 255)}


def mix(a, b, t):
    return (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, a[2] + (b[2] - a[2]) * t)


def mal(c, k):
    return (c[0] * k, c[1] * k, c[2] * k)


def hoehe(i):
    """0..159 an den Seiten (unten -> oben), None unterm Schrank."""
    return i % 160 if i < L + R else None


def _zufall(x):
    r = math.sin(x) * 43758.5453
    return r - math.floor(r)


# ---------------------------------------------------------------- Effekte (wie in der Vorschau)
def fx_solid(t, f, o):
    return [f[0]] * N


def fx_breathe(t, f, o):
    mn = o.get("min", .15)
    k = mn + (1 - mn) * (.5 - .5 * math.cos(t * 2 * math.pi / o.get("per", 3)))
    return [mal(f[0], k)] * N


def fx_wechsel(t, f, o):
    k = .5 - .5 * math.cos(t * math.pi * 2 * o.get("hz", 2.5))
    return [mix(f[1], f[0], k)] * N


def fx_fill(t, f, o):
    front = t / o.get("d", 1)
    out = []
    for i in range(N):
        h = hoehe(i)
        p = h / 160 if h is not None else .05
        k = max(0, min(1, (front - p) * 8))
        c = mix(f[1], f[0], k)
        if 0 < front - p < .12:
            c = mal(c, 1.6)
        out.append(c)
    return out


def fx_flashfade(t, f, o):
    return [mix(f[1], f[0], math.exp(-t * o.get("abkl", 2.5)))] * N


def fx_puls3(t, f, o):
    per = o.get("per", .75)
    p, n = t % per, int(t // per)
    k = math.exp(-p * 5.5) if n < 3 else 0
    return [mix(f[1], f[0], k)] * N


def fx_regen(t, f, o):
    base = mal(f[0], o.get("b", .55))
    out = []
    for i in range(N):
        h = hoehe(i)
        if h is None:
            out.append(base)
            continue
        k = 0
        for d in range(5):
            sp = (d * 37 + (i % 2) * 13) % 160
            y = 160 - ((t * 90 + sp * 3) % 190)
            dd = abs(h - y)
            if dd < 3:
                k = max(k, 1 - dd / 3)
        out.append(mix(base, f[1], k))
    return out


def fx_goldglitzer(t, f, o):
    base = mal(f[0], .45 + .2 * math.sin(t * 3))
    out = []
    for i in range(N):
        k = _zufall(i * 91.7 + math.floor(t * 10 + i % 5) * 12.3)
        out.append(mix(base, f[1], (k - .88) * 8) if k > .88 else base)
    return out


def fx_fireworks(t, f, o):
    a = [[0.0, 0.0, 0.0] for _ in range(N)]
    for b in range(14):
        tt = t * 1.6 + b * .37
        ph = tt % 1
        ident = int(tt) * 31 + b * 17
        ctr = (ident * 97) % N
        col = f[ident % len(f)]
        rad = ph * 10
        for d in range(-12, 13):
            j = ctr + d
            if 0 <= j < N:
                k = max(0, 1 - abs(abs(d) - rad) / 3) * (1 - ph)
                for q in range(3):
                    a[j][q] = min(255, a[j][q] + col[q] * k)
    return [tuple(x) for x in a]


def fx_twinkle(t, f, o):
    out = []
    for i in range(N):
        k = _zufall(i * 12.9898 + math.floor(t * 6 + i % 7) * 78.233)
        out.append(mal(f[i % len(f)], (k - .75) * 4) if k > .75 else (6, 6, 6))
    return out


def fx_chase(t, f, o):
    ln = o.get("len", 8)
    return [f[1] if int(((i % 160) - t * o["v"]) // ln) % 2 else f[0] for i in range(N)]


def fx_chasefarbe(t, f, o):
    ln, akz = o.get("len", 24), o.get("akz", 4)
    return [f[1] if (((i % 160) - t * o["v"]) % ln) < akz else f[0] for i in range(N)]


def fx_donner(t, f, o):
    k = 0
    for h in o.get("hits", []):
        d = t - h
        if 0 <= d < .5:
            k = max(k, 1 if d < .06 else .8 if .12 < d < .17 else math.exp(-d * 14) * .5)
    return [mix(f[0], f[1], k) if k > 0 else f[0]] * N


def fx_steps(t, f, o):
    k = math.exp(-(t % o.get("per", 1.5)) * 6)
    return [mix(f[1], f[0], k * .9 + .1)] * N


def fx_frost(t, f, o):
    r = t / o.get("d", 6)
    out = []
    for i in range(N):
        h = hoehe(i)
        p = h / 159 if h is not None else .5
        edge = min(p, 1 - p) * 2
        if edge < r:
            tw = abs(_zufall(i * 31.1 + math.floor(t * 8) * 7.7))
            out.append(mix(f[0], WEISS, .8 if tw > .92 else 0))
        else:
            out.append(f[1])
    return out


def fx_karten(t, f, o):
    n = int(t // o.get("per", 1.1))
    out = []
    for i in range(N):
        seg = (i % 160) // 32 if i < L + R else (2 if i - L - R < 40 else 3)
        out.append(f[0] if seg < n else f[1])
    return out


def fx_neonruhig(t, f, o):
    out = []
    for i in range(N):
        grp = 0 if i < L else 1 if i < L + R else 2
        d = t - (grp * o.get("d", 6) / 3.2 + .4)
        k = 0
        if d > 0:
            k = ((.25 if int(d * 10) % 2 else .6) if d < .5 else min(1, .6 + (d - .5) * .8))
        out.append(mal(f[grp], max(.04, k)))
    return out


def fx_wales(t, f, o):
    out = []
    for i in range(N):
        c = f[0] if i < L else f[1] if i < L + R else f[2]
        out.append(mal(c, .5 if math.sin(t * 23 + i) > .97 else 1))
    return out


def fx_scanner(t, f, o):
    y = 80 + 78 * math.sin(t * o.get("v", 1.6))
    w = o.get("w", 6)
    out = []
    for i in range(N):
        h = hoehe(i)
        d = abs(h - y) if h is not None else 999
        out.append(mix(f[1], f[0], 1 - d / w) if d < w else f[1])
    return out


def fx_beat(t, f, o):
    k = math.exp(-(t % o.get("per", .5)) * 6)
    return [mix(f[1], f[0], .55 + .45 * k)] * N


def fx_takt(t, f, o):
    n = int(t // o.get("per", .5))
    ln, blk, sch = o.get("len", 40), o.get("blk", 10), o.get("schritt", 10)
    out = []
    for i in range(N):
        h = hoehe(i)
        h = h if h is not None else (i - L - R) * 2
        out.append(f[1] if ((h - n * sch) % ln) < blk else f[0])
    return out


def fx_augen(t, f, o):
    auf = min(1, t / 2)
    out = []
    for i in range(N):
        h = hoehe(i)
        if h is not None and 140 <= h < 146:
            out.append(mal(f[1], auf))
            continue
        snake = max(0, 1 - abs(h - ((t * 40) % 200 - 20)) / 12) if h is not None else 0
        out.append(mix(f[2], f[0], snake))
    return out


def fx_laserpunkt(t, f, o):
    pos = int(((math.sin(t * 1.3) + math.sin(t * .7 + 1)) * .25 + .5) * (L + R))
    tt = t % 1.1
    hb = .35 if tt < .12 or .2 < tt < .3 else .12
    dunkel = mal(f[1], hb / .12 * .5)
    return [f[0] if abs(i - pos) < 2 else dunkel for i in range(N)]


def fx_rainbow(t, f, o):
    out = []
    for i in range(N):
        h = ((i % 160) * 4 + t * o.get("v", 120)) % 360
        k = lambda n: (n + h / 30) % 12
        a = .5
        fn = lambda n: .5 - a * max(-1, min(k(n) - 3, 9 - k(n), 1))
        out.append((255 * fn(0), 255 * fn(8), 255 * fn(4)))
    return out


FX = {k[3:]: v for k, v in globals().items() if k.startswith("fx_")}

# ---------------------------------------------------------------- Programme (abgesegnet)
SPIEL = None   # Platzhalter: Grundlicht im Spiel (Design-Farbe), wird zur Laufzeit eingesetzt

EREIGNISSE = {
    "180": [(.8, "fill", [(255, 30, 40), (30, 0, 4)], {"d": .6}, 1), (.5, "flashfade", [WEISS, (255, 30, 40)], {"abkl": 5}, 1),
            (2.6, "regen", [(255, 30, 40), GOLD], {"b": .75}, 1), (1.4, "flashfade", [(200, 10, 20), SPIEL], {"abkl": 2}, 1)],
    "bust": [(1.6, "wechsel", [(255, 25, 30), (90, 0, 4)], {"hz": 2.5}, .9)],
    "leg": [(1.1, "fill", [(160, 255, 190), (16, 70, 38)], {"d": 1}, 1), (1.4, "flashfade", [(160, 255, 190), SPIEL], {"abkl": 2}, 1)],
    "bigfish": [(5, "fireworks", [GOLD, WEISS], {}, 1)],
    "neun": [(12, "fireworks", [GOLD, WEISS], {}, 1)],
    "match": [(1.5, "fill", [GOLD, (20, 12, 0)], {"d": 1.4}, 1), (.8, "flashfade", [WEISS, GOLD], {"abkl": 3}, 1),
              (6, "goldglitzer", [GOLD, WEISS], {}, 1)],
    "ricky_level": [(3.4, "twinkle", [ROT, TANNE, GOLD], {}, .9)],
}

# Walk-ons: intro = (effekt, farben, opts, hell); refrain = Liste von Phasen, die letzte laeuft bis zum Ende.
# Bei "zeit_d" wird die Effekt-Dauer im Intro auf die echte Intro-Laenge gestreckt.
WALKONS = {
    "t10_littler": dict(intro=("breathe", [(150, 40, 255)], {"per": 2, "min": .45}, 1),
                        countdown=("puls3", [(255, 212, 0), (60, 15, 110)], {"per": .72}, 1),
                        refrain=[(None, "chasefarbe", [(140, 30, 255), (255, 212, 0)], {"v": 70, "len": 22, "akz": 3}, 1)]),
    "blitz": dict(intro=("donner", [(8, 22, 60), WEISS], {}, 1),
                  refrain=[(None, "chase", [(60, 140, 255), (20, 50, 120)], {"v": 40, "len": 14}, 1)]),
    "t10_vanveen": dict(intro=("steps", [(255, 110, 0), (30, 10, 0)], {"per": 1.5}, 1),
                        refrain=[(None, "breathe", [(255, 100, 0)], {"per": 3, "min": .6}, 1)]),
    "t10_price": dict(intro=("frost", [(150, 220, 255), (10, 20, 30)], {"zeit_d": .92}, 1),
                      refrain=[(.6, "flashfade", [WEISS, (150, 220, 255)], {"abkl": 4}, 1),
                               (None, "chasefarbe", [(150, 220, 255), (220, 16, 40)], {"v": 30, "len": 26, "akz": 4}, 1)]),
    "t10_humphries": dict(intro=("karten", [WEISS, (10, 25, 60)], {"zeit_per": 5 / 6}, .9),
                          refrain=[(None, "chasefarbe", [(30, 91, 220), WEISS], {"v": 35, "len": 20, "akz": 6}, 1)]),
    "t10_clayton": dict(intro=("neonruhig", [(220, 20, 50), (0, 180, 80), WEISS], {"zeit_d": 1}, 1),
                        refrain=[(None, "wales", [(220, 20, 50), (0, 180, 80), WEISS], {}, 1)]),
    "t10_mvg": dict(intro=("scanner", [(124, 255, 79), (2, 12, 2)], {"v": 1.4, "w": 7}, 1),
                    refrain=[(None, "beat", [(124, 255, 79), (30, 110, 20)], {"per": .48}, 1)]),
    "t10_smith": dict(intro=("scanner", [(255, 20, 20), (4, 0, 0)], {"v": 3, "w": 10}, 1),
                      refrain=[(None, "scanner", [(255, 20, 20), (200, 200, 200)], {"v": 4, "w": 12}, 1)]),
    "t10_wade": dict(intro=("twinkle", [(220, 228, 240), (20, 35, 90)], {}, .8),
                     refrain=[(.5, "flashfade", [WEISS, (20, 35, 100)], {"abkl": 5}, 1),
                              (None, "takt", [(20, 38, 110), (225, 232, 245)], {"per": .45, "schritt": 6, "len": 18, "blk": 2}, 1)]),
    "t10_aspinall": dict(intro=("augen", [(255, 30, 40), (255, 60, 60), (4, 8, 30)], {}, 1),
                         refrain=[(None, "chasefarbe", [(230, 20, 35), (40, 80, 210)], {"v": 60, "len": 34, "akz": 3}, 1)]),
    "t10_bunting": dict(intro=("laserpunkt", [(255, 30, 30), (40, 0, 0)], {}, 1),
                        refrain=[(.5, "flashfade", [WEISS, (227, 16, 30)], {"abkl": 5}, 1),
                                 (None, "goldglitzer", [(227, 16, 30), (220, 230, 240)], {}, 1)]),
    "xmas": dict(intro=("breathe", [ROT], {"per": 2.4, "min": .4}, 1),
                 refrain=[(None, "chasefarbe", [ROT, TANNE], {"v": 40, "len": 20, "akz": 8}, 1)]),
    "xmas_spieler": dict(intro=("breathe", [(215, 38, 61)], {"per": 2.4, "min": .4}, 1),
                         refrain=[(None, "chasefarbe", [(215, 38, 61), (244, 201, 93)], {"v": 50, "len": 20, "akz": 5}, 1)]),
}
WALKON_STANDARD = dict(intro=("breathe", [GRUEN], {"per": 2.6, "min": .3}, 1),
                       refrain=[(None, "chasefarbe", [GRUEN, WEISS], {"v": 60, "len": 24, "akz": 4}, 1)])


class Licht:
    def __init__(self, app):
        self.app = app
        self.status = "aus"
        self._sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self._programm = None        # (startzeit, phasen) fuer ein kurzes Ereignis
        self._effekt_id = None
        self._wo = None              # Walk-on-Zustand
        self._eingeschaltet = 0
        threading.Thread(target=self._schleife, daemon=True).start()

    # ---------------------------------------------------------------- Einstellungen
    def cfg(self):
        c = self.app.einstellungen.get("licht") or {}
        return dict(an=bool(c.get("an")), ip=(c.get("ip") or "").strip(), hell=int(c.get("hell") or 160))

    def uebersicht(self):
        c = self.cfg()
        return dict(an=c["an"], ip=c["ip"], hell=c["hell"], status=self.status)

    def _host(self):
        return self.cfg()["ip"].split(":")[0]

    def _http(self, pfad, daten=None, timeout=2.0):
        url = "http://%s%s" % (self.cfg()["ip"], pfad)
        req = urllib.request.Request(url) if daten is None else urllib.request.Request(
            url, data=json.dumps(daten).encode(), method="POST", headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read().decode() or "{}")

    def verbinden(self):
        """Controller einschalten und volle Helligkeit setzen (die Helligkeit regelt die App selbst)."""
        try:
            self._http("/json/state", {"on": True, "bri": 255})
            self.status = "verbunden"
            self._eingeschaltet = time.time()
            return True
        except Exception as e:
            print("Licht: keine Verbindung zu WLED:", e)
            self.status = "keine Verbindung"
            return False

    def testen(self):
        if self.verbinden():
            self._programm = (time.time(), [(4, "rainbow", [GRUEN], {"v": 180}, 1)])
            return True
        return False

    # ---------------------------------------------------------------- Zustand -> Bild
    def _spielfarbe(self):
        return SPIEL_FARBE

    def _menuefarbe(self):
        """Wie das Farbthema der App: Karriere-Menue in der Turnierfarbe, sonst das eingestellte Thema
        (mit "automatisch": WM/Pairs Gold, Liga Lila)."""
        a = self.app
        b = a.bildschirm
        if b == "karriere":
            d = a._design()
            if d in TURNIER_FARBE:
                return TURNIER_FARBE[d]
        e = a.einstellungen or {}
        thema = e.get("thema") or "klassik"
        if e.get("auto_thema") is not False:
            if getattr(a, "wm_match", None) or getattr(a, "pairs_match", None) or b in ("wm", "wm_setup", "pairs", "pairs_setup"):
                thema = "gold"
            elif getattr(a, "liga_match", None) or b in ("liga", "liga_setup"):
                thema = "lila"
        return THEMA_FARBE.get(thema, GRUEN)

    def _grund(self, t):
        a = self.app
        if a._design() == "xmas":
            return mal_liste(fx_chase(t, [ROT, TANNE], {"v": 12, "len": 10}), .45)
        if a.match is not None and a.bildschirm in ("spiel", "ende"):
            return [mal(SPIEL_FARBE, .28)] * N
        return [mal(self._menuefarbe(), .32)] * N

    def _phasen_bild(self, phasen, t, ende_offen=False):
        """Bild aus einer Phasenliste; gibt None zurueck, wenn das Programm vorbei ist."""
        acc = 0.0
        for i, (dauer, fx, farben, o, hell) in enumerate(phasen):
            letzte = i == len(phasen) - 1
            if dauer is None or t < acc + dauer or (letzte and ende_offen):
                farben = [self._spielfarbe_dim() if c is SPIEL else c for c in farben]
                return mal_liste(FX[fx](t - acc, farben, o), hell)
            acc += dauer
        return None

    def _spielfarbe_dim(self):
        return mal(self._spielfarbe(), .28)

    def _walkon_bild(self, w, jetzt):
        st = self._wo
        if st is None or st["nr"] != w.get("nr"):
            st = self._wo = dict(nr=w.get("nr"), laeuft=None, refrain=None, blitze=None, blitze_ab=None)
        if w.get("laeuft") and st["laeuft"] is None:
            st["laeuft"] = jetzt
        if w.get("refrain") and st["refrain"] is None:
            st["refrain"] = jetzt
        if w.get("blitze") and st["blitze"] is None:
            st["blitze"], st["blitze_ab"] = list(w["blitze"]), jetzt
        prog = WALKONS.get(w.get("thema") or "", WALKON_STANDARD)
        if st["laeuft"] is None:
            return [SCHWARZ] * N                               # Halle dunkel, bis die Musik laeuft
        if st["refrain"] is None:
            t = jetzt - st["laeuft"]
            intro = 1.2 + max(3.0, float(w.get("mc_dauer") or 6)) - .4
            fx, farben, o, hell = prog["intro"]
            o = dict(o)
            if "zeit_d" in o:
                o["d"] = intro * o.pop("zeit_d")
            if "zeit_per" in o:
                o["per"] = intro * o.pop("zeit_per") / 5
            if fx == "donner":
                ab = st["blitze_ab"]
                o["hits"] = [h + (ab - st["laeuft"]) for h in (st["blitze"] or [])] if ab else []
            cd = prog.get("countdown")
            if cd and t >= intro - 2.2:
                return mal_liste(FX[cd[0]](t - (intro - 2.2), cd[1], cd[2]), cd[3])
            return mal_liste(FX[fx](t, farben, o), hell)
        return self._phasen_bild(prog["refrain"], jetzt - st["refrain"], ende_offen=True)

    def _ereignis(self, e):
        typ = e.get("typ")
        if typ in ("leg", "set"):
            typ = "bigfish" if e.get("big_fish") else "leg"
        elif typ == "match" and e.get("neun"):
            typ = "neun"
        elif typ == "match" and e.get("big_fish"):
            typ = "match"
        if typ in EREIGNISSE:
            self._programm = (time.time(), EREIGNISSE[typ])

    def bild(self, jetzt):
        a = self.app
        w = a.walkon
        if w and w.get("nr"):
            return self._walkon_bild(w, jetzt)
        self._wo = None
        e = a.effekt
        if e and e.get("id") and e["id"] != self._effekt_id:
            self._effekt_id = e["id"]
            if jetzt - float(e["id"]) < 3:
                self._ereignis(e)
        if self._programm:
            b = self._phasen_bild(self._programm[1], jetzt - self._programm[0])
            if b is not None:
                return b
            self._programm = None
        return self._grund(jetzt)

    # ---------------------------------------------------------------- Senden
    def _senden(self, farben):
        hell = self.cfg()["hell"] / 255
        daten = bytearray([2, 2])            # DRGB, nach 2 s ohne Daten zurueck zum WLED-eigenen Licht
        for c in farben:
            daten += bytes(max(0, min(255, int(v * hell))) for v in c)
        self._sock.sendto(bytes(daten), (self._host(), 21324))

    def _schleife(self):
        naechst = time.time()
        while True:
            naechst += 1 / FPS
            time.sleep(max(0, naechst - time.time()))
            if time.time() - naechst > 1:
                naechst = time.time()
            try:
                if not self.cfg()["an"] or not self.cfg()["ip"]:
                    continue
                if time.time() - self._eingeschaltet > 60:     # regelmaessig pruefen, ob der Controller da ist
                    self._eingeschaltet = time.time()
                    threading.Thread(target=self.verbinden, daemon=True).start()
                self._senden(self.bild(time.time()))
            except Exception as e:
                self.status = "keine Verbindung"
                print("Licht:", e)
                time.sleep(1)


def mal_liste(farben, k):
    return [mal(c, k) for c in farben] if k != 1 else farben
