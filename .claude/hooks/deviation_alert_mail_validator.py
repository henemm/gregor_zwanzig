#!/usr/bin/env python3
"""
Abweichungs-Alarm-Mail-Validator -- Issue #3625 (Epic #3585, Scheibe S1).

Prueft eine zugestellte Mail ``X-GZ-Mail-Type: deviation-alert`` gegen die
Einstellung (``--konfig``): Struktur der Stundenzeilen, Form je Metrik,
Kopfzeilen-Ampelfarbe, Ereignis-Menge (jede Metrik alarmfaehig laut Ampel und
Grundauswahl, HTML gleich Text, passend zur Kopfzaehlung). Das Soll steht als
Handtabelle in diesem Modul (T6, ADR-0127): kein Import aus ``src/`` (Katalog,
Vorlagen, ``resolve_ampel``). Muster: radar_alert_mail_validator.py.

Schwellen-Zweig (#3691, Paket #3692): Ereignisse ohne Ampel-Art (Aenderung gegen
Alarm-Schwelle, z. B. Test-Alarm #3441) parst und prueft ``_deviation_schwelle.py``;
die Weiche entscheidet je Ereignis, eine Mail darf beide Aufbauformen mischen.

Exit codes:
    0 = alle Pruefungen bestanden ("E2E bestanden")
    1 = Verletzung mit benannter Stelle, auch fremder Mailtyp oder keine Mail im Postfach
        (No-Op ist kein Bestehen)
    2 = ungueltiger Aufruf, Konfiguration unlesbar, --eml nicht ladbar, Mail nicht vertrauenswuerdig
"""
from __future__ import annotations

import datetime
import email
import email.utils
import html as _html
import json
import os
import re
import sys
from email.message import Message
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _e2e_paths  # noqa: E402
import _validator_log  # noqa: E402
import _mail_trust  # noqa: E402
import _deviation_schwelle as _ds  # noqa: E402

MAIL_TYP = "deviation-alert"
MAX_ZEILEN = 6
X = (None, None, None)
# Handtabelle (ADR-0106, docs/context/einstellungen_neu.md §4.4, abgeschrieben):
# Vorlage -> Metrik -> (unten rot/orange/gelb, oben gelb/orange/rot); oben >=, unten <.
_GRENZEN = {
    "alpen-trekking": {"temperature": ((-10, -3, 2), (27, 30, 33)), "wind": (X, (30, 45, 60)),
                       "gust": (X, (35, 50, 70)), "precipitation": (X, (1, 5, 15)),
                       "visibility": ((100, 300, 1000), X), "uv_index": (X, (6, 8, 10)),
                       "fresh_snow": (X, (5, 10, 20))},
    "wandern": {"temperature": ((-10, -5, 0), (26, 30, 33)), "wind": (X, (30, 50, 70)),
                "gust": (X, (40, 60, 75)), "precipitation": (X, (1, 5, 10)),
                "visibility": ((500, 1000, 2000), X), "uv_index": (X, (5, 7, 9)),
                "fresh_snow": (X, (10, 20, 30))},
    "skitouren": {"temperature": ((-30, -20, -15), (3, 8, 15)), "wind": (X, (30, 45, 60)),
                  "gust": (X, (40, 55, 70)), "precipitation": (X, (2, 10, 20)),
                  "visibility": ((200, 500, 1000), X), "uv_index": (X, (3, 6, 8)),
                  "fresh_snow": (X, (20, 30, 50))},
    "wintersport": {"temperature": ((-25, -20, -15), (5, 10, 15)), "wind": (X, (30, 50, 70)),
                    "gust": (X, (40, 60, 80)), "precipitation": (X, (2, 10, 20)),
                    "visibility": ((200, 500, 1000), X), "uv_index": (X, (3, 6, 8)),
                    "fresh_snow": (X, X)},
    "radtour": {"temperature": ((-5, 0, 5), (28, 32, 35)), "wind": (X, (20, 30, 45)),
                "gust": (X, (35, 50, 65)), "precipitation": (X, (0.5, 2, 5)),
                "visibility": ((500, 1000, 2000), X), "uv_index": (X, (6, 8, 10)),
                "fresh_snow": (X, (10, 20, 30))},
    "wassersport": {"temperature": ((0, 5, 10), (30, 33, 36)), "wind": ((None, 4, 8), (30, 40, 50)),
                    "gust": (X, (40, 50, 62)), "precipitation": (X, (2, 5, 10)),
                    "visibility": ((500, 1000, 2000), X), "uv_index": (X, (6, 8, 10)),
                    "fresh_snow": (X, (10, 20, 30))},
    "allgemein": {"temperature": ((-15, -5, 0), (28, 31, 34)), "wind": (X, (30, 50, 70)),
                  "gust": (X, (30, 45, 60)), "precipitation": (X, (1, 5, 10)),
                  "visibility": ((500, 1000, 2000), X), "uv_index": (X, (3, 6, 8)),
                  "fresh_snow": (X, (10, 20, 30))},
}
# Issue #3944: Grenzen relativ zur hoechsten Stelle der Etappe bzw. zur Ortshoehe; die Mail
# zeigt m ueber Meer (Bezug: ``_bezuege``). Alle Vorlagen gleich ausser den zwei genannten.
_RELATIV = ("freezing_level", "snowfall_limit")
_GRENZEN_RELATIV = {"alpen-trekking": (((-300, 0, 300), X), ((-500, 0, 300), X)),
                    "skitouren": ((X, (300, 800, 1500)), (X, (0, 300, 800)))}
for _tid, _metriken in _GRENZEN.items():
    _metriken.update(zip(_RELATIV, _GRENZEN_RELATIV.get(_tid, (((-300, 0, 300), X),) * 2)))
# Issue #3945: Schneehoehe hat nur in zwei Vorlagen Grenzen (unten), sonst Alarm nie.
_SCHNEEHOEHE = {"skitouren": (15, 30, 50), "wintersport": (10, 20, 40)}
for _tid, _metriken in _GRENZEN.items():
    _metriken["snow_depth"] = (_SCHNEEHOEHE.get(_tid, X), X)
# Nacht-Tiefsttemperatur (nur Trips): ein Wert fuer beide Seiten.
_NACHT = {"alpen-trekking": ((-8, -3, 0), X), "wandern": ((-8, -3, 0), X),
          "skitouren": ((-25, -18, -12), (0, 2, 5)), "wintersport": ((-25, -18, -12), (0, 2, 5)),
          "radtour": ((-5, 0, 5), X), "wassersport": ((0, 5, 8), X), "allgemein": ((-10, -5, 0), X)}
for _tid, _metriken in _GRENZEN.items():
    _metriken["temperature_night"] = _NACHT[_tid]
_OHNE_STUNDE = {"snow_depth", "temperature_night"}  # ein Wert ohne Tagesverlauf: nie Stundenzeilen
# "Alarm ab" der Vorlagen: ueberall orange, ausser (Vorlage, Metrik) hier = nie ("*" = jede).
_ALARM_AB_NIE = {("*", "uv_index"), ("wintersport", "fresh_snow"),
                 *((tid, "snow_depth") for tid in _GRENZEN if tid not in _SCHNEEHOEHE),
                 *((tid, "temperature_night") for tid in ("wintersport", "radtour", "wassersport"))}
