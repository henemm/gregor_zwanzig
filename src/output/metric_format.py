"""Konsolidiertes Metrik-Format-Modul (Issue #1214, Scheibe 1).

SPEC: docs/specs/modules/issue_1214_metric_format_slice1_2.md

Buendelt vier reine Zugriffs-/Formatier-Funktionen als Single Source of Truth
statt der 6-8fach duplizierten Metrik-Formatierung/Ampel-Logik/Labels je
Kanal-Renderer:

- ``format_value(metric_id, value, style)`` — formatiert einen Wert anhand der
  Katalog-Definition (``decimals``, ``unit``, ``display_unit``).
- ``severity_for(metric_id, value)`` — kanonisches Ampel-Vokabular
  ``green/yellow/orange/red`` (oder ``None``) aus ``display_thresholds``.
- ``label(metric_id, style)`` — reiner Katalog-Passthrough fuer Labels.

Koexistenz-Strategie (Tech-Lead-Entscheidung, s. Spec): ``format_value`` ist
eine eigenstaendige, metric_id-gekeyte Implementierung; die bestehende,
unit-gekeyte ``metric_catalog.format_metric_value`` bleibt UNVERAENDERT
bestehen (kein Thin-Wrapper). ``severity_for`` ist bewusst eine eigenstaendige
Neuimplementierung derselben Band-Logik wie ``helpers._level_from_thresholds``
— ``helpers.ampel_level`` bleibt in dieser Scheibe unangetastet.
"""
from __future__ import annotations

from dataclasses import dataclass
from html import escape as _html_escape
from typing import Iterable, Optional

from app.day_window import DAY_WINDOW_END_HOUR, DAY_WINDOW_START_HOUR
from app.metric_catalog import LUECKEN_FELD, NULL_KEIN_WERT, get_metric, get_metric_by_col_key
from app.models import PrecipType, RiskLevel, ThunderLevel

# Beide ThunderLevel-Skalen wohnen seit der #1196-Nacharbeit in der
# Domaenenschicht (app/thunder_scale.py) -- der Zeitplaner braucht sie, darf
# aber keine Darstellungsschicht importieren (Waechter #1365). Re-Export hier
# haelt alle bestehenden `from output.metric_format import ...`-Stellen
# gueltig; die privaten Dicts _THUNDER_ORDER/_THUNDER_LABEL_VALUE ziehen mit.
#
# Issue #1680 S5b: `union_of_max_carriers` (S2) und `thunder_signal_label`/
# `THUNDER_SIGNAL_LABEL_DE` (S1) sind aus DEMSELBEN Grund nachgezogen -- die
# Gewitter-Vorschau baut ihren Herkunfts-Zusatz im Zeitplaner. Der Re-Export
# bindet DIESELBEN Objekte (insbesondere DIESELBE Dict-Instanz), keine Kopie:
# eine in-place-Mutation von `THUNDER_SIGNAL_LABEL_DE` wirkt deshalb ueber
# beide Modulnamen gleich.
from app.thunder_scale import (  # noqa: F401  (Re-Export, s.o.)
    _THUNDER_LABEL_VALUE,
    _THUNDER_ORDER,
    THUNDER_LABEL_DE,
    THUNDER_SIGNAL_LABEL_DE,
    mit_luecke,
    thunder_label_value,
    thunder_low_statement,
    thunder_low_statement_sentence,
    thunder_ordinal,
    thunder_signal_label,
    union_of_max_carriers,
)

__all__ = [
    "NO_VALUE",
    "format_value",
    # Issue #3707: gerundete Zahl ohne "-0".
    "round_text",
    "severity_for",
    "severity_from_thresholds",
    "escalate_pair_watch",
    "label",
    "cloud_emoji",
    "thunder_ordinal",
    "thunder_label_value",
    "thunder_level_from_signals",
    # Issue #2176: Re-Export der LOW-Aussage aus der Domaenenschicht.
    "thunder_low_statement",
    "thunder_low_statement_sentence",
    "THUNDER_LABEL_DE",
    "PRECIP_TYPE_LABEL_DE",
    "thunder_ampel_band",
    "max_thunder",
    # Issue #4081: Gewitterstufe und Tagesfuss der Telegram-Kurzform.
    "tagesfenster_gewitter",
    "tg_tagesfuss",
    # Issue #4091: Zeilenbildung der Trip-Mail aus dem Katalog.
    "nacht_wert",
    "in_fremder_spalte",
    "nacht_hinweis_minimum",
    # Issue #3260 S1b: die EINE Darstellung je Zelle.
    "Zelle",
    "darstellung",
    "stunden_marke_erlaubt",
    # Issue #4079: Formwahl der Orte-Zellen und Ausblick-Texte.
    "tageswort",
    "ausblick_zelle",
    "ausblick_zahl_text",
    "stunden_einfach",
    # Issue #3260 S3a: EINE Wortskala je Groesse.
    "wortstufe",
    "wort",
    # Issue #3260 S3b2: EINE Bewertung je Stundenzeile (Briefing + Pille).
    "zeilen_stufe",
    "gewitter_stufe",
    "mit_windrichtung",
    # Issue #4078: die Zellformatierung der Trip-Mail, des Alarms und der
    # Telegram-Schmalform (zog aus email/helpers.py).
    "fmt_val",

    # Issue #4080: die Wort-Saetze der Kurzfassung.
    "wolken_satz",
    "niederschlag_satz",
    "wind_satz",
    "gewitter_satz",
]

# Issue #1670: EIN "kein Wert"-Platzhalter fuer Trip- UND Compare-Mail.
NO_VALUE = "–"  # U+2013 EN DASH — Platzhalter bei fehlendem Wert
_NO_VALUE = NO_VALUE  # modulinterner Alt-Name (Bestandsaufrufer unten)

# Einheiten-Konvertierung fuer Metriken mit abweichender Anzeige-Einheit.
# Aktuell nur visibility (unit="m" -> display_unit="km", Faktor 1000).
_UNIT_CONVERSION: dict[tuple[str, str], float] = {
    ("m", "km"): 0.001,
}

# Suffixe ohne Trennleerzeichen (direkt an die Zahl geklebt).
# Issue #3707: "°" (Windrichtung roh) ebenfalls ohne Leerzeichen -> "131°".
_NO_SPACE_UNITS = ("°C", "°", "%")


def round_text(value: float, decimals: int = 0) -> str:
    """Runde ``value`` auf ``decimals`` Stellen, ohne negative Null (Issue #3707).

    ``-0.3`` und ``-0.5`` ergeben ``"0"`` (nicht ``"-0"``), ``-0.6`` bleibt
    ``"-1"``. Muster wie ``helpers.format_temp_span`` (#3015).
    """
    text = f"{float(value):.{decimals}f}"
    if text.startswith("-") and not text.strip("-0."):
        text = text[1:]
    return text


def ist_kein_wert(metric_id: object, value: float) -> bool:
    """#3936: ``NULL_KEIN_WERT`` (Schneefallgrenze) heisst bei gerundet <= 0
    "kein Wert" -- Regel fuer Tageswert und Text (ADR-0127)."""
    from app.metric_catalog import NULL_KEIN_WERT

    return metric_id in NULL_KEIN_WERT and float(round_text(value)) <= 0


def format_value(metric_id: str, value: Optional[float], style: str = "plain") -> str:
    """Formatiere ``value`` fuer die Metrik ``metric_id`` im gegebenen ``style``.

    Regeln (gegen den Katalog verifiziert, s. Spec AC-1):
    - ``value is None`` oder ``ist_kein_wert`` (#3936) -> ``"–"``.
    - Sonst: auf ``metric.decimals`` (Default 0) gerundet; ``display_unit``-
      Konvertierung (aktuell nur ``visibility``: m -> km) wird VOR dem Runden
      angewandt.
    - ``style="plain"``: Einheiten-Suffix wird angehaengt (``°C``/``%`` ohne
      Leerzeichen, alle anderen mit Leerzeichen).
    - ``style="bare"`` (Scheibe 3): reine, gerundete Zahl OHNE Einheiten-Suffix
      — fuer ``helpers.fmt_val``, wo die Einheit in der Spalten-Ueberschrift der
      Trip-Briefing-Tabelle steht, nicht in der Zelle. Rundungs-/Konvertierungs-
      Logik ist identisch zu ``style="plain"``, nur das Suffix entfaellt.

    Args:
        metric_id: Katalog-ID (z.B. "temperature", "wind", "visibility").
        value: Numerischer Wert oder None.
        style: Darstellungsstil. ``"plain"`` (mit Einheit) oder ``"bare"``
            (reine Zahl). Unbekannte Werte loesen ``ValueError`` aus (analog
            ``label()``).

    Returns:
        Formatierter String — mit Einheiten-Suffix bei ``"plain"``, ohne bei
        ``"bare"``.
    """
    if style not in ("plain", "bare"):
        raise ValueError(f"Unbekannter format-style: {style!r}")
    if value is None or ist_kein_wert(metric_id, value):
        return _NO_VALUE

    metric = get_metric(metric_id)
    decimals = metric.decimals if metric.decimals is not None else 0
    unit = metric.unit
    display_unit = metric.display_unit

    v = float(value)
    if display_unit and display_unit != unit:
        factor = _UNIT_CONVERSION.get((unit, display_unit))
        if factor is not None:
            v = v * factor
        unit = display_unit

    text = round_text(v, decimals)
    if style == "bare":
        return text
    return mit_einheit(text, unit)


def mit_einheit(text: str, unit: Optional[str]) -> str:
    """Setze Zahl-Text und Einheit zusammen (Issue #3762, eine Regel).

    Leere Einheit -> ``text``; ``°C``, ``°``, ``%`` ohne Leerzeichen
    (``"250°"``, ``"60%"``); alle anderen mit Leerzeichen (``"15 km/h"``).
    Einzige Stelle dieser Regel fuer Uebersicht, Vergleichstabelle und
    3-Tages-Ausblick.
    """
    if not unit:
        return text
    if unit in _NO_SPACE_UNITS:
        return f"{text}{unit}"
    return f"{text} {unit}"


def severity_for(metric_id: str, value: Optional[float], *, ampel: dict) -> Optional[str]:
    """Kanonisches Ampel-Band ``green/yellow/orange/red`` (oder ``None``).

    Issue #2792 S1c-1: liest die Schwellen aus dem durchgereichten,
    aufgeloesten Ampel-Objekt (``resolve_ampel(sub)``) statt aus dem Katalog.
    ``ampel`` ist Pflicht ohne Default: ein vergessenes Durchreichen soll laut
    scheitern statt still „allgemein" zu faerben. Die Band-Auswertung bleibt
    ``severity_from_thresholds`` (SSoT, Issue #1377 Scheibe A), gelesen ueber
    ``ampel_stufe`` (#3926: ``NULL_KEIN_WERT`` traegt keine Stufe).
    """
    from app.ampel import ampel_stufe
    return ampel_stufe(ampel, metric_id, value)


def severity_from_thresholds(thresholds: dict, value: Optional[float]) -> Optional[str]:
    """Reine Band-Auswertung eines ``display_thresholds``-Dicts.

    Issue #1377 Scheibe A: SSoT fuer ``severity_for`` UND
    ``helpers._level_from_thresholds`` — vorher implementierten beide
    dieselbe Logik zweimal.

    Aufwaerts (Keys ``yellow``/``orange``/``red``): ``value >= red`` ->
    "red", ``>= orange`` -> "orange", ``>= yellow`` -> "yellow".
    Abwaerts/invertiert (Keys ``yellow_lt``/``orange_lt``/``red_lt``):
    ``value < red_lt`` -> "red", ``< orange_lt`` -> "orange",
    ``< yellow_lt`` -> "yellow". Fuehrt eine Metrik beide Richtungen
    (z.B. Temperatur: Hitze UND Kaelte), gewinnt die SCHAERFERE der beiden
    ermittelten Stufen. Trifft keine Grenze: "green".

    ``value is None`` -> ``None``. Fehlen ALLE SECHS Schluessel (z.B.
    "pressure": leeres ``display_thresholds``-Dict) -> ebenfalls ``None`` —
    es gibt schlicht keine Ampel fuer diese Metrik, "green" waere hier ein
    irrefuehrender impliziter Default (F001-Fix, #1214: 100m Sicht duerfte
    niemals als gruen/unbedenklich gelten).
    """
    if value is None:
        return None
    red = thresholds.get("red")
    orange = thresholds.get("orange")
    yellow = thresholds.get("yellow")
    red_lt = thresholds.get("red_lt")
    orange_lt = thresholds.get("orange_lt")
    yellow_lt = thresholds.get("yellow_lt")
    if (
        red is None and orange is None and yellow is None
        and red_lt is None and orange_lt is None and yellow_lt is None
    ):
        # Keine Schwellen in irgendeiner Richtung hinterlegt -> None statt
        # eines irrefuehrenden "green"-Defaults.
        return None

    _STAGES = ("green", "yellow", "orange", "red")

    up_level = "green"
    if red is not None and value >= red:
        up_level = "red"
    elif orange is not None and value >= orange:
        up_level = "orange"
    elif yellow is not None and value >= yellow:
        up_level = "yellow"

    down_level = "green"
    if red_lt is not None and value < red_lt:
        down_level = "red"
    elif orange_lt is not None and value < orange_lt:
        down_level = "orange"
    elif yellow_lt is not None and value < yellow_lt:
        down_level = "yellow"

    return up_level if _STAGES.index(up_level) >= _STAGES.index(down_level) else down_level


# Issue #1927 Wiedereroeffnung (Spec fix_1927_risk_dot_kombi_regel S2,
# Revision v1.1): drei fest definierte, fachlich begruendete Metrik-Paare.
# Jedes Tupel-Element ist entweder ein einzelner Schluessel oder ein Tupel
# von Alternativ-Schluesseln (mind. einer davon muss "yellow" sein). Bewusst
# NICHT von den `col_key`-Namen aus metric_catalog.py abgeleitet -- eigenes,
# an dieser Stelle gepflegtes Vokabular (s. Spec Implementation Details).
# v1.1 (PO-Scope-Entscheid nach Adversary-Verdict BROKEN): das Nullgradgrenze-
# Paar (`freezing_level` ohne display_thresholds, strukturell trip-relativ)
# und die Schneehoehe-Alternative im dritten Paar (`snow_depth` ohne
# belegbare Ampel-Absolutschwelle) entfallen ersatzlos, siehe Spec Non-Goals.
_PAIR_WATCH_ESCALATIONS: tuple[tuple[object, object], ...] = (
    ("precipitation", "temperature"),
    ("thunder", ("wind", "gust")),
    ("visibility", "fresh_snow"),
)


def _side_is_yellow(severities: dict, side) -> bool:
    keys = side if isinstance(side, tuple) else (side,)
    return any(severities.get(key) == "yellow" for key in keys)


