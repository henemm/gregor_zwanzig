"""Telegram Multi-Bubble-Renderer (Issue #1001).

SPEC: docs/specs/modules/feat_1001_telegram_redesign.md.

Baut die Liste der Telegram-Bubbles (Kopf, Kurzuebersicht, Segment-/Ziel-
Tabellen, optionaler Ausblick, Aktionen) via ``render_telegram_bubbles()``.
Ersetzt die fruehere Prosa-Ausgabe ``render_narrow()`` (Issue #360/#635/
#614/#887 — siehe Spec "Source"-Abschnitt) vollstaendig fuer Telegram.

Pure function (keine I/O). Werte werden ueber das bestehende ``fmt_val`` und
die Katalog-``compact_label`` gemappt.
"""
from __future__ import annotations

import inspect
from collections import Counter
import re
import unicodedata
from dataclasses import dataclass
from datetime import date
from functools import lru_cache
from typing import TYPE_CHECKING, Optional
from zoneinfo import ZoneInfo

if TYPE_CHECKING:
    from app.models import NormalizedTimeseries
    from app.trip import Trip
    from output.renderers.email.outlook_state_hint import OutlookState
    from services.day_comparison import DayComparison

from app.ampel import (
    ampel_schaerfe, ampel_stufe, faerbt_an, gelb_oder_schlechter, hat_ampel,
    resolve_ampel, thunder_color,
)
from app.metric_catalog import LUECKEN_FELD, NULL_KEIN_WERT, get_metric
from i18n import Lang, fmt_date, t, tn
from i18n.catalog import get_catalog
from i18n.format import fmt_date_numeric
from app.models import SegmentWeatherData, StabilityResult, ThunderLevel, UnifiedWeatherDisplayConfig
from utils.timezone import local_dt, local_hour

from output.renderers.alert.render import _esc
from output.renderers.fallback_notice import (
    build_fallback_lines, select_fallback_meta, trip_gewitter_satz,
)
from output.renderers.telegram_blocks import (
    AMPEL_PUNKT, aufklappbar, pre_tabelle, stunde, warn_zeile, wert_zeile,
)
from output.renderers.briefing_typ import briefing_typ
from output.renderers.channel_layout import (
    VISIBILITY_GATE_IDS, render_for_channel, telegram_metric_notice,
)
from output.renderers.day_window import (
    DAY_WINDOW_END_HOUR, DAY_WINDOW_START_HOUR, build_day_window_points,
    hiking_field_min_max_ts, night_temp_min_c, night_wind_chill_min_c,
)
from app.thunder_scale import mit_luecke, thunder_label
from output.metric_format import (
    NO_VALUE, ausblick_wert, gewitter_stufenwort, messwerte, mit_einheit,
    tagesgrenze_m,
)
from output.renderers.compare_outlook_metric_ids import outlook_columns
from output.renderers.email.helpers import fmt_val, format_trend_tokens
from output.renderers.email.thunder_branch import (
    thunder_cell_telegram, thunder_column_index,
)
from output.renderers.email.unavailable_hint import (
    any_official_alerts_unavailable,
    render_official_alerts_unavailable_plain,
)
from output.renderers.email.starkregen_hint import render_starkregen_hint_plain
from output.renderers.email.outlook_state_hint import (
    OutlookState as _OutlookState, render_outlook_state_plain,
)
from services.trip_command_processor import ACTIONS_BUBBLE_BUTTONS

# Großzügige Wrap-Breite für Telegram-Prosa-Zeilen (Kopf-/Kurzuebersicht-
# /Mini-Header-Bubbles, #635-Erbe). Telegram sendet Klartext (proportional)
# und reflowt selbst — normale Alpendaten (~46 Zeichen) sollen auf einer
# Zeile bleiben. Pathologisch lange Zeilen werden bei 56 Zeichen als
# Sicherheitsnetz umbrochen.
_TG_PROSE_WIDTH = 56

# AC-9: harte Obergrenze fuer jede Segment-/Ziel-/Ausblick-Tabellenzeile
# (<pre>-Block), damit auf einem iPhone-Standardbildschirm kein Umbruch
# entsteht. Verifiziert gegen eine 8-Spalten-Tabelle (Zeit + 7 Metriken) mit
# den breitest moeglichen Zellwerten — siehe
# tests/tdd/test_issue_1001_telegram_bubbles.py::TestAC9TableWidthLimitStructural.
_TG_TABLE_WIDTH = 32

# #3869 (AC-4): breiteste Zelle des gedrehten Ausblicks ("-12/-10"); breitere
# Werte (lange Woerter, Bezugshoehen) stehen unter der Tabelle.
_AUSBLICK_ZELLE_MAX = 7


def _col_key(metric_id: str) -> Optional[str]:
    try:
        return get_metric(metric_id).col_key
    except KeyError:
        return None


def _compact_label(metric_id: str) -> str:
    try:
        return get_metric(metric_id).compact_label
    except KeyError:
        return metric_id[:2].upper()


def _cell(
    metric_id: str, row: dict, friendly_keys: set[str], *, ampel: dict, lang: Lang = "de",
    format_modes: Optional[dict[str, str]] = None,
) -> str:
    """Formatiere den Wert einer Metrik aus einem Tabellen-Row-Dict.

    ``format_modes`` (#3047 Runde 7, #3063 P2): Roh/Einfach je Zeile der
    Telegram-Liste wie in der Mail (``build_format_modes``) -- ohne sie kennt
    ``fmt_val`` fuer die Windrichtung nur den Kompasswert.
    """
    key = _col_key(metric_id)
    if key is None:
        return NO_VALUE
    return fmt_val(
        key, row.get(key), friendly_keys=friendly_keys, row=row, lang=lang, ampel=ampel,
        format_modes=format_modes)


def _wrap(text: str, width: int) -> list[str]:
    """Bricht ``text`` an Wortgrenzen auf <=``width``-breite Zeilen um."""
    if len(text) <= width:
        return [text]
    words = text.split(" ")
    lines: list[str] = []
    cur = ""
    for w in words:
        candidate = w if not cur else f"{cur} {w}"
        if len(candidate) <= width:
            cur = candidate
            continue
        if cur:
            lines.append(cur)
        # Einzelnes Wort laenger als width -> hart zerteilen.
        while len(w) > width:
            lines.append(w[:width])
            w = w[width:]
        cur = w
    if cur:
        lines.append(cur)
    return lines


def _wrap_cells(cells: list[str], width: int, sep: str = "  ") -> list[str]:
    """Packt ganze Zellen (Tageskopf, ``{Label}: {Wert}``) mit ``sep`` auf
    <=``width``-breite Zeilen; umbrochen wird nur ZWISCHEN zwei Zellen (#3047
    p9: vorher ``Wind: 28`` / ``km/h``). Erst eine einzelne Zelle breiter als
    ``width`` faellt auf den Wort-Umbruch von :func:`_wrap` zurueck."""
    ganz = sep.join(cells)
    if len(ganz) <= width:
        return [ganz]  # passt: byte-gleich zur frueheren Ein-Zeilen-Form
    lines: list[str] = []
    cur = ""
    for cell in (c for c in cells if c):
        candidate = cell if not cur else f"{cur}{sep}{cell}"
        if len(candidate) <= width:
            cur = candidate
            continue
        if cur:
            lines.append(cur)
        teile = _wrap(cell, width)
        lines.extend(teile[:-1])
        cur = teile[-1]
    if cur:
        lines.append(cur)
    return lines


def _narrow_table(
    table_columns: list[str], rows: list[dict], friendly_keys: set[str],
    width: int, *, ampel: dict, lang: Lang = "de",
    format_modes: Optional[dict[str, str]] = None,
) -> list[str]:
    """Schmale Monospace-Tabelle: Zeit + gekappte Metrik-Spalten.

    Spaltenbreiten werden an den breitesten Zellinhalt angepasst; zu breite
    Zeilen werden anschliessend hart umgebrochen (width-Constraint).
    """
    headers = [t("telegram.tabelle.zeit", lang)] + [_compact_label(m) for m in table_columns]
    matrix: list[list[str]] = []
    for r in rows:
        cells = [str(r.get("time", ""))]
        for mid in table_columns:
            cells.append(_cell(mid, r, friendly_keys, ampel=ampel, lang=lang,
                               format_modes=format_modes))
        matrix.append(cells)

    widths = [len(h) for h in headers]
    for cells in matrix:
        for i, c in enumerate(cells):
            widths[i] = max(widths[i], len(c))

    def _join(cells: list[str]) -> str:
        return " ".join(c.ljust(widths[i]) for i, c in enumerate(cells)).rstrip()

    lines = [_join(headers)]
    for cells in matrix:
        lines.append(_join(cells))

    # Bubble-Constraint hart durchsetzen: zu breite Zeilen zerteilen.
    out: list[str] = []
    for ln in lines:
        out.extend(_wrap(ln, width) if len(ln) > width else [ln])
    return out


def _thunder_severity(level: Optional[ThunderLevel]) -> int:
    """Issue #1214 Scheibe 6: Wrapper, delegiert an die kanonische Ordinal-Quelle."""
    from output.metric_format import thunder_ordinal
    return thunder_ordinal(level)


# Issue #1474 (F003-Nachbesserung): Inverse der kanonischen Ordinalskala
# (thunder_ordinal() -> {NONE:0, LOW:1, MED:2, HIGH:3}), NUR fuer die
# Ruecklookup-Stelle in _tg_day_footer -- Index == thunder_ordinal(Level).
# gz-thunder-scale: geduldete Inverse der kanonischen Ordinalskala, reine
# Rueck-Lookup-Stelle ohne eigene Stufen-Wahrheit (#1480 Duldungsliste)
_SEV_TO_THUNDER_LEVEL: tuple[ThunderLevel, ...] = (
    ThunderLevel.NONE, ThunderLevel.LOW, ThunderLevel.MED, ThunderLevel.HIGH,
)


def _day_window_thunder_severity(
    segments: list[SegmentWeatherData],
    night_weather: Optional["NormalizedTimeseries"],
    tz: ZoneInfo,
    *,
    start_hour: int = DAY_WINDOW_START_HOUR,
    end_hour: int = DAY_WINDOW_END_HOUR,
) -> int:
    """Schlimmstes Gewitter-Ordinal über das geteilte Tagesfenster (#1498).

    EINE Quelle für JEDE Gewitter-Aussage derselben Bubble: Fußzeile
    (``_tg_day_footer``) und Kurzübersicht (``_overview_line``) lesen beide
    dieses Ergebnis — vorher las die Kurzübersicht nur die Gehzeit-Reihen,
    und ein Gewitter nach der Ankunft (#1317) machte die zwei Zeilen
    widersprüchlich (``⚡ ?`` gegen ``⚡ leicht``, Issue #1498).
    """
    from output.renderers.day_window import build_day_window_points

    worst = 0
    for dp in build_day_window_points(
        segments, night_weather, tz, start_hour=start_hour, end_hour=end_hour,
    ):
        sev = _thunder_severity(dp.thunder_level)
        if sev > worst:
            worst = sev
    return worst


