"""Gespeicherte Rohbilder (Ordner *_roh) mit der aktuellen Erkennung nachrechnen.

    python3 fehler_nachrechnen.py                 # alle korrigierten Darts
    python3 fehler_nachrechnen.py protokoll_kameras/2026-12-10   # alle Darts eines Tages

Korrigierte Darts tragen das richtige Feld im Ordnernamen (…__falsch-1_richtig-20_roh); bei allen
anderen gilt das damals erkannte Feld als richtig. So laesst sich jede Aenderung an der Erkennung an
echten Wuerfen pruefen, bevor sie ins Spiel kommt."""
import contextlib
import glob
import io
import json
import os
import re
import sys

import cv2
import numpy as np

import mehrkamera as mk

BASIS = os.path.dirname(os.path.abspath(__file__))


def nachrechnen(ordner):
    info = json.load(open(os.path.join(ordner, "info.json")))
    s = mk.MehrkameraSystem.__new__(mk.MehrkameraSystem)
    s.erk, s.unklar, s.letzte_spitzen, s.warteschlange, s.status = {}, False, {}, [], {}
    bilder = {}
    for i, e in info["kalibrierung"].items():
        i = int(i)
        datei = os.path.join(ordner, f"kam{i}_nachher.jpg")
        if not os.path.exists(datei):
            continue
        leer = cv2.imread(os.path.join(ordner, f"kam{i}_leer.jpg"))
        er = mk.KameraErkenner(mk.Modell.aus_dict(e["modell"]), leer)
        er.ref = cv2.imread(os.path.join(ordner, f"kam{i}_vorher.jpg"))
        er.leer = leer
        s.erk[i] = er
        bilder[i] = cv2.imread(datei)
    # Darts, die vorher schon steckten (der zuletzt eingetragene ist der Dart selbst)
    s.darts = [dict(punkt=tuple(p), kams={}) for p in info["darts_vorher"]
               if np.hypot(p[0] - info["punkt"][0], p[1] - info["punkt"][1]) > 0.5]
    s._protokoll_datei = lambda *a, **k: None
    s._protokoll = lambda *a, **k: None
    s._rohbilder = lambda *a, **k: None
    s._aenderungen = lambda b: None
    s._zeiten_loggen = lambda *a: None
    with contextlib.redirect_stdout(io.StringIO()):
        r = s._neue_darts(bilder)
    darts = [x for x in ([r] + s.warteschlange if r else []) if x and x[0] == "dart"]
    return info, darts


def main():
    wo = sys.argv[1] if len(sys.argv) > 1 else os.path.join(BASIS, "protokoll_kameras", "korrigiert")
    ordner = sorted(glob.glob(os.path.join(wo, "*_roh")))
    if not ordner:
        print("Keine Rohbilder gefunden in", wo)
        return
    gut = 0
    for o in ordner:
        name = os.path.basename(o)[:-4]
        m = re.search(r"richtig-([A-Z0-9]+)$", name)
        info, darts = nachrechnen(o)
        soll = m.group(1) if m else info["feld"]
        ist = darts[0][2][0][0] if darts else "-"
        ok = ist == soll or (soll == "0" and ist == "-")
        gut += ok
        wo_ = f"({darts[0][1][0]:.0f}, {darts[0][1][1]:.0f}) mm, {darts[0][3]} Kameras" if darts else "kein Dart"
        print(f"{'ok    ' if ok else 'FALSCH'}  {name[:40]:40s}  richtig {soll:>4}  erkannt {ist:>4}  {wo_}")
    print(f"\n{gut} von {len(ordner)} richtig")


if __name__ == "__main__":
    main()
