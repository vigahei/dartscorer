# dartscorer

Automatischer Dart-Scorer mit Kameras, Caller und Walk-ons: drei Kameras am Board erkennen jeden Dart, der Fernseher zeigt
den Spielstand, ein Caller sagt die Würfe an, ein MC stellt die Spieler vor und die Walk-on-Songs laufen über Apple Music.

Läuft auf einem **Mac** (macOS, Python 3.13, Apple Music).

## Einmal einrichten

```
cd ~
git clone https://github.com/vigahei/dartscorer.git
cd dartscorer
python3.13 -m pip install opencv-python numpy scipy
```

- In der Musik-App eine Playlist **„Walk-ons“** anlegen und dort alle Walk-on-Songs (und Intro-Lieder) sammeln.
  Am besten die Playlist laden (Rechtsklick → Laden), dann sind die Übergänge sauberer.
- Ansagen (Caller und MC) kommen von ElevenLabs. Den API-Schlüssel nur im Terminal eingeben, er bleibt auf diesem Rechner
  und kommt nie ins Repository:
  `python3.13 ansagen_erzeugen.py --key-speichern`

## Starten

- **Doppelklick auf `start.command`** im Finder: holt automatisch die neueste Version und startet.
  (Beim allerersten Mal: Rechtsklick → Öffnen, weil macOS unbekannte Skripte erst bestätigen lässt.)
- Oder im Terminal:

```
cd ~/dartscorer
git pull
python3.13 app.py                 # mit Kameras
python3.13 app.py --ohne-kamera   # nur Handeingabe / zum Testen
```

Dann am Fernseher bzw. Laptop **http://localhost:8080** öffnen. Die Adresse für die Handy-Fernbedienung steht im Terminal.

## Was nicht im Repository liegt

Alles, was jeder Rechner selbst erzeugt, bleibt lokal (siehe `.gitignore`): Spielstände, Spielerprofile, Rekorde,
Einstellungen, die Kamera-Kalibrierung, die erzeugten Ansagen (`sounds/`), Protokollbilder und der ElevenLabs-Schlüssel.
Ein Update überschreibt davon nichts.
