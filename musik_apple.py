"""Walk-on-Musik ueber die Musik-App (Apple Music) auf dem Mac, gesteuert per AppleScript.
Die Songs kommen aus der Playlist "Walk-ons" in deiner Mediathek. (Wird ueber musik.py angesprochen.)"""
import re
import subprocess
import sys
import time

PLAYLIST = "Walk-ons"


def _osa(skript):
    if sys.platform != "darwin":
        return "", 1, "Nur auf dem Mac verfuegbar"
    try:
        r = subprocess.run(["osascript", "-e", skript], capture_output=True, text=True, timeout=15)
        return r.stdout.strip(), r.returncode, r.stderr.strip()
    except Exception as e:
        return "", 1, str(e)


def liste():
    """Alle Songs der Playlist: [{'id', 'titel', 'artist'}] oder (None, Fehlertext)."""
    skript = f'''
tell application "Music"
  if not (exists playlist "{PLAYLIST}") then return "FEHLT"
  set ausgabe to ""
  repeat with t in (every track of playlist "{PLAYLIST}")
    set ausgabe to ausgabe & (persistent ID of t) & tab & (name of t) & tab & (artist of t) & tab & ((duration of t) as integer) & linefeed
  end repeat
  return ausgabe
end tell'''
    out, code, err = _osa(skript)
    if code != 0:
        return None, "Musik-App nicht erreichbar: " + (err or "unbekannter Fehler")
    if out == "FEHLT":
        return None, f'In der Musik-App gibt es noch keine Playlist "{PLAYLIST}".'
    songs = []
    for zeile in out.splitlines():
        teile = zeile.split("\t")
        if len(teile) >= 3 and re.fullmatch(r"[0-9A-F]+", teile[0]):
            dauer = int(teile[3]) if len(teile) > 3 and teile[3].strip().isdigit() else 240
            songs.append(dict(id=teile[0], titel=teile[1], artist=teile[2], dauer=dauer))
    return songs, None


def _an_stelle(song_id, s, versuche=160):
    """AppleScript-Teil: wartet, bis wirklich DIESER Song laeuft (nicht noch der vorherige), setzt ihn
    auf Sekunde s und prueft, dass er dort steht. Streaming-Songs brauchen manchmal ein paar Sekunden."""
    return f'''
  repeat {versuche} times
    try
      if (persistent ID of current track) is "{song_id}" and player state is playing then
        set p to player position
        if p >= ({s} - 0.5) and p <= ({s} + 4) then exit repeat
        set player position to {s}
      end if
    end try
    delay 0.05
  end repeat'''


def abspielen(song_id, start=0, lautstaerke=80):
    if not re.fullmatch(r"[0-9A-F]+", str(song_id)):
        return False
    start = max(0, int(start or 0))
    skript = f'''
tell application "Music"
  try
    set shuffle enabled to false
    set song repeat to off
  end try
  set t to (first track of playlist "{PLAYLIST}" whose persistent ID is "{song_id}")
  set sound volume to 0
  try
    play t
  on error
    delay 1.5
    play t
  end try
{_an_stelle(song_id, start)}
  set sound volume to {int(lautstaerke)}
end tell'''
    _, code, fehler = _osa(skript)
    if code != 0:
        _osa(f'tell application "Music" to set sound volume to {int(lautstaerke)}')
        print("Musik-App meldet:", fehler or "unbekannter Fehler")
        if "-28" in (fehler or ""):
            print("-> Die Musik-App kann diesen Song gerade nicht abspielen. In der Playlist 'Walk-ons' pruefen, ob er "
                  "ausgegraut ist oder nur in der Cloud liegt (dann laden), sonst eine andere Version hinzufuegen.")
        if "-1743" in (fehler or ""):
            print("-> macOS blockiert die Steuerung. Systemeinstellungen > Datenschutz & Sicherheit > "
                  "Automation > Terminal: 'Musik' einschalten.")
    return code == 0


def ausblenden(dauer=2.5, lautstaerke=80):
    schritte = 10
    for i in range(schritte, -1, -1):
        _osa(f'tell application "Music" to set sound volume to {int(lautstaerke * i / schritte)}')
        time.sleep(dauer / schritte)
    _osa('tell application "Music" to pause')
    _osa(f'tell application "Music" to set sound volume to {int(lautstaerke)}')


def stopp(lautstaerke=80):
    _osa('tell application "Music" to pause')
    _osa(f'tell application "Music" to set sound volume to {int(lautstaerke)}')


_vorhoer_nr = 0


