"""Online-Duell: zwei Dart-Scorer spielen ueber das Internet gegeneinander.

Jeder spielt an seinem eigenen Board mit eigenen Kameras. Uebertragen werden die Spielzuege
(Dart, Korrektur, Darts gezogen, Ausbullen) und nach einem Checkout die Kamerabilder des Siegdarts
(fuers Replay auf dem TV des Gegners, eine Nachricht pro Kamera). Beide Rechner rechnen denselben
Spielstand nach, deshalb reicht ein oeffentlicher MQTT-Broker als Briefkasten, ohne Konto.
Jeder Zug hat eine laufende Nummer; fehlt einer, wird der komplette Verlauf neu geschickt."""
import hashlib
import json
import os
import random
import threading
import time
import uuid

BROKER = os.environ.get("DARTSCORER_BROKER", "broker.hivemq.com")
# (Port, TLS, Transport) – der Reihe nach probieren, falls ein Netz etwas sperrt
WEGE = [(8883, True, "tcp"), (8884, True, "websockets"), (1883, False, "tcp")]
if os.environ.get("DARTSCORER_BROKER_PORT"):
    WEGE = [(int(os.environ["DARTSCORER_BROKER_PORT"]), False, "tcp")]
THEMA = "dartscorer-vg/v1/duell/"


def code_neu():
    return "%04d" % random.randrange(10000)


def code_normal(text):
    ziffern = "".join(c for c in str(text) if c.isdigit())
    return ziffern[-4:] if len(ziffern) >= 4 else None


