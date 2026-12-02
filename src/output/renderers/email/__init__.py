"""Email Channel Renderer (β3, pure render orchestrator).

SPEC: docs/specs/modules/output_channel_renderers.md §A1+§A5+§A6 + 'render_email() Signatur'.

Pure function: identical inputs -> bit-identical (html, plain) outputs.
Domain logic (RiskEngine, compact summary) stays in trip_report.py
adapter; the renderer receives already-derived values via keyword args.
"""
from __future__ import annotations

import inspect
from datetime import datetime
from functools import partial
from typing import TYPE_CHECKING, Callable, Optional
from zoneinfo import ZoneInfo

from app.models import (
    Corridor, ExposedSection, NormalizedTimeseries, SegmentWeatherData,
    UnifiedWeatherDisplayConfig, WeatherChange,
)
from app.profile import ActivityProfile

from i18n import Lang
from output.renderers.day_window import DAY_WINDOW_END_HOUR, DAY_WINDOW_START_HOUR
from output.renderers.email.compact import render_compact, render_compact_mit_ampel
from output.renderers.email.helpers import build_format_modes, build_html_indicator_keys
from output.renderers.email.html import render_html, render_html_mit_ampel
from output.renderers.email.plain import render_plain, render_plain_mit_ampel
from output.tokens.dto import TokenLine

if TYPE_CHECKING:
    from app.models import StabilityResult
    from output.renderers.email.outlook_state_hint import OutlookState
    from services.day_comparison import DayComparison


def render_email(token_line: TokenLine, **kwargs) -> tuple[str, str]:
    """Bisheriger Einstieg: der HTML-Teil loest die Abo-Ampel selbst auf
    (``render_html``). Parameter siehe ``_render_email``."""
    return _render_email(token_line, html_renderer=render_html, **kwargs)


def render_email_mit_ampel(token_line: TokenLine, *, ampel: dict, **kwargs) -> tuple[str, str]:
    """#2799 S7b1a/S7b1b: Einstieg des Trip-Briefings; die (bezugsbereinigte)
    Ampel geht an HTML, Klartext und Kompakt. Parameter siehe ``_render_email``."""
    return _render_email(
        token_line, html_renderer=partial(render_html_mit_ampel, ampel=ampel),
        plain_renderer=partial(render_plain_mit_ampel, ampel=ampel),
        compact_renderer=partial(render_compact_mit_ampel, ampel=ampel), **kwargs)


