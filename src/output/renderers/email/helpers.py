"""Email-Renderer Helpers (β3, pure data/format helpers).

SPEC: docs/specs/modules/output_channel_renderers.md §A1+§A5+§A6.

These helpers must NOT import RiskEngine,
_determine_risk, _generate_compact_summary or any other domain function
(spec §A5). They format already-derived values into HTML/Plain fragments.

Implicit caller-state (tz, friendly_keys, exposed_sections) is passed
as explicit keyword args (spec §A6 "Pure Functions").
"""
from __future__ import annotations

import html as _html
import logging
import math
import os as _os
import re
import subprocess as _subprocess
from collections import OrderedDict
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from typing import Optional
from zoneinfo import ZoneInfo

from app.day_window import hour_in_window
from app.metric_catalog import (
    AMPEL_METRIC_IDS, get_col_defs, get_metric, get_metric_by_col_key,
)
from app.models import (
    ForecastDataPoint, NormalizedTimeseries, ThunderLevel,
    UnifiedWeatherDisplayConfig,
)
from utils.geo import degrees_to_compass
from utils.timezone import local_dt, local_fmt, local_hour

from i18n import Lang, fmt_weekday, t
from output.metric_format import THUNDER_LABEL_DE
from output.renderers.day_window import (
    DAY_WINDOW_END_HOUR, DAY_WINDOW_START_HOUR, display_end_time,
)
from output.renderers.email.design_tokens import FONT_DATA

logger = logging.getLogger(__name__)

# ----------------------------------------------------------------------
# Wind-direction helpers
# ----------------------------------------------------------------------

def _effective_format_mode(mc) -> str:
    """Issue #444: thin wrapper — delegates to loader._resolve_format_mode.

    See loader._resolve_format_mode for the authoritative precedence rule
    (explicit format_mode > use_friendly_format=False > catalog default).
    """
    from app.loader import _resolve_format_mode
    return _resolve_format_mode(
        {
            "format_mode": getattr(mc, "format_mode", None),
            "use_friendly_format": getattr(mc, "use_friendly_format", True),
        },
        mc.metric_id,
    )


def should_merge_wind_dir(dc: UnifiedWeatherDisplayConfig) -> bool:
    """True if wind_direction (scale-mode) should merge into wind column.

    Issue #435: trigger switched from `use_friendly_format` bool to
    `format_mode == "scale"` — semantically the same default behaviour for
    pre-#435 data (catalog default is "scale" for wind_direction), but a
    user with explicit `format_mode="raw"` now sees the wind-direction as a
    separate degree column instead of a compass-merged cell.
    """
    wind_enabled = False
    wdir_enabled_scale = False
    for mc in dc.metrics:
        if mc.metric_id == "wind" and mc.enabled:
            wind_enabled = True
        if (mc.metric_id == "wind_direction"
                and mc.enabled
                and _effective_format_mode(mc) == "scale"):
            wdir_enabled_scale = True
    return wind_enabled and wdir_enabled_scale


# ----------------------------------------------------------------------
# Row extraction (per-segment hourly + per-night-block aggregation)
# ----------------------------------------------------------------------

# Issue #1484/#1660 Scheibe A: Groessen ohne Stundenspalten-Semantik — die
# Nachtfenster-Skalare erscheinen als SMS-Token bzw. Abend-Untergrenze, nie
# als Spalte. EINE Quelle fuer alle Trip-Zeilen-Bauer (Pendant der
# Compare-Seite: compare_hourly_metric_ids.HOURLY_EXCLUDED_METRIC_IDS).
# Issue #1728 Scheibe 1: die vier Tagesrichtungen sind ebenfalls reine
# Sichtbarkeits-Gates ohne eigenen Stundenwert -- ohne diese Ausnahme
# entstuende eine Spalte, die mit der Elterngroesse kollidiert.
NO_HOURLY_COLUMN_METRIC_IDS: frozenset[str] = frozenset({
    "temperature_night", "wind_chill_night",
    "temperature_day_low", "temperature_day_high",
    "wind_chill_day_low", "wind_chill_day_high",
})


def dp_to_row(dp: ForecastDataPoint, dc: UnifiedWeatherDisplayConfig,
              *, tz: ZoneInfo) -> dict:
    """Convert a single ForecastDataPoint → row dict via MetricCatalog."""
    row: dict = {"time": f"{local_hour(dp.ts, tz):02d}"}
    merge_wind_dir = should_merge_wind_dir(dc)
    for mc in dc.metrics:
        if not mc.enabled:
            continue
        if mc.metric_id == "wind_direction" and merge_wind_dir:
            continue
        try:
            metric_def = get_metric(mc.metric_id)
        except KeyError:
            continue
        # Issue #710/#715 PO-Regel: nicht-wählbare Metriken (selectable=False,
        # z.B. confidence) werden beim Rendering still ignoriert — auch bei
        # Bestands-display_config mit enabled=True (AC-4).
        if not metric_def.selectable:
            continue
        if mc.metric_id in NO_HOURLY_COLUMN_METRIC_IDS:
            continue
        row[metric_def.col_key] = getattr(dp, metric_def.dp_field, None)
    if merge_wind_dir and "wind" in row:
        row["_wind_dir_deg"] = getattr(dp, "wind_direction_deg", None)
    row["_is_day"] = getattr(dp, "is_day", None)
    row["_dni_wm2"] = getattr(dp, "dni_wm2", None)
    # Issue #347: precompute sunny hours (h) via the single source of truth.
    from services.weather_metrics import WeatherMetricsService
    row["_sunny_hours"] = WeatherMetricsService.calculate_sunny_hours([dp])
    row["_wmo_code"] = getattr(dp, "wmo_code", None)
    # Issue #1475 Nachbesserung (Punkt 2a): Seitenkanal fuer das Hagel-
    # Kennzeichen der Stunde — die Gewitter-Spalte zeigt daraus den zweiten
    # Ring (Ampel-Kreis) bzw. den Text-Zusatz (Roh-/Text-Modus).
    row["_hail_flag"] = getattr(dp, "hail_flag", None)
    return row


def extract_hourly_rows(seg_data, dc: UnifiedWeatherDisplayConfig,
                        *, tz: ZoneInfo) -> list[dict]:
    """Extract hourly rows within segment time window."""
    if seg_data.has_error or seg_data.timeseries is None:
        return []
    start_h = seg_data.segment.start_time.hour
    # Issue #1599: Anzeige-Ende statt Alarm-Obergrenze (Ziel-Segment).
    end_h = display_end_time(seg_data.segment).hour
    rows = []
    for dp in seg_data.timeseries.data:
        h = dp.ts.hour
        # Bug #399: Mitternachts-Übergang (start_h > end_h, z. B. 23…01).
        include = (start_h <= h <= end_h) if start_h <= end_h else (h >= start_h or h <= end_h)
        if include:
            rows.append(dp_to_row(dp, dc, tz=tz))
    return rows


def aggregate_night_block(dps: list[ForecastDataPoint],
                          dc: UnifiedWeatherDisplayConfig,
                          interval: int, *, tz: ZoneInfo) -> dict:
    """Aggregate a single 2h night block into one row."""
    h = local_hour(dps[0].ts, tz)
    block_hour = h - (h % interval)
    row: dict = {"time": f"{block_hour:02d}"}
    merge_wind_dir = should_merge_wind_dir(dc)

    for mc in dc.metrics:
        if not mc.enabled:
            continue
        if mc.metric_id == "wind_direction" and merge_wind_dir:
            continue
        try:
            metric_def = get_metric(mc.metric_id)
        except KeyError:
            continue
        # Issue #710/#715 PO-Regel: nicht-wählbare Metriken (selectable=False)
        # werden beim Rendering still ignoriert (AC-4).
        if not metric_def.selectable:
            continue
        if mc.metric_id in NO_HOURLY_COLUMN_METRIC_IDS:
            continue
        values = [
            v for dp in dps
            if (v := getattr(dp, metric_def.dp_field, None)) is not None
        ]
        if not values:
            row[metric_def.col_key] = None
            continue
        if metric_def.dp_field == "thunder_level":
            # Issue #1214 Scheibe 6: kanonische Ordnungsquelle statt lokalem Dict.
            from output.metric_format import max_thunder
            row[metric_def.col_key] = max_thunder(values)
            continue
        if metric_def.dp_field == "precip_type":
            row[metric_def.col_key] = values[-1]
            continue
        agg = metric_def.default_aggregations[0]
        if len(metric_def.default_aggregations) > 1 and "min" in metric_def.default_aggregations:
            agg = "min"
        if agg == "min":
            row[metric_def.col_key] = min(values)
        elif agg == "max":
            row[metric_def.col_key] = max(values)
        elif agg == "sum":
            row[metric_def.col_key] = sum(values)
        elif agg == "avg":
            row[metric_def.col_key] = sum(values) / len(values)
        else:
            row[metric_def.col_key] = values[0]

    if merge_wind_dir and "wind" in row:
        dirs = [dp.wind_direction_deg for dp in dps if dp.wind_direction_deg is not None]
        if dirs:
            sin_sum = sum(math.sin(math.radians(d)) for d in dirs)
            cos_sum = sum(math.cos(math.radians(d)) for d in dirs)
            avg_deg = round(math.degrees(math.atan2(sin_sum / len(dirs), cos_sum / len(dirs))) % 360)
            row["_wind_dir_deg"] = avg_deg
        else:
            row["_wind_dir_deg"] = None

    row["_is_day"] = dps[-1].is_day if hasattr(dps[-1], 'is_day') else None
    dni_vals = [dp.dni_wm2 for dp in dps if getattr(dp, 'dni_wm2', None) is not None]
    row["_dni_wm2"] = sum(dni_vals) / len(dni_vals) if dni_vals else None
    # Issue #347: precompute sunny hours (h) for this block — sum of per-hour
    # fractions via the single source of truth, NOT the fraction of an avg.
    from services.weather_metrics import WeatherMetricsService
    row["_sunny_hours"] = WeatherMetricsService.calculate_sunny_hours(dps)
    from services.weather_metrics import _WMO_SEVERITY
    wmo_vals = [dp.wmo_code for dp in dps if getattr(dp, 'wmo_code', None) is not None]
    row["_wmo_code"] = max(wmo_vals, key=lambda c: _WMO_SEVERITY.get(c, 0)) if wmo_vals else None
    # Issue #1475 Nachbesserung (Punkt 2a): Hagel-Kennzeichen des Blocks ueber
    # dieselbe geteilte Aggregation wie ueberall sonst (ja > unbekannt > nein).
    from output.metric_format import hail_priority
    row["_hail_flag"] = hail_priority(getattr(dp, "hail_flag", None) for dp in dps)

    return row


# Bug #399 / Spec FIX 4: extract_night_rows() entfernt — toter Code ohne
# Aufrufer (lebender Pfad: TripReportFormatter._extract_night_rows). Die
# Block-Aggregation aggregate_night_block() bleibt (wird genutzt).


# ----------------------------------------------------------------------
# Column descriptions / units legend
# ----------------------------------------------------------------------

# Sentinel: erlaubt der polymorphen visible_cols(), zwischen "kein horizon
# kwarg uebergeben" (alter Tabellen-Rows-Pfad) und "horizon=None" (neuer
# DisplayMetric-Pfad ohne Filter, Issue #342 Tag 4+) zu unterscheiden.
_HORIZON_UNSET = object()


def visible_cols(rows_or_metrics: list[dict], horizon=_HORIZON_UNSET):
    """Polymorphe Funktion mit zwei Aufruf-Formen.

    Alter Pfad (Renderer-Tabellen-Rows):
        visible_cols(rows: list[dict]) -> list[tuple[str, str]]
        rows = [{"time": "08", "wind": 12, "temp": 14}, ...]
        Liefert (col_key, label)-Paare entsprechend MetricCatalog.

    Neuer Pfad (Issue #342, DisplayMetric-Configs mit Horizon-Filter):
        visible_cols(dc_metrics: list[dict], horizon: str | None) -> list[str]
        dc_metrics = [{"metric_id":"wind", "enabled":True, "horizons":{...}}]
        horizon in {"today","tomorrow","day_after"} -> nur metric_ids mit
        horizons[horizon]==True (Default True wenn Feld fehlt).
        horizon=None -> kein Horizont-Filter (Tag 4+).
    """
    # Neuer Pfad erkennt sich daran, dass das horizon-Keyword explizit
    # uebergeben wurde (auch bei horizon=None).
    if horizon is not _HORIZON_UNSET:
        from app.metric_catalog import _METRICS_BY_ID
        out: list[str] = []
        for m in rows_or_metrics:
            if not m.get("enabled", True):
                continue
            if horizon is not None:
                horizons = m.get(
                    "horizons",
                    {"today": True, "tomorrow": True, "day_after": True},
                )
                if not horizons.get(horizon, True):
                    continue
            mid = m.get("metric_id")
            if mid:
                # Issue #710/#715 PO-Regel: nicht-wählbare Metriken (selectable=False)
                # werden auch im neuen Pfad still ignoriert (AC-4).
                mdef = _METRICS_BY_ID.get(mid)
                if mdef is not None and not mdef.selectable:
                    continue
                if mid in NO_HOURLY_COLUMN_METRIC_IDS:
                    continue
                out.append(mid)
        return out

    # Alter Pfad: Tabellen-Rows -> (key, label) tuples.
    if not rows_or_metrics:
        return []
    keys = set(rows_or_metrics[0].keys()) - {"time"}
    return [(k, label) for k, label, _ in get_col_defs() if k in keys]


def email_col_order(rows) -> list[str]:
    """Adapter Resolver -> Spaltenreihenfolge der Trip-Mail (Issue #3096,
    ADR-0121 Nr. 8), geteilt von HTML und Klartext (Fix #1575 Scheibe 2).

    ``rows``: E-Mail-Zeilen aus ``resolve_channel_lists(dc, "trip", rt).email``.
    ``metric_id`` -> ``col_key``, Folge erhalten; nur ``enabled`` und
    ``selectable`` Metriken zaehlen (der Resolver kennt ``selectable`` nicht),
    unbekannte Kennungen werden uebersprungen."""
    order: list[str] = []
    for row in rows or ():
        if not row.enabled:
            continue
        try:
            mdef = get_metric(row.metric_id)
        except KeyError:
            continue
        if mdef.selectable:
            order.append(mdef.col_key)
    return order


def trip_email_col_order(dc: UnifiedWeatherDisplayConfig, report_type: str, email_rows=None) -> list[str]:
    """Spaltenfolge fuer ``render_html``/``render_plain``: aus den
    durchgereichten ``email_rows``; nur ohne Parameter (direkte Aufrufe)
    einziger Rueckfall ``resolve_channel_lists(dc, "trip", report_type).email``."""
    if email_rows is None:
        from services.channel_list_resolver import resolve_channel_lists

        email_rows = resolve_channel_lists(dc, "trip", report_type).email
    return email_col_order(email_rows)


