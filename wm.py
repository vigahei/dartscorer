"""Darts-WM: 64 (oder 32) Spieler im K.-o.-System. Menschen spielen ihre Matches selbst,
Computer-gegen-Computer-Matches werden Dart fuer Dart simuliert."""
import json
import os
import random
import time

import bot
from spiel import Match

HIER = os.path.dirname(os.path.abspath(__file__))
SPIELSTAND = os.path.join(HIER, "wm_spielstand.json")
SPIELERLISTE = os.path.join(HIER, "wm_spieler.json")
VORLAGE = os.path.join(HIER, "wm_spieler_vorlage.json")
if not os.path.exists(SPIELERLISTE) and os.path.exists(VORLAGE):
    # Neuer Rechner: die mitgelieferte Spielerliste als Startpunkt nehmen (danach wird nur noch die eigene geaendert)
    import shutil
    shutil.copyfile(VORLAGE, SPIELERLISTE)


def _liste_aktualisieren():
    """Neue Profis und Korrekturen aus der mitgelieferten Vorlage in die eigene Liste uebernehmen.
    Eigene Einstellungen (Refrain, Intro …) bleiben unangetastet, es kommen nur fehlende Spieler dazu."""
    try:
        vorlage = json.load(open(VORLAGE, encoding="utf-8"))
        eigen = json.load(open(SPIELERLISTE, encoding="utf-8"))
    except Exception:
        return
    stand, ziel = int(eigen.get("version", 1)), int(vorlage.get("version", 1))
    if stand >= ziel:
        return
    namen = {p["name"] for p in eigen["spieler"] + eigen.get("reserve", [])}
    for p in vorlage["spieler"] + vorlage.get("reserve", []):
        if p["name"] not in namen:
            eigen["spieler"].append(p)
            namen.add(p["name"])
    for v, aenderungen in sorted(vorlage.get("korrekturen", {}).items(), key=lambda x: int(x[0])):
        if int(v) <= stand:
            continue
        for p in eigen["spieler"] + eigen.get("reserve", []):
            for k, v in aenderungen.get(p["name"], {}).items():
                if v is None:
                    p.pop(k, None)          # z. B. Refrain-Zeit eines alten Songs entfernen
                else:
                    p[k] = v
    eigen["version"] = ziel
    with open(SPIELERLISTE, "w", encoding="utf-8") as f:
        json.dump(eigen, f, ensure_ascii=False, indent=2)


_liste_aktualisieren()

ALLE_RUNDEN = ["Runde 1", "Runde 2", "Achtelfinale", "Viertelfinale", "Halbfinale", "Finale"]
RUNDEN = ALLE_RUNDEN[1:]          # 32er-Feld (alte Spielstaende)
FORMATE = {   # First to ... pro Runde (64er-Feld; beim 32er-Feld entfaellt die erste Zahl)
    "kurz": dict(einheit="legs", ziele=[2, 2, 3, 3, 4, 5]),
    "mittel": dict(einheit="legs", ziele=[3, 3, 4, 5, 6, 7]),
    "original": dict(einheit="sets", ziele=[3, 3, 4, 5, 6, 7], lps=3),
}


def groesse(t):
    return int(t.get("groesse", 32))


def rundennamen(t):
    n = groesse(t).bit_length() - 1          # 64 -> 6 Runden, 32 -> 5
    return ALLE_RUNDEN[-n:]


def rundenname(t, r):
    return rundennamen(t)[r]


def ziel(t, runde):
    z = FORMATE[t["format"]]["ziele"]
    return z[len(z) - len(rundennamen(t)) + runde]


def setz_reihenfolge(n):
    """Setzliste wie im Turnierbaum: 1 gegen n, 2 erst im Finale usw."""
    r = [1]
    while len(r) < n:
        m = len(r) * 2
        r = [x for s in r for x in (s, m + 1 - s)]
    return r


SONGDATEI = os.path.join(HIER, "walkon_songs.json")


