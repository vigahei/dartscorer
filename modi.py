"""Weitere Spielmodi neben X01: Cricket, Around the Clock, Shanghai, Killer, Bob's 27 und 121.

Jeder Modus verhaelt sich nach aussen wie spiel.Match (wurf, ersetzen, loeschen, abschliessen, zustand …),
damit Kamera, Handy, Bot, Walk-ons, Ausbullen und Spielstand-Speichern unveraendert funktionieren.
Der Leg-Zustand liegt in self.ls (ein dict). Die laufende Aufnahme wird immer auf eine Kopie davon
angewendet (ergebnis["ls"]), erst "Darts gezogen" uebernimmt sie."""
import copy
import random
import time

from spiel import checkout, dart

CRICKET_FELDER = [20, 19, 18, 17, 16, 15, 25]

MODI = {
    "cricket": dict(titel="Cricket", min=1, legs=True,
                    text="Die Felder 15 bis 20 und Bull je dreimal treffen, dann sind sie zu. Triple zählt drei, Double "
                         "zwei. Wer ein Feld zu hat, das der Gegner noch offen hat, sammelt dort Punkte. Gewonnen hat, "
                         "wer alles zu hat und nicht weniger Punkte als der Gegner.",
                    tags=["1 bis 4 Spieler", "ca. 10 Min. pro Leg"]),
    "atc": dict(titel="Around the Clock", min=1, legs=True,
                text="Der Reihe nach 1 bis 20 treffen, zum Schluss Bull. Wer zuerst durch ist, gewinnt. "
                     "Mit „Springen“ zählt ein Double zwei Felder weiter und ein Triple drei.",
                tags=["Auch allein", "Training"]),
    "shanghai": dict(titel="Shanghai", min=1, legs=True,
                     text="Runde 1 zählt nur die 1, Runde 2 nur die 2 und so weiter. Single, Double und Triple zählen "
                          "einfach, doppelt und dreifach. Wer Single, Double und Triple der Zahl in einer Aufnahme trifft, "
                          "hat einen Shanghai und sofort gewonnen. Sonst gewinnt nach der letzten Runde die höchste Punktzahl.",
                     tags=["1 bis 8 Spieler", "7 oder 20 Runden"]),
    "killer": dict(titel="Killer", min=2, legs=True,
                   text="Jeder bekommt eine Zahl. Wer seine eigene Double trifft, wird Killer. Ein Killer nimmt anderen "
                        "mit deren Double ein Leben. Trifft ein Killer seine eigene Double, verliert er selbst eins. "
                        "Der Letzte gewinnt.",
                   tags=["3 bis 8 Spieler ideal", "Partyspiel"]),
    "bobs27": dict(titel="Bob's 27", min=1, legs=False,
                   text="Start mit 27 Punkten. Pro Runde ein Double, von D1 bis D20 und zum Schluss Bull. Jeder Treffer "
                        "bringt den Wert des Doubles, keine Treffer ziehen ihn ab. Unter 0 ist man raus.",
                   tags=["Doppeltraining", "Auch allein"]),
    "121": dict(titel="121", min=1, legs=False,
                text="Checkout-Training: 121 mit höchstens 9 Darts auschecken (Double Out). Geschafft, geht es eine Zahl "
                     "höher, sonst eine runter (nicht unter 121). Gewonnen hat, wer nach allen Versuchen am höchsten "
                     "ausgecheckt hat.",
                tags=["Checkout-Training", "Auch allein"]),
}


def _bull(d):
    return d["seg"] == 25


