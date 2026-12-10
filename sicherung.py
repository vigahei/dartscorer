"""Sicherung: Profile, Statistiken, Trefferbild, WM, Liga, Karriere, Einstellungen und Kalibrierung.
- automatisch beim Start und nach jedem Match in den Ordner "sicherungen" (die letzten 20 bleiben)
- Export als ZIP (zum Mitnehmen auf USB-Stick/Cloud) und Import aus so einer ZIP
Nicht dabei: ElevenLabs-Key und Spotify-Anmeldung (Zugangsdaten bleiben auf dem Rechner)."""
import glob
import io
import os
import time
import zipfile

HIER = os.path.dirname(os.path.abspath(__file__))
ORDNER = os.path.join(HIER, "sicherungen")
DATEIEN = ["profile.json", "rekorde.json", "treffer.json", "wm_spielstand.json", "pairs_spielstand.json", "wm_spieler.json",
           "liga_spielstand.json", "karriere.json", "einstellungen.json", "kalibrierung.json", "spielstand.pkl",
           "walkon_songs.json", "schatten.json"]
NAMEN_ORDNER = ["sounds/caller/namen", "sounds/mc/namen"]     # neu erzeugte Spielernamen
BEHALTEN = 20
_letzte = 0.0


def _zip_bauen(mit_sounds):
    puffer = io.BytesIO()
    with zipfile.ZipFile(puffer, "w", zipfile.ZIP_DEFLATED) as z:
        for n in DATEIEN:
            p = os.path.join(HIER, n)
            if os.path.isfile(p):
                z.write(p, n)
        try:
            import spielstaende
            for p, n in spielstaende.dateien():
                z.write(p, n)
        except Exception as e:
            print("Spielstaende nicht gesichert:", e)
        if mit_sounds:
            for o in NAMEN_ORDNER:
                for p in glob.glob(os.path.join(HIER, o, "*.mp3")):
                    z.write(p, os.path.relpath(p, HIER).replace(os.sep, "/"))
        z.writestr("SICHERUNG.txt", "Dart-Scorer-Sicherung vom " + time.strftime("%d.%m.%Y %H:%M") + "\n")
    return puffer.getvalue()


def automatisch(anlass="", mindestabstand=60):
    """Legt eine Sicherung an (hoechstens einmal pro Minute) und raeumt alte weg."""
    global _letzte
    if time.time() - _letzte < mindestabstand:
        return None
    _letzte = time.time()
    try:
        os.makedirs(ORDNER, exist_ok=True)
        name = time.strftime("%Y-%m-%d_%H-%M-%S") + (f"_{anlass}" if anlass else "") + ".zip"
        with open(os.path.join(ORDNER, name), "wb") as f:
            f.write(_zip_bauen(False))
        alle = sorted(glob.glob(os.path.join(ORDNER, "*.zip")))
        for alt in alle[:-BEHALTEN]:
            os.remove(alt)
        return name
    except Exception as e:
        print("Sicherung nicht moeglich:", e)
        return None


def liste():
    aus = []
    for p in sorted(glob.glob(os.path.join(ORDNER, "*.zip")), reverse=True):
        aus.append(dict(name=os.path.basename(p), zeit=os.path.getmtime(p), groesse=os.path.getsize(p)))
    return aus


def exportieren():
    return _zip_bauen(True)


def _einspielen(daten):
    """ZIP-Inhalt zurueckspielen. Vorher wird der jetzige Stand selbst noch gesichert."""
    automatisch("vor_wiederherstellen", 0)
    erlaubt = set(DATEIEN)
    n = 0
    with zipfile.ZipFile(io.BytesIO(daten)) as z:
        for info in z.infolist():
            name = info.filename.replace("\\", "/")
            teile = name.split("/")
            ok = name in erlaubt or (len(teile) == 3 and teile[0] == "spielstaende" and teile[1] in ("wm", "karriere")
                                     and teile[2].endswith(".json") and ".." not in name) or any(name.startswith(o + "/") and name.endswith(".mp3") and "/.." not in name
                                         and name.count("/") == o.count("/") + 1 for o in NAMEN_ORDNER)
            if not ok:
                continue
            ziel = os.path.join(HIER, *name.split("/"))
            os.makedirs(os.path.dirname(ziel), exist_ok=True)
            with open(ziel + ".neu", "wb") as f:
                f.write(z.read(info))
            os.replace(ziel + ".neu", ziel)
            n += 1
    if not n:
        raise ValueError("Das ist keine Dart-Scorer-Sicherung.")
    return n


def importieren(daten):
    return _einspielen(daten)


def wiederherstellen(name):
    p = os.path.join(ORDNER, os.path.basename(name))
    with open(p, "rb") as f:
        return _einspielen(f.read())
