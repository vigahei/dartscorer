"""Spiellogik X01: Ein-/Ausstieg pro Spieler, Legs/Sets, Statistiken."""
import copy
import time

ORDER = [20, 1, 18, 4, 13, 6, 10, 15, 2, 17, 3, 19, 7, 16, 8, 11, 14, 9, 12, 5]


def dart(label, ring=None):
    """Bezeichnung -> Dart-Dict. Erlaubt: T20, D16, S5/5, 25, BULL/50, 0/MISS."""
    t = str(label).strip().upper()
    if t in ("BULL", "50", "DB", "D25"):
        return dict(label="BULL", wert=50, mult=2, seg=25, ring="bull")
    if t in ("25", "SB", "S25"):
        return dict(label="25", wert=25, mult=1, seg=25, ring="25")
    if t in ("0", "MISS", ""):
        return dict(label="0", wert=0, mult=0, seg=0, ring="miss")
    m = 1
    if t[0] in "SDT":
        m = {"S": 1, "D": 2, "T": 3}[t[0]]
        t = t[1:]
    if not t.isdigit() or not 1 <= int(t) <= 20:
        return None
    s = int(t)
    name = {1: "", 2: "D", 3: "T"}[m] + str(s)
    r = ring or {1: "aussen", 2: "double", 3: "triple"}[m]
    return dict(label=name, wert=m * s, mult=m, seg=s, ring=r)


def bild_id(pfad):
    """Kurzer Schluessel fuers Kamerabild eines Darts ("2026-12-10/203031_dart053_D20"), fuer /api/dartbild."""
    if not pfad:
        return None
    import os
    return os.path.basename(os.path.dirname(pfad)) + "/" + os.path.basename(pfad)[:-4]


def ist_double(d):
    return d["mult"] == 2


def ist_master(d):
    return d["mult"] in (2, 3)


# ------------------------------------------------------------------ Checkout-Wege
_ALLE = []
for _s in range(20, 0, -1):
    _ALLE += [("T%d" % _s, 3 * _s, 3), ("D%d" % _s, 2 * _s, 2), (str(_s), _s, 1)]
_ALLE += [("BULL", 50, 2), ("25", 25, 1)]
_PREF = [20, 16, 18, 12, 10, 8, 14, 6, 4, 2, 19, 17, 15, 13, 11, 9, 7, 5, 3, 1]
_DOUBLES = [("D%d" % s, 2 * s, 2) for s in _PREF] + [("BULL", 50, 2)]
_ABST = sorted(_ALLE, key=lambda x: -x[1])


from functools import lru_cache


def _setup_strafe(w):
    """Wie 'normal' ist ein Vorbereitungsdart? Kleiner = typischer Profi-Weg."""
    name = w[0]
    if name.startswith("T"):
        return {20: 0, 19: 1, 18: 2, 17: 3}.get(int(name[1:]), 5)
    if name == "25":
        return 6
    if name == "BULL":
        return 8
    if name.startswith("D"):
        return 7
    return 2


_DOPPEL_STRAFE = {"D20": 0, "D16": 0, "D18": 1, "D12": 2, "D10": 2, "D8": 2, "D14": 3, "D6": 3, "BULL": 4,
                  "D4": 4, "D2": 8, "D1": 9}


def _doppel_strafe(name):
    return _DOPPEL_STRAFE.get(name, 6)


def checkout(rest, darts=3, out="double", ohne=None):
    """Bester Checkout-Weg; mit 'ohne' (Menge von Doppeln) laesst sich ein Alternativweg suchen."""
    return _checkout(rest, darts, out, frozenset(ohne or ()))


def checkout_bevorzugt(rest, darts=3, out="double", liebling=None):
    """Checkout-Weg; trifft der Spieler ein Doppel deutlich besser, wird der Weg darueber gebaut, sofern er
    nicht mehr Darts braucht. Gibt (weg, ueber_liebling) zurueck."""
    weg = checkout(rest, darts, out)
    if not weg or out != "double" or not liebling or weg[-1] == liebling:
        return weg, False
    andere = {d[0] for d in _DOUBLES if d[0] != liebling}
    alt = checkout(rest, darts, out, ohne=andere)
    if alt and len(alt) <= len(weg) and sum(_setup_strafe(next(x for x in _ALLE if x[0] == a)) for a in alt[:-1]) <= \
            sum(_setup_strafe(next(x for x in _ALLE if x[0] == a)) for a in weg[:-1]) + 3:
        return alt, True
    return weg, False