_PROFIL = {"summer_trekking": "alpen-trekking"}  # Orts-Vergleich ``profil`` -> Vorlage
# #3954: Puffer (Hysterese) je Metrik und Nachkommastellen der Anzeige, abgeschrieben aus
# ``ampel_alarm.AMPEL_FELDER`` bzw. ``metric_catalog.get_decimals`` (sonst 0).
_PUFFER = {"temperature": 1, "temperature_night": 1, "fresh_snow": 1, "uv_index": 1, "wind": 3,
           "gust": 3, "precipitation": 0.5, "visibility": 100, "freezing_level": 50,
           "snowfall_limit": 50, "snow_depth": 2}
_STELLEN = {"precipitation": 1, "visibility": 1}
_FOLGE = ("green", "yellow", "orange", "red")
# Kopfzeilen-Label (de/en) -> (Metrik, Seite); "Niedersch"/"Precip" = Kurzform vor #2868.
_LABELS = {
    "Böen": ("gust", "oben"), "Gusts": ("gust", "oben"),
    "Niederschlag": ("precipitation", "oben"), "Precipitation": ("precipitation", "oben"),
    "Niedersch": ("precipitation", "oben"), "Precip": ("precipitation", "oben"),
    "Tagestief": ("temperature", "unten"), "Daily low": ("temperature", "unten"),
    "Tageshöchst": ("temperature", "oben"), "Daily high": ("temperature", "oben"),
    "Wind": ("wind", "oben"),
    "Neuschnee": ("fresh_snow", "oben"), "Fresh snow": ("fresh_snow", "oben"),
    "Schneehöhe": ("snow_depth", "unten"), "Snow depth": ("snow_depth", "unten"),
    "Nacht": ("temperature_night", "beide"), "Night": ("temperature_night", "beide"),
    "Sicht": ("visibility", "unten"), "Visib": ("visibility", "unten"),
    "UV-Index": ("uv_index", "oben"), "UV index": ("uv_index", "oben"),
    "Gewitter": ("thunder", "stufe"), "Thunder": ("thunder", "stufe"),
    "Nullgradgrenze": ("freezing_level", "beide"), "Freezing lvl": ("freezing_level", "beide"),
    "Schneefallgrenze": ("snowfall_limit", "beide"), "Snow line": ("snowfall_limit", "beide"),
}
# Aktivierung je Ereignis (gemessen #3625 F011): Trip = Eintrag mit ``enabled`` in
# ``display_config.metrics`` (eine der IDs genuegt; ``temperature_cold`` mit
# ``enabled: false`` waehlt das Tagestief verbindlich ab); Orte = Schluessel in
# ``display_config.active_metrics`` (Zeichenkette, oder {metric_id: Metrik, aggregation}).
_TRIP_AKTIV = {("gust", "oben"): ("gust",), ("precipitation", "oben"): ("precipitation",),
               ("temperature", "unten"): ("temperature_cold", "temperature"),
               ("temperature", "oben"): ("temperature",), ("wind", "oben"): ("wind",),
               ("fresh_snow", "oben"): ("fresh_snow",),
               ("snow_depth", "unten"): ("snow_depth",), ("visibility", "unten"): ("visibility",),
               ("uv_index", "oben"): ("uv_index",), ("thunder", "stufe"): ("thunder",),
               ("freezing_level", "beide"): ("freezing_level",),
               ("snowfall_limit", "beide"): ("snowfall_limit",),
               ("temperature_night", "beide"): ("temperature_night",)}
_ORTE_AKTIV = {("gust", "oben"): ("gust_max_kmh", "max"),
               ("precipitation", "oben"): ("precip_sum_mm", "sum"),
               ("temperature", "unten"): ("temp_min_c", "min"),
               ("temperature", "oben"): ("temp_max_c", "max"),
               ("wind", "oben"): ("wind_max_kmh", "max"),
               ("fresh_snow", "oben"): ("snow_new_sum_cm", "sum"),
               ("snow_depth", "unten"): ("snow_depth_cm", "max"),
               ("visibility", "unten"): ("visibility_min_m", "min"),
               ("uv_index", "oben"): ("uv_index_max", "max"),
               ("thunder", "stufe"): ("thunder_level_max", "max"),
               ("freezing_level", "beide"): ("freezing_level_m", "min"),
               ("snowfall_limit", "beide"): ("snowfall_limit_m", "min")}
# Grundauswahl, die der Trip-Ladepfad ohne eigene Liste einsetzt (gemessen #3625 F017):
# ``metrics`` leer/fehlt bzw. ``display_config: null`` -> Registerstandard; Schluessel
# ``display_config`` fehlt (oder traegt nur ``placements``) -> Standard je
# ``aggregation.profile`` (unbekannt/fehlt = allgemein; summer_trekking -> alpen-trekking,
# #3776). Nur alarm-/formrelevante IDs.
_TRIP_STANDARD = ("temperature", "wind", "gust", "precipitation", "thunder", "freezing_level",
                  "visibility", "temperature_day_low", "temperature_day_high")
_BASIS = ("temperature", "wind", "gust", "precipitation")
_TRIP_OHNE_DC = {"allgemein": (*_BASIS, "rain_probability"),
                 "summer_trekking": (*_BASIS, "thunder", "rain_probability", "visibility", "uv_index",
                                     *_RELATIV),
                 "wandern": (*_BASIS, "rain_probability", "uv_index"),
                 "wintersport": (*_BASIS, "visibility", "fresh_snow", "snow_depth")}
# Groessen mit zwei Formen an der E-Mail-Stelle (Roh/Einfach-Ampelpunkt, Katalog #3156);
# alle anderen zeigen dort immer Roh. Roh hat im Versandpfad nie einen Punkt (#3122).
_ZWEI_FORMEN = {"gust", "precipitation", "wind", "rain_probability"}
# Gewitter zeigt Stufenwoerter; im Trip-HTML einen Ampelpunkt, ausser die E-Mail-Zelle bzw.
# der Altbestand sagt ausdruecklich Roh (gemessen #3625 Fix-Loop 2; Text und Orte: Wort).
_STUFE = "thunder"
_FARBEN = {"de": {"grün": "green", "gelb": "yellow", "orange": "orange", "rot": "red"},
           "en": {"green": "green", "yellow": "yellow", "orange": "orange", "red": "red"}}
_KOPF_STUNDEN = {"Stunden (vorher → jetzt)", "Hours (before → now)"}
_FORMNAME = {"punkt": "Einfach (Ampelpunkt)", "wort": "Einfach (Wort)", "zahl": "Roh (Zahl)",
             "zahl+punkt": "Roh (Zahl mit Ampelpunkt)"}