def escalate_pair_watch(severities: dict) -> Optional[str]:
    """Eskaliert eine Zeile von 'yellow' auf 'orange', wenn beide Partner
    eines der drei fest definierten Metrik-Paare gleichzeitig 'yellow' sind.

    ``severities`` ist ein Dict ``{metrik_schluessel: severity_string_oder_None}``.
    Liefert "orange" bei Treffer, sonst None -- keine weitere Eskalationsstufe
    (Spec Non-Goals, `fix_1927_risk_dot_kombi_regel.md`).
    """
    for left, right in _PAIR_WATCH_ESCALATIONS:
        if _side_is_yellow(severities, left) and _side_is_yellow(severities, right):
            return "orange"
    return None


_STUFEN_FOLGE = ("green", "yellow", "orange", "red")

#: Issue #3260 S3b2: Metriken des Stunden-Risikopunkts (Briefing-Zeile und
#: Etappen-Pille) -- die Metrikmenge der Pille steht nur hier.
_ZEILEN_METRIKEN = ("gust", "wind", "precipitation", "rain_probability", "visibility")
#: Nur Partner der Paar-Eskalation (faerben die Zeile allein nicht).
_PAAR_PARTNER = ("temperature", "fresh_snow")


def mit_windrichtung(stufe: Optional[str], row: Optional[dict], *, ampel: dict) -> Optional[str]:
    """Issue #3228: hoehere der beiden Stufen (``stufe`` und Windrichtungs-Ampel
    aus ``row["_wind_unerwuenscht_kmh"]``), nicht addiert. Ohne Seitenkanal
    bleibt ``stufe`` unveraendert. #3260 S3b2: zog aus ``email/helpers.py``
    hierher; helpers re-exportiert."""
    if not row or "_wind_unerwuenscht_kmh" not in row:
        return stufe
    richtung = severity_for("wind_direction", row["_wind_unerwuenscht_kmh"], ampel=ampel)
    return max((s for s in (stufe, richtung) if s is not None),
               key=_STUFEN_FOLGE.index, default=None)


def gewitter_stufe(wert, *, ampel: dict) -> Optional[str]:
    """Gewitter einer Stundenzeile: Stufenwort/Enum ueber ``thunder_color`` mit
    der Abo-Ampel; roher Zahlenwert (Legacy-Datenpfad #1425) > 20 rot, > 0
    orange; sonst ``None`` (keine Aussage)."""
    from app.ampel import thunder_color

    if isinstance(wert, str):
        stufe = ThunderLevel.__members__.get(wert.upper())
        band = thunder_color(stufe, ampel) if stufe is not None else None
        if band is not None:
            return band
    zahl = _als_zahl(wert)
    if zahl is None:
        return None
    # gz-thunder-scale: roher Zahlenwert (Legacy-Datenpfad #1425), keine diskrete Stufe -- bewusst kein thunder_ampel_band()
    if zahl > 20:
        return "red"
    return "orange" if zahl > 0 else None


def zeilen_stufe(row: dict, *, ampel: dict) -> str:
    """Issue #3260 S3b2: Stufe ``green|yellow|orange|red`` einer Stundenzeile
    (Katalog-Spaltenschluessel ``col_key``) -- der Stunden-Risikopunkt des
    Briefings und die Etappen-Pille. Schaerfste Stufe aus Boeen, Wind (inkl.
    Windrichtungs-Seitenkanal), Regen, Regen-Wahrscheinlichkeit, Sicht und
    Gewitter; eine gelbe Zeile eskaliert auf orange, wenn ein Metrik-Paar
    (``escalate_pair_watch``) beidseitig gelb ist. ``None`` bzw. ein fehlender
    Wert wird nicht bewertet (kein 0.0-Ersatz); leere Zeile = ``green``."""
    stufen = {
        mid: severity_for(mid, _als_zahl(row.get(get_metric(mid).col_key)), ampel=ampel)
        for mid in _ZEILEN_METRIKEN + _PAAR_PARTNER
    }
    stufen["wind"] = mit_windrichtung(stufen["wind"], row, ampel=ampel)
    stufen["thunder"] = gewitter_stufe(row.get(get_metric("thunder").col_key), ampel=ampel)
    worst = max((stufen[mid] for mid in _ZEILEN_METRIKEN + ("thunder",) if stufen[mid]),
                default="green", key=_STUFEN_FOLGE.index)
    if worst == "yellow" and escalate_pair_watch(stufen) == "orange":
        return "orange"
    return worst


def label(metric_id: str, style: str = "label_de") -> str:
    """Reiner Katalog-Passthrough fuer Labels.

    ``style="label_de"`` -> ``metric.label_de``,
    ``style="compact_label"`` -> ``metric.compact_label``,
    ``style="col_label"`` -> ``metric.col_label``.
    """
    metric = get_metric(metric_id)
    if style == "label_de":
        return metric.label_de
    if style == "compact_label":
        return metric.compact_label
    if style == "col_label":
        return metric.col_label
    raise ValueError(f"Unbekannter label-style: {style!r}")


def cloud_emoji(pct: Optional[float]) -> str:
    """Kanonisches Wolken-Emoji (Issue #1214 Scheibe 6, PO-Entscheidung 2026-07-12).

    Skala ``<=10 ☀️ / <=30 🌤️ / <=70 ⛅ / <=90 🌥️ / >90 ☁️`` — vormals die
    Mail-Skala aus ``email/helpers.py::fmt_val``; wird mit dieser Scheibe zur
    produktweiten Wahrheit fuer alle Konsumenten (Mail, Kompakt-Zusammenfassung,
    Sonnen-Emoji-Fallback). ``None`` -> ``_NO_VALUE`` ("–"), konsistent mit
    ``format_value``. Aufrufer mit abweichender Alt-Semantik fuer ``None``
    (z.B. der Wolken-Rueckfall in ``wetter_emoji`` -> "?") behalten ihren eigenen
    Guard VOR dem Aufruf dieser Funktion.
    """
    if pct is None:
        return _NO_VALUE
    return _wolken_stufe(pct)[1]


def nacht_emoji(cloud_pct: Optional[float]) -> str:
    """Nacht-Emoji nach Wolken % (Katalog ``NACHT_EMOJI_STUFEN``, Obergrenzen
    ausschliesslich). Fehlend = klare Nacht, ``NaN`` = bedeckt. Issue #4042."""
    from app.metric_catalog import NACHT_EMOJI_STUFEN

    if cloud_pct is None:
        return NACHT_EMOJI_STUFEN[0][1]
    return next(e for g, e in NACHT_EMOJI_STUFEN if g is None or cloud_pct < g)


def dni_emoji(dni_wm2: float) -> str:
    """Tag-Emoji nach Direktstrahlung (Katalog ``DNI_EMOJI_STUFEN``); ``NaN``
    faellt auf die letzte Stufe. Issue #4042."""
    from app.metric_catalog import DNI_EMOJI_STUFEN

    return next(
        e for g, strikt, e in DNI_EMOJI_STUFEN
        if g is None or (dni_wm2 > g if strikt else dni_wm2 >= g)
    )


def wetter_emoji(
    *,
    is_day: Optional[int] = None,
    dni_wm2: Optional[float] = None,
    wmo_code: Optional[int] = None,
    cloud_pct: Optional[float] = None,
) -> str:
    """Zentrales Wetter-Emoji (vormals ``weather_metrics.get_weather_emoji``,
    #4077). Kette: WMO-Code (Katalog ``WMO_EMOJI``) vor Nacht (``is_day=0``)
    vor Tag mit DNI vor Wolken %; ohne Wolkenwert im Rueckfall ``"?"``."""
    from app.metric_catalog import WMO_EMOJI

    if wmo_code is not None and wmo_code in WMO_EMOJI:
        return WMO_EMOJI[wmo_code]
    if is_day is not None and is_day == 0:
        return nacht_emoji(cloud_pct)
    if is_day == 1 and dni_wm2 is not None:
        return dni_emoji(dni_wm2)
    return "?" if cloud_pct is None else cloud_emoji(cloud_pct)


def wetter_symbol(
    cloud_total_pct: Optional[float],
    precip_mm: Optional[float],
    temp_c: Optional[float],
) -> str:
    """Wettersymbol des Altwegs: Niederschlag (Regen/Schnee) vor Wolken, fehlende
    Wolken ``"?"``. Grenzen aus dem Katalog. Issue #4042."""
    from app.metric_catalog import (
        SYMBOL_NIEDERSCHLAG_UEBER_MM,
        SYMBOL_REGEN,
        SYMBOL_SCHNEE,
        SYMBOL_SCHNEE_UNTER_C,
        SYMBOL_WOLKEN_STUFEN,
    )

    if precip_mm is not None and precip_mm > SYMBOL_NIEDERSCHLAG_UEBER_MM:
        if temp_c is not None and temp_c < SYMBOL_SCHNEE_UNTER_C:
            return SYMBOL_SCHNEE
        return SYMBOL_REGEN
    if cloud_total_pct is None:
        return "?"
    return next(e for g, e in SYMBOL_WOLKEN_STUFEN
                if g is None or cloud_total_pct < g)


def vortag_richtung(metric_id: str, delta: float) -> Optional[bool]:
    """Richtung der Vortags-Abweichung im Altweg: ``None`` = nicht spuerbar
    (Betrag nicht ueber ``VORTAG_ALTWEG_SPUERBAR_UEBER``), sonst ``True`` =
    hoeher, ``False`` = tiefer. Issue #4043."""
    from app.metric_catalog import VORTAG_ALTWEG_SPUERBAR_UEBER

    if abs(delta) > VORTAG_ALTWEG_SPUERBAR_UEBER[metric_id]:
        return delta > 0
    return None


def briefing_regen_angekuendigt(precip_mm: Optional[float]) -> bool:
    """Regen im Briefing angekuendigt (ab ``BRIEFING_REGEN_ANGEKUENDIGT_AB_MM``
    einschliesslich); fehlend = nein. Issue #4043."""
    from app.metric_catalog import BRIEFING_REGEN_ANGEKUENDIGT_AB_MM

    return precip_mm is not None and precip_mm >= BRIEFING_REGEN_ANGEKUENDIGT_AB_MM


def trend_notiz_spuerbar(metric_id: str, wert: float) -> bool:
    """Trend-Hinweis des Report-Planers faellig (Wert ueber
    ``TREND_NOTIZ_UEBER``). Issue #4043."""
    from app.metric_catalog import TREND_NOTIZ_UEBER

    return wert > TREND_NOTIZ_UEBER[metric_id]


# --- Issue #4095 (#4019): Ableitungen aus Katalog-Eigenschaften der Dienste ---

def _katalog_eintrag(metric_id: object):
    from app.metric_catalog import _METRICS_BY_ID

    return _METRICS_BY_ID.get(metric_id) if isinstance(metric_id, str) else None


def vortag_feld(metric_id: object) -> Optional[str]:
    """Feld des DayComparisonEntry dieser Metrik (= hat Richtungswort);
    unbekannt oder ohne Vortagsvergleich: ``None``."""
    m = _katalog_eintrag(metric_id)
    return m.vortag_feld if m is not None else None


def pille_rang(metric_id: object) -> Optional[int]:
    """Issue #4092: Rang der Trip-Mail-Pille; ``None`` = keine Pille."""
    m = _katalog_eintrag(metric_id)
    return m.pille_rang if m is not None else None


def pille_klasse(metric_id: object) -> Optional[int]:
    """Issue #4092: 1 = Ereignis (mit Uhrzeit), 2 = Bereich/Kontext."""
    m = _katalog_eintrag(metric_id)
    return m.pille_klasse if m is not None else None


def pille_aggregation(metric_id: object) -> Optional[tuple]:
    """Issue #4092: (Feld, gefuehlt-Praefix, Nachkommastellen) der Spannen-Pille."""
    m = _katalog_eintrag(metric_id)
    return m.pille_aggregation if m is not None else None


def pille_form(metric_id: object) -> Optional[str]:
    """Issue #4092: Darstellungsname des Pillenbaus (nie eine Kennung)."""
    m = _katalog_eintrag(metric_id)
    return m.pille_form if m is not None else None


def pille_reihenfolge() -> list[str]:
    """Issue #4092: Kennungen mit Pille, nach Rang."""
    from app.metric_catalog import _METRICS

    return [m.id for m in sorted((m for m in _METRICS if m.pille_rang is not None),
                                 key=lambda m: m.pille_rang)]


def vortag_verdraengte(metric_ids: Iterable[str]) -> frozenset:
    """Kennungen, die eine der vorhandenen Metriken im Vortagssatz verdraengt
    (gefuehlte Temperatur verdraengt Temperatur)."""
    verdraengt: set[str] = set()
    for mid in metric_ids:
        m = _katalog_eintrag(mid)
        if m is not None:
            verdraengt.update(m.vortag_verdraengt)
    return frozenset(verdraengt)


def drilldown_metrik(token: object) -> Optional[str]:
    """Telegram-Button-Token (``thunder``/``wind``/``precip``) -> Kennung."""
    from app.metric_catalog import _METRICS

    return next((m.id for m in _METRICS if token and m.drilldown_token == token), None)


def aufzaehlungs_felder() -> dict:
    """Stundenfeld (``dp_field``) -> Enum-Klasse aus ``app.models`` fuer jede
    Metrik mit ``aufzaehlung``."""
    import app.models as modelle
    from app.metric_catalog import _METRICS

    return {m.dp_field: getattr(modelle, m.aufzaehlung) for m in _METRICS if m.aufzaehlung}


def in_windzelle(metric_id: object) -> bool:
    """Richtung steht bei Zusammenfuehrung in der Windzelle (keine eigene Spalte).

    Issue #4107: abgeleitet aus ``in_spalte_von == "wind"`` (eine Quelle)."""
    m = _katalog_eintrag(metric_id)
    return bool(m is not None and m.in_spalte_von == "wind")


def tiefst_quelle(metric_id: object) -> str:
    """Issue #4094: Tiefstwert-Quelle ("min" | "gefuehlt"); sonst ``""``."""
    m = _katalog_eintrag(metric_id)
    return m.tiefst_quelle if m is not None else ""


def ist_stufenwert(metric_id: object) -> bool:
    """Issue #4094: Stundenwert ist eine Stufe (Ordinale), keine Zahl."""
    m = _katalog_eintrag(metric_id)
    return bool(m is not None and m.stufenwert)


def traegt_hagel(metric_id: object) -> bool:
    """Issue #4094: Alarm dieser Metrik traegt das Hagel-Kennzeichen."""
    m = _katalog_eintrag(metric_id)
    return bool(m is not None and m.hagel_aussage)