def _day_window_hail_note(
    segments: list[SegmentWeatherData],
    night_weather: Optional["NormalizedTimeseries"],
    tz: ZoneInfo,
    *,
    start_hour: int = DAY_WINDOW_START_HOUR,
    end_hour: int = DAY_WINDOW_END_HOUR,
) -> Optional[str]:
    """Hagelaussage ueber DIESELBE Tagesfenster-Punktmenge wie
    ``_day_window_thunder_severity`` (Issue #2205): Fusszeile und
    Kurzuebersicht derselben Bubble lesen dieses eine Ergebnis.
    """
    from output.metric_format import format_hail_note, hail_priority
    from output.renderers.day_window import build_day_window_points

    return format_hail_note(hail_priority([
        getattr(dp, "hail_flag", None) for dp in build_day_window_points(
            segments, night_weather, tz, start_hour=start_hour, end_hour=end_hour,
        )
    ]))


def _day_window_thunder_gap(
    segments: list[SegmentWeatherData],
    night_weather: Optional["NormalizedTimeseries"],
    tz: ZoneInfo,
    *,
    start_hour: int = DAY_WINDOW_START_HOUR,
    end_hour: int = DAY_WINDOW_END_HOUR,
) -> bool:
    """Issue #3903: fehlen Gewitterdaten in DERSELBEN Tagesfenster-Punktmenge
    wie ``_day_window_thunder_severity``? Fuer Fusszeile und Kurzuebersicht."""
    return any(getattr(dp, "thunder_gap", False) for dp in build_day_window_points(
        segments, night_weather, tz, start_hour=start_hour, end_hour=end_hour))


def _day_window_rows(
    segments: list[SegmentWeatherData],
    night_weather: Optional["NormalizedTimeseries"],
    tz: ZoneInfo,
    dc: UnifiedWeatherDisplayConfig,
    *,
    start_hour: int = DAY_WINDOW_START_HOUR,
    end_hour: int = DAY_WINDOW_END_HOUR,
) -> list[dict]:
    """Stundenzeilen der Kurzuebersicht aus dem Tagesfenster (#3047 Runde 7, B-L1).

    DIESELBE Punktmenge wie SMS (``sms_trip``) und Mail-Kachel/-Kurztext
    (``build_day_window_points`` mit den ueber ``resolve_configured_window``
    aufgeloesten Grenzen) -- ADR-0035 (ein Fenster fuer Anzeige UND
    Bewertung), ADR-0095 (gleiche Antwort in jedem Kanal). Loest die
    Scheibenregel #1498 ("nur Gewitter wechselt aufs Fenster") fuer die
    Kurzuebersicht ab. Zeilenform wie die Etappentabelle (``dp_to_row``).
    """
    from output.renderers.day_window import build_day_window_points
    from output.renderers.email.helpers import dp_to_row

    return [dp_to_row(dp, dc, tz=tz) for dp in build_day_window_points(
        segments, night_weather, tz, start_hour=start_hour, end_hour=end_hour,
    )]


def _tg_grenze_m(metric_id: str, segments: list[SegmentWeatherData],
                 punkte: list, *, ampel: dict) -> Optional[int]:
    """Issue #3924: Nullgrad- bzw. Schneefallgrenze des Tages in ganzen Metern
    ueber Meer (Regel: ``tagesgrenze_m``, dieselbe Zahl wie das SMS-Token);
    ``None`` = kein Fuss-Teil."""
    feld = get_metric(metric_id).summary_fields["min"]
    grenze = tagesgrenze_m(metric_id, [getattr(sd.aggregated, feld) for sd in segments],
                           [w for w, _ in messwerte(metric_id, punkte)], ampel=ampel)
    return None if grenze is None else grenze[0]


def _tg_day_footer(
    segments: list[SegmentWeatherData],
    enabled_metric_ids: set[str] | list[str],
    *,
    night_weather: Optional["NormalizedTimeseries"] = None,
    tz: ZoneInfo,
    has_gap: bool = False,
    day_window_start_hour: int = DAY_WINDOW_START_HOUR,
    day_window_end_hour: int = DAY_WINDOW_END_HOUR,
    lang: Lang = "de",
    ampel: dict,
    grenz_segmente: Optional[list[SegmentWeatherData]] = None,
) -> Optional[str]:
    """Fußzeile mit Tageswerten (AC-6): ⚡ kein|leicht|mittel|hoch · Sicht gut|… · 0°C-Grenze N m.

    Issue #954: jeder Teil erscheint nur, wenn die zugehörige Metrik in
    ``enabled_metric_ids`` aktiviert ist.

    Gewitter (Issue #1317 / Epic #1319 Scheibe A): schlimmstes Ordinal aus dem
    geteilten Tagesfenster 04-19 (``day_window.build_day_window_points``) —
    dieselbe Quelle und dasselbe Fenster wie SMS/Kurzzusammenfassung/Pillen
    (ADR-0025-Konsistenz), statt nur der Wanderzeit je Segment (#1275).

    ``has_gap`` (Issue #1331/#1334 F002): vom Aufrufer (``render_telegram_
    bubbles``, dem echten Bubble-Einstiegspunkt mit ``night_weather``) bereits
    ermittelte Ziel-Datenluecke — KEINE eigene Berechnung mehr hier.

    ``grenz_segmente`` (#3934): alle Abschnitte samt ausgefallener, wie in SMS
    und „Auf einen Blick"; nur fuer Nullgrad-/Schneefallgrenze bei aktiver
    Ampel. ``None`` = ``segments``.
    """
    enabled = set(enabled_metric_ids)
    max_thunder_sev = 0
    min_vis: Optional[int] = None
    rep_freeze: Optional[int] = None

    if "thunder" in enabled:
        max_thunder_sev = _day_window_thunder_severity(
            segments, night_weather, tz,
            start_hour=day_window_start_hour, end_hour=day_window_end_hour,
        )

    for sd in segments:
        agg = sd.aggregated
        if agg.visibility_min_m is not None:
            if min_vis is None or agg.visibility_min_m < min_vis:
                min_vis = agg.visibility_min_m
        if rep_freeze is None and agg.freezing_level_m is not None:
            rep_freeze = agg.freezing_level_m

    parts: list[str] = []

    # Gewitter
    # Issue #1474 (F002/F003, Adversary-Nachbesserung): geteilte Quelle
    # thunder_label (Sprache ``lang``, #2784) statt einer vierten eigenen
    # Wortliste -- vorher stand hier "MED"/"HIGH" (Englisch), waehrend
    # outlook.py und helpers.py bereits "mittel"/"hoch" (Deutsch) zeigten:
    # derselbe Sprachwechsel in derselben Nachricht, je nach Ausgabeteil.
    # Ordinal->ThunderLevel ueber die kanonische Ordnung (thunder_ordinal()),
    # NONE bewusst mit eigenem Zweig (Datenluecke "?" statt Fehl-Entwarnung,
    # Issue #1331).
    if "thunder" in enabled:
        luecke = _day_window_thunder_gap(  # Issue #3903
            segments, night_weather, tz,
            start_hour=day_window_start_hour, end_hour=day_window_end_hour)
        if max_thunder_sev == 0:
            # Issue #1331: Ziel-Datenluecke darf keine positive Entwarnung
            # "kein" vortaeuschen -- Unsicherheitsmarker statt Fehl-Entwarnung.
            thunder_word = ("?" if has_gap or luecke
                            else thunder_label(ThunderLevel.NONE, lang=lang))
        else:
            thunder_word = mit_luecke(
                thunder_label(_SEV_TO_THUNDER_LEVEL[max_thunder_sev], lang=lang), luecke)
        # Issue #2176: ⚡ ist hier das Ereignis-Symbol unmittelbar vor dem
        # Stufenwort. Bei "leicht" traegt die Fusszeile stattdessen die
        # Luftmassen-Beschriftung -- kanaltypisch kurz, ohne CAPE-Wert und
        # ohne Herkunft (Spec AC-1/AC-2-Ausnahme fuer Kurzformen).
        if max_thunder_sev == _thunder_severity(ThunderLevel.LOW):
            parts.append(t("telegram.fuss.luftmasse", lang, wort=thunder_word))
        else:
            parts.append(f"⚡ {thunder_word}")
        # Issue #1475 S5a: Hagel-Kennzeichen rein deskriptiv NEBEN der
        # Gewitterstufe -- derselbe geteilte Textbaustein wie Mail und
        # `GEWITTER`-Kommando (#1481 DRY, call-time Import). Bei
        # "unbekannt"/"nein" bleibt die Zeile zeichengleich (Spec AC-6).
        _hail_note = _day_window_hail_note(
            segments, night_weather, tz,
            start_hour=day_window_start_hour, end_hour=day_window_end_hour,
        )
        if _hail_note:
            parts.append(_hail_note)

    # Sicht
    if "visibility" in enabled and min_vis is not None:
        # #3260 S3a: Sicht-Wort aus der Katalog-Skala ``sicht``.
        from output.metric_format import wort
        vis_word = wort("sicht", min_vis, lang)
        parts.append(t("telegram.fuss.sicht", lang, wort=vis_word))

    # 0°C-Grenze: ohne Ampel-Leser der Tageswert des ersten Abschnitts, mit
    # Leser (#3924) wie die Schneefallgrenze dieselbe Zahl wie in der SMS.
    alle = segments if grenz_segmente is None else grenz_segmente
    punkte = build_day_window_points(
        alle, night_weather, tz,
        start_hour=day_window_start_hour, end_hour=day_window_end_hour)
    if "freezing_level" in enabled:
        hoehe = (_tg_grenze_m("freezing_level", alle, punkte, ampel=ampel)
                 if faerbt_an("telegram_stunde", "freezing_level") else rep_freeze)
        if hoehe is not None:
            parts.append(t("telegram.fuss.nullgradgrenze", lang, hoehe=hoehe))
    if "snowfall_limit" in enabled and faerbt_an("telegram_stunde", "snowfall_limit"):
        hoehe = _tg_grenze_m("snowfall_limit", alle, punkte, ampel=ampel)
        if hoehe is not None:
            parts.append(t("telegram.fuss.schneefallgrenze", lang, hoehe=hoehe))

    if not parts:
        return None
    return " · ".join(parts)


def _tg_vortag_line(
    day_comparison: Optional["DayComparison"], report_type: str = "evening",
    *, lang: Lang = "de",
) -> Optional[str]:
    """F6 (#752): Kompakte Vortag-Zeile für Telegram.

    Sammelt alle abweichenden Metrik-Deltas über alle Segmente, sortiert
    absteigend nach |delta| und nimmt die Top-3. Gibt None zurück wenn keine
    abweichenden Metriken vorliegen (oder day_comparison None/leer).

    ``report_type`` (Issue #1319 Scheibe D): morgens entfaellt der
    "Temp min"-Delta aus der Kandidatenliste (DEC-2 -- N ist morgens gar
    nicht sichtbar, ein Delta darauf wuerde verwirren, Epic-Punkt 6).
    """
    from services.day_comparison import ComparisonDirection

    if day_comparison is None or not day_comparison.entries:
        return None

    # Klassifikation Issue #1214 Scheibe 5, Kategorie b: KEINE Migration auf
    # metric_format.format_value. _LABELS ist ein bewusst kurzes Telegram-
    # Delta-Vokabular fuer die "Ggue. Vortag"-Zeile — Labels weichen echt vom
    # Katalog ab ("Regen" != "Niederschlag", "Temp max"/"Temp min" teilen
    # sich einen Katalog-Eintrag "Temperatur"). Zudem werden Delta-Werte roh
    # und ungerundet ausgegeben (f"{delta}{unit}", Einheit ohne Leerzeichen);
    # format_value wuerde runden und ein Leerzeichen einfuegen.
    # (Label, MetricDelta) pro Metrik je Segment einsammeln.
    _LABELS = [
        ("precip_sum", t("telegram.vortag.label_regen", lang), "mm"),
        ("wind_max", "Wind", "km/h"),
        ("gust_max", t("telegram.vortag.label_boeen", lang), "km/h"),
        ("temp_max", "Temp max", "°C"),
        ("temp_min", "Temp min", "°C"),
        ("thunder", t("telegram.vortag.label_gewitter", lang), ""),
    ]
    if report_type == "morning":
        _LABELS = [entry for entry in _LABELS if entry[0] != "temp_min"]

    collected: list[tuple[float, str, str, float]] = []  # (|delta|, label, unit, delta)
    for entry in day_comparison.entries:
        for attr, label, unit in _LABELS:
            md = getattr(entry, attr)
            if md.direction == ComparisonDirection.MISSING or md.delta is None:
                continue
            if abs(md.delta) <= 0:
                continue
            collected.append((abs(md.delta), label, unit, md.delta))

    if not collected:
        return None

    collected.sort(key=lambda c: c[0], reverse=True)
    top = collected[:3]

    parts = []
    for _absd, label, unit, delta in top:
        sign = "+" if delta > 0 else ""
        if unit:
            parts.append(f"{label} {sign}{delta}{unit}")
        else:
            parts.append(f"{label} {sign}{delta}")
    return t("telegram.vortag.zeile", lang, liste=", ".join(parts))