_ZAHL = re.compile(r"[−-]?\d+(?:[.,]\d+)?")
_WERTE = re.compile(r"([−-]?\d+(?:[.,]\d+)?)[^\d→]*→\s*([−-]?\d+(?:[.,]\d+)?)")
_PFEILWERTE = re.compile(r"(.+?) [↑↓→] (.+)")
# #3948: Nullgrad-/Schneefallgrenze tragen beide Werte in Metern. HTML wird vorher per
# unescape gelesen, ``&nbsp;`` kommt also als U+00A0 an, das ``\s`` trifft.
_EINHEIT_M = re.compile(r"\s*m(?!\w)")
# #3944: Zahl der Nullgrad-/Schneefallgrenze, mit der Farbe ihrer Stunde hinterlegt.
_GETOENT = re.compile(r'<span style="background:#[0-9a-fA-F]{6};padding:0 4px;">([^<]*)</span>')
_SATZFARBEN = re.compile(r"(?:von|from) (\w+) (?:auf|to) (\w+)|(?:weiter|still) (\w+),")
_ZEILE = re.compile(r"^(\d\d:\d\d) \| (.+)$")
_NOTIZ = re.compile(r"^(?:betroffen|affected) \d\d:\d\d–\d\d:\d\d$")
_PAAR_ENDE = re.compile(r":\s(\S+) → (\S+)$")
_TRIP_BETREFF = re.compile(r"^\[[^\]]*\]\s*\W*(Segment|Etappe|Stage|Ziel|Destination|km\s*\d)")
# Kopfzaehlung: "N Aenderungen" zaehlt alle Ereignisse, "N ueber Schwelle" nur einen Teil.
_ANZAHL_ALLE = re.compile(r"\b(\d+) (?:Änderungen seit dem Briefing|changes since the briefing)")
# #3954: Seite der Einzel-Karte "Temp" steht im Alarm-Satz (Tagestief/Tageshoechst).
_TEMP_SEITE = re.compile(r"\b(Tagestief|Tageshöchst|Daily low|Daily high)\b")
_ANZAHL_TEIL = re.compile(r"\b(\d+) (?:über Schwelle|Werte über der Alarm-Schwelle|over threshold"
                          r"|values above the alert threshold)")


def _ml():
    import _mail_lang
    return _mail_lang


def _teile(msg: Message) -> dict:
    out = {}
    for part in msg.walk():
        typ = part.get_content_type()
        if typ in ("text/html", "text/plain") and typ not in out:
            roh = part.get_payload(decode=True) or b""
            out[typ] = roh.decode(part.get_content_charset() or "utf-8", errors="replace")
    return out


def _ereignis(satz: str, paar) -> dict:
    return {"satz": satz.strip(), "paar": tuple(paar), "kopf": False, "zeilen": [], "notiz": None}


def _temp_seite(text: str):
    treffer = _TEMP_SEITE.search(text)
    return treffer[1] if treffer else None


def _html_ereignisse(text: str, lang: str) -> list[dict]:
    evs: list[dict] = []
    seite = _temp_seite(_html.unescape(text))
    for tab in re.finditer(r"<table\b([^>]*)>(.*?)</table>", text, re.S):
        kopf = re.search(r'<td align="left"[^>]*>(.*?)</td><td align="right"[^>]*>(.*?)</td>',
                         tab[2], re.S)
        if kopf:
            links, rechts = _html.unescape(kopf[1]), _html.unescape(kopf[2])
            if not (_einzel_ampel(evs, links, rechts, lang, seite)
                    or _weiche(evs, links, rechts, lang)):
                evs.append(_ereignis(links, rechts.split(" → ")))
            continue
        if "margin:4px 0 8px" not in tab[1] or not evs:
            continue
        for tr in re.findall(r"<tr>(.*?)</tr>", tab[2], re.S):
            tds = re.findall(r"<td\b[^>]*>(.*?)</td>", tr, re.S)
            if len(tds) == 2 and re.fullmatch(r"\d\d:\d\d", tds[0]):
                evs[-1]["zeilen"].append((tds[0], tds[1].split(" → ")))
            elif len(tds) == 1:
                _sonderzeile(evs[-1], _html.unescape(tds[0]).strip())
    return evs


def _weiche(evs: list[dict], links: str, rechts: str, lang: str) -> bool:
    """#3691: Kopfzeile mit Schwellen-Muster -> Schwellen-Ereignis bzw. Zeile seiner
    Einzel-Karte (True); sonst False, die Zeile bleibt im Ampel-Zweig (kein Rueckfall)."""
    treffer = _ds.zeile(links, rechts, lang)
    if treffer and treffer[0] == "kopf":
        evs.append(treffer[1])
        return True
    return bool(treffer) and _ds.anhaengen(evs[-1] if evs else None, treffer[1], links, rechts)


def _einzel_ampel(evs: list[dict], links: str, rechts: str, lang: str,
                  temp_seite: str | None = None) -> bool:
    """#3944: Einzel-Karte eines Farb-Alarms (EIN Ereignis): ``Label · Einheit`` /
    ``alt ↑|↓ neu``, dann ``Änderung Δ`` / ``farbe → farbe``, dann ``Wo & wann``. Die
    Farbzeile macht die vorige Karte zum Ampel-Ereignis; True = Zeile verbraucht.
    #3954: die Karte "Temp" nimmt die Seite aus dem Alarm-Satz (``temp_seite``)."""
    ev, wort = evs[-1] if evs else None, _ds.WORTE[lang]
    if ev is None:
        return False
    if ev.get("einzel"):
        return links == wort["wo"]
    farben = rechts.split(" → ")
    if not (links.startswith(wort["aenderung"] + " ") and len(farben) == 2
            and set(farben) <= set(_FARBEN[lang])):
        return False
    label, _, einheit = ev["satz"].partition(" · ")
    if label == "Temp" and temp_seite:
        label = temp_seite
    werte = _PFEILWERTE.fullmatch(ev.get("rechts") or " → ".join(ev["paar"]))
    if label not in _LABELS or " · " in einheit or not werte:
        return False
    evs[-1] = {**_ereignis(f"{label} {werte[1]} → {werte[2]}", farben), "einzel": True}
    return True


def _sonderzeile(ev: dict, text: str) -> None:
    if text in _KOPF_STUNDEN:
        ev["kopf"] = True
    elif _NOTIZ.match(text):
        ev["notiz"] = text


def _text_ereignisse(text: str, lang: str) -> list[dict]:
    evs: list[dict] = []
    seite = _temp_seite(text)
    for zeile in (z.strip() for z in text.splitlines()):
        zeile_m, paar = _ZEILE.match(zeile), _PAAR_ENDE.search(zeile)
        if zeile_m and evs:
            evs[-1]["zeilen"].append((zeile_m[1], zeile_m[2].split(" → ")))
        elif evs and (zeile in _KOPF_STUNDEN or _NOTIZ.match(zeile)):
            _sonderzeile(evs[-1], zeile)
        elif ": " in zeile and not zeile_m and _einzel_ampel(evs, *zeile.split(": ", 1), lang,
                                                                   seite):
            continue
        elif paar and not zeile_m and {paar[1], paar[2]} <= set(_FARBEN[lang]):
            evs.append(_ereignis(zeile[:paar.start()], (paar[1], paar[2])))
        elif ": " in zeile and not zeile_m:  # #3691: Schwellen-Aufbau "Kopf: Wert"
            links, rechts = zeile.split(": ", 1)
            if not _weiche(evs, links, rechts, lang) and re.search(r" [↑↓] ", rechts):
                evs.append(_ereignis(links, rechts.split(" → ")))
    return evs