def ampel_seite_label(metric_id: object) -> str:
    """Issue #4094: i18n-Schluessel der Ampel-Seitenbeschriftung; sonst ``""``."""
    m = _katalog_eintrag(metric_id)
    return m.ampel_seite_label if m is not None else ""


def invers_min_ampel_metrik(symbol: object) -> Optional[str]:
    """SMS-Kuerzel eines Invers-Min-Tokens mit Ampel-Leser -> Kennung."""
    from app.metric_catalog import _METRICS

    return next((m.id for m in _METRICS
                 if symbol and m.invers_min_ampel and m.sms_code == symbol), None)


# --- Issue #4093: Spalten der Mails aus Katalog-Eigenschaften ---

def _nach_rang(feld: str) -> tuple[str, ...]:
    from app.metric_catalog import _METRICS

    mit_rang = [m for m in _METRICS if getattr(m, feld) is not None]
    return tuple(m.id for m in sorted(mit_rang, key=lambda m: getattr(m, feld)))


def ausblick_grundmenge() -> tuple[str, ...]:
    """Feste Groessen des 3-Tages-Ausblicks ohne Auswahl, nach ``ausblick_rang``."""
    return _nach_rang("ausblick_rang")


def stunden_grundauswahl() -> tuple[str, ...]:
    """Stunden-Grundauswahl eines nie eingestellten Vergleichs, nach ``stunden_grundrang``."""
    return _nach_rang("stunden_grundrang")


def stunden_alt_schluessel() -> dict[str, str]:
    """Historischer Kurzschluessel der Orte-Stundenauswahl -> Kennung (frische
    Kopie, Folge der bisherigen Tabelle)."""
    from app.metric_catalog import _STUNDEN_ALT_SCHLUESSEL

    return dict(_STUNDEN_ALT_SCHLUESSEL)


def metrik_zu_spalte(col_key: object) -> Optional[str]:
    """Spaltenschluessel der Trip-Mail -> Kennung; unbekannt: ``None``."""
    from app.metric_catalog import _METRICS_BY_COL_KEY

    m = _METRICS_BY_COL_KEY.get(col_key) if isinstance(col_key, str) else None
    return m.id if m is not None else None


def zell_sonderform(metric_id: object) -> Optional[str]:
    """Darstellungsname der Sonderzelle (``gewitter``, ``wind_mit_richtung``) oder ``None``."""
    m = _katalog_eintrag(metric_id)
    return (m.zell_sonderform or None) if m is not None else None


def zell_sonderform_je_spalte(col_key: object) -> Optional[str]:
    """Wie ``zell_sonderform``, ueber den Spaltenschluessel."""
    return zell_sonderform(metrik_zu_spalte(col_key))


def stunden_formen() -> dict[str, str]:
    """Kennung -> Zellform der Orte-Stundenspalte (nur abweichende Spalten)."""
    from app.metric_catalog import _METRICS

    return {m.id: m.stunden_form for m in _METRICS if m.stunden_form}


def stunden_stufen_formen() -> dict[str, str]:
    """Kennung -> abweichende Ampel-Formel der Orte-Stundenspalte."""
    from app.metric_catalog import _METRICS

    return {m.id: m.stunden_stufen_form for m in _METRICS if m.stunden_stufen_form}


def _wolken_stufe(pct: float) -> tuple:
    """Zeile der Katalog-Skala ``WOLKEN_STUFEN`` (#3260: EINE Skala fuer
    Wolken-Symbol und ASCII-Wortstufe)."""
    from app.metric_catalog import WOLKEN_STUFEN

    return next(s for s in WOLKEN_STUFEN if s[0] is None or pct <= s[0])


# ---------------------------------------------------------------------------
# Issue #3260 S1b: Ampelpunkt-Markup und die EINE Darstellungsfunktion
# ---------------------------------------------------------------------------

# Issue #759: 4-stufiger Ampelpunkt fuer Wind/Boen/Regen/Regenwahrscheinlichkeit.
# Issue #1222: Kreis-Emojis durch gestylte CSS-Dots ersetzt (kein Emoji mehr
# in E-Mails). Palette (fill, ring) je Level, Ring an _risk_dot (html.py)
# angelehnt, um Gelb/Amber erweitert. Fix #1801 S2: groesserer Punktabstand
# orange<->rot (Karminrot statt Violett, PO-Entscheid 2026-08-14).
# #3260: zog aus ``email/helpers.py`` hierher; helpers re-exportiert.
_AMPEL_DOT_COLORS = {
    "green":  ("#15803d", "rgba(21,128,61,0.18)"),
    "yellow": ("#d69500", "rgba(214,149,0,0.20)"),
    "orange": ("#d4530a", "rgba(212,83,10,0.20)"),
    "red":    ("#a8104a", "rgba(168,16,74,0.22)"),
}

# Issue #1475 Nachbesserung (Punkt 2b): Farbe des zweiten, aeusseren Rings, der
# ausschliesslich Hagel kennzeichnet. Bewusst Violett (G_ALERT_L4) — die einzige
# Farbe der Palette, die in KEINER Ampelstufe vorkommt.
_HAIL_RING_COLOR = "rgba(109,40,217,0.55)"


def _ampel_dot_css(level: str, hail: bool = False) -> str:
    """CSS-Dot (Ring-Optik) fuer eine Ampelstufe — Vorbild `_risk_dot` (html.py).

    Issue #1475 Nachbesserung: bei ``hail=True`` bekommt der Punkt EINEN
    zusaetzlichen, aeusseren box-shadow-Layer (Doppelring) — rein deskriptives
    Hagel-Kennzeichen, ohne Handlungsempfehlung (ADR-0007). Bei ``hail=False``
    bleibt die Ausgabe zeichengleich zum bisherigen Stand.
    """
    fill, ring = _AMPEL_DOT_COLORS[level]
    shadow = f"0 0 0 3px {ring}"
    if hail:
        shadow = f"{shadow}, 0 0 0 6px {_HAIL_RING_COLOR}"
    return (
        f'<span style="display:inline-block;width:10px;height:10px;'
        f'border-radius:50%;background:{fill};'
        f'box-shadow:{shadow};"></span>'
    )


@dataclass(frozen=True)
class Zelle:
    """Eine dargestellte Zelle (Spec feat_3260_s1b Nr. 2)."""

    text: str               # Klartext-/Telegram-/ASCII-taugliche Fassung
    html: str               # fertiger HTML-Zellinhalt (escaped Text oder Punkt)
    form: str               # zahl | wort | symbol | ampelpunkt | kompass
    stufe: Optional[str]    # green|yellow|orange|red aus der Abo-Ampel


def _als_zahl(wert) -> Optional[float]:
    try:
        return float(wert)
    except (TypeError, ValueError):
        return None


def messwerte(metric_id: str, punkte: Iterable) -> list:
    """(Wert, Zeitpunkt) je Datenpunkt aus dem Katalogfeld ``dp_field``.

    Fehlende Werte fallen weg, bei ``NULL_KEIN_WERT`` auch Werte <= 0
    (Issue #2799 S7b2b, Entscheid 4)."""
    from app.metric_catalog import NULL_KEIN_WERT
    feld = get_metric(metric_id).dp_field
    paare = [(getattr(dp, feld, None), dp.ts) for dp in punkte]
    return [(w, ts) for w, ts in paare
            if w is not None and not (metric_id in NULL_KEIN_WERT and w <= 0)]


def tagesgrenze_m(metric_id: str, tageswerte: Iterable, stundenwerte: Iterable,
                  *, ampel: dict) -> Optional[tuple[int, Optional[int]]]:
    """Issue #3934: Hoehengrenze des Tages (Nullgrad-, Schneefallgrenze) in
    ganzen m ueber Meer, EINE Regel fuer alle Kanaele (ADR-0095).

    ``stundenwerte`` zeitlich sortiert; erst runden, dann waehlen: schaerfster
    Stundenwert, wenn er gelb oder schlechter ist, sonst (oder ohne Marker
    ``bezug_m``) der kleinste, je die frueheste Stunde; ohne Stundenwerte der
    kleinste Tageswert. ``NULL_KEIN_WERT``: nur Werte > 0 zaehlen.
    Rueckgabe ``(Zahl, Position in stundenwerte)``, Position ``None`` beim
    Tageswert; ``None`` = keine Anzeige."""
    from app.ampel import ampel_schaerfe, gelb_oder_schlechter, schlimmster_index
    from app.metric_catalog import NULL_KEIN_WERT

    def ganze_meter(werte: Iterable) -> list[tuple[int, int]]:
        paare = [(round(w), i) for i, w in enumerate(werte) if w is not None]
        return [(w, i) for w, i in paare if w > 0 or metric_id not in NULL_KEIN_WERT]

    stunden = ganze_meter(stundenwerte)
    if not stunden:
        tag = min(ganze_meter(tageswerte), default=None)
        return None if tag is None else (tag[0], None)
    if "bezug_m" in ampel:
        scharf = stunden[schlimmster_index(
            [w for w, _i in stunden], lambda w: ampel_schaerfe(ampel, metric_id, w))]
        if gelb_oder_schlechter(ampel, metric_id, scharf[0]):
            return scharf
    return min(stunden)


def hat_luecke(groesse: object, punkt: object) -> bool:
    """Fehlen an diesem Stundenpunkt die Daten der Groesse (#3903, ``LUECKEN_FELD``)?"""
    return bool(getattr(punkt, LUECKEN_FELD.get(groesse, ""), False))


def _stufe(metric_id: str, wert, *, ampel: Optional[dict]) -> Optional[str]:
    """Ampelstufe aus der Abo-Ampel; Gewitter ueber ``thunder_color``. Ohne
    Ampel (``None``, reine Textfassung) keine Stufe."""
    from app.ampel import thunder_color

    if ampel is None:
        return None
    if metric_id == "thunder":
        try:
            return thunder_color(None if wert is None else ThunderLevel(wert), ampel)
        except ValueError:
            return None
    return severity_for(metric_id, _als_zahl(wert), ampel=ampel)


_VERGLEICHE = {"<": lambda w, g: w < g, "<=": lambda w, g: w <= g,
               ">=": lambda w, g: w >= g}


def wortstufe(skala: str, wert) -> Optional[str]:
    """Stufenschluessel von ``wert`` in der Katalog-Skala ``skala``
    (``metric_catalog.WORTSKALEN``, #3260 S3a). ``None`` (bzw. <= 0 bei
    Skalen mit Null-Stufe) ergibt die Null-Stufe oder ``None``."""
    from app.metric_catalog import WORTSKALEN

    s = WORTSKALEN[skala]
    zahl = _als_zahl(wert)
    if zahl is None or (s.null is not None and zahl <= 0):
        return s.null
    pruef = _VERGLEICHE[s.vergleich]
    return next(stufe for grenze, stufe in s.stufen if grenze is None or pruef(zahl, grenze))


def wort(skala: str, wert, lang: str = "de") -> str:
    """Wort der Stufe von ``wert`` in ``skala``; ohne Stufe "–"."""
    from app.metric_catalog import WORTSKALEN
    from i18n import t

    stufe = wortstufe(skala, wert)
    return _NO_VALUE if stufe is None else t(WORTSKALEN[skala].praefix + stufe, lang)


def _wortskalen() -> dict:
    """Name aus ``metric_catalog.WORTSKALA`` -> Wortfunktion ``(wert, lang)``."""
    from i18n import t

    from app.metric_catalog import WORTSKALEN
    from app.thunder_scale import thunder_label

    return {
        **{name: (lambda v, lang, _n=name: wort(_n, v, lang)) for name in WORTSKALEN},
        "wolken": lambda v, lang: t(_wolken_stufe(_als_zahl(v))[2], lang),
        "gewitter": lambda v, lang: thunder_label(v, lang=lang),
    }


def _wort(metric_id: str, wert, wertart: str, lang: str) -> str:
    from app.metric_catalog import WORTSKALA

    skalen = WORTSKALA.get(metric_id, {})
    name = skalen.get(wertart) or next(iter(skalen.values()), None)
    if name is None:
        return _zahl_text(metric_id, wert)
    return _wortskalen()[name](wert, lang)


def _symbol(metric_id: str, wert, wertart: str, lang: str) -> str:
    from app.metric_catalog import WORTSKALA

    if WORTSKALA.get(metric_id, {}).get(wertart) == "wolken":
        return cloud_emoji(_als_zahl(wert))
    return wetter_emoji(is_day=None, dni_wm2=_als_zahl(wert), wmo_code=None, cloud_pct=None)


def tages_summe_grundauswahl() -> list[str]:
    """Grundauswahl der Tages-Summe als frische Liste (#4096); ein Aufrufer,
    der sie veraendert, veraendert nie die des naechsten."""
    from app.metric_catalog import TAGES_SUMME_GRUNDAUSWAHL

    return list(TAGES_SUMME_GRUNDAUSWAHL)


def alarm_alt_schluessel() -> dict[str, Optional[str]]:
    """Alt-Schluessel -> Alarm-Name (``None`` = verwerfen), Reihenfolge des
    Katalogs (#1981, #4096)."""
    from app.metric_catalog import ALARM_ALT_SCHLUESSEL

    return ALARM_ALT_SCHLUESSEL


def abgeleitete_groessen() -> tuple[tuple[str, str], ...]:
    """``(abgeleitete Groesse, Elterngroesse)`` in Ableitungs-Reihenfolge
    (#1484/#1728, #4096)."""
    from app.metric_catalog import ABGELEITETE_GROESSEN

    return ABGELEITETE_GROESSEN


def himmelsrichtung(grad, *, lang: str = "en", leer: str = "") -> str:
    """Windrichtung in Grad als 8-Sektor-Kompass-Text (#4076).

    ``None`` liefert ``leer``; sonst ganze Grad mod 360, auf den 45er-Sektor
    gerundet. Unbekannte Sprache faellt auf EN zurueck."""
    from app.metric_catalog import KOMPASS_SEKTOREN

    if grad is None:
        return leer
    sektoren = KOMPASS_SEKTOREN.get(lang, KOMPASS_SEKTOREN["en"])
    return sektoren[round((int(grad) % 360) / 45) % 8]


def _kompass(metric_id: str, wert, wertart: str, lang: str) -> str:
    return himmelsrichtung(_als_zahl(wert)) or str(wert)


def _zahl_text(metric_id: str, wert, wertart: str = "stunde", lang: str = "de") -> str:
    zahl = _als_zahl(wert)
    return str(wert) if zahl is None else format_value(metric_id, zahl, style="plain")


_FORM_TEXT = {"zahl": _zahl_text, "wort": _wort, "symbol": _symbol, "kompass": _kompass,
              "ampelpunkt": _wort}


