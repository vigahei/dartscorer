"""Karrieremodus: Q-School, eine verkuerzte PDC-Saison (12 Turniere + Premier League) gegen die Profis
aus der WM-Liste und ausgedachte Nachwuchsspieler.

- Weltrangliste (Order of Merit): Preisgeld der letzten 2 Saisons
- Pro-Tour-Rangliste: nur Players Championships + European Tour dieser Saison (Quali PC Finals)
- Tour Card: per Q-School light (Halbfinale an einem von zwei Tagen); wer nach 2 Saisons nicht in den
  Top 64 steht, verliert sie. Ohne Tour Card: Challenge Tour (die zwei Besten bekommen eine Karte).
- Premier League: Top 8 der Weltrangliste, 7 Abende (K.-o. mit 8, jeder trifft jeden einmal im
  Viertelfinale), danach Play-offs der Top 4.
Die Matches des eigenen Spielers werden echt gespielt, alle anderen kurz simuliert."""
import json
import math
import os
import random
import time

import wm

HIER = os.path.dirname(os.path.abspath(__file__))
DATEI = os.path.join(HIER, "karriere.json")
VERSION = 2

SCHWIERIGKEIT = {"angepasst": (None, "An deinen Average angepasst"), "leicht": (0.70, "Leicht"), "mittel": (0.80, "Mittel"), "schwer": (0.90, "Schwer"), "echt": (1.0, "Echte Stärke")}

# art: pc/et (Pro Tour), major, wm, pl (Premier-League-Abend), plo (Play-offs)
# feld: Teilnehmer, ziele: First to … Legs pro Runde, preis: Preisgeld fuers Ausscheiden in Runde k (letzter = Sieger)
_PC = dict(art="pc", feld=32, ziele=[3, 3, 4, 4, 5], preis=[1000, 2000, 4000, 7000, 12000, 25000])
_ET = dict(art="et", feld=32, ziele=[3, 4, 4, 5, 5], preis=[1500, 3000, 5000, 9000, 15000, 35000])
_PL = dict(art="pl", feld=8, ziele=[6, 6, 7], preis=[0, 0, 0, 0])
KALENDER = [
    dict(_PC, id="pc1", name="Players Championship 1"),
    dict(_PL, id="pl1", name="Premier League · Abend 1", ort="Cardiff"),
    dict(id="uko", art="major", name="UK Open", feld=64, offen=True, ziele=[3, 3, 4, 4, 5, 6],
         preis=[2000, 4000, 6000, 10000, 20000, 50000, 120000]),
    dict(_PL, id="pl2", name="Premier League · Abend 2", ort="Glasgow"),
    dict(_ET, id="et1", name="European Darts Open", ort="Dortmund"),
    dict(_PL, id="pl3", name="Premier League · Abend 3", ort="Berlin"),
    dict(_PC, id="pc2", name="Players Championship 2"),
    dict(_PL, id="pl4", name="Premier League · Abend 4", ort="Rotterdam"),
    dict(_ET, id="et2", name="European Tour Hamburg", ort="Hamburg"),
    dict(_PL, id="pl5", name="Premier League · Abend 5", ort="Belfast"),
    dict(_PC, id="pc3", name="Players Championship 3"),
    dict(_PL, id="pl6", name="Premier League · Abend 6", ort="Manchester"),
    dict(_PL, id="pl7", name="Premier League · Abend 7", ort="Sheffield"),
    dict(id="plo", art="plo", name="Premier League · Play-offs", ort="London", feld=4, ziele=[8, 10], preis=[0, 0, 0]),
    dict(id="wmp", art="major", name="World Matchplay", feld=16, quali=16, ziele=[5, 6, 7, 8],
         preis=[15000, 25000, 50000, 100000, 200000]),
    dict(id="wgp", art="major", name="World Grand Prix", feld=16, quali=16, double_in=True, ziele=[4, 5, 6, 7],
         preis=[12000, 25000, 40000, 80000, 150000]),
    dict(_PC, id="pc4", name="Players Championship 4"),
    dict(id="gs", art="major", name="Grand Slam of Darts", feld=16, gruppen=True, gruppen_ziel=4, ziele=[5, 6, 7],
         preis=[10000, 25000, 50000, 80000, 150000]),
    dict(id="pcf", art="major", name="Players Championship Finals", feld=32, protour=32, ziele=[3, 4, 5, 6, 7],
         preis=[5000, 10000, 15000, 30000, 60000, 120000]),
    dict(id="wm", art="wm", name="Weltmeisterschaft", feld=64, ziele=[3, 3, 4, 4, 5, 7],
         preis=[15000, 25000, 35000, 60000, 120000, 250000, 500000]),
]
QSCHOOL = [dict(id="qs1", art="qs", name="Q-School · Tag 1", feld=64, ziele=[3] * 6, preis=[0] * 7),
           dict(id="qs2", art="qs", name="Q-School · Tag 2", feld=64, ziele=[3] * 6, preis=[0] * 7)]
CHALLENGE = dict(art="ct", feld=16, ziele=[3, 3, 4, 4], preis=[200, 500, 1000, 2000, 4000])
TITEL_NAMEN = {"uko": "UK Open", "wmp": "World Matchplay", "wgp": "World Grand Prix", "gs": "Grand Slam",
               "pcf": "Players Championship Finals", "wm": "World", "plo": "Premier League"}
ERFOLGE = [("tourcard", "Tour Card"), ("halbfinale", "Erstes Halbfinale"), ("finale", "Erstes Finale"),
           ("titel", "Erster Titel"), ("top32", "Top 32"), ("top16", "Top 16"), ("pl", "Premier League"),
           ("major", "Major-Titel"), ("top4", "Top 4"), ("weltmeister", "Weltmeister"), ("nr1", "Nummer 1")]