@lru_cache(maxsize=4096)
def _checkout(rest, darts, out, ohne):
    if rest < 1 or rest > 180:
        return None
    if out == "straight":
        enden = _ABST
    elif out == "master":
        enden = _DOUBLES + [x for x in _ABST if x[2] == 3]
    else:
        enden = _DOUBLES
    if out != "straight" and rest == 1:
        return None
    enden = [e for e in enden if e[0] not in ohne]
    rang = {e[0]: k for k, e in enumerate(enden)}
    for e in enden:
        if e[1] == rest:
            return [e[0]]
    bester = None
    if darts >= 2:
        for e in enden:
            for a in _ABST:
                if a[1] + e[1] == rest:
                    wert = (_setup_strafe(a) + _doppel_strafe(e[0]), rang[e[0]])
                    if bester is None or wert < bester[0]:
                        bester = (wert, [a[0], e[0]])
        if bester:
            return bester[1]
    if darts >= 3:
        for e in enden:
            for a in _ABST:
                for b in _ABST:
                    if a[1] + b[1] + e[1] == rest and a[1] >= b[1]:
                        wert = (_setup_strafe(a) + _setup_strafe(b) + _doppel_strafe(e[0]), rang[e[0]])
                        if bester is None or wert < bester[0]:
                            bester = (wert, [a[0], b[0], e[0]])
        if bester:
            return bester[1]
    return None


