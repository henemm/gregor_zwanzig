#!/usr/bin/env python3
"""Schwellen-Aufbau der Abweichungs-Alarm-Mail -- Issue #3691 (Epic #3585, Paket #3692).

Teil des Pruefers ``deviation_alert_mail_validator.py``: erkennt Schwellen-Ereignisse
(Aenderung gegen Alarm-Schwelle, ohne Ampel-Art) und prueft sie hart. Aufbauformen:

- Einzel-Karte (ein Ereignis): ``Label · Einheit`` / ``alt ↑|↓ neu``;
  ``Änderung Δ`` / ``über|unter Alarm-Schwelle S ✗|✓``; ``Wo & wann`` / ``…``.
- Mehrfach ueber Schwelle: ``[Ort · ]Label[ · wo] · Änderung Δ · Schwelle S`` /
  ``alt ↑|↓ neu [Einheit] über``.
- Mehrfach unter Schwelle: ``[Ort · ]Label[ · wo] · unter Schwelle`` / ``alt → neu [Einheit]``.

Text-Teil: ``Kopf: Wert`` je Zeile (Trennung am ersten ``": "``). Das Soll (Wortlaute
DE/EN, Einheiten, Stufenwoerter, Alarm-Metriken, Rueckfall Boeen 50) steht von Hand in
diesem Modul (T6, ADR-0127): kein Import aus ``src/``.
"""
from __future__ import annotations

import re

# Kopfzeilen-Label (de/en, Kurzformen des Renderers) -> Metrik.
LABELS = {"Böen": "gust", "Gusts": "gust", "Niedersch": "precipitation", "Precip": "precipitation",
          "Niederschlag": "precipitation", "Precipitation": "precipitation",
          "Gewitter": "thunder", "Thunder": "thunder", "Nullgradgrenze": "freezing_level",
          "Freezing lvl": "freezing_level", "Temp": "temperature", "Wind": "wind", "CAPE": "cape",
          "Sicht": "visibility", "Visib": "visibility", "Neuschnee": "fresh_snow",
          "Fresh snow": "fresh_snow"}
# Einheit am Wert je Metrik; Gewitter zeigt Stufenwoerter ohne Einheit.
EINHEIT = {"gust": "km/h", "wind": "km/h", "precipitation": "mm", "thunder": "",
           "freezing_level": "m", "temperature": "°C", "cape": "J/kg", "visibility": "m",
           "fresh_snow": "cm"}
STUFEN = {"de": ("kein", "leicht", "mittel", "hoch"), "en": ("none", "light", "medium", "high")}
WORTE = {"de": {"aenderung": "Änderung", "schwelle": "Schwelle", "unter": "unter Schwelle",
                "ueber_wort": "über", "unter_wort": "unter", "karte": "Alarm-Schwelle",
                "wo": "Wo & wann", "stufe": ("Stufe", "Stufen")},
         "en": {"aenderung": "Change", "schwelle": "Threshold", "unter": "below threshold",
                "ueber_wort": "above", "unter_wort": "below", "karte": "alert threshold",
                "wo": "Where & when", "stufe": ("level", "levels")}}
MARK = {True: "✗", False: "✓"}  # ueber Schwelle = ✗, unter = ✓
# Alarm-Regel ``metric`` bzw. ``metric_alert_levels``-Schluessel -> Metrik der Kopfzeile.
REGEL = {"wind_gust": "gust", "precipitation_sum": "precipitation",
         "precipitation_change": "precipitation", "thunder_level": "thunder",
         "freezing_level": "freezing_level", "snow_line": "freezing_level",
         "temperature_min": "temperature", "temperature_max": "temperature",
         "temperature_change": "temperature", "wind_change": "wind", "fresh_snow": "fresh_snow",
         "cape": "cape", "visibility": "visibility"}
