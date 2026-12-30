#!/usr/bin/env python3
"""EXPERIMENT #4192 (Epic #4191): Vortagsvergleich eines Ortes per ``claude -p``.

Einmaliger Handlauf, KEIN Teil des Dienstes (nichts importiert dieses Skript).
Drei Schritte, weil die Nutzerdaten dem Dienstnutzer gehoeren, das Claude-Abo
aber dem aufrufenden Nutzer:

  daten   (als claude-gregor)  Vortag-Stand + frische Vorhersage -> JSON, ohne Namen
  text    (als Aufrufer)       JSON -> ``claude -p`` -> Text, jede Zahl geprueft
  senden  (als claude-gregor)  Text -> Telegram-Chat aus dem Profil DIESES Nutzers

``daten`` und ``senden`` benutzen die ausgelieferten Module der Produktion
(PROD), nicht den Code des Arbeitsordners. ``senden`` verlangt ``--wirklich``.
Kennungen kommen nur als Argumente herein (keine Namen im Repo).
"""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import tempfile
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

PROD = Path("/home/hem/gregor_zwanzig")
MODELL = "claude-sonnet-5-6"
VERSUCHE = 3

# Feld -> (Attribut im Tagesaggregat, Einheit, Nachkommastellen)
FELDER = {
    "hoechsttemperatur": ("temp_max_c", "°C", 0),
    "gefuehlt_tiefstwert": ("wind_chill_min_c", "°C", 0),
    "gefuehlt_hoechstwert": ("wind_chill_max_c", "°C", 0),
    "wind_max": ("wind_max_kmh", "km/h", 0),
    "boeen_max": ("gust_max_kmh", "km/h", 0),
    "regenmenge": ("precip_sum_mm", "mm", 1),
    "regenwahrscheinlichkeit_max": ("pop_max_pct", "%", 0),
    "sonnenstunden": ("sunny_hours", "Stunden", 0),
    "bewoelkung_mittel": ("cloud_avg_pct", "%", 0),
    "sicht_min": ("visibility_min_m", "m", 0),
    "uv_max": ("uv_index_max", "UV", 0),
}
# Wohlfuehlbereich des Nutzers (display_config.ideal_ranges) -> Feld oben
BEREICHE = {
    "temp_max_c": "hoechsttemperatur", "wind_chill_min_c": "gefuehlt_tiefstwert",
    "wind_chill_max_c": "gefuehlt_hoechstwert", "wind_max_kmh": "wind_max",
    "gust_max_kmh": "boeen_max", "precip_sum_mm": "regenmenge",
    "pop_max_pct": "regenwahrscheinlichkeit_max", "sunny_hours_h": "sonnenstunden",
    "cloud_avg_pct": "bewoelkung_mittel", "visibility_min_m": "sicht_min",
}

SYSTEM = """Du schreibst für einen Wetterdienst den Vergleich zum Vortag: zwei, höchstens drei kurze Sätze auf Deutsch, wie ein ortskundiger Mensch es sagen würde.

Du bekommst als JSON die Vorhersage für gestern und für heute am selben Ort, die Unternehmungsart, den persönlichen Wohlfühlbereich und den Verlauf von heute.

Regeln:
1. Sag nur, was sich gegenüber gestern so geändert hat, dass man es bei dieser Unternehmung merkt. Das Wichtigste zuerst, höchstens drei Dinge.
2. Was gleich geblieben ist, erwähnst du nicht. Hat sich nichts Spürbares geändert, lautet der ganze Text: „Keine wesentliche Änderung gegenüber gestern.“
3. Messe „spürbar“ am Wohlfühlbereich: Wichtig ist vor allem, was seine Grenze überschreitet, wieder unterschreitet oder jenseits der Grenze deutlich stärker wird. Nenne die Grenzen selbst nicht.
4. Schreibe Zahlen immer als Ziffern mit Einheit und genau so, wie sie in den Daten stehen. Rechne nichts aus: keine Differenzen, keine Verhältnisse („doppelt so viel“), keine Zahlwörter. Sparsam: höchstens vier Zahlen im ganzen Text.
5. Uhrzeiten nur für heute und nur aus „verlauf_heute“, Form „10 Uhr“. Für gestern gibt es keinen Verlauf; behaupte dazu nichts.
6. Nur Daten, keine Ratschläge, keine Empfehlung, keine Ausrüstung. Keine Anrede, keine Gedankenstriche, keine Überschrift, kein Ortsname.
7. In „zahlen“ führst du jede Zahl aus deinem Text einmal auf: Wert, Feldname und Tag (bei Uhrzeiten Feldname aus „verlauf_heute“, Tag heute)."""