def _metrik(satz: str):
    for teil in satz.split(" · "):
        teil = re.sub(r"^(Entwarnung|All clear) ", "", teil)
        for label in sorted(_LABELS, key=len, reverse=True):
            if teil.startswith((label + " ", label + ":")):
                return label, teil, _LABELS[label]
    return None, satz, None


def _zahl(text: str, lang: str) -> float:
    """Zahl der Kopfzeile; Tausender- und Dezimalzeichen je Sprache (5.000,5 / 5,000.5)."""
    tausend, komma = (".", ",") if lang == "de" else (",", ".")
    return float(text.replace("−", "-").replace(tausend, "").replace(komma, "."))


def _vorlage(konfig: dict, kontext: str) -> str:
    """Vorlage wie ADR-0106: ``ampel.template`` vor ``preset_name`` vor ``profil``;
    ``profil`` hat nur der Orts-Vergleich (ein Trip faellt ohne Vorlage auf
    allgemein, ``aggregation.profile`` zaehlt nicht); unbekannt = allgemein."""
    dc = konfig.get("display_config") or {}
    abo = dc.get("ampel") or {}
    profil = str(konfig.get("profil") or "").strip().lower() if kontext == "vergleich" else ""
    tid = abo.get("template") or dc.get("preset_name") or _PROFIL.get(profil, profil)
    return tid if tid in _GRENZEN else "allgemein"


def _abo_eintrag(konfig: dict, mid: str) -> dict:
    abo = (konfig.get("display_config") or {}).get("ampel") or {}
    return (abo.get("metrics") or {}).get(mid) or {}


def _grenzen(konfig: dict, mid: str, kontext: str):
    """Grenzen der Vorlage (``_vorlage``), Abo-Abweichungen ``metrics[mid].lower/upper``."""
    tid = _vorlage(konfig, kontext)
    unten, oben = _GRENZEN[tid].get(mid, (X, X))
    e = _abo_eintrag(konfig, mid)
    if "lower" in e:  # Abo-Abweichung; null = Seite offen
        unten = tuple((e["lower"] or {}).get(k) for k in ("red", "orange", "yellow"))
    if "upper" in e:
        oben = tuple((e["upper"] or {}).get(k) for k in ("yellow", "orange", "red"))
    return tid, unten, oben


def _bezuege(konfig: dict, kontext: str, werte: tuple, unten, oben,
             puffer: float = 0) -> list[float]:
    """#3944: moegliche Bezugshoehen einer relativen Grenze. Trip: hoechster Wegpunkt je
    Etappe (die Mail nennt die Etappe nicht sicher, eine muss passen; #3948: vorher auf
    den Ortstag der Mail eingegrenzt, ``_etappen_des_tags``). Vergleich: die
    Einstellung traegt nur ``location_ids``, darum jeder Bezug, an dem eine der beiden
    Farben kippt (#3954: auch an Schwelle ± Puffer) -- gemeldet wird nur ein Farbpaar,
    das es bei KEINER Hoehe gibt."""
    if kontext != "vergleich":
        hoehen = [[w["elevation_m"] for w in s.get("waypoints") or []
                   if w.get("elevation_m") is not None] for s in konfig.get("stages") or []]
        return [max(h) for h in hoehen if h]
    kipp = [w - g - q for w in werte for g in (*unten, *oben) if g is not None
            for q in (-puffer, 0, puffer)]
    return [b + d for b in kipp for d in (-0.5, 0, 0.5)]


def _soll_farben(konfig: dict, mid: str, seite: str, kontext: str, werte: tuple, ist: tuple):
    """(Vorlage, Soll-Farbpaar): das Ist, wenn das Produkt es fuer ein Rohwertpaar im
    Rundungsbereich der Anzeige liefert (#3954), sonst das Paar der angezeigten Werte;
    bei relativen Grenzen je moeglichem Bezug (``_bezuege``)."""
    tid, unten, oben = _grenzen(konfig, mid, kontext)
    if mid in _RELATIV:
        grenzen = [tuple(tuple(None if g is None else g + b for g in s) for s in (unten, oben))
                   for b in _bezuege(konfig, kontext, werte, unten, oben, _PUFFER[mid])]
    else:
        grenzen = [(unten, oben)]
    if not grenzen:
        return tid, None
    if any(ist in _moegliche_paare(werte, u, o, seite, mid) for u, o in grenzen):
        return tid, ist
    return tid, _produkt_paar(*werte, *grenzen[0], seite, mid)


def _schwellen(unten, oben, seite: str) -> dict:
    """Rang (1 gelb .. 3 rot) -> Schwelle einer Seite; ``unten`` steht rot/orange/gelb."""
    folge = oben if seite == "oben" else unten[::-1]
    return {r: float(g) for r, g in enumerate(folge, start=1) if g is not None}


def _roh_rang(wert: float, tab: dict, seite: str) -> int:
    """Rohrang ohne Puffer: oben ``>=``, unten ``<`` (``severity_from_thresholds``)."""
    return max((r for r, s in tab.items() if (wert >= s if seite == "oben" else wert < s)),
               default=0)


def _puffer(tab: dict, mid: str) -> dict:
    """Wirksamer Puffer je Rang: hoechstens die Haelfte des kleinsten Schwellenabstands."""
    p = _PUFFER.get(mid, 0)
    return {r: min([p] + [abs(s - v) / 2 for q, v in tab.items() if q != r])
            for r, s in tab.items()}


def _rang_hyst(wert: float, tab: dict, seite: str, mid: str, ref: int) -> int:
    """Rang des Neuwerts relativ zum Bezugsrang wie ``ampel_alarm._rang_hyst``: hoeher
    erst jenseits Schwelle + Puffer, beim Rueckgang haelt jede Stufe bis Schwelle − Puffer
    ("unten" gespiegelt)."""
    roh = _roh_rang(wert, tab, seite)
    if _PUFFER.get(mid, 0) <= 0 or roh == ref:
        return roh
    oben, pu = seite == "oben", _puffer(tab, mid)
    if roh > ref:
        stufen = [r for r in range(roh, ref, -1) if r in tab
                  and (wert >= tab[r] + pu[r] if oben else wert <= tab[r] - pu[r])]
        return stufen[0] if stufen else ref
    stufen = [r for r in range(ref, roh, -1) if r in tab
              and (wert >= tab[r] - pu[r] if oben else wert <= tab[r] + pu[r])]
    return stufen[0] if stufen else roh