class Modusspiel:
    modus = "basis"

    def __init__(self, spieler, fmt="best", anzahl=1, optionen=None, seed=None):
        self.spieler = [dict(name=p.get("name") or f"Spieler {i + 1}", inn="straight", out="double",
                             bot=int(p["bot"]) if p.get("bot") else None,
                             bot_avg=float(p["bot_avg"]) if p.get("bot_avg") else None,
                             spitzname=(p.get("spitzname") or "").strip(), land=p.get("land") or "",
                             start=0, profil=p.get("profil"), form=p.get("form"))
                        for i, p in enumerate(spieler)]
        self.optionen = dict(optionen or {})
        self.seed = int(seed) if seed is not None else random.randrange(1, 10 ** 9)
        self.fmt = fmt
        self.anzahl = int(anzahl) if MODI[self.modus]["legs"] else 1
        self.einheit, self.lps, self.start = "legs", 1, 0
        n = len(self.spieler)
        self.sets = [0] * n
        self.legs = [0] * n
        self.legs_gesamt = [0] * n
        self.stats = [self._leere_stats() for _ in range(n)]
        self.leg_nr, self.set_nr = 1, 1
        self.leg_starter = self.set_starter = 0
        self.sieger = None
        self.overlay = None
        self.verlauf = []
        self.serie = [0] * n
        self._neues_leg(0)

    # ---------------------------------------------- von den Modi zu fuellen
    def _leg_zustand(self):
        return {}

    def _aufnahme_beginn(self, ls, i):
        pass

    def _dart(self, ls, i, d, k):
        """Wendet Dart k (0..2) von Spieler i auf ls an. Rueckgabe: dict(info, treffer, [gewonnen, sieger, ende, bust])"""
        return dict(info="", treffer=False)

    def _aufnahme_ende(self, ls, i, darts, infos):
        """Nach der vollstaendigen Aufnahme (3 Darts, Bust oder vorzeitiges Ende). Rueckgabe wie _dart (ohne info)."""
        return {}

    def _nach_commit(self, ls, i):
        """Nachdem eine Aufnahme uebernommen wurde (z. B. naechste Runde). Gibt den Leg-Sieger zurueck oder None."""
        return None

    def _naechster(self, ls, i):
        return (i + 1) % len(self.spieler)

    def anzeige_rest(self, ls, i):
        return 0

    def spieler_ansicht(self, ls, i):
        return {}

    def ansicht(self, ls):
        return {}

    def bot_ziel(self):
        return "T20"

    def _leere_stats(self):
        return dict(darts=0, visits=0, treffer=0, wert=0, extra=0, heat={})

    def kennzahlen(self, i):
        st = self.stats[i]
        quote = round(100 * st["treffer"] / st["darts"], 1) if st["darts"] else 0.0
        return dict(avg=0.0, f9=0.0, checkout_quote=0.0, checkouts=0, darts_auf_doppel=0, hoechstes_finish=0,
                    bestes_leg=None, hoechste=0, n180=0, n140=0, n100=0, n60=0, triple_quote=0.0,
                    darts=st["darts"], visits=st["visits"], treffer=st["treffer"], trefferquote=quote)

    def stat_zeilen(self, i):
        """[(Bezeichnung, Wert-Text, Vergleichswert, 'max'|'min'|'')] fuer Ende-Bildschirm und Matchsieg."""
        k = self.kennzahlen(i)
        return [("Trefferquote", f"{k['trefferquote']:.1f} %", k["trefferquote"], "max"),
                ("Darts", str(k["darts"]), k["darts"], "")]

    def stat_kurz(self, i):
        """Bis zu 4 Werte fuer die Matchsieg-Einblendung."""
        return [(z[0], z[1]) for z in self.stat_zeilen(i)[:4]]

    def profil_werte(self, i):
        """Was im Spielerprofil fuer diesen Modus gespeichert wird."""
        return dict(darts=self.stats[i]["darts"], treffer=self.stats[i]["treffer"])

    # ---------------------------------------------- Ablauf (fuer alle Modi gleich)
    def ziel(self, anzahl):
        return anzahl // 2 + 1 if self.fmt == "best" else anzahl

    def _rng(self, extra=0):
        return random.Random(self.seed * 1000 + self.leg_nr * 10 + extra)

    def _neues_leg(self, starter):
        n = len(self.spieler)
        self.ls = self._leg_zustand()
        self._historie = []
        self.leg_visits = [[] for _ in range(n)]
        self.leg_darts = [0] * n
        self.rest = [0] * n
        self.drin = [True] * n
        self.dran = starter
        self.beginner = starter
        self.aufnahme = []
        self.ergebnis = self._auswerten()

    def _auswerten(self):
        i = self.dran
        ls = copy.deepcopy(self.ls)
        self._aufnahme_beginn(ls, i)
        infos, punkte, gewonnen, sieger, ende, bust = [], 0, False, None, False, False
        for k, d in enumerate(self.aufnahme):
            r = self._dart(ls, i, d, k) or {}
            infos.append(dict(info=r.get("info", ""), treffer=bool(r.get("treffer"))))
            punkte += r.get("punkte", 0)
            if r.get("gewonnen"):
                gewonnen, sieger = True, r.get("sieger", i)
                break
            if r.get("bust"):
                bust = True
                break
            if r.get("ende"):
                ende = True
                break
        komplett = gewonnen or bust or ende or len(self.aufnahme) >= 3
        if komplett and not gewonnen:
            r = self._aufnahme_ende(ls, i, self.aufnahme[:len(infos)], infos) or {}
            punkte += r.get("punkte", 0)
            if r.get("gewonnen"):
                gewonnen, sieger = True, r.get("sieger", i)
        return dict(punkte=punkte, rest=self.anzeige_rest(ls, i), bust=bust, gewonnen=gewonnen, sieger=sieger,
                    ende=ende, komplett=komplett, drin=True, auf_doppel=0, doppel_ziele=[], infos=infos, ls=ls)

    def bot_am_zug(self):
        sp = self.spieler[self.dran]
        return self.sieger is None and (sp["bot"] is not None or sp["bot_avg"] is not None)

    def aufnahme_fertig(self):
        return self.ergebnis["komplett"]

    def aktueller_rest(self):
        return self.ergebnis["rest"]

    def matchdart(self, i):
        return False

    def wurf(self, d):
        if self.sieger is not None or self.aufnahme_fertig() or d is None:
            return False
        self.aufnahme.append(d)
        self.ergebnis = self._auswerten()
        return True

    def ersetzen(self, i, d):
        if d is None or not 0 <= i < len(self.aufnahme):
            return False
        self.aufnahme = self.aufnahme[:i] + [d] + self.aufnahme[i + 1:]
        self.ergebnis = self._auswerten()
        while len(self.aufnahme) > len(self.ergebnis["infos"]):
            self.aufnahme.pop()
        self.ergebnis = self._auswerten()
        return True

    def loeschen(self):
        if self.aufnahme:
            self.aufnahme.pop()
            self.ergebnis = self._auswerten()
            return True
        return False

    def _schnappschuss(self):
        h = self._historie
        self._historie = None
        kopie = copy.deepcopy(self.__dict__)
        self._historie = h
        return kopie

    def abschliessen(self, _ohne_historie=False):
        eintrag = None
        if not _ohne_historie and self.sieger is None:
            eintrag = dict(zustand=self._schnappschuss(), spieler=self.dran)
        ergebnis = self._abschliessen()
        if eintrag is not None and ergebnis is None:
            letzte = self.leg_visits[eintrag["spieler"]][-1] if self.leg_visits[eintrag["spieler"]] else None
            eintrag.update(darts=[dict(d) for d in self._letzte_aufnahme], punkte=letzte["punkte"] if letzte else 0,
                           bust=letzte["bust"] if letzte else False,
                           rest=self.anzeige_rest(self.ls, eintrag["spieler"]))
            self._historie.append(eintrag)
        return ergebnis

    def aufnahme_korrigieren(self, k, neue):
        if not 0 <= k < len(self._historie) or not neue:
            return False
        eintraege = self._historie[k:]
        laufend = [dict(d) for d in self.aufnahme]
        laufend_spieler = self.dran
        alte = self._historie[:k]
        self.__dict__.update(copy.deepcopy(eintraege[0]["zustand"]))
        self._historie = alte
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

    def verlauf_leg(self):
        return [dict(index=k, name=self.spieler[e["spieler"]]["name"], darts=[d["label"] for d in e["darts"]],
                     pos=[d.get("pos") for d in e["darts"]], punkte=e["punkte"], bust=e["bust"], rest=e["rest"]) for k, e in enumerate(self._historie)]

    def _verlauf_text(self, i, e):
        return str(e["punkte"])

    def _abschliessen(self):
        if self.sieger is not None:
            return None
        while not self.ergebnis["komplett"]:
            self.aufnahme.append(dart("0"))
            self.ergebnis = self._auswerten()
        e, i = self.ergebnis, self.dran
        self._letzte_aufnahme = [dict(d) for d in self.aufnahme]
        self.ls = e["ls"]
        st = self.stats[i]
        nd = len(self.aufnahme)
        st["darts"] += nd
        st["visits"] += 1
        st["treffer"] += sum(1 for x in e["infos"] if x["treffer"])
        for d in self.aufnahme:
            key = "%s:%s" % (d["seg"], d["ring"])
            st["heat"][key] = st["heat"].get(key, 0) + 1
        self.leg_visits[i].append(dict(punkte=e["punkte"], darts=nd, bust=e["bust"]))
        self.verlauf.append(dict(name=self.spieler[i]["name"], punkte=e["punkte"], bust=e["bust"],
                                 text=self._verlauf_text(i, e)))
        self.verlauf = self.verlauf[-12:]
        self.leg_darts[i] += nd
        sieger = e["sieger"] if e["gewonnen"] else self._nach_commit(self.ls, i)
        for j in range(len(self.spieler)):
            self.rest[j] = self.anzeige_rest(self.ls, j)
        if sieger is not None:
            return self._leg_gewonnen(sieger)
        self.dran = self._naechster(self.ls, i)
        self.aufnahme = []
        self.ergebnis = self._auswerten()
        return None

    def _leg_gewonnen(self, i):
        self.serie = [0 if j == i else s + 1 for j, s in enumerate(self.serie)]
        self.legs[i] += 1
        self.legs_gesamt[i] += 1
        self._leg_statistik(self.ls, i)
        typ = "match" if self.legs[i] >= self.ziel(self.anzahl) else "leg"
        self.overlay = dict(id=time.time(), typ=typ, name=self.spieler[i]["name"], finish=None, weg=None,
                            stand=self.stand_text())
        if typ == "match":
            self.sieger = i
            self.aufnahme = []
            self.ergebnis = dict(self.ergebnis, komplett=True)
            return typ
        self.leg_starter = (self.leg_starter + 1) % len(self.spieler)
        self.leg_nr += 1
        self._neues_leg(self.leg_starter)
        return typ

    def _leg_statistik(self, ls, sieger):
        pass

    # ---------------------------------------------- Anzeige
    def stand_text(self):
        if len(self.spieler) == 1 or not MODI[self.modus]["legs"]:
            return ""
        return " : ".join(str(l) for l in self.legs) + " Legs"

    def format_text(self):
        t = MODI[self.modus]["titel"]
        if MODI[self.modus]["legs"] and self.anzahl > 1:
            t += " · %s %d Legs" % ("Best of" if self.fmt == "best" else "First to", self.anzahl)
        return t

    def zustand(self):
        e = self.ergebnis
        ls = e["ls"] if self.sieger is None else self.ls
        spieler = []
        for i, sp in enumerate(self.spieler):
            k = self.kennzahlen(i)
            spieler.append(dict(name=sp["name"], inn="straight", out="double",
                                bot=sp["bot"] or (True if sp["bot_avg"] else None), bot_avg=sp["bot_avg"],
                                spitzname=sp["spitzname"], land=sp["land"], handicap=0, form=None, nervoes=False,
                                neun=False, matchdart=False, rest=self.anzeige_rest(ls, i), sets=0,
                                legs=self.legs[i], legs_gesamt=self.legs_gesamt[i], letzte=None, drin=True,
                                ansicht=self.spieler_ansicht(ls, i), **k))
        weg = self._checkout_weg(ls) if self.sieger is None else None
        return dict(modus=self.modus, modus_titel=MODI[self.modus]["titel"], spieler=spieler, dran=self.dran,
                    format=self.format_text(), einheit="legs", leg_nr=self.leg_nr, set_nr=1,
                    aufnahme=[d["label"] for d in self.aufnahme], summe=e["punkte"],
                    aufnahme_pos=[d.get("pos") for d in self.aufnahme], aufnahme_info=e["infos"],
                    bust=e["bust"], gewonnen=e["gewonnen"], checkout=weg, checkout_alt=None, overlay=self.overlay,
                    sieger=self.sieger, stand=self.stand_text(), beginner=self.beginner,
                    ziel_legs=self.ziel(self.anzahl) if MODI[self.modus]["legs"] else None, ziel_sets=None,
                    verlauf=self.verlauf[-8:], leg_verlauf=self.verlauf_leg(), ansicht=self.ansicht(ls))

    def _checkout_weg(self, ls):
        return None

    def statistik(self):
        aus = []
        for i, sp in enumerate(self.spieler):
            aus.append(dict(name=sp["name"], heat=self.stats[i]["heat"], doppel={}, legs=self.legs_gesamt[i], sets=0,
                            zeilen=[dict(lab=z[0], text=z[1], wert=z[2], best=z[3]) for z in self.stat_zeilen(i)],
                            **self.kennzahlen(i)))
        return aus