SCHEMA = {
    "type": "object", "additionalProperties": False, "required": ["text", "zahlen"],
    "properties": {
        "text": {"type": "string"},
        "zahlen": {"type": "array", "items": {
            "type": "object", "additionalProperties": False,
            "required": ["wert", "feld", "tag"],
            "properties": {"wert": {"type": "number"}, "feld": {"type": "string"},
                           "tag": {"enum": ["gestern", "heute"]}}}},
    },
}


# --------------------------------------------------------------------- daten
def _prod_module() -> None:
    os.chdir(PROD)  # Settings liest .env relativ
    sys.path.insert(0, str(PROD / "src"))


def _werte(summary) -> dict:
    out: dict = {}
    for name, (attr, einheit, stellen) in FELDER.items():
        roh = getattr(summary, attr, None)
        if roh is None:
            continue
        # Regen unter 10 mm mit einer Stelle, sonst ganze Zahlen (Lesbarkeit)
        wert = round(float(roh), stellen if abs(float(roh)) < 10 else 0)
        out[name] = {"wert": int(wert) if wert == int(wert) else wert, "einheit": einheit}
    stufe = getattr(summary, "thunder_level_max", None)
    if stufe is not None:
        stufe = getattr(stufe, "value", stufe)
        out["gewitter"] = {"NONE": "keins"}.get(str(stufe), str(stufe).lower())
    return out


def _verlauf(punkte: list, zone) -> dict:
    """Regenphasen (>= 0,3 mm/h, Luecken bis 1 h geschlossen) und Boeenspitze heute."""
    stunden = [(p.ts.replace(tzinfo=p.ts.tzinfo or timezone.utc).astimezone(zone).hour, p)
               for p in punkte]
    phasen: list[dict] = []
    for h, p in stunden:
        mm = p.precip_1h_mm or 0.0
        if mm < 0.3:
            continue
        if phasen and h - phasen[-1]["bis_uhr"] <= 2:
            phasen[-1]["bis_uhr"] = h
        else:
            phasen.append({"von_uhr": h, "bis_uhr": h})
    if stunden and phasen == [{"von_uhr": stunden[0][0], "bis_uhr": stunden[-1][0]}]:
        phasen = []  # Fenstergrenzen sind kein Regenbeginn/-ende
        out: dict = {"regen": "den ganzen Tag über"}
    else:
        out = {"regenphasen": phasen}
    nass = max(stunden, key=lambda s: s[1].precip_1h_mm or 0.0, default=None)
    if nass and (nass[1].precip_1h_mm or 0.0) >= 0.3:
        out["staerkster_regen_uhr"] = nass[0]
    boe = max(stunden, key=lambda s: s[1].gust_kmh or 0.0, default=None)
    if boe and boe[0] != stunden[0][0]:  # erste Stunde = Fensterrand, keine echte Spitze
        out["staerkste_boeen_uhr"] = boe[0]
    return out