def derive_horizon(report_date: date, etappe_date: date) -> str | None:
    """Issue #342 §5: Etappen-Startdatum -> Horizont-Schluessel.

    Liefert 'today'/'tomorrow'/'day_after' fuer Delta 0/1/2 Tage relativ
    zum Report-Datum. Etappen ab Tag 4 (Delta >= 3) liegen ausserhalb der
    drei Horizonte und werden mit None markiert; der Renderer interpretiert
    das als "kein Filter" (alle aktivierten Metriken sichtbar).
    """
    delta = (etappe_date - report_date).days
    # Vergangene Etappen (delta < 0) ignorieren den Horizont-Filter —
    # sie sind bereits abgelaufen und haben keinen relevanten Horizont.
    if delta < 0:
        return None
    if delta == 0:
        return "today"
    if delta == 1:
        return "tomorrow"
    if delta == 2:
        return "day_after"
    return None


def build_confidence_hint(
    segments: list,
    *,
    now: datetime,
    tz: ZoneInfo,
    lang: Lang = "de",
) -> Optional[str]:
    """Issue #121 / Bug #423: Plain-text hint for low-confidence days.

    Scans every hourly ForecastDataPoint in T+0..72h (relative to `now`).
    If any data point has ``confidence_pct < 60``, returns a German hint of
    the form 'Ab {Wochentag} ist die Vorhersage weniger verlässlich.'
    Otherwise returns ``None`` (no visual noise on confident forecasts).
    """
    cutoff = now + timedelta(hours=72)
    # day_date -> min_conf_pct
    uncertain: dict = {}
    for seg in segments:
        ts = getattr(seg, "timeseries", None)
        if ts is None:
            continue
        for dp in ts.data:
            if dp.confidence_pct is None:
                continue
            # Issue #1402: local_dt() geht ueber den EINEN zentralen
            # Naiv-Guard (utils.timezone._as_utc) statt einer eigenen
            # Inline-Kopie der naiv=UTC-Deutung.
            dp_ts = local_dt(dp.ts, tz)
            if dp_ts > cutoff:
                continue
            if dp.confidence_pct >= 60:
                continue
            day = dp_ts.date()
            cur = uncertain.get(day)
            if cur is None:
                uncertain[day] = dp.confidence_pct
            else:
                uncertain[day] = min(cur, dp.confidence_pct)
    if not uncertain:
        return None
    first_day = min(uncertain.keys())
    weekday = fmt_weekday(first_day, lang, kurz=False)
    return t("mail.hinweis.verlaesslichkeit", lang, wochentag=weekday)


def format_units_legend(label_units: list[tuple[str, str]], *, lang: Lang = "de") -> str:
    """Gemeinsamer Legenden-Formatierer (#1237): gruppiert (Spalten-Label,
    Einheit)-Paare zu 'Einheiten: Temp, Feels °C · Wind, Gust km/h'. Einzige
    Quelle fuer die Legenden-Zeile — Trip-Briefing (`build_units_legend`) UND
    Ortsvergleichs-Stundentabelle (`compare_html._render_units_legend`) rufen
    sie auf, damit beide Legenden nicht auseinanderlaufen."""
    groups: OrderedDict[str, list[str]] = OrderedDict()
    for label, unit in label_units:
        if not unit:
            continue
        groups.setdefault(unit, []).append(label)
    if not groups:
        return ""
    parts = [f"{', '.join(labels)} {unit}" for unit, labels in groups.items()]
    return t("mail.legende.einheiten", lang, liste=" · ".join(parts))


def format_column_legend(label_pairs: list[tuple[str, str]], *, lang: Lang = "de") -> str:
    """Gemeinsamer Formatierer der Spalten-Legende (#1472, ADR-0042-Bedingung):
    'Spalten: Thdr = Gewitter · Visib = Sichtweite'.

    Analog `format_units_legend` die EINZIGE Formatierstelle -- Trip-Briefing
    (`build_column_legend`) UND Ortsvergleich (`compare_html._column_legend_text`)
    rufen sie auf, damit die vier Ausgaben nicht auseinanderlaufen.

    `label_pairs` sind (Kuerzel, ausgeschriebener Name)-Paare in
    Sichtbarkeits-Reihenfolge; das Kuerzel ist der TATSAECHLICH gerenderte
    Spaltenkopf (AC-8), nicht die Registerform. Paare, deren beide Seiten
    identisch sind (Vergleich ohne Gross-/Kleinschreibung, z.B. 'Wind'/'Wind'),
    entfallen -- sie erklaeren nichts. Bleibt nichts uebrig, ist der Rueckgabe-
    wert leer und der Aufrufer rendert keine Zeile."""
    parts: list[str] = []
    gesehen: set[str] = set()
    for short, long in label_pairs:
        kurz = (short or "").strip()
        voll = (long or "").strip()
        if not kurz or not voll:
            continue
        if kurz.lower() == voll.lower():
            continue
        if kurz in gesehen:
            continue
        gesehen.add(kurz)
        parts.append(f"{kurz} = {voll}")
    if not parts:
        return ""
    return t("mail.legende.spalten", lang, liste=" · ".join(parts))


# ----------------------------------------------------------------------
# Issue #1241: Herkunfts-Footer — EIN geteilter Baustein für alle Mail-Renderer
# ----------------------------------------------------------------------

@dataclass(frozen=True)
class OriginFooter:
    """Zweizeilige Herkunfts-Fußzeile (#1241, Zeile 2 seit warnmail-Spec
    AC-5/Befund 4a, ADR-0034 -- löst #1241 ab).

    line1 = Mail-Art in Klartext (ggf. mit Kontext-Prefix).
    line2 = die tatsächliche Datenquelle (Wetter-Provider bzw. amtliche
    Quelle(n)), NIE der interne Renderer-Pfad oder ein Commit-Hash.
    """
    line1: str
    line2: str


def _deployed_commit() -> str:
    """Kurzer Git-Commit-Hash des Laufzeit-Checkouts (#1241).

    Respektiert das aktuelle Arbeitsverzeichnis (`os.getcwd()`). Ohne `.git`
    oder bei Git-Fehler → Fallback ``"unknown"`` (keine Exception)."""
    try:
        out = _subprocess.run(
            ["git", "rev-parse", "--short", "HEAD"],
            cwd=_os.getcwd(), capture_output=True, text=True, timeout=1,
        )
        commit = out.stdout.strip()
        if out.returncode == 0 and commit:
            return commit
    except Exception:
        pass
    return "unknown"


# Modulweit gecacht: EIN Subprozess beim Import, danach reiner Attribut-Zugriff
# (kein git-Aufruf pro Mail). Golden-Email-Tests monkeypatchen diese Konstante
# auf einen festen Platzhalter, damit die Fixtures nicht bei jedem Commit brechen.
_DEPLOYED_COMMIT = _deployed_commit()


# (mail_type, mail_format) -> Klartext-Label (Zeile 1). official-alert nutzt
# zusätzlich context_label (s. build_origin_footer). Werte konsistent zu den
# X-GZ-Mail-Type-Headern der Caller (notification_service u.a.).
# Issue #2664: Werte sind Katalogschluessel (``mail.herkunft.*``), der Text
# entsteht erst in ``build_origin_footer`` in der Sprache des Aufrufers.
_MAIL_TYPE_LABELS: dict[tuple[str, "str | None"], str] = {
    ("trip-briefing", "full"): "mail.herkunft.trip_voll",
    ("trip-briefing", "compact"): "mail.herkunft.trip_kompakt",
    ("compare", None): "mail.herkunft.vergleich",
    ("compare", "compact"): "mail.herkunft.vergleich_kompakt",  # Issue #3059
    ("official-alert", None): "mail.herkunft.amtliche_warnung",
    ("radar-alert", None): "mail.herkunft.radar_alarm",
    ("deviation-alert", None): "mail.herkunft.abweichungs_alarm",
}


def build_origin_footer(
    mail_type: str,
    mail_format: "str | None" = None,
    *,
    source: str,
    context_label: "str | None" = None,
    lang: Lang = "de",
) -> OriginFooter:
    """Baut die zweizeilige Herkunfts-Fußzeile (#1241 SSoT, Zeile-2-Inhalt
    seit warnmail-Spec AC-5/Befund 4a, ADR-0034 geändert).

    Zeile 1: Mail-Art in Klartext (aus `_MAIL_TYPE_LABELS`); für
    ``mail_type="official-alert"`` wird `context_label` (Trip-Name bzw.
    „Ortsvergleich") als Prefix vorangestellt: „{context_label} · Amtliche
    Warnung". Zeile 2: die tatsächliche Datenquelle (`source`, vom Aufrufer
    bestimmt -- Wetter-Provider, amtliche Quelle(n) oder fester Fallback
    „Open-Meteo" nach ADR-0029), NIE mehr Renderer-Pfad + Commit-Hash.
    """
    key = _MAIL_TYPE_LABELS.get((mail_type, mail_format))
    if key is None:
        key = _MAIL_TYPE_LABELS.get((mail_type, None))
    label = t(key, lang) if key else mail_type
    if mail_type == "official-alert" and context_label:
        label = f"{context_label} · {label}"
    # Adversary F001 (warnmail, AC-5): `source` kann im Fehlerfall legitim der
    # Platzhalter-String "unknown" sein (segments[0].provider, WEATHER-04 in
    # trip_report_scheduler.py) -- Zeile 2 zeigt dann faelschlich "unknown"
    # statt einer Quellenangabe. Zentraler Fallback auf "Open-Meteo" (ADR-0029,
    # bereits der feste Fallback fuer den Ortsvergleich ohne Provider-Info)
    # bei leerem oder "unknown"-Source; andere Aufrufer (radar OnsetEvent.
    # source_label, official-alert source_label, deviation-Fallback) liefern
    # stets echte Labels und sind hiervon nie betroffen.
    if not source or source == "unknown":
        source = "Open-Meteo"
    return OriginFooter(line1=label, line2=source)


def render_origin_footer_html(footer: OriginFooter) -> str:
    """Dezente HTML-Herkunftszeile (Design-Tokens), zwei Zeilen."""
    return (
        f'<div style="font-family:{FONT_DATA};font-size:10px;color:#9a978d;'
        f'padding:10px 24px 14px;line-height:1.5;">'
        f'<div>{_html.escape(footer.line1)}</div>'
        f'<div style="color:#b5b1a6;">{_html.escape(footer.line2)}</div>'
        f'</div>'
    )


def render_origin_footer_text(footer: OriginFooter) -> str:
    """Plain/Compact-Herkunftszeile: ' · '-Join beider Zeilen (im Compact-Pfad
    faltet der bestehende `_ascii()`-Übersetzer '·' → '-')."""
    return f"{footer.line1} · {footer.line2}"


def build_units_legend(rows: list[dict], *, lang: Lang = "de") -> str:
    """Grouped units legend: 'Temp, Feels °C · Wind, Gust km/h'."""
    pairs: list[tuple[str, str]] = []
    for col_key, col_label in visible_cols(rows):
        try:
            m = get_metric_by_col_key(col_key)
        except KeyError:
            continue
        pairs.append((col_label, m.display_unit if m.display_unit else m.unit))
    return format_units_legend(pairs, lang=lang)


# #2136/ADR-0068 (AC-5): Pfad 1 des 3-Tages-Ausblicks (keine Auswahl) zeigt
# fest diese sechs Groessen (plus "Tag", kein Katalogfeld) -- dieselbe Menge,
# die outlook.py als thead (siebenspaltig, Temperatur mit Tief/Hoch-Suffix)
# UND als Klartext-Praefixe (vierspaltig, ohne Regenwahrscheinlichkeit/Böen)
# rendert. 🔴 Diese Liste ist NICHT die einzige -- outlook.py fuehrt die
# Kennungen fuer die konkrete Kopf-/Praefix-Reihenfolge (inkl. der
# Min/Max-Aufspaltung bei Temperatur) noch einmal separat; eine kuenftige
# Vereinheitlichung koennte hier eine ((metric_id, aggregation), ...)-Tupelliste
# fuehren, aus der outlook.py UND diese Legende ableiten, statt drei
# unabhaengige Kennungslisten zu pflegen.
OUTLOOK_FIXED_METRIC_IDS = (
    "temperature", "precipitation", "rain_probability", "wind", "gust", "thunder",
)


def outlook_legend_pairs(
    outlook_metrics: Optional[list], *, lang: Lang = "de",
) -> list[tuple[str, str]]:
    """(Kuerzel, Langname)-Paare der im 3-Tages-Ausblick TATSAECHLICH
    sichtbaren Spalten (#2136/ADR-0068, AC-5) -- Pfad 1 (``outlook_metrics is
    None``, feste sechs Groessen) oder Pfad 2 (``outlook_columns()``),
    dieselbe Quelle, die auch die Ausblick-Kopfzeile speist. Geteilt zwischen
    Trip (`build_column_legend`) und Ortsvergleich
    (`compare_html._column_legend_text`) -- keine zweite Ableitung."""
    if outlook_metrics is None:
        metric_ids = list(OUTLOOK_FIXED_METRIC_IDS)
    else:
        from output.renderers.compare_outlook_metric_ids import outlook_columns

        metric_ids = [c.get("metric_id") for c in outlook_columns(outlook_metrics)
                      if c.get("metric_id")]
    pairs: list[tuple[str, str]] = []
    dropped: list[str] = []
    for metric_id in metric_ids:
        try:
            m = get_metric(metric_id)
        except KeyError:
            dropped.append(metric_id)
            continue
        pairs.append((m.col_label, m.label(lang)))
    if dropped:
        # #2136: Verwerfung protokolliert statt stumm (Referenzmuster der
        # Compare-Aufloeser, vgl. compare_outlook_metric_ids.outlook_columns).
        logger.warning(
            "outlook_legend_pairs: %s ohne Katalog-Entsprechung — Legenden-"
            "Eintrag entfaellt (#2136)", dropped,
        )
    return pairs


def build_column_legend(
    rows: list[dict], outlook_metrics: Optional[list] = None, *,
    outlook_active: bool = False, lang: Lang = "de",
) -> str:
    """Trip-Weg zur Spalten-Legende (#1472): 'Spalten: Feels = Gefuehlte
    Temperatur · Dew = Taupunkt'.

    Kuerzel ist das `label` aus `visible_cols(rows)` -- also GENAU der
    gerenderte Spaltenkopf der Stundentabelle (AC-8), nicht eine zweite
    Ableitung aus dem Register. Der ausgeschriebene Name kommt aus derselben
    `MetricDefinition` (`label_de`) wie ueberall sonst; es entsteht keine
    zweite Namensquelle.

    KEIN `try/except KeyError` um den Register-Zugriff (Issue #1405,
    `test_resolution_loss_guard`): `visible_cols()` zieht seine `col_key`s aus
    `get_col_defs()`, das aus `_METRICS` gebaut wird -- derselben Liste, aus
    der auch `_METRICS_BY_COL_KEY` entsteht. Ein Fehltreffer ist damit
    unmoeglich; ein stiller `continue` wuerde nur einen unerreichbaren Zweig
    vortaeuschen und eine Spalte im Fehlerfall wortlos verschlucken. Der
    Zwilling `build_units_legend()` (daruber) traegt die alte Form noch als
    Altlast in `KNOWN_VIOLATIONS`.

    ``outlook_active``/``outlook_metrics`` (#2136/ADR-0068, AC-5): ist der
    3-Tages-Ausblick DERSELBEN Mail sichtbar, werden seine Spaltenkoepfe
    zusaetzlich aufgeloest -- `format_column_legend()` dedupliziert bereits
    gleichlautende Kuerzel, ein Ueberschneiden mit der Stundentabelle ist
    also unschaedlich. `outlook_active=False` (Default) laesst bestehende
    Aufrufer unveraendert."""
    pairs: list[tuple[str, str]] = []
    for col_key, col_label in visible_cols(rows):
        pairs.append((col_label, get_metric_by_col_key(col_key).label(lang)))
    if outlook_active:
        pairs.extend(outlook_legend_pairs(outlook_metrics, lang=lang))
    return format_column_legend(pairs, lang=lang)


