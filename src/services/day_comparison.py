"""
DayComparisonService — Delta-Berechnung Vortag-Vergleich (Issue #748).

Berechnet pro Segment Deltas zwischen heute und gestern aus SegmentWeatherData.
Ausschliesslich regelbasiert — keine KI.

SPEC: docs/specs/modules/issue_748_day_comparison_service.md v1.0
"""
from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import TYPE_CHECKING, Dict, List, Optional

from i18n import Lang, t

if TYPE_CHECKING:
    from app.models import SegmentWeatherData, ThunderLevel

# Metriken bei denen weniger = BETTER
_LOWER_IS_BETTER = frozenset({"wind_max_kmh", "gust_max_kmh", "precip_sum_mm", "thunder"})

# Metriken die neutral sind (kein inhärentes besser/schlechter)
_NEUTRAL = frozenset({"temp_min_c", "temp_max_c"})

# Floating-point Toleranz für EQUAL-Erkennung
_FLOAT_EPS = 0.01

# Mapping: metric_id → DayComparisonEntry-Attributname (AC-3/briefing-mail-inhalt)
_METRIC_ID_TO_ENTRY_ATTR: Dict[str, str] = {
    "wind": "wind_max",
    "gust": "gust_max",
    "precipitation": "precip_sum",
    "temperature": "temp_max",
    "wind_chill": "wind_chill_min",
    "thunder": "thunder",
    "cloud_total": "cloud_avg",
    "rain_probability": "pop_max",
    "uv_index": "uv_index_max",
    "sunshine": "sunshine_sum",
    "visibility": "visibility_min",
    "dewpoint": "dewpoint_avg",
    "freezing_level": "freezing_level",
    "humidity": "humidity_avg",
    "pressure": "pressure_avg",
}

# Richtungs-Wörter pro metric_id: Katalog ``vergleich.vortag.hoeher.<id>`` (höherer
# Wert) bzw. ``vergleich.vortag.tiefer.<id>`` (Issue #2666, vorher _DIRECTION_WORDS).
_DIRECTION_METRICS: frozenset[str] = frozenset({
    "wind", "gust", "precipitation", "temperature", "wind_chill", "thunder",
    "cloud_total", "rain_probability", "uv_index", "sunshine", "visibility",
    "dewpoint", "freezing_level", "humidity", "pressure",
})


def _direction_word(metric_id: str, higher: bool, lang: Lang) -> str:
    if metric_id not in _DIRECTION_METRICS:
        return t("vergleich.vortag.anders", lang)
    return t(f"vergleich.vortag.{'hoeher' if higher else 'tiefer'}.{metric_id}", lang)


def _summary_sentence(words: List[str], lang: Lang) -> str:
    """``heute A als gestern`` / ``A und B`` / ``A, B und C``."""
    und = f" {t('vergleich.vortag.und', lang)} "
    joined = und.join(words) if len(words) <= 2 else ", ".join(words[:-1]) + und + words[-1]
    return t("vergleich.vortag.zusammenfassung", lang, woerter=joined)


class ComparisonDirection(str, Enum):
    BETTER = "BETTER"
    WORSE = "WORSE"
    EQUAL = "EQUAL"
    MISSING = "MISSING"


@dataclass
class MetricDelta:
    """Delta für eine einzelne Metrik."""
    delta: Optional[float]          # heute - gestern (None wenn Metrik fehlt)
    direction: ComparisonDirection


def _missing_delta() -> "MetricDelta":
    return MetricDelta(delta=None, direction=ComparisonDirection.MISSING)


@dataclass
class DayComparisonEntry:
    """Vergleich für ein Segment (heute vs. gestern)."""
    segment_id: int
    temp_min: MetricDelta
    temp_max: MetricDelta
    wind_max: MetricDelta
    gust_max: MetricDelta
    precip_sum: MetricDelta
    thunder: MetricDelta
    # AC-3 (briefing-mail-inhalt): neue Felder, Default MISSING
    wind_chill_min: MetricDelta = field(default_factory=_missing_delta)
    cloud_avg: MetricDelta = field(default_factory=_missing_delta)
    uv_index_max: MetricDelta = field(default_factory=_missing_delta)
    sunshine_sum: MetricDelta = field(default_factory=_missing_delta)
    pop_max: MetricDelta = field(default_factory=_missing_delta)
    visibility_min: MetricDelta = field(default_factory=_missing_delta)
    dewpoint_avg: MetricDelta = field(default_factory=_missing_delta)
    freezing_level: MetricDelta = field(default_factory=_missing_delta)
    humidity_avg: MetricDelta = field(default_factory=_missing_delta)
    pressure_avg: MetricDelta = field(default_factory=_missing_delta)


