"""Pairs-WM (World Cup of Darts): 16 Nationen mit je 2 Spielern im K.-o.-System.
Achtelfinale und Viertelfinale: Doppel (gemeinsamer Rest, abwechselnd werfen).
Ab dem Halbfinale wie im Original: Einzel 1, Einzel 2 und bei 1:1 das Doppel."""
import json
import os
import random
import time

import bot
import wm
from spiel import Match

HIER = os.path.dirname(os.path.abspath(__file__))
SPIELSTAND = os.path.join(HIER, "pairs_spielstand.json")

LAENDER = {"GER": "Deutschland", "AUT": "Österreich", "SUI": "Schweiz", "NED": "Niederlande", "BEL": "Belgien",
           "ENG": "England", "SCO": "Schottland", "WAL": "Wales", "NIR": "Nordirland", "IRL": "Irland",
           "POL": "Polen", "AUS": "Australien", "CZE": "Tschechien", "SWE": "Schweden", "LAT": "Lettland",
           "JPN": "Japan"}

# Nationalitaet der Profis, falls in der Spielerliste kein Land eingetragen ist
NATION = {
    "Luke Littler": "ENG", "Luke Humphries": "ENG", "Gian van Veen": "NED", "Gerwyn Price": "WAL",
    "Jonny Clayton": "WAL", "James Wade": "ENG", "Michael van Gerwen": "NED", "Daryl Gurney": "NIR",
    "Stephen Bunting": "ENG", "Danny Noppert": "NED", "Gary Anderson": "SCO", "Ryan Searle": "ENG",
    "Wessel Nijman": "NED", "Chris Dobey": "ENG", "Ross Smith": "ENG", "Nathan Aspinall": "ENG",
    "Jermaine Wattimena": "NED", "Luke Woodhouse": "ENG", "Martin Schindler": "GER", "Damon Heta": "AUS",
    "Krzysztof Ratajski": "POL", "Dirk van Duijvenbode": "NED", "Mike De Decker": "BEL", "Rob Cross": "ENG",
    "Ryan Joyce": "ENG", "Cameron Menzies": "SCO", "Andrew Gilding": "ENG", "Dave Chisnall": "ENG",
    "Joe Cullen": "ENG", "Peter Wright": "SCO", "Ricky Evans": "ENG", "Josh Rock": "NIR", "Kevin Doets": "NED",
    "Gabriel Clemens": "GER", "Ricardo Pietreczko": "GER", "Dimitri Van den Bergh": "BEL", "Brendan Dolan": "NIR",
    "Mensur Suljović": "AUT", "Raymond van Barneveld": "NED", "Ritchie Edhouse": "ENG",
}
# Partner fuer Nationen, die in der WM-Liste nur einen (oder keinen) Profi haben
ERGAENZUNG = [
    dict(name="Rowby-John Rodriguez", land="AUT", avg=88), dict(name="Simon Whitlock", land="AUS", avg=88),
    dict(name="Adam Gawlas", land="CZE", avg=86), dict(name="Andreas Harrysson", land="SWE", avg=85),
    dict(name="Valters Melderis", land="LAT", avg=83), dict(name="Ryusei Azemoto", land="JPN", avg=86),
    dict(name="Stefan Bellmont", land="SUI", avg=83), dict(name="Alex Fehlmann", land="SUI", avg=81),
    dict(name="Keane Barry", land="IRL", avg=88), dict(name="William O'Connor", land="IRL", avg=88),
    dict(name="Kim Huybrechts", land="BEL", avg=89), dict(name="Sebastian Białecki", land="POL", avg=89),
]
RUNDEN = ["Achtelfinale", "Viertelfinale", "Halbfinale", "Finale"]
FORMATE = {"kurz": [3, 3, 3, 4], "mittel": [4, 4, 4, 5]}      # First to ... Legs pro Runde


def _paare(pool):
    """Die zwei staerksten Spieler je Nation."""
    nach = {}
    for p in pool:
        land = p.get("land") or NATION.get(p["name"], "")
        if land in LAENDER:
            nach.setdefault(land, []).append(dict(p, land=land))
    for e in ERGAENZUNG:
        liste = nach.setdefault(e["land"], [])
        if len(liste) < 2 and all(x["name"] != e["name"] for x in liste):
            liste.append(dict(e))
    return {l: sorted(v, key=lambda p: -float(p.get("avg", 0)))[:2] for l, v in nach.items() if len(v) >= 2}