# ====================================================================== Cricket
class Cricket(Modusspiel):
    modus = "cricket"

    def _leg_zustand(self):
        n = len(self.spieler)
        return dict(marks=[{str(f): 0 for f in CRICKET_FELDER} for _ in range(n)], pkt=[0] * n)

    def _leere_stats(self):
        return dict(Modusspiel._leere_stats(self), marks=0, runden=0, legs_marks=[])

    def _variante(self):
        return self.optionen.get("variante", "punkte")      # punkte | ohne | cutthroat

    def _zu(self, ls, i):
        return all(v >= 3 for v in ls["marks"][i].values())

    def _sieger(self, ls, i):
        if not self._zu(ls, i):
            return False
        andere = [ls["pkt"][j] for j in range(len(self.spieler)) if j != i]
        if not andere or self._variante() == "ohne":
            return True
        if self._variante() == "cutthroat":
            return ls["pkt"][i] <= min(andere)
        return ls["pkt"][i] >= max(andere)

    def _dart(self, ls, i, d, k):
        f = d["seg"]
        if f not in CRICKET_FELDER or d["mult"] == 0:
            return dict(info="kein Cricket-Feld" if d["mult"] else "daneben", treffer=False)
        treffer = d["mult"] if f != 25 else (2 if d["label"] == "BULL" else 1)
        m = ls["marks"][i][str(f)]
        schliessen = min(treffer, 3 - m) if m < 3 else 0
        ueber = treffer - schliessen
        ls["marks"][i][str(f)] = min(3, m + treffer)
        gezaehlt, punkte = schliessen, 0
        if ueber and self._variante() != "ohne":
            offen = [j for j in range(len(self.spieler)) if j != i and ls["marks"][j][str(f)] < 3]
            if offen:
                punkte = f * ueber
                gezaehlt += ueber
                if self._variante() == "cutthroat":
                    for j in offen:
                        ls["pkt"][j] += punkte
                else:
                    ls["pkt"][i] += punkte
        ls.setdefault("visit_marks", 0)
        ls["visit_marks"] += gezaehlt
        if gezaehlt == 0:
            info = "schon zu"
        elif punkte and self._variante() != "cutthroat":
            info = f"+{punkte} Punkte" if not schliessen else f"zu · +{punkte}"
        elif punkte:
            info = f"+{punkte} für Gegner"
        else:
            info = "zu" if ls["marks"][i][str(f)] >= 3 and m < 3 else f"{gezaehlt} Mark" + ("s" if gezaehlt > 1 else "")
        r = dict(info=info, treffer=gezaehlt > 0, punkte=gezaehlt)
        if self._sieger(ls, i):
            r.update(gewonnen=True, sieger=i)
        return r

    def _aufnahme_beginn(self, ls, i):
        ls["visit_marks"] = 0

    def _abschliessen(self):
        i, marks = self.dran, self.ergebnis["punkte"]
        typ = Modusspiel._abschliessen(self)
        st = self.stats[i]
        st["runden"] += 1
        st["marks"] += marks
        return typ

    def _verlauf_text(self, i, e):
        return f"{e['punkte']} Marks"

    def anzeige_rest(self, ls, i):
        return ls["pkt"][i]

    def spieler_ansicht(self, ls, i):
        return dict(marks=ls["marks"][i], punkte=ls["pkt"][i])

    def ansicht(self, ls):
        zu_alle = [str(f) for f in CRICKET_FELDER if all(ls["marks"][j][str(f)] >= 3 for j in range(len(self.spieler)))]
        return dict(felder=CRICKET_FELDER, zu_alle=zu_alle, variante=self._variante())

    def kennzahlen(self, i):
        k = Modusspiel.kennzahlen(self, i)
        st = self.stats[i]
        k.update(mpr=round(3 * st["marks"] / st["darts"], 2) if st["darts"] else 0.0, marks=st["marks"])
        return k

    def stat_zeilen(self, i):
        k = self.kennzahlen(i)
        return [("Marks pro Runde", f"{k['mpr']:.2f}", k["mpr"], "max"), ("Marks gesamt", str(k["marks"]), k["marks"], "max"),
                ("Legs gewonnen", str(self.legs_gesamt[i]), self.legs_gesamt[i], "max"), ("Darts", str(k["darts"]), k["darts"], "")]

    def profil_werte(self, i):
        k = self.kennzahlen(i)
        return dict(mpr=k["mpr"], marks=k["marks"], darts=k["darts"])

    def bot_ziel(self):
        ls, i = self.ergebnis["ls"], self.dran
        n = len(self.spieler)
        andere = [j for j in range(n) if j != i]
        ziel = lambda f: "BULL" if f == 25 else f"T{f}"
        scoren = [f for f in CRICKET_FELDER if ls["marks"][i][str(f)] >= 3
                  and any(ls["marks"][j][str(f)] < 3 for j in andere)]
        offen = [f for f in CRICKET_FELDER if ls["marks"][i][str(f)] < 3]
        var = self._variante()
        if andere and var != "ohne" and scoren:
            hinten = ls["pkt"][i] < max(ls["pkt"][j] for j in andere) if var == "punkte" \
                else ls["pkt"][i] > min(ls["pkt"][j] for j in andere)
            if hinten or not offen:
                return ziel(scoren[0])
        return ziel(offen[0]) if offen else "T20"


