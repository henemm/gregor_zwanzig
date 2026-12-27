"""Plain-text email body rendering (β3 channel renderer).

SPEC: docs/specs/modules/output_channel_renderers.md §A1+§A5+§A6.
GOLDENS: tests/golden/email/{profil}-plain.txt (§A7 Pflicht-Gate).

Bit-identical to TripReportFormatter._render_plain() pre-β3.
"""
from __future__ import annotations

import inspect
from datetime import datetime, timezone
from typing import TYPE_CHECKING, Optional
from zoneinfo import ZoneInfo

from app.ampel import resolve_ampel
from app.models import (
    SegmentWeatherData, ThunderLevel, UnifiedWeatherDisplayConfig,
    WeatherChange,
)

if TYPE_CHECKING:
    from app.models import NormalizedTimeseries, StabilityResult
    from output.renderers.email.outlook_state_hint import OutlookState
    from services.day_comparison import DayComparison
from app.profile import ActivityProfile
from i18n import Lang, t
from output.metric_format import nacht_hinweis_minimum
# Issue #2134: EINE Quelle fuer den Befehlssatz. Import-Richtung ist etabliert
# und zirkelfrei (`renderers/narrow.py:52` holt sich ACTIONS_BUBBLE_BUTTONS aus
# demselben Modul); die Gegenrichtung existiert nicht.
from output.renderers.email.command_block import render_commands_plain
from utils.timezone import local_fmt

from output.renderers.day_window import (
    DAY_WINDOW_END_HOUR, DAY_WINDOW_START_HOUR, display_end_time,
)
from output.renderers.fallback_notice import (
    build_fallback_lines, select_fallback_meta, trip_gewitter_satz,
)
from output.renderers.trip_metric_ids import resolve_trip_active_metrics
from output.renderers.email.helpers import (
    build_confidence_hint, build_metrics_summary_pills, build_origin_footer,
    build_segment_label,
    build_column_legend,
    build_units_legend, format_change_line, format_km_range,
    render_origin_footer_text, tone_symbol, trip_email_col_order,
    visible_cols,
)
from output.metric_format import fmt_val
from output.renderers.email.profile_signature import profile_signature
from output.renderers.alert.official_alerts import (
    collect_trip_alert_entries, render_official_alerts_plain,
)
from output.renderers.email.unavailable_hint import (
    any_official_alerts_unavailable, render_official_alerts_unavailable_plain,
)
from output.renderers.email.starkregen_hint import render_starkregen_hint_plain
from output.renderers.email.undelivered_hint import (
    has_undelivered, render_undelivered_plain,
)
# Epic #1301 B4: geteilter Ausblick-Renderer (Trip/Compare-Teilungs-Invariante)
from output.renderers.email.outlook import render_outlook_plain
from output.renderers.email.outlook_state_hint import (
    OutlookState as _OutlookState, render_outlook_state_plain,
)


def _report_heading(trip_name: str, report_type: str, lang: Lang) -> str:
    """Kopfzeile „<Trip> - <Art>-Bericht" in Nutzersprache (#3047 AC-17)."""
    if report_type in ("morning", "evening", "alert"):
        # i18n-dynamic: mail.kopf.bericht_
        return t(f"mail.kopf.bericht_{report_type}", lang, name=trip_name)
    return t("mail.kopf.bericht_allgemein", lang, name=trip_name,
             typ=report_type.title())


def _warn_block_lines(segments: list[SegmentWeatherData],
                      starkregen_hint_text: Optional[str], lang: Lang) -> list[str]:
    """Warnblock des Klartexts (amtliche Warnungen, Ausfall-Hinweis,
    Starkregen) -- Inhalt und Reihenfolge wie ``warn_block_html``."""
    lines: list[str] = []
    # Issue #1087: amtliche Warnungen, gemeinsamer Renderer (Epic #1073 Punkt 6).
    _alert_entries = collect_trip_alert_entries(segments)
    if _alert_entries:
        lines.append(f"━━ {t('mail.warnungen.ueberschrift', lang)} ━━")
        for _line in render_official_alerts_plain(_alert_entries, lang=lang):
            lines.append(f"  ⚠️ {_line}")
        lines.append("")
    # Issue #1348: Hinweis "amtliche Warnungen nicht abrufbar" — orthogonal zu
    # echten Warnungen, nur bei gesetztem Ausfall-Flag (Byte-Gleichheit sonst).
    if any_official_alerts_unavailable(segments):
        lines.append(f"  {render_official_alerts_unavailable_plain(lang=lang)}")
        lines.append("")
    # Issue #1439: Starkregen-Kurzfristhinweis (planmaessiger Pfad).
    if starkregen_hint_text:
        lines.append(f"  {render_starkregen_hint_plain(starkregen_hint_text)}")
        lines.append("")
    return lines