@dataclass(frozen=True)
class TelegramBubble:
    """Eine einzelne Telegram-``sendMessage``-Nachricht (Issue #1001).

    ``reply_markup`` ist nur bei der letzten (Aktionen-)Bubble gesetzt.
    """
    text: str
    reply_markup: Optional[dict] = None


def _amtliche_warnungen(
    segments: list[SegmentWeatherData], tz: ZoneInfo, trip: Optional["Trip"] = None,
    *, lang: Lang = "de",
) -> tuple[list[str], list[str]]:
    """Amtliche Warnungen der ersten Nachricht (#3712, vorher eigene Bubble
    #1318 Scheibe B): ``(Warnzeilen, Quellenzeilen)`` als Telegram-HTML.

    Je Warnung eine Zeile ``{Ampelpunkt} <b>{Ereignis}</b> · {Zeitraum}``
    (Muster des Orte-Steckbriefs, ``telegram_blocks.warn_zeile``), hoechste
    Stufe zuerst, dahinter der Umfang (Segmente) wie bisher in der Warn-
    Nachricht. Quelle, Lagebericht-Link und Behoerden-Hinweise stehen in den
    aufklappbaren Datenhinweisen. Ohne Warnung >= Schwelle: ``([], [])``.
    Gefiltert wird ueber dieselbe Schwelle wie die Trip-SMS: beide Kanaele
    zeigen dieselbe Teilmenge, nur unterschiedlich lang ausformuliert
    (ADR-0025).

    Issue #1461 S3b-2a: die Schwelle ist die per Telegram-Kanal eingestellte
    Trip-Kanal-Schwelle (Startwert 'gering' == Stufe 2) statt des aelteren
    festen `MIN_SMS_LEVEL` (Stufe 3, Ist-Verhalten bis hierhin).

    `trip` ist optional: fehlt es, faellt nur die "gesamte Route"-Verdichtung
    des Umfangs UND die Trip-Kanal-Schwelle (-> Startwert 'gering') weg — die
    Warnung selbst haengt an den Segmenten und darf nie an einem fehlenden
    Kontext-Parameter scheitern.
    """
    from output.renderers.alert.official_alerts import (
        _display_label, _format_validity, _is_eaws, _level_emoji, _sort_notices,
        official_alert_authority_notes, official_alert_source_label,
    )

    notices, alerts = _warn_notices(segments, trip, lang=lang)
    if not notices:
        return [], []
    ordered = _sort_notices(notices)
    zeilen = [warn_zeile(
        _level_emoji(n.alert.level), _display_label(n.alert, lang=lang),
        _format_validity(n.alert, tz=tz, lang=lang, telegram=True)
        if n.alert.valid_from and n.alert.valid_to else "", n.scope_label,
    ) for n in ordered]
    quellen = [" · ".join(dict.fromkeys(
        official_alert_source_label(a.source, lang=lang) for a in alerts))]
    quellen += [n.alert.url for n in ordered if _is_eaws(n.alert) and n.alert.url]
    quellen += official_alert_authority_notes([n.alert for n in ordered], lang=lang)
    return zeilen, [_esc(q) for q in quellen]


def _warn_notices(segments: list[SegmentWeatherData], trip: Optional["Trip"], *,
                  lang: Lang) -> tuple[list, list]:
    """(Notices, gefilterte Warnungen) ab der Telegram-Schwelle des Trips
    (#1461 S3b-2a, #2801: eine Quelle, Vorbelegung 'gering')."""
    import services.alert_urgency as alert_urgency
    from output.renderers.alert.official_alerts import build_official_alert_notices
    from services.alert_channel_threshold import resolve_threshold

    _min_level = alert_urgency.min_official_level_for_threshold(resolve_threshold(
        "telegram", trip.alert_channel_thresholds if trip else None,
    ))
    tagged = [
        (alert, [str(sd.segment.segment_id)])
        for sd in segments
        for alert in (getattr(sd, "official_alerts", None) or [])
        if alert.level >= _min_level
    ]
    if not tagged:
        return [], []
    return build_official_alert_notices(trip, tagged, lang=lang), [a for a, _ in tagged]


# Issue #2792 S1c-4b: das gemeinsame Praedikat „gelb oder schlechter" ist
# ``app.ampel.gelb_oder_schlechter`` (#2799 S7a2: frueherer Durchreicher
# ``_gelb`` entfernt, ADR-0127). Fix-Loop 1 (F003): Sicht steht in den Zeilen
# in METERN (``_dp_to_row``, Anzeige in km erst in ``fmt_val``) -- dieselbe
# Einheit wie die Ampel-Grenzen, keine Umrechnung.


def _sonnen_tageswert(metric_id: str, seg_tables: list[list[dict]], fkeys: set[str],
                      *, ampel: dict, lang: Lang,
                      format_modes: Optional[dict[str, str]]) -> tuple[str, Optional[float]]:
    """Issue #2799 S7a2: Sonnenstunden nur als Tageswert (Summe der Stunden-
    anteile ``_sunny_hours`` im Tagesfenster) in der Form des Katalogs
    (Roh: Zahl, Einfach: Tageswort); Marke ``@hh`` = sonnigste Stunde, nur wenn
    der Tageswert nach der Ampel gelb oder schlechter ist.

    Rueckgabe ``(Wert, Tageswert)`` -- der Tageswert traegt die Ampelstufe der
    Wertzeile (#3712); ``None`` ohne Zeilen bzw. ohne Stunde mit Wert (#3902)."""
    from output.metric_format import darstellung

    rows = [r for rows in seg_tables for r in rows]
    # #3902: Stunden ohne Grundlage (None) zaehlen nicht als Sonne; traegt
    # keine Stunde einen Wert, ist der Tageswert "ohne Wert", nie 0.0 h.
    if not any(r.get("_sunny_hours") is not None for r in rows):
        return NO_VALUE, None
    total = round(sum(float(r.get("_sunny_hours") or 0.0) for r in rows), 1)
    key = _col_key(metric_id)
    mode = (format_modes or {}).get(key)
    einfach = (mode is not None and mode != "raw") or (mode is None and key in fkeys)
    text = darstellung(metric_id, total, stelle="telegram", ausgabeart="text",
                       fmt="simplified" if einfach else "raw", ampel=ampel,
                       wertart="tag", lang=lang).text
    if not gelb_oder_schlechter(ampel, metric_id, total):
        return text, total
    peak = max(rows, key=lambda r: float(r.get("_sunny_hours") or 0.0))
    # Ohne jede Sonnenstunde gibt es keine sonnigste Stunde -> keine Marke.
    stunde = peak.get("time", "") if peak.get("_sunny_hours") else ""
    return (f"{text}@{stunde}" if stunde else text), total


#: Schaerfe eines Werts ohne Hervorhebung (Form wie ``ampel_schaerfe``).
_KEINE_SCHAERFE: tuple = (0, 0.0)


def _stufe_der_zahlen(metric_id: str, zahlen: list[float],
                      *, ampel: dict) -> tuple[Optional[str], tuple]:
    """Issue #3712: (Ampelstufe ab gelb oder ``None``, Schaerfe) der
    schlechteren der bereits berechneten Zahlen einer Wertzeile
    (``ampel_schaerfe``). Groessen ohne Ampel tragen keine Stufe."""
    if not zahlen or not hat_ampel(metric_id):
        return None, _KEINE_SCHAERFE
    schlimm = max(zahlen, key=lambda z: ampel_schaerfe(ampel, metric_id, z))
    stufe = ampel_stufe(ampel, metric_id, schlimm)
    if stufe not in AMPEL_PUNKT:
        return None, _KEINE_SCHAERFE
    return stufe, ampel_schaerfe(ampel, metric_id, schlimm)


def _gewitter_stufe(level: Optional[ThunderLevel], *, ampel: dict) -> tuple[Optional[str], tuple]:
    """Issue #3712: Stufe der Gewitter-Wertzeile ueber die Gewitterfarbe
    (``thunder_color``); Schaerfe = Stufenrang."""
    try:
        stufe_wort = ThunderLevel(level) if level is not None else None
    except ValueError:  # kein Gewitterwort (z. B. Platzhalter) -> keine Stufe
        stufe_wort = None
    farbe = thunder_color(stufe_wort, ampel) if stufe_wort is not None else None
    if farbe not in AMPEL_PUNKT:
        return None, _KEINE_SCHAERFE
    return farbe, (list(AMPEL_PUNKT).index(farbe) + 1, 0.0)


def _overview_line(
    metric_id: str, seg_tables: list[list[dict]], fkeys: set[str], *, ampel: dict, **kwargs,
) -> str:
    """Eine Kurzübersicht-Zeile ``{Kürzel} {Wert}`` (String-Huelle um
    ``_overview_teile``, byte-gleich zum Stand vor #3712)."""
    label, wert, _stufe, _schaerfe, _blick = _overview_teile(
        metric_id, seg_tables, fkeys, ampel=ampel, **kwargs)
    return f"{label} {wert}"