# ====================================================================== Around the Clock
class AroundTheClock(Modusspiel):
    modus = "atc"

    def _leg_zustand(self):
        return dict(ziel=[1] * len(self.spieler))

    def _dart(self, ls, i, d, k):
        z = ls["ziel"][i]
        if z <= 20 and d["seg"] == z and d["mult"]:
            schritt = d["mult"] if self.optionen.get("springen") else 1
            ls["ziel"][i] = min(21, z + schritt)
            return dict(info="✓", treffer=True, punkte=1)
        if z == 21 and _bull(d):
            ls["ziel"][i] = 22
            return dict(info="✓ Bull", treffer=True, punkte=1, gewonnen=True, sieger=i)
        return dict(info="–", treffer=False)

    def _verlauf_text(self, i, e):
        return f"{e['punkte']} Treffer"

    def anzeige_rest(self, ls, i):
        return "BULL" if ls["ziel"][i] >= 21 else ls["ziel"][i]

    def spieler_ansicht(self, ls, i):
        return dict(ziel=ls["ziel"][i])

    def ansicht(self, ls):
        return dict(springen=bool(self.optionen.get("springen")))

    def bot_ziel(self):
        z = self.ergebnis["ls"]["ziel"][self.dran]
        return "BULL" if z >= 21 else str(z)

    def stat_zeilen(self, i):
        k = self.kennzahlen(i)
        best = self.stats[i].get("bestes")
        return [("Trefferquote", f"{k['trefferquote']:.1f} %", k["trefferquote"], "max"),
                ("Bestes Leg", f"{best} Darts" if best else "–", best or 999, "min"),
                ("Legs gewonnen", str(self.legs_gesamt[i]), self.legs_gesamt[i], "max"), ("Darts", str(k["darts"]), k["darts"], "")]

    def _leg_statistik(self, ls, sieger):
        st = self.stats[sieger]
        d = self.leg_darts[sieger]
        if not st.get("bestes") or d < st["bestes"]:
            st["bestes"] = d

    def profil_werte(self, i):
        k = self.kennzahlen(i)
        return dict(quote=k["trefferquote"], bestes=self.stats[i].get("bestes"), darts=k["darts"])


