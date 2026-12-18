"""Weihnachtsmodus "Beat Rapid Ricky": Level-System gegen Ricky Evans.

Level 1 = Ricky mit Average 25, jedes Level +5, Level 19 = Average 115. Ein Leg pro Level (501, Double Out),
der Spieler beginnt immer. Nach jeweils 3 Siegen ein Speicherpunkt (Pause, Speichern). Eine Niederlage
setzt auf Level 1 zurueck. Rekord = hoechstes erreichtes Level, wer Level 19 schlaegt, ist Gesamtsieger.

Die Rekorde aller Geraete werden ueber denselben oeffentlichen MQTT-Briefkasten wie das Online-Duell geteilt
(retained Nachrichten). Jede App merkt sich die empfangene Liste zusaetzlich selbst, falls der Server
Eintraege vergisst."""
import json
import os
import re
import threading
import time
import uuid

HIER = os.path.dirname(os.path.abspath(__file__))
DATEI = os.path.join(HIER, "beat_ricky.json")              # eigener Stand (bleibt auf dem Rechner)
ONLINE_DATEI = os.path.join(HIER, "beat_ricky_bestenliste.json")
LEVEL_MAX = 19
SET = 3                                                      # Siege bis zum Speicherpunkt
RICKY = dict(name="Ricky Evans", spitzname="Rapid", land="ENG")
SONG = ("Merry Christmas Everyone", "Shakin' Stevens")
# Standard (Vincents Einstellung): Intro ab Songanfang, waehrend der MC ansagt, dann Sprung zum Refrain bei 1:47
WALKON_STANDARD = dict(start=107, dauer=14, intro_modus="laufen", intro_start=0, schleife=8)
# MC wie im Ally Pally, eigene Fassung nur fuer diesen Modus (normale Spiele behalten Rickys normales Intro)
MC_INTRO = dict(intro="And now... it wouldn't be Christmas without him... Time to welcome... "
                      "the fastest player on this planet...",
                name="Iiiiiiiiiiiiiiiiit's... Rapid... Ricky Evans!", ohne_ladies=True, eigen=True)
THEMA = "dartscorer-vg/v1/ricky/rekord/"


def avg(level):
    return 25 + 5 * (max(1, min(LEVEL_MAX, int(level))) - 1)


