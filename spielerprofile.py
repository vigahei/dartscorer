"""Spielerprofile: Verlauf, Rekorde, Doppelquoten und Erfolge pro (menschlichem) Spieler."""
import json
import os
import re
import time

DATEI = os.path.join(os.path.dirname(os.path.abspath(__file__)), "profile.json")

ERFOLGE = [
    ("erstes_match", "Erstes Match"), ("erster_sieg", "Erster Sieg"), ("erste_180", "Erste 180"),
    ("ton_plus", "Ton-Plus-Finish"), ("big_fish", "170 Big Fish"), ("avg60", "Ø 60 im Match"),
    ("avg80", "Ø 80 im Match"), ("avg100", "Ø 100 im Match"), ("drei180", "Drei 180er in einem Match"),
    ("leg18", "18-Darter"), ("leg15", "15-Darter"), ("leg12", "12-Darter"), ("neun", "9-Darter"),
    ("whitewash", "Whitewash-Sieg"), ("zehn_matches", "10 Matches"), ("fuenfzig_matches", "50 Matches"),
    ("profi_sieg", "Sieg gegen einen Profi"), ("wm_finale", "WM-Finale erreicht"), ("weltmeister", "Weltmeister"),
    ("ligameister", "Ligameister"),
]


def schluessel(name):
    return re.sub(r"\s+", " ", (name or "").strip().lower())


def laden():
    try:
        return json.load(open(DATEI, encoding="utf-8"))
    except Exception:
        return {"spieler": {}}


