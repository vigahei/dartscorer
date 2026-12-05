"""Walk-on-Musik ueber Spotify (Web API). Laeuft auf jedem System (Windows, Mac, Linux).

Voraussetzungen:
- Spotify Premium (sonst laesst Spotify die Wiedergabe nicht von aussen steuern)
- Die Spotify-App laeuft auf diesem Rechner und ist angemeldet (sie spielt die Musik ab)
- Einmalig eine eigene "App" im Spotify-Entwicklerbereich (developer.spotify.com/dashboard) mit
  der Redirect-URI http://127.0.0.1:8080/spotify/callback anlegen; deren Client-ID in den Einstellungen
  eintragen und einmal "Mit Spotify verbinden" klicken (auf diesem Rechner).
- In Spotify eine eigene Playlist "Walk-ons" mit allen Walk-on-Songs (und Intro-Liedern).

Die Zugangsdaten liegen in spotify.json neben der App (nie im Repository).
"""
import base64
import hashlib
import json
import os
import secrets
import threading
import time
import urllib.error
import urllib.parse
import urllib.request

from musik_apple import _norm, song_finden, PLAYLIST, ENDSONG   # gemeinsame Hilfen

HIER = os.path.dirname(os.path.abspath(__file__))
DATEI = os.path.join(HIER, "spotify.json")
REDIRECT = "http://127.0.0.1:8080/spotify/callback"
SCOPES = ("user-read-playback-state user-modify-playback-state playlist-read-private playlist-read-collaborative "
          "playlist-modify-private playlist-modify-public")
API = "https://api.spotify.com/v1"

_lock = threading.Lock()
_cfg = None
_verifier = None
_cache = {"zeit": 0, "songs": None, "fehler": None}
_geraet = {"id": None, "zeit": 0}


def _laden():
    global _cfg
    if _cfg is None:
        try:
            with open(DATEI, encoding="utf-8") as f:
                _cfg = json.load(f)
        except Exception:
            _cfg = {}
    return _cfg


def _speichern():
    with open(DATEI, "w", encoding="utf-8") as f:
        json.dump(_cfg, f, indent=1)


# ------------------------------------------------------------------ Anmeldung (OAuth mit PKCE)
def client_id_setzen(cid):
    _laden()
    _cfg["client_id"] = (cid or "").strip()
    _cfg.pop("refresh_token", None)
    _cfg.pop("access_token", None)
    _speichern()


def status():
    c = _laden()
    if not c.get("client_id"):
        return dict(eingerichtet=False, verbunden=False, text="Noch keine Client-ID eingetragen")
    if not c.get("refresh_token"):
        return dict(eingerichtet=True, verbunden=False, text="Noch nicht mit Spotify verbunden")
    return dict(eingerichtet=True, verbunden=True, text="Verbunden" + (f" als {c['name']}" if c.get("name") else ""))


def login_url():
    """Adresse fuer den Browser (auf diesem Rechner oeffnen!)."""
    global _verifier
    c = _laden()
    if not c.get("client_id"):
        return None
    _verifier = secrets.token_urlsafe(64)[:100]
    challenge = base64.urlsafe_b64encode(hashlib.sha256(_verifier.encode()).digest()).decode().rstrip("=")
    q = dict(client_id=c["client_id"], response_type="code", redirect_uri=REDIRECT, scope=SCOPES,
             code_challenge_method="S256", code_challenge=challenge)
    return "https://accounts.spotify.com/authorize?" + urllib.parse.urlencode(q)


def _token_anfrage(daten):
    req = urllib.request.Request("https://accounts.spotify.com/api/token", data=urllib.parse.urlencode(daten).encode(),
                                 headers={"Content-Type": "application/x-www-form-urlencoded"})
    with urllib.request.urlopen(req, timeout=10) as r:
        return json.loads(r.read().decode())


def login_abschliessen(code):
    """Nach der Rueckleitung von Spotify: Code gegen Token tauschen. Gibt (ok, text) zurueck."""
    c = _laden()
    if not _verifier:
        return False, "Bitte die Anmeldung neu starten."
    try:
        t = _token_anfrage(dict(grant_type="authorization_code", code=code, redirect_uri=REDIRECT,
                                client_id=c["client_id"], code_verifier=_verifier))
    except urllib.error.HTTPError as e:
        return False, f"Spotify hat die Anmeldung abgelehnt ({e.code}): {e.read().decode(errors='replace')[:200]}"
    except Exception as e:
        return False, f"Spotify nicht erreichbar: {e}"
    with _lock:
        c["access_token"] = t["access_token"]
        c["refresh_token"] = t.get("refresh_token", c.get("refresh_token"))
        c["laeuft_ab"] = time.time() + int(t.get("expires_in", 3600)) - 60
        _speichern()
    ich = _api("GET", "/me")
    if isinstance(ich, dict):
        c["name"] = ich.get("display_name") or ich.get("id")
        _speichern()
    _cache["zeit"] = 0
    return True, "Mit Spotify verbunden."