class Duell:
    def __init__(self, app, rolle, code, ich_info, einstellungen=None):
        self.app = app
        self.rolle = rolle                   # "host" oder "gast"
        self.code = code
        self.ich = 0 if rolle == "host" else 1
        self.ich_info = ich_info             # name, spitzname, land, walkon (ohne Song-ID)
        self.einstellungen = einstellungen or {}
        self.gegner = None
        self.gegner_id = None
        self.id = uuid.uuid4().hex[:10]
        self.status = "verbinde"
        self.fehler = None
        self.cfg = None                      # laufendes Spiel
        self.log = []                        # alle Spielzuege in Reihenfolge
        self.eingang = []                    # empfangene Zuege, die noch nicht angewendet werden konnten
        self.kontakt = 0.0
        self.rtt = None
        self.reaktion = None
        self.lock = threading.RLock()
        self.client = None
        self._weg = False
        threading.Thread(target=self._verbinden, daemon=True).start()
        threading.Thread(target=self._herzschlag, daemon=True).start()

    # ---------------------------------------------- Verbindung
    def _verbinden(self):
        try:
            import paho.mqtt.client as mqtt
        except ImportError:
            self.status, self.fehler = "fehler", "Das Paket paho-mqtt fehlt. Im Terminal: python3.13 -m pip install paho-mqtt"
            self.app._geaendert()
            return
        letzter = None
        for port, tls, transport in WEGE:
            if self._weg:
                return
            try:
                c = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id="dartscorer-" + self.id, transport=transport)
                if tls:
                    try:
                        import certifi
                        c.tls_set(ca_certs=certifi.where())
                    except ImportError:
                        c.tls_set()
                c.on_connect = self._verbunden
                c.on_message = self._nachricht
                c.on_disconnect = self._getrennt
                c.reconnect_delay_set(1, 8)
                c.connect(BROKER, port, keepalive=20)
                c.loop_start()
                self.client = c
                return
            except Exception as e:
                letzter = e
        self.status = "fehler"
        self.fehler = f"Keine Verbindung zum Online-Dienst ({BROKER}). Internet prüfen. ({letzter})"
        self.app._geaendert()

    def _verbunden(self, client, userdata, flags, rc, props=None):
        client.subscribe(THEMA + self.code, qos=1)
        if self.status in ("verbinde", "getrennt", "fehler"):
            self.status = "wartet" if not self.gegner else ("spiel" if self.cfg else "bereit")
            self.fehler = None
        self.senden("hallo", info=self.ich_info, rolle=self.rolle,
                    einstellungen=self.einstellungen if self.rolle == "host" else None)
        if self.cfg:
            self.senden("sync?", n=len(self.log))
        self.app._geaendert()

    def _getrennt(self, client, userdata, flags=None, rc=None, props=None):
        if not self._weg:
            self.status = "getrennt"
            self.app._geaendert()

    def senden(self, typ, **daten):
        if not self.client:
            return
        daten.update(typ=typ, von=self.id, rolle=self.rolle, t=time.time())
        try:
            self.client.publish(THEMA + self.code, json.dumps(daten, ensure_ascii=False), qos=1)
        except Exception as e:
            print("Online: Senden fehlgeschlagen:", e)

    def beenden(self):
        self._weg = True
        self.senden("tschuess")
        time.sleep(0.3)
        if self.client:
            try:
                self.client.loop_stop()
                self.client.disconnect()
            except Exception:
                pass

    def _herzschlag(self):
        while not self._weg:
            time.sleep(3)
            if self.client and self.gegner:
                with self.lock:
                    self.senden("ping", n=len(self.log), h=self._pruefsumme())

    def _pruefsumme(self):
        return hashlib.md5(json.dumps(self.log, sort_keys=True).encode()).hexdigest()[:10]

    def verbunden(self):
        return self.gegner is not None and time.time() - self.kontakt < 9

    # ---------------------------------------------- Empfang
    def _nachricht(self, client, userdata, msg):
        try:
            d = json.loads(msg.payload.decode("utf-8"))
        except Exception:
            return
        if d.get("von") == self.id or d.get("rolle") == self.rolle:
            return              # eigene Nachricht oder jemand mit derselben Rolle
        self.kontakt = time.time()
        typ = d.get("typ")
        with self.lock:
            if typ == "hallo":
                neu = d.get("von") != self.gegner_id
                self.gegner_id = d.get("von")
                self.gegner = d.get("info") or {}
                if d.get("einstellungen"):
                    self.einstellungen = d["einstellungen"]
                if neu:
                    self.senden("hallo", info=self.ich_info, rolle=self.rolle,
                                einstellungen=self.einstellungen if self.rolle == "host" else None)
                    if self.cfg:
                        # Gegner ist (neu) dazugekommen, waehrend ein Spiel laeuft: Stand mitschicken
                        self.senden("sync", cfg=self.cfg, log=self.log)
                if self.status in ("wartet", "verbinde", "getrennt"):
                    self.status = "spiel" if self.cfg else "bereit"
            elif typ == "start":
                self.cfg = d["cfg"]
                self.log, self.eingang = [], []
                self.status = "spiel"
                self.app.online_spiel_starten(self.cfg)
            elif typ == "op":
                op, n = d.get("op") or {}, int(d.get("n", -1))
                erwartet = len(self.log) + len(self.eingang)
                if n == erwartet:
                    self.eingang.append(op)
                elif n > erwartet:
                    self.senden("sync?", n=len(self.log))
            elif typ == "sync?":
                if self.cfg and (len(self.log) > int(d.get("n", 0)) or (d.get("zwang") and self.rolle == "host")):
                    self.senden("sync", cfg=self.cfg, log=self.log, zwang=bool(d.get("zwang")))
            elif typ == "sync":
                zwang = d.get("zwang") and d.get("rolle") == "host"
                if d.get("cfg") and (self.cfg is None or zwang or len(d.get("log", [])) > len(self.log) + len(self.eingang)):
                    if zwang:
                        print("Online: Spielstand vom Gastgeber uebernommen (beide hatten gleichzeitig etwas eingetragen)")
                    self.cfg = d["cfg"]
                    self.status = "spiel"
                    self.eingang = []
                    self.log = list(d["log"])
                    self.app.online_neuaufbau(self.cfg, self.log)
            elif typ == "ping":
                self.senden("pong", t0=d.get("t"))
                if self.cfg and int(d.get("n", 0)) > len(self.log) + len(self.eingang):
                    self.senden("sync?", n=len(self.log))
                elif self.cfg and self.rolle == "gast" and not self.eingang and d.get("h") and \
                        int(d.get("n", 0)) == len(self.log) and d["h"] != self._pruefsumme():
                    # Gleich viele Zuege, aber verschiedene: beide haben gleichzeitig etwas eingetragen.
                    # Der Stand des Gastgebers gilt, sonst laufen die Spielstaende auseinander.
                    self.senden("sync?", n=-1, zwang=True)
            elif typ == "pong":
                if d.get("t0"):
                    self.rtt = max(0.0, time.time() - float(d["t0"]))
            elif typ == "replaybild":
                # Kamerabilder vom Checkout des Gegners (nicht im Spielverlauf, nur fuers TV-Replay)
                threading.Thread(target=self.app.online_replaybild, args=(d,), daemon=True).start()
            elif typ == "reaktion":
                self.reaktion = dict(id=time.time(), text=str(d.get("text", ""))[:40],
                                     name=(self.gegner or {}).get("name", ""))
            elif typ == "tschuess":
                self.status = "verlassen"
        self.app._geaendert()

    # ---------------------------------------------- Spielzuege
    def zug(self, op):
        """Eigener Spielzug: in den Verlauf und an den Gegner."""
        with self.lock:
            self.log.append(op)
            self.senden("op", op=op, n=len(self.log) - 1)

    def verarbeiten(self):
        """Empfangene Zuege anwenden, sobald das Spiel so weit ist (laufend aus der Bot-Schleife aufgerufen)."""
        with self.lock:
            while self.eingang:
                op = self.eingang[0]
                if not self.app.online_anwenden(op):
                    return
                self.log.append(self.eingang.pop(0))

    def zustand(self):
        return dict(rolle=self.rolle, code=self.code, status=self.status, fehler=self.fehler, ich=self.ich,
                    ich_info=self.ich_info, gegner=self.gegner, verbunden=self.verbunden(),
                    rtt=round(self.rtt * 1000) if self.rtt is not None else None,
                    reaktion=self.reaktion, einstellungen=self.einstellungen, laeuft=self.cfg is not None)


def bull_sieger(bulls, n=2):
    """Ausbullen nachrechnen (fuer den Neuaufbau): wer zuerst naeher am Bull war."""
    import math
    runde = []
    for b in bulls:
        runde.append(round(math.hypot(b["x"], b["y"]), 1))
        if len(runde) == n:
            besten = min(runde)
            if runde.count(besten) == 1:
                return runde.index(besten)
            runde = []
    return 0