def _scalar_delta(v: Optional[float], lower_is_better: bool = False) -> "MetricDelta":
    """Erzeugt MetricDelta aus skalarem Differenzwert. (#911 Test-Komfort)"""
    if v is None:
        return _missing_delta()
    if v > 0.5:
        direction = ComparisonDirection.WORSE if lower_is_better else ComparisonDirection.BETTER
    elif v < -0.5:
        direction = ComparisonDirection.BETTER if lower_is_better else ComparisonDirection.WORSE
    else:
        direction = ComparisonDirection.EQUAL
    return MetricDelta(delta=v, direction=direction)


@dataclass
class DayComparison:
    entries: List[DayComparisonEntry] = field(default_factory=list)
    # AC-1/2 (#911): optionaler Override-Summary für Test-Komfort-Konstruktor
    _summary_override: Optional[str] = field(default=None, repr=False)

    def __init__(
        self,
        entries: Optional[List[DayComparisonEntry]] = None,
        *,
        wind_delta_kmh: Optional[float] = None,
        gust_delta_kmh: Optional[float] = None,
        precip_delta_mm: Optional[float] = None,
        visibility_delta_m: Optional[float] = None,
        thunder_delta: Optional[float] = None,
        summary: Optional[str] = None,
    ):
        self._summary_override = summary
        if entries is not None:
            self.entries = entries
        elif any(v is not None for v in (
            wind_delta_kmh, gust_delta_kmh, precip_delta_mm, visibility_delta_m, thunder_delta
        )):
            self.entries = [DayComparisonEntry(
                segment_id=1,
                temp_min=_missing_delta(), temp_max=_missing_delta(),
                wind_max=_scalar_delta(wind_delta_kmh, lower_is_better=True),
                gust_max=_scalar_delta(gust_delta_kmh, lower_is_better=True),
                precip_sum=_scalar_delta(precip_delta_mm, lower_is_better=True),
                thunder=_scalar_delta(thunder_delta, lower_is_better=True),
                visibility_min=_scalar_delta(visibility_delta_m, lower_is_better=False),
            )]
        else:
            self.entries = []


def summarize_day_comparison(
    comparison: Optional["DayComparison"],
    *,
    selected_metrics: Optional[List[str]] = None,
    lang: Lang = "de",
) -> str:
    """Issue #790: Natursprachliche Vortag-Einordnungszeile (``lang``: #2666).

    selected_metrics=None  → Backward-Compat (AC-4): temp_max + precip, ohne Schwellen.
    selected_metrics=[]    → Issue #1394 (T3): bewusste Leerauswahl (Fall B)
                             → "" (keine Zeile). Weder die generische
                             "ähnliches Wetter"-Aussage noch eine auf
                             abgewaehlte Groessen gestuetzte Legacy-Aussage
                             (Bug-#800-Garantie bleibt erhalten, siehe Spec).
    selected_metrics=[...] → AC-3: nur ausgewählte Metriken über Spürbarkeitsschwelle,
                             max. 4–6 Treffer nach |avg_delta| absteigend sortiert.
                             wind_chill verdrängt temperature wenn beide über Schwelle (AC-5).

    Rückgabe "" wenn comparison None/keine entries.
    """
    if comparison is None:
        return ""
    # AC-1/2 (#911): Override-Summary für Test-Komfort-Konstruktor
    if getattr(comparison, "_summary_override", None):
        return comparison._summary_override
    if not comparison.entries:
        return ""

    if selected_metrics is None:
        return _summarize_legacy(comparison, lang)
    if not selected_metrics:
        return ""

    return _summarize_metric_driven(comparison, selected_metrics, lang)