# Issue #759/#1222/#1475/#1801: Ampelpunkt-Markup und Palette -- seit #3260
# (ADR-0127 Nr. 2) im Verarbeitungsmodul; hier nur Re-Export fuer die
# bestehenden Importe (``from ...helpers import _AMPEL_DOT_COLORS``).
from output.metric_format import (  # noqa: E402,F401  (Re-Export)
    _AMPEL_DOT_COLORS, _HAIL_RING_COLOR, _ampel_dot_css,
)


def ampel_dot(value, thresholds: dict) -> str:
    """Return 4-level traffic-light CSS-dot (HTML span) for a metric value.

    Issue #759: SSoT fuer die Ampel-Logik (wind/gust/precip/pop).
    Issue #888: teilt die Level-Ermittlung mit ampel_level (dieselbe Quelle
    faerbt Dot UND Zell-Toenung — kein Widerspruch mehr moeglich).
    Issue #1222: liefert einen gestylten CSS-Dot statt Kreis-Emoji.

    Args:
        value:      Numeric value or None.
        thresholds: Dict with keys 'yellow', 'orange', 'red' (floats).

    Returns:
        '–' for None; otherwise a CSS-Dot `<span>` (border-radius:50%) based
        on thresholds.
    """
    # Lokaler Import vermeidet einen Zirkelbezug: metric_format importiert
    # (ueber design_tokens) das renderers-Paket, das wiederum helpers laedt.
    from output.metric_format import severity_from_thresholds
    level = severity_from_thresholds(thresholds, value)
    if level is None:
        return "–"
    return _ampel_dot_css(level)


def _ampel_dot_severity(metric_id: str, value, *, ampel: dict) -> str:
    """Issue #1214 Scheibe 3: Ampel-CSS-Dot mit ``severity_for`` als Levelquelle.

    Ersetzt in ``fmt_val`` fuer die 5 Ampel-Metriken (wind/gust/precip/pop/cape)
    den bisherigen ``ampel_dot(val, thresholds)``-Aufruf. Das CSS-Dot-Markup
    (``_ampel_dot_css``) bleibt lokal und unveraendert; nur die Level-BERECHNUNG
    kommt jetzt aus dem konsolidierten ``severity_for`` (identisches Vokabular
    green/yellow/orange/red aus derselben Katalog-Schwellen-Quelle).

    Defensiv: liefert ``severity_for`` ``None`` (kein Wert oder keine Standard-
    Schwellen), wird ``"–"`` zurueckgegeben — analog ``ampel_dot`` (kein Crash).
    """
    # Lokaler Import vermeidet einen Zirkelbezug: metric_format importiert
    # (ueber design_tokens) das renderers-Paket, das wiederum helpers laedt.
    from output.metric_format import severity_for
    level = severity_for(metric_id, value, ampel=ampel)
    if level is None:
        return "–"
    return _ampel_dot_css(level)


def ampel_level(metric_id: str, value, *, ampel: dict) -> "Optional[str]":
    """Issue #888: Ampel-Band-Level ('green'|'yellow'|'orange'|'red') fuer eine
    Metrik, aus derselben Schwellenquelle wie der Ampel-Punkt.

    Issue #2792 S1c-1: die Schwellen kommen aus dem durchgereichten Ampel-
    Objekt (``resolve_ampel``). Returns None wenn die Metrik keine Ampel hat
    oder value None ist.
    """
    # Lokaler Import vermeidet einen Zirkelbezug: metric_format importiert
    # (ueber design_tokens) das renderers-Paket, das wiederum helpers laedt.
    from output.metric_format import severity_for
    return severity_for(metric_id, value, ampel=ampel)


_STUFEN_FOLGE = ("green", "yellow", "orange", "red")


def mit_windrichtung(stufe: "Optional[str]", row: "dict | None", *, ampel: dict) -> "Optional[str]":
    """Issue #3228: hoehere der beiden Stufen (``stufe`` und Windrichtungs-Ampel
    aus ``row["_wind_unerwuenscht_kmh"]``), nicht addiert. Ohne Seitenkanal
    bleibt ``stufe`` unveraendert."""
    if not row or "_wind_unerwuenscht_kmh" not in row:
        return stufe
    from output.metric_format import severity_for
    richtung = severity_for("wind_direction", row["_wind_unerwuenscht_kmh"], ampel=ampel)
    return max((s for s in (stufe, richtung) if s is not None),
               key=_STUFEN_FOLGE.index, default=None)


# Mapping: fmt_val col_key → metric catalog id fuer Ampel-Lookup
_AMPEL_KEY_TO_METRIC_ID = {
    "wind": "wind",
    "gust": "gust",
    "precip": "precipitation",
    "pop": "rain_probability",
}


# ----------------------------------------------------------------------
# Cell value formatting
# ----------------------------------------------------------------------

def fmt_val(key: str, val, *, friendly_keys: set[str] | None = None,
            html: bool = False, row: dict | None = None,
            format_modes: dict[str, str] | None = None,
            indicator_keys: set[str] | None = None, lang: Lang = "de",
            ampel: dict, html_art: str = "html") -> str:
    """Format single cell value. Respects per-metric format_mode toggle.

    ``html_art`` (#3515): Katalog-Ausgabeart der HTML-Zelle
    (``metric_catalog.form``); Briefing = ``html``, die Alarm-Mail uebergibt
    ``alarm_html``.

    ``ampel`` (Issue #2792 S1c-1): aufgeloestes Ampel-Objekt fuer den
    HTML-Ampel-Punkt; Pflicht ohne Default.

    Issue #435: when `format_modes` is provided, the per-column mode wins
    over the `friendly_keys` set. The two parameters coexist for backward
    compatibility.

    Issue #814: `indicator_keys` (col_keys where use_friendly_format=True for
    Ampel-capable metrics) determines HTML-Ampel independently of format_modes.
    When provided, HTML-Ampel fires iff key in indicator_keys (for wind/gust/
    precip/pop/cape). Roh-Modus gets bare number, no highlight spans.
    """
    if val is None:
        return "–"

    # Issue #1214 Scheibe 3/6: konsolidierte Zahlen-/Wolken-Formatierung.
    # Lokaler Import vermeidet den Zirkelbezug metric_format -> renderers -> helpers.
    from output.metric_format import cloud_emoji, format_value

    # Resolve effective mode per column (Issue #435).
    if format_modes is not None:
        mode = format_modes.get(key, "raw")
    else:
        mode = None
    # Legacy fallback when no per-column modes are supplied.
    if friendly_keys is None:
        friendly_keys = set()
    use_friendly = (mode is not None and mode != "raw") or (mode is None and key in friendly_keys)

    # Issue #814: indicator_keys determines Ampel for wind/gust/precip/pop/cape.
    # Legacy path (indicator_keys is None): Ampel only when html=True AND mode != "raw"
    #   (preserves #810 contract: explicit format_modes={"wind":"raw"} → Zahl, not Ampel).
    # New path (indicator_keys set): Ampel only when key in indicator_keys.
    # Fail-closed: no indicator_keys and raw mode → no Ampel.
    _use_ampel = (
        (indicator_keys is None and html and mode != "raw")
        or (indicator_keys is not None and key in indicator_keys)
    )

    if key == "precip_type":
        # Issue #3139: Wort statt Programmname (``PrecipType.RAIN``), in jedem
        # Modus und ohne Ampel; eine Wortquelle mit dem Orts-Vergleich.
        from output.metric_format import precip_type_label
        return precip_type_label(val, lang=lang)

    if key == "thunder":
        # Issue #1491: Gewitter ist eine reguläre Ampel-Spalte wie Wind/Böen/
        # Regen/Regenwahrscheinlichkeit/CAPE. Die Form (Ampelpunkt oder Wort)
        # kommt allein aus dem Metrik-Katalog (ADR-0127, #3515): in der
        # HTML-Mail Ampelpunkt in Roh UND Einfach, in jedem Text das Wort aus
        # THUNDER_LABEL_DE (kein Blitzsymbol, kein 'mögl.', #1419). Der Kreis
        # kommt aus derselben Quelle (thunder_ampel_band) wie die Zell-Toenung
        # in html.py (#888). Issue #1475: das Hagel-Kennzeichen der Stunde
        # (row["_hail_flag"]) erscheint als Doppelring am Punkt, als
        # Textzusatz beim Wort. Die Gewitterstufe selbst bleibt davon
        # UNBERUEHRT (Spec AC-10).
        from app.metric_catalog import form as katalog_form
        from app.thunder_scale import thunder_label
        from output.metric_format import format_hail_note
        hail = (row.get("_hail_flag") is True) if row else False
        # Einfach heisst bei Gewitter im Altbestand ``symbol`` -- jeder Modus
        # ausser Roh ist Einfach (wie bisher ``mode == "raw"``).
        fmt = "raw" if mode == "raw" else "simplified"
        if katalog_form(key, "email", html_art if html else "text", fmt) != "ampelpunkt":
            from output.metric_format import thunder_signal_label
            label = thunder_label(val, lang=lang)
            teile = [label]
            signals = row.get("_thunder_signals") if row else None
            if signals:
                teile.append(", ".join(thunder_signal_label(s, lang=lang) for s in signals))
            note = format_hail_note(row.get("_hail_flag") if row else None, lang=lang)
            if note:
                teile.append(note)
            return " · ".join(teile)
        # Issue #2792 S1c-4b (AC-5): Kreis aus der zentralen Abbildung.
        band = _thunder_band(val, ampel=ampel)
        if band is None:
            return "–"
        return _ampel_dot_css(band, hail=hail)
    if key in ("temp", "felt", "dewpoint"):
        return f"{val:.1f}"
    if key in ("wind", "gust"):
        # Issue #435: simplified -> adjective only, kein km/h-Wert in Zelle.
        # #3260 S1b: auch die Wortstufe traegt die verschmolzene Windrichtung
        # (Tabelle: Windrichtung Einfach = Kompass in E-Mail und Telegram).
        if mode == "simplified" and not html:
            from services.weather_metrics import format_wind_strength
            s = format_wind_strength(val, lang=lang)
        # Issue #814: HTML-Ampel wird durch indicator_keys gesteuert (use_friendly_format),
        # nicht durch mode (build_format_modes liefert immer 'raw' für diese Metriken).
        elif html and _use_ampel and key == "wind" and row and "_wind_dir_deg" in row \
                and "_wind_unerwuenscht_kmh" in row:
            # Issue #3228 (Merge): Punkt = hoehere Stufe aus Wind und Richtung.
            from output.metric_format import severity_for
            level = mit_windrichtung(severity_for("wind", val, ampel=ampel), row, ampel=ampel)
            s = _ampel_dot_css(level) if level else "–"
        elif html and _use_ampel:
            metric_id = _AMPEL_KEY_TO_METRIC_ID[key]
            s = _ampel_dot_severity(metric_id, val, ampel=ampel)
        else:
            s = format_value(key, val, style="bare")
        # #435 / #3047 F004: die verschmolzene Windrichtung gehoert auch an
        # den Ampelpunkt -- dieselbe Aussage wie der Klartext ("20 W").
        if key == "wind" and row and "_wind_dir_deg" in row:
            compass = degrees_to_compass(row["_wind_dir_deg"])
            if compass:
                s = f"{s} {compass}"
        return s
    if key == "precip":
        if mode == "simplified" and not html:
            from services.weather_metrics import format_precip_intensity
            return format_precip_intensity(val, lang=lang)
        # Issue #814: HTML-Ampel durch indicator_keys (use_friendly_format).
        if html and _use_ampel:
            return _ampel_dot_severity("precipitation", val, ampel=ampel)
        return format_value("precipitation", val, style="bare")
    if key in ("snow_limit", "snow_depth"):
        return f"{val}" if val else "–"
    if key in ("cloud", "cloud_low", "cloud_mid", "cloud_high"):
        if not use_friendly:
            return f"{val:.0f}"
        # Issue #1214 Scheibe 6: kanonische Skala statt lokaler if/elif-Kette;
        # val ist hier nie None (frueher Return bei val is None, s.o.).
        return cloud_emoji(val)
    if key == "sunshine":
        # Issue #347: numerisch Sonnenstunden (h) statt roher DNI-Summe (W/m²);
        # DNI bleibt interne Hilfsgröße für den Emoji-Pfad.
        if not use_friendly:
            hours = row.get("_sunny_hours") if row else None
            if hours is None:
                return "–"
            return f"{hours:.1f} h"
        from services.weather_metrics import get_weather_emoji
        return get_weather_emoji(
            is_day=row.get("_is_day") if row else None,
            dni_wm2=row.get("_dni_wm2") if row else val,
            wmo_code=row.get("_wmo_code") if row else None,
            cloud_pct=round(row.get("cloud")) if row and row.get("cloud") is not None else None,
        )
    if key == "humidity":
        return f"{val}" if val is not None else "–"
    if key == "pressure":
        return f"{val:.1f}" if val is not None else "–"
    if key == "pop":
        # Issue #3156: Einfach im Text -> Wortstufe (Skala 25/50/75, wie
        # Orte-Vergleich und Ausblick).
        if mode == "simplified" and not html:
            from services.weather_metrics import format_rain_probability_scale
            return format_rain_probability_scale(val, lang=lang)
        # Issue #814: HTML-Ampel durch indicator_keys (use_friendly_format).
        if html and _use_ampel:
            return _ampel_dot_severity("rain_probability", val, ampel=ampel)
        return format_value("rain_probability", val, style="bare")
    if key == "cape":
        # Issue #2792 S1c-4b (AC-6, P1): CAPE traegt keine eigene Farbe mehr —
        # in jedem Modus die nackte Zahl, kein Ampel-Punkt (frueher lieferte
        # der Punkt-Zweig mangels CAPE-Schwellen "–" fuer jeden Wert).
        return format_value("cape", val, style="bare")
    if key == "visibility":
        # Issue #814 AC-5: Sicht zeigt immer km-Zahl — kein englisches Wort,
        # keine Markierung (Ampel wäre dauergrün, AC-5 Spec-Begründung).
        if val >= 10000:
            return f"{val / 1000:.0f}"
        return f"{val / 1000:.1f}"
    if key == "freeze_lvl":
        return format_value("freezing_level", val, style="bare")
    if key == "wind_dir":
        # Issue #435: raw mode -> degree value; scale mode -> compass label
        # (default friendly behaviour for pre-#435 data).
        if mode == "raw":
            try:
                return f"{int(val)}°"
            except (TypeError, ValueError):
                return str(val)
        return degrees_to_compass(val) or str(val)
    return str(val)


# ----------------------------------------------------------------------
# Misc
# ----------------------------------------------------------------------