def darstellung(
    metric_id: str, wert, *, stelle: str, ausgabeart: str, fmt: Optional[str],
    ampel: Optional[dict], wertart: str = "stunde", lang: str = "de",
) -> Zelle:
    """Die EINE Darstellung eines Metrik-Werts (ADR-0127 Nr. 2, #3260 S1b).

    Die Form kommt allein aus ``metric_catalog.form(metric_id, stelle,
    ausgabeart, fmt, wertart)`` (Sonnenstunden: Stundenwert Symbol, Tageswert
    Wort), die Stufe aus der uebergebenen Abo-Ampel (``resolve_ampel``), das
    Wort aus ``WORTSKALA`` je Wertart. Kein Aufrufer waehlt die Form selbst;
    ``Zelle.text`` traegt bei einem Ampelpunkt die Wortstufe (Textfassung
    derselben Aussage).

    ``ampel=None`` ist nur fuer reine Textfassungen ohne Stufe erlaubt
    (``Zelle.stufe`` bleibt ``None``). Verlangt der Katalog an dieser Stelle
    einen Ampelpunkt und fehlt die Ampel, scheitert der Aufruf absichtlich laut
    mit ``ValueError`` -- kein stiller Rueckfall auf eine Vorgabe-Ampel und
    keine farblose Zelle (ADR-0106, „kein stilles allgemein")."""
    from app.metric_catalog import form as katalog_form

    form = katalog_form(metric_id, stelle, ausgabeart, fmt, wertart)
    if form == "ampelpunkt" and ampel is None:
        raise ValueError(f"darstellung({metric_id!r}): Ampelpunkt braucht die Abo-Ampel")  # i18n-log
    if wert is None:
        return Zelle(_NO_VALUE, _NO_VALUE, form, None)
    stufe = _stufe(metric_id, wert, ampel=ampel)
    text = _FORM_TEXT[form](metric_id, wert, wertart, lang)
    if form == "ampelpunkt":
        html = _ampel_dot_css(stufe) if stufe else _NO_VALUE
    else:
        html = _html_escape(text)
    return Zelle(text, html, form, stufe)


def tageswort(metric_id: object, zahl: float, lang: str = "de") -> Optional[str]:
    """Einfach-Form eines TAGESwerts (Ausblick, Orte-Uebersicht) oder ``None``
    (= die Groesse hat dort keine Einfach-Form, Rueckfall Zahl; #2049, #4079).
    Textfassung (Klartext/Telegram); Form allein aus ``darstellung``."""
    if not isinstance(metric_id, str):
        return None
    zelle = darstellung(metric_id, zahl, stelle="outlook", ausgabeart="text",
                        fmt="simplified", ampel=None, wertart="tag", lang=lang)
    return None if zelle.form == "zahl" else zelle.text


def ausblick_zelle(wert, spalte: dict, *, lang: str, ausgabeart: str,
                   ampel: Optional[dict]) -> Optional[Zelle]:
    """Einfach-Zelle einer Ausblick-Spalte je Ausgabeart (#3260 S1b, #4079):
    HTML Ampelpunkt bzw. Symbol, Nur-Text/Telegram Wort/Symbol, Kompakt (ASCII)
    Wort. ``None`` = Roh bzw. nicht numerisch (eigene Zellformatierung)."""
    import logging

    metric_id = spalte.get("metric_id")
    if (wert is None or spalte.get("friendly") is not True
            or spalte.get("kind") in ("ordinal", "enum") or not isinstance(metric_id, str)):
        return None
    try:
        zahl = float(wert)
    except (TypeError, ValueError):
        return None
    zelle = darstellung(metric_id, zahl, stelle="outlook", ausgabeart=ausgabeart,
                        fmt="simplified", ampel=ampel, wertart="tag", lang=lang)
    if zelle.form != "zahl":
        return zelle
    logging.getLogger(__name__).warning(
        "ausblick_zelle: %r ist als Einfach markiert, hat hier aber "  # i18n-log
        "keine Wortform — Rueckfall auf die Rohzahl. Faehigkeitsliste "
        "(metric_catalog.OUTLOOK_FRIENDLY_CAPABLE) und Formtabelle "
        "(metric_catalog.STELLEN_FORMEN) sind auseinandergelaufen (#2049 AC-4).",
        metric_id,
    )
    return None


def ausblick_zahl_text(zahl: float, spalte: dict) -> str:
    """Rohzahl-Zelle einer Ausblick-Spalte (#4079): ``NO_VALUE`` fuer einen
    Nicht-Wert (#3936), sonst gerundet ohne negative Null (#3707) mit Einheit
    nach ``mit_einheit`` (#3762)."""
    if ist_kein_wert(spalte.get("metric_id"), zahl):
        return _NO_VALUE
    text = round_text(zahl, int(spalte.get("decimals") or 0))
    return mit_einheit(text, spalte.get("unit") or "")


def stunden_einfach(metric_id: object, wert, formate: Optional[dict], *, ausgabeart: str,
                    ampel: dict, lang: str = "de") -> Optional[str]:
    """Einfach-Zelle einer Stundenspalte (#3097, #4079) je Ausgabeart ``html``
    (Ampelpunkt bzw. Symbol), ``text`` (Wort/Symbol) oder ``telegram``
    (wie HTML, Ampelpunkt als Emoji, #3869 B3); ``None`` = Roh."""
    if wert is None or not (formate or {}).get(metric_id):
        return None
    zelle = darstellung(metric_id, wert, stelle="hourly",
                        ausgabeart="text" if ausgabeart == "text" else "html",
                        fmt="simplified", ampel=ampel, lang=lang)
    if ausgabeart == "telegram":
        from output.renderers.telegram_blocks import tabellen_zelle

        return tabellen_zelle(zelle)
    return zelle.html if ausgabeart == "html" else zelle.text


def stunden_marke_erlaubt(metric_id: object) -> bool:
    """Traegt Einfach im Orte-Telegram die Stunden-Marke ``@h``? (Katalog
    ``STUNDEN_MARKE``)."""
    from app.metric_catalog import STUNDEN_MARKE

    return metric_id in STUNDEN_MARKE


def stundenwert_zaehlt(metric_id: object, wert: object) -> bool:
    """Zaehlt ein Stundenwert fuer die Stunden-Token (Beginn@h, Spitze@h)?

    ``None`` zaehlt nie; Groessen in ``STUNDENWERT_NUR_UEBER_NULL`` (Katalog)
    nur ueber null; alle anderen (z. B. Sichtweite, Nullgradgrenze, gefuehlte
    Temperatur) mit jedem Wert. Issue #4039.
    """
    from app.metric_catalog import STUNDENWERT_NUR_UEBER_NULL

    if wert is None:
        return False
    if metric_id in STUNDENWERT_NUR_UEBER_NULL:
        return wert > 0
    return True


def anzeige_zaehlt(metric_id: object, wert: object) -> bool:
    """Erscheint die Zeile einer Groesse (Trip-Adapter)?

    ``None`` nie; Groessen in ``ANZEIGE_NUR_UEBER_NULL`` (Katalog) nur ueber
    null; alle anderen mit jedem Wert. Issue #4040.
    """
    from app.metric_catalog import ANZEIGE_NUR_UEBER_NULL

    if wert is None:
        return False
    if metric_id in ANZEIGE_NUR_UEBER_NULL:
        return wert > 0
    return True


def spitze_zaehlt(wert: object) -> bool:
    """Zaehlt der Spitzenwert eines Stunden-Tokens? ``None`` nie, sonst nur
    ueber null (kennungsfrei: die Token-Aufrufer kennen nur Symbole). #4040."""
    if wert is None:
        return False
    return wert > 0


def stufe_ab_gelb(stufe: object) -> bool:
    """Ist die Ampelstufe Gelb oder schlechter? (``app.ampel``). #4040."""
    from app.ampel import _GELB_ODER_SCHLECHTER

    return stufe in _GELB_ODER_SCHLECHTER

def bereich_verletzt(metric_id: str, wert: Optional[float]) -> Optional[str]:
    """Bereichstext ``"unten..oben"``, wenn ``wert`` ausserhalb des plausiblen
    Bereichs liegt (Katalog ``PLAUSIBEL_BEREICH``, Grenzen eingeschlossen), sonst
    ``None``.

    Ein fehlender Wert verletzt nichts, ``NaN`` immer. Kennung ohne Bereich:
    ``KeyError``. Issue #4041.
    """
    from app.metric_catalog import PLAUSIBEL_BEREICH

    unten, oben = PLAUSIBEL_BEREICH[metric_id]
    if wert is None or unten <= wert <= oben:
        return None
    return f"{unten}..{oben}"


def vorhersage_unsicher(pct: Optional[float]) -> bool:
    """Liegt die Vorhersage-Sicherheit unter ``VORHERSAGE_UNSICHER_UNTER_PCT``
    (Katalog)? Unbekannt (``None``) gilt nicht als unsicher. Issue #4044."""
    from app.metric_catalog import VORHERSAGE_UNSICHER_UNTER_PCT

    return pct is not None and pct < VORHERSAGE_UNSICHER_UNTER_PCT


def aufklappen_lohnt(metric_id: str, wert: Optional[float]) -> bool:
    """Erreicht der Tageswert die Grenze fuer den Detail-Knopf (Katalog
    ``AUFKLAPPEN_AB``, einschliesslich)? ``None`` nie. Kennung ohne Grenze:
    ``KeyError``. Issue #4044."""
    from app.metric_catalog import AUFKLAPPEN_AB

    grenze = AUFKLAPPEN_AB[metric_id]
    return wert is not None and wert >= grenze


def regen_spitze_sticht_heraus(spitze: float, schnitt: float) -> bool:
    """Ist die staerkste Stunde mindestens das ``REGEN_SPITZE_AB_SCHNITT_FAKTOR``-
    fache des Stundenschnitts (Katalog)? Bei Schnitt 0 nie. Issue #4044."""
    from app.metric_catalog import REGEN_SPITZE_AB_SCHNITT_FAKTOR

    return schnitt > 0 and spitze >= schnitt * REGEN_SPITZE_AB_SCHNITT_FAKTOR


# Issue #4082: Risikostufe der Risiko-Bewertung je kanonischem Gewitter-
# Ordinal (``thunder_ordinal``: NONE/unbekannt=0, LOW=1, MED=2, HIGH=3) --
# Daten statt Zweige, ohne eigene Kopie der Stufenskala (Waechter #1480).
_GEWITTER_RISIKO_JE_ORDINAL: tuple = (
    None, RiskLevel.LOW, RiskLevel.MODERATE, RiskLevel.HIGH,
)


def gewitter_risiko_stufe(level: object) -> Optional[RiskLevel]:
    """Risikostufe zu einer Gewitterstufe; ``None``/``NONE``/unbekannt ->
    ``None`` (kein Risiko). Issue #4082."""
    return _GEWITTER_RISIKO_JE_ORDINAL[thunder_ordinal(level)]


def _schwellen(metric_id: str, feld: str) -> dict:
    """``risk_thresholds``/``exposition_risk_thresholds`` einer Metrik, beim
    Aufruf aus dem Katalog gelesen; unbekannte Kennung -> ``{}``."""
    try:
        return getattr(get_metric(metric_id), feld) or {}
    except (KeyError, AttributeError):
        return {}


def risiko_stufe(metric_id: str, wert: Optional[float]) -> Optional[RiskLevel]:
    """Risikostufe eines Werts gegen die ``risk_thresholds`` des Katalogs:
    zuerst ``high_lt`` (hoch unterhalb, ``<``), dann ``high`` (``>``), dann
    ``medium`` (``>=``). ``None``, unbekannte Kennung oder leere Schwellen ->
    ``None``. Issue #4082."""
    if wert is None:
        return None
    rt = _schwellen(metric_id, "risk_thresholds")
    if "high_lt" in rt and wert < rt["high_lt"]:
        return RiskLevel.HIGH
    if "high" in rt and wert > rt["high"]:
        return RiskLevel.HIGH
    if "medium" in rt and wert >= rt["medium"]:
        return RiskLevel.MODERATE
    return None


def exposition_risiko_stufe(
    wind_kmh: Optional[float], boe_kmh: Optional[float],
) -> Optional[RiskLevel]:
    """Risikostufe auf exponierten Abschnitten: Wind und Boee je gegen die
    ``exposition_risk_thresholds`` des Katalogs (``>=``). Irgendeine
    Hochgrenze -> HIGH, sonst irgendeine Mittelgrenze -> MODERATE, sonst
    ``None``; ``None``-Werte und fehlende Schwellen zaehlen nicht. Issue #4082."""
    paare = [(_schwellen(mid, "exposition_risk_thresholds"), wert)
             for mid, wert in (("wind", wind_kmh), ("gust", boe_kmh))
             if wert is not None]
    if any("high" in et and wert >= et["high"] for et, wert in paare):
        return RiskLevel.HIGH
    if any("medium" in et and wert >= et["medium"] for et, wert in paare):
        return RiskLevel.MODERATE
    return None




# THUNDER_LABEL_DE liegt seit #2176 in `app/thunder_scale.py` (Domaenenschicht)
# und wird oben unveraendert re-exportiert -- `thunder_low_statement()` haengt
# das Stufenwort an und darf dafuer keine Darstellungsschicht importieren.


# Geteilte deutsche Beschriftung der Niederschlagsart (Issue #2134, analog zu
# THUNDER_LABEL_DE). Der Ad-hoc-Abruf einer Groesse mit ``dp_field ==
# "precip_type"`` liefert sonst den internen Enum-Bezeichner (``SNOW``), der
# fuer einen Wanderer keine Aussage ist. Schluessel ist das Enum-Mitglied;
# weil ``PrecipType`` ein ``str``-Enum mit Name == Wert ist, findet auch ein
# roher String aus dem Snapshot-Roundtrip ("SNOW") seinen Eintrag.
PRECIP_TYPE_LABEL_DE: dict[PrecipType, str] = {
    PrecipType.RAIN: "Regen",
    PrecipType.SNOW: "Schnee",
    PrecipType.MIXED: "Schneeregen",
    PrecipType.FREEZING_RAIN: "gefrierender Regen",
}


# Issue #3139: EINE Wortquelle fuer die Niederschlagsart in Trip-Mail,
# Telegram und Orts-Vergleich (Katalog ``vergleich.niederschlagsart.*``).
_PRECIP_TYPE_KEYS = frozenset({"RAIN", "SNOW", "MIXED", "FREEZING_RAIN"})


def precip_type_label(v, *, lang: str = "de") -> str:
    """Niederschlagsart (Enum oder roher String) -> Wort in ``lang``.

    ``None`` oder unbekannter Wert liefert ``NO_VALUE``."""
    if v is None:
        return NO_VALUE
    key = (v.value if hasattr(v, "value") else str(v)).upper()
    if key not in _PRECIP_TYPE_KEYS:
        return NO_VALUE
    from i18n import t
    return t(f"vergleich.niederschlagsart.{key.lower()}", lang)