def _summarize_legacy(comparison: "DayComparison", lang: Lang = "de") -> str:
    """Backward-Compat (AC-4): exakt bisherige temp+precip-Logik."""
    from output.metric_format import vortag_richtung  # Grenzen im Katalog (#4043)

    temp_deltas = [
        e.temp_max.delta for e in comparison.entries
        if e.temp_max.delta is not None
    ]
    precip_deltas = [
        e.precip_sum.delta for e in comparison.entries
        if e.precip_sum.delta is not None
    ]

    temp_word: Optional[str] = None  # None = keine Daten oder ähnlich temperiert
    if temp_deltas:
        avg_temp = sum(temp_deltas) / len(temp_deltas)
        richtung = vortag_richtung("temperature", avg_temp)
        if richtung is not None:
            temp_word = _direction_word("temperature", richtung, lang)

    rain_word: Optional[str] = None
    if precip_deltas:
        sum_precip = sum(precip_deltas)
        richtung = vortag_richtung("precipitation", sum_precip)
        if richtung is not None:
            rain_word = _direction_word("precipitation", richtung, lang)

    words = [w for w in (temp_word, rain_word) if w is not None]
    if not words:
        return t("vergleich.vortag.aehnlich", lang)
    return _summary_sentence(words, lang)


_SALIENCE_FACTOR = 0.6

# Issue #896: Anzeige-Salienz für die Vortags-Zeile, entkoppelt vom Alert-Katalog
# (metric_catalog.default_change_threshold). Seit #889/ADR-0010 ist der Katalog-Wert für
# Vorboten-Metriken None (kein Alert-Trigger) — das ist korrekt für Alerts, aber ungeeignet
# als Anzeige-Schwelle: der _get_threshold-Fallback (3.0) macht die Vortags-Zeile für
# %-Metriken (humidity, cloud_total) zu geschwätzig. Werte = effektiver Stand vor #889.
_DISPLAY_SALIENCE_OVERRIDES: dict[str, float] = {
    "humidity": 12.0,
    "rain_probability": 12.0,
    "cloud_total": 18.0,
    "pressure": 6.0,
    "wind_chill": 3.0,
    "dewpoint": 3.0,
}


def _get_threshold(metric_id: str) -> float:
    """Spürbarkeitsschwelle aus MetricCatalog × _SALIENCE_FACTOR; Fallback 3.0.

    Wirkt ausschließlich im Anzeige-Pfad der Vortags-Zeile.
    metric_catalog.default_change_threshold bleibt unverändert (AC-6).
    Issue #896: Vorboten-Metriken nutzen eine entkoppelte Anzeige-Salienz.
    """
    if metric_id in _DISPLAY_SALIENCE_OVERRIDES:
        return _DISPLAY_SALIENCE_OVERRIDES[metric_id]
    try:
        from app.metric_catalog import get_metric
        m = get_metric(metric_id)
        if m.default_change_threshold is not None:
            return float(m.default_change_threshold) * _SALIENCE_FACTOR
    except Exception:
        pass
    return 3.0


def _summarize_metric_driven(
    comparison: "DayComparison",
    selected_metrics: List[str],
    lang: Lang = "de",
) -> str:
    """AC-3: metrik-getriebenes, relevanz-gefiltertes Summary."""
    words = _salient_words(comparison, selected_metrics, lang)
    if not words:
        return t("vergleich.vortag.aehnlich", lang)
    return _summary_sentence(words, lang)


