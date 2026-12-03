"""
SMS trip formatter — Adapter (β3 Channel-Renderer-Split).

SPEC: docs/specs/modules/output_channel_renderers.md §A3 (Adapter)
WIRE: docs/specs/modules/sms_format.md v2.0 §2/§3 (POSITIONAL)

Adapter-Vertrag (§A3):
  SMSTripFormatter bleibt importierbar, format_sms() delegiert intern an
  render_sms() (TokenLine-Pipeline). Output ist v2.0 (N12 D18 ..., Stage-
  Prefix '{Name} ', ohne Doppelpunkt seit #3174), kein Legacy 'E1:T12/18 | E2:...' mehr.

Domain-Logik (RiskEngine, Risk-Labels) bleibt für format_alert_sms() und
_detect_risk() erhalten (§A4 - Alert-Pfad nicht migriert in β3).
"""
from __future__ import annotations

import re
from dataclasses import replace
from typing import TYPE_CHECKING, Optional
from zoneinfo import ZoneInfo

from app.metric_catalog import (
    SMS_MULTI_SYMBOLS_BY_METRIC,  # noqa: F401  Re-Export, s. #1719 S4 unten
    SMS_FORMAT_MODE_METRIC_IDS, SMS_NULLFORM_METRIC_IDS, SMS_SYMBOL_BY_METRIC,
)
from app.models import (
    ExposedSection, NormalizedTimeseries, PrecipType, RiskLevel, RiskType,
    SegmentWeatherData,
)
from services.risk_engine import RiskEngine
from services.weather_metrics import WeatherMetricsService
from utils.ascii_fold import fold_ascii
from utils.timezone import local_fmt, local_hour
from output.metric_format import hail_priority, messwerte, thunder_label_value
from output.renderers.alert.official_alerts import official_alerts_to_sms_entries
from output.renderers.day_window import (
    DAY_WINDOW_END_HOUR, DAY_WINDOW_START_HOUR, build_day_window_points,
    hiking_field_min_max_ts,
    night_temp_min_c, night_wind_chill_min_c,
)
from output.tokens.builder import KM_RANGE_RE, build_token_line
from output.tokens.render import render_line
from output.tokens.dto import (
    DailyForecast, HourlyValue, MetricSpec, NormalizedForecast,
)

_ETAPPE_RE = re.compile(r'^Etappe\s+(\d+)', re.IGNORECASE)


def _sms_stage_prefix(name: str) -> str:
    """'Etappe N: subtitle' -> 'E{N}' for compact SMS prefix."""
    m = _ETAPPE_RE.match(name or "")
    if m:
        return f"E{m.group(1)}"
    folded = fold_ascii(name or "Etappe")
    if KM_RANGE_RE.search(folded):
        # #3184: km-Bereich ungekuerzt lassen; _sanitize_stage_name kuerzt den Namensteil.
        return folded.rstrip(":")
    return folded[:10].rstrip(":")

if TYPE_CHECKING:
    from app.models import WeatherChange

# Issue #1719 S4: die Kürzel-Tabellen sind in den Katalog gewandert
# (`app/metric_catalog.py`, Abschnitt "Kurzform-Kürzel"). Grund: seit S4 leitet
# der Katalog `compact_label` (Telegram) aus ihnen ab — ein Import in dieser
# Richtung wäre zirkulär. Fachlich unverändert; hier re-exportiert, damit alle
# bestehenden Importstellen (trip_report.py, validator_render_service.py,
# api/routers/config.py, Tests) weiter aus `sms_trip` lesen können.
def build_extended_metric_specs(
    active_metric_ids: set[str],
    position_by_metric: Optional[dict[str, int]] = None,
    format_by_metric: Optional[dict[str, str]] = None,
) -> list[MetricSpec]:
    """#1660 B Fix-Loop: MetricSpecs fuer die 14 erweiterten Metriken in BEIDEN
    Faellen (Muster #1410, wie schon SMS_MULTI_SYMBOLS_BY_METRIC unten fuer
    die Temperatur-Trios) -- nur so erreicht die Null-Form (§9 der Spec) den
    Produktionspfad. Root-Cause des Fix-Loop-Bugs: trip_report.py fuehrte die
    14 bisher ausschliesslich in der disabled-only-Schleife (Bug #944), eine
    aktive Metrik ohne Daten bekam dadurch NIE eine Spec und builder.py's
    `if spec is None and not samples: continue`-Gate liess sie komplett
    entfallen statt '{symbol}-' zu rendern.

    Issue #1677 DEC-2: ``position_by_metric`` ist additiv (Default None ->
    leeres Dict, jedes Symbol bekommt ``position=None``, byte-identisch zum
    Vorzustand). Der Aufrufer (trip_report.py) uebergibt nur dann Werte,
    wenn eine SMS-spezifische Kaskadenebene aktiv ist (Aktivierungs-Gate)."""
    position_by_metric = position_by_metric or {}
    return [
        MetricSpec(
            symbol=SMS_SYMBOL_BY_METRIC[metric_id],
            enabled=metric_id in active_metric_ids,
            position=position_by_metric.get(metric_id),
            **sms_format_fields(metric_id, format_by_metric),
        )
        for metric_id in SMS_NULLFORM_METRIC_IDS
    ]


def sms_format_fields(
    metric_id: str, format_by_metric: Optional[dict[str, str]],
) -> dict:
    """Issue #2422 S6 (B2): ``format_mode``/``use_friendly_format`` einer
    MetricSpec -- NUR fuer Groessen mit SMS-Einfachform
    (``SMS_FORMAT_MODE_METRIC_IDS``); alle anderen haben in der SMS eine Form.
    ``format_by_metric`` = ``{metric_id: aufgeloester Modus}`` (je Metrik)."""
    mode = (format_by_metric or {}).get(metric_id)
    if mode is None or metric_id not in SMS_FORMAT_MODE_METRIC_IDS:
        return {}
    return {"format_mode": mode, "use_friendly_format": mode in ("symbol", "scale")}