def neu(cfg):
    land = cfg.get("land") if cfg.get("land") in LAENDER else "GER"
    menschen = [m for m in cfg.get("spieler", []) if (m.get("name") or "").strip()][:2]
    while len(menschen) < 2:
        menschen.append(dict(name="Spieler %d" % (len(menschen) + 1)))
    niveau = float(cfg.get("niveau", 60))
    angepasst = cfg.get("staerke") == "angepasst"
    teams = [dict(id="t0", land=land, name=LAENDER[land], mensch=True,
                  spieler=[dict(name=m["name"].strip(), spitzname=(m.get("spitzname") or "").strip(), mensch=True,
                                avg=niveau) for m in menschen])]
    paare = _paare(wm.profis(mit_reserve=True))
    for k, l in enumerate(x for x in LAENDER if x != land):
        if l not in paare:
            continue
        sp = []
        for p in paare[l]:
            avg = float(p.get("avg", 85))
            if angepasst:
                avg = max(20.0, min(112.0, niveau + (avg - 96) * 1.6))
            sp.append(dict(name=p["name"], spitzname=p.get("spitzname", ""), mensch=False, avg=round(avg, 1),
                           profil=wm.profil(p) or None))
        teams.append(dict(id="t%d" % (k + 1), land=l, name=LAENDER[l], mensch=False, spieler=sp))
    teams = teams[:16]
    # Setzliste nach Teamstaerke (Menschen nach Niveau)
    teams.sort(key=lambda t: -sum(p["avg"] for p in t["spieler"]))
    for k, t in enumerate(teams):
        t["setz"] = k + 1
    nach_setz = {t["setz"]: t["id"] for t in teams}
    ids = [nach_setz.get(s) for s in wm.setz_reihenfolge(16)]
    t = dict(erstellt=time.time(), format=cfg.get("format", "kurz"), teams=teams, runde=0, fertig=False,
             champion=None, runden=[[_spiel(ids[k], ids[k + 1], 0) for k in range(0, 16, 2)]])
    speichern(t)
    return t


def _spiel(a, b, runde):
    s = dict(a=a, b=b, sieger=None, stand=None)
    if runde >= 2:          # Halbfinale/Finale: Einzel, Einzel, (Doppel)
        s["teile"] = [dict(art="einzel", nr=0, sieger=None, stand=None), dict(art="einzel", nr=1, sieger=None, stand=None),
                      dict(art="doppel", nr=None, sieger=None, stand=None)]
        s["stand"] = [0, 0]
    return s


def speichern(t):
    with open(SPIELSTAND, "w", encoding="utf-8") as f:
        json.dump(t, f, ensure_ascii=False)


def laden():
    try:
        return json.load(open(SPIELSTAND, encoding="utf-8")) if os.path.exists(SPIELSTAND) else None
    except Exception:
        return None


def loeschen():
    if os.path.exists(SPIELSTAND):
        os.remove(SPIELSTAND)


def team(t, tid):
    return next((x for x in t["teams"] if x["id"] == tid), None)


def ziel(t, runde):
    return FORMATE.get(t["format"], FORMATE["kurz"])[runde]


def offener_teil(s):
    """Halbfinale/Finale: naechstes noch offenes Einzel/Doppel (Doppel nur bei 1:1)."""
    for k, te in enumerate(s.get("teile") or []):
        if te["sieger"] is None:
            if te["art"] == "doppel" and s["stand"][0] != s["stand"][1]:
                return None
            return k
    return None


def _bot_eintrag(p, rng=random):
    return dict(name=p["name"], bot_avg=p["avg"], profil=p.get("profil"), form=bot.form_wuerfeln(p.get("profil"), rng))


def match_spieler(t, s, teil=None):
    """Spielerlisten fuer ein Match: (spieler, teams) – teams ist None bei Einzeln."""
    A, B = team(t, s["a"]), team(t, s["b"])
    te = s["teile"][teil] if teil is not None else None
    if te and te["art"] == "einzel":
        return [A["spieler"][te["nr"]], B["spieler"][te["nr"]]], None
    return [dict(name=A["name"], land=A["land"]), dict(name=B["name"], land=B["land"])], [A["spieler"], B["spieler"]]