# ====================================================================== Shanghai
class Shanghai(Modusspiel):
    modus = "shanghai"

    def _runden(self):
        return int(self.optionen.get("runden", 7))

    def _leg_zustand(self):
        n = len(self.spieler)
        return dict(pkt=[0] * n, runde=1, fertig=[False] * n)

    def _leere_stats(self):
        return dict(Modusspiel._leere_stats(self), punkte=0, shanghais=0)

    def _dart(self, ls, i, d, k):
        z = ls["runde"] if ls["runde"] <= 20 else 20
        if d["seg"] == z and d["mult"]:
            ls["pkt"][i] += d["wert"]
            return dict(info=f"+{d['wert']}", treffer=True, punkte=d["wert"])
        return dict(info="–", treffer=False)

    def _aufnahme_ende(self, ls, i, darts, infos):
        z = min(20, ls["runde"])
        mults = {d["mult"] for d in darts if d["seg"] == z}
        if {1, 2, 3} <= mults:
            ls["shanghai"] = i
            return dict(gewonnen=True, sieger=i)
        return {}

    def _nach_commit(self, ls, i):
        ls["fertig"][i] = True
        if not all(ls["fertig"]):
            return None
        ls["fertig"] = [False] * len(self.spieler)
        ls["runde"] += 1
        if ls["runde"] > self._runden():
            besten = max(ls["pkt"])
            fuehrend = [j for j, p in enumerate(ls["pkt"]) if p == besten]
            if len(fuehrend) == 1 or ls["runde"] > 20:
                return fuehrend[0]
        return None

    def _abschliessen(self):
        i = self.dran
        punkte = self.ergebnis["punkte"]
        shanghai = self.ergebnis["ls"].get("shanghai") == i
        typ = Modusspiel._abschliessen(self)
        self.stats[i]["punkte"] += punkte
        if shanghai:
            self.stats[i]["shanghais"] += 1
        return typ

    def _verlauf_text(self, i, e):
        return "SHANGHAI" if e["ls"].get("shanghai") == i else f"+{e['punkte']}"

    def anzeige_rest(self, ls, i):
        return ls["pkt"][i]

    def spieler_ansicht(self, ls, i):
        return dict(punkte=ls["pkt"][i])

    def ansicht(self, ls):
        return dict(runde=ls["runde"], runden=self._runden(), ziel=min(20, ls["runde"]),
                    verlaengerung=ls["runde"] > self._runden())

    def bot_ziel(self):
        z = min(20, self.ergebnis["ls"]["runde"])
        sp = self.spieler[self.dran]
        stark = (sp["bot_avg"] or {1: 25, 2: 35, 3: 45, 4: 55, 5: 65, 6: 75, 7: 85, 8: 95, 9: 105, 10: 112}.get(sp["bot"] or 5)) >= 60
        if stark:
            schon = {d["mult"] for d in self.aufnahme if d["seg"] == z}
            for m, lab in ((3, f"T{z}"), (2, f"D{z}"), (1, str(z))):
                if m not in schon:
                    return lab
        return str(z)

    def kennzahlen(self, i):
        k = Modusspiel.kennzahlen(self, i)
        st = self.stats[i]
        k.update(punkte=st["punkte"], shanghais=st["shanghais"])
        return k

    def stat_zeilen(self, i):
        k = self.kennzahlen(i)
        return [("Punkte gesamt", str(k["punkte"]), k["punkte"], "max"),
                ("Trefferquote", f"{k['trefferquote']:.1f} %", k["trefferquote"], "max"),
                ("Shanghais", str(k["shanghais"]), k["shanghais"], "max"), ("Darts", str(k["darts"]), k["darts"], "")]

    def profil_werte(self, i):
        k = self.kennzahlen(i)
        return dict(punkte=k["punkte"], quote=k["trefferquote"], shanghais=k["shanghais"], darts=k["darts"])


