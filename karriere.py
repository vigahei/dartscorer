"""Karrieremodus: eine Saison auf der Tour gegen die Profis aus der WM-Liste.

Turniere mit K.-o.-Baum, Preisgeld und Order of Merit (Preisgeld der letzten zwei Saisons).
Die Matches des eigenen Spielers werden echt gespielt, alle anderen kurz simuliert."""
import json
import math
import os
import random
import time

import wm

HIER = os.path.dirname(os.path.abspath(__file__))
DATEI = os.path.join(HIER, "karriere.json")

SCHWIERIGKEIT = {"leicht": (0.70, "Leicht"), "mittel": (0.80, "Mittel"), "schwer": (0.90, "Schwer"), "echt": (1.0, "Echte Stärke")}

# feld: Teilnehmer, quali: nur die besten n der Order of Merit, ziele: First to … Legs pro Runde,
# preis: Preisgeld fuer das Ausscheiden in Runde k (letzter Wert = Sieger)
KALENDER = [
    dict(id="pc1", name="Players Championship 1", feld=16, ziele=[3, 3, 4, 4], preis=[1000, 2500, 5000, 8000, 15000]),
    dict(id="et1", name="European Tour Hamburg", feld=16, ziele=[3, 4, 4, 5], preis=[1500, 3000, 6000, 12000, 30000]),
    dict(id="uko", name="UK Open", feld=32, ziele=[3, 4, 4, 5, 6], preis=[2500, 5000, 10000, 25000, 50000, 120000]),
    dict(id="pc2", name="Players Championship 2", feld=16, ziele=[3, 3, 4, 4], preis=[1000, 2500, 5000, 8000, 15000]),
    dict(id="wmp", name="World Matchplay", feld=16, quali=16, ziele=[5, 6, 7, 8], preis=[15000, 25000, 50000, 100000, 200000]),
    dict(id="et2", name="European Tour Dortmund", feld=16, ziele=[3, 4, 4, 5], preis=[1500, 3000, 6000, 12000, 30000]),
    dict(id="wm", name="Weltmeisterschaft", feld=32, quali=32, ziele=[3, 4, 4, 5, 7], preis=[15000, 35000, 60000, 120000, 250000, 500000]),
]
ERFOLGE = [("halbfinale", "Erstes Halbfinale"), ("finale", "Erstes Finale"), ("titel", "Erster Titel"), ("top32", "Top 32"),
           ("top16", "Top 16"), ("major", "Major-Titel"), ("top4", "Top 4"), ("weltmeister", "Weltmeister"), ("nr1", "Nummer 1")]


def rundennamen(feld):
    alle = ["1. Runde", "Achtelfinale", "Viertelfinale", "Halbfinale", "Finale"]
    return alle[-int(math.log2(feld)):]


# ------------------------------------------------------------ Speichern
def laden():
    try:
        return json.load(open(DATEI, encoding="utf-8"))
    except Exception:
        return None


def speichern(k):
    with open(DATEI, "w", encoding="utf-8") as f:
        json.dump(k, f, ensure_ascii=False)


def loeschen():
    if os.path.exists(DATEI):
        os.remove(DATEI)