def _overview_teile(
    metric_id: str, seg_tables: list[list[dict]], fkeys: set[str],
    *, report_type: str = "evening", night_min_c: Optional[float] = None,
    night_wind_chill_min_c: Optional[float] = None,
    hiking_temp_extrema: Optional[tuple[float, float, str]] = None,
    hiking_felt_extrema: Optional[tuple[float, float, str]] = None,
    has_gap: bool = False,
    day_thunder_sev: Optional[int] = None,
    day_thunder_hail_note: Optional[str] = None,
    day_thunder_gap: bool = False,
    ampel: dict, lang: Lang = "de",
    format_modes: Optional[dict[str, str]] = None,
) -> str:
    """Eine Kurzübersicht-Zeile ``{Kürzel} {Min}-{Max}@{Peak-Stunde}`` (oder
    Einzelwert/kategorisch).

    Sammelt alle Rohwerte der Metrik ueber alle Segmente/Stunden hinweg und
    formatiert Minimum/Maximum ueber die bestehende ``fmt_val``-Formatierung.
    Bei unterschiedlichem Min/Max wird zusaetzlich die Uhrzeit des Maximums
    angehaengt (``@{Stunde}``, gleiche Konvention wie die Peak-Token in
    ``format_trend_tokens()``/``render_threshold_peak_value()``) — die fuer
    Entscheidungen relevantere Spitze (z.B. Windboeen-Spitze). Fuer die
    Gewitter-Metrik (``thunder``) gilt seit #1498 DIESELBE Quelle wie fuer
    die Fusszeile: ``day_thunder_sev`` traegt das vom Aufrufer ueber
    ``_day_window_thunder_severity()`` (Tagesfenster 04-19 inkl.
    ``night_weather``) ermittelte Schlimmst-Ordinal — vorher las dieser
    Zweig nur die Gehzeit-Reihen (``seg_tables``) und ein Gewitter nach der
    Ankunft (#1317) machte Kurzuebersicht und Fusszeile derselben Bubble
    widerspruechlich (``⚡ ?`` gegen ``⚡ leicht``). Die fruehere
    Scheiben-Regel (#1498: nur Gewitter im Tagesfenster, alles andere
    Gehzeit) ist seit #3047 Runde 7 (B-L1, ADR-0035/ADR-0095) abgeloest:
    der Aufrufer reicht als ``seg_tables`` die Tagesfenster-Zeilen
    (``_day_window_rows``) -- Werte und ``@h`` wie SMS und Mail. Fehlt
    ``day_thunder_sev`` (None, z.B. Direktaufrufe ohne Tagesfenster-
    Kontext), liest Gewitter fail-soft die uebergebenen Zeilen.
    Andere nicht-numerische Metriken zeigen weiterhin den zuletzt
    beobachteten Wert ohne Uhrzeit.

    ``report_type``/``night_min_c``/``night_wind_chill_min_c``: abends steht
    fuer ``temperature``/``wind_chill`` der echte Nachtwert am Ziel als
    Untergrenze statt des Gehzeit-Minimums aus ``seg_tables`` -- fail-soft auf
    Letzteres, wenn er fehlt. Issue #1410 (F1) hat den frueheren
    Morgen-Sonderzweig (nur Max-Wert, DEC-2 aus night_temp_evening_only.md)
    ersatzlos entfernt: morgens laeuft die Funktion in ihren generischen Pfad
    und zeigt die Spanne ueber die Gehzeit-Stunden -- ohne neue Datenquelle.

    ``hiking_temp_extrema``/``hiking_felt_extrema`` (Issue #1417, seit #3091):
    ``(min, max, Spitzenstunde)`` aus dem Tagesfenster
    ``day_window.build_day_window_points()``, NUR fuer ``temperature``/
    ``wind_chill``. Sie ersetzen fuer diese zwei Groessen die bisherige
    Ableitung aus ``seg_tables`` -- die ist je Segment beidseitig inklusiv und
    damit ein DRITTER, eigener Rechenweg fuer dieselbe Aussage. Fehlen sie
    (keine verwertbare Zeitreihe), bleibt es fail-soft beim
    ``seg_tables``-Weg. Alle uebrigen Metriken sind unberuehrt.

    ``has_gap`` (Issue #1491 Adversary-Nachbesserung F001): dieselbe vom
    Aufrufer ermittelte Ziel-Datenluecke wie ``_tg_day_footer`` (Zeile
    ~242-248) -- NUR fuer die Gewitter-Metrik relevant. Ist der ueber alle
    ``hits`` schlimmste beobachtete Wert ``NONE`` UND liegt eine Luecke vor,
    darf diese Zeile keine positive Entwarnung "kein" zeigen (das waere eine
    Aussage ueber ein unbeobachtetes Zeitfenster) -- sie zeigt stattdessen
    den Unsicherheitsmarker "?", identisch zur Fusszeile derselben Bubble.

    Issue #3712 (Variante B, eine Rechenquelle): Rueckgabe ``(Kuerzel, Wert,
    Stufe, Schaerfe, Blick-Wert)``. Die Stufe (ab gelb, sonst ``None``) entsteht
    dort, wo die Zahlen schon vorliegen: schlechtere Haelfte der angezeigten
    Zahlen, Gewitter ueber die Gewitterfarbe, Sonnenstunden ueber den Tageswert.
    Der Blick-Wert ist dieselbe Aussage fuer "Auf einen Blick": Spanne
    ``lo – hi`` mit der Stunde genau einmal (``_spanne``), sonst gleich ``Wert``.
    """
    label = _compact_label(metric_id)
    key = _col_key(metric_id)
    if key is None:
        return label, NO_VALUE, None, _KEINE_SCHAERFE, NO_VALUE
    if hat_ampel(metric_id) and not faerbt_an("telegram_stunde", metric_id):
        wert, tag = _sonnen_tageswert(metric_id, seg_tables, fkeys, ampel=ampel, lang=lang,
                                      format_modes=format_modes)
        return (label, wert, *_stufe_der_zahlen(
            metric_id, [tag] if tag is not None else [], ampel=ampel), wert)

    hiking = None
    if metric_id == "temperature":
        hiking = hiking_temp_extrema
    elif metric_id == "wind_chill":
        hiking = hiking_felt_extrema

    # #3926: Schneefallgrenze <= 0 heisst "kein Wert" und verdeckt keine echte Stunde.
    hits = [r for rows in seg_tables for r in rows if r.get(key) is not None
            and not (metric_id in NULL_KEIN_WERT and r[key] <= 0)]
    if not hits and hiking is None:
        # Issue #3903: ohne einen Stundenwert, aber Gewitterdaten fehlen => `?`.
        leer = mit_luecke(NO_VALUE, day_thunder_gap and metric_id in LUECKEN_FELD)
        return label, leer, None, _KEINE_SCHAERFE, leer

    stufe: tuple[Optional[str], tuple] = (None, _KEINE_SCHAERFE)
    try:
        if hiking is not None:
            lo = fmt_val(key, hiking[0], friendly_keys=fkeys, lang=lang, ampel=ampel,
                         format_modes=format_modes)
            hi = fmt_val(key, hiking[1], friendly_keys=fkeys, lang=lang, ampel=ampel,
                         format_modes=format_modes)
            lo_num, hi_num = float(hiking[0]), float(hiking[1])
            peak_hour = hiking[2]
            min_hour = hiking[3] if len(hiking) > 3 else ""
        else:
            nums = [float(h[key]) for h in hits]
            lo_row = hits[nums.index(min(nums))]
            hi_row = hits[nums.index(max(nums))]
            lo = _cell(metric_id, lo_row, fkeys, ampel=ampel, lang=lang,
                       format_modes=format_modes)
            hi = _cell(metric_id, hi_row, fkeys, ampel=ampel, lang=lang,
                       format_modes=format_modes)
            lo_num, hi_num = min(nums), max(nums)
            peak_hour = hi_row.get("time", "")
            min_hour = lo_row.get("time", "")
        lo_is_night = False
        lo_zahl = lo_num
        if metric_id in ("temperature", "wind_chill") and report_type == "evening":
            _night_val = (night_min_c if metric_id == "temperature"
                          else night_wind_chill_min_c)
            if _night_val is not None:
                lo = f"{_night_val:.1f}"
                lo_is_night = True
                lo_zahl = float(_night_val)
        # Issue #3712: Stufe aus den angezeigten Zahlen (schlechtere Haelfte).
        stufe = _stufe_der_zahlen(metric_id, [lo_zahl, hi_num], ampel=ampel)
        if faerbt_an("telegram_stunde", metric_id):
            # Issue #2792 S1c-4b (AC-1/AC-7, §5): `@h` nur an einer Haelfte,
            # die nach der Abo-Ampel gelb oder schlechter ist (beidseitig);
            # der Nachtwert am Ziel traegt nie eine Stunde (wie N/FN).
            lo_tag = (f"@{min_hour}" if min_hour and not lo_is_night
                      and gelb_oder_schlechter(ampel, metric_id, lo_num) else "")
            hi_tag = (f"@{peak_hour}" if peak_hour
                      and gelb_oder_schlechter(ampel, metric_id, hi_num) else "")
            if lo == hi:
                value = blick = f"{hi}{hi_tag or lo_tag}"
            else:
                value = f"{lo}{lo_tag}-{hi}{hi_tag}"
                unten = ampel_schaerfe(ampel, metric_id, lo_zahl) > ampel_schaerfe(
                    ampel, metric_id, hi_num)
                blick = _spanne(lo, hi, (lo_tag or hi_tag) if unten else (hi_tag or lo_tag))
        elif lo == hi:
            value = blick = lo
        else:
            tag = f"@{peak_hour}" if peak_hour else ""
            value, blick = f"{lo}-{hi}{tag}", _spanne(lo, hi, tag)
    except (TypeError, ValueError):
        stufe = (None, _KEINE_SCHAERFE)
        if metric_id == "thunder":
            if day_thunder_sev is not None:
                # #1498: identische Quelle UND identisches Wort wie die
                # Fusszeile (thunder_label ueber die kanonische Ordnung,
                # #1474) — die Bubble traegt genau EINE Gewitter-Aussage.
                if day_thunder_sev == 0:
                    value = ("?" if has_gap or day_thunder_gap
                             else thunder_label(ThunderLevel.NONE, lang=lang))
                else:
                    value = thunder_label(
                        _SEV_TO_THUNDER_LEVEL[day_thunder_sev], lang=lang)
                    stufe = _gewitter_stufe(_SEV_TO_THUNDER_LEVEL[day_thunder_sev], ampel=ampel)
                    # Issue #2205 (AC-15/16): Hagel aus derselben
                    # Tagesfenster-Quelle wie die Fusszeile.
                    value = mit_luecke(
                        value, day_thunder_gap,
                        f" · {day_thunder_hail_note}" if day_thunder_hail_note else "")
            else:
                worst_row = max(
                    hits, key=lambda h: _thunder_severity(h.get(key))
                )
                # Issue #1491 F001: schlimmster BEOBACHTETER Wert ist NONE,
                # aber das Zielfenster ist (teilweise) unbeobachtet --
                # "kein" waere hier eine Fehl-Entwarnung ueber die Luecke
                # hinweg (analog _tg_day_footer).
                if _thunder_severity(worst_row.get(key)) == 0 and has_gap:
                    value = "?"
                else:
                    value = _cell(metric_id, worst_row, fkeys, ampel=ampel, lang=lang,
                                  format_modes=format_modes)
                    stufe = _gewitter_stufe(worst_row.get(key), ampel=ampel)
        else:
            value = _cell(metric_id, hits[-1], fkeys, ampel=ampel, lang=lang,
                          format_modes=format_modes)
        blick = value
    return (label, value, *stufe, blick)


def _spanne(lo: str, hi: str, stunde_tag: str) -> str:
    """Issue #3712: Spanne der Zeile "Auf einen Blick" -- ``{lo} – {hi}`` mit
    der Stunde GENAU EINMAL am Ende (die des massgeblichen Endes, ``@h``;
    ``wert_zeile`` macht daraus `` · h Uhr``). Die Kuerzelform
    ``_overview_line`` bleibt unveraendert ``lo@h-hi@h``."""
    return f"{lo} – {hi}{stunde_tag}"