# Einzige Quelle Stufe -> Ampelband (Issue #1491, ADR-0025). Konsumenten
# (Trip-Stundentabelle und Ortsvergleich) leiten Kreisfarbe UND Zell-Toenung
# aus dieser einen Zuordnung ab statt eigener Kopien.
_THUNDER_AMPEL_BAND: dict[ThunderLevel, str] = {
    ThunderLevel.NONE: "green",
    ThunderLevel.LOW: "yellow",
    ThunderLevel.MED: "orange",
    ThunderLevel.HIGH: "red",
}


def thunder_ampel_band(level: Optional[ThunderLevel]) -> Optional[str]:
    """Ordnet eine ``ThunderLevel``-Stufe ihrem Ampelband zu
    (``green``/``yellow``/``orange``/``red``).

    ``None`` (keine Gewitteraussage) liefert ``None`` — Aufrufer zeigen dafuer
    einen Strich, NIEMALS ein Ampelband ("keine Aussage" != "keine Gefahr",
    Issue #1491 AC-1).
    """
    if level is None:
        return None
    return _THUNDER_AMPEL_BAND.get(level)


def max_thunder(levels: Iterable[ThunderLevel]) -> ThunderLevel:
    """Liefert das hoechste ``ThunderLevel`` aus ``levels`` (kanonische Ordnung).

    Nacktes ``max()`` waere alphabetisch falsch (``"NONE" > "MED" > "LOW" > "HIGH"``).
    """
    return max(levels, key=thunder_ordinal)


def nacht_wert(metric_def, values: list):
    """#4091: Nacht-Aggregat eines 2h-Blocks aus dem Katalog.

    ``nacht_aggregation`` "stufe_max" = hoechste Stufe, "letzter" = letzter
    Wert; sonst Regelfall: mehrere Aggregationen inkl. ``min`` -> ``min``,
    ansonsten ``default_aggregations[0]`` (min/max/sum/avg, sonst erster Wert).
    """
    art = metric_def.nacht_aggregation
    if art == "stufe_max":
        return max_thunder(values)
    if art == "letzter":
        return values[-1]
    aggs = metric_def.default_aggregations
    agg = "min" if len(aggs) > 1 and "min" in aggs else aggs[0]
    if agg == "min":
        return min(values)
    if agg == "max":
        return max(values)
    if agg == "sum":
        return sum(values)
    if agg == "avg":
        return sum(values) / len(values)
    return values[0]


def in_fremder_spalte(dc) -> frozenset[str]:
    """#4091: Kennungen, die in der Spalte einer anderen Groesse erscheinen.

    Eigene Groesse aktiv im wirksamen Format ``scale`` (Aufloesung
    ``app.loader._resolve_format_mode``) und Gastgeber ``in_spalte_von`` aktiv.
    """
    from app.loader import _resolve_format_mode
    from app.metric_catalog import _METRICS_BY_ID

    aktiv = {mc.metric_id for mc in dc.metrics if mc.enabled}
    gaeste: set[str] = set()
    for mc in dc.metrics:
        definition = _METRICS_BY_ID.get(mc.metric_id)  # unbekannt: nie Gast
        gastgeber = definition.in_spalte_von if definition else ""
        if not mc.enabled or not gastgeber or gastgeber not in aktiv:
            continue
        modus = _resolve_format_mode({
            "format_mode": getattr(mc, "format_mode", None),
            "use_friendly_format": getattr(mc, "use_friendly_format", True),
        }, mc.metric_id)
        if modus == "scale":
            gaeste.add(mc.metric_id)
    return frozenset(gaeste)


def nacht_hinweis_minimum(dc) -> bool:
    """#4091: eine aktive Groesse traegt ``nacht_hinweis_minimum`` (Hinweis
    "Minimum im 2h-Block" unter dem Nachtblock)."""
    from app.metric_catalog import _METRICS_BY_ID

    return any(mc.enabled and getattr(_METRICS_BY_ID.get(mc.metric_id), "nacht_hinweis_minimum", False)
               for mc in dc.metrics)


# Blitzdichte-Schwellen (Blitze/km²/3h), Beleg: ECMWF Forecast User Guide
# §8.1.13 Lightning (https://confluence.ecmwf.int/spaces/FUG/pages/673550914/
# Section+8.1.13+Lightning). 0,075 ("mittel"->"schwer") ist NICHT publiziert,
# s. Spec Known Limitations.
_LIGHTNING_LOW_MIN = 0.003
_LIGHTNING_MED_MIN = 0.015
_LIGHTNING_HIGH_MIN = 0.075

# Blitzpotenzial-Schwellen: seit Issue #1679 region-abhaengig, siehe
# `app.model_registry.LPI_THRESHOLDS_JKG`/`lpi_thresholds_jkg()`. Keine
# globale Konstante mehr hier -- ein Aufrufer ohne aufgeloeste Region
# bekommt bewusst KEIN Signal statt einer falschen Schwelle.


def _thunder_level_from_ladder(
    value: float, low_min: float, med_min: float, high_min: float,
) -> ThunderLevel:
    """Uebersetzt EINEN Messwert anhand einer Drei-Schwellen-Leiter in ein
    ThunderLevel (>=high_min -> HIGH, >=med_min -> MED, >=low_min -> LOW,
    sonst NONE). Geteilt von Blitzdichte UND Blitzpotenzial (Issue #1474c,
    DRY-Pflicht #1481) -- jedes Signal bringt nur seine eigenen vier
    Schwellenwerte mit, die Leiter selbst existiert genau einmal, damit ein
    kuenftiges fuenftes Signal mit derselben Struktur andockt, ohne eine
    weitere Kopie der if/elif-Kette zu erzeugen."""
    if value >= high_min:
        return ThunderLevel.HIGH
    if value >= med_min:
        return ThunderLevel.MED
    if value >= low_min:
        return ThunderLevel.LOW
    return ThunderLevel.NONE


# Umkehrung der kanonischen Ordnung (thunder_scale.thunder_ordinal) --
# abgeleitet statt handgeschrieben, damit eine kuenftige fuenfte Stufe nicht
# an zwei Stellen gepflegt werden muss.
_THUNDER_JE_ORDINAL = {thunder_ordinal(stufe): stufe for stufe in ThunderLevel}


def _gedaempft_durch_cin(
    basis: ThunderLevel, cin_jkg: Optional[float]
) -> ThunderLevel:
    """Daempft eine CAPE-Stufe anhand der Konvektionshemmung CIN (#1679;
    Baender auf ICON umgestellt mit #1896).

    Drei Baender aus der ICON-naechsten publizierten Quelle -- ECMWF Technical
    Memorandum No. 852 (Groenemeijer, Pucik, Tsonevsky, Bechtold 2019), Fig. 2:
    *"CIN (hatched areas where CIN > 50 J/kg, contour at CIN = 100 J/kg)"*.
    Betrag < 50 laesst die Leiter voll zaehlen, bis EINSCHLIESSLICH 100 faellt
    genau eine Stufe, darueber greift die STAERKERE von "eine Stufe" und
    "Deckel LOW"; der Grenzwert gehoert immer ins staerker daempfende Band.
    Das oberste Band ist bewusst kein reiner Deckel: ein absoluter Deckel
    neben einem relativen Band ist an der 100er-Naht nicht monoton -- eine
    Basis LOW faellt bei 100 auf NONE und wuerde bei MEHR Hemmung wieder auf
    LOW angehoben (Adversary-Befund F001). Ein Band "CAPE traegt gar nichts
    bei" gibt es NICHT -- dafuer kennt die Quelle keinen Stuetzpunkt.

    Warum 50 nur EINE Stufe nimmt statt auf LOW zu deckeln: TM 852 rechnet
    pseudoadiabatisch, ICON reversibel, und reversible CIN ist betragsmaessig
    GROESSER (TM 852 Abschnitt 4.3.3; Murdzek, Markowski, Richardson, Kumjian
    2021, J. Atmos. Sci. 78(10)) -- ohne festen Umrechnungsfaktor. Die
    1:1-Lesart wuerde zu frueh daempfen; dem begegnet die STRUKTUR der Kaskade.

    Unbekanntes CIN (``None``, strukturell bei Meteo-France/AROME; ebenso der
    DWD-Fehlwert -999,9, VOR dieser Funktion zu ``None`` gefiltert,
    `dwd.py:206`/`:240`, `dwd_eu.py:261`) faellt auf die Notbremse "hoechstens
    LOW" -- NICHT auf "kein Deckel": eine fehlende Hemmungsangabe ist keine
    schwache Hemmung.

    Vorzeichen ist MODELLABHAENGIG, GRIB2 (Parameter 0/7/7 der WMO-Registry)
    legt keines fest. Der DWD (ICON-D2/ICON-EU) liefert ``cin_ml`` POSITIV:
    `src/atm_phy_nwp/mo_opt_nwp_diagnostics.f90:3957-3958`, ``! make CIN
    positive`` gefolgt von ``ABS(...)``; GFS/US-Modelle liefern negativ.
    Deshalb vergleicht diese Funktion den BETRAG (Issue #1760).

    🔴 Verbleibende Einschraenkung (#1896, loest die des #1760 ab): naechste
    belegte Quelle, KEINE ICON-Eichung. TM 852 teilt mit ICON die 50-hPa-
    Mischschicht und den Verzicht auf Entrainment, nicht die Adiabatik --
    Richtung belegt (s.o.), Betrag unbekannt; "ICON rechnet reversibel" fusst
    allein auf TM 852 Table 1. Eigene Eichung fruehestens nach der Saison 2027
    (Archivluecke, s. `fix_1896_cin_baender_icon.md`).

    CIN ist Ausloese-Filter, kein Schweremass (Rasmussen & Blanchard 1998) --
    diese Funktion daempft deshalb ausschliesslich und hebt nie an.
    """
    if cin_jkg is None:
        return min(basis, ThunderLevel.LOW, key=thunder_ordinal)
    betrag = abs(cin_jkg)
    if betrag < 50:
        return basis
    eine_stufe = _THUNDER_JE_ORDINAL[max(thunder_ordinal(basis) - 1, 0)]
    if betrag <= 100:
        return eine_stufe
    return min(eine_stufe, ThunderLevel.LOW, key=thunder_ordinal)


def _signal_levels(
    wettercode_level: Optional[ThunderLevel],
    lightning_density: Optional[float],
    cape_jkg: Optional[float],
    lightning_potential_jkg: Optional[float] = None,
    *,
    cape_threshold_jkg: Optional[float],
    cape_med_min: Optional[float],
    cape_high_min: Optional[float],
    cin_jkg: Optional[float],
    lpi_low_min: Optional[float],
    lpi_med_min: Optional[float],
    lpi_high_min: Optional[float],
) -> dict[str, ThunderLevel]:
    """Die EINZELsignale der Fusion, je Zutat unter festem Schluessel
    (Issue #1680 S1). Ein Signal, das nichts beitraegt (Wert fehlt ODER seine
    Leiter ist unkalibriert), erscheint GAR NICHT -- "keine Aussage" ist kein
    Eintrag mit Stufe ``NONE``.

    Ausgelagert aus ``thunder_level_from_signals()``, damit die Stufe UND ihre
    Herkunft aus EINER Rechnung stammen (keine zweite Fusionsregel neben der
    kanonischen, ADR-0025).
    """
    levels: dict[str, ThunderLevel] = {}

    if wettercode_level is not None:
        levels["wettercode"] = wettercode_level

    if lightning_density is not None:
        levels["blitzdichte"] = _thunder_level_from_ladder(
            lightning_density, _LIGHTNING_LOW_MIN, _LIGHTNING_MED_MIN, _LIGHTNING_HIGH_MIN,
        )

    if (cape_jkg is not None
            and cape_threshold_jkg is not None
            and cape_med_min is not None
            and cape_high_min is not None):
        levels["cape"] = _gedaempft_durch_cin(
            _thunder_level_from_ladder(
                cape_jkg, cape_threshold_jkg, cape_med_min, cape_high_min,
            ),
            cin_jkg,
        )

    if (lightning_potential_jkg is not None
            and lpi_low_min is not None
            and lpi_med_min is not None
            and lpi_high_min is not None):
        levels["blitzpotenzial"] = _thunder_level_from_ladder(
            lightning_potential_jkg, lpi_low_min, lpi_med_min, lpi_high_min,
        )

    return levels


def thunder_signal_carriers(
    wettercode_level: Optional[ThunderLevel],
    lightning_density: Optional[float],
    cape_jkg: Optional[float],
    lightning_potential_jkg: Optional[float] = None,
    *,
    cape_threshold_jkg: Optional[float],
    cape_med_min: Optional[float],
    cape_high_min: Optional[float],
    cin_jkg: Optional[float],
    lpi_low_min: Optional[float],
    lpi_med_min: Optional[float],
    lpi_high_min: Optional[float],
) -> list[str]:
    """Die Zutaten, die die fusionierte Stufe TRAGEN (Issue #1680 S1).

    Dieselben Argumente wie ``thunder_level_from_signals()`` -- absichtlich
    eine zweite Funktion statt eines Rueckgabetyp-Wechsels, damit die Signatur
    der Fusion unveraendert bleibt.

    Genannt wird JEDE Zutat, die die Hoechststufe erreicht (PO-Entscheidung
    (ii)): es wird kein Gewinner gekuert, die interne Pruefreihenfolge ist
    damit keine Produktaussage. ``NONE`` liefert eine LEERE Liste -- "kein
    Gewitter" hat keine Herkunft ("— · CAPE" waere ein Widerspruch, Spec AC-3).
    """
    levels = _signal_levels(
        wettercode_level, lightning_density, cape_jkg, lightning_potential_jkg,
        cape_threshold_jkg=cape_threshold_jkg, cape_med_min=cape_med_min,
        cape_high_min=cape_high_min, cin_jkg=cin_jkg, lpi_low_min=lpi_low_min,
        lpi_med_min=lpi_med_min, lpi_high_min=lpi_high_min,
    )
    if not levels:
        return []
    top = max_thunder(levels.values())
    if top == ThunderLevel.NONE:
        return []
    return [name for name, stufe in levels.items() if stufe == top]