# ------------------------------------------------------------ Anlegen
def neu(cfg):
    pros = wm.profis(True)
    pros.sort(key=lambda p: -p["avg"])
    oom = {}
    for r, p in enumerate(pros):
        start = int(1_400_000 * 0.9 ** r / 1000) * 1000
        oom[p["name"]] = [[-1, start // 2, "Vorsaison"], [0, start - start // 2, "Vorsaison"]]
    name = (cfg.get("name") or "Spieler").strip()
    oom[name] = []
    k = dict(name=name, spitzname=(cfg.get("spitzname") or "").strip(), land=cfg.get("land") or "GER",
             schwierigkeit=cfg.get("schwierigkeit") if cfg.get("schwierigkeit") in SCHWIERIGKEIT else "mittel",
             saison=1, idx=0, oom=oom, turnier=None, ergebnisse=[], erfolge={}, titel=[], rang_vorher=None,
             erstellt=time.time(), seed=random.randrange(10 ** 9))
    k["rang_vorher"] = rang(k, name)
    speichern(k)
    return k


# ------------------------------------------------------------ Order of Merit
def geld(k, name):
    return sum(b for s, b, _ in k["oom"].get(name, []) if s >= k["saison"] - 1)


def tabelle(k):
    namen = list(k["oom"].keys())
    namen.sort(key=lambda n: (-geld(k, n), n))
    return namen


def rang(k, name):
    return tabelle(k).index(name) + 1


def _pros(k):
    return {p["name"]: p for p in wm.profis(True)}


def staerke(k, name):
    """Average, mit dem ein Profi in dieser Karriere wirft (nach Schwierigkeit skaliert)."""
    p = _pros(k).get(name)
    return round(p["avg"] * SCHWIERIGKEIT[k["schwierigkeit"]][0], 1) if p else 60.0


# ------------------------------------------------------------ Turniere
def turnier_starten(k):
    """Naechstes Turnier im Kalender auslosen."""
    t = KALENDER[k["idx"]]
    rng = random.Random(k["seed"] + k["saison"] * 100 + k["idx"])
    tab = [n for n in tabelle(k)]
    if t.get("quali"):
        feld = tab[:t["quali"]]
    else:
        pros = [n for n in tab if n != k["name"]]
        # Die Besten sind fast immer dabei, der Rest wird ausgelost
        sicher = pros[:t["feld"] // 2]
        rest = rng.sample(pros[t["feld"] // 2:], t["feld"] - 1 - len(sicher))
        feld = sicher + rest + [k["name"]]
    rng.shuffle(feld)
    mensch = k["name"] in feld
    runde0 = [dict(a=feld[2 * i], b=feld[2 * i + 1], sieger=None, stand=None) for i in range(len(feld) // 2)]
    k["turnier"] = dict(id=t["id"], name=t["name"], feld=t["feld"], runden=[runde0], runde=0, mensch=mensch,
                        raus=not mensch, fertig=False, sieger=None)
    weiter(k)
    speichern(k)
    return k["turnier"]


def _sim(k, a, b, ziel, rng):
    """Kurze Simulation Profi gegen Profi: Leg fuer Leg nach Staerke."""
    sa, sb = staerke(k, a) * rng.gauss(1, 0.04), staerke(k, b) * rng.gauss(1, 0.04)
    p = 1 / (1 + math.exp(-(sa - sb) / 9))
    la = lb = 0
    while la < ziel and lb < ziel:
        if rng.random() < p:
            la += 1
        else:
            lb += 1
    return (a if la > lb else b), [la, lb]


def naechstes_match(k):
    """Das naechste Match des eigenen Spielers (oder None)."""
    t = k.get("turnier")
    if not t or t["fertig"] or t["raus"]:
        return None
    r = t["runde"]
    for i, m in enumerate(t["runden"][r]):
        if m["sieger"] is None and k["name"] in (m["a"], m["b"]):
            gegner = m["b"] if m["a"] == k["name"] else m["a"]
            kal = KALENDER[k["idx"]]
            return dict(index=i, runde=r, rundenname=rundennamen(t["feld"])[r], gegner=gegner,
                        ziel=kal["ziele"][r], turnier=t["name"], staerke=staerke(k, gegner))
    return None


def weiter(k):
    """Simuliert alles, was ohne den eigenen Spieler gespielt werden kann."""
    t = k["turnier"]
    if not t or t["fertig"]:
        return
    kal = KALENDER[k["idx"]]
    rng = random.Random(k["seed"] + k["saison"] * 1000 + k["idx"] * 10 + t["runde"] + int(time.time()))
    while True:
        r = t["runde"]
        runde = t["runden"][r]
        for m in runde:
            if m["sieger"] is None and k["name"] not in (m["a"], m["b"]):
                m["sieger"], m["stand"] = _sim(k, m["a"], m["b"], kal["ziele"][r], rng)
        if any(m["sieger"] is None for m in runde):
            return          # eigenes Match steht noch aus
        if len(runde) == 1:
            t["fertig"], t["sieger"] = True, runde[0]["sieger"]
            _abrechnen(k)
            return
        t["runden"].append([dict(a=runde[2 * i]["sieger"], b=runde[2 * i + 1]["sieger"], sieger=None, stand=None)
                            for i in range(len(runde) // 2)])
        t["runde"] += 1


def eintragen(k, gewonnen, stand):
    """Ergebnis des eigenen Matches eintragen und weitersimulieren."""
    nm = naechstes_match(k)
    if not nm:
        return
    t = k["turnier"]
    m = t["runden"][nm["runde"]][nm["index"]]
    m["sieger"] = k["name"] if gewonnen else nm["gegner"]
    eigen, gegen = stand
    m["stand"] = [eigen, gegen] if m["a"] == k["name"] else [gegen, eigen]
    if not gewonnen:
        t["raus"] = True
    weiter(k)
    speichern(k)


def _ausgeschieden_in(t, name):
    for r, runde in enumerate(t["runden"]):
        for m in runde:
            if name in (m["a"], m["b"]) and m["sieger"] and m["sieger"] != name:
                return r
    return len(t["runden"]) if t["sieger"] == name else None


def _abrechnen(k):
    t = k["turnier"]
    kal = KALENDER[k["idx"]]
    teilnehmer = {m["a"] for m in t["runden"][0]} | {m["b"] for m in t["runden"][0]}
    for n in teilnehmer:
        r = _ausgeschieden_in(t, n)
        if r is None:
            continue
        betrag = kal["preis"][min(r, len(kal["preis"]) - 1)]
        k["oom"].setdefault(n, []).append([k["saison"], betrag, t["name"]])
    eigen = _ausgeschieden_in(t, k["name"]) if t["mensch"] else None
    namen = rundennamen(t["feld"]) + ["Sieg"]
    k["ergebnisse"].append(dict(saison=k["saison"], idx=k["idx"], turnier=t["name"], dabei=t["mensch"],
                                erreicht=namen[eigen] if eigen is not None else None,
                                betrag=kal["preis"][min(eigen, len(kal["preis"]) - 1)] if eigen is not None else 0,
                                sieger=t["sieger"]))
    e, jetzt = k["erfolge"], time.time()
    if eigen is not None:
        runden_bis_ende = len(rundennamen(t["feld"])) - eigen
        if runden_bis_ende <= 2:
            e.setdefault("halbfinale", jetzt)
        if runden_bis_ende <= 1:
            e.setdefault("finale", jetzt)
        if t["sieger"] == k["name"]:
            e.setdefault("titel", jetzt)
            k["titel"].append(dict(saison=k["saison"], turnier=t["name"]))
            if kal["id"] in ("uko", "wmp", "wm"):
                e.setdefault("major", jetzt)
            if kal["id"] == "wm":
                e.setdefault("weltmeister", jetzt)
    rg = rang(k, k["name"])
    for grenze, key in ((32, "top32"), (16, "top16"), (4, "top4"), (1, "nr1")):
        if rg <= grenze:
            e.setdefault(key, jetzt)


def naechstes_turnier(k):
    """Nach einem fertigen Turnier im Kalender weiter (am Saisonende in die neue Saison)."""
    t = k.get("turnier")
    if t and not t["fertig"]:
        return
    k["rang_vorher"] = rang(k, k["name"])
    k["turnier"] = None
    k["idx"] += 1
    if k["idx"] >= len(KALENDER):
        k["idx"] = 0
        k["saison"] += 1
    speichern(k)


# ------------------------------------------------------------ Anzeige
def uebersicht(k):
    tab = tabelle(k)
    eigen = tab.index(k["name"])
    zeilen = []
    zeigen = set(range(4)) | set(range(max(0, eigen - 2), min(len(tab), eigen + 3)))
    for i, n in enumerate(tab):
        if i in zeigen:
            zeilen.append(dict(platz=i + 1, name=n, geld=geld(k, n), ich=n == k["name"]))
        elif zeilen and zeilen[-1].get("luecke") is None and zeilen[-1].get("name"):
            zeilen.append(dict(luecke=True))
    t = k.get("turnier")
    nm = naechstes_match(k)
    kal = []
    for i, e in enumerate(KALENDER):
        erg = next((x for x in k["ergebnisse"] if x["saison"] == k["saison"] and x["idx"] == i), None)
        if erg:
            status = ("Sieg" if erg["erreicht"] == "Sieg" else erg["erreicht"] or "–") if erg["dabei"] else "nicht qualifiziert"
            kal.append(dict(name=e["name"], status=status, betrag=erg["betrag"], art="fertig", sieg=erg["erreicht"] == "Sieg",
                            sieger=erg["sieger"]))
        elif i == k["idx"]:
            kal.append(dict(name=e["name"], status="läuft" if t else "als Nächstes", art="jetzt"))
        else:
            kal.append(dict(name=e["name"], status=f"ab Platz {e['quali']}" if e.get("quali") else "", art="offen"))
    vorschau = None
    if not t:
        e = KALENDER[k["idx"]]
        dabei = not e.get("quali") or rang(k, k["name"]) <= e["quali"]
        vorschau = dict(name=e["name"], feld=e["feld"], dabei=dabei, quali=e.get("quali"),
                        format=" · ".join(f"Bo{2 * z - 1}" for z in e["ziele"]), preis=e["preis"][-1])
    turnier = None
    if t:
        namen = rundennamen(t["feld"])
        turnier = dict(name=t["name"], fertig=t["fertig"], raus=t["raus"], sieger=t["sieger"], mensch=t["mensch"],
                       runde=namen[min(t["runde"], len(namen) - 1)],
                       runden=[[dict(a=m["a"], b=m["b"], sieger=m["sieger"], stand=m["stand"]) for m in r] for r in t["runden"]],
                       rundennamen=namen)
    return dict(name=k["name"], spitzname=k["spitzname"], land=k["land"], saison=k["saison"],
                schwierigkeit=SCHWIERIGKEIT[k["schwierigkeit"]][1], rang=eigen + 1, rang_vorher=k.get("rang_vorher"),
                geld=geld(k, k["name"]), tabelle=zeilen, kalender=kal, naechstes=nm, turnier=turnier, vorschau=vorschau,
                erfolge=[dict(name=n, erreicht=key in k["erfolge"]) for key, n in ERFOLGE], titel=k["titel"],
                anzahl=len(tab))