def shorten_stage_name(name: str, max_len: int = 25) -> str:
    """'Tag 3: von Sóller nach Tossals Verds' → 'Sóller → Tossals Verds'."""
    m = re.match(r"(?:Tag\s+\d+[:\s]*)?von\s+(.+?)\s+nach\s+(.+)", name, re.IGNORECASE)
    if m:
        short = f"{m.group(1)} → {m.group(2)}"
        return short[:max_len] if len(short) > max_len else short
    return name[:max_len] if len(name) > max_len else name


# Issue #623: Shared trend-token function — single source of truth for all channels.
_THUNDER_MAP = {
    # NONE zeigt bewusst kein Wort, sondern einen Gedankenstrich (Issue #1488 B).
    "NONE": {
        "word": THUNDER_LABEL_DE[ThunderLevel.NONE],
        "plain": "⚡–",
    },
    # Issue #1474: neue Stufe "leicht" (LOW).
    "LOW": {
        "word": THUNDER_LABEL_DE[ThunderLevel.LOW],
        "plain": f"⚡{THUNDER_LABEL_DE[ThunderLevel.LOW]}",
    },
    "MED": {
        "word": THUNDER_LABEL_DE[ThunderLevel.MED],
        "plain": f"⚡{THUNDER_LABEL_DE[ThunderLevel.MED]}",
    },
    "HIGH": {
        "word": THUNDER_LABEL_DE[ThunderLevel.HIGH],
        "plain": f"⚡{THUNDER_LABEL_DE[ThunderLevel.HIGH]}",
    },
}


def _thunder_map(lang: Lang) -> dict:
    """``_THUNDER_MAP`` in ``lang`` (Issue #2664); de ist die Modulkonstante."""
    if lang != "en":
        return _THUNDER_MAP
    from app.thunder_scale import THUNDER_LABEL_EN as w

    return {
        "NONE": {"word": w[ThunderLevel.NONE], "plain": "⚡–"},
        **{k: {"word": w[lvl], "plain": f"⚡{w[lvl]}"} for k, lvl in (
            ("LOW", ThunderLevel.LOW), ("MED", ThunderLevel.MED),
            ("HIGH", ThunderLevel.HIGH))},
    }


def format_trend_tokens(stage: dict, *, lang: Lang = "de", ampel: dict) -> dict:
    """Issue #623/#640: Compute all display tokens for one trend stage.

    Single source of truth for trend semantics across HTML, plain-text,
    Telegram and SMS renderers. All thresholds and ampel-map live here.

    Issue #640 adds @-time tokens: precip_token, wind_token, gust_token,
    thunder_token — computed from hourly_precip/hourly_wind/hourly_gust/
    hourly_thunder sample tuples (HourlyValue). Issue #2792 S1c-4b: die
    Hervorhebung folgt der Abo-Ampel (``ampel``, Pflicht ohne Default, gelb
    oder schlechter); ``sms_threshold_*``-Schluessel wirken nicht mehr.

    Args:
        stage: dict with keys weekday, name, temp_lo, temp_hi, precip_mm,
               wind_dir, wind_kmh, thunder ('NONE'|'MED'|'HIGH'), note,
               and optionally: hourly_precip, hourly_wind, hourly_gust,
               hourly_thunder (tuples of HourlyValue).

    Returns:
        dict with keys:
            temp_str        — '8–16°C' / '16°C' / '–'
            precip_str      — '3mm' / '–'
            precip_highlight — bool (precip_mm > 1)
            wind_str        — 'W20' / '20'
            wind_highlight  — bool (wind_kmh > 30)
            wind_risk       — bool (wind_kmh >= 50)
            thunder_word    — 'kein' / 'leicht' / 'mittel' / 'hoch'
            thunder_plain   — '⚡–' / '⚡leicht' / '⚡mittel' / '⚡hoch'
                              (#2176: die LOW-Form wird von den Ausblick-
                              Zellenbauern in `thunder_branch.py` auf das
                              nackte 'leicht' zurueckgeschnitten -- das ⚡
                              darf bei LOW nicht vor dem Stufenwort stehen)
            precip_token    — '{erst}@{h}({peak}@{h})' or '-' (#640)
            wind_token      — '{v}@{h}(...)' or '-' (#640)
            gust_token      — '{v}@{h}(...)' or '-' (#640)
            thunder_token   — 'M@{h}(H@{h})' or '-' (#640)
    """
    from app.ampel import ampel_schaerfe, ampel_stufe
    from output.tokens.metrics import render_threshold_peak_value

    # Temperature
    tl = stage.get("temp_lo")
    th = stage.get("temp_hi")
    if tl is not None and th is not None:
        # #1848 A1 AC-9: Schraegstrich statt Halbgeviertstrich -- derselbe
        # Trenner wie die SMS-Schreibweise (Punkt 2 dieser Spec), betrifft nur
        # den festen Altform-Pfad (unkonfigurierter Trip/Compare ohne
        # outlook_metrics).
        temp_str = f"{tl}/{th}°C"
    elif th is not None:
        temp_str = f"{th}°C"
    else:
        temp_str = "–"

    # Precipitation
    pm = stage.get("precip_mm", 0) or 0
    if pm > 0:
        precip_str = f"{pm:g}mm"
    else:
        precip_str = "–"
    precip_highlight = bool(pm > 1)

    # Wind
    wk = stage.get("wind_kmh", 0) or 0
    wd = stage.get("wind_dir", "") or ""
    wind_str = f"{wd}{wk}" if wd else f"{wk}"
    wind_highlight = bool(wk > 30)
    wind_risk = bool(wk >= 50)

    # Thunder
    thunder = (stage.get("thunder", "NONE") or "NONE").upper()
    _tmap = _thunder_map(lang)
    t_data = _tmap.get(thunder, _tmap["NONE"])

    # Issue #640: Time tokens from hourly samples
    hourly_precip = stage.get("hourly_precip") or ()
    hourly_wind = stage.get("hourly_wind") or ()
    hourly_gust = stage.get("hourly_gust") or ()
    hourly_thunder = stage.get("hourly_thunder") or ()

    # Issue #2792 S1c-4b (E1, AC-19 e): Hervorhebung = erste Stunde, in der
    # die Groesse nach der Abo-Ampel gelb oder schlechter ist (beidseitig) --
    # dasselbe Praedikat wie SMS und Mail-Erwaehnung; die frueheren festen
    # Werte (0,5 mm / 30 / 50 km/h) und `sms_threshold_*` wirken nicht mehr.
    def _token(symbol: str, samples, metric_id: str) -> str:
        return render_threshold_peak_value(
            symbol, samples, None,
            ampel_stufe=lambda v: ampel_stufe(ampel, metric_id, v),
            ampel_schaerfe=lambda v: ampel_schaerfe(ampel, metric_id, v))

    precip_token = _token("R", hourly_precip, "precipitation")
    wind_token = _token("W", hourly_wind, "wind")
    gust_token = _token("G", hourly_gust, "gust")
    # Thunder: is_level=True, threshold=1 (jede Stufe ab LOW ist meldenswert).
    # Issue #640 F001: use MED/HIGH labels (not the SMS L/M/H vigilance scale).
    # _TREND_THUNDER_LABELS aligns with _THUNDER_MAP above and #623 plain tokens.
    # Issue #1474: ordinal-indiziert -- LOW schiebt sich additiv UNTERHALB von
    # MED ein, Ordinal 1 ist jetzt LOW statt MED (thunder_ordinal()/
    # thunder_label_value() sind seither zahlenmaessig deckungsgleich, s.
    # metric_format.py). Ohne diese Korrektur zeigte der Mail-Trend-Block
    # "mittel", wo tatsaechlich nur "leicht" vorliegt.
    _TREND_THUNDER_LABELS = {
        1: _tmap["LOW"]["word"], 2: _tmap["MED"]["word"], 3: _tmap["HIGH"]["word"],
    }
    # Issue #2792 S1c-4b (§5 Punkt 9): Gewitter ist ordinal, hervorgehoben
    # wird ab „leicht" (Render-Wert 1, gelb oder schlechter, P2);
    # `sms_threshold_thunder` (#1474b) wirkt nicht mehr (E1).
    thunder_thr = 1.0
    thunder_token = render_threshold_peak_value(
        "TH", hourly_thunder, threshold=thunder_thr, is_level=True,
        level_labels=_TREND_THUNDER_LABELS,
    )
    # Issue #1653: Tag und Nacht getrennt auswerten. Dieselbe Reihe, zwei
    # Teilmengen -- der 24h-Peak oben verschluckte bisher das jeweils
    # schwaechere der beiden Ereignisse und paarte ein Tageswort mit einer
    # Nachtstunde. `thunder_token` bleibt unveraendert (eigenstaendige
    # Groesse, von Bestandstests bewacht).
    _win_start = stage.get("day_window_start_hour", DAY_WINDOW_START_HOUR)
    _win_end = stage.get("day_window_end_hour", DAY_WINDOW_END_HOUR)
    _day_samples = tuple(
        s for s in hourly_thunder if hour_in_window(s.hour, _win_start, _win_end)
    )
    _night_samples = tuple(
        s for s in hourly_thunder if not hour_in_window(s.hour, _win_start, _win_end)
    )
    thunder_day_token = render_threshold_peak_value(
        "TH", _day_samples, threshold=thunder_thr, is_level=True,
        level_labels=_TREND_THUNDER_LABELS,
    )
    thunder_night_token = render_threshold_peak_value(
        "TH", _night_samples, threshold=thunder_thr, is_level=True,
        level_labels=_TREND_THUNDER_LABELS,
    )
    # Issue #1680 S5a: die tragende Zutat der TAGES-Stufe. Bewusst HIER und
    # mit denselben `_win_start`/`_win_end` wie `thunder_day_token` -- eine
    # zweite, unabhaengige Fensterauflösung waere genau die Fehlerklasse aus
    # #1653/#1498 (Stufe aus dem einen, Herkunft aus dem anderen Fenster,
    # Spec AC-9). Der Nachtteil bekommt bewusst KEINE Herkunft (AC-6).
    from output.metric_format import (
        thunder_label_value, thunder_signal_label, union_of_max_carriers,
    )

    _signal_rows = stage.get("hourly_thunder_signals") or ()
    _day_carriers = union_of_max_carriers(
        (stufe, traeger) for stunde, stufe, traeger in _signal_rows
        if hour_in_window(stunde, _win_start, _win_end)
    )
    thunder_day_origin = (
        ", ".join(thunder_signal_label(s, lang=lang) for s in _day_carriers)
        if _day_carriers else None
    )

    # Issue #1841: die hoechste Gewitterstufe IM TAGESFENSTER als
    # ThunderLevel-OBJEKT (nicht nur als String-Token) -- der Metrik-Zweig
    # des Ausblicks (outlook.py) braucht ein Objekt fuer _fmt_thunder(),
    # keinen Text. Aus `_day_samples` (immer befuellt), NICHT aus
    # `hourly_thunder_signals` (None ohne Traegerlisten, s.o.).
    # Rueckabbildung ueber die GETEILTE Render-Skala (thunder_label_value,
    # thunder_scale.py) -- keine lokale Kopie der Zuordnung (#1474).
    # `thunder_day_carriers` (Rohliste, additiv analog `thunder_day_origin`)
    # reicht dieselbe, bereits gefensterte `_day_carriers`-Menge unformatiert
    # durch -- eine ZWEITE, unabhaengige Fensterauflösung im Metrik-Zweig
    # waere genau die Fehlerklasse, gegen die #1653/#1680 S5a AC-9 schreiben.
    _level_by_value = {thunder_label_value(stufe): stufe for stufe in ThunderLevel}
    _day_values = [s.value for s in _day_samples]
    thunder_day_level = (
        _level_by_value.get(int(round(max(_day_values))))
        if _day_values else None
    )
    thunder_day_carriers = _day_carriers

    return {
        "temp_str": temp_str,
        "precip_str": precip_str,
        "precip_highlight": precip_highlight,
        "wind_str": wind_str,
        "wind_highlight": wind_highlight,
        "wind_risk": wind_risk,
        "thunder_word": t_data["word"],
        "thunder_plain": t_data["plain"],
        # Issue #640: @-time tokens (single source of truth)
        "precip_token": precip_token,
        "wind_token": wind_token,
        "gust_token": gust_token,
        "thunder_token": thunder_token,
        # Issue #1653: Tag/Nacht getrennt (additiv)
        "thunder_day_token": thunder_day_token,
        "thunder_night_token": thunder_night_token,
        # Issue #1680 S5a: fertiger Herkunfts-Zusatz des Tagesteils (oder None)
        "thunder_day_origin": thunder_day_origin,
        # Issue #1841: Tagesfenster-STUFE + Rohliste der Traeger (additiv)
        "thunder_day_level": thunder_day_level,
        "thunder_day_carriers": thunder_day_carriers,
    }


def format_change_line(change, segment_label: str) -> str:
    """
    Eine Zeile für eine erkannte Wetteränderung (SSoT für HTML + Plain).

    Beispiel-Output:
        'Segment 2 (14:00–16:00) — Sichtweite (min): 12.240 m → 38.440 m (+26.200 m)'
    """
    from app.metric_catalog import format_metric_value, get_label_for_field
    label_info = get_label_for_field(change.metric)
    if label_info:
        name, agg, unit = label_info
        old_fmt = format_metric_value(unit, change.old_value)
        new_fmt = format_metric_value(unit, change.new_value)
        delta_fmt = format_metric_value(unit, change.delta, signed=True)
        return f"{segment_label} — {name} ({agg}): {old_fmt} → {new_fmt} ({delta_fmt})"
    return (
        f"{segment_label} — {change.metric}: "
        f"{change.old_value:.1f} → {change.new_value:.1f} "
        f"(Δ {abs(change.delta):.1f})"
    )


def _fmt_km(value: float) -> str:
    """12.0 → '12', 12.3 → '12.3' (kein überflüssiges '.0')."""
    return f"{value:.1f}".rstrip("0").rstrip(".")


def format_km_range(from_km: float, to_km: float) -> str:
    """'km 0.0–4.2' (En-Dash, feste Nachkommastelle inkl. '.0').

    Issue #574: geteilte Segment-Header-Formatierung (HTML + Plain).
    Bewusst getrennt von `_fmt_km`/`build_segment_label` (Alert-Pfad,
    strippt '.0') — siehe ADR in
    docs/specs/modules/feature_574_segment_km_header.md.
    """
    return f"km {from_km:.1f}–{to_km:.1f}"