def _token():
    c = _laden()
    if not c.get("refresh_token"):
        return None
    if c.get("access_token") and time.time() < c.get("laeuft_ab", 0):
        return c["access_token"]
    try:
        t = _token_anfrage(dict(grant_type="refresh_token", refresh_token=c["refresh_token"], client_id=c["client_id"]))
    except Exception as e:
        print("Spotify-Anmeldung abgelaufen, bitte in den Einstellungen neu verbinden:", e)
        return None
    with _lock:
        c["access_token"] = t["access_token"]
        if t.get("refresh_token"):
            c["refresh_token"] = t["refresh_token"]
        c["laeuft_ab"] = time.time() + int(t.get("expires_in", 3600)) - 60
        _speichern()
    return c["access_token"]


class Fehler(Exception):
    def __init__(self, code, text):
        super().__init__(f"{code}: {text}")
        self.code, self.text = code, text


def _api(methode, pfad, daten=None, query=None, still=False):
    """Ein Aufruf der Web API. Gibt das JSON (oder {} bei 204) zurueck, None bei Fehler."""
    tok = _token()
    if not tok:
        if not still:
            print("Spotify ist nicht verbunden (Einstellungen > Musik).")
        return None
    url = (pfad if pfad.startswith("http") else API + pfad)
    if query:
        url += ("&" if "?" in url else "?") + urllib.parse.urlencode(query)
    body = json.dumps(daten).encode() if daten is not None else (b"" if methode in ("PUT", "POST") else None)
    req = urllib.request.Request(url, data=body, method=methode,
                                 headers={"Authorization": "Bearer " + tok, "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=10) as r:
            roh = r.read()
            return json.loads(roh.decode()) if roh else {}
    except urllib.error.HTTPError as e:
        text = e.read().decode(errors="replace")[:300]
        if e.code == 401:
            _laden()["laeuft_ab"] = 0
        if not still:
            print(f"Spotify meldet {e.code} bei {methode} {pfad}: {text}")
        raise Fehler(e.code, text)
    except Exception as e:
        if not still:
            print("Spotify nicht erreichbar:", e)
        return None


def _geraet_id(neu=False):
    """Das Abspielgeraet: bevorzugt die Spotify-App auf diesem Computer."""
    if not neu and _geraet["id"] and time.time() - _geraet["zeit"] < 300:
        return _geraet["id"]
    try:
        d = _api("GET", "/me/player/devices") or {}
    except Fehler:
        return None
    geraete = d.get("devices", [])
    if not geraete:
        print("Spotify: kein Abspielgeraet gefunden. Ist die Spotify-App auf diesem Rechner geoeffnet und angemeldet?")
        return None
    wahl = ([g for g in geraete if g.get("is_active") and g.get("type") == "Computer"] or
            [g for g in geraete if g.get("type") == "Computer"] or [g for g in geraete if g.get("is_active")] or geraete)[0]
    _geraet.update(id=wahl["id"], zeit=time.time())
    return wahl["id"]


def _player(methode, pfad, daten=None, query=None):
    """Player-Befehl an unser Geraet; bei 'kein aktives Geraet' Geraet neu suchen und nochmal."""
    for versuch in range(2):
        gid = _geraet_id(neu=versuch > 0)
        if not gid:
            return False
        q = dict(query or {}, device_id=gid)
        try:
            _api(methode, pfad, daten, q, still=versuch == 0)
            return True
        except Fehler as e:
            if e.code == 403 and "PREMIUM" in e.text.upper():
                print("Spotify: Fuer die Steuerung ist Spotify Premium noetig.")
                return False
            if versuch == 1:
                return False
    return False


# ------------------------------------------------------------------ Playlist automatisch fuellen, Suche
def _playlist_id():
    url = "/me/playlists?limit=50"
    while url:
        d = _api("GET", url) or {}
        pl = next((p for p in d.get("items", []) if p and _norm(p.get("name")) == _norm(PLAYLIST)), None)
        if pl:
            return pl["id"]
        url = d.get("next")
    return None


def suche(text, anzahl=8):
    """Songs bei Spotify suchen: [{'id', 'titel', 'artist', 'dauer'}]."""
    if not text or not status()["verbunden"]:
        return []
    try:
        d = _api("GET", "/search", query=dict(q=text, type="track", limit=min(10, anzahl))) or {}
    except Fehler:
        return []
    return [dict(id=t["uri"], titel=t.get("name", ""), artist=", ".join(a.get("name", "") for a in t.get("artists", [])[:2]),
                 dauer=int(t.get("duration_ms", 240000) / 1000)) for t in (d.get("tracks") or {}).get("items", []) if t]


def _bester_treffer(titel, artist):
    for q in (f'track:"{titel}" artist:"{artist}"' if artist else None, f"{titel} {artist}".strip()):
        if not q:
            continue
        treffer = suche(q, 10)
        gut = song_finden(treffer, titel, artist)
        if gut:
            return gut
    return None


def hinzufuegen(uris):
    """Songs (URIs) zur Playlist "Walk-ons" hinzufuegen; legt sie bei Bedarf an."""
    uris = [u for u in uris if str(u).startswith("spotify:track:")]
    if not uris:
        return True
    try:
        pid = _playlist_id()
        if not pid:
            pl = _api("POST", "/me/playlists", dict(name=PLAYLIST, public=False,
                                                     description="Walk-on-Songs fuer den Dart-Scorer")) or {}
            pid = pl.get("id")
        if not pid:
            return False
        for i in range(0, len(uris), 100):
            _api("POST", f"/playlists/{pid}/items", dict(uris=uris[i:i + 100]))
    except Fehler:
        return False
    _cache["zeit"] = 0
    return True


def playlist_auffuellen(wunsch):
    """Legt die Playlist "Walk-ons" an (falls noetig) und ergaenzt alle gewuenschten Songs, die noch fehlen.
    wunsch: Liste (titel, artist). Gibt (hinzugefuegt, nicht_gefunden) zurueck."""
    _cache["zeit"] = 0
    vorhanden, _ = liste()
    vorhanden = vorhanden or []
    neu, fehlt = [], []
    for titel, artist in wunsch:
        if not titel or song_finden(vorhanden, titel, artist):
            continue
        t = _bester_treffer(titel, artist)
        if t and t["id"] not in neu:
            neu.append(t["id"])
        elif not t:
            fehlt.append(f"{titel} – {artist}")
    if neu:
        hinzufuegen(neu)
    print(f"Spotify-Playlist '{PLAYLIST}': {len(neu)} Songs ergaenzt" + (f", nicht gefunden: {', '.join(fehlt)}" if fehlt else ""))
    return len(neu), fehlt


# ------------------------------------------------------------------ dieselben Funktionen wie musik_apple
def liste():
    """Alle Songs der Spotify-Playlist "Walk-ons": [{'id', 'titel', 'artist', 'dauer'}] oder (None, Fehlertext)."""
    if time.time() - _cache["zeit"] < 60 and (_cache["songs"] is not None or _cache["fehler"]):
        return _cache["songs"], _cache["fehler"]
    st = status()
    if not st["verbunden"]:
        return None, "Spotify: " + st["text"] + " (Einstellungen > Musik)"
    try:
        pl, url = None, "/me/playlists?limit=50"
        while url and not pl:
            d = _api("GET", url) or {}
            pl = next((p for p in d.get("items", []) if p and _norm(p.get("name")) == _norm(PLAYLIST)), None)
            url = d.get("next")
        if not pl:
            songs, fehler = None, f'In Spotify gibt es noch keine eigene Playlist "{PLAYLIST}".'
        else:
            songs, url = [], f"/playlists/{pl['id']}/items?limit=100"
            while url:
                try:
                    d = _api("GET", url) or {}
                except Fehler as e:
                    if e.code == 400 and "limit=100" in url:      # neuere Spotify-Grenzen: kleinere Seiten
                        url = url.replace("limit=100", "limit=50")
                        continue
                    raise
                for e in d.get("items", []):
                    t = (e or {}).get("item") or (e or {}).get("track")
                    if t and t.get("uri", "").startswith("spotify:track:"):
                        songs.append(dict(id=t["uri"], titel=t.get("name", ""),
                                          artist=", ".join(a.get("name", "") for a in t.get("artists", [])[:2]),
                                          dauer=int(t.get("duration_ms", 240000) / 1000)))
                url = d.get("next")
            fehler = None
    except Fehler as e:
        songs, fehler = None, f"Spotify meldet {e.code}"
    _cache.update(zeit=time.time(), songs=songs, fehler=fehler)
    return songs, fehler


def _lautst(v):
    return _player("PUT", "/me/player/volume", query=dict(volume_percent=max(0, min(100, int(v)))))


def abspielen(song_id, start=0, lautstaerke=80):
    if not str(song_id).startswith("spotify:track:"):
        return False
    _lautst(lautstaerke)
    ok = _player("PUT", "/me/player/play", dict(uris=[song_id], position_ms=int(max(0, float(start or 0)) * 1000)))
    if ok:
        _warten_bis(start, song_id=song_id)
    return ok


def _warten_bis(sekunde, hoechstens=3.0, song_id=None):
    """Wartet, bis (der richtige Song) an der Stelle laeuft. Mit song_id zaehlt die Position des vorherigen
    Songs nicht mit, sonst wuerde z. B. ein weit gelaufenes Intro-Lied faelschlich als "angekommen" gelten."""
    ende = time.time() + hoechstens
    while time.time() < ende:
        try:
            d = _api("GET", "/me/player", still=True) or {}
        except Fehler:
            d = {}
        pos = (d.get("progress_ms") or 0) / 1000.0
        uri = (d.get("item") or {}).get("uri")
        if (song_id is None or uri == song_id) and float(sekunde) - 1 <= pos <= float(sekunde) + 4:
            return True
        time.sleep(0.1)
    return False


def position():
    try:
        d = _api("GET", "/me/player", still=True) or {}
    except Fehler:
        return 0.0
    return (d.get("progress_ms") or 0) / 1000.0


def ausblenden(dauer=2.5, lautstaerke=80):
    schritte = 5
    for i in range(schritte - 1, -1, -1):
        _lautst(lautstaerke * i / schritte)
        time.sleep(dauer / schritte)
    _player("PUT", "/me/player/pause")
    _lautst(lautstaerke)


def stopp(lautstaerke=80):
    _player("PUT", "/me/player/pause")
    _lautst(lautstaerke)


def springen(sekunde):
    _player("PUT", "/me/player/seek", query=dict(position_ms=int(max(0, sekunde) * 1000)))


def springen_weich(sekunde, aus=0.35, ein=0.25, lautstaerke=80):
    """Intro -> Refrain: kurz leiser, springen, wieder laut (jeder Befehl geht uebers Internet,
    daher nur wenige Stufen)."""
    _lautst(lautstaerke * 0.4)
    time.sleep(aus / 2)
    _lautst(0)
    springen(sekunde)
    _warten_bis(sekunde, 2.0)
    _lautst(lautstaerke * 0.6)
    time.sleep(ein / 2)
    _lautst(lautstaerke)


def wechseln_weich(song_id, sekunde, aus=0.35, ein=0.25, lautstaerke=80):
    """Vom Intro-Lied zum Walk-on-Song wechseln."""
    _lautst(lautstaerke * 0.4)
    time.sleep(aus / 2)
    _lautst(0)
    _player("PUT", "/me/player/play", dict(uris=[song_id], position_ms=int(max(0, sekunde) * 1000)))
    if not _warten_bis(sekunde, 5.0, song_id=song_id):
        springen(sekunde)               # falls Spotify doch am Anfang gestartet hat
        _warten_bis(sekunde, 2.0, song_id=song_id)
    _lautst(lautstaerke * 0.6)
    time.sleep(ein / 2)
    _lautst(lautstaerke)


_vorhoer_nr = 0


def vorhoeren(song_id, start=0, dauer=22):
    global _vorhoer_nr
    _vorhoer_nr += 1
    meine = _vorhoer_nr
    if not abspielen(song_id, start):
        return
    ende = time.time() + float(dauer)
    while time.time() < ende:
        if meine != _vorhoer_nr:
            return
        time.sleep(0.2)
    if meine == _vorhoer_nr:
        ausblenden(1.5)


def vorhoeren_stopp():
    global _vorhoer_nr
    _vorhoer_nr += 1
    stopp()


def endsong(dauer=45):
    songs, _ = liste()
    so = song_finden(songs, ENDSONG, "Planet Funk")
    if so:
        abspielen(so["id"], 0, 70)
        return True
    return False