def _songs_anwenden(liste):
    """Walk-on-Songs aus walkon_songs.json drueberlegen. Ein Refrain, den du fuer den alten Song
    eingestellt hast, gilt nicht mehr, wenn sich der Song geaendert hat."""
    try:
        neu = json.load(open(SONGDATEI, encoding="utf-8"))["songs"]
    except Exception:
        return liste
    for p in liste:
        s = neu.get(p["name"])
        if not s:
            continue
        if s.get("song") and s["song"] != p.get("song"):
            if p.get("refrain_song") != s["song"]:
                p.pop("refrain", None)
            p["song"], p["artist"] = s["song"], s.get("artist", "")
        if "refrain" not in p and s.get("refrain") is not None:
            p["refrain"] = s["refrain"]
        for k in ("intro_modus", "intro_song", "intro_artist", "intro_start", "schleife"):
            if k in s and k not in p.get("_eigen", []):
                p[k] = s[k]
    return liste


def profis(mit_reserve=False):
    try:
        d = json.load(open(SPIELERLISTE, encoding="utf-8"))
        return _songs_anwenden(d["spieler"] + (d.get("reserve", []) if mit_reserve else []))
    except Exception:
        return []


INTRO_FELDER = ("intro_modus", "intro_song", "intro_artist", "intro_start", "schleife", "walkon_dauer")