def sms_rows_to_maps(rows) -> tuple[set[str], dict[str, int], dict[str, str]]:
    """Issue #3099 (ADR-0121): SMS-Zeilen des Resolvers -> Abbildungen fuer die
    SMS-Specs. ``ids`` = ``enabled``-Zeilen; ``position_by_metric`` = Index in der
    Resolver-Folge; ``format_by_metric`` nur fuer ``SMS_FORMAT_MODE_METRIC_IDS``
    ueber ``_resolve_format_mode`` (``format=None`` = Katalog-Standard, nie Roh)."""
    from app.loader import _resolve_format_mode

    rows = tuple(rows or ())
    ids = {r.metric_id for r in rows if r.enabled}
    position_by_metric = {r.metric_id: i for i, r in enumerate(rows)}
    format_by_metric = {
        r.metric_id: _resolve_format_mode(
            {} if r.format is None else {"format_mode": r.format}, r.metric_id)
        for r in rows if r.metric_id in SMS_FORMAT_MODE_METRIC_IDS
    }
    return ids, position_by_metric, format_by_metric


# RiskType → SMS risk label (German, ultra-compact). Used by format_alert_sms.
_SMS_RISK_LABELS: dict[tuple[RiskType, RiskLevel], str] = {
    (RiskType.THUNDERSTORM, RiskLevel.HIGH): "Gewitter",
    (RiskType.THUNDERSTORM, RiskLevel.MODERATE): "Gewitter",
    # Issue #1474 (AC-12): deutsches Wort statt generischem englischen
    # Fallback ("Thunderstorm").
    # Issue #2176: KEINE Gewitteransage mehr -- "leicht" misst eine Luftmasse.
    # Der EINZIGE Ort, an dem SMS/Premium-SMS bei LOW wortwoertlich "Gewitter"
    # sagte (der `TH:L`-Token spricht das Wort nie aus). Das Stufenwort bleibt
    # stehen: es ist der einzige SMS-Text mit Stufenwort ueberhaupt, ohne es
    # waere #1474 AC-12 fuer diesen Kanal tot (Spec-Dependencies: AC-11 bleibt
    # fuer das Stufenwort gueltig, nur nicht fuer die Ereignisaussage).
    (RiskType.THUNDERSTORM, RiskLevel.LOW): "Luftmasse leicht",
    (RiskType.WIND, RiskLevel.HIGH): "Sturm",
    (RiskType.WIND, RiskLevel.MODERATE): "Wind",
    (RiskType.RAIN, RiskLevel.HIGH): "Regen",
    (RiskType.RAIN, RiskLevel.MODERATE): "Regen",
    (RiskType.WIND_CHILL, RiskLevel.HIGH): "Kaelte",
    (RiskType.POOR_VISIBILITY, RiskLevel.HIGH): "Nebel",
    (RiskType.WIND_EXPOSITION, RiskLevel.HIGH): "GratSturm",
    (RiskType.WIND_EXPOSITION, RiskLevel.MODERATE): "GratWind",
}


def _official_alert_entries(
    segments: list[SegmentWeatherData], tz: ZoneInfo,
    min_level: Optional[int] = None,
) -> tuple[tuple[str, str, Optional[int]], ...]:
    """Issue #1318/#1332: duenner Wrapper -- Segmente zu einer flachen
    Alert-Liste zusammenfassen, dann den geteilten Kern
    `official_alerts_to_sms_entries()` aufrufen (kein zweiter Katalog, keine
    duplizierte Filterlogik). Compare-SMS (`comparison.py::render_compare_sms`)
    ruft denselben Kern mit `LocationResult.official_alerts` auf.

    Issue #1461 S3b-2a: `min_level=None` (kein Aufrufer hat eine Trip-
    Kanal-Schwelle uebergeben) faellt auf den Trip-Startwert 'gering' (Stufe
    2) zurueck -- NICHT auf `MIN_SMS_LEVEL` (Stufe 3), das bliebe nur der
    Ortsvergleich (unveraendert, S3b-2b)."""
    import services.alert_urgency as alert_urgency

    if min_level is None:
        min_level = alert_urgency.min_official_level_for_threshold("LOW")
    alerts = [
        alert
        for seg in segments
        for alert in (getattr(seg, "official_alerts", None) or [])
    ]
    return official_alerts_to_sms_entries(alerts, tz, min_level=min_level)


# Issue #1660 Scheibe B, Klasse (c): 8-Sektor-Kompass (Sektorbreite 45deg,
# zentriert auf den Sektor-Namen) und Niederschlagsart-Rang. Eigene, kleine
# Ableitungen statt eines Imports der NormalizedTimeseries-gebundenen
# WeatherMetricsService._compute_precip_type() (DEC-2c/Spec §3).
_COMPASS_SECTORS = ["N", "NO", "O", "SO", "S", "SW", "W", "NW"]

_PRECIP_TYPE_SEVERITY = {
    PrecipType.RAIN: 0,
    PrecipType.MIXED: 1,
    PrecipType.SNOW: 2,
    PrecipType.FREEZING_RAIN: 3,
}
_PRECIP_TYPE_CODE = {
    PrecipType.RAIN: "R",
    PrecipType.MIXED: "M",
    PrecipType.SNOW: "S",
    PrecipType.FREEZING_RAIN: "G",
}