def build_segment_label(change, segments, *, tz: ZoneInfo, stage_label: str | None = None) -> str:
    """
    Liefert 'Segment N (HH:MM–HH:MM)' oder '🏁 Ziel (HH:MM)' aus segment_id +
    segments-Liste. Fallback ohne Match: 'Segment N' oder 'Unbekannt'.

    Bug #397: Zeiten werden in Ortszeit (`tz`) gerendert. Issue #1402: `tz`
    ist PFLICHTPARAMETER — alle drei Aufrufer (email/plain.py, email/html.py,
    alert/render.py) uebergeben bereits immer eine echte Zone.

    Issue #816: Liegt eine echte km-Angabe vor (start_km is not None and
    end_km is not None and (start_km > 0.0 or end_km > 0.0)), wird das Label
    um den km-Bereich erweitert: 'Segment N, km X–Y, HH:MM–HH:MM'.
    Tag-1-Start (start_km=0.0, end_km=6.0) zeigt 'km 0–6'.
    Beide=0.0 oder None bleibt 'Segment N (HH:MM–HH:MM)' (Briefing-Pfad).
    """
    for s in segments:
        if str(s.segment.segment_id) == change.segment_id:
            start = local_fmt(s.segment.start_time, tz)
            end = local_fmt(s.segment.end_time, tz)
            if str(s.segment.segment_id) == "Ziel":
                if stage_label:
                    return f"🏁 Ziel, {stage_label} ({start})"
                return f"🏁 Ziel ({start})"
            start_km = getattr(s.segment.start_point, "distance_from_start_km", None)
            end_km = getattr(s.segment.end_point, "distance_from_start_km", None)
            if (
                start_km is not None
                and end_km is not None
                and (start_km > 0.0 or end_km > 0.0)
            ):
                return (
                    f"Segment {s.segment.segment_id}, "
                    f"km {_fmt_km(start_km)}–{_fmt_km(end_km)}, {start}–{end}"
                )
            return f"Segment {s.segment.segment_id} ({start}–{end})"
    return f"Segment {change.segment_id}" if change.segment_id else "Unbekannt"


def build_friendly_keys(dc: UnifiedWeatherDisplayConfig) -> set[str]:
    """col_keys where user wants friendly format (mirrors trip_report).

    Issue #435: friendly = format_mode in {"scale","simplified","symbol"}.
    Keeps backward-compat for legacy callers passing dc with only
    use_friendly_format set (effective-mode helper resolves via catalog).
    """
    keys: set[str] = set()
    for mc in dc.metrics:
        mode = _effective_format_mode(mc)
        if mode == "raw":
            continue
        try:
            metric_def = get_metric(mc.metric_id)
            if metric_def.has_friendly_format:
                keys.add(metric_def.col_key)
        except KeyError:
            pass
    return keys


def telegram_metric_configs(rows, dc: UnifiedWeatherDisplayConfig) -> list:
    """Issue #3098 (ADR-0121): Telegram-Zeilen des Resolvers -> ``MetricConfig``.

    ``narrow.py``, ``build_friendly_keys`` und ``build_format_modes`` brauchen
    ``MetricConfig``. Nur ``enabled``-Zeilen, unbekannte IDs entfallen,
    ``enabled=True``. ``sms_threshold`` aus dem Quell-Eintrag der
    Grundauswahl (``ChannelRow`` traegt ihn nicht); ``order`` = Resolver-Folge,
    damit die Sortierung in ``render_for_channel`` ihr entspricht. ``bucket``
    ist immer ``"primary"`` (#3283 B4): der Altwert der Grundauswahl
    (``secondary``) wird nicht geerbt, sonst bekaeme eine Metrik vor der
    achten Position keine Spalte; es gilt allein die Zaehlregel "ab der achten
    Metrik" (ADR-0124 Nr. 3) ueber die Resolver-Folge. Format:
    ``None`` = Katalog-Standard: Quell-Eintrag unveraendert, sofern er den
    Katalog-Standard zeigt, sonst auf ihn zurueckgesetzt (nie als Roh gedeutet);
    ``raw`` -> ``format_mode="raw"`` + ``use_friendly_format=False``; sonst
    ``format_mode=<format>`` + ``use_friendly_format=True`` (Umkehr ``_trip_format``)."""
    import dataclasses

    from app.models import MetricConfig

    grund = {mc.metric_id: mc for mc in dc.metrics}
    out = []
    for i, row in enumerate(r for r in (rows or ()) if r.enabled):
        try:
            standard = get_metric(row.metric_id).default_format_mode
        except KeyError:
            continue
        quelle = grund.get(row.metric_id) or MetricConfig(metric_id=row.metric_id)
        mc = dataclasses.replace(quelle, enabled=True, order=i, bucket="primary")
        if row.format is None and _effective_format_mode(mc) != standard:
            # Katalog-Standard der Kanal-Zeile: ein abweichendes Format der
            # Grundauswahl (z. B. Roh) wird nicht geerbt.
            mc = dataclasses.replace(mc, format_mode=None, use_friendly_format=True)
        elif row.format == "raw":
            mc = dataclasses.replace(mc, format_mode="raw", use_friendly_format=False)
        elif row.format is not None:
            mc = dataclasses.replace(mc, format_mode=row.format, use_friendly_format=True)
        out.append(mc)
    return out


def mit_zeilen_format(mc, fmt):
    """Issue #3122: Format einer View-Model-Zeile -> ``MetricConfig``-Felder
    (Umkehr ``channel_list_resolver._trip_format``). ``None`` = Katalog-
    Standard; ``raw`` = Roh; sonst ``format_mode=<format>`` mit
    ``use_friendly_format=True`` (daran haengt der HTML-Ampelpunkt, #814).
    Kennt der Katalog fuer die Metrik keinen Modus dieses Namens (Bewoelkung:
    Symbol, Windrichtung: Kompass), ist "Einfach" ihr Katalog-Standard."""
    import dataclasses

    if fmt == "raw":
        return dataclasses.replace(mc, format_mode="raw", use_friendly_format=False)
    try:
        bekannt = fmt in get_metric(mc.metric_id).format_modes
    except KeyError:
        bekannt = False
    return dataclasses.replace(
        mc, format_mode=fmt if fmt is not None and bekannt else None, use_friendly_format=True,
    )


def channel_metric_configs(rows, dc: UnifiedWeatherDisplayConfig) -> list:
    """Issue #3122 (ADR-0124): Zeilen des View-Models (E-Mail, Alarm) ->
    ``MetricConfig`` -- Auswahl, Folge und Roh/Einfach allein aus den Zeilen.

    Bisheriger Pfad: die Zeile traegt den Eintrag, den die Kaskade geliefert
    hat (``ChannelRow.source``); er geht unveraendert durch -- EINE Quelle,
    keine Nachbildung der Kaskaden-Regeln, die Ausgabe bleibt bytegleich (auch
    ``horizons``, Rueckfall auf die Grundauswahl). Abo mit Tabelle
    ``placements`` (Zeile ohne Herkunft): Eintrag der Grundauswahl (sonst
    neu) mit dem Format der Zeile, ``order`` = Folge."""
    import dataclasses

    from app.models import MetricConfig

    grund: dict = {}
    for mc in dc.metrics:
        grund.setdefault(mc.metric_id, mc)
    out = []
    for i, row in enumerate(r for r in (rows or ()) if r.enabled):
        if row.source is not None:
            out.append(dataclasses.replace(row.source, enabled=True))
            continue
        basis = grund.get(row.metric_id) or MetricConfig(metric_id=row.metric_id)
        out.append(dataclasses.replace(mit_zeilen_format(basis, row.format), enabled=True, order=i))
    return out


def outlook_auswahl(rows) -> tuple:
    """Issue #3122: Ausblick-Zeilen des View-Models -> (Kennungen,
    ``{Kennung: Einfach?}``). ``None`` (nur bisheriger Pfad) = Renderer-
    Vorgabemenge; ``()`` -> ``[]`` = Block entfaellt in jeder Ausgabe."""
    if rows is None:
        return None, None
    an = [r for r in rows if r.enabled]
    formate = {r.metric_id: r.format == "simplified" for r in an if r.format is not None}
    return [r.metric_id for r in an], formate or None


def build_format_modes(dc: UnifiedWeatherDisplayConfig) -> dict[str, str]:
    """Issue #435: col_key -> effective format_mode mapping for the renderer.

    Resolves explicit MetricConfig.format_mode if set, else falls back via
    the catalog default (mirrors loader._resolve_format_mode semantics).
    """
    out: dict[str, str] = {}
    for mc in dc.metrics:
        try:
            metric_def = get_metric(mc.metric_id)
        except KeyError:
            continue
        out[metric_def.col_key] = _effective_format_mode(mc)
    return out


# Issue #814: Metrik-IDs die eine HTML-Ampel erhalten können.
# Issue #2792 S1c-4b (AC-6): "cape" entfaellt — CAPE traegt keine eigene Farbe.
# Issue #3156: Alias auf die Katalog-Menge (eine Quelle; Alarm-Pfad und
# Validator importieren den Namen).
_AMPEL_CAPABLE_METRIC_IDS = AMPEL_METRIC_IDS


def build_html_indicator_keys(dc: UnifiedWeatherDisplayConfig) -> set[str]:
    """Issue #814: col_keys for which HTML-Ampel is active (use_friendly_format=True).

    Reads use_friendly_format DIRECTLY, independent of _effective_format_mode /
    build_format_modes (which collapse Einfach+Roh both to 'raw' for these metrics).
    Only metrics in _AMPEL_CAPABLE_METRIC_IDS are eligible.
    """
    keys: set[str] = set()
    for mc in dc.metrics:
        if mc.metric_id not in _AMPEL_CAPABLE_METRIC_IDS:
            continue
        if not getattr(mc, "use_friendly_format", True):
            continue
        try:
            keys.add(get_metric(mc.metric_id).col_key)
        except KeyError:
            pass
    return keys


# Issue #795 (RC5/AC-7/AC-9): EIN Ampel-System fuer die ganze Mail.
# Die vier Ampelstufen (SSoT: green/yellow/orange/red) der #759-Stundentabelle
# sind die SSoT fuer die Pill-Faerbung. Hier ihre WCAG-AA-gedunkelten
# Vollfarben (weisser Text ≥ 4.5:1; Gelb wird ein dunkles Gold/Ocker, weil
# helles Gelb + weiss nie AA erreicht).
# Stufenindex 0..3 == derselbe Index wie _AMPEL_STAGE_ORDER.
# Issue #1222: kein Emoji mehr — Level-Reihenfolge ersetzt _AMPEL_EMOJIS.index().
_AMPEL_STAGE_ORDER = ("green", "yellow", "orange", "red")

# tone-Name je Stufe (SSoT-Tabelle, von pill_html + tone_symbol konsumiert).
_AMPEL_STAGE_TONES = ("ampel_green", "ampel_yellow", "ampel_orange", "ampel_red")

# WCAG-AA-Vollfarben (bg, weisser fg) je Ampelstufe. Kontrast gegen #ffffff:
#   green 5.0 · gold 4.91 · orange 5.07 · red 5.91 — alle ≥ 4.5:1.
_AMPEL_STAGE_COLORS = {
    "ampel_green":  ("#3a7d44", "#ffffff"),
    "ampel_yellow": ("#8a6d12", "#ffffff"),
    "ampel_orange": ("#a85a18", "#ffffff"),
    "ampel_red":    ("#b33a2a", "#ffffff"),
}

# Klasse-2-Pills (Bereich/Kontext, neutral, kein Schweregrad): ruhige Farbe.
_PILL_NEUTRAL_TONE = "neutral"
_PILL_NEUTRAL_COLORS = ("#edeae1", "#1a1a18")


def ampel_stage_index(value, thresholds: dict) -> int:
    """Stufenindex 0..3 — EINE SSoT-Logik mit der Stundentabelle.

    Issue #795/AC-9: Pill und Tabelle teilen sich diese Funktion, damit
    derselbe Spitzenwert garantiert dieselbe Stufe/Farbe ergibt.
    Issue #1222: entkoppelt von ampel_dot()/Emoji-Lookup — nutzt direkt
    severity_from_thresholds() ueber die feste Level-Reihenfolge.
    Issue #1377 Scheibe B: `_level_from_thresholds()` (reiner Argument-
    vertauschender Wrapper) entfaellt — direkter Aufruf von
    ``severity_from_thresholds`` (SSoT). Kann None liefern (keine Schwellen
    in irgendeiner Richtung); an dieser Stelle bleibt das Verhalten wie vor
    #1377: neutrale/gruene Stufe (Index 0) statt eines Fehlers aus
    _AMPEL_STAGE_ORDER.index(None).
    """
    # Lokaler Import vermeidet einen Zirkelbezug: metric_format importiert
    # (ueber design_tokens) das renderers-Paket, das wiederum helpers laedt.
    from output.metric_format import severity_from_thresholds
    level = severity_from_thresholds(thresholds, value)
    if level is None:
        return 0
    return _AMPEL_STAGE_ORDER.index(level)


def ampel_stage_tone(value, thresholds: dict) -> str:
    """tone-Name (_AMPEL_STAGE_TONES) fuer einen Spitzenwert (Klasse 1)."""
    return _AMPEL_STAGE_TONES[ampel_stage_index(value, thresholds)]


def tone_symbol(tone: str) -> str:
    """Issue #795/RC1/AC-2: Plain-Marker je tone — KEINE [TONE]-Strings.

    Issue #1222: liefert IMMER "" — Kreis-Emojis wurden aus dem Plain-Text
    ersatzlos entfernt. Plain-Pills tragen seither nur noch das Label,
    kein visuelles Stufen-Symbol mehr.
    """
    return ""


# Fix #1801 S2: neuer vierter Ton "caution" schliesst die Luecke zwischen
# gelb und orange (bisher beide auf "warn" -- Chips konnten nur 3 von 4
# Ampelstufen zeigen). warn/risk zusaetzlich verschaerft (Karminrot-Angleich).
_PILL_TAG_PALETTE = {
    "ok":      {"bg": "#dcf2e1", "fg": "#14532d", "border": "#86c89a"},
    "caution": {"bg": "#fdf2c4", "fg": "#6b5200", "border": "#e0b93c"},
    "warn":    {"bg": "#fbe0c4", "fg": "#7d3400", "border": "#e59248"},
    "risk":    {"bg": "#fad3e1", "fg": "#7d0c39", "border": "#dd7ba2"},
    "info":    {"bg": "#dde8f3", "fg": "#1e3a5f", "border": "#8aacd0"},
}

_PILL_TONE_MAP = {
    "ampel_green":  "ok",
    "ampel_yellow": "caution",
    "ampel_orange": "warn",
    "ampel_red":    "risk",
}


def pill_html(label: str, tone: str) -> str:
    """Eckiger Outline-Tag für Segment-Risk-Anzeigen in HTML-E-Mails.

    Issue #1670: ``inline-block`` statt ``inline-flex`` -- als Flex-Container
    kollabierten mobile Mail-Clients das Leerzeichen vor der Uhrzeit
    ("Max16:00"). Der Text fliesst jetzt als normaler Inline-Text.
    """
    tag_tone = _PILL_TONE_MAP.get(tone, "info")
    p = _PILL_TAG_PALETTE[tag_tone]
    return (
        f'<span style="display:inline-block;vertical-align:middle;'
        f'padding:4px 10px;border:1px solid {p["border"]};'
        f'background:{p["bg"]};color:{p["fg"]};'
        f'font-size:11px;font-weight:600;'
        f'font-family:{FONT_DATA};letter-spacing:0.02em;'
        f'border-radius:2px;">'
        f'{_html.escape(label)}</span>'
    )


# Issue #664/#795 — Metriken-Überblick Helper
# Katalog-Reihenfolge für die Pill-Ausgabe
_PILL_CATALOG_ORDER = [
    "temperature", "wind_chill", "wind", "gust", "precipitation",
    "rain_probability", "thunder", "cloud_total", "cloud_low",
    "visibility", "uv_index", "freezing_level", "humidity",
    "dewpoint", "sunshine",
    # Issue #2799 S7a3b: Nacht-Tiefsttemperatur (nur Abendbriefing).
    "temperature_night",
]

