"""Walk-on-Musik: leitet an Apple Music (nur Mac) oder Spotify (jedes System) weiter.
Welche Quelle gilt, steht in den Einstellungen ("musik_quelle"); ohne Angabe: Mac -> Apple Music, sonst Spotify."""
import sys

import musik_apple
import musik_spotify
from musik_apple import _norm, song_finden, PLAYLIST, ENDSONG   # noqa: F401  (gemeinsame Hilfen)

STANDARD = "apple" if sys.platform == "darwin" else "spotify"
_quelle = STANDARD


def quelle():
    return _quelle


def quelle_setzen(q):
    global _quelle
    _quelle = q if q in ("apple", "spotify") else STANDARD
    if _quelle == "apple" and sys.platform != "darwin":
        _quelle = "spotify"


def _b():
    return musik_spotify if _quelle == "spotify" else musik_apple


def liste():
    return _b().liste()


def aufwaermen():
    """Musik-App schon vor dem Walk-on starten und die Walk-on-Playlist einmal laden. Beim ersten Walk-on
    nach dem Start dauerte das sonst so lange, dass der Song zu spaet oder gar nicht kam."""
    if _quelle != "apple" or sys.platform != "darwin":
        return
    import threading
    threading.Thread(target=lambda: musik_apple._osa(
        f'tell application "Music"\n launch\n try\n count tracks of playlist "{PLAYLIST}"\n end try\nend tell',
        timeout=30), daemon=True).start()


def abspielen(song_id, start=0, lautstaerke=80):
    return _b().abspielen(song_id, start, lautstaerke)


def ausblenden(dauer=2.5, lautstaerke=80):
    return _b().ausblenden(dauer, lautstaerke)


def stopp(lautstaerke=80):
    return _b().stopp(lautstaerke)


def vorhoeren(song_id, start=0, dauer=22):
    return _b().vorhoeren(song_id, start, dauer)


def vorhoeren_stopp():
    return _b().vorhoeren_stopp()


def springen(sekunde):
    return _b().springen(sekunde)


def springen_weich(sekunde, aus=0.35, ein=0.25):
    return _b().springen_weich(sekunde, aus, ein)


def wechseln_weich(song_id, sekunde, aus=0.35, ein=0.25):
    return _b().wechseln_weich(song_id, sekunde, aus, ein)


def position():
    return _b().position()


def endsong(dauer=45):
    return _b().endsong(dauer)
