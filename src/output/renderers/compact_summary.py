"""
F2 Kompakt-Summary — Natural-language weather summary per stage.

SPEC: docs/specs/modules/compact_summary.md v1.1

Generates 1-2 line summaries with temporal qualification
(peak times, rain start/end, gust peaks, thunder windows).
"""
from __future__ import annotations

import re
from typing import Optional
from zoneinfo import ZoneInfo

from utils.timezone import location_tz

from app.models import (
    ForecastDataPoint,
    NormalizedTimeseries,
    SegmentWeatherData,
    SegmentWeatherSummary,
    UnifiedWeatherDisplayConfig,
)
from services.weather_metrics import aggregate_stage
from output.renderers.day_window import (
    DAY_WINDOW_END_HOUR, DAY_WINDOW_START_HOUR, build_day_window_points,
    hiking_field_min_max,
    night_temp_min_c, night_wind_chill_min_c,
)
from i18n import Lang, t
from output.renderers.email.helpers import format_temp_span


# Klassifikation Issue #1214 Scheibe 5, Kategorie c: KEINE Migration auf
# metric_format.format_value. Die _format_*-Methoden erzeugen narrative
# Zusammenfassungssaetze (Temp-Spanne mit En-Dash, Regen-/Wind-Adjektive
# mit Zeitfenster-Mustern, Gewitter-Woerter) statt katalog-ableitbarer
# Zahl+Einheit-Formatierung. Seit Issue #4080 bauen die Wolken-, Regen-,
# Wind- und Gewittersaetze ``metric_format.*_satz`` (ADR-0127); hier bleiben
# Temperaturteile, Titel und Zusammensetzung.
class CompactSummaryFormatter:
    """Generates natural-language weather summary per stage with temporal analysis."""

    def format_stage_summary(
        self,
        segments: list[SegmentWeatherData],
        stage_name: str,
        dc: UnifiedWeatherDisplayConfig,
        night_weather: Optional[NormalizedTimeseries] = None,
        *,
        tz: ZoneInfo,
        has_gap: bool = False,
        day_window_start_hour: int = DAY_WINDOW_START_HOUR,
        day_window_end_hour: int = DAY_WINDOW_END_HOUR,
        report_type: str = "evening",
        lang: Lang = "de",
    ) -> str:
        """Wrapper ``context="route"`` (Trip/Etappe) um den geteilten Kern.

        Trip-spezifisch ist nur die Vorbereitung: Segmente -> Aggregat +
        Stundenliste, Etappenname -> Kurzform. Der Satz selbst entsteht im
        kontextneutralen ``format_weather_summary()`` (Issue #1278).

        ``night_weather``: Issue #1317 / Epic #1319 — Rohdaten Ankunft→06:00
        am Ziel, damit die Stundenliste dasselbe Tagesfenster 04-19 abdeckt
        wie SMS/Pillen/Telegram-Fusszeile (ADR-0025-Konsistenz).

        ``has_gap``: Issue #1331/#1334 F002 — vom Aufrufer bereits per
        ``notification_service.compute_has_gap()`` (aus
        ``day_window.build_day_window_points()``) ermittelte
        Ziel-Datenluecke, KEINE eigene Berechnung hier (direkte Aufrufer
        ohne ``night_weather`` sollen keine Luecke unterstellt bekommen).
        Default False = keine Luecke; nur der Trip-Kontext
        (``format_email``) berechnet und uebergibt sie echt.

        ``report_type`` (Issue #1319 Scheibe D, DEC-1): 'morning' zeigt nur
        ``t_max``, 'evening' zeigt die echte Nacht-Tiefsttemperatur am
        Schlafplatz aus ``night_temp_min_c()`` statt ``summary.temp_min_c``
        (fail-soft auf Letzteres, wenn ``night_weather`` fehlt/leer).

        Issue #1402: `tz` ist PFLICHTPARAMETER — der einzige produktive
        Aufrufer (`TripReportFormatter._generate_compact_summary`) uebergibt
        immer `self._tz`.
        """
        night_min_c = night_temp_min_c(night_weather, segments, tz)
        # Issue #1410 (F4): dieselbe Ableitung fuer die gefuehlte Temperatur.
        night_felt_min_c = night_wind_chill_min_c(night_weather, segments, tz)
        # Issue #3091 (loest #1417 ab): Temperatur/gefuehlte Temperatur des
        # Satzes kommen aus DEMSELBEN Tagesfenster wie Mail-Kachelzeile, SMS
        # und Telegram; Wolken mitteln ueber die Stundenliste (Fenster).
        # `_aggregate()` bleibt Quelle fuer den Rest (Etappenaggregat, nur
        # Fail-soft). `metric_format.gewitter_satz()` liest ausschliesslich die
        # gefensterten Stundenwerte (ADR-0025 Entscheidung 1, #1275).
        _points = build_day_window_points(
            segments, night_weather, tz,
            start_hour=day_window_start_hour, end_hour=day_window_end_hour,
        )
        _temp = hiking_field_min_max(_points, "t2m_c")
        _felt = hiking_field_min_max(_points, "wind_chill_c")
        return self.format_weather_summary(
            self._aggregate(segments),
            self._collect_hourly_data(
                segments, night_weather, tz=tz,
                start_hour=day_window_start_hour, end_hour=day_window_end_hour,
            ),
            self._shorten_stage_name(stage_name),
            dc,
            tz,
            has_gap=has_gap,
            report_type=report_type,
            night_min_c=night_min_c,
            night_wind_chill_min_c=night_felt_min_c,
            hiking_min_c=_temp[0] if _temp else None,
            hiking_max_c=_temp[1] if _temp else None,
            hiking_felt_min_c=_felt[0] if _felt else None,
            hiking_felt_max_c=_felt[1] if _felt else None,
            lang=lang,
        )

    def format_weather_summary(
        self,
        summary: Optional[SegmentWeatherSummary],
        hourly: list[ForecastDataPoint],
        title: str,
        dc: UnifiedWeatherDisplayConfig,
        tz: ZoneInfo,
        has_gap: bool = False,
        report_type: str = "evening",
        night_min_c: Optional[float] = None,
        night_wind_chill_min_c: Optional[float] = None,
        hiking_min_c: Optional[float] = None,
        hiking_max_c: Optional[float] = None,
        hiking_felt_min_c: Optional[float] = None,
        hiking_felt_max_c: Optional[float] = None,
        *,
        lang: Lang = "de",
    ) -> str:
        """Kontextneutraler Kern (Issue #1278): ``(summary, hourly, titel, dc,
        tz) -> Fliesstext``.

        ``hiking_*`` (Issue #1417): Gehzeit-Extrema aus der geteilten Quelle
        ``day_window.build_day_window_points()`` (Tagesfenster, seit #3091). Gesetzt nur im
        Trip-Kontext (``format_stage_summary``); im Ortsvergleich
        (``format_location_summary``) bleiben sie ``None``, wodurch dieser Pfad
        exakt beim bisherigen ``summary.temp_min_c``/``temp_max_c`` bleibt.

        Kennt weder Etappen noch Orte — nur ein Aggregat, eine Stundenliste und
        einen bereits fertigen Titel. Beide Aufrufkontexte (``route`` = Etappe,
        ``vergleich`` = Ort) teilen sich diesen Code; es gibt KEINE zweite
        Text-Formatierungslogik (Trip/Compare-Teilungs-Invariante, CLAUDE.md).
        Der Titel wird hier NICHT mehr veraendert — die Etappen-Kuerzungsregel
        gehoert in den Trip-Wrapper, ein Ortsname darf nicht danach aussehen,
        als waere er ein Etappenname (AC-8). ``has_gap`` (Issue #1331):
        unbeobachtetes Zielfenster -- die Entwarnung "trocken" wird durch
        einen Unsicherheitsmarker ersetzt, ein tatsaechlich gefundener
        Regenwert bleibt unveraendert (#1328-Invariante).

        ``report_type``/``night_min_c`` (Issue #1319 Scheibe D): 'morning'
        zeigt nur ``t_max``, 'evening' zeigt ``night_min_c`` statt
        ``summary.temp_min_c`` (fail-soft, wenn ``None``). Default
        ``report_type="evening"``/``night_min_c=None`` reproduziert das
        Bestandsverhalten (Bereich aus ``summary``) fuer Aufrufer ohne
        Report-Typ-Konzept (Orts-Vergleich, ``format_location_summary``).

        Issue #1402: `tz` ist PFLICHTPARAMETER — beide Aufrufer loesen ihn
        vorher explizit auf (`format_stage_summary`: `self._tz`;
        `format_location_summary`: `utils.timezone.location_tz()`, sichtbarer
        UTC-Rueckfall NUR wenn der Ort wirklich nicht aufloesbar ist).
        """
        # Issue #4080: die Wort-Saetze (Wolken, Niederschlag, Wind, Gewitter)
        # baut ``metric_format``; Zeitzone, Sprache (#2665, Default deutsch) und
        # Datenluecke gehen ausdruecklich mit, kein Formatter-Zustand mehr.
        from output.metric_format import (
            gewitter_satz, niederschlag_satz, wind_satz, wolken_satz,
        )

        short_name = title
        enabled = {mc.metric_id: mc for mc in dc.metrics if mc.enabled}

        parts: list[str] = []

        # Issue #1484: die Nacht-Untergrenze folgt der EIGENEN Groesse
        # "temperature_night", nicht mehr "temperature".
        night_selected = "temperature_night" in enabled
        if "temperature" in enabled:
            t = self._format_temperature(
                summary, enabled["temperature"].use_friendly_format,
                report_type=report_type,
                night_min_c=night_min_c if night_selected else None,
                hiking_min_c=hiking_min_c, hiking_max_c=hiking_max_c,
            )
            if t:
                parts.append(t)
        elif night_selected:
            # Nur die Nachtgroesse gewaehlt: abends ihr Wert als Einzelangabe
            # (derselbe Formatierer, ohne Tages-Aggregat), morgens nichts.
            t = self._format_temperature(
                None, False, report_type=report_type, night_min_c=night_min_c,
            )
            if t:
                parts.append(t)

        # Issue #1410 (F2): der gefuehlte Temperaturteil steht direkt neben dem
        # gemessenen -- nur wenn die Metrik im Trip aktiviert ist.
        # Issue #1660 Scheibe A: die gefuehlte Nacht-Untergrenze folgt der
        # EIGENEN Groesse "wind_chill_night", nicht mehr unbedingt
        # "wind_chill" (Muster der gemessenen Seite, Zeile 172-191).
        felt_night_selected = "wind_chill_night" in enabled
        if "wind_chill" in enabled:
            ft = self._format_felt_temperature(
                summary, report_type=report_type, lang=lang,
                night_wind_chill_min_c=(
                    night_wind_chill_min_c if felt_night_selected else None
                ),
                hiking_felt_min_c=hiking_felt_min_c,
                hiking_felt_max_c=hiking_felt_max_c,
            )
            if ft:
                parts.append(ft)
        elif felt_night_selected:
            # Nur die gefuehlte Nachtgroesse gewaehlt: abends ihr Wert als
            # Einzelangabe (derselbe Formatierer, ohne Tages-Aggregat).
            ft = self._format_felt_temperature(
                None, report_type=report_type, lang=lang,
                night_wind_chill_min_c=night_wind_chill_min_c,
            )
            if ft:
                parts.append(ft)

        if "cloud_total" in enabled:
            c = wolken_satz(summary, enabled["cloud_total"].use_friendly_format,
                            lang=lang, hourly=hourly)
            if c:
                parts.append(c)

        if "precipitation" in enabled or "rain_probability" in enabled:
            p = niederschlag_satz(summary, hourly, tz=tz, lang=lang, has_gap=has_gap)
            if p:
                parts.append(p)

        wind_enabled = "wind" in enabled or "gust" in enabled
        if wind_enabled:
            w = wind_satz(
                summary,
                hourly,
                tz=tz,
                lang=lang,
                wind_dir_enabled="wind_direction" in enabled,
            )
            if w:
                parts.append(w)

        if "thunder" in enabled:
            th = gewitter_satz(hourly, tz=tz, lang=lang)
            if th:
                parts.append(th)

        weather = ", ".join(parts) if parts else ""
        if weather:
            return f"{short_name}: {weather}"
        return short_name

    # ------------------------------------------------------------------
    # Aggregation
    # ------------------------------------------------------------------

    @staticmethod
    def _aggregate(segments: list[SegmentWeatherData]) -> Optional[SegmentWeatherSummary]:
        valid = [s for s in segments if not getattr(s, "has_error", False) and s.aggregated]
        if not valid:
            return None
        if len(valid) == 1:
            return valid[0].aggregated
        return aggregate_stage(valid)

    # ------------------------------------------------------------------
    # Hourly data collection
    # ------------------------------------------------------------------

    @staticmethod
    def _collect_hourly_data(
        segments: list[SegmentWeatherData],
        night_weather: Optional[NormalizedTimeseries] = None,
        *,
        tz: ZoneInfo,
        start_hour: int = DAY_WINDOW_START_HOUR,
        end_hour: int = DAY_WINDOW_END_HOUR,
    ) -> list[ForecastDataPoint]:
        """Stundenliste im (konfigurierbaren) Tagesfenster (Issue #1317 / Epic #1319).

        Ortsgenau via geteiltem ``day_window``-Modul: bis zur Ankunft aus der
        Segment-Zeitreihe, danach aus ``night_weather`` am Ziel.

        Issue #1402: `tz` ist PFLICHTPARAMETER — der einzige Aufrufer
        (`format_stage_summary`) uebergibt immer eine echte Zone.
        """
        points = build_day_window_points(
            segments, night_weather, tz,
            start_hour=start_hour, end_hour=end_hour,
        )
        points.sort(key=lambda dp: dp.ts)
        return points

    # ------------------------------------------------------------------
    # Temperature
    # ------------------------------------------------------------------

    @staticmethod
    def _format_temperature(
        summary: Optional[SegmentWeatherSummary],
        friendly: bool,
        *,
        report_type: str = "evening",
        night_min_c: Optional[float] = None,
        hiking_min_c: Optional[float] = None,
        hiking_max_c: Optional[float] = None,
    ) -> Optional[str]:
        # Issue #1417 AC-10: die Gehzeit-Werte ueberstimmen das Etappen-Aggregat
        # und dessen Frueh-Ausstieg. `_aggregate()` liefert ein leeres Aggregat,
        # sobald `SegmentWeatherSummary.aggregation_config` fehlt (Default `{}`,
        # models.py:403; nur compute_basis_/extended_metrics fuellt sie) --
        # dann verschwand der Temperaturteil, waehrend die Kachelzeile
        # derselben Mail eine Spanne zeigte. Fail-soft-Ruecksprung auf
        # `summary.*`, wenn keine Gehzeit-Punkte vorliegen.
        _agg_min = summary.temp_min_c if summary is not None else None
        _agg_max = summary.temp_max_c if summary is not None else None
        t_max = hiking_max_c if hiking_max_c is not None else _agg_max
        _hike_min = hiking_min_c if hiking_min_c is not None else _agg_min
        # Issue #1319 Scheibe D (DEC-1) bleibt gueltig: abends ist die
        # Untergrenze die echte Nacht-Tiefsttemperatur am Ziel.
        # Issue #1410 (F1) loest DEC-2 ab: morgens erscheint jetzt ebenfalls
        # eine Spanne -- Untergrenze ist die kaelteste Gehzeit-Stunde.
        if report_type == "morning":
            t_min = _hike_min
        else:
            t_min = night_min_c if night_min_c is not None else _hike_min
        if t_min is None and t_max is None:
            return None
        # Issue #3015: dieselbe geteilte Spannen-Formel wie Kachel und
        # gefuehlter Teil (#1410, kein Nachbau); gerundete Ganzzahlen, damit
        # kein "-0" entsteht und gleiche Werte zum Einzelwert zusammenfallen.
        lo = t_min if t_min is not None else t_max
        hi = t_max if t_max is not None else t_min
        return format_temp_span(int(round(lo)), int(round(hi)), decimals=0)

    @staticmethod
    def _format_felt_temperature(
        summary: Optional[SegmentWeatherSummary],
        *,
        report_type: str = "evening",
        night_wind_chill_min_c: Optional[float] = None,
        hiking_felt_min_c: Optional[float] = None,
        hiking_felt_max_c: Optional[float] = None,
        lang: Lang = "de",
    ) -> Optional[str]:
        """Gefuehlter Temperaturteil ``"gef. {min}–{max}°C"`` (Issue #1410).

        Parallelstruktur zu ``_format_temperature()``: morgens die kaelteste
        Gehzeit-Stunde als Untergrenze, abends die echte gefuehlte
        Nachttemperatur am Ziel -- fail-soft auf den Gehzeit-Tiefstwert, wenn
        keine Nachtdaten vorliegen. Die Spannen-Formatierung selbst kommt aus
        der geteilten ``format_temp_span()`` (kein Nachbau der Kachelzeile);
        ``decimals=0`` haelt den Satz konsistent zum gemessenen Teil.
        """
        # Issue #1417 AC-10: Parallelstruktur zu `_format_temperature` --
        # Gehzeit-Werte ueberstimmen das Aggregat, Fail-soft zurueck darauf.
        _agg_min = summary.wind_chill_min_c if summary is not None else None
        _agg_max = summary.wind_chill_max_c if summary is not None else None
        f_max = hiking_felt_max_c if hiking_felt_max_c is not None else _agg_max
        _hike_min = hiking_felt_min_c if hiking_felt_min_c is not None else _agg_min
        if report_type == "morning":
            f_min = _hike_min
        else:
            f_min = (night_wind_chill_min_c if night_wind_chill_min_c is not None
                     else _hike_min)
        if f_min is None and f_max is None:
            return None
        lo = f_min if f_min is not None else f_max
        hi = f_max if f_max is not None else f_min
        return f"{t('mail.pille.gefuehlt', lang)}{format_temp_span(lo, hi, decimals=0)}"

    # ------------------------------------------------------------------
    # Stage name shortening
    # ------------------------------------------------------------------

    @staticmethod
    def _shorten_stage_name(name: str, max_len: int = 40) -> str:
        """Shorten 'Tag 3: von Sóller nach Tossals Verds' → 'Sóller → Tossals Verds'."""
        m = re.match(r"(?:Tag\s+\d+[:\s]*)?von\s+(.+?)\s+nach\s+(.+)", name, re.IGNORECASE)
        if m:
            short = f"{m.group(1)} → {m.group(2)}"
            return short[:max_len] if len(short) > max_len else short
        return name[:max_len] if len(name) > max_len else name

    # ------------------------------------------------------------------
    # Compass direction helper
    # ------------------------------------------------------------------