def daten(args) -> None:
    _prod_module()
    from app.loader import (
        compare_preset_to_dict, get_data_root, load_all_locations, load_compare_presets,
    )
    from output.renderers.narrow import _tg_vortag_line
    from services import compare_briefing_aufbau as aufbau
    from services.compare_weather_snapshot import CompareWeatherSnapshotService
    from services.day_comparison import DayComparisonService, summarize_orte_vortag
    from services.weather_metrics import summarize_points
    from utils.timezone import first_resolvable_tz

    preset = next(compare_preset_to_dict(p) for p in load_compare_presets(
        user_id=args.user, data_root=get_data_root()) if p.id == args.abo)
    ort = next(o for o in load_all_locations(args.user) if o.id == args.ort)
    store = CompareWeatherSnapshotService(user_id=args.user)
    zone = first_resolvable_tz([ort], context_label="Experiment 4192")
    verlauf = regen = None
    if args.tag:  # Rueckblick nur aus gespeicherten Staenden, ohne Abruf
        tag = date.fromisoformat(args.tag)
        heute = store.load_vortag(args.abo, args.ort, tag)
        stand = "gespeichert"
        opts = None
    else:
        tag = aufbau.compare_zieltag_bestimmen(
            [ort], datetime.now(timezone.utc), context_label="Experiment 4192")
        kontext = aufbau.compare_wetter_laden(preset, [ort], tag, args.user, report_type="morning")
        lr = kontext["result"].locations[0]
        if lr.error or not lr.hourly_data:
            sys.exit(f"keine aktuelle Vorhersage: {lr.error}")
        heute, verlauf, opts = summarize_points(lr.hourly_data), _verlauf(lr.hourly_data, zone), kontext["opts"]
        regen = [p.precip_1h_mm for p in lr.hourly_data]
        stand = datetime.now(zone).strftime("%d.%m.%Y %H:%M %Z")
    gestern = store.load_vortag(args.abo, args.ort, tag - timedelta(days=1))
    if gestern is None or heute is None:
        sys.exit("Vortag-Stand fehlt")
    vergleich = DayComparisonService().compare_ort(heute, gestern)
    g, h = _werte(gestern), _werte(heute)
    gemeinsam = [k for k in g if k in h]
    ideal = (preset.get("display_config") or {}).get("ideal_ranges") or {}
    eingabe = {
        "unternehmungsart": preset.get("profil") or "allgemein",
        "wohlfuehlbereich": {BEREICHE[k]: v for k, v in ideal.items()
                             if BEREICHE.get(k) in gemeinsam},
        "gestern": {k: g[k] for k in gemeinsam},
        "heute": {k: h[k] for k in gemeinsam},
    }
    if verlauf is not None:
        eingabe["verlauf_heute"] = verlauf
    print(json.dumps({
        "zieltag": tag.isoformat(), "stand_heute": stand, "eingabe": eingabe,
        "beleg_regen_je_stunde": regen,
        "regel_telegram": _tg_vortag_line(vergleich, "morning"),
        "regel_mail": summarize_orte_vortag(vergleich, list(opts.email_metric_ids)) if opts else None,
    }, ensure_ascii=False, indent=1))


# ---------------------------------------------------------------------- text
_ZAHL = re.compile(r"\d+(?:[.,]\d+)?")
_ZAHLWORT = re.compile(
    r"\b(zwei|drei|vier|fünf|sechs|sieben|acht|neun|zehn|elf|zwölf|zwanzig|dreißig|vierzig|"
    r"fünfzig|hundert|halb|hälfte|doppelt\w*|dreifach\w*|\w+mal so)\b", re.IGNORECASE)


def _uhren(eingabe: dict) -> set[float]:
    v = eingabe.get("verlauf_heute") or {}
    uhren = {float(x) for p in v.get("regenphasen", []) for x in p.values()}
    return uhren | {float(v[k]) for k in ("staerkster_regen_uhr", "staerkste_boeen_uhr") if k in v}


def pruefe(antwort: dict, eingabe: dict) -> list[str]:
    """Leere Liste = jede Zahl im Text ist belegt (Wert, Einheit, Tag)."""
    text, fehler = antwort["text"], []
    if m := _ZAHLWORT.search(text):
        fehler.append(f"Zahlwort oder Verhältnis „{m.group(0)}“ ist nicht erlaubt")
    belegt = []
    for z in antwort["zahlen"]:
        wert = float(z["wert"])
        eintrag = eingabe[z["tag"]].get(z["feld"])
        if isinstance(eintrag, dict):
            if float(eintrag["wert"]) != wert:
                fehler.append(f"{z['feld']} {z['tag']} ist {eintrag['wert']}, nicht {wert:g}")
            belegt.append((wert, eintrag["einheit"]))
        elif z["tag"] == "heute" and wert in _uhren(eingabe):
            belegt.append((wert, "Uhr"))
        else:
            fehler.append(f"{wert:g} ({z['feld']}, {z['tag']}) steht nicht in den Daten")
    muster = {"°C": r"\s*(°|Grad)", "km/h": r"\s*(km/h|Kilometer)", "mm": r"\s*(mm|Millimeter)",
              "%": r"\s*(%|Prozent)", "Stunden": r"\s*(Stunde|h\b)", "Uhr": r"\s*Uhr",
              "m": r"\s*(m\b|Meter)", "UV": r""}
    spanne = r"(?:\s*(?:°C?|km/h|mm|%)?\s*(?:auf|bis|und|statt|–|-)\s*\d+(?:[.,]\d+)?)?"
    for m in _ZAHL.finditer(text):
        wert = float(m.group(0).replace(",", "."))
        rest = text[m.end():]
        if not any(w == wert and re.match(spanne + muster[e], rest) for w, e in belegt):
            fehler.append(f"Zahl {m.group(0)} im Text ist nicht mit passender Einheit belegt")
    if len(re.findall(r"[.!?](?:\s|$)", text)) > 3:
        fehler.append("mehr als drei Sätze")
    return fehler


