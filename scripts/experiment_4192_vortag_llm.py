#!/usr/bin/env python3
"""EXPERIMENT #4192 (Epic #4191): Vortagsvergleich eines Ortes per ``claude -p``.

Handlauf, KEIN Teil des Dienstes. Dieselben Daten laufen durch drei Stufen:
  A  rohe Stundenwerte, einfacher Prompt
  B  dazu Kontext: Unternehmungsart, Wohlfuehlbereich, Spuerbarkeitsschwellen, Beispiel
  C  Werte, Differenzen, Urteil je Bereich und bestes/schlechtestes Fenster rechnet
     der Code; das Modell formuliert nur; danach strenge Zahlenpruefung

  daten  (als claude-gregor, mit den ausgelieferten Modulen aus PROD) -> JSON ohne Namen
  text   (als Aufrufer, dem das Claude-Abo gehoert)                   -> Ausgaben je Stufe

Das Skript sendet nichts. Kennungen kommen nur als Argumente herein.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

PROD = Path("/home/hem/gregor_zwanzig")
MODELL = "claude-sonnet-5-6"
FENSTER = 3  # Stunden je bestem/schlechtestem Fenster

STUNDENFELDER = {  # Ausgabe -> Attribut des ForecastDataPoint
    "temp_c": "t2m_c", "gefuehlt_c": "wind_chill_c", "regen_mm": "precip_1h_mm",
    "regenrisiko_pct": "pop_pct", "wind_kmh": "wind10m_kmh", "boeen_kmh": "gust_kmh",
    "wolken_pct": "cloud_total_pct", "tageslicht": "is_day",
}


# --------------------------------------------------------------------- daten
def daten(args) -> None:
    os.chdir(PROD)  # Settings liest .env relativ
    sys.path.insert(0, str(PROD / "src"))
    from app.config import Location
    from app.loader import (
        compare_preset_to_dict,
        get_data_root,
        load_all_locations,
        load_compare_presets,
    )
    from providers.base import get_provider
    from services import compare_briefing_aufbau as aufbau
    from services.compare_weather_snapshot import CompareWeatherSnapshotService
    from services.weather_metrics import summarize_points
    from utils.timezone import first_resolvable_tz

    preset = next(compare_preset_to_dict(p) for p in load_compare_presets(
        user_id=args.user, data_root=get_data_root()) if p.id == args.abo)
    ort = next(o for o in load_all_locations(args.user) if o.id == args.ort)
    zone = first_resolvable_tz([ort], context_label="Experiment 4192")
    jetzt = datetime.now(timezone.utc)
    heute = aufbau.compare_zieltag_bestimmen([ort], jetzt, context_label="Experiment 4192")

    if args.tag:  # Rueckblick: beide Tage nachtraeglich, gelesen wie am Morgen um 6
        heute, uhrzeit = date.fromisoformat(args.tag), "06:00"
    else:
        uhrzeit = jetzt.astimezone(zone).strftime("%H:%M")

    def ortszeit(p) -> datetime:
        return p.ts.replace(tzinfo=p.ts.tzinfo or timezone.utc).astimezone(zone)

    def zeilen(punkte) -> list[dict]:
        return [{"uhr": ortszeit(p).hour} | {k: getattr(p, a, None) for k, a in STUNDENFELDER.items()}
                for p in punkte]

    # Gregor speichert nur Tageswerte. Stundenwerte vergangener Tage kommen nachtraeglich
    # vom selben Wettermodell (Modellwerte, NICHT die damalige Vorhersage).
    def nachtraeglich(tag) -> list:
        start = datetime.combine(tag, datetime.min.time(), tzinfo=zone).astimezone(timezone.utc)
        reihe = get_provider("openmeteo").fetch_forecast(
            Location(latitude=ort.lat, longitude=ort.lon), start=start,
            end=start + timedelta(days=1), enrich_ensemble=False, enrich_snow=False)
        return [p for p in reihe.data if ortszeit(p).date() == tag and 6 <= ortszeit(p).hour <= 23]

    if args.tag:
        p_heute = nachtraeglich(heute)
    else:
        lr = aufbau.compare_wetter_laden(
            preset, [ort], heute, args.user, report_type="morning")["result"].locations[0]
        if lr.error or not lr.hourly_data:
            sys.exit(f"keine Stundenwerte fuer heute: {lr.error}")
        p_heute = lr.hourly_data
    p_gestern = nachtraeglich(heute - timedelta(days=1))
    std_heute, tw_heute = zeilen(p_heute), _tageswerte(summarize_points(p_heute))
    std_gestern, tw_gestern = zeilen(p_gestern), _tageswerte(summarize_points(p_gestern))
    gespeichert = CompareWeatherSnapshotService(user_id=args.user).load_vortag(
        args.abo, args.ort, heute - timedelta(days=1))
    print(json.dumps({
        "zieltag": heute.isoformat(), "jetzt": uhrzeit,
        "unternehmungsart": preset.get("profil") or "allgemein",
        "wohlfuehlbereich": (preset.get("display_config") or {}).get("ideal_ranges") or {},
        "gestern_gespeichert": _tageswerte(gespeichert) if gespeichert else None,
        "tag": {"gestern": tw_gestern, "heute": tw_heute},
        "stunden": {"gestern": std_gestern, "heute": std_heute},
    }, ensure_ascii=False))


def _tageswerte(s) -> dict:
    stufe = getattr(s.thunder_level_max, "value", s.thunder_level_max)
    return {"temp_min": s.temp_min_c, "temp_max": s.temp_max_c, "gefuehlt_min": s.wind_chill_min_c,
            "gefuehlt_max": s.wind_chill_max_c, "regen_mm": s.precip_sum_mm,
            "wind_max": s.wind_max_kmh, "boeen_max": s.gust_max_kmh, "sonne_h": s.sunny_hours,
            "wolken_pct": s.cloud_avg_pct, "gewitter": stufe}


# ------------------------------------------------------------------ Stufen A/B
FRAGE = """Vergleiche das Wetter heute mit gestern am selben Ort und schreibe auf Deutsch:
1. Je Wetterbereich (Temperatur, Regen, Wind, Sonne/Wolken, Gewitter/Glätte), ob es eine spürbare Änderung zu gestern gibt. Bereiche ohne spürbare Änderung lässt du weg oder schreibst „wie gestern“.
2. Was das Wetter heute ausmacht, in ein, zwei Sätzen.
3. Wann es heute voraussichtlich am schlechtesten und wann am besten ist, mit Uhrzeit und Grund. Betrachte nur die Stunden ab jetzt bis 22 Uhr.
Reiner Text ohne Markdown, insgesamt höchstens 90 Wörter."""

KONTEXT = """Du schreibst für Menschen, die draußen unterwegs sind, wie ein ortskundiger Mensch.
Regeln: Nur Daten, keine Ratschläge. Zahlen als Ziffern mit Einheit, nur solche, die in den Daten stehen. Sparsam mit Zahlen. Keine Gedankenstriche.
Spürbar ist eine Änderung erst ab: Temperatur oder gefühlte Temperatur 3 °C, Böen 10 km/h, Sonne 3 Stunden, Regen beim Wechsel zwischen trocken (unter 0,5 mm am Tag), etwas Regen (bis 5 mm), nass (bis 15 mm) und sehr nass.