# Vergleich: fehlender Level-Eintrag gilt als "standard", "off" schaltet ab.
STANDARD_LEVELS = tuple(k for k in REGEL if k != "snow_line")
RUECKFALL = ("gust", 50.0)  # Trip ohne aktive Regel: nur Boeen, Schwelle 50
# Vergleich ``active_metrics``: Summary-Schluessel je Metrik (oder {metric_id: Metrik}).
AKTIV = {"gust": ("gust_max_kmh",), "precipitation": ("precip_sum_mm",),
         "thunder": ("thunder_level_max",), "temperature": ("temp_min_c", "temp_max_c"),
         "wind": ("wind_max_kmh",), "fresh_snow": ("snow_new_sum_cm",),
         "visibility": ("visibility_min_m",), "freezing_level": ("freezing_level_m",),
         "cape": ("cape_max_jkg",)}
_PFEIL = re.compile(r"^(.+?) ([↑↓→]) (.+)$")
_ZAHL = re.compile(r"[−-]?\d+(?:[.,]\d+)*")
_UEBER_ZAHL = re.compile(r"(?<![\d.,])(\d+) (?:über Schwelle|over threshold)\b")
_WERTE_ZAHL = re.compile(r"(?<![\d.,])(\d+) (?:Werte über der Alarm-Schwelle"
                         r"|values above the alert threshold)\b")


def zahl(roh: str, lang: str):
    if not _ZAHL.fullmatch(roh):
        return None
    tausend, komma = (".", ",") if lang == "de" else (",", ".")
    return float(roh.replace("−", "-").replace(tausend, "").replace(komma, "."))


def fmt(wert: float, lang: str) -> str:
    """Zahl wie der Renderer: Tausender- und Dezimalzeichen je Sprache."""
    text = f"{wert:,.0f}" if float(wert).is_integer() else f"{wert:,.1f}"
    return text.translate(str.maketrans(",.", ".,")) if lang == "de" else text


def _wert(text: str, mid: str, lang: str) -> tuple:
    """'40 km/h' -> (40.0, 'km/h', '40'); Gewitter 'mittel' -> (2.0, '', 'mittel')."""
    roh, _, einheit = text.strip().partition(" ")
    if mid == "thunder" and roh in STUFEN[lang]:
        return float(STUFEN[lang].index(roh)), einheit, roh
    return zahl(roh, lang), einheit, roh


def _werte(rechts: str, mid: str, lang: str, mit_urteil: bool):
    w, urteil = WORTE[lang], None
    if mit_urteil:
        rest, _, wort = rechts.rpartition(" ")
        if wort not in (w["ueber_wort"], w["unter_wort"]):
            return None
        rechts, urteil = rest, wort == w["ueber_wort"]
    m = _PFEIL.match(rechts)
    if not m:
        return None
    alt, neu = _wert(m[1], mid, lang), _wert(m[3], mid, lang)
    if alt[0] is None or neu[0] is None:
        return None
    return {"alt": alt, "pfeil": m[2], "neu": neu, "urteil": urteil}


def _ereignis(links: str, rechts: str, **felder) -> dict:
    return {"schwelle": True, "satz": links, "rechts": rechts, "paar": (), "kopf": False,
            "zeilen": [], "notiz": None, "karte": {}, "ort": None, "delta": None,
            "schwellwert": None, "mark": None, **felder}


def _mehrfach(links: str, rechts: str, lang: str):
    w, teile = WORTE[lang], links.split(" · ")
    if teile[0] in LABELS:
        ort, rest = None, teile
    elif len(teile) > 1 and teile[1] in LABELS:
        ort, rest = teile[0], teile[1:]
    else:
        return None
    mid, delta, schwelle = LABELS[rest[0]], None, None
    if len(rest) >= 2 and rest[-1] == w["unter"]:
        form = "unter"
    elif (len(rest) >= 3 and rest[-2].startswith(w["aenderung"] + " ")
          and rest[-1].startswith(w["schwelle"] + " ")):
        form = "ueber"
        delta = _wert(rest[-2][len(w["aenderung"]) + 1:], mid, lang)
        schwelle = _wert(rest[-1][len(w["schwelle"]) + 1:], mid, lang)
    else:
        return None
    werte = _werte(rechts, mid, lang, mit_urteil=form == "ueber")
    if werte is None:
        return None
    return _ereignis(links, rechts, form=form, ort=ort, label=rest[0], mid=mid,
                     delta=delta, schwellwert=schwelle, **werte)


