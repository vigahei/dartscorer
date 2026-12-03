"""Liga-Modus: jeder gegen jeden (einfach oder Hin- und Rueckrunde), Tabelle, optional Playoffs der Top 4.
Menschen spielen ihre Matches selbst, Computer-gegen-Computer wird simuliert."""
import json
import os
import random
import time

import bot
import wm
from spiel import Match

SPIELSTAND = os.path.join(os.path.dirname(os.path.abspath(__file__)), "liga_spielstand.json")
FORMATE = {"ft4": dict(einheit="legs", anzahl=4, text="First to 4 Legs"),
           "ft6": dict(einheit="legs", anzahl=6, text="First to 6 Legs"),
           "ft7": dict(einheit="legs", anzahl=7, text="First to 7 Legs"),
           "bo5sets": dict(einheit="sets", anzahl=3, lps=3, text="Best of 5 Sets")}


def speichern(L):
    with open(SPIELSTAND, "w", encoding="utf-8") as f:
        json.dump(L, f, ensure_ascii=False)


def laden():
    if os.path.exists(SPIELSTAND):
        try:
            return json.load(open(SPIELSTAND, encoding="utf-8"))
        except Exception:
            return None
    return None


def loeschen():
    if os.path.exists(SPIELSTAND):
        os.remove(SPIELSTAND)


def spieler(L, sid):
    return next((s for s in L["teilnehmer"] if s["id"] == sid), None)