def simulieren(t, s, runde, teil=None, rng=random):
    sp, teams = match_spieler(t, s, teil)
    if teams:
        m = Match([dict(name=x["name"]) for x in sp], start=501, fmt="first", anzahl=ziel(t, runde),
                  teams=[[_bot_eintrag(p, rng) for p in tm] for tm in teams])
    else:
        m = Match([_bot_eintrag(p, rng) for p in sp], start=501, fmt="first", anzahl=ziel(t, runde))
    m.leg_starter = rng.randint(0, 1)
    m._neues_leg(m.leg_starter)
    schritte = 0
    while m.sieger is None and schritte < 20000:
        x = m.spieler[m.dran]
        while not m.aufnahme_fertig():
            if x.get("profil"):
                m.wurf(bot.wurf_profil(x["bot_avg"], x["profil"], x.get("form"), m.aktueller_rest(),
                                       3 - len(m.aufnahme), inn_offen=False, out="double",
                                       druck=m.matchdart(m.dran), nervoes=m.serie[m.dran] >= 3, rng=rng))
            else:
                m.wurf(bot.wurf_avg(x["bot_avg"], m.aktueller_rest(), 3 - len(m.aufnahme), inn_offen=False,
                                    out="double", rng=rng))
        m.abschliessen()
        schritte += 1
    return m


def eintragen(t, runde, idx, teil, sieger_seite, legs):
    """Ergebnis eines (Teil-)Matches eintragen. sieger_seite: 0 = Team a, 1 = Team b."""
    s = t["runden"][runde][idx]
    if teil is None:
        s.update(sieger=s["a"] if sieger_seite == 0 else s["b"], stand=list(legs))
    else:
        s["teile"][teil].update(sieger=sieger_seite, stand=list(legs))
        s["stand"][sieger_seite] += 1
        if max(s["stand"]) >= 2:
            s["sieger"] = s["a"] if s["stand"][0] >= 2 else s["b"]
    speichern(t)


def _mensch(t, s):
    return team(t, s["a"])["mensch"] or team(t, s["b"])["mensch"]


def naechstes(t):
    """Naechstes Match mit Menschen-Beteiligung (runde, index, teil); simuliert alle anderen."""
    while not t["fertig"]:
        r = t["runde"]
        spiele = t["runden"][r]
        for i, s in enumerate(spiele):
            if s["sieger"] is None and _mensch(t, s):
                return r, i, offener_teil(s) if s.get("teile") else None
        for i, s in enumerate(spiele):
            while s["sieger"] is None:
                teil = offener_teil(s) if s.get("teile") else None
                m = simulieren(t, s, r, teil)
                eintragen(t, r, i, teil, m.sieger, m.legs_gesamt)
        sieger = [s["sieger"] for s in spiele]
        if len(sieger) == 1:
            t["fertig"], t["champion"] = True, sieger[0]
        else:
            t["runden"].append([_spiel(sieger[k], sieger[k + 1], r + 1) for k in range(0, len(sieger), 2)])
            t["runde"] = r + 1
        speichern(t)
    return None


def teil_text(s, teil):
    if teil is None:
        return "Doppel"
    te = s["teile"][teil]
    return "Einzel %d" % (te["nr"] + 1) if te["art"] == "einzel" else "Entscheidendes Doppel"


def uebersicht(t):
    def kurz(tid):
        x = team(t, tid)
        return dict(id=tid, land=x["land"], name=x["name"], mensch=x["mensch"], setz=x["setz"],
                    spieler=[p["name"] for p in x["spieler"]]) if x else None
    runden = [[dict(a=kurz(s["a"]), b=kurz(s["b"]), sieger=s["sieger"], stand=s["stand"],
                    teile=[dict(art=te["art"], nr=te["nr"], sieger=te["sieger"], stand=te["stand"])
                           for te in s.get("teile") or []]) for s in r] for r in t["runden"]]
    naechst = None
    if not t["fertig"]:
        r = t["runde"]
        for i, s in enumerate(t["runden"][r]):
            if s["sieger"] is None and _mensch(t, s):
                teil = offener_teil(s) if s.get("teile") else None
                sp, teams = match_spieler(t, s, teil)
                naechst = dict(runde=r, index=i, rundenname=RUNDEN[r], art=teil_text(s, teil),
                               format="First to %d Legs" % ziel(t, r), a=kurz(s["a"]), b=kurz(s["b"]),
                               namen=[x["name"] for x in sp] if not teams else None, stand=s["stand"] if s.get("teile") else None)
                break
    return dict(runde=t["runde"], rundenname=RUNDEN[t["runde"]], rundennamen=RUNDEN, runden=runden, naechst=naechst,
                fertig=t["fertig"], champion=kurz(t["champion"]) if t["champion"] else None, format=t["format"],
                ausgeschieden=not t["fertig"] and naechst is None)
