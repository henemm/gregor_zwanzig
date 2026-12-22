#!/usr/bin/env python3
"""Pruefung des Telegram-Briefings eines Orte-Abos gegen ein Soll (#3574, S4; #3710).

Gegenstueck zu ``_telegram_pruefung`` (Trip, #3573) fuer ``render_compare_telegram``.
Format seit #3710 / ADR-0134: eine Nachrichtenliste ``[Kopf, Ort_1, ..., Ort_n]`` in
Telegram-HTML (``parse_mode="HTML"``). Soll kommt allein aus dem ROHEN gespeicherten
Preset (``display_config.placements.rows``, Spalte ``telegram``, ``formats.telegram``)
und dem statischen Register unten, nie aus einem Produkt-Resolver (Spiegel-Test-
Verbot). Ist kommt allein aus den tatsaechlich gesendeten Nachrichten
(``_kanal_parser.orte_nachricht_zerlegen``/``telegram_zellen``). Nutzertexte (Kopf,
Zeilennamen, Hinweise) liest die Pruefung aus dem Katalog in der Kontosprache: das
ist die Wahrheit ueber den Wortlaut.

Geprueft (``docs/reference/telegram_format.md``, Orte-Steckbrief):

* Kopf = erste Nachricht, keine Ortsnachricht; Titel ``{Abo} · {Briefing-Art} ·
  {Datum}`` und Zeile ``N Orte: a, b`` (Abo-Folge) in Kontosprache; sonst nur der
  Hinweis "Warnungen nicht abrufbar", ein Nachhol-Absatz davor und die aufklappbare
  Legende der Kuerzel, die der Stundenverlauf zeigt (#3869);
* je Ort genau eine Nachricht ``📍 Name`` (fehlend/zusaetzlich/doppelt/Folge), ueberlang
  gefolgt von ``📍 Name (Fortsetzung)``; hoechstens 4096 Zeichen je Nachricht; eine
  Nachricht ohne ``📍`` ist ein Verstoss (das alte Einzelnachricht-Format faellt durch);
* nirgends das Wort "Vergleich"/"comparison" (ausser in Abo- und Ortsnamen);
* je Ort: gueltiges Telegram-HTML, hoechstens ein aufklappbarer Block am Ende und
  darin keine Tabelle, Warnzeilen vor den Werten, je Zeile EIN Wert mit dem Symbol
  seiner Groesse vorn (``Symbol Label Wert``, #3710), sichtbar die Plaetze 1-7 und jeder
  spaetere Wert mit Ampelpunkt (#3869), der Rest unter "Weitere Werte",
  Auswahl/Folge/Roh-Einfach wie die Tabelle, Ampelpunkt und Fett nur gemeinsam (nie 🟢),
  keine Stundenmarke ``@14``, Stundenform und alle Texte in Kontosprache, "… +N" nur
  fuer nicht abbildbare Eintraege, "keine Werte" nur ohne Werte;
* Stundenverlauf, sichtbarer 3-Tages-Ausblick (nur wenn er fuer das Briefing an ist),
  die eine Zeile "ohne Wert: ..." und die Legende: ``_telegram_pruefung_orte_tabellen``;
* Kurzstil (``display_config.telegram_style == "kurzform"``): der Text ist die
  Orte-SMS, jedes Token ein Register-Kuerzel, nie uebersetzt (ADR-0104).
"""
from __future__ import annotations

import html
import re
import sys
from html.parser import HTMLParser
from pathlib import Path

