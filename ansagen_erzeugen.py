"""
Erzeugt das Caller-Paket fuer den Dart-Scorer mit ElevenLabs (Modell Eleven v3).
Alles landet im Ordner sounds/caller und wird danach ohne Internet abgespielt.

Einmalig den API-Key sicher speichern (Eingabe bleibt unsichtbar):
    python3.13 ansagen_erzeugen.py --key-speichern

Danach:
    python3.13 ansagen_erzeugen.py --stimmen                        # Stimmen anzeigen
    python3.13 ansagen_erzeugen.py --stimme "Caller" --probe          # Probe anhoeren
    python3.13 ansagen_erzeugen.py --stimme "Caller" --namen Vincent Max   # alles erzeugen
    python3.13 ansagen_erzeugen.py --tutorial                          # Johns Tutorial-Saetze (MC-Stimme)
    python3.13 ansagen_erzeugen.py --probe 180                         # 180-Varianten zum Probehoeren
    python3.13 ansagen_erzeugen.py --nimm-180 2 5                      # gute Varianten fuers Spiel uebernehmen
    python3.13 ansagen_erzeugen.py --stimme "Caller" --neu 180        # nur die 180 neu erzeugen
    python3.13 ansagen_erzeugen.py --mc "MC" --probe                  # Master of Ceremonies testen
    python3.13 ansagen_erzeugen.py --mc "MC" --namen Vincent Max      # MC-Ansagen erzeugen
    python3.13 ansagen_erzeugen.py --mc "MC" --profis                 # alle Profi-Vorstellungen auf einmal
    python3.13 ansagen_erzeugen.py --profis-update --budget 10000 --rest 3000
                                     # neue Profis + MC-Ansagen in neuer Reihenfolge, mit Credit-Grenze

Fertige Dateien werden uebersprungen. Neue Spielernamen erzeugt die App spaeter automatisch.
"""
import getpass
import json
import os
import re
import subprocess
import sys
import urllib.error
import urllib.request

API = "https://api.elevenlabs.io/v1"
HIER = os.path.dirname(os.path.abspath(__file__))
SOUNDS = os.path.join(HIER, "sounds")
CALLER = os.path.join(SOUNDS, "caller")
KEYDATEI = os.path.join(HIER, ".elevenlabs_key")
STIMMDATEI = os.path.join(CALLER, "stimme.json")
MC = os.path.join(SOUNDS, "mc")
MC_STIMMDATEI = os.path.join(MC, "stimme.json")

MC_SAETZE = {
    "welcome": ["[booming arena announcer, building hype] Ladies and gentlemen... please welcome to the stage...",
                "[excited, hyping up the crowd] Making the walk to the oche... put your hands together for...",
                "[theatrical, big build-up] And now, ladies and gentlemen... are you ready? Here comes..."],
    # Wie beim echten WM-Finale im Ally Pally, bevor die Finalisten einlaufen
    "finale": ["[slow, dramatic, building huge anticipation] Thirty-two players came... only two remain. "
               "[booming arena announcer] Ladies and gentlemen... it's time to meet our finalists!"],
}

# ------------------------------------------------------------ Zahlen
EINER = ["zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten", "eleven",
         "twelve", "thirteen", "fourteen", "fifteen", "sixteen", "seventeen", "eighteen", "nineteen"]
ZEHNER = ["", "", "twenty", "thirty", "forty", "fifty", "sixty", "seventy", "eighty", "ninety"]
ANZAHL_WORT = ["", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten", "eleven",
               "twelve", "thirteen", "fourteen", "fifteen", "sixteen", "seventeen", "eighteen", "nineteen",
               "twenty", "twenty-one"]


def zahl_wort(n):
    if n < 20:
        return EINER[n]
    if n < 100:
        z, e = divmod(n, 10)
        return ZEHNER[z] + ("" if e == 0 else "-" + EINER[e])
    h, r = divmod(n, 100)
    return EINER[h] + " hundred" + ("" if r == 0 else " and " + zahl_wort(r))


# Die 180 wie im Ally Pally: ein langer, rauer Ruf, "eighty" weit gezogen und nach oben (Stabilitaet pro Variante)
TEXTE_180 = [   # als EIN Wort geschrieben, damit keine Pausen zwischen den Wortteilen entstehen
    ("[shouting with full power, drawn out and sung like a stadium chant, one single unbroken breath] Ooooonehundredandeeeeeeeeeiiiiightyyyyyyy!", 0.3),
    ("[shouting with full power, drawn out and sung like a stadium chant, one single unbroken breath] Ooooonehundredandeeeeeeeeeeeiiightyyyyyyyy!", 0.0),
    ("[shouting with full power, drawn out and sung like a stadium chant, no pauses at all] Ooooonehundredand-eeeeeeeeeiiiightyyyyyy!", 0.3),
    ("[shouting with full power, sung like a stadium chant, voice rising on the last word, one breath] Ooooonehundredandeeeeeeeeeeiiiiightyyyyyyyyy!", 0.5),
    ("[raspy, booming, sung like a stadium chant, one single unbroken breath] Ooooonehundredandeeeeeeeeeiiiightyyyyyyy!", 0.3),
]