def thunder_level_from_signals(
    wettercode_level: Optional[ThunderLevel],
    lightning_density: Optional[float],
    cape_jkg: Optional[float],
    lightning_potential_jkg: Optional[float] = None,
    *,
    cape_threshold_jkg: Optional[float],
    cape_med_min: Optional[float],
    cape_high_min: Optional[float],
    cin_jkg: Optional[float],
    lpi_low_min: Optional[float],
    lpi_med_min: Optional[float],
    lpi_high_min: Optional[float],
) -> Optional[ThunderLevel]:
    """Fusioniert Gewittersignale zu EINEM ``ThunderLevel`` (Issue #1474 Abschnitt 3,
    erweitert um Issue #1474c, #1592 C1).

    Jedes Signal wird EIGENSTAENDIG uebersetzt (keine Sonderlogik fuer die
    Blitzdichte, damit ein kuenftiges Signal mit derselben Struktur andockt).
    Die Fusion liefert das schaerfste vorhandene Signal (``max_thunder()``
    ueber die NICHT-``None``-Einzelsignale). Sind ALLE vier Signale ``None``,
    liefert sie ``None`` ("keine Aussage" != "keine Gefahr", Spec AC-7).

    ``cape_threshold_jkg`` ist die geeichte, modell-/gebietsabhaengige
    Schwelle (``app.model_registry.cape_threshold_jkg()``) -- KEYWORD-ONLY
    OHNE DEFAULT (Issue #1592 C1): ein Aufrufer, der die Modell-Herkunft
    nicht aufloest und den Parameter vergisst, bricht mit ``TypeError``
    statt still auf Bestandsverhalten zurueckzufallen (kein Anschein von
    "geprueft", wo nichts geprueft wurde). Ist sie ``None`` (Herkunft
    unbekannt ODER keine Kalibrierung fuer die Kombination), traegt CAPE
    KEIN Signal zur Fusion bei -- unabhaengig von seinem Wert ("keine
    Aussage" statt "geprueft, unauffaellig", Spec Abschnitt 3).

    Seit Issue #1679 (CIN-Teil) laeuft CAPE ueber die dreisprossige Leiter
    ``cape_threshold_jkg``/``cape_med_min``/``cape_high_min``
    (``model_registry.cape_ladder_thresholds_jkg()``) und wird anschliessend
    durch die Konvektionshemmung ``cin_jkg`` gedaempft
    (``_gedaempft_durch_cin()``). Alle drei sind ebenso KEYWORD-ONLY OHNE
    DEFAULT; fehlt EINE der drei Sprossen, traegt CAPE KEIN Signal bei --
    dieselbe Alles-oder-nichts-Regel wie beim Blitzpotenzial, kein stiller
    Rueckfall auf eine binaere Ersatzpruefung.

    Damit ist die fruehere pauschale Deckelung "CAPE erreicht hoechstens
    ``LOW``, eskaliert NIE" (Issue #1474, ``feat_1474`` AC-6) auf die beiden
    CIN-Baender "grosser Deckel" und "unbekannt" eingeschraenkt: bei
    schwacher oder moderater Hemmung erreicht CAPE jetzt ``MED``/``HIGH``.

    Das Blitzpotenzial (DWD ICON-D2/ICON-EU LPI, J/kg) ist das vierte Signal
    seit Issue #1474c -- eigene Schwellenleiter, weil es eine andere Groesse
    auf einer anderen Skala ist als die Blitzdichte (#1419 Abs. 3.1,
    ADR-0025). Seit Issue #1679 kommt diese Leiter gebietsabhaengig aus
    ``app.model_registry.lpi_thresholds_jkg()`` und wird als
    ``lpi_low_min``/``lpi_med_min``/``lpi_high_min`` hereingereicht --
    KEYWORD-ONLY OHNE DEFAULT, exakt wie ``cape_threshold_jkg``. Ist auch
    nur eine der drei ``None`` (Gebiet unbekannt ODER keine Kalibrierung,
    z.B. FR), traegt das Blitzpotenzial KEIN Signal zur Fusion bei.

    Issue #1680 S1: die Einzelsignale entstehen seither in ``_signal_levels()``
    -- gleiche Regeln, gleicher Rueckgabewert, nur zusaetzlich unter ihrem
    Signalnamen abrufbar (``thunder_signal_carriers()``).
    """
    signals = _signal_levels(
        wettercode_level, lightning_density, cape_jkg, lightning_potential_jkg,
        cape_threshold_jkg=cape_threshold_jkg, cape_med_min=cape_med_min,
        cape_high_min=cape_high_min, cin_jkg=cin_jkg, lpi_low_min=lpi_low_min,
        lpi_med_min=lpi_med_min, lpi_high_min=lpi_high_min,
    )
    if not signals:
        return None
    return max_thunder(signals.values())


# ---------------------------------------------------------------------------
# Hagel-Kennzeichen (#1475 S5a, Epic #1419)
#
# BEWUSST getrennt von der Gewitterstufe: Hagel ist ein dreiwertiges Flag
# (ja/unbekannt/nein), keine vierstufige Leiter — deshalb KEIN Andocken an
# `_thunder_level_from_ladder` und KEIN Eingang in `thunder_level_from_signals`
# (Spec AC-3).
# ---------------------------------------------------------------------------

def hail_priority(values: Iterable[Optional[bool]]) -> Optional[bool]:
    """Aggregiert Hagel-Kennzeichen nach der Prioritaet ja > unbekannt > nein.

    Erwartet die ROHEN (nicht vorgefilterten) Werte — ein blosses
    ``any()``/``max()`` waere bei einer Mischung aus ``True``/``None``/``False``
    falsch (Spec Known Limitations Punkt 3). Eine leere Liste liefert ``None``
    ("keine Aussage", nicht "nein").
    """
    vals = list(values)
    if any(v is True for v in vals):
        return True
    if any(v is None for v in vals):
        return None
    if vals:
        return False
    return None


# `format_hail_note` wohnt seit #2205 in `app/thunder_scale.py` (Domaenen-
# schicht): der Nacht-Halbsatz der Gewitter-Vorschau (`app/day_window.py`,
# vom Zeitplaner aufgerufen) braucht denselben Wortlaut. Re-Export haelt alle
# bestehenden `from output.metric_format import format_hail_note` gueltig.
from app.thunder_scale import format_hail_note  # noqa: E402,F401


def gewitter_stufenwort(zelle: str) -> str:
    """Issue #3840: Stufenwort einer Gewitterzelle fuer schmale Tabellen --
    ``⚡mittel · CAPE · Hagel: ja`` -> ``mittel``; ``leicht@11(hoch@15)`` -> die
    Spitze ``hoch``; Uhrzeit, Herkunft und Hagel stehen als Vermerk daneben.
    Das Lueckenzeichen ``?`` der Zelle bleibt am Wort (#3903)."""
    import re as _re

    kern = zelle.replace("?", "").split(" · ")[0].lstrip("⚡")
    spitze = _re.search(r"\(([^@)]+)", kern)
    wort = (spitze.group(1) if spitze else kern.split("@")[0]).strip() or NO_VALUE
    return mit_luecke(wort, "?" in zelle)


def ausblick_wert(metric_id: str, zelle: str, spalten_einheit: str) -> str:
    """Issue #3840: Zelle des gedrehten Telegram-Ausblicks ohne Einheit -- die
    Einheit steht im Zeilennamen (``MetricDefinition.ausblick_einheit``). Weicht
    die Spalteneinheit von der Anzeigeeinheit des Katalogs ab (Sicht m -> km),
    rechnet ``format_value`` um. Groessen ohne Einheit im Namen bleiben roh."""
    from app.metric_catalog import get_metric

    try:
        m = get_metric(metric_id)
    except KeyError:
        return zelle
    ziel = m.ausblick_einheit
    if not ziel or not spalten_einheit:
        return zelle
    # Einheit als ganzes Token: "9000 m" bzw. "69%" -- nie "12.5 km" -> "12.5 k".
    wert = zelle[:-len(spalten_einheit)]
    if not zelle.endswith(spalten_einheit) or not (
            wert.endswith(" ") or wert[-1:].isdigit()):
        return zelle
    wert = wert.rstrip()
    anzeige = m.display_unit or m.unit
    if spalten_einheit != anzeige:
        try:
            wert = format_value(metric_id, float(wert), style="plain")
        except ValueError:
            return wert
        wert = wert.removesuffix(anzeige).rstrip()
    return wert


def konfidenz_stufe(pct: float) -> str:
    """Stufe der Konfidenz: ``hoch`` / ``mittel`` ab den Grenzen aus
    ``KONFIDENZ_STUFE_AB`` (einschliesslich), sonst ``niedrig``. Issue #4045."""
    from app.metric_catalog import KONFIDENZ_STUFE_AB

    for stufe, ab in KONFIDENZ_STUFE_AB.items():
        if pct >= ab:
            return stufe
    return "niedrig"


def sicht_km_text(meter: float) -> str:
    """Sichtweite als km-Text: ab ``SICHT_GANZE_KM_AB_M`` ganze km, darunter
    eine Nachkommastelle. Issue #4045."""
    from app.metric_catalog import SICHT_GANZE_KM_AB_M

    if meter >= SICHT_GANZE_KM_AB_M:
        return f"{meter / 1000:.0f}"
    return f"{meter / 1000:.1f}"


def windchill_gueltig(temp_c: float, wind_kmh: float) -> bool:
    """Gueltigkeitsbereich der nordamerikanischen Windchill-Formel: Temperatur
    bis ``WINDCHILL_GUELTIG_BIS_TEMP_C``, Wind ab ``WINDCHILL_GUELTIG_AB_WIND_KMH``
    (beide einschliesslich). Issue #4046."""
    from app.metric_catalog import WINDCHILL_GUELTIG_AB_WIND_KMH, WINDCHILL_GUELTIG_BIS_TEMP_C

    return not (temp_c > WINDCHILL_GUELTIG_BIS_TEMP_C or wind_kmh < WINDCHILL_GUELTIG_AB_WIND_KMH)


def ist_positiv(wert: float) -> bool:
    """Wert echt ueber null (Windstille, leere Niederschlags-Differenz). Issue #4046."""
    return wert > 0


# ---------------------------------------------------------------------------
# Issue #4078: Zellformatierung ``fmt_val`` (zog samt Rumpf aus
# ``output/renderers/email/helpers.py``; ADR-0127 Nr. 2). Ausgabe Zeichen fuer
# Zeichen wie zuvor; der Rahmen ``fmt_val`` bestimmt Modus und Ampel-Entscheid,
# je Zellart formatiert eine Teilfunktion ``_z_*`` (Tabelle ``_ZELL_HANDLER``).
# ---------------------------------------------------------------------------

def _thunder_band(raw, *, ampel: dict) -> Optional[str]:
    """Issue #2792 S1c-4b (AC-5): Gewitterstufe (Enum oder Name) -> Ampelfarbe
    ueber die zentrale Abbildung ``thunder_color`` mit der Abo-Ampel; keine
    erkennbare Stufe -> ``None`` (keine Aussage, keine Farbe)."""
    from app.ampel import thunder_color
    # Fix-Loop 2 Nachtrag: nur ein unbekanntes Stufenwort ergibt ``None``;
    # eine leere Ampel scheitert in ``thunder_color`` laut (AC-27) und wird
    # hier nicht mehr verschluckt.
    try:
        stufe = None if raw is None else ThunderLevel(raw)
    except ValueError:
        stufe = None
    return thunder_color(stufe, ampel)


def _ampel_dot_severity(metric_id: str, value, *, ampel: dict) -> str:
    """Issue #1214 Scheibe 3: Ampel-CSS-Dot mit ``severity_for`` als Levelquelle.

    Fuer die Ampel-Metriken (wind/gust/precip/pop) in ``fmt_val``. Das
    CSS-Dot-Markup (``_ampel_dot_css``) bleibt unveraendert; die Level-
    BERECHNUNG kommt aus ``severity_for`` (green/yellow/orange/red aus der
    Katalog-Schwellen-Quelle).

    Defensiv: liefert ``severity_for`` ``None`` (kein Wert oder keine Standard-
    Schwellen), wird ``"–"`` zurueckgegeben — analog ``ampel_dot`` (kein Crash).
    """
    level = severity_for(metric_id, value, ampel=ampel)
    if level is None:
        return "–"
    return _ampel_dot_css(level)


@dataclass(frozen=True)
class _ZellKontext:
    """Vom Rahmen ``fmt_val`` berechnete Werte fuer die Teilfunktionen."""

    mode: Optional[str]
    html: bool
    row: Optional[dict]
    lang: str
    ampel: dict
    html_art: str
    use_friendly: bool
    use_ampel: bool
    luecke: bool


def _z_precip_type(key: str, val, k: _ZellKontext) -> str:
    # Issue #3139: Wort statt Programmname (``PrecipType.RAIN``), in jedem
    # Modus und ohne Ampel; eine Wortquelle mit dem Orts-Vergleich.
    return precip_type_label(val, lang=k.lang)


def _z_thunder(key: str, val, k: _ZellKontext) -> str:
    """Issue #1491: Gewitter ist eine regulaere Ampel-Spalte. Die Form
    (Ampelpunkt oder Wort) kommt allein aus dem Metrik-Katalog (ADR-0127,
    #3515): in der HTML-Mail Ampelpunkt in Roh UND Einfach, in jedem Text das
    Wort aus THUNDER_LABEL_DE (kein Blitzsymbol, kein 'mögl.', #1419). Der
    Kreis kommt aus derselben Quelle (thunder_ampel_band) wie die Zell-Toenung
    in html.py (#888). Issue #1475: das Hagel-Kennzeichen der Stunde
    (row["_hail_flag"]) erscheint als Doppelring am Punkt, als Textzusatz beim
    Wort. Die Gewitterstufe selbst bleibt davon UNBERUEHRT (Spec AC-10)."""
    from app.metric_catalog import form as katalog_form
    row = k.row
    hail = (row.get("_hail_flag") is True) if row else False
    # Einfach heisst bei Gewitter im Altbestand ``symbol`` -- jeder Modus
    # ausser Roh ist Einfach (wie bisher ``mode == "raw"``).
    fmt = "raw" if k.mode == "raw" else "simplified"
    if katalog_form(key, "email", k.html_art if k.html else "text", fmt) != "ampelpunkt":
        return _z_thunder_text(val, k)
    # Issue #2792 S1c-4b (AC-5): Kreis aus der zentralen Abbildung.
    band = _thunder_band(val, ampel=k.ampel)
    if band is None:
        return mit_luecke("–", k.luecke)
    return mit_luecke(_ampel_dot_css(band, hail=hail), k.luecke)


def _z_thunder_text(val, k: _ZellKontext) -> str:
    """Gewitter als Wort, mit Herkunfts-Signalen und Hagel-Zusatz."""
    from app.thunder_scale import thunder_label
    row = k.row
    label = thunder_label(val, lang=k.lang)
    teile = [label]
    signals = row.get("_thunder_signals") if row else None
    if signals:
        teile.append(", ".join(thunder_signal_label(s, lang=k.lang) for s in signals))
    note = format_hail_note(row.get("_hail_flag") if row else None, lang=k.lang)
    if note:
        teile.append(note)
    return mit_luecke(" · ".join(teile), k.luecke)


def _z_nachkomma(key: str, val, k: _ZellKontext) -> str:
    # temp/felt/dewpoint/pressure: eine Nachkommastelle (val ist hier nie None).
    return f"{val:.1f}"