def frage_claude(eingabe: dict, hinweis: str = "") -> dict:
    auftrag = json.dumps(eingabe, ensure_ascii=False, indent=1) + hinweis
    with tempfile.TemporaryDirectory() as leer:  # keine CLAUDE.md, keine Projektdateien
        lauf = subprocess.run(
            ["claude", "-p", "--model", MODELL, "--safe-mode", "--tools", "",
             "--no-session-persistence", "--system-prompt", SYSTEM,
             "--json-schema", json.dumps(SCHEMA), "--output-format", "json"],
            input=auftrag, capture_output=True, text=True, timeout=180, cwd=leer, check=False)
    if lauf.returncode != 0:
        sys.exit(f"claude -p: {lauf.stdout[-500:]} {lauf.stderr[-500:]}")
    huelle = json.loads(lauf.stdout)
    return {**huelle["structured_output"], "_ms": huelle.get("duration_ms")}


def text(args) -> None:
    satz = json.loads(Path(args.datei).read_text())
    hinweis, verlauf = "", []
    for _ in range(VERSUCHE):
        antwort = frage_claude(satz["eingabe"], hinweis)
        fehler = pruefe(antwort, satz["eingabe"])
        verlauf.append({"antwort": antwort, "fehler": fehler})
        if not fehler:
            break
        hinweis = (f"\n\nDein letzter Text: „{antwort['text']}“\nDie automatische Prüfung "
                   "lehnt ihn ab: " + "; ".join(fehler) + ". Schreibe ihn neu.")
    satz.update(modell=MODELL, versuche=verlauf, bestanden=not fehler, text=antwort["text"])
    Path(args.datei).write_text(json.dumps(satz, ensure_ascii=False, indent=1))
    print(json.dumps({k: satz[k] for k in ("zieltag", "bestanden", "text", "regel_telegram")}
                     | {"versuche": len(verlauf)}, ensure_ascii=False, indent=1))


# -------------------------------------------------------------------- senden
def senden(args) -> None:
    nachricht = (sys.stdin.read() if args.datei == "-" else Path(args.datei).read_text()).strip()
    if not args.wirklich:
        print(nachricht)
        return
    _prod_module()
    from app.config import Settings
    from output.channels.recipient import TelegramRecipient
    from output.channels.telegram import TelegramOutput

    settings = Settings().with_user_profile(args.user)
    ausgang = TelegramOutput(settings, recipient=TelegramRecipient.for_user(args.user, settings))
    mid = ausgang.send("Experiment", nachricht, suppress_subject_line=True)
    print("zugestellt, Nachricht", mid) if mid else sys.exit("nicht zugestellt")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    sub = ap.add_subparsers(required=True)
    p = sub.add_parser("daten")
    p.add_argument("--user", required=True)
    p.add_argument("--abo", required=True)
    p.add_argument("--ort", required=True)
    p.add_argument("--tag", help="JJJJ-MM-TT: Rueckblick aus gespeicherten Staenden")
    p.set_defaults(f=daten)
    p = sub.add_parser("text")
    p.add_argument("datei")
    p.set_defaults(f=text)
    p = sub.add_parser("senden")
    p.add_argument("datei")
    p.add_argument("--user", required=True)
    p.add_argument("--wirklich", action="store_true")
    p.set_defaults(f=senden)
    args = ap.parse_args()
    args.f(args)


if __name__ == "__main__":
    main()