UNMOEGLICH = {163, 166, 169, 172, 173, 175, 176, 178, 179}
# Restwerte, die man mit 3 Darts und Double-Out checken kann
CHECKBAR = [n for n in range(2, 171) if n not in (159, 162, 163, 165, 166, 168, 169)]


def gross(t):
    return t[0].upper() + t[1:]


# ------------------------------------------------------------ Was erzeugt wird
def paket():
    """Liste von (Dateiname, Text, Stabilitaet). Stabilitaet 0.0 = sehr ausdrucksstark, 0.5 = natuerlich."""
    p = []
    for n in range(1, 181):
        if n in UNMOEGLICH:
            continue
        w = gross(zahl_wort(n))
        if n == 180:
            p += [(f"scores/180/v{i}", t, stab) for i, (t, stab) in enumerate(TEXTE_180, 1)]
        elif n >= 140:
            p.append((f"scores/{n}/v1", f"[shouts excitedly] {w}!", 0.0))
        elif n >= 100:
            p.append((f"scores/{n}/v1", f"[excited] {w}!", 0.5))
        elif n >= 60:
            p.append((f"scores/{n}/v1", f"[confident] {w}!", 0.5))
        else:
            p.append((f"scores/{n}/v1", f"[matter-of-fact] {w}.", 0.5))
    for n in CHECKBAR:
        p.append((f"require/{n}", f"[calm, clear] You require {zahl_wort(n)}.", 0.5))
    saetze = {
        "no_score": ["[firmly] No score!", "[flatly] No score."],
        "game_on": ["[loud, energetic] Game on!", "[booming] Game... ON!"],
        "game_shot_leg": ["[excited] Game shot, and the leg!", "[loud] Game shot... and the leg!"],
        "game_shot_set": ["[shouts] Game shot, and the set!", "[very excited] Game shot... and the SET!"],
        "game_shot_match": ["[shouting with huge excitement] Game shot, and the MATCH!",
                            "[triumphant, booming] Game shot... and the MATCH!"],
        "to_throw_first": ["[calm, announcing] to throw first.", "[clear] to throw first."],
        "to_throw_first_game_on": ["[announcing] to throw first. [loud, energetic] Game on!"],
        "final": ["[booming, theatrical, building huge excitement] Ladies and gentlemen... this is the FINAL!"],
        "semifinal": ["[booming, theatrical] Ladies and gentlemen... this is the semi-final!"],
        "quarterfinal": ["[booming] Ladies and gentlemen... this is the quarter-final!"],
    }
    for name, texte in saetze.items():
        for i, t in enumerate(texte, 1):
            p.append((f"saetze/{name}/v{i}", t, 0.0 if "MATCH" in t or "SET" in t or "ON!" in t else 0.5))
    for fmt, fwort in (("best", "the best of"), ("first", "first to")):
        for einheit in ("legs", "sets"):
            for n in range(1, 22):
                if fmt == "best" and n % 2 == 0:
                    continue
                wort = einheit[:-1] if n == 1 else einheit
                p.append((f"intro/{fmt}_{n}_{einheit}",
                          f"[booming, theatrical] Ladies and gentlemen... this is {fwort} {ANZAHL_WORT[n]} {wort}!", 0.5))
    return p


EFFEKTE = {
    "effekte/checkout": ("Short excited crowd cheer and applause in a darts arena after a checkout", 4),
    "effekte/set": ("Big darts arena crowd roar with loud applause and whistles, celebratory", 6),
    "effekte/match": ("Huge arena celebration, crowd roaring, applause and cheering, triumphant victory moment", 8),
    "effekte/180": ("Darts arena crowd erupting in a loud excited cheer", 4),
}


# ------------------------------------------------------------ API
class ApiFehler(Exception):
    def __init__(self, code, text):
        super().__init__(f"{code}: {text}")
        self.code, self.text = code, text


def schluessel():
    k = os.environ.get("ELEVENLABS_API_KEY", "").strip()
    if not k and os.path.exists(KEYDATEI):
        k = open(KEYDATEI, encoding="utf-8").read().strip()
    return k