def _salient_words(
    comparison: "DayComparison", selected_metrics: List[str], lang: Lang = "de",
) -> List[str]:
    """Richtungswoerter der spuerbar veraenderten Metriken (max. 6, nach
    |delta| absteigend); leer = keine spuerbare Veraenderung."""
    # Durchschnittsdelta pro Metrik über alle Segmente berechnen
    avg_deltas: List[tuple[str, float]] = []
    for mid in selected_metrics:
        attr = _METRIC_ID_TO_ENTRY_ATTR.get(mid)
        if attr is None:
            continue
        vals = [
            getattr(e, attr).delta
            for e in comparison.entries
            if getattr(e, attr, None) is not None
            and getattr(e, attr).delta is not None
        ]
        if not vals:
            continue
        avg = sum(vals) / len(vals)
        avg_deltas.append((mid, avg))

    # Relevanz-Filter: |avg| >= Schwelle
    salient: List[tuple[str, float]] = []
    for mid, avg in avg_deltas:
        if mid == "thunder":
            # Thunder nur bei echter Level-Änderung (ordinal-Delta != 0)
            if abs(avg) >= 0.5:
                salient.append((mid, avg))
        else:
            thr = _get_threshold(mid)
            if abs(avg) >= thr:
                salient.append((mid, avg))

    # AC-5: wind_chill verdrängt temperature wenn beide über Schwelle
    mid_set = {m for m, _ in salient}
    if "wind_chill" in mid_set and "temperature" in mid_set:
        salient = [(m, d) for m, d in salient if m != "temperature"]

    # Nach |delta| absteigend sortieren, max. 6 nehmen
    salient.sort(key=lambda x: abs(x[1]), reverse=True)
    salient = salient[:6]

    return [_direction_word(mid, avg > 0, lang) for mid, avg in salient]


def summarize_orte_vortag(
    comparison: Optional["DayComparison"], selected_metrics: List[str], *, lang: Lang = "de",
    ort: Optional[str] = None,
) -> str:
    """Issue #3342: Vortag-Zeile EINES Ortes (``Ort: waermer und windiger``).

    ``ort=None`` (Abo mit genau einem Ort) laesst den Namen weg. Leere Auswahl
    oder fehlender Vergleich = ``""`` (kein Block). Keine spuerbare Aenderung =
    ``aehnliches Wetter``. Keine Zeitwoerter (stimmt im Morgen- und Abend-Slot)."""
    if comparison is None or not comparison.entries or not selected_metrics:
        return ""
    words = _salient_words(comparison, list(selected_metrics), lang)
    if not words:
        text = t("vergleich.vortag.orte.aehnlich", lang)
    else:
        und = f" {t('vergleich.vortag.und', lang)} "
        text = und.join(words) if len(words) <= 2 else ", ".join(words[:-1]) + und + words[-1]
    return text if ort is None else t("vergleich.vortag.orte.zeile", lang, ort=ort, text=text)


def _direction(delta: float, key: str) -> ComparisonDirection:
    """Richtung anhand der Metrik-Semantik."""
    if key in _NEUTRAL:
        return ComparisonDirection.EQUAL
    if abs(delta) < _FLOAT_EPS:
        return ComparisonDirection.EQUAL
    if key in _LOWER_IS_BETTER:
        return ComparisonDirection.BETTER if delta < 0 else ComparisonDirection.WORSE
    return ComparisonDirection.EQUAL  # Fallback: unbekannte Metrik neutral


def _float_delta(today_val: Optional[float], yday_val: Optional[float], key: str) -> MetricDelta:
    if today_val is None or yday_val is None:
        return MetricDelta(delta=None, direction=ComparisonDirection.MISSING)
    delta = today_val - yday_val
    return MetricDelta(delta=delta, direction=_direction(delta, key))


def _thunder_delta(
    today_level: Optional["ThunderLevel"],
    yday_level: Optional["ThunderLevel"],
) -> MetricDelta:
    if today_level is None or yday_level is None:
        return MetricDelta(delta=None, direction=ComparisonDirection.MISSING)
    # Issue #1214 Scheibe 6: kanonische Ordnungsquelle statt lokalem Dict.
    # Der .value-Normalisierungs-Ausdruck bleibt (str-Enum-Hash-Aequivalenz
    # macht ihn technisch redundant, aber verhaltensneutral in beide Richtungen).
    from output.metric_format import thunder_ordinal
    today_ord = thunder_ordinal(today_level.value if hasattr(today_level, "value") else today_level)
    yday_ord = thunder_ordinal(yday_level.value if hasattr(yday_level, "value") else yday_level)
    delta = today_ord - yday_ord
    return MetricDelta(delta=float(delta), direction=_direction(float(delta), "thunder"))