def _spielplan(ids, hinrueck):
    """Rundenturnier (Kreis-Methode). Gibt Liste von Spieltagen mit (a, b)-Paaren zurueck."""
    ids = list(ids)
    if len(ids) % 2:
        ids.append(None)                    # spielfrei
    n = len(ids)
    tage = []
    for r in range(n - 1):
        paare = []
        for k in range(n // 2):
            a, b = ids[k], ids[n - 1 - k]
            if a is not None and b is not None:
                paare.append((a, b) if r % 2 == 0 else (b, a))
        tage.append(paare)
        ids = [ids[0]] + [ids[-1]] + ids[1:-1]
    if hinrueck:
        tage += [[(b, a) for a, b in tag] for tag in tage]
    return tage


def auslosen(L):
    ids = [s["id"] for s in L["teilnehmer"]]
    random.shuffle(ids)
    L["spieltage"] = [[dict(a=a, b=b, sieger=None, stand=None, stats=None) for a, b in tag]
                      for tag in _spielplan(ids, L["plan"] == "hinrueck")]
    L["spieltag"], L["auslosung_id"] = 0, time.time()


def neu(cfg):
    niveau = float(cfg.get("niveau", 60))
    angepasst = cfg.get("staerke", "angepasst") == "angepasst"
    feld = []
    for i, m in enumerate([m for m in cfg.get("spieler", []) if (m.get("name") or "").strip()]):
        feld.append(dict(id=f"m{i}", name=m["name"].strip(), spitzname=(m.get("spitzname") or "").strip(),
                         land=m.get("land") or "GER", mensch=True, avg=niveau, walkon=m.get("walkon")))
    pool = wm.profis(mit_reserve=True)
    for i, name in enumerate(cfg.get("profis", [])):
        p = next((x for x in pool if x["name"] == name), None)
        if not p:
            continue
        avg = float(p["avg"])
        if angepasst:
            avg = max(20.0, min(112.0, niveau + (avg - 96) * 1.6))
        feld.append(dict(id=f"p{i}", name=p["name"], spitzname=p.get("spitzname", ""), land=p.get("land", ""),
                         mensch=False, avg=round(avg, 1), song=p.get("song", ""), artist=p.get("artist", ""),
                         profil=wm.profil(p)))
    L = dict(erstellt=time.time(), name=(cfg.get("name") or "Darts-Liga").strip(), plan=cfg.get("plan", "hinrueck"),
             playoffs=bool(cfg.get("playoffs", True)), format=cfg.get("format", "ft6"),
             staerke="angepasst" if angepasst else "original", teilnehmer=feld, spieltage=[], spieltag=0,
             phase="liga", playoff_runden=[], champion=None)
    auslosen(L)
    speichern(L)
    return L


def neu_auslosen(L):
    if any(s["sieger"] for tag in L["spieltage"] for s in tag):
        return False
    auslosen(L)
    speichern(L)
    return True


def _spiele(L):
    """Aktuelle Spielliste (Liga-Spieltag oder Playoff-Runde)."""
    if L["phase"] == "playoffs":
        return L["playoff_runden"][-1]
    if L["phase"] == "liga":
        return L["spieltage"][L["spieltag"]]
    return []


def _ist_mensch(L, sid):
    s = spieler(L, sid)
    return bool(s and s["mensch"])


def simulieren(L, a, b, rng=random):
    f = FORMATE[L["format"]]
    m = Match([dict(name=a["name"], bot_avg=a["avg"], profil=a.get("profil"), form=bot.form_wuerfeln(a.get("profil"), rng)),
               dict(name=b["name"], bot_avg=b["avg"], profil=b.get("profil"), form=bot.form_wuerfeln(b.get("profil"), rng))],
              start=501, fmt="first", einheit=f["einheit"], anzahl=f["anzahl"], legs_pro_set=f.get("lps", 3))
    m.leg_starter = rng.randint(0, 1)
    m._neues_leg(m.leg_starter)
    schritte = 0
    while m.sieger is None and schritte < 20000:
        sp = m.spieler[m.dran]
        while not m.aufnahme_fertig():
            m.wurf(bot.wurf_profil(sp["bot_avg"], sp.get("profil"), sp.get("form"), m.aktueller_rest(),
                                   3 - len(m.aufnahme), inn_offen=False, out="double",
                                   druck=m.matchdart(m.dran), nervoes=m.serie[m.dran] >= 3, rng=rng))
        m.abschliessen()
        schritte += 1
    return m


def eintragen(L, index, sieger_id, stand, stats):
    _spiele(L)[index].update(sieger=sieger_id, stand=stand, stats=stats)
    speichern(L)


def naechstes(L):
    """Naechstes Match mit Mensch; simuliert alle reinen Computer-Spiele und schaltet weiter."""
    while L["phase"] != "fertig":
        spiele = _spiele(L)
        for i, s in enumerate(spiele):
            if s["sieger"] is None and (_ist_mensch(L, s["a"]) or _ist_mensch(L, s["b"])):
                return i
        for s in spiele:
            if s["sieger"] is None:
                m = simulieren(L, spieler(L, s["a"]), spieler(L, s["b"]))
                stand, stats = wm.ergebnis_aus_match(m)
                s.update(sieger=s["a"] if m.sieger == 0 else s["b"], stand=stand, stats=stats)
        _weiterschalten(L)
        speichern(L)
    return None


def _weiterschalten(L):
    if L["phase"] == "liga":
        if L["spieltag"] + 1 < len(L["spieltage"]):
            L["spieltag"] += 1
            return
        tab = tabelle(L)
        if L["playoffs"] and len(tab) >= 4:
            L["phase"] = "playoffs"
            L["playoff_runden"] = [[dict(a=tab[0]["id"], b=tab[3]["id"], sieger=None, stand=None, stats=None),
                                    dict(a=tab[1]["id"], b=tab[2]["id"], sieger=None, stand=None, stats=None)]]
        else:
            L["phase"], L["champion"] = "fertig", tab[0]["id"]
    elif L["phase"] == "playoffs":
        runde = L["playoff_runden"][-1]
        if len(runde) == 1:
            L["phase"], L["champion"] = "fertig", runde[0]["sieger"]
        else:
            L["playoff_runden"].append([dict(a=runde[0]["sieger"], b=runde[1]["sieger"], sieger=None, stand=None,
                                             stats=None)])


def tabelle(L):
    zeilen = {s["id"]: dict(id=s["id"], name=s["name"], spitzname=s.get("spitzname", ""), land=s.get("land", ""),
                            mensch=s["mensch"], sp=0, s=0, n=0, lf=0, lg=0, pkt=0, darts=0, punkte=0, form=[])
              for s in L["teilnehmer"]}
    for tag in L["spieltage"]:
        for m in tag:
            if not m["sieger"] or not m["stand"]:
                continue
            for k, sid in enumerate((m["a"], m["b"])):
                z = zeilen[sid]
                gew = m["sieger"] == sid
                z["sp"] += 1
                z["s" if gew else "n"] += 1
                z["pkt"] += 2 if gew else 0
                z["lf"] += m["stand"][k]
                z["lg"] += m["stand"][1 - k]
                if m["stats"]:
                    z["darts"] += m["stats"][k]["darts"]
                    z["punkte"] += m["stats"][k]["punkte"]
                z["form"].append("S" if gew else "N")
    tab = list(zeilen.values())
    for z in tab:
        z["diff"] = z["lf"] - z["lg"]
        z["avg"] = round(3 * z["punkte"] / z["darts"], 1) if z["darts"] else 0.0
        z["form"] = z["form"][-5:]
    tab.sort(key=lambda z: (-z["pkt"], -z["diff"], -z["lf"], -z["avg"]))
    return tab


def uebersicht(L):
    def kurz(sid):
        s = spieler(L, sid)
        return dict(id=sid, name=s["name"], spitzname=s.get("spitzname", ""), land=s.get("land", ""),
                    mensch=s["mensch"], avg=s["avg"], profil=s.get("profil")) if s else None
    def liste(spiele):
        return [dict(index=i, a=kurz(s["a"]), b=kurz(s["b"]), sieger=s["sieger"], stand=s["stand"]) for i, s in enumerate(spiele)]
    naechst = None
    if L["phase"] != "fertig":
        for i, s in enumerate(_spiele(L)):
            if s["sieger"] is None and (_ist_mensch(L, s["a"]) or _ist_mensch(L, s["b"])):
                titel = ("Finale" if len(_spiele(L)) == 1 else "Halbfinale") if L["phase"] == "playoffs" else f"Spieltag {L['spieltag'] + 1}"
                naechst = dict(index=i, titel=titel, format=FORMATE[L["format"]]["text"], a=kurz(s["a"]), b=kurz(s["b"]))
                break
    return dict(name=L["name"], plan=L["plan"], playoffs=L["playoffs"], phase=L["phase"], format=FORMATE[L["format"]]["text"],
                spieltag=L["spieltag"] + 1, spieltage=len(L["spieltage"]), tabelle=tabelle(L),
                aktuell=liste(_spiele(L)), playoff_runden=[liste(r) for r in L["playoff_runden"]],
                naechst=naechst, champion=kurz(L["champion"]) if L["champion"] else None,
                neu_auslosen=not any(s["sieger"] for tag in L["spieltage"] for s in tag),
                auslosung_id=L.get("auslosung_id"), staerke=L["staerke"])