def anfrage(pfad, daten=None):
    k = schluessel()
    if not k:
        raise ApiFehler(0, "Kein API-Key. Bitte zuerst: python3.13 ansagen_erzeugen.py --key-speichern")
    req = urllib.request.Request(API + pfad, method="POST" if daten is not None else "GET")
    req.add_header("xi-api-key", k)
    if daten is not None:
        req.add_header("Content-Type", "application/json")
        req.data = json.dumps(daten).encode("utf-8")
    try:
        with urllib.request.urlopen(req, timeout=120) as r:
            return r.read(), r.headers.get("character-cost")
    except urllib.error.HTTPError as e:
        raise ApiFehler(e.code, e.read().decode("utf-8", "ignore")[:400])


def stimmen():
    daten, _ = anfrage("/voices")
    return json.loads(daten).get("voices", [])


def stimme_finden(name):
    alle = stimmen()
    for v in alle:
        if v.get("name", "").lower() == name.lower() or v.get("voice_id") == name:
            return v["voice_id"]
    for v in alle:
        if name.lower() in v.get("name", "").lower():
            return v["voice_id"]
    raise ApiFehler(404, f'Stimme "{name}" nicht gefunden. Liste mit --stimmen.')


def gespeicherte_stimme(datei=None):
    datei = datei or STIMMDATEI
    if os.path.exists(datei):
        return json.load(open(datei, encoding="utf-8")).get("voice_id")
    return None


def speichern(datei, audio):
    if os.path.dirname(datei):
        os.makedirs(os.path.dirname(datei), exist_ok=True)
    with open(datei, "wb") as f:
        f.write(audio)


def sprechen(voice_id, text, datei, stabilitaet=0.5):
    """Erzeugt Sprache mit Eleven v3. Klappt v3 nicht, wird das aeltere Modell ohne Regieanweisungen genutzt."""
    try:
        audio, kosten = anfrage(f"/text-to-speech/{voice_id}?output_format=mp3_44100_128", {
            "text": text, "model_id": "eleven_v3", "voice_settings": {"stability": stabilitaet}})
    except ApiFehler as e:
        if e.code in (0, 401, 429) or "quota" in e.text.lower():
            raise
        ohne_tags = re.sub(r"\[[^\]]*\]\s*", "", text)
        audio, kosten = anfrage(f"/text-to-speech/{voice_id}?output_format=mp3_44100_128", {
            "text": ohne_tags, "model_id": "eleven_multilingual_v2",
            "voice_settings": {"stability": 0.35, "similarity_boost": 0.8, "style": 0.6}})
    speichern(datei, audio)
    return kosten


NAMENSFORMAT = "f2"          # erst Spitzname, dann voller Name (aendert sich das, werden Ansagen neu erzeugt)
VORNAME_ZUERST = ("Luke Littler", "Phil Taylor")


def mc_datei(name, spitzname="", intro=None):
    schluessel = name + ("__" + spitzname if spitzname else "")
    if not isinstance(intro, dict):        # eigener Namensaufruf steht fest im Text, das Format spielt keine Rolle
        schluessel += "__" + NAMENSFORMAT
    if intro:
        import hashlib
        text = json.dumps({k: intro[k] for k in ("intro", "name") if k in intro}, sort_keys=True) \
            if isinstance(intro, dict) else intro
        schluessel += "__" + hashlib.md5(text.encode("utf-8")).hexdigest()[:6]
    return name_datei(schluessel)


def mc_name(name, spitzname=""):
    """Wie beim echten MC: erst Spitzname, dann voller Name ("Snakebite... Peter Wright!").
    Nur bei Littler und Taylor Vorname, Spitzname, Nachname ("Luke... The Nuke... Littler!")."""
    teile = name.strip().split(" ", 1)
    if spitzname and len(teile) == 2 and name.strip() in VORNAME_ZUERST:
        return f"{teile[0]}... {spitzname}... {teile[1]}!"
    if spitzname:
        return f"{spitzname}... {name}!"
    return f"{name}!"


EFFEKTE = {   # kurze Soundeffekte zwischen Teilen einer MC-Ansage (ElevenLabs Sound Effects)
    "donner": ("huge thunder clap with a crackling electric lightning strike, booming through a packed arena", 1.6),
}


