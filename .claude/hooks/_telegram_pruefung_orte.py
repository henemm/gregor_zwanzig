#!/usr/bin/env python3
"""Pruefung des Telegram-Briefings des Orts-Vergleichs gegen ein Soll (#3574, S4).

Gegenstueck zu ``_telegram_pruefung`` (Trip, #3573) fuer ``render_compare_telegram``:
EINE Nachricht (``parse_mode=None``), je Ort ein Block ``Name`` / eingerueckte
Zeilen. Soll kommt allein aus dem ROHEN gespeicherten Preset
(``display_config.placements.rows``, Spalte ``telegram``, ``formats.telegram``) und
dem statischen Register unten, nie aus einem Produkt-Resolver (Spiegel-Test-
Verbot). Ist kommt allein aus dem tatsaechlich gesendeten Text
(``_kanal_parser.telegram_ortsbloecke``/``telegram_zellen``). Nutzertexte
(Kopf, Zeilennamen, Hinweise) liest die Pruefung aus dem Katalog in der
Kontosprache: das ist die Wahrheit ueber den Wortlaut.

Geprueft (``docs/reference/telegram_format.md`` §2 "Ortsvergleich-Briefing"):

* Kopf ``ORTE — {Name}`` / ``LOCATIONS — {Name}`` und Datumszeile in Kontosprache;
* je Ort: Auswahl und Folge der Zeilen wie in der Tabelle (Spalte telegram);
* Plaetze 1-7 in Zeile 1, ab Platz 8 in Zeile 2, kein Wegfall, kein Kappungs-
  hinweis; eine Zeile ohne Wert an diesem Ort entfaellt nur mit dem Hinweis
  "+N gewaehlte Wettergroessen ohne Wert";
* Roh/Einfach je Zeile (nur Groessen mit zwei Telegram-Formen);
* 3-Tages-Ausblick je Ort nur wenn der Ausblick des Briefings an ist, Kopf in
  Kontosprache;
* Ortsfolge (wenn die Ortsnamen bekannt sind) und Hinweis bei Orts-Kuerzung;
* Kurzstil (``display_config.telegram_style == "kurzform"``): der Text ist die
  Orte-SMS, jedes Token ein Register-Kuerzel, nie uebersetzt (ADR-0104).
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

_HOOKS = Path(__file__).resolve().parent
_SRC = _HOOKS.parents[1] / "src"
for _p in (str(_HOOKS), str(_SRC)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import _kanal_parser  # noqa: E402
from i18n import t, tn  # noqa: E402

LANGS = ("de", "en")
REPORTS = ("morning", "evening")
ZEILE_1 = _kanal_parser.COMPARE_TELEGRAM_ZELLEN_JE_ORT

#: (metric_id, aggregation) -> Renderer-Zeile ``vergleich.zeile.<key>`` (Telegram-Beschriftung).
#: Von Hand (Quelle ``CV2_ZEILEN``), nicht aus dem Produkt importiert (ADR-0127);
#: Drift-Waechter ``tests/test_kanal_parser_register_drift.py``.
PAAR_ZU_KEY: dict[tuple[str, str], str] = {
    ("temperature", "max"): "temp_max", ("wind", "max"): "wind_max",
    ("precipitation", "sum"): "precip_sum", ("rain_probability", "max"): "pop_max",
    ("thunder", "max"): "thunder_max", ("sunshine", "sum"): "sunny_hours",
    ("cloud_total", "avg"): "cloud_avg", ("uv_index", "max"): "uv_max",
    ("visibility", "min"): "visibility_min", ("snow_depth", "max"): "snow_depth_cm",
    ("fresh_snow", "sum"): "snow_new_cm", ("temperature", "min"): "temp_min",
    ("gust", "max"): "gust_max", ("freezing_level", "min"): "freezing_level",
    ("wind_direction", "avg"): "wind_direction_avg", ("wind_chill", "min"): "wind_chill_min",
    ("wind_chill", "max"): "wind_chill_max", ("cloud_low", "avg"): "cloud_low_avg",
    ("cloud_mid", "avg"): "cloud_mid_avg", ("cloud_high", "avg"): "cloud_high_avg",
    ("humidity", "avg"): "humidity_avg", ("dewpoint", "avg"): "dewpoint_avg",
    ("pressure", "avg"): "pressure_avg", ("precip_type", "max"): "precip_type",
    ("snowfall_limit", "min"): "snowfall_limit",
}
#: Zeilen mit zwei Telegram-Formen (``STELLEN_ZWEI_FORMEN``, Stelle telegram) und davon
#: die mit Katalog-Standard Einfach. Von Hand, Drift-Waechter wie oben.
ZWEI_FORMEN = frozenset({
    "wind_max", "gust_max", "precip_sum", "pop_max", "cloud_avg", "cloud_low_avg",
    "cloud_mid_avg", "cloud_high_avg", "sunny_hours", "wind_direction_avg",
})
STANDARD_EINFACH = frozenset({
    "cloud_avg", "cloud_low_avg", "cloud_mid_avg", "cloud_high_avg", "sunny_hours",
    "wind_direction_avg",
})

_NUMERISCH = re.compile(r"-?\d+(?:[.,]\d+)?\s?(?:km/h|mm|°C|°|%|h|m)?")
_PLATZHALTER = {"", "-", "–", "?"}
_FORM = {True: "Einfach", False: "Roh"}


# --------------------------------------------------------------------------- #
# Soll
# --------------------------------------------------------------------------- #
def _folge(rows: list, ids: list[str]) -> list[tuple[str, str | None]]:
    """(metric_id, Form) der Zeilen, die an der Telegram-Stelle gelten, in Folge:
    gespeicherte Zeilen der Grundauswahl (erste je Metrik), Rest der Grundauswahl
    hinten; ``places.telegram is False`` = aus; Form ``formats.telegram``."""
    erlaubt = set(ids)
    zeilen: dict[str, tuple[bool | None, str | None]] = {}
    for z in rows:
        mid = z.get("metric_id") if isinstance(z, dict) else None
        if not isinstance(mid, str) or mid not in erlaubt or mid in zeilen:
            continue
        orte = z.get("places")
        an = orte.get("telegram") if isinstance(orte, dict) else None
        formen = z.get("formats")
        fmt = formen.get("telegram") if isinstance(formen, dict) else None
        zeilen[mid] = (an if isinstance(an, bool) else None, fmt if fmt in ("raw", "simplified") else None)
    for mid in ids:
        zeilen.setdefault(mid, (None, None))
    return [(m, f) for m, (an, f) in zeilen.items() if an is not False]


def telegram_orte_soll(daten: dict, lang: str = "de", ortsnamen: dict | None = None) -> dict:
    """Soll des Orte-Telegram-Briefings aus dem ROHEN Preset (bzw. der Huelle
    ``{"preset": ..., "orte": {...}}``). ``ValueError`` ohne Orts-Vergleich/Tabelle.

    Ergebnis: ``stil`` (``rich`` | ``kurzform``), ``zeilen`` (je Zeile ``key``,
    ``metric_id``, ``label`` in ``lang``, ``einfach`` -- ``True``/``False`` nur bei
    Groessen mit zwei Telegram-Formen), ``unaufloesbar`` (gewaehlte, nicht abbildbare
    Eintraege), ``abo_name``, ``orte`` (Namen in Abo-Folge oder ``None``, dann
    ``orte_unpruefbar``), ``ausblick_briefings`` (Briefings mit 3-Tages-Ausblick)."""
    import _soll_aus_konfiguration as sk

    if isinstance(daten, dict) and isinstance(daten.get("preset"), dict):
        ortsnamen = {**(daten.get("orte") or {}), **(ortsnamen or {})}
        daten = daten["preset"]
    if not isinstance(daten, dict) or ("location_ids" not in daten and daten.get("kind") != "vergleich"):
        raise ValueError("Konfiguration ist kein Orts-Vergleich (Preset mit location_ids oder "
                         "Huelle {\"preset\": ...})")
    dc = sk._mit_grundauswahl_tabelle(daten.get("display_config") or {}, "compare")
    tab = dc.get("placements")
    rows = tab.get("rows") if isinstance(tab, dict) else None
    if not isinstance(rows, list):
        raise ValueError("Konfiguration ohne display_config.placements.rows")
    paare = sk._uebersicht_paare(dc.get("active_metrics"))
    grund = sk.orte_standardzeilen() if paare is None else paare
    ids = list(dict.fromkeys(m for m, _a in grund))
    zeilen = []
    for mid, fmt in _folge(rows, ids):
        for paar in sk._orte_paare_aus_folge([mid], grund):
            key = PAAR_ZU_KEY.get(paar)
            if key is None:
                continue
            einfach = None
            if key in ZWEI_FORMEN:
                einfach = (fmt == "simplified") if fmt else key in STANDARD_EINFACH
            zeilen.append({"key": key, "metric_id": mid, "einfach": einfach,
                           "label": t(f"vergleich.zeile.{key}", lang)})
    roh = dc.get("active_metrics")
    # Gewaehlte, aber nicht abbildbare Eintraege zaehlt der Renderer im Hinweis "ohne Wert" mit.
    unaufloesbar = max(0, len({repr(e) for e in roh}) - len(paare)) if paare is not None else 0
    an = sk.orte_ausblick_briefings(daten)
    ids_orte = [i for i in daten.get("location_ids") or [] if isinstance(i, str)]
    name = daten.get("name", daten.get("id", ""))
    stil = (daten.get("display_config") or {}).get("telegram_style", "rich")
    return {
        "stil": "kurzform" if stil == "kurzform" else "rich", "zeilen": zeilen,
        "unaufloesbar": unaufloesbar, "abo_name": name if isinstance(name, str) else "",
        "ausblick_briefings": tuple(r for r in REPORTS if an[r]),
        **sk._ortsfolge(ids_orte, ortsnamen),
    }


# --------------------------------------------------------------------------- #
# Pruefung
# --------------------------------------------------------------------------- #
def _labels(zeilen_keys: list[str]) -> dict[str, dict[str, str]]:
    """{Sprache: {Beschriftung: key}} fuer alle Zeilen (beide Sprachen)."""
    return {lang: {t(f"vergleich.zeile.{k}", lang): k for k in zeilen_keys} for lang in LANGS}


def _modus(wert: str) -> str | None:
    wert = re.sub(r"@\d+$", "", wert.strip())
    if wert in _PLATZHALTER:
        return None
    return "raw" if _NUMERISCH.fullmatch(wert) else "friendly"


def _norm(text: str) -> str:
    return " ".join(text.split())


def _luecke(n: int, lang: str) -> str:
    wo = t("allgemein.hinweis.gewaehlt_ohne_wert.ort", lang)
    return _norm(tn("allgemein.hinweis.gewaehlt_ohne_wert", n, lang, wo=wo))


def _kopf(kopf: list[str], soll: dict, lang: str) -> list[str]:
    fehler: list[str] = []
    name = soll["abo_name"]
    titel = {sp: t("vergleich.kopf.titel", sp) for sp in LANGS}
    form = (lambda sp: f"{titel[sp]} — {name}") if name else (lambda sp: titel[sp])
    erste = kopf[0] if kopf else ""
    if erste != form(lang):
        andere = next((sp for sp in LANGS if sp != lang and erste == form(sp)), None)
        fehler.append(f"Sprache: Kopf '{erste}' ist {andere.upper()} statt '{form(lang)}' "
                      f"(Kontosprache {lang})" if andere else
                      f"Kopf '{erste}' statt '{form(lang)}'")
    datum = {sp: t("vergleich.kopf.datum", sp, datum="") for sp in LANGS}
    zweite = kopf[1] if len(kopf) > 1 else ""
    if not zweite.startswith(datum[lang]):
        andere = next((sp for sp in LANGS if sp != lang and zweite.startswith(datum[sp])), None)
        fehler.append(f"Sprache: Datumszeile '{zweite}' ist {andere.upper()} statt '{datum[lang]}...' "
                      f"(Kontosprache {lang})" if andere else
                      f"Datumszeile '{zweite}' fehlt (erwartet '{datum[lang]}...')")
    return fehler


def _zerlege_block(zeilen: list[str], alle: list[str], lang: str) -> dict:
    """Zeilen eines Ortsblocks: Wertzeilen (Zellen), Hinweise, 'keine Werte', Ausblick-Kopf."""
    ausblick = {t("telegram.kopf.ausblick", sp): sp for sp in LANGS}
    keine = {t("vergleich.telegram.keine_werte", sp) for sp in LANGS}
    out = {"zeilen": [], "hinweise": [], "keine_werte": False, "ausblick": None}
    for zeile in zeilen:
        if zeile in ausblick:
            out["ausblick"] = ausblick[zeile]
            break
        if zeile in keine:
            out["keine_werte"] = True
        elif zeile.startswith("…"):
            out["hinweise"].append(_norm(zeile))
        else:
            zellen = _kanal_parser.telegram_zellen(zeile, alle)
            if zellen:
                out["zeilen"].append(zellen)
    return out


def _pruefe_zellen(wo: str, zellen: list[tuple[str, str, int]], soll: dict,
                   lang: str) -> tuple[list[str], list[str]]:
    """(Verstoesse, fehlende Zeilen-Schluessel): Auswahl, Folge, Platz (Zeile 1/2)
    und Roh/Einfach der Zellen eines Ortes."""
    fehler: list[str] = []
    labels = _labels(list(PAAR_ZU_KEY.values()))
    nach_key = {z["key"]: z for z in soll["zeilen"]}
    keys: list[str] = []
    for lbl, _w, _n in zellen:
        key = labels[lang].get(lbl)
        if key is None:
            key = next((labels[sp][lbl] for sp in LANGS if lbl in labels[sp]), None)
            if key is not None:
                fehler.append(f"Sprache: {wo}, Zeilenname '{lbl}' statt "
                              f"'{t(f'vergleich.zeile.{key}', lang)}' (Kontosprache {lang})")
        keys.append(key or lbl)
    gesehen: set[str] = set()
    for (lbl, _w, _n), key in zip(zellen, keys):
        if key not in nach_key:
            fehler.append(f"{wo}: Zusaetzliche, nicht gewaehlte Zeile '{lbl}'")
        elif key in gesehen:
            fehler.append(f"{wo}: Zeile '{lbl}' steht doppelt")
        gesehen.add(key)
    folge = [z["key"] for z in soll["zeilen"]]
    pos = [folge.index(k) for k in dict.fromkeys(keys) if k in nach_key]
    for a, b in zip(pos, pos[1:]):
        if b < a:
            fehler.append(f"{wo}: Reihenfolge: Zeile '{nach_key[folge[b]]['label']}' steht vor "
                          f"Zeile '{nach_key[folge[a]]['label']}', Soll ist umgekehrt")
            break
    for platz, (lbl, _w, zeile) in enumerate(zellen, start=1):
        soll_zeile = 1 if platz <= ZEILE_1 else 2
        if zeile != soll_zeile:
            fehler.append(f"{wo}: Platz {platz} ('{lbl}') steht in Zeile {zeile} statt Zeile "
                          f"{soll_zeile} (Plaetze 1-{ZEILE_1} in Zeile 1, ab Platz {ZEILE_1 + 1} in Zeile 2)")
            break
    for (lbl, wert, _n), key in zip(zellen, keys):
        z = nach_key.get(key)
        modus = _modus(wert) if z and z["einfach"] is not None else None
        if modus is not None and (modus == "friendly") != z["einfach"]:
            fehler.append(f"{wo}: Zeile '{lbl}': {_FORM[modus == 'friendly']} statt "
                          f"{_FORM[z['einfach']]} (Zelle '{wert}')")
    return fehler, [k for k in folge if k not in gesehen]


def _pruefe_hinweise(wo: str, block: dict, fehlt: list[str], soll: dict, lang: str) -> list[str]:
    """Wegfall nur mit Hinweis 'ohne Wert'; kein Kappungshinweis, wenn nichts fehlt."""
    fehler: list[str] = []
    n = len(fehlt)
    erlaubt = {_luecke(k, lang) for k in range(max(n, 1), n + soll["unaufloesbar"] + 1)}
    if n and not block["hinweise"]:
        namen = ", ".join(next(z["label"] for z in soll["zeilen"] if z["key"] == k) for k in fehlt)
        fehler.append(f"{wo}: {n} Zeile(n) fehlen ohne Hinweis ({namen}); erwartet "
                      f"'{_luecke(n, lang)}' (Katalog, Sprache {lang})")
    for h in block["hinweise"]:
        if h not in erlaubt:
            fehler.append(f"{wo}: Hinweis '{h}' weicht ab; "
                          + (f"erwartet '{_luecke(n, lang)}'" if n else
                             "kein Kappungshinweis erwartet (alle Zeilen stehen, ab Platz "
                             f"{ZEILE_1 + 1} in Zeile 2)"))
    return fehler


def _pruefe_ort(name: str, zeilen: list[str], soll: dict, lang: str, ausblick_an: bool) -> list[str]:
    wo = f"Ort '{name}'"
    fehler_praefix = tuple(t("vergleich.ort.fehler", sp, fehler="") for sp in LANGS)
    if zeilen and zeilen[0].startswith(fehler_praefix):
        return []  # Abruf fehlgeschlagen: kein Werteblock
    alle = [lbl for sp in LANGS for lbl in _labels(list(PAAR_ZU_KEY.values()))[sp]]
    block = _zerlege_block(zeilen, alle, lang)
    fehler: list[str] = []
    zellen = [(lbl, w, n) for n, zeile in enumerate(block["zeilen"], start=1) for lbl, w in zeile]
    if len(block["zeilen"]) > 2:
        fehler.append(f"{wo}: {len(block['zeilen'])} Wertzeilen statt hoechstens 2")
    fehlt = [z["key"] for z in soll["zeilen"]]
    if zellen:
        f, fehlt = _pruefe_zellen(wo, zellen, soll, lang)
        fehler += f
        if block["keine_werte"]:
            fehler.append(f"{wo}: 'keine Werte' steht neben Werten")
    elif not block["keine_werte"]:
        fehler.append(f"{wo}: weder Werte noch der Hinweis 'keine Werte'")
    fehler += _pruefe_hinweise(wo, block, fehlt, soll, lang)
    kopf = t("telegram.kopf.ausblick", lang)
    if ausblick_an and block["ausblick"] is None:
        fehler.append(f"{wo}: 3-Tages-Ausblick fehlt (Kopf '{kopf}')")
    elif not ausblick_an and block["ausblick"] is not None:
        fehler.append(f"{wo}: 3-Tages-Ausblick steht im Text, obwohl der Ausblick dieses "
                      "Briefings aus ist")
    elif block["ausblick"] not in (None, lang):
        fehler.append(f"Sprache: {wo}, Kopf des Ausblicks '{t('telegram.kopf.ausblick', block['ausblick'])}' "
                      f"statt '{kopf}' (Kontosprache {lang})")
    return fehler


def pruefe_telegram_orte(text: str, soll: dict, lang: str,
                         briefing: str | None = None) -> tuple[list[str], list[str]]:
    """(Verstoesse, Hinweise) des Orte-Telegram-Briefings (ausfuehrlicher Stil)."""
    hinweise: list[str] = []
    if soll.get("orte_unpruefbar"):
        hinweise.append(f"Ortsfolge nicht geprueft: {soll['orte_unpruefbar']}")
    kopf, bloecke = _kanal_parser.telegram_ortsbloecke(text, soll.get("orte"))
    fehler = _kopf(kopf, soll, lang)
    if not bloecke:
        return fehler + ["Kein Ortsblock in der Nachricht"], hinweise
    ausblick_an = bool(soll["ausblick_briefings"]) if briefing is None else briefing in soll["ausblick_briefings"]
    for name, zeilen in bloecke:
        fehler += _pruefe_ort(name, zeilen, soll, lang, ausblick_an)
    if soll.get("orte"):
        ist = [n for n, _z in bloecke]
        if ist != soll["orte"][:len(ist)]:
            fehler.append(f"Ortsfolge {ist} statt {soll['orte'][:len(ist)]} (Folge des Abos)")
        weg = len(soll["orte"]) - len(ist)
        hinweis = t("vergleich.telegram.uebersprungen", lang, n=weg)
        if weg > 0 and hinweis not in text:
            fehler.append(f"{weg} Ort(e) fehlen ohne Hinweis (erwartet '{hinweis}')")
    return fehler, hinweise


# --------------------------------------------------------------------------- #
# Kurzstil = Orte-SMS
# --------------------------------------------------------------------------- #
def pruefe_kurzstil_orte(text: str, grenze: int = 160) -> list[str]:
    """Kurzstil: der Text ist die Orte-SMS (``O1 D15/19 W30@10 O2 ... +k Orte X?``,
    ``sms_format.md``), unuebersetzt. Geprueft: Laenge, Aufbau aus Ortsteilen
    ``O{n}`` in Folge, jedes Token ein Register-Kuerzel (ein uebersetztes oder
    fremdes Kuerzel ist ein Verstoss), kein Normalstil-Kopf."""
    fehler: list[str] = []
    text = text.strip()
    if len(text) > grenze:
        fehler.append(f"Laenge {len(text)} Zeichen ueber der Grenze {grenze}")
    titel = {t("vergleich.kopf.titel", sp) for sp in LANGS}
    if text.split(" ")[0] in titel or "\n" in text:
        return fehler + ["Normalstil statt Kurzstil: der Kurzstil ist die einzeilige Orte-SMS (O1 ...)"]
    rumpf = re.sub(r"( \+\d+ Orte)?( X\?)?$", "", text)
    teile = re.split(r" (?=O\d+(?: |$))", rumpf)
    if not re.fullmatch(r"O\d+(?: .*)?", teile[0]):
        return fehler + [f"Kein Orte-SMS-Text (Ortsteile 'O1 ...' erwartet): '{text}'"]
    nummern = [int(x.split(" ", 1)[0][1:]) for x in teile]
    if nummern != sorted(set(nummern)):
        fehler.append(f"Ortsteile nicht in aufsteigender Folge ohne Doppel: {nummern}")
    for teil in teile:
        for tok in _kanal_parser.sms_tokens(teil)[1:]:
            if tok["art"] == "unbekannt" and tok["token"] != "n/a":
                fehler.append(f"Token '{tok['token']}' ({teil.split(' ', 1)[0]}) ist kein "
                              "Register-Kuerzel (uebersetztes oder fremdes Kuerzel? die Kurzform "
                              "ist in jeder Sprache gleich, ADR-0104)")
    return fehler