# ---------------------------------------------------------------------------
# Wrapper context="vergleich" (Orts-Vergleich, Issue #1278)
# ---------------------------------------------------------------------------

def format_location_summary(
    loc, enabled_metrics: Optional[set] = None, *, lang: Lang = "de",
) -> str:
    """Wrapper ``context="vergleich"``: ein ``LocationResult`` -> derselbe
    Fliesstext-Satz wie im Trip (geteilter Kern ``format_weather_summary``).

    - Titel = VOLLER Ortsname (keine Etappen-Kuerzung, AC-8).
    - Metrik-Quelle = ``enabled_metrics`` (Compare-Renderer-IDs), uebersetzt in
      das Trip-Vokabular ueber ``renderer_to_trip_metric_id()`` (Trip-ID aus
      dem Vergleichs-Katalog, #2992). Nur Satz-Zeilen landen im Satz
      (AC-5/AC-6); gefiltert wird auf der Renderer-ID, nicht der Trip-ID
      (``temp_min`` teilt ``temperature`` mit ``temp_max``).
    - ``enabled_metrics=None`` ("nie ausgewaehlt") = alles zeigen (AC-17).
    - Aggregat = ``summarize_points()`` (kanonische Trip-Rechenregeln, AC-7/15).
    - Fehler-Ort / keine Stundendaten -> "" (Aufrufer reiht leere Bloecke nicht
      ein, Anti-Erosion/AC-9).
    """
    from app.models import MetricConfig
    from output.renderers.compare_metric_ids import renderer_to_trip_metric_id
    from services.weather_metrics import summarize_points

    hourly = list(loc.hourly_data or [])
    if loc.error is not None or not hourly:
        return ""
    metric_ids = [
        trip_id for renderer_id, trip_id in renderer_to_trip_metric_id().items()
        if enabled_metrics is None or renderer_id in enabled_metrics
    ]
    if not metric_ids:
        return ""
    summary = summarize_points(hourly)
    if summary is None:
        return ""
    # use_friendly_format: bewusst der MetricConfig-Default (models.py:506,
    # `use_friendly_format: bool = True`) — der Ort-Wrapper verhaelt sich wie
    # ein frisch angelegter Trip. Der Compare-Pfad hat keine eigene Quelle
    # dafuer (kein UnifiedWeatherDisplayConfig je Ort).
    dc = UnifiedWeatherDisplayConfig(
        trip_id="vergleich",
        metrics=[MetricConfig(metric_id=m, enabled=True) for m in metric_ids],
    )
    # Issue #1402: EIN Aufloeser (utils.timezone.location_tz, = resolve_
    # location_tz() mit sichtbarem UTC-Rueckfall) statt der frueheren
    # eigenen Kopie `_location_tz()` (ignorierte Koordinaten komplett).
    return CompactSummaryFormatter().format_weather_summary(
        summary, hourly, loc.location.name, dc, location_tz(loc.location), lang=lang,
    )