# Tutorial: John fuehrt beim ersten Start durch die App (MC-Stimme, auf Deutsch)
TUTORIAL = [
    "Moin! Ich bin John, dein MC. Ich zeig dir in einer Minute, wo hier alles ist. Du kannst mich jederzeit wegklicken und später in den Einstellungen wieder holen.",
    "Dein Handy ist die Fernbedienung. Hier drücken, QR-Code scannen, fertig. Damit korrigierst du Würfe und steuerst alles vom Oche aus.",
    "Grün heißt: sofort los mit fünfhunderteins. Unter Spiel einrichten wählst du Cricket, Killer, Shanghai und Co. Weißt du nicht, wie ein Spiel geht? Drück aufs Fragezeichen.",
    "Ganz wichtig: Vor jedem Spiel die Kameras kalibrieren. Licht an, alle Darts raus aus dem Board, dann Kameras kalibrieren. Dauert zehn Sekunden. Wackelt mal was, geht das auch mitten im Spiel über die Pause.",
    "Wirf einfach. Die Kameras zählen mit. Hat sich einer verzählt, tippst du auf dem Handy auf den Dart und korrigierst ihn. Leertaste heißt Pause.",
    "Jeder Spieler kriegt seinen eigenen Walk-on-Song. Den suchst du im Profil aus, den Refrain stellst du in den Einstellungen ein. Ich sag euch dann an wie im Ally Pally.",
    "Darts-WM mit vierundsechzig Spielern, deine eigene Karriere oder ein Duell übers Internet. Alles da. So, genug geredet. Game on!",
]
TUTORIAL_REGIE = "[warm, cheeky darts master of ceremonies, speaking German, lively but clear] "


def tutorial_erzeugen():
    """Die 7 Tutorial-Saetze mit der MC-Stimme erzeugen (sounds/mc/tutorial/s1.mp3 ...)."""
    vid = gespeicherte_stimme(MC_STIMMDATEI)
    if not vid:
        sys.exit("Noch keine MC-Stimme eingerichtet (python3.13 ansagen_erzeugen.py --mc \"MC\").")
    ordner = os.path.join(MC, "tutorial")
    os.makedirs(ordner, exist_ok=True)
    kosten = 0
    for i, t in enumerate(TUTORIAL, 1):
        datei = os.path.join(ordner, f"s{i}.mp3")
        if os.path.exists(datei) and "--neu" not in sys.argv:
            continue
        k = sprechen(vid, TUTORIAL_REGIE + t, datei, 0.5)
        try:
            kosten += int(k or 0)
        except (TypeError, ValueError):
            pass
        print(f"[{i}/{len(TUTORIAL)}] {t[:50]} ...")
    print(f"Tutorial fertig ({kosten} Credits). Starten: Einstellungen > Tutorial mit John.")


def effekt_datei(name):
    return os.path.join(SOUNDS, "effekte", name + ".mp3")


def mc_teil_auftraege(name, spitzname, intro):
    """MC-Ansage in Teilen (z. B. Phil Taylor: Donner nach 'Phil', 'The Power' und 'Taylor').
    Liste von (Datei, Text); leer, wenn die Ansage nicht geteilt ist."""
    if not (isinstance(intro, dict) and intro.get("teile")):
        return []
    basis = mc_datei(name, spitzname, intro)
    return [(os.path.join(MC, "namen", f"{basis}__t{i}.mp3"), t) for i, t in enumerate(intro["teile"], 1)]


def mc_vorhanden(name, spitzname="", intro=None):
    """Datei der MC-Ansage (ohne .mp3, relativ zu sounds/mc): die aktuelle, sonst eine aeltere Fassung
    desselben Spielers (z. B. noch mit der alten Namens-Reihenfolge). None, wenn es keine gibt."""
    aktuell = mc_datei(name, spitzname, intro)
    if os.path.exists(os.path.join(MC, "namen", aktuell + ".mp3")):
        return "namen/" + aktuell
    if isinstance(intro, dict) and intro.get("eigen"):
        return None                          # Sonderfassung (z. B. Weihnachten): keine alte Ansage nehmen
    praefix = name_datei(name)
    try:
        alte = [f for f in os.listdir(os.path.join(MC, "namen"))
                if f.endswith(".mp3") and (f[:-4] == praefix or f.startswith(praefix + "__"))]
    except OSError:
        return None
    if not alte:
        return None
    alte.sort(key=lambda f: os.path.getmtime(os.path.join(MC, "namen", f)))
    return "namen/" + alte[-1][:-4]


def mc_text(name, spitzname="", intro=None):
    if isinstance(intro, dict):              # eigener Namensaufruf, z. B. "Rapid... Ricky Evans!"
        if intro.get("ohne_ladies"):
            return (f"[booming arena announcer, building huge hype, slow and dramatic] {intro.get('intro', '')} "
                    f"[shouting the name, long and stretched out] {intro.get('name', name)}")
        return (f"[booming arena announcer, building huge hype, slow and dramatic] Ladies and gentlemen... "
                f"{intro.get('intro', '')}... [shouting the name, long and stretched out] {intro.get('name', name)}")
    if intro:
        return (f"[booming arena announcer, building huge hype, slow and dramatic] Ladies and gentlemen... "
                f"{intro}... [shouting the name, long and stretched out] {mc_name(name, spitzname)}")
    if spitzname:
        return f"[building up, then shouting like a boxing ring announcer] {mc_name(name, spitzname)}"
    return MC_NAME.format(name=name)