def _segment_mini_header(seg_data: SegmentWeatherData, *, lang: Lang = "de") -> str:
    """``"{Bezeichnung} · {km-Range} · {Höhen-Range}"`` (Spec Implementation Details)."""
    seg = seg_data.segment
    km_range = (
        f"{seg.start_point.distance_from_start_km:.1f}"
        f"–{seg.end_point.distance_from_start_km:.1f} km"
    )
    height_range = f"↑{seg.ascent_m:.0f} m ↓{seg.descent_m:.0f} m"
    return f"{_segment_bezeichnung(seg_data, lang=lang)} · {km_range} · {height_range}"


def _segment_bezeichnung(seg_data: SegmentWeatherData, *, lang: Lang = "de") -> str:
    """``Segment N`` bzw. ``Ziel`` (Kopf der Segment-Nachricht, Achtung-Zusatz #3712)."""
    seg_id = seg_data.segment.segment_id
    is_ziel = str(seg_id) == "Ziel"  # i18n-token: Segment-ID, kein Text
    return t("telegram.segment.ziel", lang) if is_ziel else f"Segment {seg_id}"


def _stage_day(stage: dict, lang: Lang) -> str:
    """Tag der Ausblick-Zeile (#2669 AC-8): ``Do 30.10.``/``Thu 30 Oct`` aus dem
    i18n-Kern, wenn die Zeile ihr Kalenderdatum traegt; sonst das alte Kuerzel."""
    d = stage.get("date")
    if isinstance(d, date):
        return fmt_date(d, lang, "kurz")
    return stage.get("weekday", "")


def _outlook_lines(
    multi_day_trend: list[dict],
    outlook_metrics: Optional[list[dict]] = None,
    *, lang: Lang = "de", ampel: dict,
) -> list[str]:
    """3-Tage-Trend-Zeilen (Issue #623/#640-Rechenlogik, jetzt Ausblick-Bubble).

    ``outlook_metrics`` (#1720 S2): gesetzte Auswahl ersetzt die fuenf festen
    Felder durch die gewaehlten Groessen -- MIT Katalog-Label je Zelle, weil
    die Positionsgarantie der festen Reihenfolge dann entfaellt. ``None``
    (Altbestand) laesst die Zeile byte-identisch.
    """
    lines: list[str] = [t("telegram.kopf.ausblick", lang)]
    if outlook_metrics is not None:
        columns = outlook_columns(outlook_metrics)
        # #1848 A3: Gewitterteil aus DEMSELBEN Zellenbau wie der feste Zweig
        # darunter (thunder_cell_telegram) -- `cells` traegt dort nur das
        # Stufenwort ohne Token-Uhrzeit, Herkunft und Nachtanteil.
        gew_index = thunder_column_index(columns)
        for stage in multi_day_trend:
            weekday = _stage_day(stage, lang)
            cells = stage.get("cells") or []
            texte = [cells[i] if i < len(cells) else NO_VALUE for i in range(len(columns))]
            if gew_index is not None:
                texte[gew_index] = thunder_cell_telegram(
                    format_trend_tokens(stage, lang=lang, ampel=ampel), stage,
                    lang=lang,
                )
            zellen = [f"{c['label']}: {texte[i]}" for i, c in enumerate(columns)]
            lines.extend(_wrap_cells([weekday, *zellen], _TG_PROSE_WIDTH))
            note = stage.get("note")
            if note:
                lines.extend(_wrap(f"    ↳ {note}", _TG_PROSE_WIDTH))
        return lines
    for stage in multi_day_trend:
        # Issue #2792 S1c-4b: Spitzenwerte nach der Abo-Ampel (AC-19 e).
        tok = format_trend_tokens(stage, lang=lang, ampel=ampel)
        weekday = _stage_day(stage, lang)
        pt, wt = tok["precip_token"], tok["wind_token"]
        # #3594: Regenzelle immer mit ``R`` (R1.8@13 / R1.6 / R–), kein ``mm``.
        precip_part = f"R{pt}" if pt != "-" else f"R{tok['precip_plain']}"
        # #3784: Windzelle wie Regen -- immer `W`, ohne Richtungskuerzel
        # (SMS-Schreibweise `W40@13`); unter der Schwelle der Rohwert.
        wind_part = f"W{wt}" if wt != "-" else f"W{tok['wind_plain']}"
        # Issue #1653: Tag/Nacht getrennt statt 24h-Peak -- Fall B zeigte
        # bisher nur das staerkere Nachtgewitter, das Tagesgewitter kam nie
        # durch.
        # F004: dasselbe Tageswort-Kriterium wie in HTML- und Klartext-Mail --
        # liegt eine Stundenreihe vor, entscheidet ausschliesslich das
        # Tagesfenster. Vorher fiel dieser Zweig auf `thunder_plain` (das auf
        # die Gehzeit geklemmte Aggregat) zurueck und schrieb "⚡HIGH · nachts
        # hoch@0" -- ein Tagesgewitter, das es im Tagesfenster nicht gab.
        # Issue #1671: Zweigwahl aus dem geteilten Helfer (identisch zu
        # compact.py/outlook.py). #1848 A3: auch die Formatierung steht jetzt
        # dort (`thunder_cell_telegram`) -- DIESELBE Quelle, die der
        # konfigurierbare Zweig oben ruft. #3594: umbrochen wird nur
        # zwischen ganzen Zellen (Gewitter-Zusatz bleibt ganz).
        thunder_part = thunder_cell_telegram(tok, stage, lang=lang)
        lines.extend(_wrap_cells(
            [weekday, tok["temp_str"], precip_part, wind_part, thunder_part],
            _TG_PROSE_WIDTH))
        note = stage.get("note")
        if note:
            lines.extend(_wrap(f"    ↳ {note}", _TG_PROSE_WIDTH))
    return lines


def _anzeige_breite(text: str) -> int:
    """Anzeigebreite in Monospace-Zellen (#3840): breite Zeichen (Emoji,
    East-Asian-Wide) 2, Variation Selector U+FE0F macht das Zeichen davor
    breit, kombinierende Zeichen und ZWJ 0."""
    breite, vorher = 0, 0
    for ch in text:
        if ch == "\ufe0f":
            breite += 2 - vorher if vorher == 1 else 0
            vorher = 2
            continue
        if ch == "\u200d" or unicodedata.combining(ch):
            continue
        vorher = 2 if unicodedata.east_asian_width(ch) in ("W", "F") else 1
        breite += vorher
    return breite


def _auffuellen(text: str, breite: int, *, links: bool) -> str:
    luecke = " " * max(0, breite - _anzeige_breite(text))
    return text + luecke if links else luecke + text


def _rechts_tabelle(matrix: list[list[str]], *, links: int = 0) -> list[str]:
    """Monospace-Tabelle (#3840): die ersten ``links`` Spalten linksbuendig,
    alle weiteren rechtsbuendig, Spaltenbreite = breitester Zellinhalt nach
    Anzeigebreite (Emoji zaehlen doppelt)."""
    breiten = [max(_anzeige_breite(z[i]) for z in matrix) for i in range(len(matrix[0]))]
    return [" ".join(_auffuellen(c, b, links=i < links)
                     for i, (c, b) in enumerate(zip(z, breiten))).rstrip() for z in matrix]


def _spalten_aufteilen(breiten: list[int], platz: int) -> tuple[int, ...]:
    """Spaltenzahl je Tabelle (#3869 B1): kleinste Tabellenzahl, bei der jede in
    ``platz`` passt (je Spalte ein Trennzeichen), dabei so gleichmaessig wie
    moeglich; die Reihenfolge bleibt. Eine einzelne Spalte passt immer."""
    n = len(breiten)

    @lru_cache(maxsize=None)
    def rest(ab: int, tabellen: int, kleinste: int, groesste: int) -> Optional[tuple[int, ...]]:
        if tabellen == 0:
            return () if ab == n else None
        for k in range(min(groesste, n - ab), kleinste - 1, -1):
            if k == 1 or sum(b + 1 for b in breiten[ab:ab + k]) <= platz:
                danach = rest(ab + k, tabellen - 1, kleinste, groesste)
                if danach is not None:
                    return (k, *danach)
        return None

    for tabellen in range(1, n + 1):
        for unterschied in range(n):
            for kleinste in range(1, n - unterschied + 1):
                teilung = rest(0, tabellen, kleinste, kleinste + unterschied)
                if teilung is not None:
                    return teilung
    return ()


def tabellen_geteilt(matrix: list[list[str]], width: int) -> list[list[str]]:
    """Matrix (erste Spalte = Zeit) als eine oder mehrere Tabellen bis ``width``,
    jede mit eigener Zeitspalte (#3869 B1): Teilen statt Kappen."""
    breiten = [max(_anzeige_breite(z[i]) for z in matrix) for i in range(len(matrix[0]))]
    tabellen, ab = [], 1
    for anzahl in _spalten_aufteilen(breiten[1:], width - breiten[0]):
        tabellen.append(_rechts_tabelle([[z[0], *z[ab:ab + anzahl]] for z in matrix]))
        ab += anzahl
    return tabellen


def vermerke_gebuendelt(vermerke: list[tuple[int, str]],
                        marken: list[str]) -> list[tuple[str, str]]:
    """(Bereiche, Vermerk) je verschiedenem Text in der Folge des ersten
    Auftretens (#3869 B4). ``vermerke``: (Stelle in ``marken``, Text); in den
    Daten benachbarte Stellen werden ``09–23``, Luecken ``09–11, 14–16``."""
    stellen: dict[str, list[int]] = {}
    for i, text in vermerke:
        stellen.setdefault(text, []).append(i)
    out = []
    for text, idx in stellen.items():
        laeufe: list[list[int]] = []
        for i in idx:
            if laeufe and i <= laeufe[-1][1] + 1:
                laeufe[-1][1] = i
            else:
                laeufe.append([i, i])
        out.append((", ".join(marken[a] if a == b else f"{marken[a]}–{marken[b]}"
                              for a, b in laeufe), text))
    return out


def _ausblick_einheit(mid: Optional[str]) -> Optional[str]:
    """Katalog (#3840): Einheit hinter dem Zeilennamen des gedrehten Ausblicks,
    ``None`` = keine eigene Zeilenbezeichnung."""
    try:
        return get_metric(mid).ausblick_einheit if mid else None
    except KeyError:
        return None


def _voller_name(mid: Optional[str], lang: Lang) -> str:
    """Volles Katalog-Label einer Groesse (Rueckfall: Kennung)."""
    try:
        return get_metric(mid).label(lang)
    except KeyError:
        return mid or ""


def _gedreht_name(mid: Optional[str], lang: Lang) -> str:
    """Zeilenname ohne Einheit: Katalog ``telegram.ausblick_zeile.*``, sonst
    das Katalog-Label der Groesse."""
    if _ausblick_einheit(mid) is not None:
        return t(f"telegram.ausblick_zeile.{mid}", lang)
    return _voller_name(mid, lang)


def _stage_wochentag(stage: dict, lang: Lang) -> str:
    """Tag-Kuerzel (``Mo``/``Mon``) der Kopfzeile des gedrehten Ausblicks."""
    from i18n.format import fmt_weekday

    d = stage.get("date")
    return fmt_weekday(d, lang) if isinstance(d, date) else stage.get("weekday", "")