# ------------------------------------------------------------------ Match
class Match:
    tiebreak, tb_sudden = None, True          # Standardwerte (auch fuer alte gespeicherte Spielstaende)
    _letztes_leg = None                       # das zuletzt beendete Leg (zum Korrigieren nach Leg-/Matchende)
    team = None                               # Doppel: dict(mitglieder=[[..],[..]], idx=[0,0], stats=[[..],[..]])
    WERFER_FELDER = ("bot", "bot_avg", "profil", "form", "lieblingsdoppel", "spitzname", "land")

    def __init__(self, spieler, start=501, fmt="best", einheit="legs", anzahl=5, legs_pro_set=3,
                 tiebreak=None, tb_sudden=True, teams=None):
        self.spieler = [dict(name=p.get("name") or f"Spieler {i + 1}", inn=p.get("inn", "straight"),
                             out=p.get("out", "double"), bot=int(p["bot"]) if p.get("bot") else None,
                             bot_avg=float(p["bot_avg"]) if p.get("bot_avg") else None,
                             spitzname=(p.get("spitzname") or "").strip(), land=p.get("land") or "",
                             start=int(p.get("start") or start), profil=p.get("profil"), form=p.get("form"),
                             lieblingsdoppel=p.get("lieblingsdoppel"), schatten=p.get("schatten"))
                        for i, p in enumerate(spieler)]
        self.gespielte_legs = [[] for _ in spieler]   # pro Spieler die Aufnahmen jedes Legs (fuer das Schattenduell)
        self.start, self.fmt, self.einheit = int(start), fmt, einheit
        self.anzahl, self.lps = int(anzahl), int(legs_pro_set)
        # Tiebreak: None | "letzter" (nur im entscheidenden Satz) | "match" (in jedem Satz)
        # -> ein Satz/Leg-Match ist erst mit 2 Legs Vorsprung gewonnen; tb_sudden: bei Gleichstand nach
        #    2 Extra-Legs entscheidet das naechste Leg
        self.tiebreak, self.tb_sudden = (tiebreak if tiebreak in ("letzter", "match") else None), bool(tb_sudden)
        n = len(self.spieler)
        self.sets = [0] * n
        self.legs = [0] * n           # Legs im aktuellen Set (bzw. gesamt bei Legs-Modus)
        self.legs_gesamt = [0] * n
        self.stats = [self._leere_stats() for _ in range(n)]
        self.leg_nr, self.set_nr = 1, 1
        self.leg_starter = 0
        self.set_starter = 0
        self.sieger = None
        self.overlay = None           # dict fuer den Game-Shot-Moment
        self.verlauf = []             # letzte Aufnahmen (Name, Punkte) fuer die Laufleiste
        self.serie = [0] * len(self.spieler)   # verlorene Legs in Folge (macht Profis nervoes)
        if teams:
            # Doppel: spieler = die Teams (gemeinsamer Rest), teams = je 2 Mitglieder, die abwechselnd werfen
            mitgl = [[dict(name=p.get("name") or "Spieler", bot=int(p["bot"]) if p.get("bot") else None,
                           bot_avg=float(p["bot_avg"]) if p.get("bot_avg") else None, profil=p.get("profil"),
                           form=p.get("form"), lieblingsdoppel=p.get("lieblingsdoppel"),
                           spitzname=(p.get("spitzname") or "").strip(), land=p.get("land") or "")
                      for p in t] for t in teams]
            self.team = dict(mitglieder=mitgl, idx=[0] * n, stats=[[self._leere_stats() for _ in t] for t in mitgl])
            for t in range(n):
                self._werfer_setzen(t)
        self._neues_leg(self.leg_starter)

    def _werfer_setzen(self, t):
        """Doppel: die Eigenschaften des Mitglieds, das als naechstes fuer Team t wirft, ins Team uebernehmen."""
        w = self.team["mitglieder"][t][self.team["idx"][t]]
        for k in self.WERFER_FELDER:
            self.spieler[t][k] = w.get(k)
        self.spieler[t]["werfer"] = w["name"]

    def werfer_name(self, i):
        return self.spieler[i].get("werfer") or self.spieler[i]["name"]

    # ---------------------------------------------- Hilfen
    def ziel(self, anzahl):
        return anzahl // 2 + 1 if self.fmt == "best" else anzahl

    def _leere_stats(self):
        return dict(darts=0, punkte=0, f9_darts=0, f9_punkte=0, hoechste=0, n180=0, n140=0, n100=0, n60=0,
                    darts_auf_doppel=0, checkouts=0, hoechstes_finish=0, bestes_leg=None, triples=0,
                    visits=0, heat={}, doppel={})

    def _neues_leg(self, starter):
        n = len(self.spieler)
        self.rest = [p["start"] for p in self.spieler]
        self._historie = []           # Aufnahmen dieses Legs (fuer Rueckgaengig ueber Aufnahmen hinaus)
        self.drin = [p["inn"] == "straight" for p in self.spieler]
        self.leg_visits = [[] for _ in range(n)]
        self.leg_aufnahmen = [[] for _ in range(n)]
        self.leg_darts = [0] * n
        self.dran = starter
        self.beginner = starter
        self.aufnahme = []
        self.ergebnis = self._auswerten()

    # ---------------------------------------------- Aufnahme auswerten
    def _auswerten(self):
        """Wertet die aktuelle Aufnahme aus, ohne den Zustand zu aendern."""
        p = self.spieler[self.dran]
        rest, drin = self.rest[self.dran], self.drin[self.dran]
        punkte, bust, gewonnen, auf_doppel, doppel_ziele = 0, False, False, 0, []
        for d in self.aufnahme:
            # Darts aufs Doppel: Rest ist mit einem Doppel checkbar
            if drin and p["out"] != "straight" and (rest == 50 or (rest <= 40 and rest % 2 == 0)):
                auf_doppel += 1
                doppel_ziele.append("BULL" if rest == 50 else "D%d" % (rest // 2))
            wert = d["wert"]
            if not drin:
                if (p["inn"] == "double" and ist_double(d)) or (p["inn"] == "master" and ist_master(d)):
                    drin = True
                else:
                    wert = 0
            r = rest - wert
            if p["out"] == "straight":
                ungueltig = r < 0
                fertig = r == 0
            elif p["out"] == "master":
                ungueltig = r < 0 or r == 1 or (r == 0 and not ist_master(d))
                fertig = r == 0 and not ungueltig
            else:
                ungueltig = r < 0 or r == 1 or (r == 0 and not ist_double(d))
                fertig = r == 0 and not ungueltig
            if ungueltig:
                bust = True
                break
            rest, punkte = r, punkte + wert
            if fertig:
                gewonnen = True
                break
        return dict(punkte=0 if bust else punkte, rest=self.rest[self.dran] if bust else rest,
                    bust=bust, gewonnen=gewonnen, drin=drin, auf_doppel=auf_doppel, doppel_ziele=doppel_ziele)

    def bot_am_zug(self):
        sp = self.spieler[self.dran]
        return self.sieger is None and (sp["bot"] is not None or sp["bot_avg"] is not None)

    def aufnahme_fertig(self):
        e = self.ergebnis
        return len(self.aufnahme) >= 3 or e["bust"] or e["gewonnen"]

    def aktueller_rest(self):
        return self.ergebnis["rest"]

    # ---------------------------------------------- Aktionen
    def wurf(self, d):
        if self.sieger is not None or self.aufnahme_fertig() or d is None:
            return False
        self.aufnahme.append(d)
        self.ergebnis = self._auswerten()
        return True

    def ersetzen(self, i, d):
        if d is None or not 0 <= i < len(self.aufnahme):
            return False
        neu = self.aufnahme[:i] + [d] + self.aufnahme[i + 1:]
        self.aufnahme = neu
        self.ergebnis = self._auswerten()
        # nach Bust/Checkout duerfen keine weiteren Darts zaehlen
        while len(self.aufnahme) > 1 and self._ende_vor_letztem():
            self.aufnahme.pop()
            self.ergebnis = self._auswerten()
        return True

    def _ende_vor_letztem(self):
        voll = self.aufnahme
        self.aufnahme = voll[:-1]
        e = self._auswerten()
        self.aufnahme = voll
        return e["bust"] or e["gewonnen"]

    def loeschen(self):
        if self.aufnahme:
            self.aufnahme.pop()
            self.ergebnis = self._auswerten()
            return True
        return False

    def _schnappschuss(self):
        h, ll = self._historie, self._letztes_leg
        self._historie = self._letztes_leg = None
        kopie = copy.deepcopy(self.__dict__)
        self._historie, self._letztes_leg = h, ll
        return kopie

    def abschliessen(self, _ohne_historie=False):
        eintrag = None
        if not _ohne_historie and self.sieger is None:
            eintrag = dict(zustand=self._schnappschuss(), spieler=self.dran, werfer=self.werfer_name(self.dran))
        h_vorher = self._historie
        ergebnis = self._abschliessen()
        if eintrag is not None and ergebnis is not None:
            # Leg (oder Match) gewonnen: das ganze Leg merken, damit es sich nachtraeglich korrigieren laesst
            darts = [dict(d) for d in self._letzte_aufnahme]
            eintrag.update(darts=darts, punkte=sum(d["wert"] for d in darts), bust=False, rest=0)
            self._letztes_leg = dict(historie=list(h_vorher or []) + [eintrag], leg_nr=eintrag["zustand"]["leg_nr"],
                                     set_nr=eintrag["zustand"].get("set_nr", 1),
                                     sieger=eintrag.get("werfer") or self.spieler[eintrag["spieler"]]["name"])
        if eintrag is not None and ergebnis is None:
            letzte = self.leg_visits[eintrag["spieler"]][-1] if self.leg_visits[eintrag["spieler"]] else None
            eintrag.update(darts=[dict(d) for d in self._letzte_aufnahme], punkte=letzte["punkte"] if letzte else 0,
                           bust=letzte["bust"] if letzte else False, rest=self.rest[eintrag["spieler"]])
            self._historie.append(eintrag)
        return ergebnis

    def aufnahme_korrigieren(self, k, neue):
        """Aufnahme k dieses Legs durch neue Darts ersetzen und alles danach neu berechnen."""
        if not 0 <= k < len(self._historie) or not neue:
            return False
        eintraege = self._historie[k:]
        laufend = [dict(d) for d in self.aufnahme]
        laufend_spieler = self.dran
        alte_historie = self._historie[:k]
        self.__dict__.update(copy.deepcopy(eintraege[0]["zustand"]))
        self._historie = alte_historie
        self.aufnahme = []
        self.ergebnis = self._auswerten()
        for j, e in enumerate(eintraege):
            if self.sieger is not None or self.dran != e["spieler"]:
                break
            for d in (neue if j == 0 else e["darts"]):
                if not self.aufnahme_fertig():
                    self.wurf(dict(d))
            if self.abschliessen() is not None:
                return True
        if self.sieger is None and self.dran == laufend_spieler:
            for d in laufend:
                if not self.aufnahme_fertig():
                    self.wurf(d)
        return True

    def vorleg_korrigieren(self, k, neue):
        """Aufnahme k des zuletzt beendeten Legs ersetzen: das Leg wird wieder geoeffnet und neu
        durchgespielt, alles danach (das angefangene neue Leg) verworfen. Gibt True zurueck, wenn es geklappt hat."""
        L = self._letztes_leg
        if not L or not 0 <= k < len(L["historie"]) or not neue:
            return False
        eintraege = L["historie"]
        self.__dict__.update(copy.deepcopy(eintraege[k]["zustand"]))
        self._historie = eintraege[:k]
        self._letztes_leg = None
        self.aufnahme = []
        self.ergebnis = self._auswerten()
        for j, e in enumerate(eintraege[k:]):
            if self.sieger is not None or self.dran != e["spieler"]:
                break
            for d in (neue if j == 0 else e["darts"]):
                if not self.aufnahme_fertig():
                    self.wurf(dict(d))
            if self.abschliessen() is not None:
                break
        return True

    def _verlauf_eintrag(self, k, e):
        sp = e["spieler"]
        return dict(index=k, name=e.get("werfer") or self.spieler[sp]["name"], spieler=sp, out=self.spieler[sp]["out"],
                    darts=[d["label"] for d in e["darts"]], pos=[d.get("pos") for d in e["darts"]],
                    unsicher=[d.get("unsicher") for d in e["darts"]], alt=[d.get("alt") for d in e["darts"]],
                    bilder=[bild_id(d.get("bild")) for d in e["darts"]],
                    punkte=e["punkte"], bust=e["bust"], rest=e["rest"], rest_vorher=e["zustand"]["rest"][sp])

    def vorleg_info(self):
        L = self._letztes_leg
        if not L:
            return None
        return dict(leg_nr=L["leg_nr"], set_nr=L["set_nr"], sieger=L["sieger"],
                    verlauf=[self._verlauf_eintrag(k, e) for k, e in enumerate(L["historie"])])

    def verlauf_leg(self):
        return [self._verlauf_eintrag(k, e) for k, e in enumerate(self._historie or [])]

    def _abschliessen(self):
        """Aufnahme beenden (Darts gezogen). Fehlende Darts zaehlen als daneben.
        Gibt zurueck: None | 'leg' | 'set' | 'match'"""
        if self.sieger is not None:
            return None
        while len(self.aufnahme) < 3 and not (self.ergebnis["bust"] or self.ergebnis["gewonnen"]):
            self.aufnahme.append(dart("0"))
            self.ergebnis = self._auswerten()
        e, i = self.ergebnis, self.dran
        self._letzte_aufnahme = [dict(d) for d in self.aufnahme]
        if self.team:
            ti = self.team["idx"][i]
            vorher = {k: v for k, v in self.stats[i].items() if isinstance(v, (int, float)) and v is not None}
            werfer = self.werfer_name(i)
            ergebnis = self._aufnahme_buchen(e, i)
            mst = self.team["stats"][i][ti]
            for k, v in vorher.items():
                if isinstance(self.stats[i].get(k), (int, float)) and k not in ("hoechste", "hoechstes_finish", "bestes_leg"):
                    mst[k] += self.stats[i][k] - v
            mst["hoechste"] = max(mst["hoechste"], e["punkte"])
            if e["gewonnen"]:
                mst["hoechstes_finish"] = max(mst["hoechstes_finish"], e["punkte"])
            if self.verlauf and not ergebnis:
                self.verlauf[-1]["name"] = werfer
            elif ergebnis and self.overlay:
                self.overlay["name"], self.overlay["team"] = werfer, self.spieler[i]["name"]
            self.team["idx"][i] = (ti + 1) % len(self.team["mitglieder"][i])
            for t in range(len(self.spieler)):
                self._werfer_setzen(t)
            return ergebnis
        return self._aufnahme_buchen(e, i)

    def _aufnahme_buchen(self, e, i):
        st = self.stats[i]
        nd = len(self.aufnahme)
        st["darts"] += nd
        st["punkte"] += e["punkte"]
        st["visits"] += 1
        if len(self.leg_visits[i]) < 3:
            st["f9_darts"] += nd
            st["f9_punkte"] += e["punkte"]
        st["hoechste"] = max(st["hoechste"], e["punkte"])
        for k, g in (("n180", 180), ("n140", 140), ("n100", 100), ("n60", 60)):
            if e["punkte"] >= g:
                st[k] += 1
                break
        st["darts_auf_doppel"] += e["auf_doppel"]
        for j, z in enumerate(e["doppel_ziele"]):
            dd = st["doppel"].setdefault(z, [0, 0])
            dd[1] += 1
            if e["gewonnen"] and j == len(e["doppel_ziele"]) - 1:
                dd[0] += 1
        for d in self.aufnahme:
            if d["mult"] == 3:
                st["triples"] += 1
            key = "%s:%s" % (d["seg"], d["ring"])
            st["heat"][key] = st["heat"].get(key, 0) + 1
        self.leg_visits[i].append(dict(punkte=e["punkte"], darts=nd, bust=e["bust"]))
        if getattr(self, "leg_aufnahmen", None) is not None:
            self.leg_aufnahmen[i].append([d["label"] for d in self.aufnahme])
        self.verlauf.append(dict(name=self.werfer_name(i), punkte=e["punkte"], bust=e["bust"]))
        self.verlauf = self.verlauf[-12:]
        self.leg_darts[i] += nd
        self.rest[i] = e["rest"]
        self.drin[i] = e["drin"]
        ergebnis = None
        if e["gewonnen"]:
            st["checkouts"] += 1
            if e["punkte"] >= st["hoechstes_finish"]:
                st["finish_weg"] = [d["label"] for d in self.aufnahme]
            st["hoechstes_finish"] = max(st["hoechstes_finish"], e["punkte"])
            if st["bestes_leg"] is None or self.leg_darts[i] < st["bestes_leg"]:
                st["bestes_leg"] = self.leg_darts[i]
            ergebnis = self._leg_gewonnen(i, e["punkte"], [d["label"] for d in self.aufnahme])
        else:
            self.dran = (self.dran + 1) % len(self.spieler)
            self.aufnahme = []
            self.ergebnis = self._auswerten()
        return ergebnis

    # ---------------------------------------------- Tiebreak
    def _legs_ziel(self):
        return self.lps if self.einheit == "sets" else self.ziel(self.anzahl)

    def tiebreak_aktiv(self):
        """Gilt im laufenden Satz (bzw. im Legs-Match) die 2-Legs-Vorsprung-Regel?"""
        if not self.tiebreak:
            return False
        if self.einheit != "sets" or self.tiebreak == "match":
            return True
        z = self.ziel(self.anzahl)
        return len(self.spieler) == 2 and all(x == z - 1 for x in self.sets)     # entscheidender Satz

    def _satz_gewonnen(self, i, legs):
        """Haette Spieler i mit diesen Legs den Satz (bzw. das Legs-Match) gewonnen?"""
        z = self._legs_ziel()
        if legs[i] < z:
            return False
        if not self.tiebreak_aktiv():
            return True
        andere = max((l for j, l in enumerate(legs) if j != i), default=0)
        if legs[i] - andere >= 2:
            return True
        return self.tb_sudden and legs[i] >= z + 3        # Gleichstand bei z+2 : z+2 -> naechstes Leg entscheidet

    def tiebreak_info(self):
        if not self.tiebreak_aktiv() or self.sieger is not None:
            return None
        z = self._legs_ziel()
        if min(self.legs) < z - 1 and max(self.legs) < z:
            return None
        sudden = self.tb_sudden and len(set(self.legs)) == 1 and self.legs[0] >= z + 2
        return dict(sudden=sudden, entscheidend=self.einheit != "sets" or all(x == self.ziel(self.anzahl) - 1 for x in self.sets))

    def _leg_gewonnen(self, i, finish, weg):
        if getattr(self, "leg_aufnahmen", None) is not None and getattr(self, "gespielte_legs", None) is not None:
            for j, auf in enumerate(self.leg_aufnahmen):
                if auf:
                    self.gespielte_legs[j].append(dict(aufnahmen=[list(a) for a in auf], gecheckt=j == i,
                                                       start=self.spieler[j]["start"]))
        self.serie = [0 if j == i else s + 1 for j, s in enumerate(self.serie)]
        self.legs[i] += 1
        self.legs_gesamt[i] += 1
        typ = "leg"
        if self.einheit == "sets":
            if self._satz_gewonnen(i, self.legs):
                self.sets[i] += 1
                typ = "set"
                if self.sets[i] >= self.ziel(self.anzahl):
                    typ = "match"
        elif self._satz_gewonnen(i, self.legs):
            typ = "match"
        self.overlay = dict(id=time.time(), typ=typ, name=self.spieler[i]["name"], finish=finish, weg=weg,
                            stand=self.stand_text())
        if self.spieler[i]["start"] == 501 and self.spieler[i]["inn"] == "straight" and self.leg_darts[i] == 9:
            darts = [d["label"] for e in (self._historie or []) if e.get("spieler") == i for d in e.get("darts", [])]
            self.overlay["neun_darts"] = (darts + list(weg))[-9:]       # perfektes Leg
        if typ == "match":
            self.sieger = i
            self.aufnahme = []
            return typ
        n = len(self.spieler)
        if typ == "set":
            self.legs = [0] * n
            self.set_nr += 1
            self.set_starter = (self.set_starter + 1) % n
            self.leg_starter = self.set_starter
        else:
            self.leg_starter = (self.leg_starter + 1) % n
        self.leg_nr += 1
        self._neues_leg(self.leg_starter)
        return typ

    # ---------------------------------------------- Anzeige
    def stand_text(self):
        if self.einheit == "sets":
            return " : ".join(str(s) for s in self.sets) + " Sets · " + " : ".join(str(l) for l in self.legs) + " Legs"
        return " : ".join(str(l) for l in self.legs) + " Legs"

    def format_text(self):
        f = "Best of" if self.fmt == "best" else "First to"
        t = "%d · %s %d %s" % (self.start, f, self.anzahl, "Sets" if self.einheit == "sets" else "Legs")
        if self.einheit == "sets":
            t += " · %d Legs pro Set" % self.lps
        if self.tiebreak:
            t += " · Tiebreak"
        return t

    def kennzahlen(self, i):
        return self._kennzahlen(self.stats[i])

    @staticmethod
    def _kennzahlen(st):
        avg = 3 * st["punkte"] / st["darts"] if st["darts"] else 0.0
        f9 = 3 * st["f9_punkte"] / st["f9_darts"] if st["f9_darts"] else 0.0
        quote = 100 * st["checkouts"] / st["darts_auf_doppel"] if st["darts_auf_doppel"] else 0.0
        return dict(avg=round(avg, 2), f9=round(f9, 2), checkout_quote=round(quote, 1),
                    checkouts=st["checkouts"], darts_auf_doppel=st["darts_auf_doppel"],
                    hoechstes_finish=st["hoechstes_finish"], bestes_leg=st["bestes_leg"],
                    hoechste=st["hoechste"], n180=st["n180"], n140=st["n140"], n100=st["n100"], n60=st["n60"],
                    triple_quote=round(100 * st["triples"] / st["darts"], 1) if st["darts"] else 0.0,
                    darts=st["darts"], visits=st["visits"])

    def neun_darter(self, i):
        """Ist Spieler i (noch) auf 9-Darter-Kurs? Nur bei 501 Straight In, ab dem 3. Dart."""
        if self.spieler[i]["start"] != 501 or self.spieler[i]["inn"] != "straight" or self.sieger is not None:
            return False
        darts = self.leg_darts[i] + (len(self.aufnahme) if i == self.dran else 0)
        rest = self.aktueller_rest() if i == self.dran else self.rest[i]
        if i == self.dran and self.ergebnis["bust"]:
            return False
        if darts < 3 or darts >= 9 or rest < 2:
            return False
        uebrig = 9 - darts
        if uebrig <= 3:
            return checkout(rest, uebrig, self.spieler[i]["out"]) is not None
        return rest <= 60 * (uebrig - 3) + 170

    def matchdart(self, i):
        """Kann Spieler i mit einem Checkout jetzt das Match gewinnen?"""
        if i != self.dran or self.sieger is not None:
            return False
        legs = list(self.legs)
        legs[i] += 1
        if not self._satz_gewonnen(i, legs):
            return False
        return self.einheit != "sets" or self.sets[i] + 1 >= self.ziel(self.anzahl)

    def zustand(self):
        e = self.ergebnis
        p = self.spieler[self.dran]
        rest = self.aktueller_rest()
        uebrig = 3 - len(self.aufnahme)
        weg = None
        alt = None
        grund = None
        if self.sieger is None and e["drin"] and not e["bust"] and not e["gewonnen"] and uebrig > 0:
            lieb = p.get("lieblingsdoppel") or {}
            weg, ueber = checkout_bevorzugt(rest, uebrig, p["out"], lieb.get("doppel"))
            if ueber:
                grund = dict(doppel=lieb["doppel"], quote=lieb.get("quote"))
        spieler = []
        for i, sp in enumerate(self.spieler):
            k = self.kennzahlen(i)
            letzte = self.leg_visits[i][-1]["punkte"] if self.leg_visits[i] else None
            spieler.append(dict(name=sp["name"], inn=sp["inn"], out=sp["out"], bot=sp["bot"] or (True if sp["bot_avg"] else None),
                                bot_avg=sp["bot_avg"], spitzname=sp["spitzname"], land=sp["land"],
                                schatten=(sp.get("schatten") or {}).get("datum") if sp.get("schatten") else None,
                                handicap=max(p2["start"] for p2 in self.spieler) - sp["start"],
                                form=("heiß" if sp["form"] < 0.96 else "kalt" if sp["form"] > 1.04 else "normal") if sp.get("form") else None,
                                nervoes=self.serie[i] >= 3 and bool(sp.get("profil")),
                                neun=self.neun_darter(i),
                                neun_spannung=self.neun_darter(i) and i == self.dran and self.leg_darts[i] + len(self.aufnahme) >= 6,
                                matchdart=self.matchdart(i) and weg is not None and len(weg) == 1,
                                rest=rest if i == self.dran else self.rest[i],
                                sets=self.sets[i], legs=self.legs[i], legs_gesamt=self.legs_gesamt[i],
                                letzte=letzte, drin=e["drin"] if i == self.dran else self.drin[i], **k))
        return dict(spieler=spieler, dran=self.dran, format=self.format_text(), einheit=self.einheit,
                    leg_nr=self.leg_nr, set_nr=self.set_nr,
                    aufnahme=[d["label"] for d in self.aufnahme], summe=e["punkte"],
                    aufnahme_pos=[d.get("pos") for d in self.aufnahme],
                    aufnahme_unsicher=[d.get("unsicher") for d in self.aufnahme],
                    bust=e["bust"], gewonnen=e["gewonnen"], checkout=weg, checkout_alt=alt, checkout_grund=grund, overlay=self.overlay,
                    sieger=self.sieger, stand=self.stand_text(), beginner=self.beginner,
                    ziel_legs=self.lps if self.einheit == "sets" else self.ziel(self.anzahl),
                    ziel_sets=self.ziel(self.anzahl) if self.einheit == "sets" else None,
                    verlauf=self.verlauf[-8:], leg_verlauf=self.verlauf_leg(), tiebreak=self.tiebreak_info(), vorleg=self.vorleg_info(),
                    team=self.team_info())

    def team_info(self):
        if not self.team:
            return None
        aus = []
        for t, mitgl in enumerate(self.team["mitglieder"]):
            aus.append(dict(idx=self.team["idx"][t], mitglieder=[
                dict(name=w["name"], bot=bool(w["bot"] or w["bot_avg"]), **self._kennzahlen(self.team["stats"][t][k]))
                for k, w in enumerate(mitgl)]))
        # Wurfreihenfolge ab jetzt: Team dran, anderes Team, ... (je mit dem naechsten Mitglied)
        reihe, idx, dran = [], list(self.team["idx"]), self.dran
        for _ in range(4):
            reihe.append(self.team["mitglieder"][dran][idx[dran]]["name"])
            idx[dran] = (idx[dran] + 1) % len(self.team["mitglieder"][dran])
            dran = (dran + 1) % len(self.spieler)
        return dict(teams=aus, reihe=reihe)

    def statistik(self):
        aus = [dict(name=sp["name"], heat=self.stats[i]["heat"], doppel=self.stats[i]["doppel"],
                    legs=self.legs_gesamt[i], sets=self.sets[i], **self.kennzahlen(i))
               for i, sp in enumerate(self.spieler)]
        if self.team:
            for i, a in enumerate(aus):
                a["mitglieder"] = [dict(name=w["name"], **self._kennzahlen(self.team["stats"][i][k]))
                                   for k, w in enumerate(self.team["mitglieder"][i])]
        return aus
