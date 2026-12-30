#!/usr/bin/env python3
"""PROBEWOCHE #4195 (Epic #4191): morgens ein Text „heute gegen gestern“ per Telegram, nur an einen Nutzer.

Zeitplan (Crontab hem, UTC) ruft ``lauf`` auf. Aufbau wie Stufe C aus #4192: Der Code rechnet,
``claude -p`` (Abo) formuliert, danach strenge Prüfung. Endet nach sieben Texten von selbst,
spätestens an ENDE. Fällt etwas aus: keine Nachricht, Vermerk im Issue ohne Namen und Kennungen.

  lauf --abend      „morgen gegen heute“ über den ganzen morgigen Tag, eigene Zählung ab ABEND_START
  lauf [--trocken]  als hem; Kennungen nur als Argumente, nie im Repo. --trocken: nur ausgeben
  daten / senden    ruft ``lauf`` als claude-gregor mit den Modulen aus PROD auf

Nach dem Urteil des PO entfernen: Zeitplan-Zeilen, ABLAGE, dieses Skript samt Test.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import time
from collections.abc import Callable
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

sys.path.insert(0, str(Path(__file__).resolve().parent))
from experiment_4192_vortag_llm import (  # noqa: E402
    _GEGENTEIL,
    _TEXT,
    _ZAHLWORT,
    PROD,
    SCHEMA_C,
    STUNDENFELDER,
    TAETIGKEITEN,
    _r,
    _tageswerte,
    bewerte_stunde,
    frage_claude,
    rechne,
    zahlen_im_text,
)

START, ENDE, TEXTE = date(2026, 12, 31), date(2027, 1, 13), 7
ABEND_START = date(2026, 12, 30)  # nachgeholter erster Abendtext (PO, 30.12.2026)
ISSUE, REPO = "4195", "henemm/gregor_zwanzig"
ABLAGE = Path.home() / ".local/state/gregor-probewoche-4195"
GRUENDE = ("Regen", "Böen", "Kälte", "Dunkelheit")  # Reihenfolge der Gewichte
REGEN_UEBER_MM = 5  # auch innerhalb einer Regenstufe spürbar (wie TREND_NOTIZ_UEBER der App)
FAST_GLEICH = 0.03  # Anteil an der höchsten Note je Stunde


class Ausfall(Exception):
    """``args[0]`` darf ins Issue, ``args[1]`` nur ins Protokoll auf dem Server."""


# ------------------------------------------------------------------- rechnen
def taetigkeit_von(fortbewegung: str | None) -> str:
    """Auswahl am Ortsvergleich (#4197) gilt, sonst Rad (PO, 30.12.2026)."""
    return {"fuss": "wandern", "ski": "allgemein"}.get(fortbewegung or "", "rad")


def _wert(grund: str, stunden: list[dict], gut: bool) -> dict:
    if grund == "Regen":
        mm = _r(sum(z["regen_mm"] or 0 for z in stunden), 1)
        return {"grund": "trocken"} if mm < 0.1 else {
            "grund": "weniger Regen" if gut else "Regen", "wert": mm, "einheit": "mm"}
    if grund == "Böen":
        return {"grund": "schwächere Böen" if gut else "Böen",
                "wert": _r(max(z["boeen_kmh"] or 0 for z in stunden)), "einheit": "km/h"}
    if grund == "Kälte":
        return {"grund": "gefühlt milder" if gut else "gefühlt kalt", "einheit": "°C",
                "wert": _r(sum(z["gefuehlt_c"] for z in stunden) / len(stunden))}
    teils = "" if len({bool(z["tageslicht"]) for z in stunden}) == 1 else "teils "
    return {"grund": teils + ("hell" if gut else "dunkel")}


def _zeiten(rest: list[dict], gewichte: tuple) -> tuple[dict | None, dict | None]:
    """Beste und schlechteste Zeit; fast gleiche Zeiten werden verbunden oder beide genannt."""
    def teile(stunden):
        return [sum(bewerte_stunde(z, tuple(g if i == j else 0 for j in range(4))) for z in stunden)
                / len(stunden) for i, g in enumerate(gewichte)]
    noten = [sum(teile(rest[i:i + 3])) for i in range(len(rest) - 2)]
    spanne, nah, mittel = max(noten) - min(noten), FAST_GLEICH * sum(gewichte), teile(rest)
    if spanne <= nah:
        return None, None

    def seite(ziel: float, gut: bool) -> dict:
        grenze = min(nah, spanne / 2)
        dabei = {j for i, n in enumerate(noten) if abs(n - ziel) <= grenze for j in range(i, i + 3)}
        laeufe: list[list[dict]] = []
        for j in sorted(dabei):
            if j - 1 in dabei:
                laeufe[-1].append(rest[j])
            else:
                laeufe.append([rest[j]])
        laeufe = sorted(laeufe, key=lambda x: abs(sum(teile(x)) - ziel))[:2]
        zeiten = []
        for lauf_ in sorted(laeufe, key=lambda x: x[0]["uhr"]):
            t = teile(lauf_)
            # Dunkelheit zählt halb: „weil es hell ist“ nur, wenn sonst wenig dafür spricht
            haupt = (min if gut else max)(range(4), key=lambda i: (t[i] - mittel[i]) * (0.5 if i == 3 else 1))
            z = {"von_uhr": lauf_[0]["uhr"], "bis_uhr": lauf_[-1]["uhr"],
                 "hauptgrund": _wert(GRUENDE[haupt], lauf_, gut)}
            stoert = [i for i in range(4) if gewichte[i] and t[i] >= (1 if i == 3 else 0.3) * gewichte[i] and (gut or i != haupt)]
            if len(laeufe) == 1 and stoert:
                z["aber_auch_dann" if gut else "dazu"] = _wert(GRUENDE[max(stoert, key=lambda i: t[i])], lauf_, False)
            zeiten.append(z)
        return {"zeiten": zeiten}
    return seite(min(noten), True), seite(max(noten), False)


def _windverlauf(rest: list[dict]) -> dict:
    b = [z["boeen_kmh"] or 0 for z in rest]
    grenze = 0.6 * max(b)
    if max(b) < 25:
        return {"wind": "bleibt den Tag über schwach"}
    if min(b) > grenze:
        return {"wind": "bleibt den Tag über ähnlich stark"}
    zu = next(i for i, x in enumerate(b) if x > grenze)
    nach = len(b) - next(i for i, x in enumerate(reversed(b)) if x > grenze)
    out = {}
    if zu:
        out["nimmt zu"] = {"ab_uhr": rest[zu]["uhr"]}
    if nach < len(b):
        out["lässt nach"] = {"ab_uhr": rest[nach]["uhr"], "boeen_dann_bis": _r(max(b[nach:])), "einheit": "km/h"}
    return out or {"wind": "schwankt über den Tag"}


def rechne_probe(d: dict, taetigkeit: str) -> dict:
    bereiche = rechne(d, taetigkeit)["bereiche"]
    g, h = d["tag"]["gestern"], d["tag"]["heute"]
    mehr = h["regen_mm"] - g["regen_mm"]
    if bereiche["Regen"]["urteil"] == "wie gestern" and round(abs(mehr), 1) > REGEN_UEBER_MM:
        bereiche["Regen"]["urteil"] = "spürbar nasser" if mehr > 0 else "spürbar trockener"
        del bereiche["Regen"]["gestern_war"]  # sonst schreibt das Modell „bleibt nass“
    seiten = [{"seite": wort, "gestern": _r(g[feld]), "heute": _r(h[feld]), "einheit": "°C"}
              for wort, feld in (("höchstens", "gefuehlt_max"), ("mindestens", "gefuehlt_min"))]
    staerker = max(seiten, key=lambda s: abs(s["heute"] - s["gestern"]))
    diff = staerker["heute"] - staerker["gestern"]
    bereiche["Temperatur"] = {"gefuehlt": staerker, "urteil": "wie gestern" if abs(diff) < 3 else
                              "spürbar milder" if diff > 0 else "spürbar kälter"}
    for b in bereiche.values():
        for v in b.values():
            if isinstance(v, dict):
                v.pop("differenz", None)
    rest = [z for z in d["stunden"]["heute"] if int(d["jetzt"][:2]) < z["uhr"] <= 22]
    nass, abschnitte = [z["uhr"] for z in rest if (z["regen_mm"] or 0) >= 0.2], []
    for u in nass:
        if abschnitte and u - abschnitte[-1]["bis_uhr"] <= 2:
            abschnitte[-1]["bis_uhr"] = u
        else:
            abschnitte.append({"von_uhr": u, "bis_uhr": u})
    gut, schlecht = _zeiten(rest, TAETIGKEITEN[taetigkeit]["gewichte"])
    return {"unternehmungsart": taetigkeit, "hintergrund": TAETIGKEITEN[taetigkeit]["hintergrund"],
            "bereiche": bereiche, "windverlauf_ab_jetzt": _windverlauf(rest),
            "regen_ab_jetzt": "durchgehend" if len(nass) == len(rest) else abschnitte or "keiner",
            "am_schlechtesten": schlecht, "am_besten": gut}


# --------------------------------------------------------------- formulieren
SYSTEM = """Du formulierst einen Wetterbericht aus fertig gerechneten Ergebnissen, auf Deutsch, wie ein ortskundiger Mensch, in kurzen, einfachen Sätzen. Alle Urteile stehen fest. Gewichte nach „unternehmungsart“ und „hintergrund“, ohne sie zu nennen.
- bereiche: genau die Bereiche, deren „urteil“ nicht „wie gestern“ lautet, das Wichtigste zuerst. Je ein Satz, höchstens 14 Wörter und zwei Zahlen, ohne den Bereichsnamen zu wiederholen.
- heute: was den heutigen Tag ausmacht, ein oder zwei Sätze, zusammen höchstens 25 Wörter. Nutze „regen_ab_jetzt“ und „windverlauf_ab_jetzt“. Wiederhole keine Zahl aus „bereiche“.
- schlechteste_zeit und beste_zeit: je genau ein Satz, höchstens 25 Wörter. Beginne mit „von … bis … Uhr“; davor steht schon „Am schlechtesten:“ bzw. „Am besten:“. Stehen dort zwei „zeiten“, nenne beide gleichrangig. Nenne je Zeit nur den „hauptgrund“, dazu höchstens „dazu“ bzw. „aber_auch_dann“ als Einschränkung. Behaupte keine Höchst- oder Tiefstwerte.
Temperaturen sind immer gefühlte: Jeder Satz über Temperatur, kälter oder milder enthält „gefühlt“ oder „fühlt“.
Zahlen nur aus den Daten, als Ziffern mit Einheit; nichts selbst rechnen, keine Zahlwörter, keine Verhältnisse. Keine Ratschläge, keine Gedankenstriche, kein Ortsname."""
GLEICH = "Über den Tag bleibt es ähnlich, keine Zeit ist deutlich besser oder schlechter."


def _schema(e: dict) -> dict:
    felder = {"bereiche": SCHEMA_C["properties"]["bereiche"], "heute": _TEXT}
    if e["am_besten"]:
        felder |= {"schlechteste_zeit": _TEXT, "beste_zeit": _TEXT}
    return {"type": "object", "additionalProperties": False, "required": list(felder), "properties": felder}


# Abends wird wie morgens gerechnet, formuliert und geprüft; erst der fertige Text rückt einen Tag weiter.
_ZEITWORT = re.compile(r"\b([Hh]eute (?:früh|Morgen)\b|[Hh]eute\b|[Hh]eutig|[Gg]estern\b|[Gg]estrig)")
_ABEND = {"heute früh": "morgen früh", "heute morgen": "morgen früh", "heute": "morgen",
          "heutig": "morgig", "gestern": "heute", "gestrig": "heutig"}
_FALSCH_ABENDS = re.compile(r"\b(jetzt|gerade|derzeit|momentan|aktuell|morgen|morgig\w*)\b")


def abendsprache(text: str) -> str:
    def neu(m):
        wort = _ABEND[m[0].lower()]
        return wort[0].upper() + wort[1:] if m[0][0].isupper() else wort
    return _ZEITWORT.sub(neu, text)


def setze_probe(a: dict, e: dict, abend: bool = False) -> str:
    b = e["bereiche"]
    wolken = b["Sonne/Wolken"]["heute_bewoelkt_prozent"]
    gleich = {"Temperatur": "gefühlte Temperatur", "Regen": b["Regen"]["heute_ist"],
              "Sonne/Wolken": "bedeckt" if wolken >= 80 else "wechselnd bewölkt" if wolken >= 40 else "meist klar"}
    if b["Wind"]["boeen_bis"]["heute"] >= 40:
        gleich["Wind"] = "windig"
    gleich = [wort for n, wort in gleich.items() if b[n]["urteil"] == "wie gestern"]
    zeilen = [f"{x['name']}: {x['text']}" for x in a["bereiche"]] or ["Keine spürbare Änderung zu gestern."]
    if gleich and a["bereiche"]:
        zeilen.append("Wie gestern: " + ", ".join(gleich) + ".")
    zeilen += ["", "Heute: " + a["heute"], ""]
    zeilen += ["Am schlechtesten: " + a["schlechteste_zeit"], "Am besten: " + a["beste_zeit"]] if e["am_besten"] else [GLEICH]
    text = re.sub(r"(\d)\.(\d)", r"\1,\2", "\n".join(zeilen))
    return abendsprache(text) if abend else text


def _vorrat(x) -> set[tuple[float, str]]:
    """Alle Zahlen eines Ergebnisteils mit ihrer Einheit."""
    if isinstance(x, list):
        return set().union(*map(_vorrat, x))
    if not isinstance(x, dict):
        return set()
    out = set().union(*map(_vorrat, x.values()))
    for k, v in x.items():
        if isinstance(v, (int, float)) and not isinstance(v, bool):
            einheit = "Uhr" if k.endswith("_uhr") else "%" if k.endswith("prozent") else x.get("einheit")
            out.add((float(v), einheit))
    return out


def pruefe_probe(a: dict, e: dict, abend: bool = False) -> list[str]:
    fehler = []
    if abend:
        texte = [b["text"] for b in a["bereiche"]] + [v for v in a.values() if isinstance(v, str)]
        fehler += [f"Zeitbezug „{m}“ nicht verwenden" for t in texte for m in _FALSCH_ABENDS.findall(t)]

    def pruefe(name, text, vorrat, saetze=1, woerter=25, zahlen=2):
        gefunden = zahlen_im_text(text)
        fehler.extend(f"{name}: {w:g} {u} steht nicht in den Daten" for w, u in gefunden if (w, u) not in vorrat)
        fehler.extend(f"{name}: Zahlwort oder Verhältnis „{m}“" for m in _ZAHLWORT.findall(text))
        if len(re.findall(r"[.!?](?=\s|$)", text.strip().rstrip(".!?"))) >= saetze or len(text.split()) > woerter:
            fehler.append(f"{name}: höchstens {saetze} Satz/Sätze und {woerter} Wörter")
        if len([u for _, u in gefunden if u != "Uhr"]) > zahlen:
            fehler.append(f"{name}: höchstens {zahlen} Zahlen")
        for satz in re.split(r"(?<=[.!?])\s", text):
            if re.search(r"°|\bGrad\b|kälter|kühler|milder|wärmer", satz) and not re.search(r"fühl", satz, re.I):
                fehler.append(f"{name}: Temperatur nicht als gefühlt benannt")
    geaendert = {n for n, b in e["bereiche"].items() if b["urteil"] != "wie gestern"}
    if sorted(b["name"] for b in a["bereiche"]) != sorted(geaendert):
        fehler.append(f"Bereiche müssen genau {sorted(geaendert)} sein")
    for b in a["bereiche"]:
        soll = e["bereiche"].get(b["name"], {})
        pruefe(b["name"], b["text"], _vorrat(soll), woerter=14)
        wort = _GEGENTEIL.get(soll.get("urteil", ""))
        if wort and re.search(wort, b["text"], re.I):
            fehler.append(f"{b['name']}: Richtung widerspricht den Daten")
    pruefe("heute", a["heute"], _vorrat(e), saetze=2, zahlen=3)
    for feld, name in (("schlechteste_zeit", "am_schlechtesten"), ("beste_zeit", "am_besten")):
        if e[name]:
            soll = _vorrat(e[name])
            pruefe(feld, a[feld], soll)
            if {x for x in zahlen_im_text(a[feld]) if x[1] == "Uhr"} != {x for x in soll if x[1] == "Uhr"}:
                fehler.append(feld + " muss nennen: " + " und ".join(
                    f"von {z['von_uhr']} bis {z['bis_uhr']} Uhr" for z in e[name]["zeiten"]))
    return fehler


def formuliere(d: dict, taetigkeit: str, abend: bool = False) -> dict:
    e, protokoll, pause = rechne_probe(d, taetigkeit), [], 0
    basis = eingabe = json.dumps(e, ensure_ascii=False, indent=1)
    for _ in range(4):
        time.sleep(pause)
        try:
            a, _dauer = frage_claude(SYSTEM, eingabe, _schema(e))
        except (RuntimeError, subprocess.TimeoutExpired, KeyError, ValueError) as exc:
            protokoll.append(f"Modell: {exc}")
            pause = 60
            continue
        text, pause = setze_probe(a, e), 0
        if not (fehler := pruefe_probe(a, e, abend)):
            return {"text": abendsprache(text) if abend else text, "ergebnis": e, "abgelehnt": protokoll}
        protokoll.append({"text": text, "fehler": fehler})
        eingabe = f"{basis}\n\nDein letzter Text:\n{text}\nAbgelehnt: {'; '.join(fehler)}. Schreibe ihn neu."
    grund = "Modell nicht erreichbar" if isinstance(protokoll[-1], str) else (
        "Prüfung viermal nicht bestanden (zuletzt: " + "; ".join(protokoll[-1]["fehler"]) + ")")
    raise Ausfall(grund, protokoll)


# ----------------------------------------------------------------- Tageslauf
def tageslauf(tag: date, ordner: Path, text: Callable, sende: Callable, vermerke: Callable,
              abend: bool = False) -> None:
    """Höchstens ein Versuch und ein Text je Tag, insgesamt TEXTE."""
    start, titel = (ABEND_START, "Probewoche (Abend)") if abend else (START, "Probewoche")
    if not start <= tag <= ENDE:
        return
    ordner.mkdir(parents=True, exist_ok=True)
    tage = {p.stem: json.loads(p.read_text() or "{}") for p in sorted(ordner.glob("????-??-??.json"))}
    texte = [t["text"] for t in tage.values() if t.get("nachricht")]
    if len(texte) >= TEXTE:
        return
    datei = ordner / f"{tag}.json"
    try:
        datei.touch(exist_ok=False)
    except FileExistsError:
        return
    gestern = tag - timedelta(days=1)
    if gestern >= start and str(gestern) not in tage:
        vermerke(f"{titel}: Am {gestern} ist der Lauf ausgefallen, keine Nachricht.")
    try:
        eintrag = text(tag)
        datei.write_text(json.dumps(eintrag, ensure_ascii=False, indent=1))
        eintrag["nachricht"] = sende(eintrag["text"], len(texte) + 1)
    except Exception as exc:  # jeder Ausfall wird vermerkt, Einzelheiten nur auf dem Server
        grund = exc.args[0] if isinstance(exc, Ausfall) else f"unerwarteter Fehler ({type(exc).__name__})"
        datei.write_text(json.dumps({"ausfall": grund, "einzelheiten": repr(exc)}, ensure_ascii=False, indent=1))
        vermerke(f"{titel} {tag}: keine Nachricht. Grund: {grund}.")
        return
    datei.write_text(json.dumps(eintrag, ensure_ascii=False, indent=1))
    if len(texte) + 1 == TEXTE:
        alle = "\n\n".join(f"**{n}.**\n```text\n{t}\n```" for n, t in enumerate([*texte, eintrag["text"]], 1))
        vermerke(f"{titel} beendet, alle sieben Texte sind zugestellt. Offen: Urteil des PO, Empfehlung zum "
                 f"Einbau, Zeitplan-Zeilen und Skript entfernen.\n\n{alle}")


def _als_dienst(*argumente: str, eingabe: str = "") -> str:
    lauf_ = subprocess.run(
        ["sudo", "-n", "-u", "claude-gregor", "env", "GZ_DATA_DIR=/var/lib/gregor", "GZ_CACHE_DIR=/var/lib/gregor/cache",
         f"{PROD}/.venv/bin/python", str(Path(__file__).resolve()), *argumente],
        input=eingabe, capture_output=True, text=True, timeout=300, check=False)
    if lauf_.returncode != 0:
        raise Ausfall("Zustellung nicht bestätigt" if argumente[0] == "senden" else "Wetterdaten nicht verfügbar",
                      lauf_.stderr[-2000:])
    return lauf_.stdout


def lauf(args) -> None:
    os.environ["PATH"] = f"{Path.home()}/.local/bin:{os.environ['PATH']}"
    os.environ.pop("ANTHROPIC_API_KEY", None)  # nur Abo
    ziel = ["--user", args.user, "--ort", args.ort] + ["--abend"] * args.abend

    def text(tag: date) -> dict:
        d = json.loads(_als_dienst("daten", *ziel, "--abo", args.abo))
        if d["zieltag"] != str(tag):
            raise Ausfall("Wetterdaten gehören zum falschen Tag", d["zieltag"])
        t = taetigkeit_von(d["fortbewegung"])
        return {"quelle": d["quelle"], "taetigkeit": t, **formuliere(d, t, args.abend)}

    heute = datetime.now(ZoneInfo("Europe/Berlin")).date()
    if args.trocken:
        print(json.dumps(e := text(heute), ensure_ascii=False, indent=1), "\n\n" + e["text"])
        return
    tageslauf(heute, ABLAGE / "abend" if args.abend else ABLAGE, text, lambda t, n: _als_dienst("senden", *ziel, "--nummer", str(n), eingabe=t).strip(),
              lambda t: subprocess.run(["gh", "issue", "comment", ISSUE, "--repo", REPO, "--body-file", "-"],
                                       input=t, text=True, check=True), args.abend)


# ------------------------------------------------------- als Dienst (PROD)
def daten(args) -> None:
    from app.config import Location
    from app.loader import compare_preset_to_dict, get_data_root, load_compare_presets
    from providers.base import get_provider
    from services import compare_briefing_aufbau as aufbau
    from services.compare_weather_snapshot import CompareWeatherSnapshotService
    from services.weather_metrics import summarize_points
    from utils.timezone import first_resolvable_tz

    preset = next(compare_preset_to_dict(p) for p in load_compare_presets(
        user_id=args.user, data_root=get_data_root()) if p.id == args.abo)
    ort = _ort(args)
    zone, jetzt = first_resolvable_tz([ort], context_label="Probewoche"), datetime.now(timezone.utc)
    heute = jetzt.astimezone(zone).date()
    # Abends: „heute“ der Rechnung ist der morgige Tag (ganz), „gestern“ der heutige.
    ziel = heute + timedelta(days=int(args.abend))
    ablage, quelle, out = CompareWeatherSnapshotService(user_id=args.user), {}, {"tag": {}, "stunden": {}}

    def ortszeit(p):
        return p.ts.replace(tzinfo=p.ts.tzinfo or timezone.utc).astimezone(zone)

    def ersatz(tag):
        if tag == ziel:
            lr = aufbau.compare_wetter_laden(preset, [ort], tag, args.user,
                                             report_type="evening" if args.abend else "morning")["result"].locations[0]
            return lr.hourly_data
        start = datetime.combine(tag, datetime.min.time(), tzinfo=zone).astimezone(timezone.utc)
        return get_provider("openmeteo").fetch_forecast(
            Location(latitude=ort.lat, longitude=ort.lon), start=start, end=start + timedelta(days=1),
            enrich_ensemble=False, enrich_snow=False).data

    for name, tag in (("heute", ziel), ("gestern", ziel - timedelta(days=1))):
        pfad = ablage._vortag_path(args.abo, args.ort, tag)
        # Der Stand muss vom Morgenbericht des Tages selbst sein, nicht vom Abend davor.
        frisch = pfad.is_file() and datetime.fromtimestamp(pfad.stat().st_mtime, zone).date() == tag
        punkte = ablage.load_vortag_stunden(args.abo, args.ort, tag) if frisch else None
        quelle[name] = "Morgenbericht" if punkte else "Ersatz: eben abgerufen"
        punkte = [p for p in punkte or ersatz(tag) if ortszeit(p).date() == tag and 6 <= ortszeit(p).hour <= 23]
        out["tag"][name] = _tageswerte(summarize_points(punkte))
        out["stunden"][name] = [{"uhr": ortszeit(p).hour} | {k: getattr(p, a, None) for k, a in STUNDENFELDER.items()}
                                for p in punkte]
    print(json.dumps(out | {"zieltag": str(heute), # „ab jetzt“ rechnet abends den ganzen Tag ab 6 Uhr
                            "jetzt": "05:00" if args.abend else jetzt.astimezone(zone).strftime("%H:%M"),
                            "fortbewegung": preset.get("fortbewegung"), "quelle": quelle}))


def _ort(args):
    from app.loader import load_all_locations
    return next(o for o in load_all_locations(args.user) if o.id == args.ort)


def senden(args) -> None:
    from app.config import Settings
    from output.channels.recipient import TelegramRecipient
    from output.channels.telegram import TelegramOutput

    settings = Settings().with_user_profile(args.user)
    vergleich = abendsprache("heute gegen gestern") if args.abend else "heute gegen gestern"
    kopf = f"{_ort(args).name}: {vergleich} (Probe {args.nummer} von {TEXTE}{', abends' if args.abend else ''})"
    nummer = TelegramOutput(settings, recipient=TelegramRecipient.for_user(args.user, settings)).send(
        "Probewoche", f"{kopf}\n\n{sys.stdin.read().strip()}", suppress_subject_line=True)
    print(nummer) if nummer else sys.exit("nicht zugestellt")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    sub = ap.add_subparsers(required=True, dest="befehl")
    for name_, f, felder_ in (("lauf", lauf, ("--user", "--ort", "--abo")),
                              ("daten", daten, ("--user", "--ort", "--abo")),
                              ("senden", senden, ("--user", "--ort", "--nummer"))):
        p = sub.add_parser(name_)
        for feld_ in felder_:
            p.add_argument(feld_, required=True)
        p.add_argument("--abend", action="store_true")
        p.set_defaults(f=f)
        if f is lauf:
            p.add_argument("--trocken", action="store_true")
    args_ = ap.parse_args()
    if args_.befehl != "lauf":  # Module und .env aus PROD
        os.chdir(PROD)
        sys.path.insert(0, str(PROD / "src"))
    args_.f(args_)