def _missing_entry(segment_id: int) -> DayComparisonEntry:
    """Eintrag wenn das Segment gestern nicht existierte."""
    m = MetricDelta(delta=None, direction=ComparisonDirection.MISSING)
    return DayComparisonEntry(
        segment_id=segment_id,
        temp_min=m,
        temp_max=m,
        wind_max=m,
        gust_max=m,
        precip_sum=m,
        thunder=m,
    )


def _entry_from_summaries(sid: int, t, y) -> DayComparisonEntry:
    """Delta-Eintrag aus zwei Tagesaggregaten (geteilt Trip-Segment/Orte, #3342)."""
    return DayComparisonEntry(
        segment_id=sid,
        temp_min=_float_delta(t.temp_min_c, y.temp_min_c, "temp_min_c"),
        temp_max=_float_delta(t.temp_max_c, y.temp_max_c, "temp_max_c"),
        wind_max=_float_delta(t.wind_max_kmh, y.wind_max_kmh, "wind_max_kmh"),
        gust_max=_float_delta(t.gust_max_kmh, y.gust_max_kmh, "gust_max_kmh"),
        precip_sum=_float_delta(t.precip_sum_mm, y.precip_sum_mm, "precip_sum_mm"),
        thunder=_thunder_delta(t.thunder_level_max, y.thunder_level_max),
        # AC-3: neue Metriken aus SegmentWeatherSummary
        wind_chill_min=_float_delta(t.wind_chill_min_c, y.wind_chill_min_c, "wind_chill_min_c"),
        cloud_avg=_float_delta(
            float(t.cloud_avg_pct) if t.cloud_avg_pct is not None else None,
            float(y.cloud_avg_pct) if y.cloud_avg_pct is not None else None,
            "cloud_avg_pct",
        ),
        uv_index_max=_float_delta(t.uv_index_max, y.uv_index_max, "uv_index_max"),
        sunshine_sum=_float_delta(t.sunny_hours, y.sunny_hours, "sunny_hours"),
        pop_max=_float_delta(
            float(t.pop_max_pct) if t.pop_max_pct is not None else None,
            float(y.pop_max_pct) if y.pop_max_pct is not None else None,
            "pop_max_pct",
        ),
        visibility_min=_float_delta(
            float(t.visibility_min_m) if t.visibility_min_m is not None else None,
            float(y.visibility_min_m) if y.visibility_min_m is not None else None,
            "visibility_min_m",
        ),
        dewpoint_avg=_float_delta(t.dewpoint_avg_c, y.dewpoint_avg_c, "dewpoint_avg_c"),
        freezing_level=_float_delta(
            float(t.freezing_level_m) if t.freezing_level_m is not None else None,
            float(y.freezing_level_m) if y.freezing_level_m is not None else None,
            "freezing_level_m",
        ),
        humidity_avg=_float_delta(
            float(t.humidity_avg_pct) if t.humidity_avg_pct is not None else None,
            float(y.humidity_avg_pct) if y.humidity_avg_pct is not None else None,
            "humidity_avg_pct",
        ),
        pressure_avg=_float_delta(t.pressure_avg_hpa, y.pressure_avg_hpa, "pressure_avg_hpa"),
    )


class DayComparisonService:
    """Berechnet Deltas zwischen heutiger und gestriger Wettervorhersage."""

    def compare(
        self,
        today: List["SegmentWeatherData"],
        yesterday: List["SegmentWeatherData"],
    ) -> DayComparison:
        """
        Vergleicht zwei SegmentWeatherData-Listen segment-weise.
        Matching über segment_id. Segmente die gestern fehlen → MISSING.
        """
        yday_by_id: Dict[int, "SegmentWeatherData"] = {
            seg.segment.segment_id: seg for seg in yesterday
        }

        entries: List[DayComparisonEntry] = []
        for seg_today in today:
            sid = seg_today.segment.segment_id
            seg_yday = yday_by_id.get(sid)

            if seg_yday is None:
                entries.append(_missing_entry(sid))
                continue

            entries.append(_entry_from_summaries(sid, seg_today.aggregated, seg_yday.aggregated))

        return DayComparison(entries=entries)

    def compare_ort(self, heute, gestern) -> DayComparison:
        """Issue #3342: Vergleich zweier Tagesaggregate EINES Ortes."""
        return DayComparison(entries=[_entry_from_summaries(1, heute, gestern)])