def _produkt_paar(ref: float, neu: float, unten, oben, seite: str, mid: str) -> tuple:
    """Farbpaar wie ``ampel_alarm._bewertung``. Seite "beide": jede Seite mit Grenzen
    eigens; "bis" von der schlechteren (Farbe, Bezugsfarbe, Verschlechterung), "von" von
    der Seite mit der schaerfsten Bezugsfarbe."""
    seiten = []
    for s in ("oben", "unten") if seite == "beide" else (seite,):
        tab = _schwellen(unten, oben, s)
        if tab or seite != "beide":
            rang_ref = _roh_rang(ref, tab, s)
            seiten.append((_rang_hyst(neu, tab, s, mid, rang_ref), rang_ref,
                           ref - neu if s == "unten" else neu - ref))
    if not seiten:
        return "green", "green"
    bis = max(range(len(seiten)), key=lambda i: seiten[i])
    von = max(range(len(seiten)), key=lambda i: (seiten[i][1], i == bis))
    return _FOLGE[seiten[von][1]], _FOLGE[seiten[bis][0]]


def _kandidaten(d: float, mid: str, unten, oben) -> list[float]:
    """Rohwerte, die als ``d`` angezeigt werden: Enden des Rundungsbereichs (± halbe letzte
    Stelle) und darin die Knickstellen Schwelle, Schwelle ± Puffer, je ± eps."""
    halb = 0.5 * 10 ** -_STELLEN.get(mid, 0)
    eps = halb / 1000
    knicke = {d - halb, d, d + halb}
    for s in ("oben", "unten"):
        tab = _schwellen(unten, oben, s)
        pu = _puffer(tab, mid)
        knicke |= {k + e for r, g in tab.items() for k in (g - pu[r], g, g + pu[r])
                   for e in (-eps, 0, eps)}
    return [k for k in knicke if d - halb <= k <= d + halb]


def _moegliche_paare(werte: tuple, unten, oben, seite: str, mid: str) -> set:
    refs, neus = (_kandidaten(w, mid, unten, oben) for w in werte)
    return {_produkt_paar(r, n, unten, oben, seite, mid) for r in refs for n in neus}


def _ampel_fehler(ev: dict, label: str, teil: str, mid: str, seite: str, konfig: dict,
                  kontext: str, lang: str):
    if seite == "stufe":
        return []  # Gewitter: Stufe statt Grenze (Known Limitation)
    werte = _WERTE.search(teil)
    if not werte:
        return [f"{label}: Kopfzeile ohne Werte 'alt → neu': {teil!r}"]
    if mid in _RELATIV and not all(_EINHEIT_M.match(teil, werte.end(i)) for i in (1, 2)):
        return [f"{label}: Kopfzeile ohne Einheit m bei Wert {werte[1]} → {werte[2]}: {teil!r}"]
    worte = {v: k for k, v in _FARBEN[lang].items()}
    ist = tuple(_FARBEN[lang].get(w) for w in ev["paar"])
    tid, soll = _soll_farben(
        konfig, mid, seite, kontext, tuple(_zahl(w, lang) for w in werte.groups()), ist)
    if soll is None:
        return [f"{label}: Ereignis zu {mid}, aber keine Etappe der Einstellung hat eine Höhe"]
    fehler = []
    if ist != soll:
        fehler.append(f"{label}: Kopfzeilen-Ampel bei Wert {werte[1]} → {werte[2]}: Ist-Farbe "
                      f"{' → '.join(ev['paar'])}, Soll-Farbe {worte[soll[0]]} → {worte[soll[1]]} "
                      f"(Vorlage {tid})")
    satz = _SATZFARBEN.search(teil)
    if satz and (satz[1] or satz[3], satz[2] or satz[3]) != ev["paar"]:
        fehler.append(f"{label}: Farbwörter im Satz passen nicht zum Farbpaar {' → '.join(ev['paar'])}")
    return fehler


def _alarm_ab(konfig: dict, mid: str, kontext: str):
    """(Vorlage, "Alarm ab"): Abo-Eintrag ``ampel.metrics[mid].alarm_ab`` vor Vorlage."""
    tid = _vorlage(konfig, kontext)
    vorlage = "never" if {("*", mid), (tid, mid)} & _ALARM_AB_NIE else "orange"
    return tid, _abo_eintrag(konfig, mid).get("alarm_ab") or vorlage


def _trip_eintraege(konfig: dict) -> list[dict]:
    """Grundauswahl ``display_config.metrics`` als Eintraege; ohne Liste der
    Standard des Ladepfads (``_TRIP_STANDARD`` bzw. ``_TRIP_OHNE_DC``). Ein Altbestand mit
    ``weather_config`` statt ``display_config`` ist nicht nachgebildet (bekannte Grenze).
    #3954: Eintraege ohne gueltige ``metric_id`` verwirft der Lader
    (``_gueltige_metrik_eintraege``); bleibt keiner, ist die Liste leer (alles aktiv)."""
    dc = konfig.get("display_config")
    if "display_config" not in konfig or (isinstance(dc, dict) and set(dc) == {"placements"}
                                          and isinstance(dc["placements"], dict)):
        profil = str((konfig.get("aggregation") or {}).get("profile") or "")
        return [{"metric_id": m} for m in _TRIP_OHNE_DC.get(profil, _TRIP_OHNE_DC["allgemein"])]
    roh = (konfig["display_config"] or {}).get("metrics") or []
    if not roh:
        # Der Registerstandard bekommt keine abgeleitete Nacht (#3945, gemessen am Ladepfad).
        return [{"metric_id": m} for m in _TRIP_STANDARD] + [
            {"metric_id": "temperature_night", "enabled": False}]
    eintraege = [m if isinstance(m, dict) else {"metric_id": m} for m in roh
                 if isinstance(m, (dict, str))]
    return [m for m in eintraege if isinstance(m.get("metric_id"), str) and m["metric_id"]]


def _trip_aktiv(konfig: dict, mid: str, seite: str) -> bool:
    eintraege = _trip_eintraege(konfig)
    if not eintraege:
        return True  # nur ungueltige Eintraege: der Lader laedt eine leere Liste (#3954)

    def an(cid: str):
        e = next((m for m in eintraege if m.get("metric_id") == cid), None)
        return e is not None and bool(e.get("enabled", True))
    if seite == "unten" and mid == "temperature" and any(
            m.get("metric_id") == "temperature_cold" and not m.get("enabled", True) for m in eintraege):
        return False  # verbindlich abgewaehlt (nicht waehlbare Richtungs-ID)
    if mid == "temperature_night" and all(m.get("metric_id") != mid for m in eintraege):
        # Der Ladepfad leitet die Nacht ab: an, wenn ein Temperatur-Eintrag an ist (#3954).
        return any(m.get("metric_id") == "temperature" and bool(m.get("enabled", True))
                   for m in eintraege)
    return any(an(cid) for cid in _TRIP_AKTIV[(mid, seite)])


def _trip_quelle(konfig: dict) -> bool:
    """Alarmquelle des Trips offen: Ampel-Abo, Preset, aktive Regel oder
    ``report_config`` vorhanden mit ``alert_on_changes`` nicht aus (ohne
    ``report_config`` ueberspringt der Versandpfad den Trip, #3625 F020)."""
    dc = konfig.get("display_config") or {}
    rc = konfig.get("report_config")
    return (dc.get("ampel") is not None or dc.get("alert_preset") not in (None, "", "deaktiviert")
            or any(r.get("enabled") for r in konfig.get("alert_rules") or [])
            or (isinstance(rc, dict) and bool(rc.get("alert_on_changes", True))))