def _gedreht_eintraege(rows: list[dict], columns: list[dict], lang: Lang, *, ampel):
    """(Eintraege ``(metric_id, Name, Werte)``, Namen ohne Wert, Gewitter-
    Details je Tag) des gedrehten Ausblicks aus ``stage["cells_telegram"]``
    (#3869: Ampelpunkt wie die HTML-Mail); Gewitter ueber
    ``thunder_cell_telegram`` (Stufe in der Zelle, Rest als Vermerk)."""
    gew = thunder_column_index(columns)
    eintraege, ohne, gewitter = [], [], [""] * len(rows)
    for i, spalte in enumerate(columns):
        werte = []
        for n, stage in enumerate(rows):
            cells = stage.get("cells_telegram") or stage.get("cells") or []
            zelle = (thunder_cell_telegram(format_trend_tokens(stage, lang=lang, ampel=ampel),
                                           stage, lang=lang) if i == gew
                     else cells[i] if i < len(cells) else NO_VALUE)
            werte.append(gewitter_stufenwort(zelle) if i == gew else ausblick_wert(
                spalte.get("metric_id"), zelle, spalte.get("unit") or ""))
            if i == gew and zelle.lstrip("⚡") != werte[-1]:
                # Uhrzeit/Herkunft passen nicht in die Zelle
                gewitter[n] = f"⚡ {zelle.lstrip('⚡')}"
        name = _gedreht_name(spalte.get("metric_id"), lang)
        if i != gew and all(w in ("", NO_VALUE) for w in werte):
            ohne.append((spalte.get("metric_id"), name))
        else:
            eintraege.append((spalte.get("metric_id"), name, werte))
    return eintraege, ohne, gewitter


def _zellen_packen(zellen: list[str], width: int, sep: str = " · ") -> list[str]:
    """Ganze Zellen mit ``sep`` auf Zeilen bis ``width`` packen; eine Zelle wird
    nie zerteilt (Text unter der Tabelle, Telegram bricht ihn selbst um, #3840)."""
    zeilen: list[str] = []
    for zelle in zellen:
        if zeilen and len(zeilen[-1]) + len(sep) + len(zelle) <= width:
            zeilen[-1] += sep + zelle
        else:
            zeilen.append(zelle)
    return zeilen


def _ausblick_namen(eintraege: list[tuple]) -> list[str]:
    """Zeilennamen der Tabelle: Einheit nur bei Zahlenwerten (#3840). Hiessen
    danach zwei Zeilen gleich (Regen % und Regen mm beide als Ampelpunkt),
    behalten sie ihre Einheit (#3869)."""
    mit = [f"{n} {_ausblick_einheit(m)}" if _ausblick_einheit(m) else n for m, n, _w in eintraege]
    namen = [voll if any(re.search(r"\d", x) for x in w) else n
             for voll, (_m, n, w) in zip(mit, eintraege)]
    anzahl = Counter(namen)
    return [voll if anzahl[n] > 1 else n for voll, n in zip(mit, namen)]


def _ausblick_kurzname(mid: Optional[str], name: str, lang: Lang) -> str:
    """Kurzname (``telegram.ausblick_zeile_kurz.*``) samt Einheit von ``name``;
    Groessen ohne Katalogeintrag behalten ``name`` (#3872)."""
    key = f"telegram.ausblick_zeile_kurz.{mid}"
    if key not in get_catalog().texte[lang]:
        return name
    return t(key, lang) + name.removeprefix(_gedreht_name(mid, lang))


def _ausblick_tabelle(eintraege: list[tuple], tage: list[str],
                      lang: Lang) -> tuple[list[str], list[tuple]]:
    """(Tabellenzeilen, Eintraege ohne Platz) des gedrehten Ausblicks (#3872): je
    Groesse genau eine Zeile ``Name Einheit`` + Tageswerte rechtsbuendig. Der Name
    darf in den freien Platz vor dem ersten Wert ragen; der Kurzname steht nur bei
    der Groesse, der der Platz fehlt. Passt eine Zeile auch damit nicht, faellt die
    breiteste dieser Zeilen heraus (nie Gewitter), der Rest wird neu gerechnet."""
    drin, raus = list(eintraege), []
    while drin:
        breiten = [max(_anzeige_breite(x) for x in spalte)
                   for spalte in zip(tage, *(w for _m, _n, w in drin))]
        platz = _TG_TABLE_WIDTH - sum(1 + b for b in breiten[1:])
        namen = [n if _anzeige_breite(f"{n} {w[0]}") <= platz else _ausblick_kurzname(m, n, lang)
                 for n, (m, _n, w) in zip(_ausblick_namen(drin), drin)]
        gew = thunder_column_index([{"metric_id": m} for m, _n, _w in drin])
        ohne_platz = [(_anzeige_breite(" ".join([n, *w])), i)
                      for i, (n, (_m, _n, w)) in enumerate(zip(namen, drin))
                      if i != gew and _anzeige_breite(f"{n} {w[0]}") > platz]
        if not ohne_platz:
            ende = min(max(_anzeige_breite(n) for n in namen) + 1 + breiten[0], platz)
            return _rechts_tabelle([
                [name + _auffuellen(werte[0], ende - _anzeige_breite(name), links=False), *werte[1:]]
                for name, werte in zip(["", *namen], [tage, *(w for _m, _n, w in drin)])]), raus
        raus.append(drin.pop(max(ohne_platz)[1]))
    return [], raus