def _einzel(links: str, rechts: str, lang: str):
    teile = links.split(" · ")
    if len(teile) != 2 or teile[0] not in LABELS:
        return None
    mid = LABELS[teile[0]]
    werte = _werte(rechts, mid, lang, mit_urteil=False)
    if werte is None:
        return None
    return _ereignis(links, rechts, form="einzel", label=teile[0], mid=mid,
                     kopf_einheit=teile[1], **werte)


def _karten_muster(lang: str) -> re.Pattern:
    return re.compile(rf"(\S+) {re.escape(WORTE[lang]['karte'])} (.+) ([✓✗])")


def zeile(links: str, rechts: str, lang: str):
    """("kopf", Ereignis) | ("teil", Name) fuer eine Einzel-Karten-Zeile | None: kein
    Schwellen-Muster, der Pruefer behandelt die Zeile wie bisher (nie stiller Rueckfall)."""
    w = WORTE[lang]
    if links == w["wo"]:
        return "teil", "wo"
    if (links.startswith(w["aenderung"] + " ") and " · " not in links
            and _karten_muster(lang).fullmatch(rechts)):
        return "teil", "aenderung"
    ev = _mehrfach(links, rechts, lang) or _einzel(links, rechts, lang)
    return ("kopf", ev) if ev else None


def anhaengen(ev, name: str, links: str, rechts: str) -> bool:
    """Einzel-Karten-Zeile an ihre Karte haengen; False = gehoert zu keiner Karte."""
    if not ev or not ev.get("schwelle") or ev["form"] != "einzel" or name in ev["karte"]:
        return False
    ev["karte"][name] = (links, rechts)
    return True


def kern(ev: dict) -> tuple:
    return (ev["satz"], ev["rechts"], tuple(sorted(ev["karte"].items())),
            tuple(z for z, _ in ev["zeilen"]))


def _karte(ev: dict, lang: str) -> list[str]:
    """Einzel-Karte: Pflichtzeilen pruefen, Aenderungszeile (Δ, Schwelle, Urteil) lesen."""
    w, label = WORTE[lang], ev["label"]
    fehler = [f"{label}: Einzel-Karte ohne Pflichtzeile '{w[n]}'"
              for n in ("aenderung", "wo") if n not in ev["karte"]]
    if "aenderung" in ev["karte"]:
        links, rechts = ev["karte"]["aenderung"]
        m = _karten_muster(lang).fullmatch(rechts)
        ev["delta"] = _wert(links[len(w["aenderung"]) + 1:], ev["mid"], lang)
        ev["schwellwert"], ev["mark"] = _wert(m[2], ev["mid"], lang), m[3]
        ev["urteil"] = {w["ueber_wort"]: True, w["unter_wort"]: False}.get(m[1])
        if ev["urteil"] is None:
            fehler.append(f"{label}: Urteilswort {m[1]!r} der Einzel-Karte unbekannt "
                          f"(Soll {w['ueber_wort']}/{w['unter_wort']})")
    return fehler


def _pfeil(ev: dict) -> list[str]:
    alt, neu = ev["alt"], ev["neu"]
    if ev["form"] == "unter":
        soll = "→"
    else:
        soll = "↑" if neu[0] > alt[0] else ("↓" if neu[0] < alt[0] else "→")
    if ev["pfeil"] == soll:
        return []
    return [f"{ev['label']}: Pfeil {ev['pfeil']} passt nicht zur Richtung {alt[2]} → {neu[2]} "
            f"(Soll-Pfeil {soll})"]


