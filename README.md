# dartscorer

Automatischer Dart-Scorer mit Kameras, Caller und Walk-ons: drei Kameras am Board erkennen jeden Dart, der Fernseher zeigt
den Spielstand, ein Caller sagt die Würfe an, ein MC stellt die Spieler vor und die Walk-on-Songs laufen über Apple Music.

Läuft auf **Mac** (Musik über Apple Music oder Spotify) und **Windows** (Musik über Spotify, Premium nötig).

## Einmal einrichten

```
cd ~
git clone https://github.com/vigahei/dartscorer.git
cd dartscorer
python3.13 -m pip install -r requirements.txt
```

- In der Musik-App eine Playlist **„Walk-ons“** anlegen und dort alle Walk-on-Songs (und Intro-Lieder) sammeln.
  Am besten die Playlist laden (Rechtsklick → Laden), dann sind die Übergänge sauberer.
- Ansagen (Caller und MC) kommen von ElevenLabs. Den API-Schlüssel nur im Terminal eingeben, er bleibt auf diesem Rechner
  und kommt nie ins Repository:
  `python3.13 ansagen_erzeugen.py --key-speichern`

## Windows einrichten

1. Den Ordner `dartscorer` auf den Laptop holen (`git clone https://github.com/vigahei/dartscorer.git`).
2. Im Ordner **`installieren.bat`** doppelklicken: installiert Python, Git und die Pakete und legt
   „Dart-Scorer“ auf den Desktop. (Wenn es dazu auffordert, einmal schließen und noch einmal starten.)
3. Spotify-App installieren und anmelden, in Spotify eine eigene Playlist **„Walk-ons“** anlegen.
4. App starten, in den Einstellungen bei „Musik“ Spotify verbinden (Anleitung steht dort).

Gestartet wird danach mit **„Dart-Scorer“ auf dem Desktop** bzw. `start.bat`: holt Updates und startet.

## Starten (Mac)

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

## Spielmodi

X01 (101 bis 1001, Legs oder Sets), Cricket (mit Punkten, ohne Punkte, Cut-Throat), Around the Clock, Shanghai,
Killer, Bob's 27 und 121. Dazu die Darts-WM, die Liga, ein Karrieremodus (Saison mit 7 Turnieren und Order of Merit)
und eine Statistik-Seite mit Average-Verlauf und Vergleich.

## Online-Duell

Menü → Online-Duell → „Code erzeugen“ und den Code (z. B. DART-4827) dem Gegner schicken, der ihn unter „Beitreten“
eingibt. Jeder spielt an seinem eigenen Board mit seinen Kameras, übertragen werden nur die Würfe über einen
öffentlichen MQTT-Dienst (broker.hivemq.com, kein Konto nötig). Video nebenbei per WhatsApp oder FaceTime.

Zum Testen auf einem Rechner: zweites Fenster mit `python3.13 app.py --ohne-kamera --port 8081` starten.

## Was nicht im Repository liegt

Alles, was jeder Rechner selbst erzeugt, bleibt lokal (siehe `.gitignore`): Spielstände, Spielerprofile, Rekorde,
Einstellungen, die Kamera-Kalibrierung, die erzeugten Ansagen (`sounds/`), Protokollbilder und der ElevenLabs-Schlüssel.
Ein Update überschreibt davon nichts.