def _render_text_table(rows: list[dict], *, friendly_keys: set[str],
                       format_modes: Optional[dict[str, str]] = None,
                       col_order: Optional[list[str]] = None,
                       lang: Lang = "de", ampel: dict) -> str:
    """Plain-text table from row dicts."""
    if not rows:
        return f"  {t('mail.tabelle.keine_daten', lang)}"
    cols = visible_cols(rows)
    if not cols:
        # #3047 J3: ohne Metrikspalte entfaellt die Tabelle ganz (kein
        # Zeit-Geruest) -- Paritaet zu html._render_html_table.
        return ""
    if col_order:
        # Fix #1575 Scheibe 2: dieselbe ordered+remaining-Merge-Logik wie
        # html.py:664-682 (geteilter col_order aus helpers.email_col_order).
        col_map = {k: label for k, label in cols}
        ordered = [(k, col_map[k]) for k in col_order if k in col_map]
        remaining = [(k, label) for k, label in cols if k not in col_order]
        cols = ordered + remaining
    # Issue #3047 AC-17: Zeitspalten-Kopf in Nutzersprache; die Metrik-
    # Kuerzel (col_label) sind Protokoll-Token und bleiben unuebersetzt.
    headers = ([(t("mail.tabelle.zeit", lang), "time")]
               + [(label, key) for key, label in cols])
    widths = []
    for label, key in headers:
        w = len(label)
        for r in rows:
            val_str = (
                fmt_val(key, r.get(key), friendly_keys=friendly_keys,
                        row=r, format_modes=format_modes, lang=lang, ampel=ampel)
                if key != "time" else r["time"]
            )
            w = max(w, len(val_str))
        widths.append(w + 1)

    hdr = "  ".join(h[0].ljust(w) for h, w in zip(headers, widths))
    sep = "  ".join("-" * w for w in widths)
    lines = [f"  {hdr}", f"  {sep}"]
    for r in rows:
        parts = []
        for (label, key), w in zip(headers, widths):
            val_str = (
                r["time"] if key == "time"
                else fmt_val(key, r.get(key), friendly_keys=friendly_keys,
                             row=r, format_modes=format_modes, lang=lang, ampel=ampel)
            )
            parts.append(val_str.ljust(w))
        lines.append(f"  {'  '.join(parts)}")
    return "\n".join(lines)


def render_plain(*, dc: UnifiedWeatherDisplayConfig, **kwargs) -> str:
    """Einstieg ohne Ampel: loest die Abo-Ampel aus ``dc`` auf (#2799 S7b1b).

    Parameter wie ``render_plain_mit_ampel`` (ohne ``ampel``)."""
    return render_plain_mit_ampel(dc=dc, ampel=resolve_ampel(dc), **kwargs)