def mc_satz_sicherstellen(key):
    """Erzeugt einen festen MC-Satz (z. B. "finale"), falls er noch fehlt. True, wenn er bereitliegt."""
    mc = gespeicherte_stimme(MC_STIMMDATEI)
    if not mc:
        return False
    ok = True
    for i, t in enumerate(MC_SAETZE.get(key, []), 1):
        datei = os.path.join(MC, "saetze", key, f"v{i}.mp3")
        if not os.path.exists(datei):
            try:
                os.makedirs(os.path.dirname(datei), exist_ok=True)
                sprechen(mc, t, datei, 0.0)
            except Exception as e:
                print("MC-Satz konnte nicht erzeugt werden:", e)
                ok = False
    return ok


def mc_titel_text(titel, mit_lg=True):
    """Vorspann mit Karriere-Erfolgen, z. B. "Ladies and gentlemen... the world number one... and the reigning
    world champion..." (ohne "Ladies and gentlemen", wenn danach eine eigene Profi-Vorstellung kommt)."""
    teile = "... and ".join(titel)
    return ("[booming arena announcer, slow and dramatic, building huge hype] "
            + ("Ladies and gentlemen... " if mit_lg else "") + teile[0].upper() + teile[1:] + "...")


def mc_titel_datei(titel, mit_lg=True):
    import hashlib
    schluessel = ("lg__" if mit_lg else "") + " + ".join(titel)
    return os.path.join(MC, "titel", hashlib.md5(schluessel.encode("utf-8")).hexdigest()[:10] + ".mp3")


def mc_titel_sicherstellen(titel, mit_lg=True):
    """Erzeugt den Erfolgs-Vorspann, falls er fehlt. Gibt die Datei zurueck (oder None)."""
    if not titel:
        return None
    datei = mc_titel_datei(titel, mit_lg)
    if os.path.exists(datei):
        return datei
    mc = gespeicherte_stimme(MC_STIMMDATEI)
    if not mc:
        return None
    try:
        os.makedirs(os.path.dirname(datei), exist_ok=True)
        sprechen(mc, mc_titel_text(titel, mit_lg), datei, 0.0)
        print("MC-Vorspann erzeugt:", " + ".join(titel))
        return datei
    except Exception as e:
        print("MC-Vorspann konnte nicht erzeugt werden:", e)
        return None


def mc_intro(name):
    """Vorstellungstext fuer einen Profi aus mc_intros.json (oder None)."""
    try:
        d = json.load(open(os.path.join(HIER, "mc_intros.json"), encoding="utf-8"))
        return d["intros"].get(name)
    except Exception:
        return None


def name_erzeugen(name, voice_id=None, spitzname="", intro=None):
    """Wird auch von der App genutzt, um neue Spielernamen automatisch zu erzeugen
    (fuer den Caller und, falls eingerichtet, fuer den Master of Ceremonies)."""
    vid = voice_id or gespeicherte_stimme()
    if vid:
        datei = os.path.join(CALLER, "namen", name_datei(name) + ".mp3")
        if not os.path.exists(datei):
            sprechen(vid, f"[clear, announcing] {name},", datei, 0.5)
    mc = gespeicherte_stimme(MC_STIMMDATEI)
    if mc:
        datei = os.path.join(MC, "namen", mc_datei(name, spitzname, intro) + ".mp3")
        # Gibt es schon eine aeltere Fassung, bleibt sie (Neu-Erzeugen kostet Credits: --profis-update)
        if not os.path.exists(datei) and not mc_vorhanden(name, spitzname, intro):
            sprechen(mc, mc_text(name, spitzname, intro), datei, 0.0)
            print(f"MC-Ansage erzeugt: {spitzname + ' … ' if spitzname else ''}{name}")
    elif spitzname:
        print("Spitzname kann nicht angesagt werden: Es ist noch keine MC-Stimme eingerichtet.\n"
              "  Einmalig ausfuehren:  python3.13 ansagen_erzeugen.py --mc \"MC\" --probe")
    return bool(vid)


MC_NAME = "[shouting the name like a boxing ring announcer, long and stretched out] {name}!"


def name_datei(name):
    return re.sub(r"[^a-z0-9äöüß_-]", "_", name.strip().lower())


def effekt(text, dauer, datei):
    audio, kosten = anfrage("/sound-generation", {"text": text, "duration_seconds": dauer, "prompt_influence": 0.5})
    speichern(datei, audio)
    return kosten


def abspielen(datei):
    import audio
    if audio.verfuegbar():
        audio.abspielen_und_warten(datei)