def _stellen(roh: str) -> int:
    m = re.search(r"[.,](\d{1,2})$", roh)
    return len(m[1]) if m else 0


def _betrag(ev: dict, lang: str) -> list[str]:
    delta, label = ev["delta"], ev["label"]
    if delta is None:
        return []
    if delta[0] is None:
        return [f"{label}: Änderung {delta[2]!r} ist keine Zahl"]
    soll = abs(ev["neu"][0] - ev["alt"][0])
    schritt = 10.0 ** -max(_stellen(r) for r in (delta[2], ev["alt"][2], ev["neu"][2]))
    if abs(delta[0] - soll) <= 0.5 * schritt + 1e-9:
        return []
    return [f"{label}: Änderung {delta[2]} ist nicht |neu − alt| = {fmt(soll, lang)} "
            f"({ev['alt'][2]} → {ev['neu'][2]})"]


def _urteil(ev: dict, lang: str) -> list[str]:
    delta, schwelle, w = ev["delta"], ev["schwellwert"], WORTE[lang]
    if delta is None or schwelle is None or None in (delta[0], schwelle[0]):
        return []
    soll, label = delta[0] >= schwelle[0], ev["label"]
    wort = {True: w["ueber_wort"], False: w["unter_wort"]}
    fehler = []
    if ev["urteil"] is not None and ev["urteil"] != soll:
        fehler.append(f"{label}: Urteil {wort[ev['urteil']]} bei Änderung {delta[2]} und "
                      f"Schwelle {schwelle[2]}, Soll-Urteil {wort[soll]}")
    if ev["mark"] is not None and ev["mark"] != MARK[soll]:
        fehler.append(f"{label}: Markierung {ev['mark']} passt nicht zu Änderung {delta[2]} "
                      f"gegen Schwelle {schwelle[2]} (Soll {MARK[soll]})")
    return fehler


def _einheit(ev: dict, lang: str) -> list[str]:
    """Einheit je Metrik; Mehrfach-Aufbau: Einheit nur am neuen Wert (F4), Gewitter
    zaehlt Abstaende in Stufen; Einzel-Karte: Einheit an jedem Wert."""
    mid, einzel = ev["mid"], ev["form"] == "einzel"
    u = EINHEIT[mid]
    abstand = WORTE[lang]["stufe"] if mid == "thunder" else ((u if einzel else ""),)
    stellen = [("am neuen Wert", ev["neu"][1], (u,)),
               ("am alten Wert", ev["alt"][1], ((u if einzel else ""),))]
    if einzel:
        stellen.append(("im Kopf der Karte", ev["kopf_einheit"], (u,)))
    for name, wert in (("an der Änderung", ev["delta"]), ("an der Schwelle", ev["schwellwert"])):
        if wert is not None:
            stellen.append((name, wert[1], abstand))
    return [f"{ev['label']}: Einheit {ist!r} {name}, Soll-Einheit "
            f"{' oder '.join(repr(s) for s in soll)}" for name, ist, soll in stellen if ist not in soll]


def _ort(ev: dict, kontext: str, orte: set) -> list[str]:
    ort = ev["ort"]
    if ort is None or (kontext == "vergleich" and ort in orte):
        return []
    if kontext != "vergleich":
        return [f"{ev['label']}: Orts-Präfix {ort!r} in einem Trip-Alarm"]
    return [f"Orts-Präfix {ort!r} vor {ev['label']} ist kein Ort des Vergleichs "
            f"({', '.join(sorted(orte)) or 'keine Ortsnamen in Betreff/Stand-Zeile'})"]