# Issue #795/RC0: Klasse 1 = Ereignis-Metriken (mit Uhrzeit), Klasse 2 =
# Bereichs-/Kontext-Metriken (ohne Uhrzeit, neutral gefaerbt).
_PILL_CLASS1 = {
    "wind", "gust", "precipitation", "rain_probability",
    "thunder", "visibility", "humidity",
}
_PILL_CLASS2 = {
    "temperature", "wind_chill", "cloud_total", "cloud_low",
    "freezing_level", "dewpoint", "uv_index", "sunshine", "temperature_night",
}


def _thunder_band(raw, *, ampel: dict) -> Optional[str]:
    """Issue #2792 S1c-4b (AC-5): Gewitterstufe (Enum oder Name) -> Ampelfarbe
    ueber die zentrale Abbildung ``thunder_color`` mit der Abo-Ampel; keine
    erkennbare Stufe -> ``None`` (keine Aussage, keine Farbe)."""
    from app.ampel import thunder_color
    from app.models import ThunderLevel
    # Fix-Loop 2 Nachtrag: nur ein unbekanntes Stufenwort ergibt ``None``;
    # eine leere Ampel scheitert in ``thunder_color`` laut (AC-27) und wird
    # hier nicht mehr verschluckt.
    try:
        stufe = None if raw is None else ThunderLevel(raw)
    except ValueError:
        stufe = None
    return thunder_color(stufe, ampel)


#: Issue #2792 S1c-4b (Spec §5 Punkt 5): Luftfeuchte fest ab 90 % -- dieselbe
#: Konstante wie im Kurzkanal.
from output.tokens.builder import LUFTFEUCHTE_ERWAEHNUNG_AB_PCT  # noqa: E402


def _mention_threshold(metric_id: str, *, ampel: dict, seite: str) -> Optional[float]:
    """Issue #2792 S1c-4b: die im Ereignis-Text genannte Schwelle = mildeste
    Grenze der Abo-Ampel auf der ausloesenden ``seite`` (``oben``/``unten``,
    Fix-Loop 2 F002). Ob erwaehnt wird, entscheidet allein
    ``gelb_oder_schlechter`` (``_erwaehnt``)."""
    from app.ampel import _mildeste_grenze, schwellen_aus_ampel
    return _mildeste_grenze(schwellen_aus_ampel(ampel, metric_id), seite)


def _first_and_worst(vals: list[tuple[float, datetime]], metric_id: str,
                     *, ampel: dict, tz: "ZoneInfo"):
    """Fix-Loop 2 (F002): Beginn = erste hervorgehobene Stunde (wie SMS
    ``@h``), Spitze = schlimmster hervorgehobener Wert (``schlimmster_index``,
    dieselbe Regel wie die SMS-Klammer) samt seiner Seite. Liefert
    ``(first_hh, wert, hh, seite)`` oder ``None``."""
    from app.ampel import ampel_schaerfe, ampel_seite, gelb_oder_schlechter, schlimmster_index
    getroffen = [(v, ts) for v, ts in sorted(vals, key=lambda x: x[1])
                 if gelb_oder_schlechter(ampel, metric_id, v)]
    if not getroffen:
        return None
    wert, ts = getroffen[schlimmster_index(
        [v for v, _ in getroffen], lambda v: ampel_schaerfe(ampel, metric_id, v))]
    return (local_hour(getroffen[0][1], tz), wert, local_hour(ts, tz),
            ampel_seite(ampel, metric_id, wert))


def _erwaehnt(metric_id: str, *, ampel: dict):
    """Issue #2792 S1c-4b (AC-27, §5 Punkt 9): EIN Praedikat fuer Mail-
    Erwaehnung und Kurzkanal-Hervorhebung -- gelb oder schlechter, beidseitig.
    ``sms_threshold``/``DEFAULTS`` wirken nicht mehr (E1)."""
    from app.ampel import gelb_oder_schlechter
    return lambda v: gelb_oder_schlechter(ampel, metric_id, v)


def _first_and_peak(vals: list[tuple[float, datetime]], erwaehnt,
                    *, tz: "ZoneInfo"):
    """Issue #795/RC0: SMS-Peak-Logik (render_threshold_peak_value-Muster).

    Erste Stunde, fuer die ``erwaehnt(wert)`` gilt = „ab"; Tagesspitze (max
    value, bei Gleichstand fruehste Stunde) = „Spitze". Liefert
    (first_hh, peak_val, peak_hh) als lokale Stunden — oder None, wenn keine
    Stunde erwaehnt wird.
    """
    by_hour = sorted(vals, key=lambda x: x[1])
    first = next(((v, ts) for v, ts in by_hour if erwaehnt(v)), None)
    if first is None:
        return None
    # Tagesspitze: max value, bei Gleichstand frueheste Stunde.
    peak = max(by_hour, key=lambda x: (x[0], -x[1].timestamp()))
    return (local_hour(first[1], tz), peak[0], local_hour(peak[1], tz))


def _event_with_peak(label: str, unit: str, first_hh: int, peak_val: float,
                     peak_hh: int, *, val_fmt) -> str:
    """Issue #795/RC0: ausgeschriebene Ereignis-Form.

    „<Label> ab HH:00 · Spitze <max> <Einheit> um HH:00" — kollabiert zu
    „<Label> ab HH:00 · <wert> <Einheit>" wenn Schwellen- == Spitzen-Stunde.
    """
    vstr = val_fmt(peak_val)
    if first_hh == peak_hh:
        return f"{label} ab {first_hh:02d}:00 · {vstr} {unit}".rstrip()
    return (f"{label} ab {first_hh:02d}:00 · Spitze {vstr} {unit} "
            f"um {peak_hh:02d}:00").replace("  ", " ")


def _fmt_thousands(n: int) -> str:
    """2310 → '2.310' (deutscher Tausenderpunkt, Issue #912)."""
    return f"{n:,.0f}".replace(",", ".")


def _range_pill(label: str, unit: str, min_v: int, max_v: int) -> str:
    """Issue #795/RC0: Klasse-2-Form „<Label> min–max <Einheit>".

    min==max → Einzelwert „<Label> wert <Einheit>".
    """
    if min_v == max_v:
        body = f"{min_v} {unit}".rstrip()
        return f"{label} {body}".rstrip()
    body = f"{min_v}–{max_v} {unit}".rstrip()
    return f"{label} {body}".rstrip()


# Issue #1357: Groessen, deren Kachel aus einer waehlbaren Tagesauswertung
# entsteht — metric_id -> (ForecastDataPoint-Feld, Label-Praefix, Nachkomma-
# stellen). Temperatur und gefuehlte Temperatur laufen durch DIESELBE
# Fallunterscheidung; sie unterscheiden sich nur in diesen drei Angaben.
_AGGREGATION_PILL_METRICS: dict[str, tuple[str, str, int]] = {
    "temperature": ("t2m_c", "", 0),
    "wind_chill": ("wind_chill_c", "gef. ", 1),
}


# Issue #1728 Scheibe 1 (DEC-5): die Kachel ist KEIN Bedienelement mehr --
# sie zeigt unbedingt die Spanne. ``pill_aggregation_choices()`` und
# ``_resolve_pill_aggregations()`` (beide #1357) sind damit ohne Aufrufer
# und ersatzlos ENTFERNT: toter Code, der eine gespeicherte
# Auswertungswahl liest, waere ein Rueckfallpfad, sobald ihn jemand
# versehentlich wieder verdrahtet.


def format_temp_span(min_v: float, max_v: float, *, decimals: int) -> str:
    """Reine Spannen-Formatierung ``"{min}–{max}°C"`` (Issue #1410).

    Aus ``_aggregation_pill_text()`` herausgezogen, damit die
    E-Mail-Kurzzusammenfassung dieselbe Formel benutzt statt sie nachzubauen.
    Der Uhrzeit-Anker (``· Max HH:00``) bleibt EXKLUSIV in der Kachelzeile —
    der Fliesstext kennt wie bisher keine Uhrzeit. ``min == max`` (nach
    Rundung) faellt auf den Einzelwert zusammen.
    """
    lo, hi = f"{min_v:.{decimals}f}", f"{max_v:.{decimals}f}"
    # #3015 AC-6: gerundete Null ohne Vorzeichen ("-0" -> "0"), damit
    # -0,2/0,2 zum Einzelwert "0°C" zusammenfaellt statt "-0–0°C".
    lo, hi = (v[1:] if v.startswith("-") and not v.strip("-0.") else v
              for v in (lo, hi))
    if lo == hi:
        return f"{lo}°C"
    # #3015 (loest #2210 C2-79 "bis" ab, PO 2026-11-15): bei negativem
    # ANGEZEIGTEM Wert Gedankenstrich mit je einem Leerzeichen, sprachneutral,
    # damit "–" und "-" nicht zusammenlaufen ("-12 – -4°C"). "-0" zaehlt nicht.
    if any(v.startswith("-") and v.strip("-0.") for v in (lo, hi)):
        return f"{lo} – {hi}°C"
    return f"{lo}–{hi}°C"


def _aggregation_pill_text(
    vals_ts: list, aggregations: list[str], *,
    tz: "ZoneInfo", prefix: str, decimals: int,
) -> Optional[str]:
    """Kachel-Text aus der EINEN gewaehlten Auswertung und dem Werteverlauf.

    Issue #1728 Scheibe 1: der einzige Trip-Aufrufer gibt fest
    ``["min","max"]`` mit (DEC-5). Die uebrigen Faelle bleiben stehen, weil
    die Funktion mit anderen Werten weiterhin korrekt sein muss.
    ``["min","max"]`` -> Spanne mit
    Uhrzeit-Anker · ``["min"]``/``["max"]`` -> Einzelwert mit Uhrzeit ·
    ``["avg"]`` -> Mittelwert ohne Uhrzeit (kein Zeitpunkt-Ereignis) · ``[]``
    -> ``None`` (AC-8). Beide Groessen laufen durch DIESELBE
    Fallunterscheidung; ``prefix``/``decimals`` sind der einzige Unterschied.
    """
    def _fmt(value: float) -> str:
        return f"{value:.{decimals}f}"

    if "min" in aggregations and "max" in aggregations:
        min_val = min(v for v, _ in vals_ts)
        max_val, max_ts = max(vals_ts, key=lambda x: x[0])
        max_hh = local_hour(max_ts, tz)
        span = format_temp_span(min_val, max_val, decimals=decimals)
        body = f"{span} · Max {max_hh:02d}:00"
    elif "max" in aggregations:
        max_val, max_ts = max(vals_ts, key=lambda x: x[0])
        body = f"max {_fmt(max_val)}°C · {local_hour(max_ts, tz):02d}:00"
    elif "min" in aggregations:
        min_val, min_ts = min(vals_ts, key=lambda x: x[0])
        body = f"min {_fmt(min_val)}°C · {local_hour(min_ts, tz):02d}:00"
    elif "avg" in aggregations:
        body = f"Ø {_fmt(sum(v for v, _ in vals_ts) / len(vals_ts))}°C"
    else:
        return None
    return f"{prefix}{body}"


def _extreme_ampel_tone(metric_id: str, vals_ts: list, *, ampel: dict) -> str:
    """Issue #1377 Scheibe B (AC-5): Ampel-Toenung fuer zweiseitig gebaenderte
    Klasse-1-Metriken (Temperatur/gefuehlte Temperatur) aus dem jeweils
    massgeblichen Extremwert — Hitze-Seite aus dem Hoechstwert, Kaelte-Seite
    aus dem Tiefstwert, analog zur bereits bestehenden zweiseitigen
    Bandauswertung aus Scheibe A (`severity_from_thresholds`). Liefert die
    schaerfere der beiden Stufen (``ampel_stage_tone`` teilt sich dieselbe
    Reihenfolge mit der Stundentabelle, Issue #795/AC-9).
    """
    from app.ampel import schwellen_aus_ampel
    thresholds = schwellen_aus_ampel(ampel, metric_id)
    values = [v for v, _ in vals_ts]
    hi_idx = ampel_stage_index(max(values), thresholds)
    lo_idx = ampel_stage_index(min(values), thresholds)
    return _AMPEL_STAGE_TONES[max(hi_idx, lo_idx)]


def _pille_ampelton(metric_id: str, werte: list, *, ampel: dict) -> str:
    """Issue #2799 S7a1: Pillen-Ton aus dem schaerfsten Tageswert (je Seite,
    ``ampel_schaerfe``), wenn die Pille die Metrik faerbt; sonst neutral."""
    from app.ampel import ampel_schaerfe, ampel_stufe, faerbt_an, schlimmster_index
    if not werte or not faerbt_an("pille", metric_id):
        return _PILL_NEUTRAL_TONE
    i = schlimmster_index(werte, lambda v: ampel_schaerfe(ampel, metric_id, v))
    stufe = ampel_stufe(ampel, metric_id, werte[i])
    return f"ampel_{stufe}" if stufe else _PILL_NEUTRAL_TONE


def _pille_nacht(
    segments: list,
    night_weather: Optional[NormalizedTimeseries],
    *,
    tz: "ZoneInfo",
    lang: Lang,
    ampel: dict,
    report_type: Optional[str],
) -> Optional[tuple[str, str]]:
    """Issue #2799 S7a3b: Pille "Nacht −4°" aus ``night_temp_min_c`` (derselbe
    Wert wie SMS-Token ``N``), getoent ueber ``_pille_ampelton`` (beide Seiten).

    Nur im Abendbriefing (``night_weather`` kommt auch morgens, Telegram sperrt
    ebenso); Datenluecke (``None``) -> keine Pille, kein Platzhalter. Ganze
    Grad ohne Pluszeichen, typografisches Minus (plain faltet auf ASCII)."""
    if report_type != "evening":
        return None
    from output.renderers.day_window import night_temp_min_c
    wert = night_temp_min_c(night_weather, segments, tz)
    if wert is None:
        return None
    # Zahl ueber denselben Pfad wie SMS-Token ``N`` (Kanal-Paritaet,
    # ADR-0095); Ton wie bei allen Pillen aus dem Rohwert.
    from output.tokens.metrics import render_temperature
    zahl = render_temperature(wert)
    text = chr(0x2212) + zahl[1:] if zahl.startswith("-") else zahl
    return (t("mail.pille.nacht", lang, wert=text),
            _pille_ampelton("temperature_night", [wert], ampel=ampel))


# Issue #2799 S7b2b: Pillen relativ zur hoechsten Stelle (Katalog-Praefix).
_BEZUG_PILLEN_KEY = {"freezing_level": "nullgradlinie", "snowfall_limit": "schneefallgrenze"}