# ====================================================================== Killer
class Killer(Modusspiel):
    modus = "killer"

    def _leben(self):
        return int(self.optionen.get("leben", 3))

    def _leg_zustand(self):
        n = len(self.spieler)
        zahlen = self._rng().sample(range(1, 21), n)
        return dict(zahl=zahlen, leben=[self._leben()] * n, killer=[False] * n)

    def _leere_stats(self):
        return dict(Modusspiel._leere_stats(self), kills=0)

    def _lebendig(self, ls):
        return [j for j, l in enumerate(ls["leben"]) if l > 0]

    def _dart(self, ls, i, d, k):
        if d["mult"] != 2 or d["seg"] not in ls["zahl"]:
            return dict(info="–", treffer=False)
        j = ls["zahl"].index(d["seg"])
        name = self.spieler[j]["name"]
        if not ls["killer"][i]:
            if j != i:
                return dict(info="noch kein Killer", treffer=False)
            ls["killer"][i] = True
            r = dict(info="KILLER!", treffer=True)
        elif ls["leben"][j] <= 0:
            return dict(info=f"{name} ist raus", treffer=False)
        else:
            ls["leben"][j] -= 1
            ls.setdefault("kills", 0)
            if j != i:
                ls["kills"] += 1
            r = dict(info=f"{name} −1" if j != i else "selbst −1", treffer=j != i)
        lebend = self._lebendig(ls)
        if len(lebend) == 1:
            r.update(gewonnen=True, sieger=lebend[0])
        elif ls["leben"][i] <= 0:
            r.update(ende=True)
        return r

    def _aufnahme_beginn(self, ls, i):
        ls["kills"] = 0

    def _abschliessen(self):
        i = self.dran
        kills = self.ergebnis["ls"].get("kills", 0)
        typ = Modusspiel._abschliessen(self)
        self.stats[i]["kills"] += kills
        return typ

    def _naechster(self, ls, i):
        n = len(self.spieler)
        for s in range(1, n + 1):
            j = (i + s) % n
            if ls["leben"][j] > 0:
                return j
        return i

    def _verlauf_text(self, i, e):
        k = e["ls"].get("kills", 0)
        return f"{k} Leben weg" if k else "–"

    def anzeige_rest(self, ls, i):
        return ls["leben"][i]

    def spieler_ansicht(self, ls, i):
        return dict(zahl=ls["zahl"][i], leben=ls["leben"][i], killer=ls["killer"][i], raus=ls["leben"][i] <= 0)

    def ansicht(self, ls):
        return dict(leben=self._leben())

    def bot_ziel(self):
        ls, i = self.ergebnis["ls"], self.dran
        if not ls["killer"][i]:
            return f"D{ls['zahl'][i]}"
        gegner = [j for j in self._lebendig(ls) if j != i]
        j = min(gegner, key=lambda x: (ls["leben"][x], x)) if gegner else i
        return f"D{ls['zahl'][j]}"

    def kennzahlen(self, i):
        k = Modusspiel.kennzahlen(self, i)
        k.update(kills=self.stats[i]["kills"])
        return k

    def stat_zeilen(self, i):
        k = self.kennzahlen(i)
        return [("Leben genommen", str(k["kills"]), k["kills"], "max"),
                ("Legs gewonnen", str(self.legs_gesamt[i]), self.legs_gesamt[i], "max"),
                ("Darts", str(k["darts"]), k["darts"], "")]

    def profil_werte(self, i):
        return dict(kills=self.stats[i]["kills"], darts=self.stats[i]["darts"])