Beispiel (andere Daten):
Temperatur: gefühlt deutlich kälter, höchstens 2 °C statt 9 °C.
Regen: wie gestern trocken.
Wind: deutlich ruhiger, Böen bis 20 km/h statt 45 km/h.
Heute ist ein kalter, ruhiger Tag mit viel Sonne.
Am schlechtesten von 19 bis 21 Uhr, dann ist es am kältesten. Am besten von 13 bis 15 Uhr mit Sonne und kaum Wind.

"""


def _tabelle(d: dict) -> str:
    kopf = ["uhr", *STUNDENFELDER]
    return "\n\n".join(
        f"{tag.upper()}\n" + ";".join(kopf) + "\n"
        + "\n".join(";".join(str(z[k]) for k in kopf) for z in d["stunden"][tag])
        for tag in ("gestern", "heute"))


def prompt_a(d: dict) -> tuple[str, str]:
    return FRAGE, f"Jetzt ist es {d['jetzt']} Uhr.\n\n{_tabelle(d)}"


def prompt_b(d: dict) -> tuple[str, str]:
    return KONTEXT + FRAGE, (
        f"Jetzt ist es {d['jetzt']} Uhr. Unternehmungsart: {d['unternehmungsart']}. "
        f"Persönlicher Wohlfühlbereich: {json.dumps(d['wohlfuehlbereich'])}\n\n{_tabelle(d)}")


# --------------------------------------------------------------------- Stufe C
def _r(x, stellen: int = 0):
    x = round(float(x), stellen if abs(float(x)) < 10 else 0)
    return int(x) if x == int(x) else x


def _regenklasse(mm: float) -> str:
    return next(n for g, n in ((0.5, "trocken"), (5, "etwas Regen"), (15, "nass"),
                               (1e9, "sehr nass")) if mm < g)


# Gewichte je Taetigkeit: Regen, Boeen, Kaelte, Dunkelheit; ab wann Boeen spuerbar anders sind.
# "allgemein" hat der PO am 30.12.2026 bestaetigt, die beiden anderen sind Annahmen.
TAETIGKEITEN = {
    "allgemein": {"gewichte": (10, 5, 4, 1), "boeen_ab": 10, "hintergrund": "draußen unterwegs"},
    "wandern": {"gewichte": (10, 3, 3, 4), "boeen_ab": 10, "hintergrund":
                "zu Fuß, stundenlang draußen: Dauerregen und Dunkelheit stören am meisten, "
                "Wind im Flachland wenig"},
    "rad": {"gewichte": (6, 12, 4, 3), "boeen_ab": 5, "hintergrund":
            "auf dem Fahrrad: Böen stören am meisten (Gegenwind, Seitenwind), dann Nässe, "
            "Fahrtwind verstärkt die Kälte"},
}


def bewerte_stunde(z: dict, gewichte: tuple = TAETIGKEITEN["allgemein"]["gewichte"]) -> float:
    """Unannehmlichkeit 0..Summe der Gewichte."""
    regen, boeen, kaelte, dunkel = gewichte

    def anteil(x):
        return min(1.0, max(0.0, x))
    return (regen * anteil((z["regen_mm"] or 0) / 2.5)
            + boeen * anteil(((z["boeen_kmh"] or 0) - 25) / 40)
            + kaelte * anteil((10 - (z["gefuehlt_c"] or 10)) / 20)
            + (0 if z["tageslicht"] else dunkel))


def rechne(d: dict, taetigkeit: str = "allgemein", rechnet_mit: bool = True) -> dict:
    """Alles, was der Code sicher weiss: Urteil je Bereich, bestes/schlechtestes Fenster.
    ``rechnet_mit=False``: Taetigkeit nur als Wort an das Modell, gerechnet wie "allgemein"."""
    regel = TAETIGKEITEN[taetigkeit if rechnet_mit else "allgemein"]
    g, h = d["tag"]["gestern"], d["tag"]["heute"]

    def paar(feld, einheit, stellen=0):
        a, b = _r(g[feld], stellen), _r(h[feld], stellen)
        return {"gestern": a, "heute": b, "differenz": _r(b - a, stellen), "einheit": einheit}
    temp, gef = paar("temp_max", "°C"), paar("gefuehlt_max", "°C")
    regen, boe, sonne = paar("regen_mm", "mm", 1), paar("boeen_max", "km/h"), paar("sonne_h", "Stunden")
    kg, kh = _regenklasse(g["regen_mm"]), _regenklasse(h["regen_mm"])
    waerme = max((temp, gef), key=lambda w: abs(w["differenz"]))
    glatt = {t: any((z["temp_c"] or 9) <= 1 and (z["regen_mm"] or 0) > 0 for z in d["stunden"][t])
             for t in ("gestern", "heute")}

    def urteil(spuerbar, hoch, runter, diff):
        return "wie gestern" if not spuerbar else (hoch if diff > 0 else runter)
    bereiche = {
        "Temperatur": {"urteil": urteil(abs(waerme["differenz"]) >= 3, "spürbar milder",
                                        "spürbar kälter", waerme["differenz"]),
                       "hoechstwert": temp, "gefuehlt_hoechstens": gef},
        "Regen": {"urteil": urteil(kg != kh, "spürbar nasser", "spürbar trockener",
                                   regen["differenz"]),
                  "gestern_war": kg, "heute_ist": kh, "menge": regen},
        "Wind": {"urteil": urteil(abs(boe["differenz"]) >= regel["boeen_ab"], "spürbar windiger",
                                  "spürbar ruhiger", boe["differenz"]), "boeen_bis": boe},
        "Sonne/Wolken": {"urteil": urteil(abs(sonne["differenz"]) >= 3, "spürbar sonniger",
                                          "spürbar trüber", sonne["differenz"]),
                         "heute_bewoelkt_prozent": _r(h["wolken_pct"])},
        "Gewitter/Glätte": {"urteil": "wie gestern" if (g["gewitter"], glatt["gestern"]) ==
                            (h["gewitter"], glatt["heute"]) else "geändert",
                            "gewitter_heute": "keins" if h["gewitter"] == "NONE" else h["gewitter"],
                            "glaette_heute": glatt["heute"]},
    }
    ab = int(d["jetzt"][:2]) + 1
    rest = [z for z in d["stunden"]["heute"] if ab <= z["uhr"] <= 22]
    fenster = []
    for i in range(len(rest) - FENSTER + 1):
        f = rest[i:i + FENSTER]
        fenster.append({"von_uhr": f[0]["uhr"], "bis_uhr": f[-1]["uhr"],
                        "note": sum(bewerte_stunde(z, regel["gewichte"]) for z in f),
                        "regen_mm": _r(sum(z["regen_mm"] or 0 for z in f), 1),
                        "boeen_bis_kmh": _r(max(z["boeen_kmh"] for z in f)),
                        "gefuehlt_c": _r(sum(z["gefuehlt_c"] for z in f) / FENSTER)})
    out = {}
    for name, f in (("am_besten", min(fenster, key=lambda f: f["note"])),
                    ("am_schlechtesten", max(fenster, key=lambda f: f["note"]))):
        gruende = []
        for feld, wort in (("regen_mm", "Regen"), ("boeen_bis_kmh", "Böen")):
            rang = sorted(x[feld] for x in fenster)
            if f[feld] == rang[0]:
                gruende.append(f"{wort}: niedrigster Wert der Zeit ab jetzt")
            elif f[feld] == rang[-1]:
                gruende.append(f"{wort}: höchster Wert der Zeit ab jetzt")
        out[name] = {k: v for k, v in f.items() if k != "note"} | {"einordnung": gruende}
    # Flaut der Wind ab? Erste Stunde, ab der die Boeen dauerhaft unter 60 % der Tagesspitze liegen
    grenze = 0.6 * h["boeen_max"]
    ruhig = next((i for i in range(len(rest)) if all(z["boeen_kmh"] <= grenze for z in rest[i:])), None)
    verlauf = {"wind": "bleibt den Tag über ähnlich böig"} if ruhig is None else {
        "wind": "lässt deutlich nach", "ab_uhr": rest[ruhig]["uhr"],
        "boeen_dann_bis_kmh": _r(max(z["boeen_kmh"] for z in rest[ruhig:]))}
    nasse = [z["uhr"] for z in rest if (z["regen_mm"] or 0) >= 0.2]
    return {"jetzt": d["jetzt"], "unternehmungsart": taetigkeit,
            "hintergrund": TAETIGKEITEN[taetigkeit]["hintergrund"], "bereiche": bereiche,
            "regen_ab_jetzt": "durchgehend" if len(nasse) == len(rest) else {"stunden": nasse},
            "windverlauf_ab_jetzt": verlauf, **out}


SYSTEM_C = """Du formulierst einen Wetterbericht aus fertig gerechneten Ergebnissen, auf Deutsch, wie ein ortskundiger Mensch, für jemanden, der draußen unterwegs ist. Alle Urteile stehen fest; du gewichtest und formulierst nur. Gewichte nach „unternehmungsart“ und „hintergrund“, ohne den Hintergrund zu zitieren.
- bereiche: nur Bereiche, deren „urteil“ nicht „wie gestern“ lautet, das Wichtigste zuerst, je ein kurzer Satz ohne den Bereichsnamen zu wiederholen. Ändern sich Höchstwert und gefühlter Wert verschieden stark, nimm den stärkeren und sag, dass er gefühlt ist.
- wie_gestern: Namen der übrigen Bereiche, die heute eine Rolle spielen (Wind mit Böen über 40 km/h ja, fehlendes Gewitter nein).
- heute: ein, zwei Sätze, was den heutigen Tag ausmacht. Nutze „regen_ab_jetzt“ und „windverlauf_ab_jetzt“. Wiederhole keine Zahl aus „bereiche“.
- schlechteste_zeit und beste_zeit: je ein Satz mit Uhrzeit („von 13 bis 15 Uhr“) und Grund aus den Werten des Fensters. Ist auch die beste Zeit nicht gut, sag das offen. Davor steht schon „Am schlechtesten:“ bzw. „Am besten:“, beginne also direkt mit „von … bis … Uhr“. „einordnung“ gilt nur für die Zeit ab jetzt, nicht für den ganzen Tag.
Zahlen nur aus den Daten, als Ziffern mit Einheit; nichts selbst rechnen, keine Zahlwörter, keine Verhältnisse. Keine Ratschläge, keine Gedankenstriche, kein Ortsname."""

_TEXT = {"type": "string"}
SCHEMA_C = {
    "type": "object", "additionalProperties": False,
    "required": ["bereiche", "wie_gestern", "heute", "schlechteste_zeit", "beste_zeit"],
    "properties": {
        "bereiche": {"type": "array", "items": {
            "type": "object", "additionalProperties": False, "required": ["name", "text"],
            "properties": {"name": _TEXT, "text": _TEXT}}},
        "wie_gestern": {"type": "array", "items": _TEXT},
        "heute": _TEXT, "schlechteste_zeit": _TEXT, "beste_zeit": _TEXT}}


def setze_zusammen(a: dict) -> str:
    zeilen = [f"{b['name']}: {b['text']}" for b in a["bereiche"]]
    if a["wie_gestern"]:
        zeilen.append("Wie gestern: " + ", ".join(a["wie_gestern"]) + ".")
    text_ = "\n".join([*zeilen, "", "Heute: " + a["heute"], "",
                      "Am schlechtesten: " + a["schlechteste_zeit"],
                      "Am besten: " + a["beste_zeit"]]).strip()
    return re.sub(r"(\d)\.(\d)", r"\1,\2", text_)


# -------------------------------------------------------------------- Pruefung
_EINHEIT = (("°C", r"\s*(?:°|Grad)"), ("km/h", r"\s*(?:km/h|Kilometer)"), ("mm", r"\s*(?:mm|Milli|Liter)"),
            ("%", r"\s*(?:%|Prozent)"), ("Stunden", r"\s*(?:Stunde|h\b)"), ("Uhr", r"\s*(?::\d\d)?\s*Uhr"))
_SPANNE = r"(?:\s*(?:°C?|km/h|mm|%|Uhr)?\s*(?:auf|bis|und|statt|,|–|-)\s*(?:etwa |rund )?\d+(?:[.,]\d+)?){0,4}"
_ZAHLWORT = re.compile(r"\b(zwei|drei|vier|fünf|sechs|sieben|acht|neun|zehn|halb\w*|hälfte|doppelt\w*|"
                       r"dreifach\w*|\w+mal so)\b", re.IGNORECASE)
_GEGENTEIL = {"spürbar milder": r"kälter|kühler", "spürbar kälter": r"milder|wärmer",
              "spürbar nasser": r"trockener", "spürbar trockener": r"nasser",
              "spürbar windiger": r"ruhiger|schwächer", "spürbar ruhiger": r"windiger|stärker"}


def zahlen_im_text(text: str) -> list[tuple[float, str]]:
    funde = []
    for m in re.finditer(r"(?<![\d:])[-−]?\d+(?:[.,]\d+)?", text):
        rest = text[m.end():]
        einheit = next((e for e, r in _EINHEIT if re.match(r, rest)), None) or next(
            (e for e, r in _EINHEIT if re.match(_SPANNE + r, rest)), "?")
        funde.append((float(m.group(0).replace(",", ".").replace("−", "-")), einheit))
    return funde


def vorrat_roh(d: dict) -> set[tuple[float, str]]:
    """Alles, was in den Stundenwerten oder Tageswerten steht (gerundet erlaubt)."""
    einheiten = {"temp": "°C", "gefuehlt": "°C", "regen_mm": "mm", "regenrisiko": "%", "wind": "km/h",
                 "boeen": "km/h", "wolken": "%", "sonne": "Stunden"}
    saetze = [*d["stunden"]["gestern"], *d["stunden"]["heute"], *d["tag"].values()]
    out = {(float(u), "Uhr") for u in range(25)}
    for satz in saetze:
        for k, v in satz.items():
            einheit = next((e for p, e in einheiten.items() if k.startswith(p)), None)
            if einheit and isinstance(v, (int, float)):
                out |= {(round(float(v), n), einheit) for n in (0, 1, 2)}
    return out


def vorrat_c(e: dict) -> set[tuple[float, str]]:
    out: set[tuple[float, str]] = set()
    for b in e["bereiche"].values():
        for v in b.values():
            if isinstance(v, dict):
                out |= {(float(abs(v[k]) if k == "differenz" else v[k]), v["einheit"])
                        for k in ("gestern", "heute", "differenz")}
    out.add((float(e["bereiche"]["Sonne/Wolken"]["heute_bewoelkt_prozent"]), "%"))
    if isinstance(e["regen_ab_jetzt"], dict):
        out |= {(float(u), "Uhr") for u in e["regen_ab_jetzt"]["stunden"]}
    if "ab_uhr" in (w := e["windverlauf_ab_jetzt"]):
        out |= {(float(w["ab_uhr"]), "Uhr"), (float(w["boeen_dann_bis_kmh"]), "km/h")}
    for f in (e["am_besten"], e["am_schlechtesten"]):
        out |= {(float(f["von_uhr"]), "Uhr"), (float(f["bis_uhr"]), "Uhr"), (float(f["regen_mm"]), "mm"),
                (float(f["boeen_bis_kmh"]), "km/h"), (float(f["gefuehlt_c"]), "°C")}
    return out


def pruefe(text: str, vorrat: set[tuple[float, str]]) -> list[str]:
    fehler = [f"{w:g} {e} steht nicht in den Daten" for w, e in zahlen_im_text(text)
              if (w, e) not in vorrat]
    return fehler + [f"Zahlwort oder Verhältnis „{m}“" for m in _ZAHLWORT.findall(text)]


def pruefe_c(a: dict, e: dict) -> list[str]:
    """Streng: Zahlenvorrat nur aus ``rechne``; Urteile und Fenster duerfen nicht kippen."""
    fehler = pruefe(setze_zusammen(a), vorrat_c(e))
    geaendert = {n for n, b in e["bereiche"].items() if b["urteil"] != "wie gestern"}
    if {b["name"] for b in a["bereiche"]} != geaendert:
        fehler.append(f"Bereiche müssen genau {sorted(geaendert)} sein")
    fehler += [f"{n} hat sich geändert" for n in a["wie_gestern"] if n in geaendert]
    for b in a["bereiche"]:
        wort = _GEGENTEIL.get(e["bereiche"].get(b["name"], {}).get("urteil", ""))
        if wort and re.search(wort, b["text"]):
            fehler.append(f"{b['name']}: Richtung widerspricht den Daten")
    for feld, name in (("schlechteste_zeit", "am_schlechtesten"), ("beste_zeit", "am_besten")):
        uhren = {w for w, e_ in zahlen_im_text(a[feld]) if e_ == "Uhr"}
        if uhren != {float(e[name]["von_uhr"]), float(e[name]["bis_uhr"])}:
            fehler.append(f"{feld} muss von {e[name]['von_uhr']} bis {e[name]['bis_uhr']} Uhr nennen")
    return fehler


# ---------------------------------------------------------------------- Lauf
def frage_claude(system: str, eingabe: str, schema: dict | None = None) -> tuple:
    befehl = ["claude", "-p", "--model", MODELL, "--safe-mode", "--tools", "",
              "--no-session-persistence", "--system-prompt", system, "--output-format", "json"]
    if schema:
        befehl += ["--json-schema", json.dumps(schema)]
    start = time.monotonic()
    with tempfile.TemporaryDirectory() as leer:  # keine CLAUDE.md, keine Projektdateien
        lauf = subprocess.run(befehl, input=eingabe, capture_output=True, text=True,
                              timeout=180, cwd=leer, check=False)
    if lauf.returncode != 0:
        raise RuntimeError(f"claude -p: {lauf.stdout[-400:]} {lauf.stderr[-400:]}")
    h = json.loads(lauf.stdout)
    return (h["structured_output"] if schema else h["result"].strip()), time.monotonic() - start


def lauf_ab(d: dict, bauen) -> dict:
    text_, dauer = frage_claude(*bauen(d))
    return {"text": text_, "fehler": [pruefe(text_, vorrat_roh(d))], "dauer_s": round(dauer, 1)}


def lauf_c(d: dict, versuche: int = 3, taetigkeit: str = "allgemein",
           rechnet_mit: bool = True) -> dict:
    e = rechne(d, taetigkeit, rechnet_mit)
    basis = json.dumps(e, ensure_ascii=False, indent=1)
    eingabe, protokoll, gesamt = basis, [], 0.0
    for _ in range(versuche):
        a, dauer = frage_claude(SYSTEM_C, eingabe, SCHEMA_C)
        gesamt += dauer
        protokoll.append(pruefe_c(a, e))
        if not protokoll[-1]:
            break
        eingabe = (f"{basis}\n\nDein letzter Text:\n{setze_zusammen(a)}\nAbgelehnt: "
                   + "; ".join(protokoll[-1]) + ". Schreibe ihn neu.")
    return {"text": setze_zusammen(a), "fehler": protokoll, "dauer_s": round(gesamt, 1)}


def taetigkeiten(args) -> None:
    """Dieselben Tage je Taetigkeit: einmal nur als Wort im Prompt, einmal auch gerechnet."""
    faelle = [("allgemein", True)] + [(t, m) for t in ("wandern", "rad") for m in (False, True)]
    ergebnis = []
    with ThreadPoolExecutor(max_workers=5) as pool:
        for datei in args.dateien:
            d = json.loads(Path(datei).read_text())
            jobs = [(t, m, pool.submit(lauf_c, d, 3, t, m)) for t, m in faelle]
            for t, m, j in jobs:
                e = rechne(d, t, m)
                ergebnis.append({"tag": d["zieltag"], "taetigkeit": t, "gerechnet": m,
                                 "am_schlechtesten": e["am_schlechtesten"], "am_besten": e["am_besten"],
                                 **j.result()})
    Path(args.aus).write_text(json.dumps(ergebnis, ensure_ascii=False, indent=1))
    for x in ergebnis:
        print(f"=== {x['tag']} · {x['taetigkeit']} · {'gerechnet' if x['gerechnet'] else 'nur Wort'} · "
              f"{x['dauer_s']} s · {x['fehler']}\n{x['text']}\n")


def text(args) -> None:
    d = json.loads(Path(args.datei).read_text())
    laeufe = {"A": lambda: lauf_ab(d, prompt_a), "B": lambda: lauf_ab(d, prompt_b),
              "C": lambda: lauf_c(d)}
    with ThreadPoolExecutor(max_workers=4) as pool:
        jobs = [(s, pool.submit(laeufe[s])) for s in args.stufen for _ in range(args.mal)]
        ergebnis = [{"stufe": s, **j.result()} for s, j in jobs]
    Path(args.aus).write_text(json.dumps(
        {"modell": MODELL, "eingabe_c": rechne(d), "laeufe": ergebnis}, ensure_ascii=False, indent=1))
    for x in ergebnis:
        print(f"=== {x['stufe']} · {x['dauer_s']} s · Prüfung je Versuch: {x['fehler']}\n{x['text']}\n")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    sub = ap.add_subparsers(required=True)
    p = sub.add_parser("daten")
    for n in ("--user", "--abo", "--ort"):
        p.add_argument(n, required=True)
    p.add_argument("--tag", help="JJJJ-MM-TT: Rueckblick auf einen vergangenen Tag")
    p.set_defaults(f=daten)
    p = sub.add_parser("text")
    p.add_argument("datei")
    p.add_argument("aus")
    p.add_argument("--stufen", default="ABC")
    p.add_argument("--mal", type=int, default=1)
    p.set_defaults(f=text)
    p = sub.add_parser("taetigkeiten")
    p.add_argument("aus")
    p.add_argument("dateien", nargs="+")
    p.set_defaults(f=taetigkeiten)
    args = ap.parse_args()
    args.f(args)
