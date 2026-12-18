"""Walk-on-Musik ueber die Musik-App (Apple Music) auf dem Mac, gesteuert per AppleScript.
Die Songs kommen aus der Playlist "Walk-ons" in deiner Mediathek. (Wird ueber musik.py angesprochen.)"""
import re
import subprocess
import sys
import time

PLAYLIST = "Walk-ons"


def _osa(skript, timeout=15):
    if sys.platform != "darwin":
        return "", 1, "Nur auf dem Mac verfuegbar"
    try:
        r = subprocess.run(["osascript", "-e", skript], capture_output=True, text=True, timeout=timeout)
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


def _zustand():
    """(persistent ID des laufenden Songs, spielt?, Position) - in einem kurzen Aufruf."""
    out, code, _ = _osa('tell application "Music" to return (persistent ID of current track) & "|" & '
                        '(player state as text) & "|" & (player position as text)', timeout=4)
    try:
        sid, st, pos = out.split("|")
        return sid.strip(), st.strip() == "playing", float(pos.strip().replace(",", "."))
    except Exception:
        return "", False, 0.0


def _starten(song_id):
    return _osa(f'''tell application "Music"
  try
    set shuffle enabled to false
    set song repeat to off
  end try
  set t to (first track of playlist "{PLAYLIST}" whose persistent ID is "{song_id}")
  try
    play t
  on error
    delay 1.5
    play t
  end try
end tell''', timeout=20)


def _an_stelle_bringen(song_id, s, hoechstens=20.0, lautstaerke=80):
    """Wartet (stumm), bis wirklich DIESER Song laeuft (Cloud-Songs laden manchmal ein paar Sekunden).
    Dann in EINEM Aufruf: anhalten, auf Sekunde s setzen, laut stellen, abspielen. So beginnt der Walk-on
    hoerbar genau bei s, egal wie lange die Musik-App zum Laden gebraucht hat."""
    beginn = time.time()
    ende = beginn + hoechstens
    nochmal = False
    while time.time() < ende:
        sid, spielt, _ = _zustand()
        if sid == song_id and spielt:
            _osa(f'''tell application "Music"
  pause
  set player position to {s}
  set sound volume to {int(lautstaerke)}
  play
end tell''', timeout=6)
            sid, spielt, pos = _zustand()
            if sid == song_id and spielt and not (s - 0.6 <= pos <= s + 3):
                _osa(f'tell application "Music" to set player position to {s}', timeout=4)
            return True
        if sid != song_id and not nochmal and time.time() > beginn + 6:
            nochmal = True
            _starten(song_id)          # nach 6 s laeuft immer noch etwas anderes: nochmal anstossen
        time.sleep(0.15)
    return False


def _lautstaerke(v):
    _osa(f'tell application "Music" to set sound volume to {int(v)}', timeout=4)


def abspielen(song_id, start=0, lautstaerke=80):
    if not re.fullmatch(r"[0-9A-F]+", str(song_id)):
        return False
    start = max(0, int(start or 0))
    _lautstaerke(0)
    try:
        _, code, fehler = _starten(song_id)
        if code != 0:
            print("Musik-App meldet:", fehler or "unbekannter Fehler")
            if "-28" in (fehler or ""):
                print("-> Die Musik-App kann diesen Song gerade nicht abspielen. In der Playlist 'Walk-ons' pruefen, ob er "
                      "ausgegraut ist oder nur in der Cloud liegt (dann laden), sonst eine andere Version hinzufuegen.")
            if "-1743" in (fehler or ""):
                print("-> macOS blockiert die Steuerung. Systemeinstellungen > Datenschutz & Sicherheit > "
                      "Automation > Terminal: 'Musik' einschalten.")
            return False
        ok = _an_stelle_bringen(song_id, start, lautstaerke=lautstaerke)
        if not ok:
            print("Musik-App: Song startet nicht richtig (liegt er nur in der Cloud? In der Playlist laden).")
        sid, spielt, _ = _zustand()
        return sid == song_id and spielt
    finally:
        _lautstaerke(lautstaerke)       # nie stumm haengen bleiben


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
end tell''', timeout=12)


def position():
    out, code, _ = _osa('tell application "Music" to get player position')
    try:
        return float(out.strip().replace(",", ".")) if code == 0 else 0.0
    except ValueError:
        return 0.0


def wechseln_weich(song_id, sekunde, aus=0.35, ein=0.25, lautstaerke=80):
    """Vom Intro-Lied zum Walk-on-Song wechseln. Ausblenden und den neuen Song stumm starten passiert in
    EINEM AppleScript-Aufruf (jeder einzelne Aufruf kostet mit laufenden Kameras spuerbar Zeit), danach
    setzt _an_stelle_bringen den Song auf die Refrain-Stelle und macht in einem Rutsch wieder laut."""
    s = max(0, int(sekunde))
    if not re.fullmatch(r"[0-9A-F]+", str(song_id)):
        return
    try:
        _osa(f'''tell application "Music"
  set v to sound volume
  repeat with i from 1 to 4
    set sound volume to (v * (4 - i) / 4)
    delay {aus / 4:.3f}
  end repeat
  try
    set shuffle enabled to false
    set song repeat to off
  end try
  play (first track of playlist "{PLAYLIST}" whose persistent ID is "{song_id}")
end tell''', timeout=20)
        if not _an_stelle_bringen(song_id, s, lautstaerke=lautstaerke):
            print("Musik-App: Walk-on-Song kam nicht an der Refrain-Stelle an.")
    finally:
        _lautstaerke(lautstaerke)       # nie stumm haengen bleiben