# ====================================================================== Bob's 27
class Bobs27(Modusspiel):
    modus = "bobs27"

    def _leg_zustand(self):
        n = len(self.spieler)
        return dict(score=[27] * n, pos=[1] * n, aus=[False] * n, fertig=[False] * n, hits=[[] for _ in range(n)])

    def _wert(self, z):
        return 50 if z == 21 else 2 * z

    def _dart(self, ls, i, d, k):
        z = ls["pos"][i]
        hit = (z <= 20 and d["mult"] == 2 and d["seg"] == z) or (z == 21 and d["label"] == "BULL")
        if hit:
            ls["score"][i] += self._wert(z)
            return dict(info=f"+{self._wert(z)}", treffer=True, punkte=self._wert(z))
        return dict(info="–", treffer=False)

    def _aufnahme_ende(self, ls, i, darts, infos):
        z = ls["pos"][i]
        r = {}
        ls["hits"][i].append(sum(1 for x in infos if x["treffer"]))
        if not any(x["treffer"] for x in infos):
            ls["score"][i] -= self._wert(z)
            r["punkte"] = -self._wert(z)
        if ls["score"][i] < 0:
            ls["aus"][i] = True
        ls["pos"][i] += 1
        if ls["pos"][i] > 21:
            ls["fertig"][i] = True
        return r

    def _nach_commit(self, ls, i):
        n = len(self.spieler)
        if all(ls["aus"][j] or ls["fertig"][j] for j in range(n)):
            return max(range(n), key=lambda j: (ls["score"][j], -j))
        return None

    def _naechster(self, ls, i):
        n = len(self.spieler)
        for s in range(1, n + 1):
            j = (i + s) % n
            if not (ls["aus"][j] or ls["fertig"][j]):
                return j
        return i

    def _leg_statistik(self, ls, sieger):
        for j in range(len(self.spieler)):
            self.stats[j]["wert"] = ls["score"][j]
            self.stats[j]["extra"] = ls["pos"][j] - 1

    def _verlauf_text(self, i, e):
        p = e["punkte"]
        return f"+{p}" if p > 0 else str(p)

    def anzeige_rest(self, ls, i):
        return ls["score"][i]

    def spieler_ansicht(self, ls, i):
        z = ls["pos"][i]
        return dict(score=ls["score"][i], ziel="BULL" if z == 21 else (f"D{z}" if z <= 20 else "fertig"), pos=z,
                    aus=ls["aus"][i], fertig=ls["fertig"][i], hits=ls["hits"][i])

    def bot_ziel(self):
        z = self.ergebnis["ls"]["pos"][self.dran]
        return "BULL" if z >= 21 else f"D{z}"

    def kennzahlen(self, i):
        k = Modusspiel.kennzahlen(self, i)
        k.update(score=self.stats[i]["wert"] if self.sieger is not None else self.ls["score"][i],
                 doppel_quote=k["trefferquote"])
        return k

    def stat_zeilen(self, i):
        k = self.kennzahlen(i)
        return [("Punkte", str(k["score"]), k["score"], "max"),
                ("Doppelquote", f"{k['trefferquote']:.1f} %", k["trefferquote"], "max"),
                ("Doubles getroffen", str(k["treffer"]), k["treffer"], "max"), ("Darts", str(k["darts"]), k["darts"], "")]

    def profil_werte(self, i):
        k = self.kennzahlen(i)
        return dict(score=k["score"], quote=k["trefferquote"], darts=k["darts"])