# Namen fuer die ausgedachten Nachwuchsspieler (je Nation)
NAMEN = {
    "ENG": (["Jack", "Callum", "Liam", "Harry", "Kieran", "Ben", "Josh", "Connor", "Tom", "Ryan", "Danny", "Lewis",
             "Jordan", "Scott", "Adam", "Sam", "Jamie", "Owen"],
            ["Walsh", "Barker", "Holt", "Fenwick", "Pryce", "Ashworth", "Bramley", "Doherty", "Kettle", "Marsh",
             "Gibbs", "Oakley", "Hartley", "Pickering", "Stokes", "Tanner", "Whitby", "Lomax", "Crane", "Elland"]),
    "NED": (["Jelle", "Bram", "Sven", "Niels", "Ruben", "Thijs", "Daan", "Joost", "Stijn", "Mees"],
            ["de Boer", "Visser", "van Dijk", "Bakker", "Mulder", "de Wit", "van Leeuwen", "Kuiper", "Smit", "Brouwer"]),
    "GER": (["Lukas", "Jonas", "Tim", "Nico", "Felix", "Marvin", "Dennis", "Kevin", "Jan", "Sebastian"],
            ["Brandt", "Krüger", "Lehmann", "Hartmann", "Vogt", "Seidel", "Kühn", "Albrecht", "Busch", "Winter"]),
    "SCO": (["Euan", "Craig", "Fraser", "Ross", "Calum"], ["McAllister", "Fraser", "Munro", "Kerr", "Baird"]),
    "WAL": (["Rhys", "Dylan", "Owain", "Gethin"], ["Pritchard", "Lloyd", "Howells", "Bevan"]),
    "NIR": (["Ciaran", "Ryan", "Conor"], ["McAuley", "Quinn", "Devlin"]),
    "IRL": (["Cian", "Darragh", "Eoin"], ["Byrne", "Kavanagh", "Doyle"]),
    "BEL": (["Wout", "Jens", "Seppe"], ["Peeters", "Claes", "Wouters"]),
    "AUT": (["Florian", "Lukas", "Matthias"], ["Gruber", "Huber", "Pichler"]),
    "POL": (["Kacper", "Jakub", "Mateusz"], ["Nowak", "Kowalczyk", "Wiśniewski"]),
    "SWE": (["Oskar", "Viktor"], ["Lindqvist", "Berg"]),
    "AUS": (["Mitch", "Kane", "Brodie"], ["Fletcher", "Dawson", "Rourke"]),
    "CZE": (["Tomáš", "Jakub"], ["Novák", "Dvořák"]),
    "SUI": (["Noah", "Luca"], ["Meier", "Brunner"]),
}
NATIONEN_GEWICHT = [("ENG", 30), ("NED", 14), ("GER", 12), ("SCO", 6), ("WAL", 5), ("NIR", 4), ("IRL", 4),
                    ("BEL", 5), ("AUT", 4), ("POL", 4), ("SWE", 3), ("AUS", 4), ("CZE", 3), ("SUI", 2)]


def rundennamen(feld):
    n = int(math.log2(feld))
    hinten = ["Achtelfinale", "Viertelfinale", "Halbfinale", "Finale"][-min(4, n):]
    return [f"Runde {i + 1}" for i in range(n - len(hinten))] + hinten


# ------------------------------------------------------------ Turnier-Designs (TV-Look je Turnier)
def design(art, tid=None):
    tid = tid or ""
    if art in ("pl", "plo"):
        return "pl"
    if art == "wm":
        return "wm"
    if art == "qs":
        return "qs"
    if art in ("pc", "ct"):
        return "pc"
    if art == "et":
        return "et"
    return {"wmp": "mp", "uko": "uko", "wgp": "wgp", "gs": "gs", "pcf": "pcf"}.get(tid)


# ------------------------------------------------------------ Speichern
def laden():
    try:
        k = json.load(open(DATEI, encoding="utf-8"))
    except Exception:
        return None
    if k.get("v") != VERSION:
        _migrieren(k)
        speichern(k)
    return k


def speichern(k):
    with open(DATEI, "w", encoding="utf-8") as f:
        json.dump(k, f, ensure_ascii=False)


def loeschen():
    if os.path.exists(DATEI):
        os.remove(DATEI)


# ------------------------------------------------------------ Anlegen
def _namen_erzeugen(rng, anzahl, belegt):
    nationen = [n for n, g in NATIONEN_GEWICHT for _ in range(g)]
    aus = []
    while len(aus) < anzahl:
        land = rng.choice(nationen)
        vor, nach = NAMEN[land]
        n = f"{rng.choice(vor)} {rng.choice(nach)}"
        if n in belegt:
            continue
        belegt.add(n)
        aus.append((n, land))
    return aus


def _nachwuchs_anlegen(k, rng):
    """~60 Nachwuchsspieler mit Tour Card (fuellen die Tour auf 128) und ~70 ohne (Q-School, Challenge Tour)."""
    pros = wm.profis(True)
    belegt = {p["name"] for p in pros} | {k["name"]}
    mit_karte = max(0, 127 - len(pros))
    k["spieler"] = {}
    for i, (n, land) in enumerate(_namen_erzeugen(rng, mit_karte + 70, belegt)):
        karte = i < mit_karte
        avg = rng.uniform(80, 88) if karte else rng.uniform(70, 84)
        k["spieler"][n] = dict(land=land, avg=round(avg, 1), karte=karte, karte_seit=k["saison"] - rng.randint(0, 1),
                               talent=round(rng.uniform(-0.3, 1.6), 2))
        if karte:
            k["oom"][n] = [[k["saison"] - 1, int(24000 * 0.97 ** i / 100) * 100, "Vorsaison", "pc"]]


def _amateure(k, rng, mindestens):
    """Spieler ohne Tour Card; werden es zu wenige, kommen neue Nachwuchsspieler dazu."""
    am = [n for n, s in k["spieler"].items() if not s["karte"]]
    if len(am) < mindestens:
        belegt = {p["name"] for p in wm.profis(True)} | set(k["spieler"]) | {k["name"]}
        for n, land in _namen_erzeugen(rng, mindestens - len(am) + 10, belegt):
            k["spieler"][n] = dict(land=land, avg=round(rng.uniform(70, 84), 1), karte=False, karte_seit=0,
                                   talent=round(rng.uniform(-0.3, 1.6), 2))
            am.append(n)
    return am


