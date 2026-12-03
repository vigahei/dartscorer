"""Ringkameras testen und ausrichten.

Start:   python3.13 kameras_einrichten.py
         python3.13 kameras_einrichten.py --fps 15 --klein     (Test mit weniger Daten)
Tasten:  S = Fotos aller Kameras speichern (Ordner kamerabilder)
         H = Hilfslinien an/aus
         Q = beenden
"""
import os
import subprocess
import sys
import time

import cv2
import numpy as np

HIER = os.path.dirname(os.path.abspath(__file__))
ORDNER = os.path.join(HIER, "kamerabilder")
BREITE, HOEHE = (640, 480) if "--klein" in sys.argv else (1280, 720)
FPS = int(sys.argv[sys.argv.index("--fps") + 1]) if "--fps" in sys.argv else 30
START = time.time()


def uhr():
    t = int(time.time() - START)
    return f"[{t // 60:02d}:{t % 60:02d}]"


def usb_kameras():
    """Wie viele Kameras sieht macOS gerade? (zeigt, ob eine elektrisch vom USB verschwunden ist)"""
    return len(kamera_namen())


def kamera_namen():
    try:
        out = subprocess.run(["system_profiler", "SPCameraDataType"], capture_output=True, text=True, timeout=10).stdout
        return [z.strip().rstrip(":") for z in out.splitlines() if z.startswith("    ") and z.strip().endswith(":")]
    except Exception:
        return []


def oeffnen(i):
    cap = cv2.VideoCapture(i, cv2.CAP_AVFOUNDATION) if sys.platform == "darwin" else cv2.VideoCapture(i)
    if not cap.isOpened():
        return None
    cap.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc(*"MJPG"))   # komprimiert: spart USB-Bandbreite
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, BREITE)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, HOEHE)
    cap.set(cv2.CAP_PROP_FPS, FPS)
    for _ in range(15):
        ok, bild = cap.read()
        if ok and bild is not None:
            return cap
        time.sleep(0.1)
    cap.release()
    return None


def hilfslinien(bild):
    h, w = bild.shape[:2]
    gruen, orange = (138, 255, 61), (71, 181, 255)
    cv2.line(bild, (w // 2, 0), (w // 2, h), gruen, 1)
    cv2.line(bild, (0, h // 2), (w, h // 2), gruen, 1)
    cv2.circle(bild, (w // 2, h // 2), 10, gruen, 2)
    # Zielrahmen: Das Board (Doppelring) sollte diesen Bereich etwa ausfuellen
    cv2.rectangle(bild, (int(w * 0.06), int(h * 0.15)), (int(w * 0.94), int(h * 0.90)), orange, 2)


def main():
    namen = kamera_namen()
    print("Kameras laut macOS:", ", ".join(namen) if namen else "(keine Namen gefunden)")
    kams = []
    for i in range(8):
        cap = oeffnen(i)
        if cap:
            w = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)); h = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
            print(f"  Kamera {i}: {w} x {h}")
            kams.append((i, cap))
    if not kams:
        print("Keine Kamera gefunden. Hub mit Strom versorgt? Terminal braucht Kamerazugriff "
              "(Systemeinstellungen > Datenschutz & Sicherheit > Kamera).")
        return
    print("\nVorschau laeuft. S = Fotos speichern, H = Hilfslinien, Q = beenden.")
    os.makedirs(ORDNER, exist_ok=True)
    linien, zeiten = True, {}
    fehler = {i: 0 for i, _ in kams}
    aus = {i: False for i, _ in kams}
    print(f"{uhr()} Start mit {len(kams)} Kameras, {BREITE}x{HOEHE}, {FPS} fps, macOS sieht {usb_kameras()} Kameras")
    while True:
        kacheln = []
        for k, (i, cap) in enumerate(kams):
            ok, bild = cap.read()
            if ok and bild is not None:
                if aus[i]:
                    print(f"{uhr()} Kamera {i} ist wieder da")
                fehler[i], aus[i] = 0, False
            else:
                fehler[i] += 1
                if fehler[i] == 15 and not aus[i]:
                    aus[i] = True
                    print(f"{uhr()} Kamera {i} liefert kein Bild mehr. macOS sieht noch {usb_kameras()} Kameras.")
                if fehler[i] and fehler[i] % 60 == 0:       # alle paar Sekunden neu verbinden
                    cap.release()
                    neu = oeffnen(i)
                    if neu:
                        kams[k] = (i, neu)
                        print(f"{uhr()} Kamera {i} neu verbunden")
            if not ok or bild is None:
                bild = np.zeros((HOEHE, BREITE, 3), np.uint8)
                cv2.putText(bild, "kein Bild", (40, 120), cv2.FONT_HERSHEY_SIMPLEX, 3, (80, 80, 255), 5)
            jetzt = time.time()
            fps = 1.0 / max(1e-3, jetzt - zeiten.get(i, jetzt - 1))
            zeiten[i] = jetzt
            anzeige = bild.copy()
            if linien:
                hilfslinien(anzeige)
            cv2.putText(anzeige, f"Kamera {i}   {fps:4.1f} fps", (24, 60), cv2.FONT_HERSHEY_SIMPLEX, 1.8, (255, 255, 255), 4)
            kacheln.append((i, bild, cv2.resize(anzeige, (640, 360))))
        reihe = [k[2] for k in kacheln]
        while len(reihe) % 2:
            reihe.append(np.zeros_like(reihe[0]))
        gitter = np.vstack([np.hstack(reihe[k:k + 2]) for k in range(0, len(reihe), 2)])
        cv2.imshow("Dart-Scorer: Kameras einrichten", gitter)
        taste = cv2.waitKey(1) & 0xFF
        if taste in (ord("q"), 27):
            break
        if taste == ord("h"):
            linien = not linien
        if taste == ord("s"):
            for i, bild, _ in kacheln:
                cv2.imwrite(os.path.join(ORDNER, f"kamera_{i}.jpg"), bild, [cv2.IMWRITE_JPEG_QUALITY, 92])
            print("Fotos gespeichert in", ORDNER)
    for _, cap in kams:
        cap.release()
    cv2.destroyAllWindows()


if __name__ == "__main__":
    main()