def _sector_for_degrees(deg: float) -> str:
    idx = int(((deg % 360) + 22.5) // 45) % 8
    return _COMPASS_SECTORS[idx]


def _dominant_wind_sector(samples: list[tuple[int, float, float]]) -> Optional[str]:
    """``samples``: (Stunde, Windrichtung Grad, Windgeschwindigkeit km/h).
    Haeufigster 8-Sektor; bei Gleichstand entscheidet der Sektor zur Stunde
    des Wind-Peaks (DEC-2c)."""
    if not samples:
        return None
    from collections import Counter
    sectors = [(_sector_for_degrees(deg), hour, speed) for hour, deg, speed in samples]
    counts = Counter(s for s, _, _ in sectors)
    max_count = max(counts.values())
    winners = {s for s, c in counts.items() if c == max_count}
    if len(winners) == 1:
        return next(iter(winners))
    peak = max(sectors, key=lambda t: (t[2], t[1]))
    return peak[0]


def _dominant_precip_type_code(types: list[PrecipType]) -> Optional[str]:
    """Schwerster Typ nach Rang FREEZING_RAIN > SNOW > MIXED > RAIN, bei
    Gleichstand nach Haeufigkeit (DEC-2c)."""
    if not types:
        return None
    from collections import Counter
    counts = Counter(types)
    winner = max(counts, key=lambda t: (counts[t], _PRECIP_TYPE_SEVERITY.get(t, 0)))
    return _PRECIP_TYPE_CODE.get(winner)


def _segments_to_normalized_forecast(
    segments: list[SegmentWeatherData],
    *,
    tz: ZoneInfo,
    night_weather: Optional[NormalizedTimeseries] = None,
    has_gap: bool = False,
    day_window_start_hour: int = DAY_WINDOW_START_HOUR,
    day_window_end_hour: int = DAY_WINDOW_END_HOUR,
    report_type: str = "evening",
    sms_alert_min_level: Optional[int] = None,
) -> NormalizedForecast:
    """Aggregate trip segments into a single-day NormalizedForecast.

    Pre-β3 the SMS used per-segment min/max; v2.0 uses one Tag-Min (N) /
    Tag-Max (D) for the whole day. We aggregate across all segments.
    Hourly samples are derived from segment aggregates (synthetic peaks
    placed at segment-start-hour) so the render_threshold_peak_value()
    path of the builder produces the right '{val}@{hour}h' tokens.

    Issue #1317 / Epic #1319 Scheibe A: R/PR/W/G/TH-Token kommen aus dem
    geteilten Tagesfenster 04:00-19:00 (``day_window.build_day_window_points``)
    statt nur aus der Wanderzeit — ortsgenau bis zur Ankunft entlang der
    Route, danach am Ziel (``night_weather``).

    ``has_gap`` (Issue #1331/#1334 F008): einziger Berechnungspunkt ist
    ``notification_service.compute_has_gap()`` (aus dem echten Renderer-
    Ergebnis, ``build_day_window_points``) — wird hier 1:1 durchgereicht,
    Dieser Renderer rechnet die Luecke nicht selbst nach.

    Issue #1402: `tz` ist PFLICHTPARAMETER — der einzige Aufrufer
    (`format_sms`) hat selbst schon einen echten `ZoneInfo`-Wert (nie
    ``None``, s. dessen eigener Default).
    Ein has_error-Segment, dessen Stunden im gerenderten Fenster von
    Nachbarsegmenten gedeckt werden, fehlt in ``build_day_window_points``
    NICHT und darf deshalb auch keinen Fehlalarm ausloesen — ein echter
    Ausfall fehlt dort real und wird von ``compute_has_gap`` ohnehin erkannt.
    """
    if not segments:
        raise ValueError("Cannot build forecast: no segments")

    # Issue #3091 (loest #1417 ab): L/D/FL/FD kommen aus dem TAGESFENSTER
    # (day_window.build_day_window_points) -- derselben Punktliste wie R/PR/W/G/TH
    # und wie Mail-Pillen und Telegram-Uebersicht (ADR-0035, ADR-0095). Die
    # Gehzeit-Aufteilung ist abgeloest. Issue #1410 (gefuehlt) verhaelt sich
    # dabei weiterhin exakt wie die gemessene Temperatur (F3).
    _hiking_points = build_day_window_points(
        segments, night_weather, tz,
        start_hour=day_window_start_hour, end_hour=day_window_end_hour,
    )
    # Issue #2792 S1c-4b: mit Stunde des Minimums UND Maximums (`@h` der
    # Temperatur-Token, AC-1); Werte unveraendert wie hiking_field_min_max.
    _temp_extrema = hiking_field_min_max_ts(_hiking_points, "t2m_c")
    _felt_extrema = hiking_field_min_max_ts(_hiking_points, "wind_chill_c")

    def _stunden(extrema) -> tuple[Optional[int], Optional[int]]:
        if extrema is None:
            return None, None
        return local_hour(extrema[2], tz), local_hour(extrema[3], tz)

    temp_min_hour, temp_max_hour = _stunden(_temp_extrema)
    felt_min_hour, felt_max_hour = _stunden(_felt_extrema)

    def _agg(field_min: str, field_max: str) -> tuple[Optional[float], Optional[float]]:
        """Fail-soft: kein Etappenteil mit verwertbarer Zeitreihe (z. B. alle
        has_error, Bug-#398-Rueckfall) -> bisheriges Segment-Aggregat."""
        lows = [getattr(s.aggregated, field_min) for s in segments
                if getattr(s.aggregated, field_min) is not None]
        highs = [getattr(s.aggregated, field_max) for s in segments
                 if getattr(s.aggregated, field_max) is not None]
        return (min(lows) if lows else None), (max(highs) if highs else None)

    if _temp_extrema is not None:
        day_min, day_max = _temp_extrema[0], _temp_extrema[1]
    else:
        day_min, day_max = _agg("temp_min_c", "temp_max_c")
    if _felt_extrema is not None:
        felt_min, felt_max = _felt_extrema[0], _felt_extrema[1]
    else:
        felt_min, felt_max = _agg("wind_chill_min_c", "wind_chill_max_c")
    # Issue #1319 Scheibe D (DEC-1): abends echte Nacht-Tiefsttemperatur am
    # Schlafplatz -- fail-soft auf den Gehzeit-Tiefstwert, wenn night_weather
    # fehlt oder das Nachtfenster keine Punkte liefert (AC-6 dort).
    # Issue #1410: der Nachtwert ueberschreibt `temp_min_c` NICHT mehr in-place
    # (das wuerde K zerstoeren), sondern wohnt in einem eigenen Feld. Analog
    # fuer die gefuehlte Temperatur (F4).
    night_min = None
    night_felt_min = None
    if report_type == "evening":
        night_min = night_temp_min_c(night_weather, segments, tz)
        if night_min is None:
            night_min = day_min
        night_felt_min = night_wind_chill_min_c(night_weather, segments, tz)
        if night_felt_min is None:
            night_felt_min = felt_min

    rain_samples: list[HourlyValue] = []
    wind_samples: list[HourlyValue] = []
    gust_samples: list[HourlyValue] = []
    pop_samples: list[HourlyValue] = []
    thunder_samples: list[HourlyValue] = []
    hail_values: list[Optional[bool]] = []
    # Issue #1660 Scheibe B, Klasse (a): 8 Stunden-Sample-Listen (nur > 0,
    # analog rain/wind/gust — Known Limitations Punkt 8 zu DP).
    humidity_samples: list[HourlyValue] = []
    dewpoint_samples: list[HourlyValue] = []
    cape_samples: list[HourlyValue] = []
    uv_samples: list[HourlyValue] = []
    cloud_total_samples: list[HourlyValue] = []
    cloud_low_samples: list[HourlyValue] = []
    cloud_mid_samples: list[HourlyValue] = []
    cloud_high_samples: list[HourlyValue] = []
    # Klasse (b): OHNE > 0-Filter (DEC-2b) — auch kleine/negative Werte gueltig.
    visibility_samples: list[HourlyValue] = []
    freezing_level_samples: list[HourlyValue] = []
    # Issue #2422 S6 (B1): gefuehlte Temperatur im Tagesfenster, ebenfalls ohne
    # ``> 0``-Filter (Klasse (b), negative Werte sind gueltig).
    wind_chill_samples: list[HourlyValue] = []
    # Klasse (c): Rohdaten fuer die Tageswert-Ableitung nach der Schleife.
    wind_direction_samples: list[tuple[int, float, float]] = []  # (h, deg, speed)
    precip_types: list[PrecipType] = []
    pressure_values: list[float] = []
    window_points: list = []  # fuer WeatherMetricsService.calculate_sunny_hours

    # Bug #925: Stunden-Token aus der ECHTEN Stunden-Zeitreihe (Ortszeit)
    # ableiten — deckungsgleich mit der E-Mail-Tabelle. Onset@h(Peak@h) statt
    # Etappen-Summe @ Etappen-Start. Vorbild: _build_stage_trend.
    for dp in build_day_window_points(
        segments, night_weather, tz=tz,
        start_hour=day_window_start_hour, end_hour=day_window_end_hour,
    ):
        lh = local_hour(dp.ts, tz)
        window_points.append(dp)
        if dp.precip_1h_mm is not None and dp.precip_1h_mm > 0:
            rain_samples.append(HourlyValue(lh, float(dp.precip_1h_mm)))
        if dp.wind10m_kmh is not None and dp.wind10m_kmh > 0:
            wind_samples.append(HourlyValue(lh, float(dp.wind10m_kmh)))
        if dp.gust_kmh is not None and dp.gust_kmh > 0:
            gust_samples.append(HourlyValue(lh, float(dp.gust_kmh)))
        pop = getattr(dp, "pop_pct", None)
        if pop is not None and pop > 0:
            pop_samples.append(HourlyValue(lh, float(pop)))
        # Issue #1275 / ADR-0025: Gewitter aus DERSELBEN gefensterten
        # Zeitreihe wie Regen/Wind/Boeen. Ohne diese Zeile bleibt
        # thunder_hourly leer und `TH:` ist strukturell immer "-".
        th_val = thunder_label_value(dp.thunder_level)
        if th_val > 0:
            thunder_samples.append(HourlyValue(lh, float(th_val)))
        # Issue #1475 S5a: Hagel-Kennzeichen aus DERSELBEN gefensterten
        # Zeitreihe wie die Gewitterstufe -- die ROHEN Werte inkl. `None`
        # ("unbekannt") sammeln, die Prioritaet entscheidet unten.
        hail_values.append(getattr(dp, "hail_flag", None))
        # Issue #1660 Scheibe B: dieselbe gefensterte Zeitreihe speist die 14
        # neuen Metriken (§3 der Spec).
        if dp.humidity_pct is not None and dp.humidity_pct > 0:
            humidity_samples.append(HourlyValue(lh, float(dp.humidity_pct)))
        if dp.dewpoint_c is not None and dp.dewpoint_c > 0:
            dewpoint_samples.append(HourlyValue(lh, float(dp.dewpoint_c)))
        if dp.cape_jkg is not None and dp.cape_jkg > 0:
            cape_samples.append(HourlyValue(lh, float(dp.cape_jkg)))
        if dp.uv_index is not None and dp.uv_index > 0:
            uv_samples.append(HourlyValue(lh, float(dp.uv_index)))
        if dp.cloud_total_pct is not None and dp.cloud_total_pct > 0:
            cloud_total_samples.append(HourlyValue(lh, float(dp.cloud_total_pct)))
        if dp.cloud_low_pct is not None and dp.cloud_low_pct > 0:
            cloud_low_samples.append(HourlyValue(lh, float(dp.cloud_low_pct)))
        if dp.cloud_mid_pct is not None and dp.cloud_mid_pct > 0:
            cloud_mid_samples.append(HourlyValue(lh, float(dp.cloud_mid_pct)))
        if dp.cloud_high_pct is not None and dp.cloud_high_pct > 0:
            cloud_high_samples.append(HourlyValue(lh, float(dp.cloud_high_pct)))
        if dp.visibility_m is not None:
            visibility_samples.append(HourlyValue(lh, float(dp.visibility_m)))
        if dp.freezing_level_m is not None:
            freezing_level_samples.append(HourlyValue(lh, float(dp.freezing_level_m)))
        if dp.wind_chill_c is not None:
            wind_chill_samples.append(HourlyValue(lh, float(dp.wind_chill_c)))
        if dp.wind_direction_deg is not None:
            speed = float(dp.wind10m_kmh) if dp.wind10m_kmh is not None else 0.0
            wind_direction_samples.append((lh, float(dp.wind_direction_deg), speed))
        if dp.precip_type is not None:
            precip_types.append(dp.precip_type)
        if dp.pressure_msl_hpa is not None:
            pressure_values.append(float(dp.pressure_msl_hpa))

    # Fail-soft: Segmente ohne Stunden-Zeitreihe (Provider-Fehler) → Etappen-
    # Aggregat am Etappen-Start als Rückfall (Bug #398-Verhalten). Bleibt
    # unveraendert ausserhalb des Tagesfensters, da diese Segmente auch nicht
    # in build_day_window_points() einfliessen.
    for seg in segments:
        ts = seg.timeseries
        if ts is not None and ts.data:
            continue
        agg = seg.aggregated
        hour = local_hour(seg.segment.start_time, tz)
        if agg.precip_sum_mm is not None and agg.precip_sum_mm > 0:
            rain_samples.append(HourlyValue(hour, float(agg.precip_sum_mm)))
        if agg.wind_max_kmh is not None and agg.wind_max_kmh > 0:
            wind_samples.append(HourlyValue(hour, float(agg.wind_max_kmh)))
        if agg.gust_max_kmh is not None and agg.gust_max_kmh > 0:
            gust_samples.append(HourlyValue(hour, float(agg.gust_max_kmh)))
        if agg.pop_max_pct is not None and agg.pop_max_pct > 0:
            pop_samples.append(HourlyValue(hour, float(agg.pop_max_pct)))
        # Issue #1475 S5a: derselbe Fail-soft-Rueckfall wie oben -- Segmente
        # ohne Stunden-Zeitreihe steuern ihr Etappen-Aggregat bei.
        hail_values.append(getattr(agg, "hail_flag", None))

    # Bug #925 / F002: Grenz-Stunden zwischen aufeinanderfolgenden Etappen
    # (seg1.end_h == seg2.start_h, beide inklusiv) können dieselbe Stunde doppelt
    # liefern. Pro Ortszeit-Stunde nur den Höchstwert behalten — deterministisch
    # und konsistent mit der Peak-/Onset-Logik.
    def _dedup_by_hour(samples: list[HourlyValue]) -> tuple[HourlyValue, ...]:
        best: dict[int, float] = {}
        for s in samples:
            if s.hour not in best or s.value > best[s.hour]:
                best[s.hour] = s.value
        return tuple(HourlyValue(h, best[h]) for h in sorted(best))

    # Issue #1660 Scheibe B, Klasse (b): Dedup behaelt den TIEFSTwert je
    # Stunde (invers zu obigem _dedup_by_hour, DEC-2b).
    def _dedup_by_hour_min(samples: list[HourlyValue]) -> tuple[HourlyValue, ...]:
        best: dict[int, float] = {}
        for s in samples:
            if s.hour not in best or s.value < best[s.hour]:
                best[s.hour] = s.value
        return tuple(HourlyValue(h, best[h]) for h in sorted(best))

    rain_samples_d = _dedup_by_hour(rain_samples)
    wind_samples_d = _dedup_by_hour(wind_samples)
    gust_samples_d = _dedup_by_hour(gust_samples)
    pop_samples_d = _dedup_by_hour(pop_samples)
    thunder_samples_d = _dedup_by_hour(thunder_samples)
    humidity_samples_d = _dedup_by_hour(humidity_samples)
    dewpoint_samples_d = _dedup_by_hour(dewpoint_samples)
    cape_samples_d = _dedup_by_hour(cape_samples)
    uv_samples_d = _dedup_by_hour(uv_samples)
    cloud_total_samples_d = _dedup_by_hour(cloud_total_samples)
    cloud_low_samples_d = _dedup_by_hour(cloud_low_samples)
    cloud_mid_samples_d = _dedup_by_hour(cloud_mid_samples)
    cloud_high_samples_d = _dedup_by_hour(cloud_high_samples)
    visibility_samples_d = _dedup_by_hour_min(visibility_samples)
    freezing_level_samples_d = _dedup_by_hour_min(freezing_level_samples)
    wind_chill_samples_d = _dedup_by_hour_min(wind_chill_samples)
    # Issue #2799 S7b2c: dieselbe Quelle wie Mail-Pille und Telegram-Fuss
    # (``messwerte``, Werte <= 0 gefiltert), Tiefstwert je Stunde.
    snowfall_limit_samples_d = _dedup_by_hour_min([
        HourlyValue(local_hour(ts, tz), float(w))
        for w, ts in messwerte("snowfall_limit", window_points)])

    # Klasse (c): Tageswerte nach der Schleife (§3 der Spec).
    wind_direction_sector = _dominant_wind_sector(wind_direction_samples)
    precip_type_dominant = _dominant_precip_type_code(precip_types)
    sunshine_hours = (
        WeatherMetricsService.calculate_sunny_hours(window_points)
        if window_points else None
    )
    pressure_avg_hpa = (
        sum(pressure_values) / len(pressure_values) if pressure_values else None
    )

    # Issue #1794: Fensterpunkte vorhanden, aber KEIN einziger mit belegtem
    # `pop_pct` -> kein Messwert, nur Fehlbestand. Ein echtes 0 % (pop_pct == 0)
    # zaehlt als Messwert und darf die Entwarnung "-" behalten.
    pop_all_missing = bool(window_points) and all(
        getattr(dp, "pop_pct", None) is None for dp in window_points
    )

    # Issue #121: worst-case daily confidence aggregation over segments.
    confs = [s.aggregated.confidence_pct_min for s in segments
             if s.aggregated.confidence_pct_min is not None]
    day_confidence = min(confs) if confs else None

    # Issue #1450: Tages-Aggregat der Wintersport-Groessen aus den Segmenten
    # ableiten. Ohne dies blieb `today.snow_depth_cm`/`snowfall_limit_m`/
    # `snow_new_24h_cm` IMMER None und der Wintersport-Block lief leer --
    # unabhaengig vom (inzwischen entfernten) Profil-Gate im Token-Builder.
    # AV (Lawinenstufe) hat in SegmentWeatherSummary keine Entsprechung --
    # bleibt unveraendert None (kein Provider liefert Lawinenbulletins, s.
    # trip_result.py:54). Fix #1887 E6 Scheibe A: die vormalige WC-Aggregation
    # (gefuehlte Einzeltemperatur, `DailyForecast.wind_chill_c`) entfaellt --
    # 'WC' verdoppelte nachweislich 'FK' und wird von _wintersport() nicht
    # mehr abgetastet; `DailyForecast.wind_chill_min_c`/`wind_chill_max_c`
    # (FK/FD) bleiben unveraendert und unberuehrt.
    _snow_depths = [s.aggregated.snow_depth_cm for s in segments
                    if s.aggregated.snow_depth_cm is not None]
    # Issue #1391: Schneefallgrenze ist die kanonische Trip-Regel MIN.
    _snowfall_limits = [s.aggregated.snowfall_limit_m for s in segments
                         if s.aggregated.snowfall_limit_m is not None]
    _snow_new = [s.aggregated.snow_new_sum_cm for s in segments
                 if s.aggregated.snow_new_sum_cm is not None]
    day_snow_depth = max(_snow_depths) if _snow_depths else None
    day_snowfall_limit = float(min(_snowfall_limits)) if _snowfall_limits else None
    day_snow_new = sum(_snow_new) if _snow_new else None

    today = DailyForecast(
        temp_min_c=day_min,
        temp_max_c=day_max,
        wind_chill_min_c=felt_min,
        wind_chill_max_c=felt_max,
        night_temp_min_c=night_min,
        night_wind_chill_min_c=night_felt_min,
        temp_min_hour=temp_min_hour,
        temp_max_hour=temp_max_hour,
        wind_chill_min_hour=felt_min_hour,
        wind_chill_max_hour=felt_max_hour,
        rain_hourly=rain_samples_d,
        pop_hourly=pop_samples_d,
        pop_all_missing=pop_all_missing,
        wind_hourly=wind_samples_d,
        gust_hourly=gust_samples_d,
        thunder_hourly=thunder_samples_d,
        confidence_pct_min=day_confidence,
        has_data_gap=has_gap,
        snow_depth_cm=day_snow_depth,
        snowfall_limit_m=day_snowfall_limit,
        snow_new_24h_cm=day_snow_new,
        # Issue #1475 S5a: Prioritaet ja > unbekannt > nein ueber die rohen
        # Werte -- der EINE geteilte Aggregations-Helfer (kein zweiter
        # Rechenweg neben `weather_metrics._compute_hail_flag`).
        hail_flag=hail_priority(hail_values),
        # Issue #1660 Scheibe B: 14 additive Felder, additiv-DTO (DEC-5).
        humidity_hourly=humidity_samples_d,
        dewpoint_hourly=dewpoint_samples_d,
        cape_hourly=cape_samples_d,
        uv_hourly=uv_samples_d,
        cloud_total_hourly=cloud_total_samples_d,
        cloud_low_hourly=cloud_low_samples_d,
        cloud_mid_hourly=cloud_mid_samples_d,
        cloud_high_hourly=cloud_high_samples_d,
        visibility_hourly=visibility_samples_d,
        freezing_level_hourly=freezing_level_samples_d,
        wind_chill_hourly=wind_chill_samples_d,
        snowfall_limit_hourly=snowfall_limit_samples_d,
        wind_direction_sector=wind_direction_sector,
        precip_type_dominant=precip_type_dominant,
        sunshine_hours=sunshine_hours,
        pressure_avg_hpa=pressure_avg_hpa,
    )
    # Issue #1349: Flag ueber die Segmente aggregieren (Muster identisch zum
    # E-Mail-Renderer, output/renderers/email/unavailable_hint.py) — die
    # Erkennung selbst lebt am Fail-soft-Pfad des Schedulers (#1348).
    unavailable = any(
        getattr(seg, "official_alerts_unavailable", False) for seg in segments
    )
    return NormalizedForecast(
        days=(today,),
        official_alerts=_official_alert_entries(segments, tz, sms_alert_min_level),
        official_alerts_unavailable=unavailable,
    )


class SMSTripFormatter:
    """SMS trip-report formatter (Adapter, β3).

    format_sms() delegiert nach β3 an render_sms(); Output ist sms_format.md
    v2.0-konform. format_alert_sms() bleibt unverändert (§A4).
    """

    def format_sms(
        self,
        segments: list[SegmentWeatherData],
        max_length: int = 160,
        exposed_sections: Optional[list[ExposedSection]] = None,
        *,
        stage_name: Optional[str] = None,
        report_type: str = "evening",
        tz: ZoneInfo = ZoneInfo("UTC"),
        thunder_forecast: Optional[dict] = None,
        disabled_specs: Optional[list[MetricSpec]] = None,
        night_weather: Optional[NormalizedTimeseries] = None,
        has_gap: bool = False,
        day_window_start_hour: int = DAY_WINDOW_START_HOUR,
        day_window_end_hour: int = DAY_WINDOW_END_HOUR,
        sms_alert_min_level: Optional[int] = None,
        ampel: dict,
        trenner: str = " ",
    ) -> str:
        """Generate v2.0 SMS via TokenLine pipeline.

        Args:
            segments: SegmentWeatherData list (Story 2)
            max_length: max SMS length (sms_format.md §1, default 160)
            exposed_sections: kept for API parity (Risk-Pfad rebuild)
            stage_name: prefix '{Name} ' (v2.0 §2, ohne Doppelpunkt seit #3174). Default: 'Etappe'.
            report_type: 'morning' or 'evening' (default 'evening').
            tz: Zielzeitzone für Stunden-Token (Bug #398). Default UTC
                (abwärtskompatibel: UTC→UTC = keine Verschiebung).
            ampel: Issue #2792 S1c-4b — aufgeloeste Ampel des Abos (Pflicht,
                ohne Default); entscheidet die Hervorhebung (gelb oder
                schlechter). Ersetzt die fruehere ``thresholds``-Map (#624,
                ``sms_threshold``), die nicht mehr wirkt (E1).
            night_weather: Issue #1317 / Epic #1319 — Rohdaten Ankunft→06:00
                am Ziel; None = fail-soft, reine Segment-Fensterung (AC-9).
            has_gap: Issue #1331/#1334 F003 — vom echten Versandpfad bereits
                per ``notification_service.compute_has_gap()`` (aus
                ``day_window.build_day_window_points()``) ermittelte
                Ziel-Datenluecke, explizit durchgereicht statt hier aus
                ``night_weather`` neu abgeleitet zu werden. Default False
                (Vorschau/Tests ohne echten Versandpfad).
            sms_alert_min_level: Issue #1461 S3b-2a — niedrigste amtliche
                Warnstufe, die dieser Trip-Bericht zeigt (aus der Kanal-
                Schwelle des Nutzers fuer SMS). ``None`` (kein Aufrufer hat
                eine Trip-Einstellung, z.B. Vorschau/direkter Testaufruf)
                faellt auf den Startwert 'gering' (Stufe 2) zurueck --
                NICHT auf das aeltere ``MIN_SMS_LEVEL`` (Stufe 3).
            trenner: Issue #3706 — ``" "`` = SMS (Default, byte-gleich),
                ``"\n"`` = Telegram-Kurzform (ein Token je Zeile, Kopf eine
                Zeile). Gekuerzt wird in beiden Faellen an der SMS-Form.

        Returns:
            v2.0 wire-format string, ≤ max_length chars.

        Raises:
            ValueError: empty segments.
        """
        if not segments:
            raise ValueError("Cannot format SMS with no segments")
        self._exposed_sections = exposed_sections
        self._tz = tz

        forecast = _segments_to_normalized_forecast(
            segments, tz=tz, night_weather=night_weather, has_gap=has_gap,
            day_window_start_hour=day_window_start_hour,
            day_window_end_hour=day_window_end_hour,
            report_type=report_type,
            sms_alert_min_level=sms_alert_min_level,
        )

        # Bug #874: TH+: immer als days[1] einbauen — TH+:- wenn kein Gewitter (Spec-Pflicht).
        # Issue #1275 / ADR-0025 Entscheidung 3: Level-Wert kommt aus der
        # kanonischen Render-Skala thunder_label_value() (NONE=0/MED=2/HIGH=3,
        # passend zu tokens/metrics.LEVELS) — NICHT aus thunder_ordinal(), das
        # ist die Sortier-Ordnung und wuerde MED als 'L' rendern.
        tomorrow_thunder: tuple = ()
        # Fix #1482: echte Datenluecke der Folge-Etappe (Etappe existiert, aber
        # weder Trend noch Fallback-Fetch lieferten Daten) -> "TH+:?" statt der
        # Fehl-Entwarnung "TH+:-". Der Marker steht bewusst NICHT unter "+1"/
        # "+2" selbst, weil die E-Mail-Renderer diese Schluessel iterieren und
        # dort 'date'/'text' erwarten (Spec, Mangel 2, Punkt 1).
        tomorrow_gap = False
        if thunder_forecast and "+1" in thunder_forecast:
            entry = thunder_forecast["+1"]
            lvl_val = thunder_label_value(entry.get("level"))
            hour = entry.get("hour")
            # ADR-0025 Entscheidung 4: Uhrzeiten werden durchgereicht, nie
            # erfunden. Fehlt die Stunde, entfaellt das Sample (TH+:-) — frueher
            # stand hier die hartkodierte 12, die wie eine Vorhersage aussah.
            if lvl_val > 0 and hour is not None:
                tomorrow_thunder = (HourlyValue(int(hour), float(lvl_val)),)
        elif thunder_forecast:
            tomorrow_gap = "+1" in (thunder_forecast.get("_gap_offsets") or ())
        tomorrow_day = DailyForecast(
            thunder_hourly=tomorrow_thunder, has_data_gap=tomorrow_gap,
            # Issue #1475 Nachbesserung (Punkt 4c): `today` trug das Hagel-
            # Kennzeichen schon (s.o.), `tomorrow` blieb strukturell leer --
            # die im Dict vorhandene Information wurde nie gerendert.
            hail_flag=(
                thunder_forecast.get("+1", {}).get("hail")
                if thunder_forecast else None
            ),
        )
        # `replace` statt Neubau: der Warn-Block (#1318) darf beim Anhaengen
        # des Folgetags nicht verlorengehen.
        forecast = replace(forecast, days=(forecast.days[0], tomorrow_day))

        # Worst-case WIND_EXPOSITION aus allen Segmenten bestimmen
        we_label: Optional[str] = None
        for seg in segments:
            label, _ = self._detect_risk(seg)
            if label in ("GratSturm", "GratWind"):
                if label == "GratSturm":
                    we_label = "GratSturm"
                    break
                we_label = "GratWind"

        # MetricSpec-Config: WE-Label. Issue #2792 S1c-4b (E1): die frueheren
        # per-Symbol-Schwellwerte (#624, `sms_threshold`) entfallen -- die
        # Hervorhebung folgt der Abo-Ampel (`ampel`, build_token_line).
        config: list[MetricSpec] = []
        if we_label is not None:
            config.append(MetricSpec(
                symbol="WE",
                use_friendly_format=True,
                friendly_label=we_label,
            ))

        # Bug #944: explizit deaktivierte Metriken (enabled=False) ans Config-Ende
        # hängen. Seit #1450 entstehen Wintersport-Token (SD/SL/NS24+/AV,
        # Fix #1887 E6 Scheibe A: ohne WC) regulär wie jeder andere
        # Metrik-Block -- ohne diesen Eintrag würden
        # sie bei vorhandenen Schneedaten erscheinen. _visible(spec_with_
        # enabled_false) -> False unterdrückt sie genau wie jede andere Metrik.
        # Issue #1677 Fix-Loop F001 (Adversary CRITICAL): `disabled_specs`
        # traegt seit #1677 auch die Nutzer-`position` fuer AKTIVE Kern-/
        # Wintersport-Symbole (trip_report.py). Ein Symbol mit konfiguriertem
        # `sms_threshold` (#624) belegt sein Symbol aber bereits VORHER in
        # `config` (Schleife oben) -- OHNE position. Der reine "nur wenn
        # Symbol fehlt"-Filter (`s.symbol not in existing_syms`) verwarf die
        # positionstragende Spec aus `disabled_specs` dadurch STILL, sobald
        # beide Features (#624 + #1677) fuer dieselbe Metrik kombiniert
        # wurden. Jetzt wird bei Symbol-Kollision `position` NACHGETRAGEN
        # (Feld-Merge, exakt wie der bestehende threshold-Merge oben) statt
        # die zweite Spec zu verwerfen -- EIN Config-Eintrag pro Symbol
        # bleibt Invariante, aber keines seiner additiven Felder geht mehr
        # verloren.
        if disabled_specs:
            existing_syms = {s.symbol for s in config}
            position_by_sym = {
                s.symbol: s.position for s in disabled_specs if s.position is not None
            }
            if position_by_sym:
                config = [
                    replace(s, position=position_by_sym[s.symbol])
                    if s.symbol in position_by_sym and s.position is None
                    else s
                    for s in config
                ]
            config.extend(s for s in disabled_specs if s.symbol not in existing_syms)

        token_line = build_token_line(
            forecast,
            config if config else None,
            report_type=report_type,
            stage_name=_sms_stage_prefix(stage_name or "Etappe"),
            ampel=ampel,
        )
        # render_sms() delegiert nur an render_line(); #3706 braucht den Trenner.
        return render_line(token_line, max_length, trenner)

    def format_alert_sms(
        self,
        changes: list["WeatherChange"],
        trip_name: str,
        max_length: int = 160,
    ) -> str:
        """Format weather change alert as compact SMS (§A4 — unchanged)."""
        from app.metric_catalog import get_compact_label_for_field

        if not changes:
            return f"[{trip_name}] No changes"

        _severity_order = {"major": 3, "moderate": 2, "minor": 1}
        sorted_changes = sorted(
            changes,
            key=lambda c: _severity_order.get(c.severity.value, 0),
            reverse=True,
        )

        header = f"[{trip_name}] ALERT:"
        result = header

        for change in sorted_changes:
            label = get_compact_label_for_field(change.metric)
            if label:
                compact_label, unit = label
                part = f"{compact_label}{change.delta:+.0f}{unit}"
            else:
                part = f"{change.metric}{change.delta:+.0f}"

            candidate = result + " " + part
            if len(candidate) <= max_length:
                result = candidate
            else:
                break

        return result

    def _detect_risk(
        self,
        seg_data: SegmentWeatherData,
    ) -> tuple[Optional[str], Optional[str]]:
        """Detect segment risk via RiskEngine. Kept for legacy callers."""
        engine = RiskEngine()
        assessment = engine.assess_segment(
            seg_data,
            exposed_sections=getattr(self, "_exposed_sections", None),
        )
        if not assessment.risks:
            return (None, None)
        top = assessment.risks[0]
        label = _SMS_RISK_LABELS.get(
            (top.type, top.level), top.type.value.title()
        )
        # Bug #398: Risiko-Stunde in Ortszeit. Issue #1402: kein stiller
        # UTC-Rueckfall mehr -- der einzige Aufrufer (`format_sms`, s.o.)
        # setzt `self._tz` immer VOR diesem Aufruf; ein Direktaufruf ohne
        # `format_sms()` soll jetzt sichtbar mit AttributeError scheitern
        # statt lautlos in Weltzeit zu rendern.
        time_str = local_fmt(seg_data.segment.start_time, self._tz, "%Hh")
        return (label, time_str)