def neu(cfg):
    pros = wm.profis(True)
    pros.sort(key=lambda p: -p["avg"])
    oom = {}
    for r, p in enumerate(pros):
        start = int(1_400_000 * 0.94 ** r / 1000) * 1000
        oom[p["name"]] = [[-1, start // 2, "Vorsaison", "major"], [0, start - start // 2, "Vorsaison", "major"]]
    name = (cfg.get("name") or "Spieler").strip()
    oom[name] = []
    direkt = cfg.get("einstieg") == "direkt"
    k = dict(v=VERSION, name=name, spitzname=(cfg.get("spitzname") or "").strip(), land=cfg.get("land") or "GER",
             schwierigkeit=cfg.get("schwierigkeit") if cfg.get("schwierigkeit") in SCHWIERIGKEIT else "angepasst",
             niveau=max(20, min(110, int(cfg.get("niveau") or 60))), walkon=cfg.get("walkon") or None,
             saison=1, idx=0, oom=oom, turnier=None, ergebnisse=[], erfolge={}, titel=[], rang_vorher=None,
             erstellt=time.time(), seed=random.randrange(10 ** 9), karte=direkt, karte_seit=1,
             phase="saison" if direkt else "qschool", qs_idx=0, ct={}, pl=None, meldungen=[])
    rng = random.Random(k["seed"])
    _nachwuchs_anlegen(k, rng)
    if k["karte"]:
        k["erfolge"]["tourcard"] = time.time()
    _pl_aufstellen(k)
    k["rang_vorher"] = rang(k, name)
    speichern(k)
    return k


def _migrieren(k):
    """Karriere aus der ersten Version (7 Turniere) in die neue Saison-Struktur uebernehmen."""
    rng = random.Random(k.get("seed", 1))
    for n, eintraege in k["oom"].items():
        for e in eintraege:
            if len(e) < 4:
                e.append("major")
    alt_idx = k.get("idx", 0)
    k.update(v=VERSION, karte=True, karte_seit=k.get("saison", 1), phase="saison", qs_idx=0, ct={}, pl=None,
             meldungen=[])
    k.setdefault("spieler", {})
    if not k["spieler"]:
        _nachwuchs_anlegen(k, rng)
    # laufendes Turnier der alten Version verwerfen, an passender Stelle im neuen Kalender weitermachen
    alt_ids = ["pc1", "et1", "uko", "pc2", "wmp", "et2", "wm"]
    ziel = alt_ids[min(alt_idx, len(alt_ids) - 1)]
    k["idx"] = next(i for i, e in enumerate(KALENDER) if e["id"] == ziel)
    k["turnier"] = None
    k["erfolge"].setdefault("tourcard", time.time())
    _pl_aufstellen(k)


# ------------------------------------------------------------ Ranglisten
def _art_von(e):
    return e[3] if len(e) > 3 else "major"


def geld(k, name):
    return sum(e[1] for e in k["oom"].get(name, []) if e[0] >= k["saison"] - 1)


def protour_geld(k, name):
    return sum(e[1] for e in k["oom"].get(name, []) if e[0] == k["saison"] and _art_von(e) in ("pc", "et"))


def tour_spieler(k):
    """Alle mit Tour Card: Profis (immer), Nachwuchs mit Karte, man selbst mit Karte."""
    namen = [p["name"] for p in wm.profis(True)]
    namen += [n for n, s in k.get("spieler", {}).items() if s["karte"]]
    if k.get("karte", True):
        namen.append(k["name"])
    return namen


def tabelle(k):
    """Weltrangliste: alle Spieler mit Tour Card (plus man selbst), nach Preisgeld."""
    namen = set(tour_spieler(k)) | {k["name"]}
    return sorted(namen, key=lambda n: (-geld(k, n), n))


def protour_tabelle(k):
    namen = set(tour_spieler(k))
    return sorted(namen, key=lambda n: (-protour_geld(k, n), -geld(k, n), n))


def rang(k, name):
    tab = tabelle(k)
    return tab.index(name) + 1 if name in tab else len(tab) + 1


def protour_rang(k, name):
    tab = protour_tabelle(k)
    return tab.index(name) + 1 if name in tab else None


def _pros(k):
    return {p["name"]: p for p in wm.profis(True)}


def info(k, name):
    """Land, Spitzname, Average eines Gegners (Profi oder Nachwuchs)."""
    p = _pros(k).get(name)
    if p:
        import pairs
        return dict(land=p.get("land") or pairs.NATION.get(name, ""), spitzname=p.get("spitzname", ""), avg=p["avg"], profi=True)
    s = k.get("spieler", {}).get(name)
    if s:
        return dict(land=s["land"], spitzname="", avg=s["avg"], profi=False)
    return dict(land="", spitzname="", avg=60, profi=False)


def staerke(k, name):
    """Average, mit dem ein Gegner in dieser Karriere wirft (nach Schwierigkeit skaliert)."""
    if name == k["name"]:
        return float(k.get("niveau") or 60)
    avg = info(k, name)["avg"]
    if k["schwierigkeit"] == "angepasst":
        # um den eigenen Average herum: Littler (103) ~ 7 besser als du, Profis um dich herum, Nachwuchs darunter
        return round(max(20.0, min(112.0, float(k.get("niveau") or 60) + (avg - 96))), 1)
    return round(avg * SCHWIERIGKEIT[k["schwierigkeit"]][0], 1)


# ------------------------------------------------------------ Premier League
def _pl_aufstellen(k):
    """Top 8 der Weltrangliste spielen die Premier League dieser Saison."""
    tn = tabelle(k)[:8]
    k["pl"] = dict(saison=k["saison"], teilnehmer=tn, punkte={n: 0 for n in tn}, legs={n: 0 for n in tn},
                   abend=0, abend_sieger=[], champion=None)


def pl_tabelle(k):
    pl = k.get("pl")
    if not pl:
        return []
    return sorted(pl["teilnehmer"], key=lambda n: (-pl["punkte"][n], -pl["legs"][n], rang(k, n)))


def _pl_paare(teilnehmer, abend):
    """Rundenturnier-Schema (Kreisverfahren): an 7 Abenden trifft jeder jeden einmal im Viertelfinale."""
    t = list(teilnehmer)
    fest, rest = t[0], t[1:]
    rest = rest[abend % 7:] + rest[:abend % 7]
    runde = [fest] + rest
    return [(runde[i], runde[7 - i]) for i in range(4)]


def _in_pl(k):
    return bool(k.get("pl")) and k["name"] in k["pl"]["teilnehmer"]


# ------------------------------------------------------------ Turniere
def aktuelles_event(k):
    if k.get("phase") == "qschool":
        return QSCHOOL[k.get("qs_idx", 0)]
    return KALENDER[k["idx"]]


def _feld(k, e, rng):
    """Teilnehmer eines Turniers (eigener Spieler nur, wenn er sich qualifiziert hat)."""
    ich = k["name"]
    tab = tabelle(k)
    if e["art"] == "qs":
        mit = not k.get("karte")
        amateure = _amateure(k, rng, e["feld"] - (1 if mit else 0))
        rng.shuffle(amateure)
        return amateure[:e["feld"] - (1 if mit else 0)] + ([ich] if mit else [])
    if e["art"] in ("pl", "plo"):
        return None
    if e.get("quali"):
        return tab[:e["quali"]]
    if e.get("protour"):
        return protour_tabelle(k)[:e["protour"]]
    if e.get("gruppen"):
        feld = tab[:8]
        feld += [n for n in protour_tabelle(k) if n not in feld][:e["feld"] - 8]
        return feld
    if e["art"] == "wm":
        feld = tab[:40]
        feld += [n for n in protour_tabelle(k) if n not in feld][:24]
        return feld
    tour = [n for n in tab if n != ich]
    if e.get("offen"):
        # UK Open: die Besten der Tour plus ausgeloste Tour-Spieler und Amateure, man selbst immer dabei
        amateure = _amateure(k, rng, 40)
        sicher = tour[:32]
        rest = rng.sample(tour[32:] + amateure, e["feld"] - 1 - len(sicher))
        return sicher + rest + [ich]
    sicher = tour[:e["feld"] // 2]
    rest = rng.sample(tour[e["feld"] // 2:], e["feld"] - len(sicher) - (1 if k.get("karte") else 0))
    return sicher + rest + ([ich] if k.get("karte") else [])


def _ko_turnier(e, feld, name, rng, paare=None, mensch_name=None):
    if paare is None:
        rng.shuffle(feld)
        paare = [(feld[2 * i], feld[2 * i + 1]) for i in range(len(feld) // 2)]
    runde0 = [dict(a=a, b=b, sieger=None, stand=None) for a, b in paare]
    teilnehmer = [x for p in paare for x in p]
    mensch = mensch_name in teilnehmer
    return dict(id=e["id"], art=e["art"], name=name, feld=len(teilnehmer), ziele=list(e["ziele"]),
                preis=list(e["preis"]), double_in=bool(e.get("double_in")), runden=[runde0], runde=0,
                mensch=mensch, raus=not mensch, fertig=False, sieger=None, ort=e.get("ort"))


def turnier_starten(k):
    """Naechstes Event auslosen (Q-School, Turnier, Premier-League-Abend, Challenge Tour)."""
    e = aktuelles_event(k)
    rng = random.Random(k["seed"] + k["saison"] * 100 + k["idx"] * 7 + k.get("qs_idx", 0))
    ich = k["name"]
    if e["art"] == "pl":
        pl = k["pl"]
        paare = _pl_paare(pl["teilnehmer"], pl["abend"])
        t = _ko_turnier(e, None, e["name"], rng, paare=paare, mensch_name=ich)
    elif e["art"] == "plo":
        top = pl_tabelle(k)[:4]
        t = _ko_turnier(e, None, e["name"], rng, paare=[(top[0], top[3]), (top[1], top[2])], mensch_name=ich)
    elif e["art"] in ("pc", "et") and not k.get("karte"):
        # ohne Tour Card: das Turnier laeuft ohne einen, man selbst spielt Challenge Tour
        haupt = _ko_turnier(e, _feld(k, e, rng), e["name"], rng)
        k["turnier"] = haupt
        _weiter_sim(k, rng)
        nr = sum(1 for x in KALENDER[:k["idx"] + 1] if x["art"] in ("pc", "et"))
        feld = rng.sample(_amateure(k, rng, 15), CHALLENGE["feld"] - 1) + [ich]
        t = _ko_turnier(dict(CHALLENGE, id="ct"), feld, f"Challenge Tour {nr}", rng, mensch_name=ich)
    elif e.get("gruppen"):
        feld = _feld(k, e, rng)
        rng.shuffle(feld)
        t = dict(id=e["id"], art=e["art"], name=e["name"], feld=16, ziele=list(e["ziele"]), preis=list(e["preis"]),
                 double_in=False, runden=[], runde=0, mensch=ich in feld, raus=ich not in feld, fertig=False,
                 sieger=None, gruppen=[], gruppen_ziel=e["gruppen_ziel"])
        for g in range(4):
            sp = feld[4 * g:4 * g + 4]
            spiele = [dict(a=sp[a], b=sp[b], sieger=None, stand=None) for a, b in
                      ((0, 1), (2, 3), (0, 2), (1, 3), (0, 3), (1, 2))]
            t["gruppen"].append(dict(name="ABCD"[g], spieler=sp, spiele=spiele))
    else:
        t = _ko_turnier(e, _feld(k, e, rng), e["name"], rng, mensch_name=ich)
    k["turnier"] = t
    weiter(k)
    speichern(k)
    return t


def _sim(k, a, b, ziel, rng):
    """Kurze Simulation: Leg fuer Leg nach Staerke."""
    sa, sb = staerke(k, a) * rng.gauss(1, 0.04), staerke(k, b) * rng.gauss(1, 0.04)
    p = 1 / (1 + math.exp(-(sa - sb) / 9))
    la = lb = 0
    while la < ziel and lb < ziel:
        if rng.random() < p:
            la += 1
        else:
            lb += 1
    return (a if la > lb else b), [la, lb]


def _gruppen_tabelle(g):
    st = {n: [0, 0] for n in g["spieler"]}      # Siege, Legdifferenz
    for m in g["spiele"]:
        if m["sieger"]:
            st[m["sieger"]][0] += 1
            st[m["a"]][1] += m["stand"][0] - m["stand"][1]
            st[m["b"]][1] += m["stand"][1] - m["stand"][0]
    return sorted(g["spieler"], key=lambda n: (-st[n][0], -st[n][1])), st


def naechstes_match(k):
    """Das naechste Match des eigenen Spielers (oder None)."""
    t = k.get("turnier")
    if not t or t["fertig"] or t["raus"]:
        return None
    ich = k["name"]
    if t.get("gruppen") and not t["runden"]:
        for g in t["gruppen"]:
            for i, m in enumerate(g["spiele"]):
                if m["sieger"] is None and ich in (m["a"], m["b"]):
                    gegner = m["b"] if m["a"] == ich else m["a"]
                    nr = sum(1 for x in g["spiele"][:i + 1] if ich in (x["a"], x["b"]))
                    return dict(gruppe=g["name"], index=i, runde=-1, rundenname=f"Gruppe {g['name']} · Spiel {nr}",
                                gegner=gegner, ziel=t["gruppen_ziel"], turnier=t["name"], staerke=staerke(k, gegner),
                                double_in=False, art=t["art"])
        return None
    r = t["runde"]
    for i, m in enumerate(t["runden"][r]):
        if m["sieger"] is None and ich in (m["a"], m["b"]):
            gegner = m["b"] if m["a"] == ich else m["a"]
            return dict(index=i, runde=r, rundenname=rundennamen(t["feld"])[r], gegner=gegner, ziel=t["ziele"][r],
                        turnier=t["name"], staerke=staerke(k, gegner), double_in=t.get("double_in", False),
                        art=t["art"])
    return None


def _weiter_sim(k, rng):
    t = k["turnier"]
    ich = k["name"]
    while True:
        if t.get("gruppen") and not t["runden"]:
            for g in t["gruppen"]:
                for m in g["spiele"]:
                    if m["sieger"] is None and ich not in (m["a"], m["b"]):
                        m["sieger"], m["stand"] = _sim(k, m["a"], m["b"], t["gruppen_ziel"], rng)
            if any(m["sieger"] is None for g in t["gruppen"] for m in g["spiele"]):
                return
            p = [_gruppen_tabelle(g)[0] for g in t["gruppen"]]
            paare = [(p[0][0], p[1][1]), (p[1][0], p[0][1]), (p[2][0], p[3][1]), (p[3][0], p[2][1])]
            t["runden"] = [[dict(a=a, b=b, sieger=None, stand=None) for a, b in paare]]
            t["feld"] = 8
            if t["mensch"] and ich not in [x for pr in paare for x in pr]:
                t["raus"] = True
            continue
        r = t["runde"]
        runde = t["runden"][r]
        for m in runde:
            if m["sieger"] is None and ich not in (m["a"], m["b"]):
                m["sieger"], m["stand"] = _sim(k, m["a"], m["b"], t["ziele"][r], rng)
        if any(m["sieger"] is None for m in runde):
            return          # eigenes Match steht noch aus
        if len(runde) == 1:
            t["fertig"], t["sieger"] = True, runde[0]["sieger"]
            _abrechnen(k)
            return
        t["runden"].append([dict(a=runde[2 * i]["sieger"], b=runde[2 * i + 1]["sieger"], sieger=None, stand=None)
                            for i in range(len(runde) // 2)])
        t["runde"] += 1


def weiter(k):
    """Simuliert alles, was ohne den eigenen Spieler gespielt werden kann."""
    t = k["turnier"]
    if not t or t["fertig"]:
        return
    rng = random.Random(k["seed"] + k["saison"] * 1000 + k["idx"] * 10 + t["runde"] + int(time.time()))
    _weiter_sim(k, rng)


def eintragen(k, gewonnen, stand):
    """Ergebnis des eigenen Matches eintragen und weitersimulieren."""
    nm = naechstes_match(k)
    if not nm:
        return
    t = k["turnier"]
    if nm["runde"] == -1:
        m = next(g for g in t["gruppen"] if g["name"] == nm["gruppe"])["spiele"][nm["index"]]
    else:
        m = t["runden"][nm["runde"]][nm["index"]]
    m["sieger"] = k["name"] if gewonnen else nm["gegner"]
    eigen, gegen = stand
    m["stand"] = [eigen, gegen] if m["a"] == k["name"] else [gegen, eigen]
    if not gewonnen and nm["runde"] != -1:
        t["raus"] = True
    weiter(k)
    speichern(k)


def _ausgeschieden_in(t, name):
    """Runde, in der name ausgeschieden ist (0 = erste Runde bzw. Gruppenphase), Siegrunde = len(preis)-1."""
    versatz = 1 if t.get("gruppen") else 0
    if t.get("gruppen") and name in [x for g in t["gruppen"] for x in g["spieler"]] \
            and name not in [x for m in (t["runden"][0] if t["runden"] else []) for x in (m["a"], m["b"])]:
        return 0
    for r, runde in enumerate(t["runden"]):
        for m in runde:
            if name in (m["a"], m["b"]) and m["sieger"] and m["sieger"] != name:
                return r + versatz
    return len(t["runden"]) + versatz if t["sieger"] == name else None


def _teilnehmer(t):
    namen = {m["a"] for m in t["runden"][0]} | {m["b"] for m in t["runden"][0]} if t["runden"] else set()
    for g in t.get("gruppen") or []:
        namen |= set(g["spieler"])
    return namen


def _abrechnen(k):
    t = k["turnier"]
    ich = k["name"]
    jetzt = time.time()
    e = k["erfolge"]
    if t["art"] == "ct":
        for n in _teilnehmer(t):
            r = _ausgeschieden_in(t, n)
            if r is not None:
                k["ct"][n] = k["ct"].get(n, 0) + t["preis"][min(r, len(t["preis"]) - 1)]
    elif t["art"] == "qs":
        # Halbfinalisten bekommen die Tour Card
        halbfinale = [x for m in t["runden"][-2] for x in (m["a"], m["b"])] if len(t["runden"]) >= 2 else []
        for n in halbfinale:
            if n == ich:
                if not k.get("karte"):
                    k["karte"], k["karte_seit"] = True, k["saison"]
                    e.setdefault("tourcard", jetzt)
                    k["meldungen"].append(f"Tour Card gewonnen! Ab jetzt spielst du auf der Tour.")
            elif n in k["spieler"]:
                k["spieler"][n].update(karte=True, karte_seit=k["saison"])
    elif t["art"] in ("pl", "plo"):
        pl = k["pl"]
        if t["art"] == "pl":
            for n in _teilnehmer(t):
                r = _ausgeschieden_in(t, n)
                pl["punkte"][n] += {1: 2, 2: 3, 3: 5}.get(r, 0)
            for runde in t["runden"]:
                for m in runde:
                    pl["legs"][m["a"]] += m["stand"][0] - m["stand"][1]
                    pl["legs"][m["b"]] += m["stand"][1] - m["stand"][0]
            pl["abend"] += 1
            pl["abend_sieger"].append(t["sieger"])
        else:
            pl["champion"] = t["sieger"]
            if t["sieger"] == ich:
                k["titel"].append(dict(saison=k["saison"], turnier="Premier League", id="plo"))
                e.setdefault("titel", jetzt)
                e.setdefault("major", jetzt)
    else:
        for n in _teilnehmer(t):
            r = _ausgeschieden_in(t, n)
            if r is None:
                continue
            k["oom"].setdefault(n, []).append([k["saison"], t["preis"][min(r, len(t["preis"]) - 1)], t["name"], t["art"]])
    eigen = _ausgeschieden_in(t, ich) if t["mensch"] else None
    namen = (["Gruppenphase"] + rundennamen(8) if t.get("gruppen") else rundennamen(t["feld"])) + ["Sieg"]
    betrag = t["preis"][min(eigen, len(t["preis"]) - 1)] if eigen is not None else 0
    k["ergebnisse"].append(dict(saison=k["saison"], idx=k["idx"], id=t["id"], turnier=t["name"], art=t["art"],
                                dabei=t["mensch"], erreicht=namen[eigen] if eigen is not None else None,
                                betrag=betrag, sieger=t["sieger"]))
    if eigen is not None and t["art"] not in ("qs", "ct"):
        bis_ende = len(namen) - 1 - eigen
        if bis_ende <= 2:
            e.setdefault("halbfinale", jetzt)
        if bis_ende <= 1:
            e.setdefault("finale", jetzt)
        if t["sieger"] == ich and t["art"] not in ("pl", "plo"):
            e.setdefault("titel", jetzt)
            k["titel"].append(dict(saison=k["saison"], turnier=t["name"], id=t["id"]))
            if t["art"] in ("major", "wm"):
                e.setdefault("major", jetzt)
            if t["art"] == "wm":
                e.setdefault("weltmeister", jetzt)
    if k.get("karte"):
        rg = rang(k, ich)
        for grenze, key in ((32, "top32"), (16, "top16"), (4, "top4"), (1, "nr1")):
            if rg <= grenze:
                e.setdefault(key, jetzt)
    if _in_pl(k):
        e.setdefault("pl", jetzt)


def _saisonende(k):
    """Nach der WM: Tour Cards, Challenge Tour, Entwicklung der Nachwuchsspieler, neue Premier League."""
    rng = random.Random(k["seed"] + k["saison"] * 31)
    tab = tabelle(k)
    top64 = set(tab[:64])
    ich = k["name"]
    k["meldungen"] = []
    # Challenge Tour: die zwei Besten bekommen eine Tour Card
    ct = sorted(k["ct"].items(), key=lambda x: -x[1])[:2]
    for n, _ in ct:
        if n == ich:
            k["karte"], k["karte_seit"] = True, k["saison"] + 1
            k["erfolge"].setdefault("tourcard", time.time())
            k["meldungen"].append("Challenge Tour unter den besten zwei: Tour Card gewonnen!")
        elif n in k["spieler"]:
            k["spieler"][n].update(karte=True, karte_seit=k["saison"] + 1)
    k["ct"] = {}
    # Tour Card verlieren: nach 2 Saisons nicht in den Top 64
    for n, s in k["spieler"].items():
        if s["karte"] and k["saison"] - s["karte_seit"] >= 1 and n not in top64:
            s["karte"] = False
    if k.get("karte") and k["saison"] - k.get("karte_seit", 1) >= 1 and ich not in top64:
        k["karte"] = False
        k["meldungen"].append("Nicht in den Top 64: Tour Card verloren. Zurück in die Q-School!")
    # Nachwuchs entwickelt sich
    for s in k["spieler"].values():
        s["avg"] = round(max(65.0, min(101.0, s["avg"] + rng.gauss(s.get("talent", 0.5), 1.3))), 1)


def naechstes_turnier(k):
    """Nach einem fertigen Event weiter: Q-School-Tag, naechstes Turnier, am Saisonende in die neue Saison.
    Premier-League-Abende ohne einen selbst werden still simuliert."""
    t = k.get("turnier")
    if t and not t["fertig"]:
        return
    k["rang_vorher"] = rang(k, k["name"])
    k["turnier"] = None
    if k.get("phase") == "qschool":
        if k.get("karte") or k.get("qs_idx", 0) >= len(QSCHOOL) - 1:
            # restliche Q-School-Tage ohne einen selbst simulieren, dann geht die Saison los
            while k.get("qs_idx", 0) < len(QSCHOOL) - 1:
                k["qs_idx"] += 1
                _still_simulieren(k)
            if not k.get("karte"):
                k["meldungen"] = ["Keine Tour Card – diese Saison spielst du Challenge Tour und die UK Open. "
                                  "Die zwei Besten der Challenge Tour bekommen am Saisonende eine Tour Card."]
            k["phase"], k["qs_idx"], k["idx"] = "saison", 0, 0
        else:
            k["qs_idx"] += 1
        speichern(k)
        return
    k["idx"] += 1
    if k["idx"] >= len(KALENDER):
        _saisonende(k)
        k["idx"] = 0
        k["saison"] += 1
        _pl_aufstellen(k)
        if not k.get("karte"):
            k["phase"], k["qs_idx"] = "qschool", 0
    # PL-Abende, Play-offs ohne einen selbst gleich simulieren
    while k.get("phase") == "saison" and KALENDER[k["idx"]]["art"] in ("pl", "plo") and not _in_pl(k):
        _still_simulieren(k)
        k["idx"] += 1
    speichern(k)


def _still_simulieren(k):
    turnier_starten(k)
    weiter(k)
    k["turnier"] = None


# ------------------------------------------------------------ MC: Erfolge beim Walk-on
_EINER = ["", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten", "eleven", "twelve",
          "thirteen", "fourteen", "fifteen", "sixteen", "seventeen", "eighteen", "nineteen"]
_ZEHNER = {2: "twenty", 3: "thirty", 4: "forty", 5: "fifty"}


def zahlwort(n):
    if n < 20:
        return _EINER[n]
    z, e = divmod(n, 10)
    return _ZEHNER.get(z, str(n)) + ("-" + _EINER[e] if e else "")


ZAHLWORT = {n: zahlwort(n) for n in range(2, 33)}
_PROTOUR_NAMEN = {"pc": "Players Championship", "et": "European Tour"}


def mc_titel(k, name, pl_abend=False):
    """Bis zu zwei Erfolge fuer die MC-Ansage, z. B. ["the world number one", "the reigning world champion"]."""
    kand = []
    rg = rang(k, name) if (name != k["name"] or k.get("karte")) else 999
    erg = k["ergebnisse"]
    if rg == 1:
        kand.append((1, "the world number one"))
    wms = [x for x in erg if x.get("id") == "wm"]
    if wms and wms[-1]["sieger"] == name:
        kand.append((2, "the reigning world champion"))
    plos = [x for x in erg if x.get("id") == "plo"]
    if plos and plos[-1]["sieger"] == name:
        kand.append((3, "the reigning Premier League champion"))
    # Major-Titel: mehrfach -> "the two-time ...", einmal -> Titelverteidiger ("reigning") oder "former"
    zaehler = {}
    for x in erg:
        if x.get("sieger") == name and x.get("id") in TITEL_NAMEN:
            zaehler[x["id"]] = zaehler.get(x["id"], 0) + 1
    for tid, n in sorted(zaehler.items(), key=lambda z: (-z[1], z[0] != "wm")):
        letzter = [x for x in erg if x.get("id") == tid][-1]
        tname = TITEL_NAMEN[tid] if tid != "wm" else "world"
        if n >= 2:
            kand.append((4, f"the {zahlwort(n)}-time {TITEL_NAMEN[tid]} champion"))
        elif letzter["sieger"] == name:
            if tid not in ("wm", "plo"):          # die beiden stehen schon oben
                kand.append((4.5, f"the reigning {tname} champion"))
        else:
            kand.append((7, f"the former {tname} champion"))
    if pl_abend and k.get("pl") and name in k["pl"]["teilnehmer"] and pl_tabelle(k)[0] == name and k["pl"]["abend"] > 0:
        kand.append((5, "the Premier League leader"))
    if 2 <= rg <= 8:
        kand.append((6, f"ranked number {zahlwort(rg)} in the world"))
    elif 9 <= rg <= 32:
        kand.append((8, f"ranked number {zahlwort(rg)} in the world"))
    # Pro-Tour-Siege (Players Championships, European Tour), auch ein einzelner
    for art, p in (("pc", 9), ("et", 9.5)):
        n = sum(1 for x in erg if x.get("art") == art and x.get("sieger") == name)
        if n == 1:
            kand.append((p, f"a {_PROTOUR_NAMEN[art]} winner"))
        elif n >= 2:
            kand.append((p, f"a {zahlwort(n)}-time {_PROTOUR_NAMEN[art]} winner"))
    kand.sort(key=lambda x: x[0])
    titel = [t for _, t in kand]
    # "Weltmeister" schlaegt "zweifacher Weltmeister" nicht doppelt
    if any("time World champion" in t for t in titel) and "the reigning world champion" in titel:
        titel.remove("the reigning world champion")
    return titel[:2]


# ------------------------------------------------------------ Volle Ranglisten (live) und Preisgeld
# Welche Turnierarten in welche Rangliste zaehlen
ZAEHLT_WELT = ("pc", "et", "major", "wm")
ZAEHLT_PRO = ("pc", "et")
GRENZEN_WELT = [(8, "Top 8 · Premier League"), (16, "Top 16 · World Matchplay & World Grand Prix"),
                (40, "Top 40 · WM-Startplatz"), (64, "Top 64 · Tour Card sicher")]
GRENZEN_PRO = [(32, "Top 32 · Players Championship Finals")]


def _laufend_gesichert(t):
    """Waehrend eines laufenden Turniers: {name: (sicheres Preisgeld, Status)} fuer alle Teilnehmer."""
    if not t or t.get("fertig") or t["art"] not in ZAEHLT_WELT:
        return {}
    namen = rundennamen(t["feld"]) if not t.get("gruppen") else ["Gruppenphase"] + rundennamen(8)
    kurz = {"Achtelfinale": "AF", "Viertelfinale": "VF", "Halbfinale": "HF", "Finale": "F", "Gruppenphase": "Gruppe"}
    versatz = 1 if t.get("gruppen") else 0
    aus = {}
    for n in _teilnehmer(t):
        r = _ausgeschieden_in(t, n)
        if r is not None:
            aus[n] = (t["preis"][min(r, len(t["preis"]) - 1)], "raus " + kurz.get(namen[r], namen[r].replace("Runde ", "R")))
            continue
        # noch dabei: sicher ist das Geld der Runde, in der er gerade steht
        r = 0
        for i, runde in enumerate(t["runden"]):
            if any(n in (m["a"], m["b"]) for m in runde):
                r = i + versatz
        status = "im " + namen[r] if namen[r] in ("Achtelfinale", "Viertelfinale", "Halbfinale", "Finale") else \
            ("in der Gruppe" if namen[r] == "Gruppenphase" else "in " + namen[r])
        aus[n] = (t["preis"][min(r, len(t["preis"]) - 1)], status)
    return aus


def volle_rangliste(k, art="welt"):
    """Ganze Weltrangliste bzw. Pro-Tour-Rangliste, waehrend eines Turniers mit dem schon sicheren Preisgeld."""
    ich = k["name"]
    pro = art == "pro"
    tab = protour_tabelle(k) if pro else tabelle(k)
    geldfn = protour_geld if pro else geld
    t = k.get("turnier")
    gesichert = _laufend_gesichert(t) if t and t["art"] in (ZAEHLT_PRO if pro else ZAEHLT_WELT) else {}
    if not pro and not k.get("karte"):
        tab = [n for n in tab if n != ich]
    live = {n: geldfn(k, n) + gesichert.get(n, (0, ""))[0] for n in tab}
    if pro:
        neu = sorted(tab, key=lambda n: (-live[n], -geld(k, n), n))
    else:
        neu = sorted(tab, key=lambda n: (-live[n], n))
    vorher = {n: i + 1 for i, n in enumerate(tab)}
    zeilen = []
    for i, n in enumerate(neu):
        inf = info(k, n) if n != ich else dict(land=k["land"])
        g = gesichert.get(n)
        zeilen.append(dict(platz=i + 1, name=n, land=inf.get("land", ""), ich=n == ich, geld=live[n],
                           plus=g[0] if g else None, status=g[1] if g else ("nicht dabei" if gesichert else ""),
                           diff=vorher[n] - (i + 1)))
    return dict(zeilen=zeilen, live=bool(gesichert), turnier=t["name"] if gesichert else None,
                grenzen=[dict(platz=p, text=tx) for p, tx in (GRENZEN_PRO if pro else GRENZEN_WELT) if p < len(neu)])


def _zaehlt_fuer(art):
    return {"pc": ["Weltrangliste", "Pro Tour"], "et": ["Weltrangliste", "Pro Tour"], "major": ["Weltrangliste"],
            "wm": ["Weltrangliste"], "ct": ["Challenge-Tour-Rangliste"], "qs": [], "pl": [], "plo": []}.get(art, [])


def preisgeld_info(k):
    """Preisgeld pro Runde fuer das laufende (oder naechste) Turnier, mit deinem Stand."""
    t = k.get("turnier")
    ich = k["name"]
    if t:
        art, name, preis = t["art"], t["name"], t["preis"]
        namen = (["Gruppenphase"] + rundennamen(8) if t.get("gruppen") else rundennamen(t["feld"])) + ["Sieg"]
        erreicht = aktuell = None
        if t.get("mensch"):
            r = _ausgeschieden_in(t, ich)
            if r is not None:
                erreicht = r
            else:
                aktuell = 0
                versatz = 1 if t.get("gruppen") else 0
                for i, runde in enumerate(t["runden"]):
                    if any(ich in (m["a"], m["b"]) for m in runde):
                        aktuell = i + versatz
    else:
        e = aktuelles_event(k)
        art, name = e["art"], e["name"]
        if art in ("pc", "et") and not k.get("karte"):
            art, name, preis = "ct", "Challenge Tour", CHALLENGE["preis"]
            namen = rundennamen(CHALLENGE["feld"]) + ["Sieg"]
        else:
            preis = e["preis"]
            namen = (["Gruppenphase"] + rundennamen(8) if e.get("gruppen") else rundennamen(e["feld"])) + ["Sieg"]
        erreicht = aktuell = None
    if art in ("pl", "plo"):
        hinweis = "Premier League: Punkte statt Preisgeld (Sieg 5 · Finale 3 · Halbfinale 2)."
        rund = []
    elif art == "qs":
        hinweis = "Q-School: kein Preisgeld. Wer das Halbfinale erreicht, bekommt die Tour Card."
        rund = []
    else:
        hinweis = "Betrag = was du bekommst, wenn du in dieser Runde ausscheidest."
        rund = [dict(name=n, betrag=preis[min(i, len(preis) - 1)]) for i, n in enumerate(namen)]
    return dict(turnier=name, art=art, design=design(art, (t or {}).get("id") or aktuelles_event(k).get("id")),
                zaehlt=_zaehlt_fuer(art), runden=rund, erreicht=erreicht, aktuell=aktuell, hinweis=hinweis)


# ------------------------------------------------------------ Anzeige
def _rangliste(k, tab, geldfn):
    ich = k["name"]
    eigen = tab.index(ich) if ich in tab else None
    zeilen = []
    zeigen = set(range(5))
    if eigen is not None:
        zeigen |= set(range(max(0, eigen - 2), min(len(tab), eigen + 3)))
    for i, n in enumerate(tab):
        if i in zeigen:
            inf = info(k, n) if n != ich else dict(land=k["land"])
            zeilen.append(dict(platz=i + 1, name=n, geld=geldfn(k, n), ich=n == ich, land=inf.get("land", "")))
        elif zeilen and not zeilen[-1].get("luecke"):
            zeilen.append(dict(luecke=True))
    return zeilen


def uebersicht(k):
    ich = k["name"]
    t = k.get("turnier")
    nm = naechstes_match(k)
    in_pl = _in_pl(k)
    kal = []
    for i, e in enumerate(KALENDER):
        if e["art"] in ("pl", "plo") and not in_pl:
            continue
        erg = next((x for x in k["ergebnisse"] if x["saison"] == k["saison"] and x["idx"] == i
                    and x.get("art") != "ct"), None)
        ct = next((x for x in k["ergebnisse"] if x["saison"] == k["saison"] and x["idx"] == i
                   and x.get("art") == "ct"), None)
        zeile = dict(name=e["name"], art=e["art"], id=e["id"], ort=e.get("ort"))
        if k.get("phase") == "qschool":
            zeile.update(status="", stand="offen")
        elif erg or ct:
            x = ct or erg
            if x.get("dabei"):
                status = x["erreicht"] or "–"
                if e["art"] == "pl":
                    status = {"Sieg": "Sieg · 5 Punkte", "Finale": "Finale · 3 Punkte",
                              "Halbfinale": "Halbfinale · 2 Punkte"}.get(status, status)
                if ct:
                    status = "Challenge Tour · " + status
            else:
                status = "ohne dich · Sieger " + (erg["sieger"] if erg else "")
            zeile.update(status=status, betrag=x["betrag"], stand="fertig", sieg=x["erreicht"] == "Sieg")
        elif i == k["idx"]:
            zeile.update(status="läuft" if t else "als Nächstes", stand="jetzt")
        else:
            bed = ""
            if e.get("quali"):
                bed = f"Top {e['quali']} Weltrangliste"
            elif e.get("protour"):
                bed = f"Top {e['protour']} Pro Tour"
            elif e.get("gruppen"):
                bed = "16 Spieler · Gruppen"
            elif e.get("double_in"):
                bed = "Double-In"
            zeile.update(status=bed, stand="offen")
        kal.append(zeile)
    if not in_pl:
        pl = k.get("pl") or {}
        fuehrer = pl_tabelle(k)[0] if pl.get("abend") else None
        kal.append(dict(name="Premier League", art="pl", id="pl", stand="info",
                        status=("ohne dich · " + (f"Spitze: {fuehrer}" if fuehrer else "Top 8 der Weltrangliste"))
                        if not pl.get("champion") else f"Sieger: {pl['champion']}"))
    vorschau = None
    if not t:
        e = aktuelles_event(k)
        dabei = True
        hinweis = ""
        if e["art"] in ("pc", "et") and not k.get("karte"):
            hinweis = "Ohne Tour Card spielst du parallel ein Challenge-Tour-Turnier (16 Spieler)."
        elif e.get("quali"):
            dabei = k.get("karte") and rang(k, ich) <= e["quali"]
            hinweis = f"Nur die Top {e['quali']} der Weltrangliste sind dabei."
        elif e.get("protour"):
            pr = protour_rang(k, ich)
            dabei = bool(pr) and pr <= e["protour"]
            hinweis = f"Nur die Top {e['protour']} der Pro-Tour-Rangliste sind dabei."
        elif e.get("gruppen") or e["art"] == "wm":
            dabei = k.get("karte") and ich in _feld(k, e, random.Random(0))
            hinweis = "Top 8 der Weltrangliste + die Besten der Pro Tour." if e.get("gruppen") else \
                "Top 40 der Weltrangliste + die 24 Besten der Pro Tour, die noch fehlen."
        elif e["art"] in ("pl", "plo"):
            dabei = in_pl
        elif e["art"] in ("pc", "et") and k.get("karte"):
            hinweis = ""
        ziele = e["ziele"]
        vorschau = dict(name=e["name"], art=e["art"], feld=e["feld"], dabei=bool(dabei), hinweis=hinweis,
                        ort=e.get("ort"), double_in=bool(e.get("double_in")),
                        format=" · ".join(f"First to {z}" for z in dict.fromkeys(ziele)),
                        preis=e["preis"][-1])
    turnier = None
    if t:
        namen = rundennamen(t["feld"])
        gruppen = None
        if t.get("gruppen"):
            gruppen = []
            for g in t["gruppen"]:
                reihe, st = _gruppen_tabelle(g)
                gruppen.append(dict(name=g["name"], tabelle=[dict(name=n, siege=st[n][0], legs=st[n][1]) for n in reihe],
                                    spiele=g["spiele"]))
        turnier = dict(name=t["name"], art=t["art"], id=t.get("id"), design=design(t["art"], t.get("id")), fertig=t["fertig"], raus=t["raus"], sieger=t["sieger"],
                       mensch=t["mensch"], runde=("Gruppenphase" if t.get("gruppen") and not t["runden"]
                                                  else namen[min(t["runde"], len(namen) - 1)]),
                       runden=[[dict(a=m["a"], b=m["b"], sieger=m["sieger"], stand=m["stand"]) for m in r]
                               for r in t["runden"]], rundennamen=namen, gruppen=gruppen)
    pl = k.get("pl")
    pl_info = None
    if pl:
        pl_info = dict(abend=pl["abend"], dabei=in_pl, champion=pl.get("champion"),
                       tabelle=[dict(name=n, punkte=pl["punkte"][n], legs=pl["legs"][n], ich=n == ich,
                                     land=(info(k, n) if n != ich else dict(land=k["land"]))["land"])
                                for n in pl_tabelle(k)])
    titel_mc = mc_titel(k, ich)
    return dict(name=ich, spitzname=k["spitzname"], land=k["land"], saison=k["saison"],
                schwierigkeit=SCHWIERIGKEIT[k["schwierigkeit"]][1], stufe=k["schwierigkeit"], niveau=k.get("niveau", 60),
                walkon=k.get("walkon"), phase=k.get("phase", "saison"),
                qs_tag=k.get("qs_idx", 0) + 1, karte=bool(k.get("karte")),
                rang=rang(k, ich) if k.get("karte") else None, rang_vorher=k.get("rang_vorher"),
                protour_rang=protour_rang(k, ich), geld=geld(k, ich), protour_geld=protour_geld(k, ich),
                tabelle=_rangliste(k, tabelle(k), geld), protour=_rangliste(k, protour_tabelle(k), protour_geld),
                kalender=kal, naechstes=nm, turnier=turnier, vorschau=vorschau, pl=pl_info,
                ct=sorted(k.get("ct", {}).items(), key=lambda x: -x[1])[:5] if not k.get("karte") else None,
                ct_geld=k.get("ct", {}).get(ich, 0), meldungen=k.get("meldungen", []), mc_titel=titel_mc,
                erfolge=[dict(name=n, erreicht=key in k["erfolge"]) for key, n in ERFOLGE], titel=k["titel"],
                anzahl=len(tabelle(k)), voll=dict(welt=volle_rangliste(k, "welt"), pro=volle_rangliste(k, "pro")),
                preisgeld=preisgeld_info(k))