def _orte_aktiv(konfig: dict, mid: str, seite: str) -> bool:
    auswahl = (konfig.get("display_config") or {}).get("active_metrics")
    if not isinstance(auswahl, list):
        return True  # nie eingestellt: jede alarmfaehige Groesse
    schluessel, agg = _ORTE_AKTIV[(mid, seite)]
    return any(m == schluessel or (isinstance(m, dict) and m.get("metric_id") == mid
                                   and m.get("aggregation") == agg) for m in auswahl)


def _regel_fehler(label: str, mid: str, seite: str, konfig: dict, kontext: str):
    """Ereignis nur zu alarmfaehiger Metrik (gemessen am Versandpfad, #3625 F011):
    "Alarm ab" nicht nie UND Metrik in der Grundauswahl (Trip zusaetzlich offene
    Alarmquelle). ``alert_rules`` waehlen keine Ampel-Metrik."""
    if kontext == "vergleich" and (mid, seite) not in _ORTE_AKTIV:
        return [f"{label}: Ereignis zu {mid}, aber die Größe gibt es im Orts-Vergleich nicht"]
    tid, ab = _alarm_ab(konfig, mid, kontext)
    if ab == "never":
        return [f"{label}: Ereignis zu {mid}, aber 'Alarm ab' steht auf nie (Vorlage {tid})"]
    if kontext == "vergleich":
        aktiv = _orte_aktiv(konfig, mid, seite)
    else:
        aktiv = _trip_quelle(konfig) and _trip_aktiv(konfig, mid, seite)
    return [] if aktiv else [f"{label}: Ereignis zu {mid} ohne aktive Alarmquelle in der Einstellung"]


def _minuten(hhmm: str) -> int:
    return int(hhmm[:2]) * 60 + int(hhmm[3:])


def _unordnung(zeiten: list[str]) -> bool:
    """#3954: keine Doppelten, hoechstens ein Ruecksprung, und der nur ueber Mitternacht
    (zurueck um mindestens 12 h, danach bleibt die Reihe vor der ersten Zeit)."""
    m = [_minuten(z) for z in zeiten]
    rueck = [i for i in range(1, len(m)) if m[i] < m[i - 1]]
    if len(set(m)) != len(m) or len(rueck) > 1:
        return True
    return bool(rueck) and (m[rueck[0] - 1] - m[rueck[0]] < 720 or m[-1] >= m[0])


def _struktur_fehler(ev: dict, label: str):
    zeiten = [z for z, _ in ev["zeilen"]]
    schritte = {(_minuten(b) - _minuten(a)) % 1440 for a, b in zip(zeiten, zeiten[1:])}
    fehler = []
    if len(zeiten) > MAX_ZEILEN:
        fehler.append(f"{label}: {len(zeiten)} Stundenzeilen, höchstens {MAX_ZEILEN}")
    if _unordnung(zeiten):
        fehler.append(f"{label}: Stundenzeilen nicht zeitlich aufsteigend ({', '.join(zeiten)})")
    if ev["notiz"] is None and len(zeiten) == MAX_ZEILEN and len(schritte) > 1:
        fehler.append(f"{label}: Kappungs-Hinweiszeile fehlt (gekappte Zeilen {zeiten[0]}–{zeiten[-1]})")
    if ev["notiz"] is not None and len(zeiten) != MAX_ZEILEN:
        fehler.append(f"{label}: Hinweiszeile {ev['notiz']!r} ohne Kappung auf {MAX_ZEILEN} Zeilen")
    vorher = any(len(teile) == 2 for _, teile in ev["zeilen"])
    if ev["kopf"] != vorher:
        fehler.append(f"{label}: Überschrift 'Stunden (vorher → jetzt)' "
                      + ("fehlt trotz Vorher-Wert" if vorher else "ohne Vorher-Wert"))
    return fehler


def _im_briefing(m: dict) -> bool:
    """Grundauswahl: an fuer Morgen oder Abend (``morning_enabled``/
    ``evening_enabled`` vor ``enabled``; ``enabled: null`` = aus, gemessen Fix-Loop 2)."""
    an = bool(m.get("enabled", True))
    return any(an if m.get(k) is None else m.get(k) is True
               for k in ("morning_enabled", "evening_enabled"))


def _einfach_trip(konfig: dict, mid: str) -> bool:
    """Einfach an der E-Mail-Stelle, wie der Versandpfad (``_alert_format_modes``,
    #3122/#3237): nur Groessen mit zwei Formen dort, nur in der Grundauswahl
    (``_trip_eintraege``). Mit Tabelle ``placements`` gilt die E-Mail-Zelle der
    Zeile (Zeile fehlt oder anderer Wert = Roh); ohne Tabelle der Eintrag:
    ``format_mode`` vor ``use_friendly_format=False``, ohne Angabe Einfach, auch ein
    unbekannter ``format_mode`` (gemessen #3625 F017). Gewitter (``_STUFE``): jeder
    Zellenwert ausser Roh, auch eine fehlende Zeile, ist der Punkt. Das Format gilt
    je Metrik, nicht je Briefing (Morgen/Abend)."""
    if mid not in _ZWEI_FORMEN | {_STUFE}:
        return False
    dc = konfig.get("display_config") or {}
    eintraege = _trip_eintraege(konfig)
    eintrag = next((m for m in eintraege if m.get("metric_id") == mid and _im_briefing(m)), None)
    if eintrag is None:
        return False
    rows = (dc.get("placements") or {}).get("rows")
    if isinstance(rows, list):
        row = next((r for r in rows if r.get("metric_id") == mid), {})
        zelle = (row.get("formats") or {}).get("email")
        return zelle != "raw" if mid == _STUFE else zelle == "simplified"
    if eintrag.get("format_mode") is not None:
        return eintrag["format_mode"] != "raw"
    return eintrag.get("use_friendly_format", True) is not False


def _soll_form(konfig: dict, mid: str, kontext: str, html: bool) -> str:
    if mid == _STUFE:
        return "punkt" if html and kontext == "trip" and _einfach_trip(konfig, mid) else "wort"
    if kontext == "vergleich":
        return "zahl"  # Orte-Alarm heute immer Roh ohne Punkt (#3260 AC-2.3 offen)
    if _einfach_trip(konfig, mid):
        return "punkt" if html else "wort"
    return "zahl"


def _ist_form(teil: str, html: bool) -> str:
    text = re.sub(r"<[^>]+>", "", teil).strip()
    zahl = bool(_ZAHL.fullmatch(text))
    if html and "<span" in teil:
        return "zahl+punkt" if zahl else ("punkt" if not text else "wort")
    return "zahl" if zahl else "wort"