def speichern(d):
    with open(DATEI, "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False)


def profil(d, name):
    k = schluessel(name)
    if k not in d["spieler"]:
        d["spieler"][k] = dict(name=name.strip(), spitzname="", land="GER", walkon=None, erstellt=time.time(),
                               matches=[], erfolge={}, doppel={})
    return d["spieler"][k]


def match_eintragen(m, modus="Spiel", profi_namen=(), wm_finale=False):
    """Nach Matchende fuer jeden menschlichen Spieler den Verlauf ergaenzen."""
    d = laden()
    # Einzel: ein Eintrag pro Spieler. Doppel: ein Eintrag pro Mitglied mit seinen eigenen Zahlen,
    # gewonnen/Stand vom Team, Gegner = das andere Team.
    eintraege = []
    if getattr(m, "team", None):
        for t, mitglieder in enumerate(m.team["mitglieder"]):
            for k_, w in enumerate(mitglieder):
                sp = dict(m.spieler[t]); sp.update(name=w["name"], bot=w.get("bot"), bot_avg=w.get("bot_avg"),
                                                     spitzname=w.get("spitzname", ""), land=w.get("land", ""))
                st_ = m.team["stats"][t][k_]
                eintraege.append((t, sp, m._kennzahlen(st_), st_))
        modus = "Doppel" if modus == "Spiel" else modus
    else:
        for i, sp in enumerate(m.spieler):
            eintraege.append((i, sp, m.kennzahlen(i), m.stats[i]))
    for i, s, k, st in eintraege:
        if s["bot"] or s["bot_avg"] or s.get("schatten"):
            continue
        p = profil(d, s["name"])
        if s.get("spitzname"):
            p["spitzname"] = s["spitzname"]
        if s.get("land"):
            p["land"] = s["land"]
        gegner = [e[1]["name"] for e in eintraege if e[0] != i]
        gewonnen = m.sieger == i
        stand = m.sets if m.einheit == "sets" else m.legs_gesamt
        p["matches"].append(dict(zeit=time.time(), modus=modus, gegner=gegner, sieg=gewonnen,
                                 stand=f"{stand[i]} : {max(stand[j] for j in range(len(stand)) if j != i)}" if len(stand) > 1 else "",
                                 avg=k["avg"], darts=k["darts"], punkte=st["punkte"], n180=k["n180"],
                                 finish=k["hoechstes_finish"], finish_weg=st.get("finish_weg", []),
                                 bestes_leg=k["bestes_leg"], checkouts=k["checkouts"], auf_doppel=k["darts_auf_doppel"],
                                 f9_punkte=st["f9_punkte"], f9_darts=st["f9_darts"], n140=k["n140"], n100=k["n100"],
                                 hoechste=k["hoechste"], start=m.spieler[i]["start"]))
        p["matches"] = p["matches"][-300:]
        for ziel, (treffer, versuche) in st["doppel"].items():
            dd = p["doppel"].setdefault(ziel, [0, 0])
            dd[0] += treffer
            dd[1] += versuche
        # Erfolge
        e, jetzt = p["erfolge"], time.time()
        gegner_legs = [stand[j] for j in range(len(stand)) if j != i]
        bedingungen = dict(
            erstes_match=True, erster_sieg=gewonnen, erste_180=k["n180"] > 0, ton_plus=k["hoechstes_finish"] >= 100,
            big_fish=k["hoechstes_finish"] == 170, avg60=k["avg"] >= 60 and k["darts"] >= 30,
            avg80=k["avg"] >= 80 and k["darts"] >= 30, avg100=k["avg"] >= 100 and k["darts"] >= 30,
            drei180=k["n180"] >= 3, leg18=bool(k["bestes_leg"] and k["bestes_leg"] <= 18 and m.spieler[i]["start"] == 501),
            leg15=bool(k["bestes_leg"] and k["bestes_leg"] <= 15 and m.spieler[i]["start"] == 501),
            leg12=bool(k["bestes_leg"] and k["bestes_leg"] <= 12 and m.spieler[i]["start"] == 501),
            neun=bool(k["bestes_leg"] and k["bestes_leg"] <= 9 and m.spieler[i]["start"] == 501),
            whitewash=gewonnen and sum(stand) == stand[i] and stand[i] > 1,
            zehn_matches=len(p["matches"]) >= 10, fuenfzig_matches=len(p["matches"]) >= 50,
            profi_sieg=gewonnen and any(n in profi_namen for n in gegner), wm_finale=wm_finale)
        for key, ok in bedingungen.items():
            if ok and key not in e:
                e[key] = jetzt
    speichern(d)


def modus_eintragen(m, online=False):
    """Ergebnis eines anderen Spielmodus (Cricket, Bob's 27 …) im Profil festhalten."""
    import modi
    d = laden()
    namen = [s["name"] for s in m.spieler]
    for i, s in enumerate(m.spieler):
        if s["bot"] or s["bot_avg"]:
            continue
        p = profil(d, s["name"])
        gegner = [n for j, n in enumerate(namen) if j != i]
        stand = m.legs_gesamt
        p.setdefault("modi", []).append(dict(
            zeit=time.time(), modus=m.modus, titel=modi.MODI[m.modus]["titel"], gegner=gegner, sieg=m.sieger == i,
            online=online, stand=f"{stand[i]} : {max(stand[j] for j in range(len(stand)) if j != i)}" if len(stand) > 1 and m.anzahl > 1 else "",
            werte=m.profil_werte(i)))
        p["modi"] = p["modi"][-300:]
        p["erfolge"].setdefault("erstes_match", time.time())
    speichern(d)


def titel_eintragen(name, art):
    """art: 'weltmeister' oder 'ligameister'"""
    d = laden()
    p = profil(d, name)
    p["erfolge"].setdefault(art, time.time())
    p.setdefault("titel", []).append(dict(art=art, zeit=time.time()))
    speichern(d)


def aendern(name, felder):
    d = laden()
    p = profil(d, name)
    for k in ("spitzname", "land", "walkon"):
        if k in felder:
            p[k] = felder[k]
    speichern(d)


def loeschen(name):
    d = laden()
    d["spieler"].pop(schluessel(name), None)
    speichern(d)


def uebersicht():
    """Kurzliste aller Profile (fuer Auswahl und Setup)."""
    d = laden()
    aus = []
    for p in d["spieler"].values():
        ms = p["matches"]
        darts = sum(x["darts"] for x in ms)
        aus.append(dict(name=p["name"], spitzname=p.get("spitzname", ""), land=p.get("land", ""), walkon=p.get("walkon"),
                        matches=len(ms), siege=sum(1 for x in ms if x["sieg"]),
                        avg=round(3 * sum(x["punkte"] for x in ms) / darts, 2) if darts else 0.0))
    aus.sort(key=lambda x: -x["matches"])
    return aus


def detail(name):
    d = laden()
    p = d["spieler"].get(schluessel(name))
    if not p:
        return None
    ms = p["matches"]
    darts = sum(x["darts"] for x in ms)
    letzte = ms[-10:]
    davor = ms[-20:-10]
    def avg_von(liste):
        dd = sum(x["darts"] for x in liste)
        return round(3 * sum(x["punkte"] for x in liste) / dd, 2) if dd else 0.0
    bestes = max(ms, key=lambda x: x["avg"] if x["darts"] >= 30 else 0, default=None)
    finish = max(ms, key=lambda x: x["finish"], default=None)
    legs = [x["bestes_leg"] for x in ms if x["bestes_leg"]]
    doppel = sorted(([z, t, v] for z, (t, v) in p["doppel"].items() if v), key=lambda x: (-x[1], -x[2]))[:4]
    return dict(name=p["name"], spitzname=p.get("spitzname", ""), land=p.get("land", ""), walkon=p.get("walkon"),
                matches=len(ms), siege=sum(1 for x in ms if x["sieg"]), avg=avg_von(ms), letzte10=avg_von(letzte),
                trend=round(avg_von(letzte) - avg_von(davor), 1) if davor else None,
                verlauf=[dict(avg=x["avg"], sieg=x["sieg"]) for x in ms[-20:]],
                bestes_match=dict(avg=bestes["avg"], gegner=", ".join(bestes["gegner"])) if bestes and bestes["darts"] >= 30 else None,
                finish=dict(wert=finish["finish"], weg=finish.get("finish_weg", [])) if finish and finish["finish"] else None,
                bestes_leg=min(legs) if legs else None, n180=sum(x["n180"] for x in ms),
                n180_letztes=ms[-1]["n180"] if ms else 0, doppel=doppel,
                erfolge=[dict(key=k, name=n, erreicht=k in p["erfolge"]) for k, n in ERFOLGE],
                titel=p.get("titel", []),
                letzte_matches=[dict(zeit=x["zeit"], modus=x["modus"], gegner=x["gegner"], sieg=x["sieg"], stand=x["stand"],
                                     avg=x["avg"]) for x in reversed(ms[-8:])])


# ------------------------------------------------------------ Statistik-Seite
def _x01_kennzahlen(ms):
    darts = sum(x["darts"] for x in ms)
    f9d = sum(x.get("f9_darts", 0) for x in ms)
    auf = sum(x.get("auf_doppel", 0) for x in ms)
    co = sum(x.get("checkouts", 0) for x in ms)
    finish = max(ms, key=lambda x: x.get("finish", 0), default=None)
    legs = [x["bestes_leg"] for x in ms if x.get("bestes_leg") and x.get("start", 501) == 501]
    return dict(matches=len(ms), siege=sum(1 for x in ms if x["sieg"]),
                avg=round(3 * sum(x["punkte"] for x in ms) / darts, 1) if darts else None,
                f9=round(3 * sum(x.get("f9_punkte", 0) for x in ms) / f9d, 1) if f9d else None,
                quote=round(100 * co / auf) if auf else None, checkouts=co, auf_doppel=auf,
                n180=sum(x.get("n180", 0) for x in ms), n140=sum(x.get("n140", 0) for x in ms),
                n100=sum(x.get("n100", 0) for x in ms),
                bestes_leg=min(legs) if legs else None,
                finish=finish.get("finish") if finish and finish.get("finish") else None,
                finish_weg=finish.get("finish_weg", []) if finish else [])


def statistik(name, tage=None):
    """Alles fuer die Statistik-Seite eines Spielers. tage=None: gesamt, sonst die letzten n Tage
    (mit Vergleich zum Zeitraum davor)."""
    d = laden()
    p = d["spieler"].get(schluessel(name))
    if not p:
        return None
    jetzt = time.time()
    alle = p["matches"]
    modi = p.get("modi", [])
    if tage:
        grenze = jetzt - tage * 86400
        ms = [x for x in alle if x["zeit"] >= grenze]
        davor = [x for x in alle if grenze - tage * 86400 <= x["zeit"] < grenze]
        md = [x for x in modi if x["zeit"] >= grenze]
    else:
        ms, davor, md = alle, [], modi
    k = _x01_kennzahlen(ms)
    kv = _x01_kennzahlen(davor) if davor else None
    vergleich = {}
    if kv:
        for f in ("avg", "f9", "quote"):
            if k[f] is not None and kv[f] is not None:
                vergleich[f] = round(k[f] - kv[f], 1)
    verlauf = [dict(zeit=x["zeit"], avg=x["avg"], sieg=x["sieg"], gegner=x["gegner"]) for x in ms if x["darts"] >= 9][-40:]
    doppel = sorted(([z, t, v] for z, (t, v) in p["doppel"].items() if v >= 3), key=lambda x: (-x[2], -x[1]))[:6]

    def bester(modus, feld, hoch=True):
        werte = [x["werte"].get(feld) for x in md if x["modus"] == modus and x["werte"].get(feld) is not None]
        if not werte:
            return None
        return max(werte) if hoch else min(werte)

    cricket = [x["werte"] for x in md if x["modus"] == "cricket" and x["werte"].get("darts")]
    cr_darts = sum(w["darts"] for w in cricket)
    andere = dict(
        cricket_mpr=round(3 * sum(w.get("marks", 0) for w in cricket) / cr_darts, 2) if cr_darts else None,
        cricket_spiele=len(cricket),
        bobs27=bester("bobs27", "score"), atc=bester("atc", "bestes", hoch=False), h121=bester("121", "hoechstes"),
        shanghai=bester("shanghai", "punkte"),
        killer_siege=sum(1 for x in md if x["modus"] == "killer" and x["sieg"]),
        killer_spiele=sum(1 for x in md if x["modus"] == "killer"))
    letzte = [dict(zeit=x["zeit"], modus=x.get("modus", "Spiel"), text="vs " + ", ".join(x["gegner"]) if x["gegner"] else "allein",
                   stand=x.get("stand", ""), sieg=x["sieg"] if x["gegner"] else None,
                   wert=f"Ø {x['avg']:.1f}".replace(".", ","), art="x01") for x in ms]
    for x in md:
        w = x["werte"]
        wert = {"cricket": f"MPR {w.get('mpr', 0):.2f}".replace(".", ","), "bobs27": f"{w.get('score')} Pkt.", "121": f"bis {w.get('hoechstes') or '–'}",
                "atc": f"{w.get('quote', 0):.0f} %", "shanghai": f"{w.get('punkte')} Pkt.", "killer": f"{w.get('kills')} Leben"}.get(x["modus"], "")
        letzte.append(dict(zeit=x["zeit"], modus=x["titel"] + (" · online" if x.get("online") else ""),
                           text="vs " + ", ".join(x["gegner"]) if x["gegner"] else "allein", stand=x.get("stand", ""),
                           sieg=x["sieg"] if x["gegner"] else None, wert=wert, art=x["modus"]))
    letzte.sort(key=lambda x: -x["zeit"])
    return dict(name=p["name"], land=p.get("land", ""), kennzahlen=k, vergleich=vergleich, verlauf=verlauf, doppel=doppel,
                andere=andere, letzte=letzte[:10], gesamt_matches=len(alle) + len(modi))


def direktvergleich(a, b):
    """Bilanz von a gegen b (alle Modi)."""
    d = laden()
    p = d["spieler"].get(schluessel(a))
    if not p:
        return None
    kb = schluessel(b)
    spiele = [x for x in p["matches"] + p.get("modi", []) if len(x["gegner"]) == 1 and schluessel(x["gegner"][0]) == kb]
    return dict(spiele=len(spiele), siege=sum(1 for x in spiele if x["sieg"]))


def lieblingsdoppel(name):
    """Das Doppel, das jemand deutlich besser trifft als die anderen (fuer die Checkout-Hilfe) - oder None."""
    p = laden()["spieler"].get(schluessel(name))
    if not p or not p.get("doppel"):
        return None
    alle_t = sum(t for t, v in p["doppel"].values())
    alle_v = sum(v for t, v in p["doppel"].values())
    if alle_v < 40:
        return None
    schnitt = alle_t / alle_v
    best = None
    for z, (t, v) in p["doppel"].items():
        if v >= 15 and t >= 5 and z != "BULL":
            q = t / v
            if q >= max(0.2, schnitt * 1.3) and (best is None or q > best[1]):
                best = (z, q)
    return dict(doppel=best[0], quote=round(100 * best[1])) if best else None