def _vergleich_aktiv(dc: dict, mid: str) -> bool:
    levels = {k: "standard" for k in STANDARD_LEVELS} | (dc.get("metric_alert_levels") or {})
    an = any(REGEL.get(k) == mid and v != "off" for k, v in levels.items())
    auswahl = dc.get("active_metrics")
    if an and isinstance(auswahl, list):
        an = any(m in AKTIV[mid] or (isinstance(m, dict) and m.get("metric_id") == mid)
                 for m in auswahl)
    return an


def _alarm(ev: dict, konfig: dict, kontext: str) -> list[str]:
    """Alarmfaehigkeit: Trip aktive ``alert_rules`` (ohne: nur Boeen, Schwelle 50);
    Vergleich ``metric_alert_levels`` nicht off und in ``active_metrics`` gewaehlt."""
    mid, label = ev["mid"], ev["label"]
    if kontext == "vergleich":
        if _vergleich_aktiv(konfig.get("display_config") or {}, mid):
            return []
        return [f"{label}: Ereignis zu {mid}, aber in metric_alert_levels aus bzw. in "
                "active_metrics nicht gewählt"]
    regeln = [r for r in konfig.get("alert_rules") or [] if r.get("enabled")]
    if regeln:
        if any(REGEL.get(r.get("metric")) == mid for r in regeln):
            return []
        return [f"{label}: Ereignis zu {mid} ohne aktive Alarm-Regel (alert_rules)"]
    if mid != RUECKFALL[0]:
        return [f"{label}: ohne aktive Alarm-Regel (alert_rules) ist nur Böen (Rückfall) alarmfähig"]
    s = ev["schwellwert"]
    if s is not None and s[0] != RUECKFALL[1]:
        return [f"{label}: Rückfall-Schwelle {s[2]}, Soll {RUECKFALL[1]:g}"]
    return []


def pruefe(ev: dict, konfig: dict, kontext: str, lang: str, orte: set) -> list[str]:
    """Kernpruefungen 1-7 der Spec je Schwellen-Ereignis (8 in ``zaehl_fehler``)."""
    fehler = _karte(ev, lang) if ev["form"] == "einzel" else []
    return (fehler + _pfeil(ev) + _betrag(ev, lang) + _urteil(ev, lang) + _einheit(ev, lang)
            + _ort(ev, kontext, orte) + _alarm(ev, konfig, kontext))


def ueber(ev: dict) -> bool:
    return bool(ev.get("schwelle")) and ev.get("urteil") is True


def zaehl_fehler(quellen, n_ueber: int, n_alle: int) -> list[str]:
    """"N über Schwelle" zaehlt genau die Schwellen-Ereignisse mit Urteil ueber (Ampel nicht);
    "N Werte über der Alarm-Schwelle" zaehlt genau alle Ereignisse (auch unter Schwelle).
    Nur fuer Mails mit Schwellen-Ereignissen; reine Ampel-Mails: Obergrenze (S1 F016)."""
    fehler = []
    for art, inhalt in quellen:
        fehler += [f"{art}: Kopfzählung {m[0]!r}, aber {n_ueber} Schwellen-Ereignisse über der "
                   "Schwelle" for m in _UEBER_ZAHL.finditer(inhalt) if int(m[1]) != n_ueber]
        fehler += [f"{art}: Kopfzählung {m[0]!r}, aber {n_alle} Ereignisse"
                   for m in _WERTE_ZAHL.finditer(inhalt) if int(m[1]) != n_alle]
    return fehler


def orte(betreff: str, text: str) -> set:
    """Ortsnamen des Vergleichs aus der Mail (Betreff ``[Ort, Ort]`` und Stand-Zeile);
    die Vergleichs-Einstellung traegt nur ``location_ids``."""
    namen = {n.strip() for gruppe in re.findall(r"\[([^\]]*)\]", betreff)
             for n in gruppe.split(",") if n.strip() and n.strip() != "TEST"}
    for z in text.splitlines():
        if z.startswith(("Stand:", "As of")) and " · " in z:
            namen |= {n.strip() for n in z.rsplit(" · ", 1)[1].split(",") if n.strip()}
    return namen