# ====================================================================== 121
class Hunderteinundzwanzig(Modusspiel):
    modus = "121"

    def _versuche(self):
        return int(self.optionen.get("versuche", 10))

    def _leg_zustand(self):
        n = len(self.spieler)
        return dict(ziel=[121] * n, rest=[121] * n, darts=[0] * n, versuche=[0] * n, erfolge=[0] * n, hoechstes=[0] * n)

    def _aufnahme_beginn(self, ls, i):
        ls["vor"] = ls["rest"][i]
        ls["geschafft"] = False

    def _dart(self, ls, i, d, k):
        r = ls["rest"][i] - d["wert"]
        if r < 0 or r == 1 or (r == 0 and d["mult"] != 2):
            ls["rest"][i] = ls["vor"]
            return dict(info="überworfen", treffer=False, bust=True)
        ls["rest"][i] = r
        if r == 0:
            ls["geschafft"] = True
            return dict(info="Check!", treffer=True, ende=True, punkte=d["wert"])
        return dict(info=str(d["wert"]) if d["wert"] else "–", treffer=False, punkte=d["wert"])

    def _aufnahme_ende(self, ls, i, darts, infos):
        ls["darts"][i] += len(darts)
        if ls["geschafft"]:
            ls["erfolge"][i] += 1
            ls["hoechstes"][i] = max(ls["hoechstes"][i], ls["ziel"][i])
            ls["ziel"][i] += 1
        elif ls["darts"][i] >= 9:
            ls["ziel"][i] = max(121, ls["ziel"][i] - 1)
        else:
            return {}
        ls["versuche"][i] += 1
        ls["darts"][i] = 0
        ls["rest"][i] = ls["ziel"][i]
        return {}

    def _nach_commit(self, ls, i):
        n = len(self.spieler)
        if all(ls["versuche"][j] >= self._versuche() for j in range(n)):
            return max(range(n), key=lambda j: (ls["hoechstes"][j], ls["erfolge"][j], -j))
        return None

    def _naechster(self, ls, i):
        n = len(self.spieler)
        for s in range(1, n + 1):
            j = (i + s) % n
            if ls["versuche"][j] < self._versuche():
                return j
        return i

    def _leg_statistik(self, ls, sieger):
        for j in range(len(self.spieler)):
            self.stats[j]["wert"] = ls["hoechstes"][j]
            self.stats[j]["extra"] = ls["erfolge"][j]

    def _verlauf_text(self, i, e):
        if e["ls"].get("geschafft"):
            return "Check!"
        return "No Score" if e["bust"] else str(e["punkte"])

    def anzeige_rest(self, ls, i):
        return ls["rest"][i]

    def spieler_ansicht(self, ls, i):
        return dict(ziel=ls["ziel"][i], rest=ls["rest"][i], darts_uebrig=9 - ls["darts"][i],
                    versuch=min(self._versuche(), ls["versuche"][i] + 1), versuche=self._versuche(),
                    erfolge=ls["erfolge"][i], hoechstes=ls["hoechstes"][i])

    def _checkout_weg(self, ls):
        i = self.dran
        e = self.ergebnis
        if e["komplett"]:
            return None
        uebrig = min(3 - len(self.aufnahme), 9 - ls["darts"][i] - len(self.aufnahme))
        return checkout(ls["rest"][i], max(1, uebrig), "double") if uebrig > 0 else None

    def bot_ziel(self):
        import bot
        ls, i = self.ergebnis["ls"], self.dran
        return bot.ziel_waehlen(ls["rest"][i], 3 - len(self.aufnahme), False, "double")

    def kennzahlen(self, i):
        k = Modusspiel.kennzahlen(self, i)
        ls = self.ls
        k.update(hoechstes=ls["hoechstes"][i] if self.sieger is None else self.stats[i]["wert"],
                 erfolge=ls["erfolge"][i] if self.sieger is None else self.stats[i]["extra"])
        return k

    def stat_zeilen(self, i):
        k = self.kennzahlen(i)
        return [("Höchstes Checkout-Ziel", str(k["hoechstes"] or "–"), k["hoechstes"], "max"),
                ("Geschafft", f"{k['erfolge']} von {self._versuche()}", k["erfolge"], "max"),
                ("Darts", str(k["darts"]), k["darts"], "")]

    def profil_werte(self, i):
        k = self.kennzahlen(i)
        return dict(hoechstes=k["hoechstes"], erfolge=k["erfolge"], versuche=self._versuche(), darts=k["darts"])


KLASSEN = {"cricket": Cricket, "atc": AroundTheClock, "shanghai": Shanghai, "killer": Killer, "bobs27": Bobs27,
           "121": Hunderteinundzwanzig}


def neu(modus, spieler, cfg):
    return KLASSEN[modus](spieler, fmt=cfg.get("fmt", "best"), anzahl=cfg.get("anzahl", 1),
                          optionen=cfg.get("optionen") or {}, seed=cfg.get("seed"))