def _render_email(
    token_line: TokenLine,
    *,
    segments: list[SegmentWeatherData],
    seg_tables: list[list[dict]],
    display_config: UnifiedWeatherDisplayConfig,
    night_rows: Optional[list[dict]] = None,
    night_weather: Optional[NormalizedTimeseries] = None,
    has_gap: bool = False,
    day_window_start_hour: int = DAY_WINDOW_START_HOUR,
    day_window_end_hour: int = DAY_WINDOW_END_HOUR,
    thunder_forecast: Optional[dict] = None,
    multi_day_trend: Optional[list[dict]] = None,
    outlook_state: Optional["OutlookState"] = None,
    outlook_horizon_days: Optional[int] = None,
    # #1720 S1: fertig aufgeloeste Ausblick-Spalten (trip_report.py, aus dem
    # UNGEKOLLABIERTEN dc) -- hier nur durchgereicht. None = Altbestand.
    outlook_metrics: Optional[list[dict]] = None,
    # #3096 (ADR-0121): E-Mail-Zeilen aus ``resolve_channel_lists(...).email``
    # (trip_report.py, UNGEKOLLABIERTER dc) -- bestimmen die Spaltenfolge in
    # HTML und Klartext. None = Rueckfall im Renderer ueber den Resolver.
    email_rows: Optional[tuple] = None,
    changes: Optional[list[WeatherChange]] = None,
    stage_name: Optional[str] = None,
    stage_stats: Optional[dict] = None,
    compact_summary: Optional[str] = None,
    tz: ZoneInfo,
    exposed_sections: Optional[list[ExposedSection]] = None,
    friendly_keys: set[str],
    profile: Optional[ActivityProfile] = None,
    stability_result: Optional["StabilityResult"] = None,
    show_stage_stats: bool = True,
    show_stability: bool = True,
    sent_at: Optional[datetime] = None,
    email_format: str = "full",
    day_comparison: Optional["DayComparison"] = None,
    stage_total: Optional[int] = None,
    trip_url: Optional[str] = None,
    corridors: Optional[list[Corridor]] = None,
    trip_metrics_altbestand: bool = True,
    undelivered: Optional[list] = None,
    starkregen_hint_text: Optional[str] = None,
    lang: Lang = "de",
    # #2799 S7b1a: HTML-Renderer des Einstiegs (mit oder ohne eigene Ampel).
    html_renderer: Callable[..., str],
    # #2799 S7b1b: Klartext-/Kompakt-Renderer des Einstiegs (Default: eigene Ampel).
    plain_renderer: Callable[..., str] = render_plain,
    compact_renderer: Callable[..., str] = render_compact,
    **_ignored,
) -> tuple[str, str]:
    """Returns (html_body, plain_body). Pure function.

    Domain values (compact_summary) are computed by the caller
    (TripReportFormatter adapter, spec §A1+§A5). Renderer-only state from
    the former formatter (tz, friendly_keys, exposed_sections) is passed as
    explicit kwargs (spec §A6).

    Determinism: identical inputs → bit-identical (html, plain) tuple.

    Issue #1425 Schritt 1: ``corridors`` (``trip.corridors``) markiert nur den
    HTML-Teil (Stundentabellen-Zellen); der Klartext-Teil (``email/plain.py``)
    kennt keine Tabellenzellen und bleibt strukturell unberuehrt (s. Spec
    „Was NICHT Teil von Schritt 1 ist"). ``email_format="compact"`` rendert
    ebenfalls keine Stundentabelle -- der fruehe Return oben laesst
    ``corridors`` dort folgenlos.

    Issue #1331/#1334 F002: ``has_gap`` (Ziel-Datenluecke, ermittelt von
    ``notification_service.compute_has_gap()`` aus
    ``day_window.build_day_window_points()``) ist ein expliziter
    Durchreich-Parameter (Default False) — der Caller
    (``TripReportFormatter.format_email``) berechnet ihn einmal und reicht
    ihn hier nur weiter.

    Issue #1394 (T0): ``trip_metrics_altbestand`` (Default True,
    rueckwaertskompatibel) unterscheidet Fall A (Altbestand -- Feld fehlt
    ganz) von Fall B (bewusste Leerauswahl) fuer den Metriken-Ueberblick.
    Der Caller misst es VOR der kanal-bewussten Kollabierung, weil danach
    beide Faelle als ``dc.metrics == []`` ununterscheidbar ankommen.
    """
    # token_line carries trip_name and report_type — read from there with
    # graceful fallback to keep tests calling minimal-TokenLines working.
    trip_name = token_line.trip_name or token_line.stage_name
    report_type = token_line.report_type
    night_rows_list = night_rows if night_rows is not None else []

    # Issue #722: compact format — text-only, no HTML, no hourly tables.
    if email_format == "compact":
        compact_text = compact_renderer(
            segments=segments,
            dc=display_config,
            multi_day_trend=multi_day_trend,
            outlook_metrics=outlook_metrics,
            outlook_state=outlook_state,
            outlook_horizon_days=outlook_horizon_days,
            stability_result=stability_result,
            tz=tz,
            report_type=report_type,
            trip_name=trip_name,
            stage_name=stage_name,
            stage_stats=stage_stats,
            profile=profile,
            night_weather=night_weather,
            has_gap=has_gap,
            day_window_start_hour=day_window_start_hour,
            day_window_end_hour=day_window_end_hour,
            trip_metrics_altbestand=trip_metrics_altbestand,
            undelivered=undelivered,
            lang=lang,
        )
        return "", compact_text

    # Issue #435: pro-Spalte effektiver format_mode (resolves explicit MetricConfig.format_mode
    # else catalog default; mirrors loader._resolve_format_mode semantics).
    format_modes = build_format_modes(display_config)

    # Issue #814: col_keys with HTML-Ampel active (use_friendly_format=True for
    # Ampel-capable metrics). Independent of format_modes (which always yields 'raw').
    indicator_keys = build_html_indicator_keys(display_config)

    html_body = html_renderer(
        segments=segments,
        seg_tables=seg_tables,
        trip_name=trip_name,
        report_type=report_type,
        dc=display_config,
        night_rows=night_rows_list,
        night_weather=night_weather,
        has_gap=has_gap,
        day_window_start_hour=day_window_start_hour,
        day_window_end_hour=day_window_end_hour,
        thunder_forecast=thunder_forecast,
        changes=changes,
        stage_name=stage_name,
        stage_stats=stage_stats,
        multi_day_trend=multi_day_trend,
        outlook_state=outlook_state,
        outlook_horizon_days=outlook_horizon_days,
        outlook_metrics=outlook_metrics,
        email_rows=email_rows,
        compact_summary=compact_summary,
        tz=tz,
        friendly_keys=friendly_keys,
        format_modes=format_modes,
        indicator_keys=indicator_keys,
        profile=profile,
        stability_result=stability_result,
        show_stage_stats=show_stage_stats,
        show_stability=show_stability,
        sent_at=sent_at,
        day_comparison=day_comparison,
        stage_total=stage_total,
        trip_url=trip_url,
        corridors=corridors,
        trip_metrics_altbestand=trip_metrics_altbestand,
        undelivered=undelivered,
        starkregen_hint_text=starkregen_hint_text,
        lang=lang,
    )
    plain_body = plain_renderer(
        segments=segments,
        seg_tables=seg_tables,
        trip_name=trip_name,
        report_type=report_type,
        dc=display_config,
        night_rows=night_rows_list,
        night_weather=night_weather,
        has_gap=has_gap,
        day_window_start_hour=day_window_start_hour,
        day_window_end_hour=day_window_end_hour,
        thunder_forecast=thunder_forecast,
        changes=changes,
        stage_name=stage_name,
        stage_stats=stage_stats,
        multi_day_trend=multi_day_trend,
        outlook_state=outlook_state,
        outlook_horizon_days=outlook_horizon_days,
        outlook_metrics=outlook_metrics,
        email_rows=email_rows,
        compact_summary=compact_summary,
        tz=tz,
        friendly_keys=friendly_keys,
        format_modes=format_modes,
        profile=profile,
        stability_result=stability_result,
        show_stage_stats=show_stage_stats,
        show_stability=show_stability,
        day_comparison=day_comparison,
        trip_metrics_altbestand=trip_metrics_altbestand,
        undelivered=undelivered,
        starkregen_hint_text=starkregen_hint_text,
        lang=lang,
    )
    return html_body, plain_body


# #2799 S7b1a: beide Einstiege reichen per ``**kwargs`` an ``_render_email``
# durch, zeigen aber dessen Parameter (ohne ``html_renderer``; beim Ampel-
# Einstieg plus Pflicht-Schluesselwort ``ampel``) -- eine Quelle, kein Drift;
# Signatur-Pruefungen (#3096 ``email_rows``, #3277) sehen sie weiter.
# #2799 S7b1b: auch ``plain_renderer``/``compact_renderer`` bleiben verborgen.
_RENDERER = {"html_renderer", "plain_renderer", "compact_renderer"}
_ZIEL = inspect.signature(_render_email)
_PARAMS = [p for p in _ZIEL.parameters.values() if p.name not in _RENDERER]
render_email.__signature__ = _ZIEL.replace(parameters=_PARAMS)
render_email_mit_ampel.__signature__ = _ZIEL.replace(parameters=_PARAMS[:-1] + [
    inspect.Parameter("ampel", inspect.Parameter.KEYWORD_ONLY, annotation="dict"),
    _PARAMS[-1]])


__all__ = ["render_email", "render_email_mit_ampel"]