def _form_fehler(ev: dict, label: str, mid: str, konfig: dict, kontext: str, html: bool):
    if mid in _OHNE_STUNDE and ev["zeilen"]:
        return [f"{label}: Stundenzeile {ev['zeilen'][0][0]} bei einer Größe ohne Tagesverlauf"]
    soll = _soll_form(konfig, mid, kontext, html)
    for zeit, teile in ev["zeilen"]:
        if mid in _RELATIV:  # #3944: Toenung ist kein Ampelpunkt
            teile = [_GETOENT.sub(r"\1", t) for t in teile]
        ist = next((f for f in (_ist_form(t, html) for t in teile) if f != soll), None)
        if ist:
            return [f"{label}: Stundenzeile {zeit} zeigt {_FORMNAME[ist]}, Soll-Form {_FORMNAME[soll]}"]
    return []


def _pruefe(ev: dict, konfig: dict, kontext: str, lang: str, html: bool,
            orte: frozenset = frozenset()) -> list[str]:
    if ev.get("schwelle"):  # #3691: Schwellen-Zweig, Struktur der Stundenzeilen wie Ampel
        return (_ds.pruefe(ev, konfig, kontext, lang, orte)
                + _struktur_fehler(ev, ev["label"]))
    label, teil, eintrag = _metrik(ev["satz"])
    if eintrag is None:
        return [f"Kopfzeile ohne bekannte Metrik: {ev['satz']!r}"]
    mid, seite = eintrag
    return (_regel_fehler(label, mid, seite, konfig, kontext) + _struktur_fehler(ev, label)
            + _ampel_fehler(ev, label, teil, mid, seite, konfig, kontext, lang)
            + _form_fehler(ev, label, mid, konfig, kontext, html))


def _kern(ev: dict) -> tuple:
    if ev.get("schwelle"):
        return _ds.kern(ev)
    return ev["satz"], tuple(ev["paar"]), tuple(z for z, _ in ev["zeilen"])


def _quellen(teile: dict, betreff: str) -> list[tuple[str, str]]:
    """Betreff, HTML (ohne Tags) und Text fuer die Kopfzaehlungen."""
    return [("Betreff", betreff),
            ("HTML", _html.unescape(re.sub(r"<[^>]+>", " ", teile.get("text/html", "")))),
            ("Text", teile.get("text/plain", ""))]


def _abgleich(gelesen: dict, teile: dict, betreff: str) -> list[str]:
    """HTML und Text tragen dieselben Ereignisse (Satz, Farbpaar, Stunden); die
    Kopfzaehlung "N Aenderungen" nennt genau ihre Zahl, "N ueber Schwelle"
    hoechstens sie -- in Betreff, HTML und Text (#3625 F001)."""
    html, text = gelesen["HTML"], gelesen["Text"]
    fehler = []
    for i in range(max(len(html), len(text))):
        h, t = (evs[i] if i < len(evs) else None for evs in (html, text))
        if h is None or t is None or _kern(h) != _kern(t):
            fehler.append(f"HTML und Text weichen ab bei Ereignis {i + 1}: HTML "
                          f"{h and h['satz']!r}, Text {t and t['satz']!r}")
            break
    for (art, inhalt), n in zip(_quellen(teile, betreff), (len(html), len(html), len(text))):
        for m in _ANZAHL_ALLE.finditer(inhalt):
            if int(m[1]) != n:
                fehler.append(f"{art}: Kopfzählung {m[0]!r}, aber {n} Ereignisse")
        for m in _ANZAHL_TEIL.finditer(inhalt):
            if int(m[1]) > n:
                fehler.append(f"{art}: Kopfzählung {m[0]!r}, aber nur {n} Ereignisse")
    return fehler


def _etappen_des_tags(konfig: dict, datum) -> dict:
    """#3948: nur die Etappe(n) am Ortstag der Mail (UTC-Tag des Date-Headers, ab 21:00 UTC
    auch der Folgetag fuer Zonen oestlich von UTC), wie das Produkt mit der Etappe des
    Ortstags rechnet. Keine Etappe an diesem Tag oder Datum unlesbar: Einstellung unveraendert."""
    try:
        zeit = email.utils.parsedate_to_datetime(str(datum)).astimezone(datetime.timezone.utc)
    except (TypeError, ValueError, IndexError):
        return konfig
    tage = {zeit.date().isoformat()}
    if zeit.hour >= 21:
        tage.add((zeit.date() + datetime.timedelta(days=1)).isoformat())
    heute = [s for s in konfig.get("stages") or [] if str(s.get("date") or "")[:10] in tage]
    return {**konfig, "stages": heute} if heute else konfig


def validate_message(msg: Message, konfig: dict, kontext: str | None = None):
    """(ok, Fehler, Sprache). Fremder Mailtyp ist nie Bestehen (#1282)."""
    typ = msg.get("X-GZ-Mail-Type")
    if typ != MAIL_TYP:
        return False, [f"Keine {MAIL_TYP}-Mail geprüft (X-GZ-Mail-Type={typ!r}) — No-Op ist "
                       "kein Bestehen"], None
    try:
        lang, _hinweise = _ml().mail_lang(msg)
    except ValueError as exc:
        return False, [f"SPRACHE: {exc}"], None
    if kontext is None:
        kontext = "trip" if _TRIP_BETREFF.match(_e2e_paths.betreff_text(msg)) else "vergleich"
    if kontext == "trip":
        konfig = _etappen_des_tags(konfig, msg.get("Date"))
    teile, fehler, gelesen = _teile(msg), [], {}
    betreff = _e2e_paths.betreff_text(msg)
    orte = frozenset(_ds.orte(betreff, teile.get("text/plain", "")))
    for art, typ_, lesen in (("HTML", "text/html", _html_ereignisse),
                             ("Text", "text/plain", _text_ereignisse)):
        evs = gelesen[art] = lesen(teile.get(typ_, ""), lang)
        if not evs:
            fehler.append(f"{art}: kein Ereignis gefunden")
        for ev in evs:
            fehler += [f"{art}: {f}" for f in _pruefe(ev, konfig, kontext, lang, art == "HTML", orte)]
    fehler += _abgleich(gelesen, teile, betreff)
    if any(ev.get("schwelle") for ev in gelesen["HTML"]):  # #3691 Kernpruefung 8
        fehler += _ds.zaehl_fehler(_quellen(teile, betreff), sum(map(_ds.ueber, gelesen["HTML"])),
                                   len(gelesen["HTML"]))
    return not fehler, fehler, lang