# ------------------------------------------------------------ Hauptprogramm
def main():
    args = sys.argv[1:]
    if not args or "-h" in args or "--hilfe" in args:
        print(__doc__)
        return
    try:
        ausfuehren(args)
    except ApiFehler as e:
        if "quota of" in e.text and "API key" in e.text:
            sys.exit("Das Credit-Limit des API-Keys ist erreicht (nicht unbedingt dein ElevenLabs-Guthaben).\n"
                     "ElevenLabs -> Developers -> API Keys -> Key 'Dart-Scorer' bearbeiten -> Credit-Limit erhoehen\n"
                     "oder entfernen. Alternativ neuen Key anlegen und mit --key-speichern hinterlegen.")
        if e.code == 401:
            sys.exit("API-Key abgelehnt. Mit --key-speichern einen gueltigen Key (beginnt mit sk_) hinterlegen.\n" + e.text)
        if e.code == 429 or "quota" in e.text.lower():
            sys.exit("Credits aufgebraucht oder zu viele Anfragen. Spaeter einfach nochmal starten.\n" + e.text)
        sys.exit(f"Fehler von ElevenLabs ({e.code}):\n{e.text}")


PRIORITAET = ["Phil Taylor", "Raymond van Barneveld", "Stephen Bunting", "Gerwyn Price", "Nathan Aspinall",
              "Gary Anderson", "Michael van Gerwen"]


def guthaben():
    """Verbleibende Credits laut ElevenLabs (None, wenn der Key das nicht lesen darf)."""
    try:
        d = json.loads(anfrage("/user/subscription")[0])
        return int(d["character_limit"]) - int(d["character_count"])
    except Exception:
        return None


def profis_update(budget, rest):
    """Neue Profis anlegen (Caller-Name + MC-Vorstellung), danach bestehende MC-Ansagen auf die neue
    Namens-Reihenfolge bringen: zuerst PRIORITAET, dann nach Staerke. Hoert auf, bevor das Budget
    verbraucht ist bzw. weniger als 'rest' Credits uebrig blieben."""
    import wm as _wm
    caller, mc = gespeicherte_stimme(), gespeicherte_stimme(MC_STIMMDATEI)
    if not caller or not mc:
        sys.exit("Caller- und MC-Stimme muessen eingerichtet sein (--stimme / --mc).")
    pros = _wm.profis(True)
    neu = [p for p in pros if not mc_vorhanden(p["name"], p.get("spitzname", ""), mc_intro(p["name"]))]
    rang = {n: i for i, n in enumerate(PRIORITAET)}
    def lohnt(p):
        # Nur neu sprechen, wenn sich der Namensaufruf wirklich aendert (oder der Text, siehe PRIORITAET)
        return p["name"] in rang or (p.get("spitzname") and p["name"] not in VORNAME_ZUERST
                                     and not isinstance(mc_intro(p["name"]), dict))
    alt = sorted((p for p in pros if p not in neu and lohnt(p)),
                 key=lambda p: (rang.get(p["name"], 99), -float(p.get("avg", 0))))
    auftraege = []
    for p in neu + alt:
        n, sp, it = p["name"], p.get("spitzname", ""), mc_intro(p["name"])
        cd = os.path.join(CALLER, "namen", name_datei(n) + ".mp3")
        if not os.path.exists(cd):
            auftraege.append((n, "Caller", caller, f"[clear, announcing] {n},", cd, 0.5))
        md = os.path.join(MC, "namen", mc_datei(n, sp, it) + ".mp3")
        if not os.path.exists(md):
            auftraege.append((n, "MC", mc, mc_text(n, sp, it), md, 0.0))
        for k, (td, tt) in enumerate(mc_teil_auftraege(n, sp, it), 1):
            if not os.path.exists(td):
                auftraege.append((n, f"MC Teil {k}", mc, tt, td, 0.0))
        eff = isinstance(it, dict) and it.get("effekt")
        if eff and eff in EFFEKTE and not os.path.exists(effekt_datei(eff)):
            auftraege.append((n, f"Effekt {eff}", None, eff, effekt_datei(eff), 0.0))
    start = guthaben()
    print(f"{len(neu)} neue Profis, {len(auftraege)} Ansagen offen. Budget {budget} Credits, "
          f"Rest bleibt mindestens {rest}." + (f" Aktuelles Guthaben: {start}." if start is not None else ""))
    ausgegeben = 0
    for i, (n, art, vid, text, datei, stab) in enumerate(auftraege, 1):
        schaetzung = int(len(text) * 1.05) + 5 if vid else 200   # Regieanweisungen zaehlen mit; Effekt pauschal
        g = guthaben()
        if g is not None and g - schaetzung < rest:
            print(f"Stopp: Nur noch {g} Credits, {rest} sollen uebrig bleiben.")
            break
        if ausgegeben + schaetzung > budget:
            print(f"Stopp: Budget von {budget} Credits erreicht ({ausgegeben} ausgegeben).")
            break
        if vid is None:                                  # Soundeffekt statt Sprache
            beschreibung, dauer = EFFEKTE[text]
            if os.path.dirname(datei):
                os.makedirs(os.path.dirname(datei), exist_ok=True)
            kosten = effekt(beschreibung, dauer, datei)
        else:
            kosten = sprechen(vid, text, datei, stab)
        ausgegeben += int(kosten) if kosten and str(kosten).isdigit() else schaetzung
        print(f"[{i}/{len(auftraege)}] {art}: {n}  ({ausgegeben} Credits bisher)")
    else:
        print("Alles erzeugt.")
    ende = guthaben()
    print(f"Fertig: {ausgegeben} Credits ausgegeben." + (f" Noch {ende} uebrig." if ende is not None else ""))