def _z_wind(key: str, val, k: _ZellKontext) -> str:
    """wind/gust. Issue #435: simplified -> adjective only, kein km/h-Wert in
    Zelle. #3260 S1b: auch die Wortstufe traegt die verschmolzene
    Windrichtung (Tabelle: Windrichtung Einfach = Kompass in E-Mail und
    Telegram)."""
    row = k.row
    if k.mode == "simplified" and not k.html:
        s = wort("wind_strength", val, k.lang)
    # Issue #814: HTML-Ampel wird durch indicator_keys gesteuert (use_friendly_format),
    # nicht durch mode (build_format_modes liefert immer 'raw' für diese Metriken).
    elif k.html and k.use_ampel and key == "wind" and row and "_wind_dir_deg" in row \
            and "_wind_unerwuenscht_kmh" in row:
        # Issue #3228 (Merge): Punkt = hoehere Stufe aus Wind und Richtung.
        level = mit_windrichtung(severity_for("wind", val, ampel=k.ampel), row, ampel=k.ampel)
        s = _ampel_dot_css(level) if level else "–"
    elif k.html and k.use_ampel:
        s = _ampel_dot_severity(get_metric_by_col_key(key).id, val, ampel=k.ampel)
    else:
        s = format_value(key, val, style="bare")
    # #435 / #3047 F004: die verschmolzene Windrichtung gehoert auch an
    # den Ampelpunkt -- dieselbe Aussage wie der Klartext ("20 W").
    if key == "wind" and row and "_wind_dir_deg" in row:
        compass = himmelsrichtung(row["_wind_dir_deg"])
        if compass:
            s = f"{s} {compass}"
    return s


def _z_precip(key: str, val, k: _ZellKontext) -> str:
    if k.mode == "simplified" and not k.html:
        return wort("precip_intensity", val, k.lang)
    # Issue #814: HTML-Ampel durch indicator_keys (use_friendly_format).
    if k.html and k.use_ampel:
        return _ampel_dot_severity("precipitation", val, ampel=k.ampel)
    return format_value("precipitation", val, style="bare")


def _z_schnee(key: str, val, k: _ZellKontext) -> str:
    metric_id = get_metric_by_col_key(key).id
    if metric_id in NULL_KEIN_WERT:  # #3936: ganze Meter, gerundet <= 0 = "–"
        return format_value(metric_id, val, style="bare")
    return f"{val}" if val else "–"


def _z_wolken(key: str, val, k: _ZellKontext) -> str:
    if not k.use_friendly:
        return f"{val:.0f}"
    # Issue #1214 Scheibe 6: kanonische Skala statt lokaler if/elif-Kette;
    # val ist hier nie None (frueher Return bei val is None, s.o.).
    return cloud_emoji(val)


def _z_sonne(key: str, val, k: _ZellKontext) -> str:
    # Issue #347: numerisch Sonnenstunden (h) statt roher DNI-Summe (W/m²);
    # DNI bleibt interne Hilfsgröße für den Emoji-Pfad.
    row = k.row
    if not k.use_friendly:
        hours = row.get("_sunny_hours") if row else None
        if hours is None:
            return "–"
        return f"{hours:.1f} h"
    return _z_sonne_emoji(val, row)


def _z_sonne_emoji(val, row: Optional[dict]) -> str:
    return wetter_emoji(
        is_day=row.get("_is_day") if row else None,
        dni_wm2=row.get("_dni_wm2") if row else val,
        wmo_code=row.get("_wmo_code") if row else None,
        cloud_pct=round(row.get("cloud")) if row and row.get("cloud") is not None else None,
    )


def _z_feuchte(key: str, val, k: _ZellKontext) -> str:
    return f"{val}" if val is not None else "–"


def _z_pop(key: str, val, k: _ZellKontext) -> str:
    # Issue #3156: Einfach im Text -> Wortstufe (Skala 25/50/75, wie
    # Orte-Vergleich und Ausblick).
    if k.mode == "simplified" and not k.html:
        return wort("rain_probability", val, k.lang)
    # Issue #814: HTML-Ampel durch indicator_keys (use_friendly_format).
    if k.html and k.use_ampel:
        return _ampel_dot_severity("rain_probability", val, ampel=k.ampel)
    return format_value("rain_probability", val, style="bare")


def _z_cape(key: str, val, k: _ZellKontext) -> str:
    # Issue #2792 S1c-4b (AC-6, P1): CAPE traegt keine eigene Farbe mehr —
    # in jedem Modus die nackte Zahl, kein Ampel-Punkt.
    return format_value("cape", val, style="bare")


def _z_sicht(key: str, val, k: _ZellKontext) -> str:
    # Issue #814 AC-5: Sicht zeigt immer km-Zahl — kein englisches Wort,
    # keine Markierung (Ampel wäre dauergrün, AC-5 Spec-Begründung).
    return sicht_km_text(val)


def _z_nullgrenze(key: str, val, k: _ZellKontext) -> str:
    return format_value("freezing_level", val, style="bare")


def _z_windrichtung(key: str, val, k: _ZellKontext) -> str:
    # Issue #435: raw mode -> degree value; scale mode -> compass label
    # (default friendly behaviour for pre-#435 data).
    if k.mode == "raw":
        try:
            return f"{int(val)}°"
        except (TypeError, ValueError):
            return str(val)
    return himmelsrichtung(val) or str(val)


#: Spalten-Schluessel -> Teilfunktion; nicht gelistete Schluessel -> ``str(val)``.
_ZELL_HANDLER = {
    "precip_type": _z_precip_type,
    "thunder": _z_thunder,
    "temp": _z_nachkomma, "felt": _z_nachkomma, "dewpoint": _z_nachkomma,
    "pressure": _z_nachkomma,
    "wind": _z_wind, "gust": _z_wind,
    "precip": _z_precip,
    "snow_limit": _z_schnee, "snow_depth": _z_schnee,
    "cloud": _z_wolken, "cloud_low": _z_wolken, "cloud_mid": _z_wolken,
    "cloud_high": _z_wolken,
    "sunshine": _z_sonne,
    "humidity": _z_feuchte,
    "pop": _z_pop,
    "cape": _z_cape,
    "visibility": _z_sicht,
    "freeze_lvl": _z_nullgrenze,
    "wind_dir": _z_windrichtung,
}


def fmt_val(key: str, val, *, friendly_keys: set[str] | None = None,
            html: bool = False, row: dict | None = None,
            format_modes: dict[str, str] | None = None,
            indicator_keys: set[str] | None = None, lang: str = "de",
            ampel: dict, html_art: str = "html") -> str:
    """Format single cell value. Respects per-metric format_mode toggle.

    ``html_art`` (#3515): Katalog-Ausgabeart der HTML-Zelle (Briefing
    ``html``, Alarm-Mail ``alarm_html``). ``ampel`` (#2792 S1c-1):
    aufgeloestes Ampel-Objekt, Pflicht ohne Default. Issue #435:
    ``format_modes`` gewinnt gegen ``friendly_keys``. Issue #814:
    ``indicator_keys`` steuert die HTML-Ampel unabhaengig von format_modes.
    """
    luecke = bool(row and row.get(f"_{LUECKEN_FELD.get(key)}"))
    if luecke and val in (None, ThunderLevel.NONE):
        # Issue #3903: Daten dieser Stunde fehlen. Ohne Fund nur `?` (auch kein
        # gruener Punkt), sonst die uebliche Zelle mit `?` dahinter.
        note = format_hail_note(row.get("_hail_flag"), lang=lang)
        return mit_luecke("–", True, f" · {note}" if note else "")
    if val is None:
        return "–"
    # Resolve effective mode per column (Issue #435).
    if format_modes is not None:
        mode = format_modes.get(key, "raw")
    else:
        mode = None
    # Legacy fallback when no per-column modes are supplied.
    if friendly_keys is None:
        friendly_keys = set()
    use_friendly = (mode is not None and mode != "raw") or (mode is None and key in friendly_keys)
    # Issue #814: Legacy (indicator_keys None): Ampel nur bei html und mode != "raw"
    # (#810); sonst nur bei key in indicator_keys. Fail-closed.
    use_ampel = (
        (indicator_keys is None and html and mode != "raw")
        or (indicator_keys is not None and key in indicator_keys)
    )
    handler = _ZELL_HANDLER.get(key)
    if handler is None:
        return str(val)
    return handler(key, val, _ZellKontext(
        mode=mode, html=html, row=row, lang=lang, ampel=ampel, html_art=html_art,
        use_friendly=use_friendly, use_ampel=use_ampel, luecke=luecke))

# Issue #4080: die Wort-Saetze der Kurzfassung (Wolken, Niederschlag, Wind,
# Gewitter) -- unveraendert aus ``CompactSummaryFormatter`` hierher gezogen.
# Zeitzone, Sprache und Datenluecke kommen als ausdrueckliche Parameter statt
# als Formatter-Zustand. Aufrufer: ``compact_summary.format_weather_summary``
# (E-Mail und Telegram-Kurzfassung; SMS/Premium-SMS lesen den Satz nicht).
# ---------------------------------------------------------------------------

_RAIN_DETECT = 0.1  # mm — threshold for "rain" vs "dry"


def wolken_satz(summary, friendly: bool, lang: str = "de",
                hourly: Optional[list] = None) -> Optional[str]:
    """Wolkenteil der Kurzfassung: Emoji (``friendly``) oder ``Wolken N%``."""
    from i18n import t

    # Issue #3091: der Mittelwert folgt dem Tagesfenster (``hourly`` ist die
    # Fenster-Punktliste), nicht der Gehzeit des Etappenaggregats; ohne
    # Fensterpunkte (leer/None) bleibt es beim Aggregat (fail-soft).
    window_clouds = [dp.cloud_total_pct for dp in (hourly or ())
                     if dp.cloud_total_pct is not None]
    if window_clouds:
        pct = round(sum(window_clouds) / len(window_clouds))
    elif summary is None or summary.cloud_avg_pct is None:
        return None
    else:
        pct = summary.cloud_avg_pct
    if friendly:
        # Issue #1214 Scheibe 6: kanonische Skala (PO-Entscheidung
        # 2026-07-12, statt der bisherigen lokalen <20/40/60/80-Stufen).
        return cloud_emoji(pct)
    return t("mail.zusammenfassung.wolken", lang, wert=pct)


def niederschlag_satz(summary, hourly: list, *, tz, lang: str = "de",
                      has_gap: bool = False) -> Optional[str]:
    """Niederschlagsteil der Kurzfassung mit Zeitangabe (Dauer, Spitze, ab,
    bis, Fenster) in der Ortszeit ``tz``."""
    from i18n import t

    if summary is None:
        return None
    if not hourly:
        return None
    precip = sum(dp.precip_1h_mm or 0.0 for dp in hourly)
    if precip < _RAIN_DETECT:
        # Issue #1331: kein gefundener Regen UND Ziel-Datenluecke ->
        # Unsicherheitsmarker statt Fehl-Entwarnung "trocken".
        trocken = t("mail.zusammenfassung.trocken", lang)
        return f"{trocken}?" if has_gap else trocken

    # #3260 S3a (E1/T2): Wort der stärksten Stunde aus der EINEN Skala
    # der Tabelle (``precip_intensity``), nicht aus der Summe.
    spitze = max(dp.precip_1h_mm or 0.0 for dp in hourly)
    stufe = wortstufe('precip_intensity', spitze)
    adj = t(f"mail.zusammenfassung.{_niederschlag_wort(hourly)}.{stufe}", lang)
    pattern = _regen_muster(hourly, tz)

    if not pattern:
        return adj

    kind = pattern.get("kind")
    if kind == "throughout":
        return adj
    if kind == "peak":
        return f"{adj} max {pattern['peak_hour']}:00"
    if kind == "starts_later":
        return t("mail.zusammenfassung.regen_ab", lang, art=adj,
                 ab=pattern["start_hour"])
    if kind == "ends_early":
        end_h = pattern["end_hour"]
        dry_h = pattern.get("dry_from_hour", end_h + 1)
        return t("mail.zusammenfassung.regen_bis", lang, art=adj,
                 bis=end_h, ab=dry_h)
    if kind == "window":
        return f"{adj} {pattern['start_hour']}:00–{pattern['end_hour']}:00"

    return adj


def _niederschlag_wort(hourly: list) -> str:
    """Katalog-Gruppe des Wortes (Issue #3877, AC-8): ``schnee``,
    ``niederschlag`` (gemischt) oder ``regen`` (auch bei unbekannter Art).

    Es zaehlen nur die nassen Stunden des Satzes, dieselbe Grenze wie in
    ``_regen_muster``; erreicht keine sie, alle Stunden mit Menge."""
    nass = ([dp for dp in hourly if (dp.precip_1h_mm or 0.0) >= _RAIN_DETECT]
            or [dp for dp in hourly if dp.precip_1h_mm])
    arten = {dp.precip_type for dp in nass} - {None}
    if arten == {PrecipType.SNOW}:
        return "schnee"
    if arten & {PrecipType.SNOW, PrecipType.MIXED}:
        return "niederschlag"
    return "regen"


def _regen_muster(hourly: list, tz) -> Optional[dict]:
    """Zeitmuster des Regens im Fenster (Ortsstunden in ``tz``)."""
    from utils.timezone import local_hour

    if not hourly:
        return None

    rain_hours: list[int] = []
    dry_hours: list[int] = []
    peak_hour = None
    peak_val = 0.0

    for dp in hourly:
        p = dp.precip_1h_mm if dp.precip_1h_mm is not None else 0.0
        h = local_hour(dp.ts, tz)
        if p >= _RAIN_DETECT:
            rain_hours.append(h)
            if p > peak_val:
                peak_val = p
                peak_hour = h
        else:
            dry_hours.append(h)

    if not rain_hours:
        return None

    all_hours = sorted(set(local_hour(dp.ts, tz) for dp in hourly))
    first_rain = min(rain_hours)
    last_rain = max(rain_hours)
    first_hour = min(all_hours)
    last_hour = max(all_hours)

    # All hours are rain → throughout (but check for significant peak)
    if len(rain_hours) >= len(all_hours):
        avg_rain = sum(dp.precip_1h_mm or 0 for dp in hourly) / len(hourly)
        if peak_hour is not None and regen_spitze_sticht_heraus(peak_val, avg_rain):
            return {"kind": "peak", "peak_hour": peak_hour}
        return {"kind": "throughout"}

    # Dry-hour context around the rain block.
    dry_before_rain = [h for h in dry_hours if h < first_rain]
    dry_after_rain = [h for h in dry_hours if h > last_rain]
    isolated_before = len(dry_before_rain) >= 2 and first_rain > first_hour + 1
    isolated_after = len(dry_after_rain) >= 2 and last_rain < last_hour - 1

    # Isolated multi-hour shower (dry before AND after) → explicit window,
    # never "starts_later" alone (would hide that it stops again) nor
    # "ends_early" alone (would hide that it wasn't raining from the start).
    if isolated_before and isolated_after and first_rain != last_rain:
        return {"kind": "window", "start_hour": first_rain, "end_hour": last_rain + 1}

    # Dry start, rain continues to (near) window end → starts_later
    if isolated_before and not isolated_after:
        return {"kind": "starts_later", "start_hour": first_rain}

    # Rain present from (near) window start, stops early → ends_early
    if isolated_after and not isolated_before:
        return {
            "kind": "ends_early",
            "end_hour": last_rain,
            "dry_from_hour": last_rain + 1,
        }

    # Has a clear peak
    if peak_hour is not None and peak_val > 0:
        return {"kind": "peak", "peak_hour": peak_hour}

    return {"kind": "throughout"}