def _pille_bezug(
    metric_id: str, vals_ts: list, *, tz: "ZoneInfo", lang: Lang, ampel: dict,
) -> Optional[tuple[str, str]]:
    """Issue #2799 S7b2b: „0°-Linie +250 m über höchster Stelle (2650 m) · 10:00".

    Wert und Stunde = schaerfster Wert (``ampel_schaerfe``); Anzeige gegen den
    auf ganze Meter gerundeten Bezug (F001), Ton aus den ungerundeten Grenzen.
    Ohne Marker ``bezug_m``: Hinweis „keine Höhe bekannt", neutral."""
    from app.ampel import ampel_schaerfe, schlimmster_index
    if not vals_ts:
        return None
    key = f"mail.pille.{_BEZUG_PILLEN_KEY[metric_id]}"
    if "bezug_m" not in ampel:
        return (t(f"{key}_hinweis", lang, hinweis=fmt_bezug_hinweis(lang)),
                _PILL_NEUTRAL_TONE)
    werte = [v for v, _ in vals_ts]
    wert, ts = vals_ts[schlimmster_index(
        werte, lambda v: ampel_schaerfe(ampel, metric_id, v))]
    bezug = fmt_bezug_wert(wert, round(ampel["bezug_m"]), "etappe", lang)
    text = t(f"{key}_bezug", lang, bezug=bezug, zeit=f"{local_hour(ts, tz):02d}:00")
    return (text, _pille_ampelton(metric_id, werte, ampel=ampel))


# Issue #2799 S7a3b: Pillen, deren Wert aus dem Nachtfenster stammt (brauchen
# ``segments``/``night_weather``/``report_type`` statt Tagesfenster-Punkten).
_NACHTFENSTER_PILLEN = {"temperature_night": _pille_nacht}


def _pill_for_metric(
    metric_id: str,
    sms_mention_thresholds: dict,
    all_dps: list,
    *,
    tz: "ZoneInfo",
    has_gap: bool = False,
    lang: Lang = "de",
    ampel: dict,
) -> Optional[tuple[str, str]]:
    """Issue #795/RC0+RC5: (text, tone) pill je Metrik, analog SMS ausgeschrieben.

    Klasse 1 (Ereignis): das Praedikat „gelb oder schlechter" der Abo-Ampel
    (Issue #2792 S1c-4b, dasselbe wie in den Kurzkanaelen) entscheidet
    Ereignis vs. ruhige Klartext-Form; die FARBE kommt aus derselben Ampel.
    Klasse 2 (Bereich): „min–max Einheit", neutral.

    ``sms_mention_thresholds`` ist seit S1c-4b ohne Wirkung (E1); der
    Positionsparameter bleibt fuer bestehende Aufrufer.
    """
    del sms_mention_thresholds  # E1: gespeicherte sms_threshold wirkt nicht mehr
    # Issue #1214 Scheibe 6: kanonische Ordnungsquelle statt lokalem Dict.
    from app.ampel import faerbt_an, schwellen_aus_ampel
    from output.metric_format import thunder_ordinal

    # ---- Klasse 2 — Bereichs-/Kontext-Metriken (mit Uhrzeit, neutral) ----
    # Issue #1357: Temperatur ("8–11°C · Max 15:00") und gefuehlte Temperatur
    # ("gef. 6.6–9.0°C · Max 08:00") laufen durch DENSELBEN Auswahl- und
    # Darstellungsweg.
    # Issue #1728 Scheibe 1 (DEC-5): die Kachel zeigt UNBEDINGT die Spanne --
    # feste ["min","max"] statt einer aufgeloesten Nutzerwahl. Die
    # Tages-Sichtbarkeit steuern seit dieser Scheibe die eigenen Groessen
    # temperature_day_low/_high bzw. wind_chill_day_low/_high in der SMS; die
    # Vollmail-Kachel ist kein Bedienelement mehr (PO 2026-08-11).
    if metric_id in _AGGREGATION_PILL_METRICS:
        dp_field, prefix, decimals = _AGGREGATION_PILL_METRICS[metric_id]
        if prefix:
            prefix = t("mail.pille.gefuehlt", lang)
        aggregations = ["min", "max"]
        vals_ts = [(getattr(dp, dp_field, None), dp.ts) for dp in all_dps]
        vals_ts = [(v, ts) for v, ts in vals_ts if v is not None]
        if not vals_ts:
            return None
        text = _aggregation_pill_text(
            vals_ts, aggregations, tz=tz, prefix=prefix, decimals=decimals,
        )
        if text is None:
            return None
        # Issue #1377 Scheibe B (AC-5, PO-Befund 2026-07-28): Temperatur und
        # gefuehlte Temperatur sind hier die einzigen zwei Metriken (s.
        # _AGGREGATION_PILL_METRICS) — sie verlieren als Klasse 1 ihre bisherige
        # Neutralitaet und bekommen wie Wind/Boeen eine Ampel-Toenung aus dem
        # jeweils massgeblichen Extremwert (Hitze: Hoechstwert, Kaelte:
        # Tiefstwert — schaerfere der beiden Stufen gewinnt).
        tone = _extreme_ampel_tone(metric_id, vals_ts, ampel=ampel)
        return (text, tone)

    if metric_id == "cloud_total":
        # AC-7: "60–95% bewölkt · Max 12:00" — kein Label-Präfix
        vals_ts = [(dp.cloud_total_pct, dp.ts) for dp in all_dps
                   if dp.cloud_total_pct is not None]
        if not vals_ts:
            return None
        min_v = int(min(v for v, _ in vals_ts))
        max_v = int(max(v for v, _ in vals_ts))
        max_ts = max(vals_ts, key=lambda x: x[0])[1]
        max_hh = local_hour(max_ts, tz)
        wert = f"{min_v}" if min_v == max_v else f"{min_v}–{max_v}"
        text = t("mail.pille.bewoelkt", lang, wert=wert, zeit=f"{max_hh:02d}:00")
        return (text, _pille_ampelton("cloud_total", [v for v, _ in vals_ts], ampel=ampel))

    if metric_id == "cloud_low":
        vals = [dp.cloud_low_pct for dp in all_dps if dp.cloud_low_pct is not None]
        if not vals:
            return None
        return (_range_pill(t("mail.pille.tiefe_wolken", lang), "%",
                            int(min(vals)), int(max(vals))),
                _pille_ampelton("cloud_low", vals, ampel=ampel))

    if metric_id == "snowfall_limit":
        # Issue #2799 S7b2b: nur bewertet; Werte <= 0 sind "kein Wert" (Entscheid 4).
        if not faerbt_an("pille", metric_id):
            return None
        vals_ts = [(dp.snowfall_limit_m, dp.ts) for dp in all_dps
                   if dp.snowfall_limit_m is not None and dp.snowfall_limit_m > 0]
        return _pille_bezug(metric_id, vals_ts, tz=tz, lang=lang, ampel=ampel)

    if metric_id == "freezing_level":
        # AC-9: "0°-Linie 2.310–2.550 m · Max 15:00" — Tausenderpunkt
        vals_ts = [(dp.freezing_level_m, dp.ts) for dp in all_dps
                   if dp.freezing_level_m is not None]
        if not vals_ts:
            return None
        if faerbt_an("pille", metric_id):  # Issue #2799 S7b2b: relativ (E2)
            return _pille_bezug(metric_id, vals_ts, tz=tz, lang=lang, ampel=ampel)
        min_v = int(min(v for v, _ in vals_ts))
        max_v = int(max(v for v, _ in vals_ts))
        max_ts = max(vals_ts, key=lambda x: x[0])[1]
        max_hh = local_hour(max_ts, tz)
        wert = (_fmt_thousands(min_v) if min_v == max_v
                else f"{_fmt_thousands(min_v)}–{_fmt_thousands(max_v)}")
        text = t("mail.pille.nullgradlinie", lang, wert=wert, zeit=f"{max_hh:02d}:00")
        return (text, _PILL_NEUTRAL_TONE)

    if metric_id == "dewpoint":
        # AC-12: "Taupunkt min 5.8°C (08:00)"
        vals_ts = [(dp.dewpoint_c, dp.ts) for dp in all_dps
                   if dp.dewpoint_c is not None]
        if not vals_ts:
            return None
        min_val, min_ts = min(vals_ts, key=lambda x: x[0])
        min_hh = local_hour(min_ts, tz)
        return (t("mail.pille.taupunkt", lang, wert=f"{min_val:.1f}",
                  zeit=f"{min_hh:02d}:00"),
                _pille_ampelton("dewpoint", [v for v, _ in vals_ts], ampel=ampel))

    if metric_id == "uv_index":
        # AC-11: "UV max 2.4 (14:00)"
        vals_ts = [(dp.uv_index, dp.ts) for dp in all_dps
                   if dp.uv_index is not None]
        if not vals_ts:
            return None
        max_val, max_ts = max(vals_ts, key=lambda x: x[0])
        max_hh = local_hour(max_ts, tz)
        # Fix #1801 S2 AC-6: Katalog fuehrt fuer UV Schwellen (3/6/8) -- der
        # Chip wertet sie jetzt aus statt fest neutral zu bleiben. Wie bei
        # jeder anderen Schwellen-Metrik (Wind, Regen, Temperatur ueber
        # _extreme_ampel_tone) ist Gruen selbst eine Ampelfarbe: unterhalb
        # der ersten Schwelle zeigt der Chip "ampel_green", nicht neutral
        # (F001-Fix, #1801-Adversary).
        from output.metric_format import severity_for
        _level = severity_for("uv_index", max_val, ampel=ampel)
        tone = f"ampel_{_level}" if _level else _PILL_NEUTRAL_TONE
        return (f"UV max {max_val:.1f} ({max_hh:02d}:00)", tone)

    if metric_id == "sunshine":
        from services.weather_metrics import WeatherMetricsService
        from output.metric_format import format_value
        total = WeatherMetricsService.calculate_sunny_hours(all_dps)
        if not all_dps or total == 0:
            return None
        return (t("mail.pille.sonne", lang,
                  wert=format_value('sunshine', total, style='bare')),
                _pille_ampelton("sunshine", [total], ampel=ampel))

    # ---- Klasse 1 — Ereignis-Metriken (mit Uhrzeit, Ampel-gefaerbt) ----
    if metric_id in ("wind", "gust"):
        # AC-3: ohne Schwelle: "Wind max X km/h (HH:00)"
        # AC-4: mit Schwelle:  "Wind >thr km/h ab HH:00 · max X (HH:00)"
        field = "wind10m_kmh" if metric_id == "wind" else "gust_kmh"
        label = get_metric(metric_id).label(lang)
        vals = [(getattr(dp, field, None), dp.ts) for dp in all_dps]
        vals = [(v, ts) for v, ts in vals if v is not None]
        if not vals:
            return None
        peak_val = max(v for v, _ in vals)
        tone = ampel_stage_tone(peak_val, schwellen_aus_ampel(ampel, metric_id))
        # Fix-Loop 2 (F002): Text und Ton folgen der ausloesenden Seite --
        # untere Grenze ("<8 km/h", "min"), Spitze und Ton aus dem schlimmsten
        # hervorgehobenen Wert; Beginn und Spitze wie SMS ``W6@9(3@12)``.
        fw = _first_and_worst(vals, metric_id, ampel=ampel, tz=tz)
        if fw is not None:
            first_hh, wv, w_hh, seite = fw
            thr = _mention_threshold(metric_id, ampel=ampel, seite=seite)
            schluessel = "mail.pille.wind_ereignis" + ("_unten" if seite == "unten" else "")
            text = t(schluessel, lang, label=label, schwelle=int(thr),
                     ab=f"{first_hh:02d}:00", spitze=int(wv), um=f"{w_hh:02d}:00")
            return (text, ampel_stage_tone(wv, schwellen_aus_ampel(ampel, metric_id)))
        # Issue #1331 F001: Keine Schwellenueberschreitung entspricht SMS "-";
        # bei Ziel-Datenluecke keine positive Entwarnung vortaeuschen.
        if has_gap:
            return (f"{label} ?", "ampel_yellow")
        # Keine Schwellenüberschreitung: max-Form mit Uhrzeit
        peak_ts = max(vals, key=lambda x: (x[0], -x[1].timestamp()))[1]
        peak_hh = local_hour(peak_ts, tz)
        return (f"{label} max {int(peak_val)} km/h ({peak_hh:02d}:00)", tone)

    if metric_id == "precipitation":
        # AC-5: "Regen ab HH:00 · X mm" (kein 'gesamt, Spitze')
        vals = [(dp.precip_1h_mm or 0.0, dp.ts) for dp in all_dps]
        if not vals:
            return None
        total = sum(v for v, _ in vals)
        peak_val = max(v for v, _ in vals)
        tone = ampel_stage_tone(peak_val, schwellen_aus_ampel(ampel, "precipitation"))
        fp = _first_and_peak(vals, _erwaehnt("precipitation", ampel=ampel), tz=tz)
        if fp is not None:
            first_hh, _pv, _pk_hh = fp
            total_str = f"{total:.1f}".rstrip("0").rstrip(".")
            return (t("mail.pille.regen_ab", lang, ab=f"{first_hh:02d}:00",
                      summe=total_str), tone)
        # Issue #1331 F001: Keine Schwellenueberschreitung entspricht SMS "-";
        # bei Ziel-Datenluecke keine positive Entwarnung vortaeuschen.
        if has_gap:
            return (t("mail.pille.regen_unbekannt", lang), "ampel_yellow")
        if round(total, 1) > 0:
            total_str = f"{total:.1f}".rstrip("0").rstrip(".")
            return (t("mail.pille.regen_gesamt", lang, summe=total_str), tone)
        return (t("mail.pille.kein_regen", lang), tone)

    if metric_id == "rain_probability":
        # AC-6: Label "Regen-W.", Format ">thr% ab HH:00 · max X% (HH:00)"
        vals = [(float(dp.pop_pct), dp.ts) for dp in all_dps
                if dp.pop_pct is not None]
        if not vals:
            return None
        thr = _mention_threshold("rain_probability", ampel=ampel, seite="oben")
        peak_val = max(v for v, _ in vals)
        tone = ampel_stage_tone(peak_val, schwellen_aus_ampel(ampel, "rain_probability"))
        fp = _first_and_peak(vals, _erwaehnt("rain_probability", ampel=ampel), tz=tz)
        if fp is not None and thr is not None:
            first_hh, pv, peak_hh = fp
            text = t("mail.pille.regenw_ereignis", lang, schwelle=int(thr),
                     ab=f"{first_hh:02d}:00", spitze=int(pv), um=f"{peak_hh:02d}:00")
            return (text, tone)
        # Issue #1331 F001: Keine Schwellenueberschreitung entspricht SMS "-";
        # bei Ziel-Datenluecke keine positive Entwarnung vortaeuschen.
        if has_gap:
            return (t("mail.pille.regenw_unbekannt", lang), "ampel_yellow")
        # Kein Schwellenüberschreitung: max-Form
        peak_ts = max(vals, key=lambda x: (x[0], -x[1].timestamp()))[1]
        max_hh = local_hour(peak_ts, tz)
        return (t("mail.pille.regenw_max", lang, spitze=int(peak_val),
                  um=f"{max_hh:02d}:00"), tone)

    if metric_id == "thunder":
        max_lvl = ThunderLevel.NONE
        first_thunder_ts = None
        peak_ts = None
        peak_dp = None
        # Issue #2792 S1c-4b (§5 Punkt 9): Gewitter ist ordinal, erwaehnt
        # wird ab „leicht" (gelb oder schlechter, P2) -- dasselbe Praedikat
        # wie die Kurzkanaele; `sms_threshold`/`DEFAULTS` wirken nicht mehr.
        from app.ampel import gewitter_gelb_oder_schlechter
        for dp in all_dps:
            lvl = dp.thunder_level
            if lvl is None:
                continue
            if gewitter_gelb_oder_schlechter(lvl) and first_thunder_ts is None:
                first_thunder_ts = dp.ts
            if thunder_ordinal(lvl) > thunder_ordinal(max_lvl):
                max_lvl = lvl
                peak_ts = dp.ts
                peak_dp = dp
        # Issue #1475 S5a: Hagel ist ein eigenes, rein deskriptives Kennzeichen
        # NEBEN der Gewitterstufe (nie ein Bestandteil davon, Spec AC-3). Der
        # Zusatz erscheint nur bei "ja"; bei "unbekannt"/"nein" bleibt der Text
        # zeichengleich zum bisherigen Stand (kein Rauschen, Spec AC-5).
        # Call-time-Import auf den EINEN geteilten Textbaustein (#1481 DRY) --
        # denselben, den `_fmt_gewitter()` nutzt.
        from output.metric_format import (
            format_hail_note, hail_priority, thunder_signal_label,
            union_of_max_carriers,
        )
        _hail_note = format_hail_note(
            hail_priority([getattr(dp, "hail_flag", None) for dp in all_dps]),
            lang=lang,
        )
        _hail_suffix = f" · {_hail_note}" if _hail_note else ""
        # Issue #1680 S3 (Spec D1): die tragende(n) Zutat(en) DERSELBEN
        # Tagesfenster-Liste, aus der oben `max_lvl` entstand -- Stufe und
        # Herkunft aus EINER Rechnung, ohne zweiten Datenzugriff (AC-8). Der
        # geteilte Helfer statt einer weiteren Eigenimplementierung derselben
        # Vereinigungsregel (#1480); er garantiert selbst, dass die Stufe
        # `NONE` auf `None` fuehrt ("kein Gewitter" hat keine Herkunft).
        # KANAL (PO-Entscheidung, aktiv abgewaehlt -- kein vergessener
        # Anschluss): die Pille erreicht ausschliesslich E-Mail
        # (`plain.py:205`, `html.py:1432`, `compact.py:176`). SMS und
        # Premium-SMS bauen ihren Text ueber `SMSTripFormatter`
        # (`trip_report.py:441`) und sehen diese Zeichen nie; der Rueckfall
        # `sms_text or email_plain` (`notification_service.py:428`/`446`)
        # bleibt der einzige theoretische Weg und ist per AC-13 bewacht.
        _traeger = union_of_max_carriers(
            [(dp.thunder_level, getattr(dp, "thunder_level_signals", None))
             for dp in all_dps]
        )
        _herkunft = ", ".join(thunder_signal_label(n) for n in _traeger or [])
        _origin_suffix = f" · {_herkunft}" if _herkunft else ""
        if first_thunder_ts is not None:
            first_hh = local_hour(first_thunder_ts, tz)
            peak_hh = local_hour(peak_ts or first_thunder_ts, tz)
            # Fix #1801 S2 AC-5: Ton aus derselben SSoT wie die Stundentabelle
            # (thunder_ampel_band), nicht mehr fest "ampel_red" -- max_lvl ist
            # hier bereits die hoechste Stufe der Stunden.
            _band = _thunder_band(max_lvl, ampel=ampel)
            _tone = f"ampel_{_band}" if _band else "ampel_red"
            # Issue #1493: die Stufe steckte bisher ausschliesslich im
            # Ampelton -- im Klartext, wo Farbe nicht ankommt, war sie damit
            # unsichtbar. Das Wort kommt aus THUNDER_LABEL_DE (SSoT, #1480),
            # nicht aus einer lokalen Wortliste.
            from app.thunder_scale import thunder_label
            _stufe = thunder_label(max_lvl, lang=lang)
            # Issue #2176: bei LOW steht statt der Gewitteransage die
            # Luftmassen-Aussage aus der geteilten Quelle -- herkunftsabhaengig
            # ueber DIESELBE `_traeger`-Liste, die unten den ·-Zusatz speist.
            # Form "lang" mit dem CAPE-Wert DER Spitzenstunde: diese Pille ist
            # der real verdrahtete E-Mail-Highlight-Pfad, an dem AC-2 den
            # Zahlenwert verlangt.
            if max_lvl == ThunderLevel.LOW:
                from output.metric_format import thunder_low_statement_sentence
                _kopf = thunder_low_statement_sentence(
                    "lang", _traeger, cape_jkg=peak_dp.cape_jkg,
                )
            else:
                _kopf = t("mail.pille.gewitter_stufe", lang, stufe=_stufe)
            _satz = t("mail.pille.gewitter_ab", lang, kopf=_kopf,
                      ab=f"{first_hh:02d}:00", um=f"{peak_hh:02d}:00")
            return (f"{_satz}{_origin_suffix}{_hail_suffix}", _tone)
        # Issue #1331: Ziel-Datenluecke (Ankunft->19 Uhr unbeobachtet) darf
        # keine positive Entwarnung "kein Gewitter" vortaeuschen.
        if has_gap:
            return (t("mail.pille.gewitter_unbekannt", lang) + _hail_suffix, "ampel_yellow")
        return (t("mail.pille.kein_gewitter", lang) + _hail_suffix, "ampel_green")

    if metric_id == "visibility":
        # AC-8: gut → "Sicht min X km (HH:00)" statt "gute Sicht"
        # Schlecht: "Sicht <thr km ab HH:00 · min X km (HH:00)"
        vals = [(float(dp.visibility_m), dp.ts) for dp in all_dps
                if dp.visibility_m is not None]
        if not vals:
            return None
        # Issue #2792 S1c-4b (§5 Punkt 5): Sicht aus der Ampel (untere Seite)
        # statt des festen 2-km-Literals; erwaehnt wird ab gelb.
        thr_m = _mention_threshold("visibility", ampel=ampel, seite="unten")
        min_v, min_ts_raw = min(vals, key=lambda x: x[0])
        min_km = min_v / 1000.0
        min_hh = local_hour(min_ts_raw, tz)
        _ist = _erwaehnt("visibility", ampel=ampel)
        below = [(v, ts) for v, ts in vals if _ist(v)]
        if below and thr_m is not None:
            thr_km = thr_m / 1000.0
            first_ts = min(below, key=lambda x: x[1])[1]
            first_hh = local_hour(first_ts, tz)
            tone = ampel_stage_tone(min_v, schwellen_aus_ampel(ampel, "visibility"))
            return (t("mail.pille.sicht_ereignis", lang, schwelle=f"{thr_km:.0f}",
                      ab=f"{first_hh:02d}:00", wert=f"{min_km:.1f}",
                      um=f"{min_hh:02d}:00"), tone)
        return (t("mail.pille.sicht_min", lang, wert=f"{min_km:.1f}",
                  um=f"{min_hh:02d}:00"), "ampel_green")

    if metric_id == "humidity":
        # AC-10: unter Schwelle → "Feuchte X–Y% · Max HH:00" statt "Luft trocken"
        # über Schwelle: "Feuchte >thr% ab HH:00 · max X% (HH:00)"
        vals = [(float(dp.humidity_pct), dp.ts) for dp in all_dps
                if dp.humidity_pct is not None]
        if not vals:
            return None
        thr = LUFTFEUCHTE_ERWAEHNUNG_AB_PCT
        peak_val = max(v for v, _ in vals)
        fp = _first_and_peak(vals, lambda v: v >= thr, tz=tz)
        # Fix #1801 S2 AC-7: humidity fuehrt im Katalog KEINE display_thresholds
        # -- der Chip bleibt deshalb IMMER neutral, unabhaengig vom Wert (Regel:
        # Schwellen vorhanden -> Ampelfarbe, sonst neutral), analog Wolken/
        # 0°-Linie/Taupunkt/Sonne.
        if fp is not None:
            first_hh, pv, peak_hh = fp
            text = t("mail.pille.feuchte_ereignis", lang, schwelle=int(thr),
                     ab=f"{first_hh:02d}:00", spitze=int(pv), um=f"{peak_hh:02d}:00")
            return (text, _PILL_NEUTRAL_TONE)
        # Unter Schwelle: Bereich + Uhrzeit des Maximums
        min_v = min(v for v, _ in vals)
        max_ts = max(vals, key=lambda x: x[0])[1]
        max_hh = local_hour(max_ts, tz)
        return (t("mail.pille.feuchte_bereich", lang, min=f"{min_v:.0f}",
                  max=f"{peak_val:.0f}", um=f"{max_hh:02d}:00"), _PILL_NEUTRAL_TONE)

    return None