def _write_validation_log(success: bool, errors: list, warnings: list | None = None,
                          lang: str | None = None) -> None:
    """YAML-Log ``*_deviation_alert_validation.yaml`` im shared-repo (fail-soft)."""
    try:
        from datetime import datetime
        import tempfile

        hooks_dir = Path(__file__).resolve().parent
        try:
            shared = _e2e_paths.shared_repo_dir(cwd=hooks_dir)
        except Exception:
            shared = None
        log_dir = _validator_log.log_dir_override() or ((shared or hooks_dir.parent.parent) / ".claude" / "workflows" / "_log")
        log_dir.mkdir(parents=True, exist_ok=True)
        workflow_id = os.environ.get("OPENSPEC_ACTIVE_WORKFLOW", "unknown")
        q = lambda s: "'" + str(s).replace("'", "''") + "'"  # noqa: E731
        lines = ["validator: deviation_alert_mail_validator",
                 f"validated_at: '{datetime.utcnow().isoformat()}'", f"workflow_id: {q(workflow_id)}",
                 f"passed: {str(success).lower()}", f"lang: {q(lang) if lang else 'null'}",
                 f"error_count: {len(errors)}", "errors:" if errors else "errors: []",
                 *(f"  - {q(e)}" for e in errors), "warnings:" if warnings else "warnings: []",
                 *(f"  - {q(w)}" for w in warnings or [])]
        fd, tmp = tempfile.mkstemp(dir=str(log_dir), suffix=".tmp")
        with os.fdopen(fd, "w") as f:
            f.write("\n".join(lines) + "\n")
        _validator_log.place_exclusively(tmp, log_dir, workflow_id, "deviation_alert_validation")
    except Exception:
        pass  # fail-soft


def _message_matches(headers, lang="de", to_contains=None, subject_contains=None) -> bool:
    return (headers.get("X-GZ-Mail-Type") == MAIL_TYP
            and _e2e_paths.mail_waehlbar(headers, lang, to_contains)
            and _e2e_paths.betreff_enthaelt(headers, subject_contains))


class KeineAlarmMail(ValueError):
    """Postfach ohne deviation-alert-Mail (nichts aus Vertrauensgruenden verworfen): Exit 1."""


def fetch_latest_message(max_scan: int = 50, lang: str = "de", to_contains=None, imap=None,
                         subject_contains=None, vertrauen=None, max_age_minutes=None,
                         ignore_mail_age_reason=None) -> Message:
    """Neueste passende deviation-alert-Mail des Test-Postfachs; nur vom
    Dienst-Absender (``_mail_trust``) und frisch (INTERNALDATE). ``imap`` = Naht."""
    _e2e_paths.betreff_fragment_pruefen(subject_contains)
    _mail_trust.alter_pruefen_argumente(max_age_minutes, ignore_mail_age_reason)
    eigene = imap is None
    if eigene:
        imap = _open_test_imap()
        if vertrauen is None:  # echter Postfach-Weg: Absender-/DKIM-Pruefung immer an (F019)
            vertrauen = _mail_trust.aus_konfiguration()
    verworfen: list = []
    try:
        imap.select("INBOX")
        ids = imap.search(None, "ALL")[1][0].split()
        if not ids:
            raise KeineAlarmMail("Keine E-Mails gefunden")
        for mid in reversed(ids[-max_scan:]):
            hdr = imap.fetch(mid, _mail_trust.ALTER_FETCH)[1]
            headers = email.message_from_bytes(hdr[0][1])
            if not _message_matches(headers, lang, to_contains, subject_contains):
                continue
            grund = _mail_trust.fehler(headers, vertrauen) if vertrauen is not None else None
            if grund:
                verworfen.append(grund)
                continue
            _mail_trust.alter_erzwingen(hdr, _e2e_paths.betreff_text(headers),
                                        max_age_minutes, ignore_mail_age_reason)
            return email.message_from_bytes(imap.fetch(mid, "(RFC822)")[1][0][1])
        fehler = KeineAlarmMail if not verworfen else ValueError
        raise fehler(f"Keine passende {MAIL_TYP}-Mail gefunden (lang={lang!r}, to_contains="
                     f"{to_contains!r}, subject_contains={subject_contains!r})"
                     + _mail_trust.hinweis(verworfen))
    finally:
        if eigene:
            try:
                imap.close()
                imap.logout()
            except Exception:
                pass


def _open_test_imap():
    """Angemeldete Verbindung zum Test-Postfach (GZ_TEST_IMAP_* zuerst, #972)."""
    import imaplib
    src_dir = Path(__file__).resolve().parents[2] / "src"
    if str(src_dir) not in sys.path:
        sys.path.insert(0, str(src_dir))
    from app.config import Settings

    s = Settings()
    user = s.test_imap_user or s.imap_user or s.smtp_user
    passwort = s.test_imap_pass or s.imap_pass or s.smtp_pass
    if not user or not passwort:
        raise ValueError("IMAP nicht konfiguriert (GZ_TEST_IMAP_USER/GZ_IMAP_USER)")
    imap = imaplib.IMAP4_SSL(s.imap_host or s.smtp_host, s.imap_port)
    imap.login(user, passwort)
    return imap


def _laden(args, imap=None):
    """(Konfiguration, Mail); jeder Fehler hier ist Exit 2. ``imap`` = Naht."""
    konfig = json.loads(Path(args.konfig).read_text(encoding="utf-8"))
    if not isinstance(konfig, dict):
        raise ValueError(f"--konfig {args.konfig}: kein JSON-Objekt")
    if args.eml:
        return konfig, email.message_from_bytes(Path(args.eml).read_bytes())
    return konfig, fetch_latest_message(
        lang=args.lang or "de", to_contains=args.to_contains, imap=imap,
        subject_contains=args.subject_contains, max_age_minutes=args.max_age_minutes,
        ignore_mail_age_reason=args.ignore_mail_age)


def main() -> None:
    import argparse

    parser = argparse.ArgumentParser(description=__doc__.strip().splitlines()[0])
    parser.add_argument("--eml", metavar="PFAD", default=None, help="Mail aus .eml statt IMAP")
    parser.add_argument("--konfig", required=True, help="Trip- bzw. Vergleichs-JSON des Nutzers")
    parser.add_argument("--kontext", choices=("trip", "vergleich"), default=None,
                        help="Trip oder Orts-Vergleich (Standard: aus dem Betreff)")
    parser.add_argument("--subject-contains", default=None)
    _e2e_paths.sprach_argumente(parser)
    _mail_trust.alter_argumente(parser)
    args = parser.parse_args()
    print("ABWEICHUNGS-ALARM-MAIL-VALIDATOR -- #3625")
    try:
        konfig, msg = _laden(args)
        ok, fehler, lang = validate_message(msg, konfig, args.kontext)
        if args.eml:
            auswahl = _e2e_paths.eml_auswahl_fehler(msg, args.lang, args.to_contains,
                                                   args.subject_contains)
            ok, fehler = ok and not auswahl, auswahl + fehler
    except KeineAlarmMail as exc:
        meldung = f"keine Abweichungs-Alarm-Mail geprüft: {exc}"
        print(f"  KEIN BESTEHEN: {meldung}")
        _write_validation_log(False, [meldung])
        sys.exit(1)
    except Exception as exc:
        print(f"  TECHNISCHER FEHLER: {exc}")
        _write_validation_log(False, [str(exc)])
        sys.exit(2)
    _write_validation_log(ok, fehler, lang=lang)
    if ok:
        print("OK E2E bestanden: Abweichungs-Alarm-Mail entspricht der Einstellung.")
        sys.exit(0)
    print("SPEC-VERLETZUNGEN GEFUNDEN:")
    for f in fehler:
        print(f"  - {f}", file=sys.stderr)
    sys.exit(1)


if __name__ == "__main__":
    main()