def wind_satz(summary, hourly: list, *, tz, lang: str = "de",
              wind_dir_enabled: bool = True) -> Optional[str]:
    """Windteil der Kurzfassung: Stufenwort, Kompass, Tempo, Boeen-Spitze
    (Ortsstunde in ``tz``)."""
    from i18n import t

    if summary is None:
        return None
    if not hourly:
        return None
    wind_max = max((dp.wind10m_kmh or 0.0 for dp in hourly), default=None)
    gust_max = max((dp.gust_kmh or 0.0 for dp in hourly), default=None)

    if wind_max is None and gust_max is None:
        return None

    speed = wind_max if wind_max is not None else gust_max

    # #3260 S3a (E1/T2): Stufe aus der EINEN Skala der Tabelle
    # (``wind_strength``); kein Sonderwort „Sturm“.
    adj = t(f"mail.zusammenfassung.wind.{wortstufe('wind_strength', speed)}", lang)

    # Direction
    compass = ""
    # #3260 S1c (AC-1.6/AC-5): Kompass haengt nur an der Auswahl, nicht am
    # Wind-Umschalter; Form aus der EINEN Darstellung (ADR-0127).
    if wind_dir_enabled and summary.wind_direction_avg_deg is not None:
        compass = " " + darstellung(
            "wind_direction", summary.wind_direction_avg_deg, stelle="email",
            ausgabeart="text", fmt="simplified", ampel=None,
        ).text

    # Speed
    speed_str = f" {int(round(speed))} km/h" if speed is not None else ""

    # Gust peak time
    gust_peak = _boeen_spitze(hourly, tz)
    gust_part = ""
    if gust_peak and gust_max and speed and gust_max > speed * 1.3:
        gust_part = t("mail.zusammenfassung.boeen", lang,
                      wert=int(round(gust_max)), ab=gust_peak["hour"])

    return f"{adj}{compass}{speed_str}{gust_part}"


def _boeen_spitze(hourly: list, tz) -> Optional[dict]:
    """Ortsstunde (``tz``) und Wert der staerksten Boee im Fenster."""
    from utils.timezone import local_hour

    if not hourly:
        return None
    peak_hour = None
    peak_val = 0.0
    for dp in hourly:
        g = dp.gust_kmh if dp.gust_kmh is not None else 0.0
        if g > peak_val:
            peak_val = g
            peak_hour = local_hour(dp.ts, tz)
    if peak_hour is not None and peak_val > 0:
        return {"hour": peak_hour, "gust_kmh": peak_val}
    return None


def gewitter_satz(hourly: list, *, tz, lang: str = "de") -> Optional[str]:
    """Gewitterteil der Kurzfassung: Stufe bzw. LOW-Luftmassen-Aussage,
    Zeitfenster (Ortsstunden in ``tz``), Herkunft, Hagel."""
    from i18n import t
    from utils.timezone import local_hour

    # ADR-0025 Entscheidung 1: kein ungefenstertes Aggregat als Tor für
    # nutzersichtbare Kanal-Aussagen. Die gefensterten Stundenwerte selbst
    # entscheiden, ob Gewitter gemeldet wird (Issue #1275).
    thunder_hours = []
    # Issue #1475 Nachbesserung (Punkt 3/AC-4): das Hagel-Kennzeichen
    # DERSELBEN gefensterten Gewitterstunden — echter Aufruf der geteilten
    # Helfer (#1481), kein Parallel-Aggregat. Die Gewitterstufe selbst
    # bleibt davon unberuehrt (AC-10).
    hail_values = []
    # Issue #1680 S2: die Herkunfts-Paare stammen aus DERSELBEN Schleife
    # ueber DIESELBE gefensterte Stundenliste wie Zeitfenster und Hagel --
    # kein zweiter Datenzugriff, damit Fenster und Herkunft nicht aus zwei
    # Rechnungen stammen koennen (Spec D6, AC-6).
    thunder_paare = []
    for dp in hourly:
        if dp.thunder_level and dp.thunder_level != ThunderLevel.NONE:
            thunder_hours.append(local_hour(dp.ts, tz))
            hail_values.append(getattr(dp, "hail_flag", None))
            thunder_paare.append(
                (dp.thunder_level, getattr(dp, "thunder_level_signals", None))
            )

    if not thunder_hours:
        return None

    start_h = min(thunder_hours)
    end_h = max(thunder_hours) + 1

    # Issue #2176: die HOECHSTE Stufe im Fenster entscheidet, ob hier eine
    # Gewitteransage oder die ereignisfreie Luftmassen-Aussage steht --
    # aus DERSELBEN `thunder_paare`-Liste, die unten die Herkunft speist
    # (kein zweiter Datenzugriff). MED/HIGH bleiben unveraendert (AC-6).
    max_lvl = max((lvl for lvl, _ in thunder_paare), key=thunder_ordinal)
    if max_lvl == ThunderLevel.LOW:
        traeger_low = union_of_max_carriers(thunder_paare)
        text = (
            f"{thunder_low_statement_sentence('kurz', traeger_low, lang=lang)} "
            f"{start_h}:00–{end_h}:00"
        )
    else:
        # #3260 S1c (AC-1.5/AC-4): Stufenwort aus der EINEN Darstellung,
        # unabhaengig vom E-Mail-Umschalter.
        stufe = darstellung("thunder", max_lvl.value, stelle="email", ausgabeart="text",
                            fmt=None, ampel=None, lang=lang).text
        text = (f"{t('mail.zusammenfassung.gewitter_stufe', lang, stufe=stufe)} "
                f"{start_h}:00–{end_h}:00")
    # Der Satz traegt die Herkunft: der Default aus
    # `build_default_display_config()` ist `use_friendly_format=True`, ein
    # Suffix nur am unfreundlichen Zweig bliebe fuer den Normalnutzer
    # unsichtbar. Reihenfolge (Spec D5): Zeitfenster · Herkunft · Hagel.
    # Die Herkunft nennt die Zutat(en) der HOECHSTEN Stufe im Fenster
    # (Variante A) -- dieselbe Regel wie an jedem anderen Ausgabeort.
    # KANAL: dieser Satz gehoert zur E-Mail (`email_plain`/HTML) und zur
    # Telegram-Kurzfassung. SMS und Premium-SMS bleiben ausdruecklich OHNE
    # Herkunft (PO-Entscheidung): sie rendern ihre Gewitterangabe in
    # `sms_trip.py` als eigenes `TH:`-Token aus `dp.thunder_level` und
    # lesen diesen Text nicht -- aktiv abgewaehlt, nicht stillschweigend
    # ausgelassen (bewacht durch Spec AC-8).
    traeger = union_of_max_carriers(thunder_paare)
    herkunft = ", ".join(thunder_signal_label(n, lang=lang) for n in traeger or [])
    if herkunft:
        text = f"{text} · {herkunft}"
    note = format_hail_note(hail_priority(hail_values), lang=lang)
    return f"{text} · {note}" if note else text


# ---------------------------------------------------------------------------
# Issue #4081: Gewitterstufe und Tagesfuss der Telegram-Kurzform. EINE Quelle
# fuer Fusszeile und Kurzuebersicht derselben Bubble (#1498, #2205, #3903):
# beide lesen dieselbe Tagesfenster-Punktmenge (``build_day_window_points``).
# ---------------------------------------------------------------------------

def tagesfenster_gewitter(punkte: Iterable) -> ThunderLevel:
    """Schlimmste Gewitterstufe der Tagesfenster-Punkte in kanonischer Ordnung
    (``max_thunder``); ohne Punkt mit Stufe ``ThunderLevel.NONE``. Unbekannte
    Werte zaehlen wie ``thunder_ordinal`` als keine Stufe."""
    stufen = [p.thunder_level for p in punkte if getattr(p, "thunder_level", None) is not None]
    if not stufen:
        return ThunderLevel.NONE
    return _THUNDER_JE_ORDINAL[thunder_ordinal(max_thunder(stufen))]


def tagesfenster_hagel(punkte: Iterable) -> Optional[str]:
    """Hagelaussage ueber DIESELBE Punktmenge wie ``tagesfenster_gewitter``
    (Issue #2205); ``None`` = kein Hinweis."""
    return format_hail_note(hail_priority([getattr(p, "hail_flag", None) for p in punkte]))


def tagesfenster_luecke(punkte: Iterable) -> bool:
    """Issue #3903: fehlen Gewitterdaten in derselben Tagesfenster-Punktmenge?"""
    return any(getattr(p, "thunder_gap", False) for p in punkte)


def _tg_fuss_gewitter(punkte: list, *, has_gap: bool, lang: str) -> list[str]:
    """Gewitter-Teil des Tagesfusses: ``⚡ {Wort}`` bzw. die Luftmassen-
    Beschriftung bei „leicht“ (#2176), daneben der Hagelhinweis (#1475 S5a).
    Ohne Stufe und mit Datenluecke ``?`` statt Fehl-Entwarnung (#1331)."""
    from app.thunder_scale import thunder_label
    from i18n import t

    stufe = tagesfenster_gewitter(punkte)
    luecke = tagesfenster_luecke(punkte)
    if stufe == ThunderLevel.NONE:
        stufenwort = "?" if has_gap or luecke else thunder_label(ThunderLevel.NONE, lang=lang)
    else:
        stufenwort = mit_luecke(thunder_label(stufe, lang=lang), luecke)
    teile = [t("telegram.fuss.luftmasse", lang, wort=stufenwort) if stufe == ThunderLevel.LOW
             else f"⚡ {stufenwort}"]
    hagel = tagesfenster_hagel(punkte)
    if hagel:
        teile.append(hagel)
    return teile


def _tg_fuss_sicht(segments: list, lang: str) -> list[str]:
    """Sicht-Teil: Wort der Katalog-Skala ``sicht`` (#3260 S3a) zur kleinsten
    Tagessicht der Abschnitte."""
    from i18n import t

    werte = [sd.aggregated.visibility_min_m for sd in segments
             if sd.aggregated.visibility_min_m is not None]
    if not werte:
        return []
    return [t("telegram.fuss.sicht", lang, wort=wort("sicht", min(werte), lang))]


def _tg_grenze_m(metric_id: str, segments: list, punkte: list, *, ampel: dict) -> Optional[int]:
    """Issue #3924: Nullgrad- bzw. Schneefallgrenze des Tages in ganzen Metern
    ueber Meer (Regel: ``tagesgrenze_m``, dieselbe Zahl wie das SMS-Token);
    ``None`` = kein Fuss-Teil."""
    feld = get_metric(metric_id).summary_fields["min"]
    grenze = tagesgrenze_m(metric_id, [getattr(sd.aggregated, feld) for sd in segments],
                           [w for w, _ in messwerte(metric_id, punkte)], ampel=ampel)
    return None if grenze is None else grenze[0]


def _tg_fuss_grenzen(segments: list, alle: list, punkte: list, enabled: set,
                     *, lang: str, ampel: dict) -> list[str]:
    """0°C- und Schneefallgrenze: ohne Ampel-Leser die Nullgradgrenze des
    ersten Abschnitts mit Wert, mit Leser (#3924) dieselbe Zahl wie die SMS;
    ``alle`` = Abschnitte samt ausgefallener (#3934)."""
    from app.ampel import faerbt_an
    from i18n import t

    teile: list[str] = []
    if "freezing_level" in enabled:
        hoehe = (_tg_grenze_m("freezing_level", alle, punkte, ampel=ampel)
                 if faerbt_an("telegram_stunde", "freezing_level")
                 else next((sd.aggregated.freezing_level_m for sd in segments
                            if sd.aggregated.freezing_level_m is not None), None))
        if hoehe is not None:
            teile.append(t("telegram.fuss.nullgradgrenze", lang, hoehe=hoehe))
    if "snowfall_limit" in enabled and faerbt_an("telegram_stunde", "snowfall_limit"):
        hoehe = _tg_grenze_m("snowfall_limit", alle, punkte, ampel=ampel)
        if hoehe is not None:
            teile.append(t("telegram.fuss.schneefallgrenze", lang, hoehe=hoehe))
    return teile


def tg_tagesfuss(
    segments: list,
    enabled_metric_ids: Iterable[str],
    *,
    night_weather=None,
    tz,
    has_gap: bool = False,
    day_window_start_hour: int = DAY_WINDOW_START_HOUR,
    day_window_end_hour: int = DAY_WINDOW_END_HOUR,
    lang: str = "de",
    ampel: dict,
    grenz_segmente: Optional[list] = None,
) -> Optional[str]:
    """Tagesfuss der Telegram-Kurzform (AC-6 #1001): ``⚡ kein|leicht|mittel|hoch
    · Sicht gut|… · 0°C-Grenze N m``; jeder Teil nur bei aktiver Metrik (#954).

    Gewitter und Hagel aus dem geteilten Tagesfenster (#1317, ADR-0025),
    ``has_gap`` ist die vom Aufrufer ermittelte Ziel-Datenluecke (#1331/#1334).
    ``grenz_segmente`` (#3934): alle Abschnitte samt ausgefallener fuer die
    Grenzen; ``None`` = ``segments``. ``None`` = kein Teil."""
    from output.renderers.day_window import build_day_window_points

    enabled = set(enabled_metric_ids)
    fenster = {"start_hour": day_window_start_hour, "end_hour": day_window_end_hour}
    teile: list[str] = []
    if "thunder" in enabled:
        teile += _tg_fuss_gewitter(build_day_window_points(segments, night_weather, tz, **fenster),
                                   has_gap=has_gap, lang=lang)
    if "visibility" in enabled:
        teile += _tg_fuss_sicht(segments, lang)
    alle = segments if grenz_segmente is None else grenz_segmente
    punkte = build_day_window_points(alle, night_weather, tz, **fenster)
    teile += _tg_fuss_grenzen(segments, alle, punkte, enabled, lang=lang, ampel=ampel)
    return " · ".join(teile) if teile else None
