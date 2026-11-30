"""F12: Großwetterlage / Stabilitäts-Label (Issue #122, refactored #479).

SPEC: docs/specs/modules/issue_479_f12_confidence_refactor.md v1.0

Berechnet das synoptische Stabilitäts-Label (STABIL / WECHSELHAFT / FRAGIL)
aus den bereits vorhandenen `confidence_pct_min`-Werten der Folge-Etappen.
Kein separater Z500-API-Call mehr — die Daten kommen aus dem regulären
Open-Meteo-Ensemble-Spread, der ohnehin pro Trip einmal abgerufen wird.

Label-Mapping (analog C-Token, SMS-Format §3.4b):
- confidence_pct >= 75 -> STABIL
- 50 <= confidence_pct < 75 -> WECHSELHAFT
- confidence_pct < 50 -> FRAGIL
"""
from __future__ import annotations

import logging
from datetime import date
from typing import TYPE_CHECKING, Iterable, Mapping, Optional

from app.models import StabilityResult

if TYPE_CHECKING:
    from app.trip import Trip

logger = logging.getLogger("weather_pattern")


def compute_stability(
    values: Iterable[Optional[int]],
) -> Optional[StabilityResult]:
    """Leitet das Stabilitäts-Label aus Konfidenz-Werten ab.

    Args:
        values: Konfidenz-Prozentwerte (typischerweise
            `SegmentWeatherSummary.confidence_pct_min`). `None`-Werte
            werden ignoriert.

    Returns:
        `StabilityResult` mit `label` und `confidence_pct = min(valid)`,
        oder `None` wenn keine gültigen Werte vorhanden sind.
    """
    valid = [v for v in values if v is not None]
    if not valid:
        return None
    agg = min(valid)
    if agg >= 75:
        label = "STABIL"
    elif agg >= 50:
        label = "WECHSELHAFT"
    else:
        label = "FRAGIL"
    return StabilityResult(label=label, confidence_pct=agg)


class WeatherPatternService:
    """Berechnet `StabilityResult` für einen Trip aus vorhandenen Konfidenz-Daten."""

    def compute_for_trip(
        self,
        trip: "Trip",
        target_date: date,
        konfidenz_je_etappe: Mapping[date, Optional[int]],
    ) -> Optional[StabilityResult]:
        """Leitet das WL-Label aus der Konfidenz der Folge-Etappen ab (#3396).

        Die Konfidenz stammt je Folge-Etappe aus deren eigenem Abruf samt
        Ensemble (Trend-Zeile ``confidence_pct_min`` bzw. Fallback-Abruf des
        Schedulers). Die heutige Etappe trägt nur Konfidenz im eigenen
        Segmentfenster (#288/#1983) und fließt NICHT ein. Zuordnung über das
        Ortsdatum der Etappe (``stage.date``), nie über ``dp.ts.date()``
        (UTC-Tag gegen Ortstag, #3546).

        Args:
            trip: Trip-Objekt (für `get_future_stages`).
            target_date: aktuelles Briefing-Datum (Ortstag).
            konfidenz_je_etappe: Ortsdatum der Folge-Etappe -> Konfidenz
                (``None`` = kein Wert). Etappen jenseits des
                Vorhersagehorizonts fehlen hier.

        Returns:
            `StabilityResult` (Minimum der bis zu 3 nächsten Folge-Etappen,
            Schwellen 75/50) oder `None`, wenn es keine Folge-Etappe gibt
            (letzte Etappe) oder keine dieser Etappen einen Wert trägt.
        """
        try:
            future_stages = trip.get_future_stages(from_date=target_date)
            if not future_stages:
                return None
            values = [
                konfidenz_je_etappe.get(stage.date) for stage in future_stages[:3]
            ]
            return compute_stability(values)
        except Exception as e:  # pragma: no cover — defensive
            logger.debug("WeatherPatternService.compute_for_trip failed: %s", e)
            return None