def _json(pfad, standard):
    try:
        with open(pfad, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return standard


def _schreiben(pfad, d):
    try:
        tmp = pfad + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(d, f, ensure_ascii=False, indent=1)
        os.replace(tmp, pfad)
    except Exception as e:
        print("Beat Ricky: konnte nicht speichern:", e)


def laden():
    d = _json(DATEI, {})
    d.setdefault("spieler", {})
    d.setdefault("geraet", uuid.uuid4().hex[:8])
    d.setdefault("letzter", None)
    return d


def speichern(d):
    _schreiben(DATEI, d)


def eintrag(d, name):
    return d["spieler"].setdefault(name, dict(level=1, rekord=0, sieg=False, datum=None))


def rekord_setzen(d, name, level, sieg=False):
    """Hoechstes erreichtes Level merken. True, wenn es ein neuer Rekord ist."""
    e = eintrag(d, name)
    neu = level > e.get("rekord", 0) or (sieg and not e.get("sieg"))
    if neu:
        e["rekord"] = max(e.get("rekord", 0), level)
        e["sieg"] = e.get("sieg") or sieg
        e["datum"] = time.strftime("%Y-%m-%d")
    return neu


def _datum_text(iso):
    if not iso:
        return ""
    try:
        t = time.mktime(time.strptime(iso, "%Y-%m-%d"))
        tage = int((time.mktime(time.strptime(time.strftime("%Y-%m-%d"), "%Y-%m-%d")) - t) // 86400)
        return "heute" if tage <= 0 else ("gestern" if tage == 1 else f"vor {tage} Tagen")
    except Exception:
        return ""


def bestenliste(d, online=None):
    """Alle Rekorde (eigene + andere Geraete), bestes zuerst."""
    liste = {}
    for name, e in d["spieler"].items():
        if e.get("rekord"):
            liste[(d["geraet"], name)] = dict(name=name, level=e["rekord"], sieg=bool(e.get("sieg")),
                                               datum=e.get("datum"), hier=True)
    for k, e in (online if online is not None else _json(ONLINE_DATEI, {})).items():
        g = e.get("geraet")
        if g == d["geraet"] or not e.get("name") or not e.get("level"):
            continue
        liste[(g, e["name"])] = dict(name=e["name"], level=int(e["level"]), sieg=bool(e.get("sieg")),
                                     datum=e.get("datum"), hier=False)
    out = sorted(liste.values(), key=lambda x: (-x["level"], -int(x["sieg"]), x.get("datum") or ""))
    for i, e in enumerate(out, 1):
        e["platz"] = i
        e["wann"] = _datum_text(e.get("datum"))
    return out


def platz(d, name, online=None):
    for e in bestenliste(d, online):
        if e["hier"] and e["name"] == name:
            return e["platz"]
    return None


def uebersicht(d, lauf=None, profile=(), song_fehlt=False, online_status=None, online=None):
    name = (lauf or {}).get("name") or d.get("letzter") or (profile[0] if profile else "")
    e = d["spieler"].get(name) or dict(level=1, rekord=0, sieg=False)
    return dict(name=name, level_max=LEVEL_MAX, set=SET, avgs=[avg(n) for n in range(1, LEVEL_MAX + 1)],
                gespeichert=e.get("level", 1), rekord=e.get("rekord", 0), sieg=bool(e.get("sieg")),
                bestenliste=bestenliste(d, online), profile=list(profile), lauf=lauf, song_fehlt=song_fehlt,
                online=online_status, song=dict(titel=SONG[0], artist=SONG[1]),
                walkon=d.get("walkon"), walkon_standard=WALKON_STANDARD)


# ------------------------------------------------------------ geteilte Bestenliste (MQTT)
def _slug(name):
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")[:40] or "x"


class Bestenliste:
    """Schickt die eigenen Rekorde an alle Geraete und sammelt die der anderen (laeuft im Hintergrund)."""

    def __init__(self, daten, geaendert=None):
        self.daten = daten
        self.geaendert = geaendert or (lambda: None)
        self.online = _json(ONLINE_DATEI, {})
        self.client = None
        self.status = "aus"
        self.lock = threading.Lock()
        self._gestartet = False

    def starten(self):
        if self._gestartet:
            return
        self._gestartet = True
        threading.Thread(target=self._verbinden, daemon=True).start()

    def _verbinden(self):
        try:
            import paho.mqtt.client as mqtt
            from online import BROKER, WEGE
        except Exception:
            self.status = "fehler"
            return
        for port, tls, transport in WEGE:
            try:
                c = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2,
                                client_id="dartscorer-ricky-" + uuid.uuid4().hex[:8], transport=transport)
                if tls:
                    try:
                        import certifi
                        c.tls_set(ca_certs=certifi.where())
                    except ImportError:
                        c.tls_set()
                c.on_connect = self._verbunden
                c.on_message = self._nachricht
                c.on_disconnect = lambda *a, **k: setattr(self, "status", "getrennt")
                c.reconnect_delay_set(2, 30)
                c.connect(BROKER, port, keepalive=60)
                c.loop_start()
                self.client = c
                return
            except Exception:
                continue
        self.status = "fehler"

    def _verbunden(self, client, userdata, flags, rc, props=None):
        self.status = "live"
        client.subscribe(THEMA + "#", qos=1)
        self.alle_senden()
        self.geaendert()

    def _nachricht(self, client, userdata, msg):
        try:
            e = json.loads(msg.payload.decode("utf-8"))
        except Exception:
            return
        if not isinstance(e, dict) or e.get("geraet") == self.daten.get("geraet"):
            return
        with self.lock:
            k = msg.topic[len(THEMA):]
            alt = self.online.get(k)
            if alt == e:
                return
            self.online[k] = e
            _schreiben(ONLINE_DATEI, self.online)
        self.geaendert()

    def senden(self, name):
        e = self.daten["spieler"].get(name)
        if not self.client or not e or not e.get("rekord"):
            return
        nachricht = dict(name=name, level=e["rekord"], sieg=bool(e.get("sieg")), datum=e.get("datum"),
                         geraet=self.daten["geraet"])
        try:
            self.client.publish(f"{THEMA}{self.daten['geraet']}/{_slug(name)}", json.dumps(nachricht),
                                qos=1, retain=True)
        except Exception as ex:
            print("Beat Ricky: Rekord nicht gesendet:", ex)

    def alle_senden(self):
        for name in list(self.daten["spieler"]):
            self.senden(name)