def intro_setzen(name, felder):
    """Speichert die Intro-Einstellungen eines Profis (hat Vorrang vor walkon_songs.json)."""
    d = json.load(open(SPIELERLISTE, encoding="utf-8"))
    for p in d["spieler"] + d.get("reserve", []):
        if p["name"] == name:
            for k in INTRO_FELDER:
                if k in felder:
                    p[k] = felder[k]
            p["_eigen"] = sorted(set(p.get("_eigen", [])) | {k for k in felder if k in INTRO_FELDER})
    with open(SPIELERLISTE, "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False, indent=2)


def refrain_setzen(name, sekunde):
    """Speichert in der Spielerliste, ab welcher Sekunde der Walk-on-Refrain eines Profis laeuft."""
    d = json.load(open(SPIELERLISTE, encoding="utf-8"))
    aktuell = {p["name"]: p for p in profis(True)}
    for p in d["spieler"] + d.get("reserve", []):
        if p["name"] == name:
            p["refrain"] = max(0, int(sekunde))
            p["refrain_song"] = aktuell.get(name, p).get("song")
    with open(SPIELERLISTE, "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False, indent=2)


PROFIL_FELDER = ("scoring", "doppel", "nerven", "konstanz", "lieblingsdoppel", "eigenschaften")


def profil(p):
    return {k: p[k] for k in PROFIL_FELDER if k in p}


def _paarungen(t, ids):
    """Runde 1 aus einer Liste von 32 Spieler-IDs (Reihenfolge = Baum von oben nach unten)."""
    return [dict(a=ids[k], b=ids[k + 1], sieger=None, stand=None, stats=None) for k in range(0, len(ids), 2)]


def auslosen(t, art):
    """Auslosung: 'gesetzt' (Setzliste wie bei der WM) oder 'zufall' (alles offen)."""
    nach_setz = {sp["setz"]: sp["id"] for sp in t["teilnehmer"]}
    if art == "zufall":
        ids = [sp["id"] for sp in t["teilnehmer"]]
        random.shuffle(ids)
    else:
        ids = [nach_setz.get(s) for s in setz_reihenfolge(groesse(t))]
    t["runden"] = [_paarungen(t, ids)]
    t["runde"], t["auslosung"], t["auslosung_id"] = 0, art, time.time()


def neu_auslosen(t):
    if any(s["sieger"] for r in t["runden"] for s in r):
        return False
    auslosen(t, "zufall")
    speichern(t)
    return True


def format_text(t, runde):
    f = FORMATE[t["format"]]
    z = ziel(t, runde)
    if f["einheit"] == "sets":
        return f"Best of {2 * z - 1} Sets"
    return f"First to {z} Legs"


def neu(cfg):
    menschen = [m for m in cfg.get("spieler", []) if (m.get("name") or "").strip()][:8] or [{"name": "Spieler 1"}]
    niveau = float(cfg.get("niveau", 60))
    angepasst = cfg.get("staerke") == "angepasst"
    feld = []
    for i, m in enumerate(menschen):
        feld.append(dict(id=f"m{i}", name=m["name"].strip(), spitzname=(m.get("spitzname") or "").strip(),
                         mensch=True, avg=niveau, walkon=m.get("walkon"), land=m.get("land") or "GER"))
    pool = profis(mit_reserve=True)
    wahl = cfg.get("profis")
    auswahl = [p for n in (wahl or []) for p in pool if p["name"] == n]
    namen = {p["name"] for p in auswahl}
    gr = 64 if int(cfg.get("groesse", 64)) == 64 else 32
    rest = sorted((p for p in pool if p["name"] not in namen), key=lambda p: -float(p.get("avg", 0)))
    auswahl += rest                                              # auffuellen, falls zu wenige gewaehlt
    if len(feld) + len(auswahl) < gr:
        gr = 32                                                  # zu wenige Profis in der Liste
    for i, p in enumerate(auswahl[:gr - len(feld)]):
        avg = float(p["avg"])
        if angepasst:
            avg = max(20.0, min(112.0, niveau + (avg - 96) * 1.6))
        feld.append(dict(id=f"p{i}", name=p["name"], spitzname=p.get("spitzname", ""), mensch=False,
                         avg=round(avg, 1), song=p.get("song", ""), artist=p.get("artist", ""), land=p.get("land", ""),
                         profil=profil(p)))
    # Setzliste nach Staerke
    feld.sort(key=lambda x: -x["avg"])
    for k, sp in enumerate(feld):
        sp["setz"] = k + 1
    t = dict(erstellt=time.time(), groesse=gr, format=cfg.get("format", "mittel"), staerke="angepasst" if angepasst else "original",
             niveau=niveau, teilnehmer=feld, runden=[], runde=0, fertig=False, champion=None)
    auslosen(t, cfg.get("auslosung", "gesetzt"))
    speichern(t)
    return t


def speichern(t):
    with open(SPIELSTAND, "w", encoding="utf-8") as f:
        json.dump(t, f, ensure_ascii=False)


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


def spieler(t, sid):
    return next((s for s in t["teilnehmer"] if s["id"] == sid), None)


def simulieren(t, a, b, runde, rng=random):
    """Computer gegen Computer, Dart fuer Dart."""
    f = FORMATE[t["format"]]
    m = Match([dict(name=a["name"], bot_avg=a["avg"], profil=a.get("profil"), form=bot.form_wuerfeln(a.get("profil"), rng)),
               dict(name=b["name"], bot_avg=b["avg"], profil=b.get("profil"), form=bot.form_wuerfeln(b.get("profil"), rng))],
              start=501, fmt="first", einheit=f["einheit"], anzahl=ziel(t, runde), legs_pro_set=f.get("lps", 3))
    m.leg_starter = rng.randint(0, 1)
    m._neues_leg(m.leg_starter)
    schritte = 0
    while m.sieger is None and schritte < 20000:
        sp = m.spieler[m.dran]
        while not m.aufnahme_fertig():
            if sp.get("profil"):
                m.wurf(bot.wurf_profil(sp["bot_avg"], sp["profil"], sp.get("form"), m.aktueller_rest(),
                                       3 - len(m.aufnahme), inn_offen=not m.ergebnis["drin"], out="double",
                                       druck=m.matchdart(m.dran), nervoes=m.serie[m.dran] >= 3, rng=rng))
            else:
                m.wurf(bot.wurf_avg(sp["bot_avg"], m.aktueller_rest(), 3 - len(m.aufnahme),
                                    inn_offen=not m.ergebnis["drin"], out="double", rng=rng))
        m.abschliessen()
        schritte += 1
    return m


def ergebnis_aus_match(m):
    stand = m.sets if m.einheit == "sets" else m.legs_gesamt
    stats = []
    for i in range(2):
        k = m.kennzahlen(i)
        stats.append(dict(avg=k["avg"], darts=k["darts"], punkte=m.stats[i]["punkte"], n180=k["n180"],
                          finish=k["hoechstes_finish"], checkouts=k["checkouts"], auf_doppel=k["darts_auf_doppel"]))
    return list(stand), stats


def eintragen(t, runde, idx, sieger_id, stand, stats):
    spiel = t["runden"][runde][idx]
    spiel.update(sieger=sieger_id, stand=stand, stats=stats)
    speichern(t)


def naechstes(t):
    """Naechstes Match mit Mensch-Beteiligung; simuliert dabei alle anderen Spiele der Runde.
    Gibt (runde, index) zurueck oder None, wenn das Turnier fertig ist."""
    while not t["fertig"]:
        r = t["runde"]
        spiele = t["runden"][r]
        for i, s in enumerate(spiele):
            if s["sieger"] is None and (spieler(t, s["a"])["mensch"] or spieler(t, s["b"])["mensch"]):
                return r, i
        # nur noch Computer-Spiele: simulieren
        for i, s in enumerate(spiele):
            if s["sieger"] is None:
                a, b = spieler(t, s["a"]), spieler(t, s["b"])
                m = simulieren(t, a, b, r)
                stand, stats = ergebnis_aus_match(m)
                s.update(sieger=s["a"] if m.sieger == 0 else s["b"], stand=stand, stats=stats)
        # naechste Runde
        sieger = [s["sieger"] for s in spiele]
        if len(sieger) == 1:
            t["fertig"], t["champion"] = True, sieger[0]
        else:
            t["runden"].append([dict(a=sieger[k], b=sieger[k + 1], sieger=None, stand=None, stats=None)
                                for k in range(0, len(sieger), 2)])
            t["runde"] = r + 1
        speichern(t)
    return None


def turnier_stats(t, sid):
    darts = punkte = n180 = finish = siege = spiele = checkouts = auf_doppel = 0
    for runde in t["runden"]:
        for s in runde:
            if s["stats"] and sid in (s["a"], s["b"]):
                st = s["stats"][0 if s["a"] == sid else 1]
                darts += st["darts"]; punkte += st["punkte"]; n180 += st["n180"]
                finish = max(finish, st["finish"]); checkouts += st["checkouts"]; auf_doppel += st["auf_doppel"]
                spiele += 1; siege += 1 if s["sieger"] == sid else 0
    return dict(avg=round(3 * punkte / darts, 2) if darts else 0.0, n180=n180, finish=finish, spiele=spiele,
                siege=siege, quote=round(100 * checkouts / auf_doppel) if auf_doppel else 0)


def uebersicht(t):
    """Kompakter Zustand fuer die Anzeige."""
    def kurz(sid):
        s = spieler(t, sid)
        return dict(id=sid, name=s["name"], spitzname=s.get("spitzname", ""), mensch=s["mensch"],
                    avg=s["avg"], setz=s["setz"], land=s.get("land", ""), profil=s.get("profil")) if s else None
    runden = [[dict(a=kurz(s["a"]), b=kurz(s["b"]), sieger=s["sieger"], stand=s["stand"]) for s in r]
              for r in t["runden"]]
    naechst = None
    if not t["fertig"]:
        r = t["runde"]
        for i, s in enumerate(t["runden"][r]):
            if s["sieger"] is None and (spieler(t, s["a"])["mensch"] or spieler(t, s["b"])["mensch"]):
                naechst = dict(runde=r, index=i, rundenname=rundenname(t, r), format=format_text(t, r),
                               a=kurz(s["a"]), b=kurz(s["b"]),
                               a_stats=turnier_stats(t, s["a"]), b_stats=turnier_stats(t, s["b"]))
                break
    menschen = [dict(kurz(s["id"]), stats=turnier_stats(t, s["id"])) for s in t["teilnehmer"] if s["mensch"]]
    gespielt = sum(1 for r in t["runden"] for s in r if s["sieger"])
    neu_moeglich = not any(s["sieger"] for r in t["runden"] for s in r)
    return dict(format=t["format"], staerke=t["staerke"], runde=t["runde"], rundenname=rundenname(t, t["runde"]),
                groesse=groesse(t), rundennamen=rundennamen(t),
                auslosung=t.get("auslosung", "gesetzt"), auslosung_id=t.get("auslosung_id"), neu_auslosen=neu_moeglich,
                runden=runden, naechst=naechst, fertig=t["fertig"], champion=kurz(t["champion"]) if t["champion"] else None,
                menschen=menschen, gespielt=gespielt,
                champion_stats=turnier_stats(t, t["champion"]) if t["champion"] else None)