_HOOKS = Path(__file__).resolve().parent
_SRC = _HOOKS.parents[1] / "src"
for _p in (str(_HOOKS), str(_SRC)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import _kanal_parser  # noqa: E402
import _telegram_pruefung_orte_tabellen as tabellen  # noqa: E402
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
_BEREICH = {1: "sichtbar", 2: "aufklappbar"}

#: Telegram-HTML (Bot-API): nur diese Tags.
ERLAUBTE_TAGS = frozenset({"b", "strong", "i", "em", "u", "s", "code", "pre", "blockquote", "a",
                           "tg-spoiler"})
#: Alte Stundenmarke (vor #3710) und Stunde am Wertende (`` · 14 Uhr`` / `` · 14:00``).
_AT_STUNDE = re.compile(r"@\d{1,2}\b")
_STUNDE_ENDE = re.compile(r" · \d{1,2}(?: Uhr|:00)$")
#: Stundenform der jeweils ANDEREN Sprache (DE "14 Uhr", EN "14:00"); ein Zeitraum
#: ``10:00–20:00`` einer Warnung ist keine Stundenangabe.
_STUNDE_FREMD = {"de": re.compile(r"· \d{1,2}:00(?![–\-:\d])"), "en": re.compile(r"\b\d{1,2} Uhr\b")}
_DATUM = {"de": re.compile(r"\d{2}\.\d{2}\.\d{4}"), "en": re.compile(r"\d{1,2} [A-Z][a-z]{2} \d{4}")}
_ORTE_ZEILE = re.compile(r"^\d+ (?:Ort|Orte|location|locations): ")
_VERGLEICH = re.compile(r"vergleich|comparison", re.I)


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
    ``{"preset": ..., "orte": {...}}``). ``ValueError`` ohne Orte-Abo/Tabelle.

    Ergebnis: ``stil`` (``rich`` | ``kurzform``), ``zeilen`` (je Zeile ``key``,
    ``metric_id``, ``label`` in ``lang``, ``einfach`` -- ``True``/``False`` nur bei
    Groessen mit zwei Telegram-Formen), ``gewaehlt`` (Katalog-Kennungen der Grundauswahl
    und der Tabelle, gleich an welcher Stelle), ``stunden``/``ausblick`` (Kennungen der
    Stundenspalten und Ausblickzeilen in Folge, gleiches Soll wie die Orte-Mail),``unaufloesbar`` (gewaehlte, nicht abbildbare
    Eintraege),``zaehlt_fehlende`` (Grundauswahl gespeichert: fehlende Werte stehen im
    Hinweis "ohne Wert"), ``abo_name``, ``ort_ids``, ``orte`` (Namen in Abo-Folge oder
    ``None``, dann ``orte_unpruefbar``), ``ausblick_briefings``."""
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
    # Gewaehlte, aber nicht abbildbare Eintraege zaehlt der Renderer im Hinweis "… +N".
    unaufloesbar = max(0, len({repr(e) for e in roh}) - len(paare)) if paare is not None else 0
    an = sk.orte_ausblick_briefings(daten)
    _paare, ausblick_ids, stunden_ids = sk._orte_aus_tabelle(dc, paare)
    ids_orte = [i for i in daten.get("location_ids") or [] if isinstance(i, str)]
    name = daten.get("name", daten.get("id", ""))
    stil = (daten.get("display_config") or {}).get("telegram_style", "rich")
    return {
        "stil": "kurzform" if stil == "kurzform" else "rich", "zeilen": zeilen,
        "gewaehlt": frozenset(ids) | {z["metric_id"] for z in rows if isinstance(z, dict)
                                      and isinstance(z.get("metric_id"), str)},
        "ausblick": list(ausblick_ids or []),
        "stunden": stunden_ids if daten.get("hourly_enabled", True) is not False else [],
        "unaufloesbar": unaufloesbar, "zaehlt_fehlende": paare is not None,
        "abo_name": name if isinstance(name, str) else "", "ort_ids": ids_orte,
        "ausblick_briefings": tuple(r for r in REPORTS if an[r]),
        **sk._ortsfolge(ids_orte, ortsnamen),
    }


# --------------------------------------------------------------------------- #
# Bausteine
# --------------------------------------------------------------------------- #
def _labels(zeilen_keys: list[str]) -> dict[str, dict[str, str]]:
    """{Sprache: {Beschriftung: key}} fuer alle Zeilen (beide Sprachen)."""
    return {lang: {t(f"vergleich.zeile.{k}", lang): k for k in zeilen_keys} for lang in LANGS}


def _symbol_je_label() -> dict[str, str]:
    """{Beschriftung (beide Sprachen): Soll-Symbol} ueber das Handregister (#3710)."""
    id_je_key = {key: mid for (mid, _agg), key in PAAR_ZU_KEY.items()}
    return {lbl: _kanal_parser.TELEGRAM_WERT_SYMBOLE[id_je_key[key]]
            for je in _labels(list(PAAR_ZU_KEY.values())).values() for lbl, key in je.items()}


def _modus(wert: str) -> str | None:
    wert = _STUNDE_ENDE.sub("", re.sub(r"@\d+$", "", wert.strip())).strip()
    if wert in _PLATZHALTER:
        return None
    return "raw" if _NUMERISCH.fullmatch(wert) else "friendly"


def _norm(text: str) -> str:
    return " ".join(text.split())


def _luecke(n: int, lang: str) -> str:
    wo = t("allgemein.hinweis.gewaehlt_ohne_wert.ort", lang)
    return _norm(tn("allgemein.hinweis.gewaehlt_ohne_wert", n, lang, wo=wo))


def _je_sprache(key: str, **kw) -> dict[str, str]:
    return {sp: t(key, sp, **kw) for sp in LANGS}


def _warn_nicht_abrufbar() -> dict[str, str]:
    return {sp: f"⚠️ {t('mail.hinweis.warnungen_nicht_abrufbar.text', sp)}" for sp in LANGS}


def _sprache_von(wert: str, je_sprache: dict[str, set[str] | str]) -> str | None:
    """Sprache, in deren Wortlaut ``wert`` steht (oder ``None``)."""
    for sp in LANGS:
        formen = je_sprache[sp]
        if wert in (formen if isinstance(formen, set) else {formen}):
            return sp
    return None


class _HtmlPruefer(HTMLParser):
    """Telegram-HTML: nur erlaubte Tags, ausgeglichen verschachtelt."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=False)
        self.stapel: list[str] = []
        self.fehler: list[str] = []

    def handle_starttag(self, tag, attrs):
        if tag not in ERLAUBTE_TAGS:
            self.fehler.append(f"unerlaubter Tag <{tag}>")
        self.stapel.append(tag)

    def handle_endtag(self, tag):
        if not self.stapel or self.stapel[-1] != tag:
            self.fehler.append(f"</{tag}> ohne passenden Start-Tag")
            return
        self.stapel.pop()


def html_fehler(nachricht: str) -> list[str]:
    """HTML-Fehler einer Telegram-Nachricht (leer = gueltig): Tags, Verschachtelung,
    rohes ``<``/``>``/``&`` im Text (Nutzertext nicht escaped)."""
    pruefer = _HtmlPruefer()
    pruefer.feed(nachricht)
    pruefer.close()
    fehler = list(pruefer.fehler)
    if pruefer.stapel:
        fehler.append(f"nicht geschlossene Tags {pruefer.stapel}")
    ohne_tags = re.sub(r"<[^>]+>", "", nachricht)
    if "<" in ohne_tags or ">" in ohne_tags:
        fehler.append("rohes '<'/'>' im Text (nicht escaped)")
    if re.search(r"&(?!(?:amp|lt|gt|quot|#\d+);)", ohne_tags):
        fehler.append("rohes '&' im Text (nicht escaped)")
    return fehler


# --------------------------------------------------------------------------- #
# Kopf-Nachricht
# --------------------------------------------------------------------------- #
def _art_formen(lang: str, briefing: str | None) -> set[str]:
    """Moegliche Briefing-Art im Titel (``Morgen-Briefing``; ohne Typ ``Briefing``)."""
    typen = [briefing] if briefing else ["morning", "evening", "alert"]
    formen = {t("mail.kopf.briefing", lang, typ=t(f"mail.kopf.typ_{r}", lang)) for r in typen}
    if not briefing:
        formen.add(t("vergleich.telegram.briefing", lang))
    return formen


def _titel(titel: str, soll: dict, lang: str, briefing: str | None) -> list[str]:
    """``{Abo} · {Briefing-Art} · {Datum}`` in Kontosprache."""
    name = soll["abo_name"]
    rest = titel
    if name:
        if not titel.startswith(f"{name} · "):
            return [f"Kopf: Titel '{titel}' beginnt nicht mit dem Abo-Namen "
                    f"('{name} · {{Briefing-Art}} · {{Datum}}' erwartet)"]
        rest = titel[len(name) + 3:]
    teile = rest.split(" · ")
    if len(teile) != 2:
        return [f"Kopf: Titel '{titel}' statt '{name + ' · ' if name else ''}"
                f"{{Briefing-Art}} · {{Datum}}'"]
    art, datum = teile
    fehler: list[str] = []
    if art not in _art_formen(lang, briefing):
        andere = _sprache_von(art, {sp: _art_formen(sp, briefing) for sp in LANGS})
        fehler.append(f"Sprache: Kopf, Briefing-Art '{art}' ist {andere.upper()} (Kontosprache {lang})"
                      if andere and andere != lang else
                      f"Kopf: Briefing-Art '{art}' statt {sorted(_art_formen(lang, briefing))}")
    if not _DATUM[lang].fullmatch(datum):
        andere = next((sp for sp in LANGS if _DATUM[sp].fullmatch(datum)), None)
        fehler.append(f"Sprache: Kopf, Datum '{datum}' ist {andere.upper()} (Kontosprache {lang})"
                      if andere else f"Kopf: Datum '{datum}' fehlt oder ist kein Datum")
    return fehler


def _kopf(kopf_html: str, soll: dict, lang: str, briefing: str | None,
          namen_ist: list[str]) -> list[str]:
    """Kopf-Nachricht: [Nachhol-Absatz, Leerzeile,] Titel, [Warnungen nicht abrufbar,]
    ``N Orte: a, b`` -- sonst nichts."""
    zeilen = _kanal_parser.telegram_klartext(kopf_html).split("\n")
    leer = [i for i, z in enumerate(zeilen) if not z.strip()]
    rumpf = [z.strip() for z in (zeilen[leer[-1] + 1:] if leer else zeilen) if z.strip()]
    if not rumpf:
        return ["Kopf-Nachricht ist leer"]
    fehler = _titel(rumpf[0], soll, lang, briefing)
    namen = soll["orte"] if soll.get("orte") is not None else list(dict.fromkeys(namen_ist))
    ortszeile = {sp: tn("vergleich.telegram.orte_zeile", len(namen), sp, orte=", ".join(namen))
                 for sp in LANGS}
    warn = _warn_nicht_abrufbar()
    gefunden = 0
    for z in rumpf[1:]:
        if z in warn.values():
            if z != warn[lang]:
                fehler.append(f"Sprache: Kopf, Hinweis '{z}' statt '{warn[lang]}' (Kontosprache {lang})")
        elif _ORTE_ZEILE.match(z):
            gefunden += 1
            if z != ortszeile[lang]:
                andere = _sprache_von(z, ortszeile)
                fehler.append(f"Sprache: Kopf, Ortszeile '{z}' statt '{ortszeile[lang]}' "
                              f"(Kontosprache {lang})" if andere else
                              f"Kopf: Ortszeile '{z}' statt '{ortszeile[lang]}' (Orte in Abo-Folge)")
        else:
            fehler.append(f"Kopf: unerwartete Zeile '{z}' (erlaubt: Titel, Hinweis 'Warnungen "
                          "nicht abrufbar', Ortszeile; Nachhol-Hinweis als Absatz davor)")
    if gefunden != 1:
        fehler.append(f"Kopf: Ortszeile '{ortszeile[lang]}' " +
                      ("fehlt" if not gefunden else f"steht {gefunden}-mal"))
    return fehler


# --------------------------------------------------------------------------- #
# Ortsnachricht
# --------------------------------------------------------------------------- #
def _folge_und_platz(wo: str, werte: list[tuple[str, str, int, bool]], keys: list[str],
                     zeilen: list[dict]) -> list[str]:
    """Folge der Auswahl je Bereich und Platz (#3869 B9): sichtbar stehen die ersten
    ``ZEILE_1`` vorhandenen Werte und jeder spaetere mit Ampelpunkt, sonst keiner."""
    folge = [z["key"] for z in zeilen]
    fehler: list[str] = []
    for bereich, wort in _BEREICH.items():
        pos = [folge.index(k) for k, w in zip(keys, werte) if k in folge and w[2] == bereich]
        for a, b in zip(pos, pos[1:]):
            if b < a:
                fehler.append(f"{wo}: Reihenfolge ({wort}): Zeile '{zeilen[b]['label']}' steht nach "
                              f"Zeile '{zeilen[a]['label']}', Soll ist umgekehrt")
                break
    vorhanden = [k for k in folge if k in keys]
    for (lbl, _w, bereich, punkt), key in zip(werte, keys):
        if key not in vorhanden:
            continue
        platz = vorhanden.index(key) + 1
        soll_bereich = 1 if platz <= ZEILE_1 or punkt else 2
        if bereich != soll_bereich:
            fehler.append(f"{wo}: Platz {platz} ('{lbl}', {'mit' if punkt else 'ohne'} Ampelpunkt) steht "
                          f"{_BEREICH[bereich]} statt {_BEREICH[soll_bereich]} (sichtbar: Plaetze "
                          f"1-{ZEILE_1} und jeder Wert mit Ampelpunkt, sonst unter 'Weitere Werte')")
    return fehler


def _pruefe_werte(wo: str, werte: list[tuple[str, str, int, bool]], soll: dict,
                  lang: str) -> tuple[list[str], list[str]]:
    """(Verstoesse, fehlende Zeilen-Schluessel): Auswahl, Folge, Platz (sichtbar/
    aufklappbar) und Roh/Einfach der Werte ``(Beschriftung, Wert, Bereich, Ampelpunkt)``
    eines Ortes."""
    fehler: list[str] = []
    labels = _labels(list(PAAR_ZU_KEY.values()))
    nach_key = {z["key"]: z for z in soll["zeilen"]}
    keys: list[str] = []
    for lbl, *_ in werte:
        key = labels[lang].get(lbl)
        if key is None:
            key = next((labels[sp][lbl] for sp in LANGS if lbl in labels[sp]), None)
            if key is not None:
                fehler.append(f"Sprache: {wo}, Zeilenname '{lbl}' statt "
                              f"'{t(f'vergleich.zeile.{key}', lang)}' (Kontosprache {lang})")
        keys.append(key or lbl)
    gesehen: set[str] = set()
    for (lbl, *_), key in zip(werte, keys):
        if key not in nach_key:
            fehler.append(f"{wo}: Zusaetzliche, nicht gewaehlte Zeile '{lbl}'")
        elif key in gesehen:
            fehler.append(f"{wo}: Zeile '{lbl}' steht doppelt")
        gesehen.add(key)
    fehler += _folge_und_platz(wo, werte, keys, soll["zeilen"])
    for (lbl, wert, *_), key in zip(werte, keys):
        z = nach_key.get(key)
        modus = _modus(wert) if z and z["einfach"] is not None else None
        if modus is not None and (modus == "friendly") != z["einfach"]:
            fehler.append(f"{wo}: Zeile '{lbl}': {_FORM[modus == 'friendly']} statt "
                          f"{_FORM[z['einfach']]} (Wert '{wert}')")
    return fehler, [z["key"] for z in soll["zeilen"] if z["key"] not in gesehen]


def _wertzeile(wo: str, zeile_html: str, alle: list[str], bereich: int,
               werte: list, fehler: list[str]) -> bool:
    """Liest eine Wertzeile (HTML) in ``werte``; ``False``, wenn keine Wertzeile."""
    zellen = _kanal_parser.telegram_zellen(_kanal_parser.telegram_klartext(zeile_html).strip(), alle)
    if not zellen:
        return False
    if len(zellen) > 1:
        fehler.append(f"{wo}: Zeile '{_kanal_parser.telegram_klartext(zeile_html).strip()}' traegt "
                      f"{len(zellen)} Werte statt einem (je Zeile ein Wert)")
    soll_sym = _symbol_je_label().get(zellen[0][0])
    ist_sym = _kanal_parser.wert_symbol(_kanal_parser.telegram_klartext(zeile_html).strip())[0]
    if ist_sym != soll_sym:
        fehler.append(f"{wo}: Zeile '{zellen[0][0]}': Symbol '{ist_sym or ''}' statt "
                      f"'{soll_sym}' (Symbol Label Wert)")
    punkt = zeile_html.lstrip().startswith(_kanal_parser.AMPELPUNKTE)
    fett = "<b>" in zeile_html
    if punkt != fett:
        fehler.append(f"{wo}: Zeile '{zellen[0][0]}': Ampelpunkt und Fettdruck nur gemeinsam "
                      f"(ab gelb) -- {'Punkt ohne Fett' if punkt else 'Fett ohne Punkt'}")
    werte += [(lbl, w, bereich, punkt) for lbl, w in zellen]
    return True


def _sichtbar(wo: str, zeilen: list[str], alle: list[str], lang: str,
              werte: list, fehler: list[str]) -> bool:
    """Sichtbare Zeilen vor Stundenverlauf und Ausblick: Warnzeilen, dann Werte (je Zeile
    einer) oder 'keine Werte', zuletzt ggf. die Vortag-Zeile (ohne Stundenverlauf steht
    sie direkt unter den Werten). Rueckgabe: 'keine Werte' gesehen."""
    keine = _je_sprache("vergleich.telegram.keine_werte")
    keine_gesehen = False
    for i, zeile in enumerate(zeilen):
        klar = _kanal_parser.telegram_klartext(zeile).strip()
        if tabellen.ist_vortag(klar) and i == len(zeilen) - 1:
            if not klar.startswith(t("telegram.vortag.zeile", lang, liste="")):
                fehler.append(f"Sprache: {wo}, '{klar}' (Kontosprache {lang})")
            continue
        if _wertzeile(wo, zeile, alle, 1, werte, fehler):
            continue
        if klar in keine.values():
            keine_gesehen = True
            if klar != keine[lang]:
                fehler.append(f"Sprache: {wo}, '{klar}' statt '{keine[lang]}' (Kontosprache {lang})")
        elif zeile.lstrip().startswith(_kanal_parser.AMPELPUNKTE):
            if werte:
                fehler.append(f"{wo}: Warnzeile '{klar}' steht nach den Werten (Warnungen zuerst)")
            if "<b>" not in zeile:
                fehler.append(f"{wo}: Warnzeile '{klar}' ohne fetten Namen")
        else:
            fehler.append(f"{wo}: unerwartete sichtbare Zeile '{klar}'")
    return keine_gesehen


def _aufklappbar(wo: str, zeilen: list[str], alle: list[str], lang: str,
                 werte: list, fehler: list[str]) -> dict:
    """Aufklappbarer Block: "Weitere Werte" + Werte, "ohne Wert: ...", "… +N"; danach
    (Quellen, Ersatzquellen) freier Text. Keine Tabelle, kein Ausblick (#3869, AC-2)."""
    weitere = _je_sprache("vergleich.telegram.weitere_werte")
    titel = set(tabellen.ausblick_titel().values()) | set(tabellen.verlauf_titel().values())
    ohne = {sp: t("vergleich.telegram.ohne_wert", sp, liste="") for sp in LANGS}
    out: dict = {"weitere": None, "ohne_wert": None, "plus": []}
    vorher = len(werte)
    frei = False
    if any("<pre>" in z for z in zeilen):
        fehler.append(f"{wo}: Tabelle im aufklappbaren Block (Tabellen stehen sichtbar)")
    for zeile in zeilen:
        klar = _kanal_parser.telegram_klartext(zeile).strip()
        if klar in titel:
            fehler.append(f"{wo}: '{klar}' steht im aufklappbaren Block statt sichtbar")
            continue
        if _sprache_von(klar, weitere):
            out["weitere"] = _sprache_von(klar, weitere)
            if len(werte) > vorher:
                fehler.append(f"{wo}: Kopf 'Weitere Werte' steht hinter aufklappbaren Werten")
            continue
        sp_ohne = next((s for s in LANGS if klar.startswith(ohne[s])), None)
        if sp_ohne:
            if out["ohne_wert"] is not None:
                fehler.append(f"{wo}: Hinweis '{klar}' ist die zweite Zeile 'ohne Wert' (eine je Ort)")
            else:
                out["ohne_wert"] = klar
            continue
        if klar.startswith("…"):
            out["plus"].append(_norm(klar))
            continue
        # Hinter Quellen-/Ersatzquellen-Hinweisen (freier Text) zaehlt nur noch eine Zeile
        # mit Wert-Symbol als Wert.
        if (not frei or _kanal_parser.wert_symbol(klar)[0]) and _wertzeile(wo, zeile, alle, 2, werte, fehler):
            if out["weitere"] is None:
                fehler.append(f"{wo}: aufklappbare Werte ohne Kopf '{weitere[lang]}'")
            continue
        frei = True
    if out["weitere"] is not None and len(werte) == vorher:
        fehler.append(f"{wo}: Kopf '{weitere[lang]}' ohne Werte")
    if out["weitere"] not in (None, lang):
        fehler.append(f"Sprache: {wo}, '{weitere[out['weitere']]}' statt '{weitere[lang]}' "
                      f"(Kontosprache {lang})")
    return out


def _plus_hinweise(wo: str, auf: dict, soll: dict, lang: str) -> list[str]:
    """"… +N" nur fuer nicht abbildbare Eintraege der Auswahl."""
    fehler: list[str] = []
    plus = _luecke(soll["unaufloesbar"], lang) if soll["unaufloesbar"] > 0 else None
    for h in auf["plus"]:
        if h != plus:
            fehler.append(f"{wo}: Hinweis '{h}' weicht ab; " + (
                f"erwartet '{plus}'" if plus else
                f"kein Hinweis '… +N' erwartet (nichts gekappt, ab Platz {ZEILE_1 + 1} stehen "
                "die Werte unter 'Weitere Werte')"))
    if plus and not auf["plus"]:
        fehler.append(f"{wo}: Hinweis '{plus}' fehlt (nicht abbildbare Eintraege der Auswahl)")
    return fehler


def _textregeln(wo: str, nachricht: str, lang: str) -> list[str]:
    """Regeln ueber den ganzen Text einer Ortsnachricht."""
    fehler: list[str] = []
    klar = _kanal_parser.telegram_klartext(nachricht)
    zeilen = [z.strip() for z in klar.split("\n")]
    if any(z.startswith("🟢") for z in zeilen):
        fehler.append(f"{wo}: gruener Ampelpunkt 🟢 (Hervorhebung nur ab gelb)")
    m = _AT_STUNDE.search(klar)
    if m:
        fehler.append(f"{wo}: Stundenmarke '{m.group(0)}' statt ' · 14 Uhr' / ' · 14:00'")
    m = _STUNDE_FREMD[lang].search(klar)
    if m:
        fehler.append(f"Sprache: {wo}, Stunde '{m.group(0)}' nicht in Kontosprache {lang}")
    warn = _warn_nicht_abrufbar()
    if any(z in warn.values() for z in zeilen):
        fehler.append(f"{wo}: Hinweis 'Warnungen nicht abrufbar' steht in der Ortsnachricht "
                      "(gehoert in die Kopf-Nachricht)")
    return fehler


def _ort_zusammensetzen(wo: str, nachrichten: list[str], lang: str) -> tuple[list[str], list[str], list[str]]:
    """(Verstoesse, sichtbare Zeilen, aufklappbare Zeilen) eines Ortes ueber alle seine
    Nachrichten (mehrere nur bei Ueberlaenge, #3869 AC-11)."""
    fehler: list[str] = []
    sichtbar: list[str] = []
    aufklappbar: list[str] = []
    bloecke = 0
    for nachricht in nachrichten:
        teile = _kanal_parser.orte_nachricht_zerlegen(nachricht)
        fehler += [f"{wo}: HTML ungueltig: {f}" for f in html_fehler(nachricht)]
        if teile["kopf_html"].strip() != f"<b>📍 {html.escape(teile['name'], quote=False)}</b>":
            fehler.append(f"{wo}: erste Zeile '{teile['kopf_html']}' statt '<b>📍 Name</b>'")
        laenge = tabellen.zeichen(nachricht)
        if laenge > tabellen.MAX_ZEICHEN:
            fehler.append(f"{wo}: Nachricht hat {laenge} Zeichen (hoechstens {tabellen.MAX_ZEICHEN})")
        if teile["danach"] or (bloecke and teile["sichtbar"]):
            fehler.append(f"{wo}: Text hinter dem aufklappbaren Block (der Block steht am Ende)")
        fehler += _textregeln(wo, nachricht, lang)
        bloecke += teile["bloecke"]
        sichtbar += teile["sichtbar"]
        aufklappbar += teile["aufklappbar"] or []
    if bloecke > 1:
        fehler.append(f"{wo}: {bloecke} aufklappbare Bloecke statt hoechstens einem")
    return fehler, sichtbar, aufklappbar


def _pruefe_ort(name: str, nachrichten: list[str], soll: dict, lang: str,
                ausblick_an: bool) -> tuple[list[str], list[str], list[str]]:
    """(Verstoesse, Hinweise, Kuerzel des Stundenverlaufs) eines Ortes."""
    wo = f"Ort '{name}'"
    fehler, sichtbar, aufklappbar = _ort_zusammensetzen(wo, nachrichten, lang)
    praefix = tuple(t("vergleich.ort.fehler", sp, fehler="") for sp in LANGS)
    if sichtbar and _kanal_parser.telegram_klartext(sichtbar[0]).strip().startswith(praefix):
        return fehler, [], []  # Abruf fehlgeschlagen: kein Werteblock
    alle = [lbl for sp in LANGS for lbl in _labels(list(PAAR_ZU_KEY.values()))[sp]]
    werte: list[tuple[str, str, int, bool]] = []
    teile = tabellen.gliedern(sichtbar)
    fehler += [f"{wo}: {f}" for f in teile["fehler"]]
    keine = _sichtbar(wo, teile["werte"], alle, lang, werte, fehler)
    auf = _aufklappbar(wo, aufklappbar, alle, lang, werte, fehler)
    f, kuerzel = tabellen.pruefe_stunden(wo, teile["stunden"], lang)
    fehler += f
    f, ausblick = tabellen.pruefe_ausblick(wo, teile["ausblick"], lang, ausblick_an)
    fehler += f
    fehlt = [z["key"] for z in soll["zeilen"]]
    if werte:
        f, fehlt = _pruefe_werte(wo, werte, soll, lang)
        fehler += f
        if keine:
            fehler.append(f"{wo}: 'keine Werte' steht neben Werten")
    elif not keine:
        fehler.append(f"{wo}: weder Werte noch der Hinweis 'keine Werte'")
    fehler += tabellen.pruefe_ohne_wert(wo, auf["ohne_wert"], soll, lang, fehlt=fehlt, kuerzel=kuerzel,
                                        ausblick=ausblick if ausblick_an else None)
    f, hinweise = tabellen.pruefe_vollstaendig(wo, auf["ohne_wert"], soll, lang, kuerzel,
                                               ausblick if ausblick_an and teile["ausblick"] else None)
    fehler += f
    fehler += _plus_hinweise(wo, auf, soll, lang)
    if fehlt and not soll["zaehlt_fehlende"]:
        namen = ", ".join(next(z["label"] for z in soll["zeilen"] if z["key"] == k) for k in fehlt)
        hinweise.append(f"{wo}: ohne Wert (Auswahl nie eingestellt, ohne Hinweis): {namen}")
    return fehler, hinweise, kuerzel


# --------------------------------------------------------------------------- #
# Zustellung
# --------------------------------------------------------------------------- #
def _ortsmenge(namen: list[str], soll: dict) -> list[str]:
    """Je Ort des Abos genau eine Nachricht, in Abo-Folge."""
    if not namen:
        return ["Keine Ortsnachricht ('📍 Name'): je Ort eine Nachricht erwartet (ADR-0134)"]
    fehler: list[str] = []
    doppelt = sorted({n for n in namen if namen.count(n) > 1})
    if doppelt:
        fehler.append(f"Ort(e) mit mehr als einer Nachricht: {doppelt}")
    ist = list(dict.fromkeys(namen))
    orte = soll.get("orte")
    if orte is None:
        if len(ist) != len(soll["ort_ids"]):
            fehler.append(f"{len(ist)} Ortsnachrichten statt {len(soll['ort_ids'])} "
                          "(location_ids des Abos)")
        return fehler
    fehlend = [o for o in orte if o not in ist]
    if fehlend:
        fehler.append(f"Ort(e) fehlen (keine Nachricht): {fehlend}")
    extra = [n for n in ist if n not in orte]
    if extra:
        fehler.append(f"Ort(e) nicht im Abo: {extra}")
    gemeinsam = [n for n in ist if n in orte]
    if gemeinsam != [o for o in orte if o in gemeinsam]:
        fehler.append(f"Ortsfolge {gemeinsam} statt {[o for o in orte if o in gemeinsam]} "
                      "(Folge des Abos)")
    return fehler


def _vergleich_wort(nachrichten: list[str], namen: list[str]) -> list[str]:
    """Orte-Briefing sagt nie "Vergleich"/"comparison" (Abo-/Ortsnamen ausgenommen)."""
    fehler: list[str] = []
    for i, n in enumerate(nachrichten, start=1):
        text = _kanal_parser.telegram_klartext(n)
        for name in sorted({x for x in namen if x}, key=len, reverse=True):
            text = text.replace(name, "")
        m = _VERGLEICH.search(text)
        if m:
            fehler.append(f"Nachricht {i}: Wort '{m.group(0)}' im Orte-Briefing (kein "
                          "'Vergleich'/'comparison', ADR-0134)")
    return fehler


def pruefe_telegram_orte(nachrichten: "list[str] | str", soll: dict, lang: str,
                         briefing: str | None = None) -> tuple[list[str], list[str]]:
    """(Verstoesse, Hinweise) einer Zustellung des Orte-Telegram-Briefings
    (Normalstil): Kopf-Nachricht + je Ort eine Nachricht, in dieser Folge."""
    hinweise: list[str] = []
    if soll.get("orte_unpruefbar"):
        hinweise.append(f"Ortsfolge nicht geprueft: {soll['orte_unpruefbar']}")
    if isinstance(nachrichten, str):
        nachrichten = [nachrichten]
    nachrichten = [n for n in nachrichten if n.strip()]
    if not nachrichten:
        return ["Keine Nachricht"], hinweise
    fehler: list[str] = []
    kopf = None if _kanal_parser.ist_ortsnachricht(nachrichten[0]) else nachrichten[0]
    if kopf is None:
        fehler.append("Kopf-Nachricht fehlt: die erste Nachricht ist schon eine Ortsnachricht")
    ausblick_an = bool(soll["ausblick_briefings"]) if briefing is None else briefing in soll["ausblick_briefings"]
    ortsnachrichten: list[str] = []
    for i, n in enumerate(nachrichten[1:] if kopf is not None else nachrichten,
                          start=2 if kopf is not None else 1):
        if not _kanal_parser.ist_ortsnachricht(n):
            erste = _kanal_parser.telegram_klartext(n).strip().split("\n")[0]
            fehler.append(f"Nachricht {i} ist keine Ortsnachricht (beginnt nicht mit '📍 Name'): "
                          f"'{erste[:80]}'")
            continue
        ortsnachrichten.append(n)
    gruppen, f = tabellen.ort_und_teile(ortsnachrichten, lang)
    fehler += f
    namen = [name for name, _teile in gruppen]
    spalten: list[list[str]] = []
    for name, teile in gruppen:
        f, h, kuerzel = _pruefe_ort(name, teile, soll, lang, ausblick_an)
        fehler += f
        hinweise += h
        spalten.append(kuerzel)
    if kopf is not None:
        fehler += [f"Kopf: HTML ungueltig: {f}" for f in html_fehler(kopf)]
        rumpf, bloecke, danach = tabellen.kopf_und_legende(kopf)
        fehler += _kopf(rumpf, soll, lang, briefing, namen)
        fehler += tabellen.pruefe_legende(bloecke, danach, spalten, lang)
    fehler += _ortsmenge(namen, soll)
    fehler += _vergleich_wort(nachrichten, [soll["abo_name"]] + namen + list(soll.get("orte") or []))
    return fehler, hinweise


# --------------------------------------------------------------------------- #
# Kurzstil = Orte-SMS
# --------------------------------------------------------------------------- #
def pruefe_kurzstil_orte(text: str, grenze: int = 160) -> list[str]:
    """Kurzstil: der Text ist die Orte-SMS (``O1 D15/19 W30@10 O2 ... +k Orte X?``,
    ``sms_format.md``), unuebersetzt. Geprueft: Laenge, Aufbau aus Ortsteilen
    ``O{n}`` in Folge, jedes Token ein Register-Kuerzel (ein uebersetztes oder
    fremdes Kuerzel ist ein Verstoss), kein Normalstil-Text."""
    fehler: list[str] = []
    text = text.strip()
    if len(text) > grenze:
        fehler.append(f"Laenge {len(text)} Zeichen ueber der Grenze {grenze}")
    titel = {t("vergleich.kopf.titel", sp) for sp in LANGS}
    if text.split(" ")[0] in titel or "\n" in text or _kanal_parser.ORT_PIN in text:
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