def vorhoeren(song_id, start=0, dauer=22):
    """Spielt den Walk-on-Ausschnitt zur Probe und blendet danach aus (im Hintergrund aufrufen)."""
    global _vorhoer_nr
    _vorhoer_nr += 1
    meine = _vorhoer_nr
    if not abspielen(song_id, start):
        return
    ende = time.time() + float(dauer)
    while time.time() < ende:
        if meine != _vorhoer_nr:
            return          # inzwischen wurde etwas anderes gestartet oder gestoppt
        time.sleep(0.2)
    if meine == _vorhoer_nr:
        ausblenden(1.5)


def vorhoeren_stopp():
    global _vorhoer_nr
    _vorhoer_nr += 1
    stopp()


def springen(sekunde):
    """Springt im laufenden Song an eine Stelle (fuer Intro -> Refrain beim Walk-on)."""
    s = max(0, int(sekunde))
    _osa(f'''tell application "Music"
  repeat 15 times
    try
      set player position to {s}
    end try
    if (player position) >= ({s} - 1) then exit repeat
    delay 0.2
  end repeat
end tell''')


def _norm(text):
    """Titel vergleichbar machen: Klein, typografische Apostrophe, ohne (feat. ...), [Remastered], Satzzeichen."""
    t = (text or "").lower()
    t = t.replace("\u2019", "'").replace("\u2018", "'").replace("`", "'").replace("\u00b4", "'")
    t = re.sub(r"[\(\[].*?[\)\]]", " ", t)
    t = re.sub(r"\s-\s.*$", " ", t)                 # "Titel - Radio Edit"
    t = re.sub(r"\b(feat|ft)\.?\s.*$", " ", t)
    t = t.replace("&", "and")
    t = re.sub(r"[^a-z0-9 ]", "", t)
    return re.sub(r"\s+", " ", t).strip()


def song_finden(songs, titel, artist=""):
    """Sucht einen Song in der Playlist, tolerant bei Schreibweisen. Gibt den Song oder None zurueck."""
    if not songs or not titel:
        return None
    nt, na = _norm(titel), _norm(artist).split(" ")[0] if artist else ""
    kandidaten = [s for s in songs if _norm(s["titel"]) == nt] or \
                 [s for s in songs if nt and (nt in _norm(s["titel"]) or _norm(s["titel"]) in nt)]
    if na:
        mit_artist = [s for s in kandidaten if na in _norm(s["artist"])]
        if mit_artist:
            return mit_artist[0]
    return kandidaten[0] if kandidaten else None


ENDSONG = "Chase the Sun"


def endsong(dauer=45):
    """Spielt das typische Darts-Lied nach dem Matchsieg (falls in der Playlist)."""
    songs, _ = liste()
    so = song_finden(songs, ENDSONG, "Planet Funk")
    if so:
        abspielen(so["id"], 0, 70)
        return True
    return False


def springen_weich(sekunde, aus=0.35, ein=0.25):
    """Uebergang vom Intro zum Refrain: kurz und sauber ausblenden, springen, sobald die Stelle
    wirklich spielt sofort wieder einblenden. Alles in einem Aufruf, damit keine Luecke entsteht."""
    s = max(0, int(sekunde))
    _osa(f'''tell application "Music"
  set v to sound volume
  repeat with i from 1 to 5
    set sound volume to (v * (5 - i) / 5)
    delay {aus / 5:.3f}
  end repeat
  set player position to {s}
  repeat 40 times
    if (player position) >= ({s} - 0.5) then exit repeat
    delay 0.05
    try
      set player position to {s}
    end try
  end repeat
  repeat with i from 1 to 4
    set sound volume to (v * i / 4)
    delay {ein / 4:.3f}
  end repeat
  set sound volume to v
end tell''')


def position():
    out, code, _ = _osa('tell application "Music" to get player position')
    try:
        return float(out.strip().replace(",", ".")) if code == 0 else 0.0
    except ValueError:
        return 0.0


def wechseln_weich(song_id, sekunde, aus=0.35, ein=0.25):
    """Vom Intro-Lied zum Walk-on-Song wechseln: kurz ausblenden, Song starten, erst wenn wirklich der
    Walk-on-Song an der richtigen Stelle laeuft wieder einblenden. (Songs, die nur in der Cloud liegen,
    brauchen laenger: in der Musik-App laden = schnellerer Wechsel.)"""
    s = max(0, int(sekunde))
    _osa(f'''tell application "Music"
  set v to sound volume
  repeat with i from 1 to 5
    set sound volume to (v * (5 - i) / 5)
    delay {aus / 5:.3f}
  end repeat
  set t to (first track of playlist "{PLAYLIST}" whose persistent ID is "{song_id}")
  try
    play t
  on error
    delay 0.5
    play t
  end try
{_an_stelle(song_id, s)}
  repeat with i from 1 to 4
    set sound volume to (v * i / 4)
    delay {ein / 4:.3f}
  end repeat
  set sound volume to v
end tell''')