def ausfuehren(args):
    if "--profis-update" in args:
        budget = int(args[args.index("--budget") + 1]) if "--budget" in args else 10000
        rest = int(args[args.index("--rest") + 1]) if "--rest" in args else 3000
        profis_update(budget, rest)
        return
    if "--key-speichern" in args:
        k = getpass.getpass("API-Key einfuegen (bleibt unsichtbar) und Enter druecken: ").strip()
        if not k and "--optional" in args:
            print("Ohne Key weiter. Spaeter nachholen: py -3 ansagen_erzeugen.py --key-speichern")
            return
        if not k.startswith("sk_"):
            sys.exit("Das sieht nicht wie ein API-Key aus (der beginnt mit sk_).")
        with open(KEYDATEI, "w", encoding="utf-8") as f:
            f.write(k)
        os.chmod(KEYDATEI, 0o600)
        print("Key gespeichert. Er liegt nur auf diesem Rechner in", KEYDATEI)
        return
    if "--stimmen" in args:
        for v in stimmen():
            print("-", v.get("name"))
        return
    if "--tutorial" in args:
        tutorial_erzeugen()
        return
    if "--mc" in args:
        mc_name = args[args.index("--mc") + 1]
        mc_vid = stimme_finden(mc_name)
        os.makedirs(MC, exist_ok=True)
        json.dump({"name": mc_name, "voice_id": mc_vid}, open(MC_STIMMDATEI, "w", encoding="utf-8"))
        auftraege = []
        for key, texte in MC_SAETZE.items():
            for i, t in enumerate(texte, 1):
                auftraege.append((os.path.join(MC, "saetze", key, f"v{i}.mp3"), t))
        namen = []
        if "--namen" in args:
            for n in args[args.index("--namen") + 1:]:
                if n.startswith("--"):
                    break
                namen.append(n)
        for n in namen:
            auftraege.append((os.path.join(MC, "namen", name_datei(n) + ".mp3"), MC_NAME.format(name=n)))
        if "--profis" in args:
            import wm as _wm
            for pr in _wm.profis(True):
                it = mc_intro(pr["name"])
                auftraege.append((os.path.join(MC, "namen", mc_datei(pr["name"], pr.get("spitzname", ""), it) + ".mp3"),
                                  mc_text(pr["name"], pr.get("spitzname", ""), it)))
        if "--probe" in args:
            datei = os.path.join(MC, "probe.mp3")
            sprechen(mc_vid, MC_SAETZE["welcome"][0] + " " + MC_NAME.format(name=namen[0] if namen else "Vincent"), datei, 0.0)
            abspielen(datei)
            return
        offen = [a for a in auftraege if not os.path.exists(a[0])]
        for i, (datei, t) in enumerate(offen, 1):
            sprechen(mc_vid, t, datei, 0.0)
            print(f"[{i}/{len(offen)}] {os.path.relpath(datei, SOUNDS)}")
        print("MC fertig. Neue Namen erzeugt die App ab jetzt auch fuer den MC automatisch.")
        return
    nur_180 = "--nimm-180" in args or ("--probe" in args and "180" in args)
    if "--stimme" not in args:
        vid = gespeicherte_stimme() if nur_180 else None     # fuer die 180 reicht die eingerichtete Caller-Stimme
        if not vid:
            sys.exit('Bitte eine Stimme angeben, z. B. --stimme "Caller"')
    else:
        name = args[args.index("--stimme") + 1]
        vid = stimme_finden(name)
        os.makedirs(CALLER, exist_ok=True)
        json.dump({"name": name, "voice_id": vid}, open(STIMMDATEI, "w", encoding="utf-8"))

    probe_ordner = os.path.join(CALLER, "probe_180")
    if "--probe" in args and args[args.index("--probe") + 1:args.index("--probe") + 2] == ["180"]:
        # Varianten zum Probehoeren - die 180 im Spiel bleibt, bis du mit --nimm-180 auswaehlst
        os.makedirs(probe_ordner, exist_ok=True)
        # alte Probe-Varianten bleiben liegen, die neuen bekommen die naechsten Nummern
        vorhanden = [int(f[1:-4]) for f in os.listdir(probe_ordner) if re.fullmatch(r"v\d+\.mp3", f)]
        start = max(vorhanden, default=0) + 1
        for i, (t, stab) in enumerate(TEXTE_180, start):
            datei = os.path.join(probe_ordner, f"v{i}.mp3")
            sprechen(vid, t, datei, stab)
            print(f"Variante {i}")
            abspielen(datei)
        print(f"\nNeu: v{start}.mp3 bis v{start + len(TEXTE_180) - 1}.mp3 in sounds/caller/probe_180 (die alten liegen auch noch da).")
        print("Die guten uebernehmen, z. B. Variante 2 und 5:  --nimm-180 2 5   (im Spiel wird dann zufaellig eine davon gerufen)")
        return
    if "--nimm-180" in args:
        nummern = [a for a in args[args.index("--nimm-180") + 1:] if a.isdigit()]
        quellen = [os.path.join(probe_ordner, f"v{n}.mp3") for n in nummern]
        fehlt = [q for q in quellen if not os.path.exists(q)]
        if not quellen or fehlt:
            sys.exit("Bitte Nummern angeben, die es in sounds/caller/probe_180 gibt, z. B. --nimm-180 2 5")
        ziel = os.path.join(CALLER, "scores", "180")
        os.makedirs(ziel, exist_ok=True)
        for f in os.listdir(ziel):
            os.remove(os.path.join(ziel, f))
        import shutil
        for i, q in enumerate(quellen, 1):
            shutil.copy(q, os.path.join(ziel, f"v{i}.mp3"))
        print(f"Uebernommen: {', '.join(nummern)}. Ab jetzt ruft der Caller diese 180.")
        return

    if "--probe" in args:
        for i, (t, s) in enumerate([("[booming, theatrical] Ladies and gentlemen... this is the best of five legs!", 0.5),
                                     ("[shouts] One hundred and eightyyyy!", 0.0),
                                     ("[calm, clear] You require one hundred and thirty-five.", 0.5),
                                     ("[excited] Game shot, and the leg!", 0.5)]):
            datei = os.path.join(CALLER, f"probe_{i}.mp3")
            sprechen(vid, t, datei, s)
            print("Probe:", re.sub(r"\[[^\]]*\]\s*", "", t))
            abspielen(datei)
        return

    if "--neu" in args:
        was = args[args.index("--neu") + 1]
        ziel = {"180": "scores/180", "scores": "scores", "require": "require", "saetze": "saetze",
                "intro": "intro", "alles": ""}.get(was)
        if ziel is None:
            sys.exit("--neu kennt: 180, scores, require, saetze, intro, alles")
        import shutil
        pfad = os.path.join(CALLER, ziel)
        for eintrag in os.listdir(pfad) if os.path.isdir(pfad) else []:
            if eintrag == "stimme.json":
                continue
            v = os.path.join(pfad, eintrag)
            shutil.rmtree(v) if os.path.isdir(v) else os.remove(v)
        print(f"Alte Dateien in '{was}' geloescht, werden neu erzeugt.")

    auftraege = [(os.path.join(CALLER, d + ".mp3"), "sprache", t, s) for d, t, s in paket()]
    if "--namen" in args:
        for n in args[args.index("--namen") + 1:]:
            if n.startswith("--"):
                break
            auftraege.append((os.path.join(CALLER, "namen", name_datei(n) + ".mp3"), "sprache",
                              f"[clear, announcing] {n},", 0.5))
    auftraege += [(os.path.join(SOUNDS, k + ".mp3"), "effekt", t, d) for k, (t, d) in EFFEKTE.items()]
    offen = [a for a in auftraege if not os.path.exists(a[0])]
    zeichen = sum(len(a[2]) for a in offen if a[1] == "sprache")
    print(f"{len(auftraege)} Dateien insgesamt, davon {len(offen)} zu erzeugen (ca. {zeichen} Zeichen).")
    for i, (datei, art, txt, x) in enumerate(offen, 1):
        if art == "sprache":
            sprechen(vid, txt, datei, x)
        else:
            effekt(txt, x, datei)
        print(f"[{i}/{len(offen)}] {os.path.relpath(datei, SOUNDS)}")
    print("\nFertig! Sounds liegen in:", SOUNDS)


if __name__ == "__main__":
    main()
