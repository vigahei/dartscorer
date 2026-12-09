"""Mehrere Spielstaende fuer WM und Karriere.
Der gerade offene Stand bleibt in seiner gewohnten Datei (wm_spielstand.json, karriere.json).
Alle anderen liegen geparkt in spielstaende/wm/*.json bzw. spielstaende/karriere/*.json."""
import glob
import json
import os
import shutil
import time

HIER = os.path.dirname(os.path.abspath(__file__))
ORDNER = os.path.join(HIER, "spielstaende")
AKTIV = {"wm": os.path.join(HIER, "wm_spielstand.json"), "karriere": os.path.join(HIER, "karriere.json")}


def _ordner(art):
    p = os.path.join(ORDNER, art)
    os.makedirs(p, exist_ok=True)
    return p


def _gueltig(art, sid):
    return art in AKTIV and (sid == "aktiv" or (sid and os.path.basename(sid) == sid and sid.endswith(".json")))


def _pfad(art, sid):
    return AKTIV[art] if sid == "aktiv" else os.path.join(_ordner(art), sid)


def _datum(ts):
    return time.strftime("%d.%m.", time.localtime(ts)) if ts else ""


def _wm_info(t):
    import wm
    menschen = [s["name"] for s in t.get("teilnehmer", []) if s.get("mensch")]
    titel = "WM " + (" & ".join(menschen) if menschen else "")
    sub = f"{t.get('groesse', 64)} Spieler · {dict(kurz='Kurz', mittel='Mittel', original='Lang').get(t.get('format'), '')}"
    if t.get("erstellt"):
        sub += " · angelegt " + _datum(t["erstellt"])
    if t.get("fertig") and t.get("champion"):
        ch = wm.spieler(t, t["champion"])
        stand = "Beendet · Weltmeister: " + (ch["name"] if ch else "")
    else:
        stand = wm.rundenname(t, t.get("runde", 0))
        u = wm.uebersicht(t)
        if u.get("naechst"):
            stand += f" · {u['naechst']['a']['name']} vs {u['naechst']['b']['name']}"
    return titel, sub, stand


def _karriere_info(k):
    import karriere
    titel = k.get("name", "Karriere")
    sub = f"Saison {k.get('saison', 1)}"
    if k.get("schwierigkeit") == "angepasst":
        sub += f" · Dein Ø {k.get('niveau', 60)}"
    if k.get("phase") == "qschool":
        stand = f"Q-School Tag {k.get('qs_idx', 0) + 1} · noch ohne Tour Card"
    elif not k.get("karte"):
        stand = "Challenge Tour · ohne Tour Card"
    else:
        try:
            stand = f"Platz {karriere.rang(k, k['name'])} der Weltrangliste"
        except Exception:
            stand = "Mit Tour Card"
    return titel, sub, stand


def _eintrag(art, sid, pfad):
    try:
        d = json.load(open(pfad, encoding="utf-8"))
        titel, sub, stand = (_wm_info if art == "wm" else _karriere_info)(d)
    except Exception:
        titel, sub, stand = ("WM" if art == "wm" else "Karriere"), "", "Spielstand nicht lesbar"
    return dict(id=sid, aktiv=sid == "aktiv", titel=titel, sub=sub, stand=stand, zeit=os.path.getmtime(pfad))


def liste(art):
    aus = []
    if os.path.isfile(AKTIV[art]):
        aus.append(_eintrag(art, "aktiv", AKTIV[art]))
    for p in glob.glob(os.path.join(_ordner(art), "*.json")):
        aus.append(_eintrag(art, os.path.basename(p), p))
    aus.sort(key=lambda e: -e["zeit"])            # zuletzt gespielt zuerst
    return aus


def anzahl(art):
    return int(os.path.isfile(AKTIV[art])) + len(glob.glob(os.path.join(_ordner(art), "*.json")))


def parken(art):
    """Den offenen Stand zur Seite legen (z. B. bevor ein neuer angelegt wird)."""
    if os.path.isfile(AKTIV[art]):
        ziel = os.path.join(_ordner(art), time.strftime("%Y%m%d-%H%M%S") + f"-{int(time.time() * 1000) % 1000:03d}.json")
        shutil.move(AKTIV[art], ziel)


def aktivieren(art, sid):
    if not _gueltig(art, sid) or sid == "aktiv":
        return
    p = _pfad(art, sid)
    if not os.path.isfile(p):
        return
    parken(art)
    shutil.move(p, AKTIV[art])
    os.utime(AKTIV[art])


def loeschen(art, sid):
    if _gueltig(art, sid):
        p = _pfad(art, sid)
        if os.path.isfile(p):
            os.remove(p)


def dateien():
    """Fuer die Sicherung: alle geparkten Staende als (Pfad, Name im ZIP)."""
    return [(p, os.path.relpath(p, HIER).replace(os.sep, "/")) for p in glob.glob(os.path.join(ORDNER, "*", "*.json"))]