def render_plain_mit_ampel(
    *,
    segments: list[SegmentWeatherData],
    seg_tables: list[list[dict]],
    trip_name: str,
    report_type: str,
    dc: UnifiedWeatherDisplayConfig,
    night_rows: list[dict],
    night_weather: Optional["NormalizedTimeseries"] = None,
    has_gap: bool = False,
    day_window_start_hour: int = DAY_WINDOW_START_HOUR,
    day_window_end_hour: int = DAY_WINDOW_END_HOUR,
    thunder_forecast: Optional[dict] = None,
    changes: Optional[list[WeatherChange]],
    stage_name: Optional[str],
    stage_stats: Optional[dict],
    multi_day_trend: Optional[list[dict]],
    outlook_state: Optional["OutlookState"] = None,
    outlook_horizon_days: Optional[int] = None,
    outlook_metrics: Optional[list[dict]] = None,
    email_rows: Optional[tuple] = None,
    compact_summary: Optional[str],
    tz: ZoneInfo,
    friendly_keys: set[str],
    format_modes: Optional[dict[str, str]] = None,
    profile: Optional[ActivityProfile] = None,
    stability_result: Optional["StabilityResult"] = None,
    show_stage_stats: bool = True,
    show_stability: bool = True,
    day_comparison: Optional["DayComparison"] = None,
    trip_metrics_altbestand: bool = True,
    undelivered: Optional[list] = None,
    starkregen_hint_text: Optional[str] = None,
    lang: Lang = "de",
    # #2799 S7b1b: Ampel des Einstiegs (Abo oder bezugsbereinigt), Pflicht.
    ampel: dict,
    **_ignored,
) -> str:
    """Render full plain-text e-mail body. Pure function.

    Issue #790: removed parameters (highlights, daylight, show_highlights,
    daily_summary_metrics, show_metrics_summary) are absorbed by **_ignored
    for backward compatibility — they no longer affect output.

    Issue #1331/#1334 F002: ``has_gap`` ist ein expliziter Parameter (Default
    False) — s. ``render_html`` fuer die Begruendung.
    """
    sig = profile_signature(profile, lang=lang)
    # Fix #1575 Scheibe 2: einmal berechnen, an beide Aufrufstellen von
    # _render_text_table() durchreichen (Segment- UND Nacht-Tabelle, AC-7).
    # Issue #3096: Spaltenfolge aus den Resolver-E-Mail-Zeilen (Adapter).
    _col_order = trip_email_col_order(dc, report_type, email_rows)
    lines = []
    # Bug #397: Datums-Header in Ortszeit (passt zu lokalen Segment-Zeiten).
    report_date = local_fmt(segments[0].segment.start_time, tz, "%d.%m.%Y")
    lines.append(f"{sig.icon} {sig.eyebrow}")
    lines.append(_report_heading(trip_name, report_type, lang))
    if stage_name:
        lines.append(stage_name)
    lines.append(report_date)
    if stage_stats and show_stage_stats:
        parts = []
        if "distance_km" in stage_stats:
            parts.append(f"{stage_stats['distance_km']:.1f} km")
        if "ascent_m" in stage_stats:
            parts.append(f"↑{stage_stats['ascent_m']:.0f}m")
        if "descent_m" in stage_stats:
            parts.append(f"↓{stage_stats['descent_m']:.0f}m")
        if "max_elevation_m" in stage_stats:
            parts.append(f"max. {stage_stats['max_elevation_m']}m")
        lines.append(" | ".join(parts))
    lines.append("")

    # #3047 WV6: Warnblock direkt nach dem Kopf, vor jedem Metrik-Inhalt --
    # dieselbe Stelle wie ``warn_block_html`` im HTML-Teil.
    lines.extend(_warn_block_lines(segments, starkregen_hint_text, lang))

    if compact_summary:
        lines.append(compact_summary)
        lines.append("")

    # Issue #790/#795/RC4: Vortag-Einordnung — eigene abgesetzte Zeile oben,
    # genau EINE Zeile (kein Block, keine graue Fußnote).
    from services.day_comparison import summarize_day_comparison
    _raw_active_metric_ids = [mc.metric_id for mc in dc.metrics if mc.enabled]
    _selected_metrics_for_vortag = (
        None if (not _raw_active_metric_ids and trip_metrics_altbestand)
        else _raw_active_metric_ids
    )
    _day_comparison_line = summarize_day_comparison(
        day_comparison,
        selected_metrics=_selected_metrics_for_vortag, lang=lang,
    )
    if _day_comparison_line:
        lines.append(_day_comparison_line)
        lines.append("")

    # Issue #795/RC2/AC-1/#1394 (T2): Metriken-Überblick VOR den
    # Segment-Tabellen (Hierarchie HTML==Plain). Gemeinsamer Resolver statt
    # eigener Ersatzliste — Fall B (bewusste Leerauswahl) laesst den Block
    # vollstaendig entfallen (AC-2).
    _pill_metric_ids = resolve_trip_active_metrics(
        dc.metrics, altbestand=trip_metrics_altbestand,
    )
    if _pill_metric_ids:
        # Issue #2792 S1c-4b (E1): Erwaehnung nach der Ampel, `sms_threshold`
        # wirkt nicht mehr. Issue #1728 Scheibe 1 (DEC-5): unbedingt die
        # Spanne, kein Lesen von ``mc.aggregations``.
        _plain_pills = build_metrics_summary_pills(
            segments, _pill_metric_ids, tz=tz,
            night_weather=night_weather, has_gap=has_gap,
            day_window_start_hour=day_window_start_hour,
            day_window_end_hour=day_window_end_hour, lang=lang, ampel=ampel,
            report_type=report_type,
        )
    else:
        _plain_pills = []
    # #3047 F008b: ohne Kachel (z.B. nur Nacht-Tiefsttemperatur gewaehlt)
    # entfaellt auch die Ueberschrift -- wie im HTML und in der Kompaktmail.
    if _plain_pills:
        lines.append(f"━━ {t('mail.pille.ueberschrift', lang)} ━━")
        for _lbl, _tone in _plain_pills:
            _sym = tone_symbol(_tone)
            # #2799 S7a3b: typografisches Minus der Nacht-Pille nur im HTML.
            _lbl = _lbl.replace("\u2212", "-")
            lines.append(f"  {_sym + ' ' if _sym else ''}{_lbl}")
    # Issue #3903: fehlende Gewitterdaten direkt unter den Werten.
    _gewitter_satz = trip_gewitter_satz(
        segments, night_weather, multi_day_trend, outlook_metrics,
        werte_gezeigt="thunder" in _pill_metric_ids, lang=lang, tz=tz)
    if _gewitter_satz:
        lines.append(f"  {_gewitter_satz}")
    if _plain_pills or _gewitter_satz:
        lines.append("")

    # Issue #122 / F12: Stabilitäts-Label (vor dem Konfidenz-Hinweis).
    if stability_result is not None and show_stability:
        # Issue #2665: dieselben Schluessel wie HTML (``mail.stabilitaet.*``).
        # Unbekanntes Label: KeyError wie bisher (HTML-Zweig ebenso).
        _key = {"STABIL": "stabil", "WECHSELHAFT": "wechselhaft",
                "FRAGIL": "fragil"}[stability_result.label]
        lines.append("---")
        # i18n-dynamic: mail.stabilitaet.
        lines.append(t(f"mail.stabilitaet.{_key}", lang))
        lines.append("---")
        lines.append("")

    # Issue #121 / AC-12 + AC-13: confidence hint (only when uncertain).
    confidence_hint = build_confidence_hint(
        segments, now=datetime.now(tz), tz=tz, lang=lang,
    )
    if confidence_hint:
        lines.append(confidence_hint)
        lines.append("")

    if changes:
        lines.append(f"━━ {t('mail.aenderungen.ueberschrift', lang)} ━━")
        for c in changes:
            label = build_segment_label(c, segments, tz=tz)
            lines.append(f"  {format_change_line(c, label)}")
        lines.append("")

    for seg_data, rows in zip(segments, seg_tables):
        seg = seg_data.segment
        if seg_data.has_error:
            lines.append(f"━━ {t('mail.segment.fehler_titel_plain', lang, id=seg.segment_id)} ━━")
            lines.append(f"  {t('mail.segment.fehler_detail', lang)}")
            lines.append("")
            continue
        _tabelle = _render_text_table(rows, friendly_keys=friendly_keys,
                                      format_modes=format_modes,
                                      col_order=_col_order, lang=lang, ampel=ampel)
        if rows and not _tabelle:
            # #3047 N7: ohne Metrikspalte (bewusst leere Auswahl) entfaellt der
            # Segment-Block GANZ -- keine Ueberschrift ohne Tabelle (wie HTML).
            continue
        s_elev = int(seg.start_point.elevation_m or 0)
        e_elev = int(seg.end_point.elevation_m or 0)
        if seg.segment_id == "Ziel":
            lines.append(f"━━ \U0001f3c1 {t('mail.ziel.zeile', lang)}: {local_fmt(seg.start_time, tz)}–{local_fmt(display_end_time(seg), tz)} | {s_elev}m ━━")
        else:
            elev_arrow = "↑" if e_elev >= s_elev else "↓"
            _km_range = format_km_range(
                seg.start_point.distance_from_start_km,
                seg.end_point.distance_from_start_km,
            )
            lines.append(f"━━ Segment {seg.segment_id}: {_km_range} | {local_fmt(seg.start_time, tz)}–{local_fmt(seg.end_time, tz)} | {elev_arrow}{s_elev}m → {e_elev}m ━━")
        lines.append(_tabelle)
        lines.append("")

    # Issue #3047 AC-15: dieselben format_modes wie die Etappentabelle
    # (und wie die HTML-Nachttabelle), sonst kippt Roh/Einfach.
    # #3047 N7: ohne Metrikspalte entfaellt der Nachtblock GANZ (samt
    # Ueberschrift und Ankunftszeile), wie im HTML-Teil.
    _nacht = _render_text_table(night_rows, friendly_keys=friendly_keys,
                                format_modes=format_modes,
                                col_order=_col_order, lang=lang,
                                ampel=ampel) if night_rows else ""
    if _nacht:
        last_seg = segments[-1].segment
        _hoehe = int(last_seg.end_point.elevation_m or 0)
        lines.append(f"━━ {t('mail.nacht.am_ziel', lang, hoehe=_hoehe)} ━━")
        lines.append(t("mail.nacht.ankunft", lang,
                       zeit=local_fmt(display_end_time(last_seg), tz)))
        lines.append(_nacht)
        if nacht_hinweis_minimum(dc):  # #4091: Katalogfeld
            lines.append(f"  {t('mail.nacht.hinweis_minimum', lang)}")
        lines.append("")

    # Issue #1720 S1: DASSELBE Ergebnis wie im HTML-Zweig, weil beide es vom
    # Aufrufer bekommen statt es je einzeln aufzuloesen (F001, s. html.py).
    # None = Altbestand, [] = bewusst geleert (ganzer Block weg).
    _outlook_metrics = outlook_metrics

    # Issue #1313 (E1): Gewitter-Vorschau entfaellt, wenn der Mehrtages-
    # Ausblick in derselben Mail aktiv ist (gleiche Datenquelle, Dopplung).
    outlook_active = bool(multi_day_trend) and _outlook_metrics != []

    if thunder_forecast and not outlook_active:
        # Fix #1482: Ueberschrift nur mit Eintraegen -- dieselbe Absicherung,
        # die die HTML-Fassung schon hat (`if items:`). Seit #1482 kann
        # `thunder_forecast` ausschliesslich den SMS-Luecken-Marker
        # ("_gap_offsets") tragen; ohne diese Klammer stuende hier eine leere
        # "Gewitter-Vorschau". Fuer jede bisherige Eingabe unveraendert.
        _thunder_lines: list[str] = []
        for key in ("+1", "+2"):
            if key in thunder_forecast:
                fc = thunder_forecast[key]
                icon = "⚡ " if fc.get("level") and fc["level"] != ThunderLevel.NONE else ""
                # Issue #2205: der Hagel-Zusatz steht seit #2205 IN `fc['text']`
                # (Tagesteil vor dem Nacht-Halbsatz, Zeitplaner) -- ein Suffix
                # hinter der ganzen Zeile klebte am Nacht-Halbsatz bzw. doppelte.
                _thunder_lines.append(f"  {fc['date']}: {icon}{fc['text']}")
        if _thunder_lines:
            lines.append(f"━━ {t('mail.gewitter.vorschau_titel', lang)} ━━")
            lines.extend(_thunder_lines)
            lines.append("")

    if outlook_active:
        # Epic #1301 B4: Ausblick-Klartext-Block in geteilten Baustein
        # extrahiert (Trip/Compare-Teilungs-Invariante) -- show_acc=True
        # bleibt zeichengleich zum bisherigen Inline-Verhalten.
        lines.append(render_outlook_plain(multi_day_trend, show_acc=True,
                                          metrics=_outlook_metrics, lang=lang,
                                          ampel=ampel))
    elif outlook_state is not None and outlook_state != _OutlookState.FOUND:
        # Fix #1486: der Ausblick entfaellt nicht mehr wortlos, er sagt warum.
        # Aufrufer ohne `outlook_state` (Default None) bleiben unveraendert.
        lines.append(f"━━ {t('mail.ausblick.name', lang)} ━━")
        lines.append(render_outlook_state_plain(outlook_state, outlook_horizon_days,
                                                lang=lang))
        lines.append("")

    # Issue #1461 S3b-1: was seit dem letzten Briefing einen Kanal NICHT
    # erreicht hat. Geteilter Baustein (Trip + Ortsvergleich); ohne Vorfaelle
    # erscheint gar nichts -> Zeichen-Gleichheit im Normalfall.
    if has_undelivered(undelivered):
        lines.append("")
        lines.append(render_undelivered_plain(undelivered, tz=tz, lang=lang))
        lines.append("")

    # Antwort-Kommandos (Issue #731: abruf-zentrierter Grundbefehlssatz).
    # Issue #2134: abgeleitet aus `_COMMAND_SPECS` — dieselbe Quelle wie die
    # Erkennung, der HTML-Block und beide Fehlertexte. Vorher fehlte STRECKE
    # hier und zusätzlich RUHETAG im HTML.
    lines.append("")
    lines.append(render_commands_plain("route", lang=lang))
    lines.append("")

    all_rows = [r for tbl in seg_tables for r in tbl]
    legend_text = build_units_legend(all_rows, lang=lang) if all_rows else ""
    if legend_text:
        lines.append(legend_text)
    # Issue #1472: zweite Legenden-Zeile, die die englischen Spaltenkuerzel
    # aufloest (ADR-0042-Bedingung an der Stelle, an der gelesen wird).
    # #2136/ADR-0068 (AC-5): zusaetzlich die im 3-Tages-Ausblick DERSELBEN
    # Mail sichtbaren Kuerzel -- `outlook_active`/`_outlook_metrics` sind
    # bereits weiter oben fuer den Ausblick-Block selbst aufgeloest.
    column_legend_text = (
        build_column_legend(all_rows, _outlook_metrics, outlook_active=outlook_active,
                            lang=lang)
        if all_rows or outlook_active else ""
    )
    if column_legend_text:
        lines.append(column_legend_text)
    lines.append("-" * 60)
    lines.append(t("mail.fusszeile.erstellt", lang,
                   zeit=datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')))
    model_name = segments[0].timeseries.meta.model if segments[0].timeseries else "n/a"
    lines.append(t("mail.fusszeile.daten", lang, provider=segments[0].provider,
                   modell=model_name))
    # Issue #1492 S2b: Herkunfts-Vertretung in Klartext, aus dem geteilten
    # Modul (R6) statt zweier gespiegelter Kopien hier und in html.py. Liefert
    # 0-2 Zeilen (Gewitter- und/oder Wetterzeile, R1) — der frueher hier
    # gebaute technische Wortlaut "Fallback {metrics}: {model}" verknuepfte
    # beide Angaben ungeprueft und war im Kollisionsfall falsch (R5).
    # Die Segmentauswahl ist GETEILT (`select_fallback_meta`) und durchsucht
    # alle Etappen — `segments[0]` verschwieg eine Vertretung, die erst eine
    # spaetere Etappe betraf.
    lines.extend(build_fallback_lines(select_fallback_meta(segments), lang=lang))
    # Issue #1241/warnmail-Spec AC-5 (Befund 4a): Herkunfts-Fußzeile
    # (SSoT-Helper) -- Zeile 2 zeigt die echte Datenquelle
    # (`segments[0].provider`), nicht mehr den internen Renderer-Pfad.
    lines.append(render_origin_footer_text(build_origin_footer(
        "trip-briefing", "full", source=segments[0].provider, lang=lang,
    )))
    return "\n".join(lines)


# #2799 S7b1b: der Einstieg ``render_plain`` reicht per ``**kwargs`` durch, zeigt
# aber die Parameter des Ziels (ohne ``ampel``) -- Muster ``html.py``.
_ZIEL = inspect.signature(render_plain_mit_ampel)
render_plain.__signature__ = _ZIEL.replace(
    parameters=[p for p in _ZIEL.parameters.values() if p.name != "ampel"])
