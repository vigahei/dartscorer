"""Schattenduell: jedes X01-Match eines Spielers wird Aufnahme fuer Aufnahme gespeichert. Spaeter spielt man gegen
genau diese Wuerfe von damals (kein ausgedachter Bot, sondern das eigene fruehere Ich)."""
import json
import os
import threading
import time
import uuid

HIER = os.path.dirname(os.path.abspath(__file__))
DATEI = os.path.join(HIER, "schatten.json")
MAX_PRO_SPIELER = 150
_lock = threading.Lock()


def _laden():
    try:
        with open(DATEI, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


def _speichern(d):
    tmp = DATEI + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(d, f, separators=(",", ":"))
    os.replace(tmp, DATEI)


def _schluessel(name):
    return (name or "").strip().lower()


def eintragen(m, modus="Spiel"):
    """Nach einem X01-Match: die Legs jedes menschlichen Spielers ablegen."""
    legs_alle = getattr(m, "gespielte_legs", None)
    if not legs_alle or getattr(m, "team", None):
        return
    with _lock:
        d = _laden()
        for i, sp in enumerate(m.spieler):
            if sp.get("bot") or sp.get("bot_avg") or sp.get("schatten") or not legs_alle[i]:
                continue
            k = m.kennzahlen(i)
            if not k.get("darts"):
                continue
            liste = d.setdefault(_schluessel(sp["name"]), [])
            liste.append(dict(id=uuid.uuid4().hex[:10], zeit=time.time(), name=sp["name"], modus=modus,
                              avg=round(k["avg"], 2), darts=k["darts"], start=sp["start"], out=sp["out"],
                              inn=sp["inn"], legs=legs_alle[i]))
            del liste[:-MAX_PRO_SPIELER]
        _speichern(d)


def liste(name):
    """Gespeicherte Matches eines Spielers (ohne die Wuerfe), neueste zuerst."""
    with _lock:
        eintraege = _laden().get(_schluessel(name), [])
    return [dict(id=e["id"], zeit=e["zeit"], datum=time.strftime("%d.%m.%Y", time.localtime(e["zeit"])),
                 avg=e["avg"], darts=e["darts"], start=e["start"], modus=e.get("modus"),
                 legs=len(e["legs"]), gecheckt=sum(1 for l in e["legs"] if l["gecheckt"]))
            for e in reversed(eintraege)]


def waehlen(name, art="bestes", start=501):
    """Einen Schatten aussuchen: 'bestes' (hoechster Average), 'letztes' oder eine id. Nur Matches mit
    demselben Startwert und mindestens 9 Darts. Gibt den Eintrag mit den Legs zurueck oder None."""
    with _lock:
        eintraege = [e for e in _laden().get(_schluessel(name), []) if e["start"] == start and e["darts"] >= 9]
    if not eintraege:
        return None
    if art == "bestes":
        return max(eintraege, key=lambda e: e["avg"])
    if art == "letztes":
        return eintraege[-1]
    return next((e for e in eintraege if e["id"] == art), None)


def spieler_fuer_match(eintrag):
    """Spieler-Dict fuer Match(): spielt die Aufnahmen von damals nach."""
    datum = time.strftime("%d.%m.", time.localtime(eintrag["zeit"]))
    return dict(name=eintrag["name"], bot_avg=max(15.0, float(eintrag["avg"])), start=eintrag["start"],
                out=eintrag.get("out", "double"), inn=eintrag.get("inn", "straight"),
                schatten=dict(id=eintrag["id"], legs=eintrag["legs"], avg=eintrag["avg"], datum=datum))


def naechster_dart(m):
    """Der naechste Dart des Schattens (Label) oder None, wenn die Aufzeichnung fuer dieses Leg zu Ende ist
    (dann wirft der normale Bot mit dem Average von damals weiter)."""
    sp = m.spieler[m.dran]
    sch = sp.get("schatten")
    if not sch or not sch.get("legs"):
        return None
    leg = sch["legs"][(m.leg_nr - 1) % len(sch["legs"])]
    k = len(m.leg_visits[m.dran])
    if k >= len(leg["aufnahmen"]):
        return None
    aufnahme = leg["aufnahmen"][k]
    j = len(m.aufnahme)
    if j < len(aufnahme):
        return aufnahme[j]
    return "0"          # damals weniger als 3 Darts eingetragen