def _ausblick_gedreht(rows: list[dict], metrics, lang: Lang, *,
                      ampel) -> tuple[list[str], list[str], list[tuple], list[str]]:
    """Ausblick mit Auswahl als gedrehte Tabelle (#3840, #3869 Entwurf A):
    (Tabellenzeilen, Groessen mit zu breiten Werten oder ohne Platz in der
    Tabelle (#3872) als ``Name: Mo w · Di w``, Groessen ohne Wert als
    ``(metric_id, Name)``, gebuendelte ``↳``-Vermerke). Gewitter bleibt immer
    in der Tabelle."""
    eintraege, ohne, gewitter = _gedreht_eintraege(rows, outlook_columns(metrics), lang,
                                                   ampel=ampel)
    tage = [_stage_wochentag(s, lang) for s in rows]
    grenze = min(_AUSBLICK_ZELLE_MAX, _TG_TABLE_WIDTH // max(1, len(tage)) - 1)
    schmal = [e for e in eintraege if all(_anzeige_breite(x) <= grenze for x in e[2])]
    tabelle, raus = _ausblick_tabelle(schmal, tage, lang)
    # Ausserhalb der Tabelle fehlt die Einheit: teilen sich Groessen einen
    # Kurznamen ("Regen"), steht dort ihr volles Katalog-Label (#3840).
    doppelt = Counter(n for _m, n, _w in eintraege) + Counter(n for _m, n in ohne)

    def name(m: str, n: str) -> str:
        return _voller_name(m, lang) if doppelt[n] > 1 else n

    breit: list[str] = []
    for eintrag in eintraege:
        if eintrag not in schmal or eintrag in raus:
            m, n, werte = eintrag
            breit += _zellen_packen([f"{name(m, n)}: {tage[0]} {werte[0]}"] + [
                f"{tag} {w}" for tag, w in zip(tage[1:], werte[1:])], _TG_PROSE_WIDTH)
    vermerke = [(i, v) for i, (stage, detail) in enumerate(zip(rows, gewitter))
                for v in (detail, stage.get("note")) if v]
    return (tabelle, breit, [(m, name(m, n)) for m, n in ohne],
            [f"{bereiche} ↳ {v}" for bereiche, v in vermerke_gebuendelt(vermerke, tage)])


def ausblick_teile(rows: list[dict], metrics, lang: Lang, *,
                   ampel) -> tuple[str, dict[str, bool]]:
    """(Ausblick-Rumpf als Telegram-HTML, Katalog-Kennung -> hat einen Wert)
    fuer Orte: "ohne Wert" buendelt dort der Aufrufer (#3869 B6)."""
    if metrics is None:
        return ausblick_telegram(rows, None, lang, ampel=ampel), {}
    tabelle, breit, ohne, vermerke = _ausblick_gedreht(rows, metrics, lang, ampel=ampel)
    leer = Counter(m for m, _n in ohne)
    spalten = Counter(c["metric_id"] for c in outlook_columns(metrics))
    return (_ausblick_html(tabelle, breit + vermerke, lang),
            {m: n > leer[m] for m, n in spalten.items()})


def _leerzeichen_vor_klammer(text: str) -> str:
    """``@4(`` wird ``@4 (``: "4 Uhr (mittel · 7 Uhr)" statt "4 Uhr(mittel ..." (#3873)."""
    return re.sub(r"(@\d+)\(", r"\1 (", text)


def _ausblick_html(tabelle: list[str], darunter: list[str], lang: Lang) -> str:
    darunter = [_leerzeichen_vor_klammer(z) for z in darunter]
    return "\n".join(z for z in [pre_tabelle(tabelle, lang=lang),
                                 *(_esc(stunde(z, lang)) for z in darunter)] if z)


def ausblick_telegram(rows: list[dict], metrics, lang: Lang, *, ampel) -> str:
    """Ausblick-Rumpf als Telegram-HTML (Trip, #3840): ``<pre>``-Tabelle, mit
    Auswahl gedreht und die Zeilen darunter als Text, samt "ohne Wert"."""
    if metrics is None:
        return pre_tabelle(_ausblick_tageszeilen(rows, None, lang, ampel=ampel), lang=lang)
    tabelle, breit, ohne, vermerke = _ausblick_gedreht(rows, metrics, lang, ampel=ampel)
    fehlend = _wrap(t("vergleich.telegram.ohne_wert", lang, liste=", ".join(n for _m, n in ohne)),
                    _TG_PROSE_WIDTH) if ohne else []
    return _ausblick_html(tabelle, breit + fehlend + vermerke, lang)


def _ausblick_tageszeilen(rows: list[dict], metrics, lang: Lang, *, ampel) -> list[str]:
    """Ausblick-Zeilen je Tag aus ``_outlook_lines`` (EIN Zellenbau fuer Trip
    und Orte, #3712 hierher verlegt), die Stunde ERST umgestellt (`` · 14 Uhr``
    statt ``@14``) und DANN auf die Telegram-Breite umbrochen -- sonst ragte die
    laengere Stundenform ueber die Zeilenbreite hinaus (#3047 p9, #3710).
    Ebenso vorab das Leerzeichen vor der Spitzenwert-Klammer (#3873).
    Umbrochen wird nur zwischen ganzen Zellen, im festen Zweig wie mit Auswahl
    (#3594: der Gewitter-Zusatz bleibt ganz); ein ``↳``-Vermerk bleibt
    unveraendert dahinter. Nur der feste Zweig (``metrics is None``); mit
    Auswahl baut ``ausblick_telegram`` die gedrehte Tabelle (#3840)."""
    zeilen: list[str] = []
    for stage in rows:
        tag = _outlook_lines([stage], metrics, lang=lang, ampel=ampel)[1:]
        vermerk = next((i for i, z in enumerate(tag) if z.lstrip().startswith("↳")), len(tag))
        zellen = [stunde(_leerzeichen_vor_klammer(c), lang)
                  for c in "  ".join(tag[:vermerk]).split("  ") if c]
        zeilen += _wrap_cells(zellen, _TG_PROSE_WIDTH)
        zeilen += [stunde(z, lang) for z in tag[vermerk:]]
    return zeilen


def render_telegram_incomplete_hint(missing_count: int, *, lang: Lang = "de") -> str:
    """Hinweis „Briefing unvollstaendig" (Issue #1370). Pure function.

    Bauart nach dem Vorbild des Nicht-abrufbar-Hinweises (#1348,
    ``email/unavailable_hint.py``): kurz, hochkontrastig eingeleitet, in
    Klartext-Deutsch fuer einen Wanderer ohne technisches Vorwissen — kein
    Fachbegriff, keine Statuscodes. Nennt die Anzahl der fehlenden Teile,
    damit der Nutzer weiss, wie viel ihm entgeht.
    """
    count = max(1, int(missing_count))
    return tn("telegram.hinweis.unvollstaendig", count, lang)


def render_telegram_bubbles(*, dc: UnifiedWeatherDisplayConfig, **kwargs) -> list[TelegramBubble]:
    """Einstieg ohne Ampel: loest die Abo-Ampel aus ``dc`` auf (#2799 S7b1a).

    Parameter wie ``render_telegram_bubbles_mit_ampel`` (ohne ``ampel``)."""
    return render_telegram_bubbles_mit_ampel(dc=dc, ampel=resolve_ampel(dc), **kwargs)


def render_telegram_bubbles_mit_ampel(
    *,
    segments: list[SegmentWeatherData],
    seg_tables: list[list[dict]],
    dc: UnifiedWeatherDisplayConfig,
    report_type: str,
    tz: ZoneInfo,
    trip_name: str = "",
    friendly_keys: Optional[set[str]] = None,
    stability_result: Optional[StabilityResult] = None,
    multi_day_trend: Optional[list[dict]] = None,
    # #1720 S2: fertig aufgeloeste Ausblick-Spalten (trip_report.py, aus dem
    # UNGEKOLLABIERTEN dc) -- None = Altbestand, [] = bewusst geleerte Auswahl.
    outlook_metrics: Optional[list[dict]] = None,
    outlook_state: Optional["OutlookState"] = None,
    outlook_horizon_days: Optional[int] = None,
    day_comparison: Optional["DayComparison"] = None,
    night_weather: Optional["NormalizedTimeseries"] = None,
    trip: Optional["Trip"] = None,
    has_gap: bool = False,
    day_window_start_hour: int = DAY_WINDOW_START_HOUR,
    day_window_end_hour: int = DAY_WINDOW_END_HOUR,
    starkregen_hint_text: Optional[str] = None,
    lang: Lang = "de",
    format_modes: Optional[dict[str, str]] = None,
    ampel: dict,
) -> list[TelegramBubble]:
    """Render die Telegram-Briefing-Bubble-Liste (Issue #1001). Pure function.

    Reihenfolge (#3712, ADR-0136): erste Nachricht (Kopf, Hinweise, Achtung
    oder „nichts Auffälliges", „Auf einen Blick" mit allen konfigurierten
    Metriken, aufklappbare Datenhinweise), je Segment/Ziel eine Tabellen-
    Bubble, optionaler Ausblick (``<pre>``-Tabelle), Aktionen (Inline-Keyboard).

    ``has_gap`` (Issue #1331/#1334 F008): vom echten Versandpfad bereits per
    ``notification_service.compute_has_gap()`` (aus
    ``day_window.build_day_window_points()``) ermittelte Ziel-Datenluecke —
    einziger Berechnungspunkt, wird 1:1 durchgereicht (Default False fuer
    Vorschau/Tests ohne echten Versandpfad). Dieser Renderer rechnet die
    Luecke nicht selbst nach.

    ``format_modes`` (#3047 Runde 7, #3063 P2): Roh/Einfach der Telegram-
    Liste (``build_format_modes`` der Telegram-``dc``) -- wirkt in
    Kurzuebersicht und Tabelle wie in der Mail. ``None`` = Altpfad ueber
    ``friendly_keys`` (Direktaufrufe ohne Versandpfad).
    """
    fkeys = friendly_keys if friendly_keys is not None else set()
    # Issue #2792 S1c-4b / #2799 S7b1a: die Ampel loest der Einstieg
    # ``render_telegram_bubbles`` bzw. das Trip-Briefing auf.
    layout = render_for_channel("telegram", dc, report_type)
    fenster = {"start_hour": day_window_start_hour, "end_hour": day_window_end_hour}
    blick = _blick_zeilen(
        segments, dc, report_type=report_type, tz=tz, fkeys=fkeys,
        night_weather=night_weather, has_gap=has_gap, fenster=fenster, ampel=ampel,
        lang=lang, format_modes=format_modes)
    warn, quellen = _amtliche_warnungen(segments, tz, trip, lang=lang)
    # Issue #1331/#1334 F008: has_gap kommt als expliziter Parameter vom
    # echten Versandpfad -- dieser Renderer rechnet die Luecke nicht nach.
    footer = _tg_day_footer(
        [sd for sd in segments if not sd.has_error], dc.get_enabled_metric_ids(),
        night_weather=night_weather, tz=tz, has_gap=has_gap,
        day_window_start_hour=day_window_start_hour,
        day_window_end_hour=day_window_end_hour, lang=lang, ampel=ampel,
        grenz_segmente=segments,
    )
    # Issue #3903: fehlende Gewitterdaten direkt unter den Werten.
    gewitter_satz = trip_gewitter_satz(
        segments, night_weather, multi_day_trend, outlook_metrics,
        werte_gezeigt="thunder" in dc.get_enabled_metric_ids(), lang=lang, tz=tz)
    erste = _erste_nachricht(
        _kopf_zeilen(trip_name, segments, report_type, tz, stability_result, lang),
        _hinweis_zeilen(segments, starkregen_hint_text, lang),
        _achtung_zeilen(blick, segments, seg_tables, warn, ampel=ampel, lang=lang),
        [w.text for w in blick] + ([_esc(gewitter_satz)] if gewitter_satz else []),
        _datenhinweise([footer] if footer else [], segments, day_comparison, report_type,
                       layout.demoted_count, quellen, lang),
        lang,
    )
    bubbles = [TelegramBubble(text=erste)]
    bubbles += _segment_bubbles(segments, seg_tables, layout, fkeys, ampel=ampel, lang=lang,
                                format_modes=format_modes)
    ausblick = _ausblick_bubble(multi_day_trend, outlook_metrics, outlook_state,
                                outlook_horizon_days, ampel=ampel, lang=lang)
    if ausblick is not None:
        bubbles.append(ausblick)
    # Aktionen-Bubble — einzige Bubble mit reply_markup.
    bubbles.append(TelegramBubble(
        text=t("telegram.kopf.aktionen", lang), reply_markup=ACTIONS_BUBBLE_BUTTONS))
    return bubbles


# ---------------------------------------------------------------------------
# Issue #3712 (ADR-0136): erste Nachricht mit Achtung-Block
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class _Wertzeile:
    """Eine Zeile „Auf einen Blick" (HTML ``Symbol Label Wert``) mit Stufe/Schaerfe."""
    mid: str
    text: str
    stufe: Optional[str]
    schaerfe: tuple


def _kopf_zeilen(trip_name: str, segments: list[SegmentWeatherData], report_type: str,
                 tz: ZoneInfo, stability_result: Optional[StabilityResult],
                 lang: Lang) -> list[str]:
    """``<b>🥾 {Trip}</b>`` und ``{Briefing-Art} · {Datum}[ · Wetterlage: {Label}]``.

    Datum in Ortszeit (Bug #397) und Kontosprache (#3591); Briefing-Art aus
    derselben Quelle wie die Mail (#3052). Das Wetterlage-Label bleibt
    unuebersetzt (Protokoll-Token) und ersetzt die fruehere Zeile ``WL: …``."""
    zeilen = [f"<b>🥾 {_esc(trip_name)}</b>"] if trip_name else []
    teile = [t("mail.kopf.briefing", lang, typ=briefing_typ(report_type, lang))]
    if segments:
        teile.append(fmt_date_numeric(local_dt(segments[0].segment.start_time, tz), lang))
    if stability_result is not None:
        teile.append(t("telegram.kopf.wetterlage", lang, label=stability_result.label))
    return zeilen + [_esc(" · ".join(teile))]


def _hinweis_zeilen(segments: list[SegmentWeatherData], starkregen_hint_text: Optional[str],
                    lang: Lang) -> list[str]:
    """„Amtliche Warnungen nicht abrufbar" (#1349) und Starkregen-Kurzfrist-
    hinweis (#1439) -- sicherheitsrelevant, daher ueber dem Achtung-Block."""
    zeilen = []
    if any_official_alerts_unavailable(segments):
        zeilen.append(_esc(render_official_alerts_unavailable_plain(ascii_safe=False, lang=lang)))
    if starkregen_hint_text:
        zeilen.append(_esc(render_starkregen_hint_plain(starkregen_hint_text)))
    return zeilen


def _blick_kontext(segments: list[SegmentWeatherData], *, tz: ZoneInfo,
                   night_weather: Optional["NormalizedTimeseries"], fenster: dict) -> dict:
    """Die EINE Tagesfenster-Berechnung je Briefing fuer alle Wertzeilen.

    #1319 D/#1410: Nacht-Untergrenzen; #3091: Temperatur-Extrema aus dem
    Tagesfenster (``max_ts`` liefert die Spitzenstunde, Format ``%02d``);
    #1498/#2205: Gewitter und Hagel aus derselben Quelle wie die Fusszeile;
    #3047 Runde 7 (B-L1): alle Groessen im Tagesfenster wie SMS/Mail."""
    ok = [sd for sd in segments if not sd.has_error]
    punkte = build_day_window_points(segments, night_weather, tz, **fenster)

    def _extrema(field: str) -> Optional[tuple[float, float, str, str]]:
        found = hiking_field_min_max_ts(punkte, field)
        if found is None:
            return None
        return (found[0], found[1], f"{local_hour(found[3], tz):02d}",
                f"{local_hour(found[2], tz):02d}")

    return {
        "night_min": night_temp_min_c(night_weather, segments, tz),
        "night_felt": night_wind_chill_min_c(night_weather, segments, tz),
        "hiking_temp_extrema": _extrema("t2m_c"),
        "hiking_felt_extrema": _extrema("wind_chill_c"),
        "day_thunder_sev": _day_window_thunder_severity(ok, night_weather, tz, **fenster),
        "day_thunder_hail_note": _day_window_hail_note(ok, night_weather, tz, **fenster),
        "day_thunder_gap": _day_window_thunder_gap(ok, night_weather, tz, **fenster),
    }


def _wertzeile(mid: str, wert: str, stufe: Optional[str], schaerfe: tuple,
               lang: Lang) -> _Wertzeile:
    """``Symbol Label Wert`` (Katalog-Symbol und -Label, ``@h`` -> `` · h Uhr``),
    ab gelb mit Ampelpunkt und Fettdruck (``telegram_blocks.wert_zeile``)."""
    metrik = get_metric(mid)
    text = wert_zeile(f"{metrik.label(lang)} {_wert_mit_einheit(metrik, wert)}", stufe,
                      lang=lang, symbol=metrik.symbol)
    return _Wertzeile(mid, text, stufe, schaerfe)


# Zahl oder Spanne ``lo – hi`` (#3712), je Ende optional mit eingeschmolzener
# Himmelsrichtung (`` W``, DE/EN), optional gefolgt von der Stunde ``@h``.
_ZAHL_RICHTUNG = r"(-?\d+(?:\.\d+)?)( (?:N|NO|NE|O|E|SO|SE|S|SW|W|NW))?"
_BLICK_ZAHL = re.compile(rf"{_ZAHL_RICHTUNG}(?: – {_ZAHL_RICHTUNG})?(@\d{{1,2}})?")


def _wert_mit_einheit(metrik, wert: str) -> str:
    """Issue #3712: Katalog-Einheit (``display_unit`` vor ``unit``) hinter einen
    reinen Zahlen-/Spannenwert, nach derselben Regel wie der Orte-Steckbrief
    (``metric_format.mit_einheit``: ``°C``/``%`` angeklebt, sonst mit
    Leerzeichen), vor der Stunde ``@h``. Eine angehaengte Himmelsrichtung
    steht hinter der Einheit (``20 km/h W``); gleiche Richtung an beiden
    Enden einer Spanne einmal am Ende (``10 – 52 km/h W``), verschiedene je
    Ende (``10 km/h SW – 52 km/h W``). Woerter, Symbole, ``–`` und Werte mit
    eigener Einheit bleiben unveraendert; die Zahlen selbst nie."""
    m = _BLICK_ZAHL.fullmatch(wert)
    if m is None:
        return wert
    lo, lo_dir, hi, hi_dir, stunde = m.groups()
    einheit = metrik.display_unit or metrik.unit
    if hi is None:
        kern = mit_einheit(lo, einheit) + (lo_dir or "")
    elif lo_dir == hi_dir:
        kern = mit_einheit(f"{lo} – {hi}", einheit) + (hi_dir or "")
    else:
        kern = (f"{mit_einheit(lo, einheit)}{lo_dir or ''} – "
                f"{mit_einheit(hi, einheit)}{hi_dir or ''}")
    return kern + (stunde or "")


def _nacht_wertzeile(mid: str, k: dict, enabled: set[str], report_type: str,
                     *, ampel: dict, lang: Lang) -> Optional[_Wertzeile]:
    """Issue #1484/#1660: eigene Zeile der Nacht-Untergrenze (``<tag>_night``)
    nur abends und nur ohne die zugehoerige Tagesgroesse ``<tag>`` (die traegt
    den Nachtwert selbst)."""
    wert = k["night_min"] if mid == "temperature_night" else k["night_felt"]
    if mid.removesuffix("_night") in enabled or report_type != "evening" or wert is None:
        return None
    return _wertzeile(mid, f"{wert:.1f}", *_stufe_der_zahlen(mid, [wert], ampel=ampel), lang)


def _blick_zeilen(segments: list[SegmentWeatherData], dc: UnifiedWeatherDisplayConfig, *,
                  report_type: str, tz: ZoneInfo, fkeys: set[str],
                  night_weather: Optional["NormalizedTimeseries"], has_gap: bool,
                  fenster: dict, ampel: dict, lang: Lang,
                  format_modes: Optional[dict[str, str]]) -> list[_Wertzeile]:
    """„Auf einen Blick": je konfigurierter Metrik eine Zeile in Auswahlfolge
    (AC-3 von #1001, ``telegram_kurzform`` wirkungslos). Wert, Stufe und
    Schaerfe aus ``_overview_teile`` -- eine Rechenquelle (Paritaet zu SMS/Mail)."""
    from output.renderers.email.helpers import should_merge_wind_dir

    k = _blick_kontext(segments, tz=tz, night_weather=night_weather, fenster=fenster)
    tabellen = [_day_window_rows(segments, night_weather, tz, dc, **fenster)]
    enabled = set(dc.get_enabled_metric_ids())
    zeilen: list[_Wertzeile] = []
    for mid in dc.get_enabled_metric_ids():
        # vor den Gates: die Nachtfenster-Skalare (Katalog ``*_night``) sind eigens behandelt
        if mid.endswith("_night"):
            zeile = _nacht_wertzeile(mid, k, enabled, report_type, ampel=ampel, lang=lang)
            zeilen += [zeile] if zeile else []
            continue
        # #2422 S6 (B5): zusammengefuehrte Windrichtung steckt in der Windzeile;
        # #1728: die vier Tagesrichtungen sind reine Sichtbarkeits-Gates.
        if (mid == "wind_direction" and should_merge_wind_dir(dc)) or mid in VISIBILITY_GATE_IDS:
            continue
        _label, _kurz, stufe, schaerfe, wert = _overview_teile(
            mid, tabellen, fkeys, report_type=report_type,
            night_min_c=k["night_min"] if "temperature_night" in enabled else None,
            night_wind_chill_min_c=k["night_felt"] if "wind_chill_night" in enabled else None,
            hiking_temp_extrema=k["hiking_temp_extrema"],
            hiking_felt_extrema=k["hiking_felt_extrema"], has_gap=has_gap,
            day_thunder_sev=k["day_thunder_sev"], day_thunder_hail_note=k["day_thunder_hail_note"],
            day_thunder_gap=k["day_thunder_gap"], ampel=ampel, lang=lang, format_modes=format_modes)
        zeilen.append(_wertzeile(mid, wert, stufe, schaerfe, lang))
    return zeilen


def _zelle_ab_gelb(mid: str, wert, *, ampel: dict) -> bool:
    """Erreicht eine Stundenzelle der Segment-Tabelle gelb oder schlechter?"""
    if wert is None:
        return False
    if mid == "thunder":
        return _gewitter_stufe(wert, ampel=ampel)[0] is not None
    if not faerbt_an("telegram_stunde", mid):
        return False
    try:
        return gelb_oder_schlechter(ampel, mid, float(wert))
    except (TypeError, ValueError):
        return False


def _segmente_ab_gelb(mid: str, segments: list[SegmentWeatherData],
                      seg_tables: list[list[dict]], *, ampel: dict, lang: Lang) -> str:
    """Segmente bzw. Ziel, deren Stundenzeilen diese Groesse gelb oder
    schlechter erreichen ("" wenn keines -- nie ein Segment erfinden, das
    Tagesfenster reicht ueber die Gehzeit hinaus)."""
    key = _col_key(mid)
    return ", ".join(
        _segment_bezeichnung(sd, lang=lang) for sd, rows in zip(segments, seg_tables)
        if not sd.has_error and any(_zelle_ab_gelb(mid, r.get(key), ampel=ampel) for r in rows))


def _achtung_zeilen(blick: list[_Wertzeile], segments: list[SegmentWeatherData],
                    seg_tables: list[list[dict]], warn: list[str], *, ampel: dict,
                    lang: Lang) -> list[str]:
    """``<b>Achtung</b>`` + die Wertzeilen ab gelb (Text = Blick-Zeile, eine
    Quelle), vom schaerfsten Wert abwaerts, je mit `` · {Segmente}``; danach
    die amtlichen Warnungen. Ohne beides: ``✅ nichts Auffälliges``."""
    auffaellig = sorted((w for w in blick if w.stufe), key=lambda w: w.schaerfe, reverse=True)
    zeilen = []
    for w in auffaellig:
        orte = _segmente_ab_gelb(w.mid, segments, seg_tables, ampel=ampel, lang=lang)
        zeilen.append(f"{w.text} · {_esc(orte)}" if orte else w.text)
    zeilen += warn
    if not zeilen:
        return [_esc(t("telegram.achtung.ruhig", lang))]
    return [f"<b>{_esc(t('telegram.kopf.achtung', lang))}</b>", *zeilen]


def _datenhinweise(fusszeile: list[str], segments: list[SegmentWeatherData],
                   day_comparison: Optional["DayComparison"], report_type: str,
                   demoted_count: int, quellen: list[str], lang: Lang) -> str:
    """Aufklappbarer Block „Hinweise zu den Daten": Tages-Fusszeile, Ersatz-
    quellen (#1492, Auswahl geteilt mit der Mail), Vortag (#752), Kappungs-
    hinweis (#1741) und Quellen der amtlichen Warnung; leer -> ""."""
    zeilen = list(fusszeile)
    zeilen += build_fallback_lines(select_fallback_meta(segments), lang=lang)
    vortag = _tg_vortag_line(day_comparison, report_type, lang=lang)
    notice = telegram_metric_notice(demoted_count, context="route", lang=lang)
    zeilen += [z for z in (vortag, notice) if z]
    html_zeilen = [_esc(z) for z in zeilen] + quellen
    if not html_zeilen:
        return ""
    return aufklappbar([f"<b>{_esc(t('telegram.kopf.datenhinweise', lang))}</b>", *html_zeilen])


def _erste_nachricht(kopf: list[str], hinweise: list[str], achtung: list[str],
                     blick: list[str], block: str, lang: Lang) -> str:
    """Kopf, Leerzeile, ggf. Hinweise, Achtung (oder ✅), Leerzeile,
    ``<b>Auf einen Blick</b>`` + Wertzeilen, aufklappbare Datenhinweise."""
    zeilen = [*kopf, ""]
    if hinweise:
        zeilen += [*hinweise, ""]
    zeilen += [*achtung, "", f"<b>{_esc(t('telegram.kopf.blick', lang))}</b>", *blick]
    return "\n".join(zeilen + ([block] if block else []))


def _segment_bubbles(segments: list[SegmentWeatherData], seg_tables: list[list[dict]],
                     layout, fkeys: set[str], *, ampel: dict, lang: Lang,
                     format_modes: Optional[dict[str, str]]) -> list[TelegramBubble]:
    """Je Segment/Ziel eine Bubble: Mini-Header + echte Monospace-Tabelle."""
    bubbles = []
    for seg_data, rows in zip(segments, seg_tables):
        if seg_data.has_error:
            bubbles.append(TelegramBubble(text=_esc(
                t("telegram.segment.keine_daten", lang, id=seg_data.segment.segment_id))))
            continue
        text_lines = _wrap(_esc(_segment_mini_header(seg_data, lang=lang)), _TG_PROSE_WIDTH)
        if layout.table_columns and rows:
            table_lines = _narrow_table(
                layout.table_columns, rows, fkeys, _TG_TABLE_WIDTH, ampel=ampel, lang=lang,
                format_modes=format_modes)
            escaped_table = "\n".join(_esc(ln) for ln in table_lines)
            text_lines = text_lines + ["<pre>", escaped_table, "</pre>"]
        bubbles.append(TelegramBubble(text="\n".join(text_lines)))
    return bubbles


def _ausblick_bubble(multi_day_trend: Optional[list[dict]], outlook_metrics: Optional[list[dict]],
                     outlook_state: Optional["OutlookState"], outlook_horizon_days: Optional[int],
                     *, ampel: dict, lang: Lang) -> Optional[TelegramBubble]:
    """3-Tages-Ausblick als Kopf + ``<pre>``-Tabelle (#3712, derselbe Zeilenbau
    wie bei Orten). #1720 S2: eine bewusst geleerte Auswahl ([]) laesst die
    Bubble GANZ entfallen; Fix #1486: ohne Daten die Zustandszeile."""
    if outlook_metrics == []:
        return None
    kopf = t("telegram.kopf.ausblick", lang)
    if multi_day_trend:
        tabelle = ausblick_telegram(multi_day_trend, outlook_metrics, lang, ampel=ampel)
        return TelegramBubble(text=f"{_esc(kopf)}\n{tabelle}")
    if outlook_state is not None and outlook_state != _OutlookState.FOUND:
        state_line = _esc(render_outlook_state_plain(
            outlook_state, outlook_horizon_days, lang=lang))
        return TelegramBubble(text=kopf + "\n" + state_line)
    return None


# #2799 S7b1a: der Einstieg ``render_telegram_bubbles`` reicht per ``**kwargs``
# durch, zeigt aber die Parameter des Ziels (ohne ``ampel``) -- eine Quelle.
_ZIEL = inspect.signature(render_telegram_bubbles_mit_ampel)
render_telegram_bubbles.__signature__ = _ZIEL.replace(
    parameters=[p for p in _ZIEL.parameters.values() if p.name != "ampel"])