def build_metrics_summary_pills(
    segments: list,
    metric_ids: list[str],
    sms_mention_thresholds: dict,
    *,
    tz: "ZoneInfo",
    night_weather: Optional[NormalizedTimeseries] = None,
    has_gap: bool = False,
    day_window_start_hour: int = DAY_WINDOW_START_HOUR,
    day_window_end_hour: int = DAY_WINDOW_END_HOUR,
    lang: Lang = "de",
    ampel: dict,
    report_type: Optional[str] = None,
) -> list[tuple[str, str]]:
    """Issue #664/#795: Build one (text, tone) pill per metric from segment data.

    ``report_type`` (Issue #2799 S7a3b): nur bei ``"evening"`` entsteht die
    Nacht-Pille (``temperature_night``); ``None``/morgens nie.

    ``ampel`` (Issue #2792 S1c-1): aufgeloestes Ampel-Objekt fuer die Toenung.

    metric_ids: list of metric IDs to render (from display_config, E-Mail enabled).
        Issue #1703 S7: die REIHENFOLGE dieser Liste ist die Ausgabereihenfolge
        der Pillen (Nutzer-Reihenfolge aus dem Kanal-Layout). Bis #1703 S7 galt
        „Katalog-Reihenfolge, nicht Eingabereihenfolge" (Spec
        ``email_metrics_summary_664.md:88``, 2026-06-08) -- **#664 → abgeloest
        durch #1703 S7**. Die alte Wahl war unter ihren Bedingungen richtig:
        im Juni 2026 gab es keine nutzergesetzte Metrik-Reihenfolge, die
        Kanal-Layouts kamen erst mit #1575/#1677 (Trip) bzw. #1335/#1359
        (Compare). Die „Eingabereihenfolge" war die zufaellige Folge der
        Config-Eintraege und trug keine Absicht; Katalogordnung war die
        stabilere Wahl. Seit die Eingabe eine Nutzerabsicht traegt, verwirft
        die Katalogordnung sie.
    sms_mention_thresholds: ohne Wirkung seit Issue #2792 S1c-4b (E1) --
        erwaehnt wird nach dem Praedikat „gelb oder schlechter" der Ampel.
    tz: local timezone for hour formatting.
    night_weather: Issue #1317 / Epic #1319 — Rohdaten Ankunft→06:00 am Ziel;
        None = fail-soft, reine Segment-Fensterung (AC-9). Seit #3091 decken
        ALLE Pillen (auch Temperatur, gefuehlte Temperatur, Wolken, Feuchte)
        dasselbe Tagesfenster ab wie SMS/Kurzzusammenfassung/Telegram
        (ADR-0035, ADR-0095); die Gehzeit-Aufteilung #1317/#1417 ist abgeloest.
    has_gap: Issue #1331/#1334 F002 — vom Aufrufer bereits per
        ``notification_service.compute_has_gap()`` (aus
        ``day_window.build_day_window_points()``) ermittelte
        Ziel-Datenluecke. Wird HIER NICHT selbst aus ``night_weather``
        berechnet: direkte Aufrufer ohne
        ``night_weather`` (z.B. Bestandstests mit vollstaendigen Segment-
        Daten) sollen keine Luecke unterstellt bekommen, nur weil sie den
        Nacht-Parameter nicht mitgeben. Default False = keine Luecke.
    (Issue #1728 Scheibe 1, DEC-5: der frühere Parameter
        ``metric_aggregations`` (#1357) ist ENTFERNT — die Kachel zeigt
        unbedingt die Spanne und liest ``MetricConfig.aggregations`` nicht
        mehr. Bewusst entfernt statt still ignoriert: ein Aufrufer, der die
        Wahl noch mitgibt, soll scheitern, nicht schweigend wirkungslos sein.)
    Returns list of (text, tone) tuples in ``metric_ids`` order (Issue #1703 S7;
    zuvor: Katalog-Reihenfolge). Groessen ohne Eintrag in
    ``_PILL_CATALOG_ORDER`` erzeugen unveraendert keine Pille.
    """
    from output.renderers.day_window import build_day_window_points
    # Issue #3091 (loest #1317-Nachtrag/#1417 ab): ALLE Pillen lesen das
    # Tagesfenster -- dieselbe Punktliste wie SMS, Telegram und
    # Kurzzusammenfassung. Keine Gehzeit-Aufteilung mehr (ADR-0035/0095).
    window_dps = build_day_window_points(
        segments, night_weather, tz,
        start_hour=day_window_start_hour, end_hour=day_window_end_hour,
    )

    # Issue #1703 Scheibe 7 (AC-S7-6): in der UEBERGEBENEN Reihenfolge rendern.
    # Bis dahin wurde ``metric_ids`` hier zu ``set(metric_ids)`` kollabiert und
    # stattdessen ``_PILL_CATALOG_ORDER`` iteriert. ``_PILL_CATALOG_ORDER``
    # bleibt WEISSE LISTE (welche Groessen ueberhaupt eine Pille haben), gibt
    # aber nicht mehr die Ordnung vor. ``seen`` haelt die Entdopplung, die
    # bisher ``set()`` nebenbei erledigt hat -- ``resolve_trip_active_metrics()``
    # dedupliziert nicht.
    pill_ids = set(_PILL_CATALOG_ORDER)
    seen: set[str] = set()
    pills = []
    for mid in metric_ids:
        if mid not in pill_ids or mid in seen:
            continue
        seen.add(mid)
        nachtfenster = _NACHTFENSTER_PILLEN.get(mid)
        if nachtfenster is not None:
            pill = nachtfenster(segments, night_weather, tz=tz, lang=lang,
                                ampel=ampel, report_type=report_type)
        else:
            pill = _pill_for_metric(mid, sms_mention_thresholds, window_dps, tz=tz,
                                    has_gap=has_gap, lang=lang, ampel=ampel)
        if pill is not None:
            pills.append(pill)
    return pills


# Issue #2799 S7b2a: Anzeigewert relativ zur Bezugshoehe (E2), Etappe und Ort.
_BEZUG_KONTEXT = {"etappe": "hoechste", "ort": "ortshoehe"}


def fmt_bezug_wert(wert_m: float, bezug_m: float, kontext: str, lang: Lang) -> str:
    """„+250 m über höchster Stelle (2650 m)"; Minus als U+2212, ``+0`` bei Gleichstand."""
    rel = round(wert_m - bezug_m)
    richtung = "ueber" if rel >= 0 else "unter"
    vorzeichen = "+" if rel >= 0 else "\u2212"
    key = f"geteilt.bezug.{richtung}_{_BEZUG_KONTEXT[kontext]}"
    return t(key, lang, rel=f"{vorzeichen}{abs(rel)}", abs=round(wert_m))


def fmt_bezug_hinweis(lang: Lang) -> str:
    """Hinweis, wenn keine Bezugshoehe bekannt ist (E2)."""
    return t("geteilt.bezug.keine_hoehe", lang)
