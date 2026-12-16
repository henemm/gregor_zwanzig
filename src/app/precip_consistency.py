"""Niederschlagsart und Wettercode folgen der Temperatur -- die EINE Regel
(Issue #3877, ADR-0139).

Die Quelle rechnet die Temperatur auf die Ortshoehe um, den Wettercode nicht;
Regen bei strengem Frost und Schnee bei Waerme sind die Folge. Nur dieser
eindeutige Widerspruch wird aufgeloest, dazwischen gilt die Quelle.
Gefrierender Regen und ``MIXED`` bleiben immer unangetastet.

Angewendet wird die Regel am Ausgang des Abrufs, nach dem Lueckenfuellen;
danach ist ``wmo_code`` nicht mehr der Rohcode der Quelle.
Reine Domaenenlogik, ohne I/O.
"""
from __future__ import annotations

from typing import TYPE_CHECKING

from app.models import PrecipType

if TYPE_CHECKING:
    from app.models import ForecastDataPoint, NormalizedTimeseries

FROST_UNTER_C = -2.0
WAERME_AB_C = 5.0

#: Regen-Code -> Schnee-Code gleicher Staerke. Gewitter (95/96/99) fehlt
#: bewusst: es gibt keinen Schneegewitter-Code.
REGEN_ZU_SCHNEE = {
    51: 71, 61: 71, 53: 73, 63: 73, 55: 75, 65: 75, 80: 85, 81: 85, 82: 86,
}
SCHNEE_ZU_REGEN = {71: 61, 73: 63, 75: 65, 77: 51, 85: 80, 86: 82}


def _gleiche_punkt_an(dp: "ForecastDataPoint") -> None:
    if dp.wmo_code is None or dp.t2m_c is None:
        return
    if dp.t2m_c < FROST_UNTER_C:
        codes, falsch, richtig = REGEN_ZU_SCHNEE, PrecipType.RAIN, PrecipType.SNOW
    elif dp.t2m_c >= WAERME_AB_C:
        codes, falsch, richtig = SCHNEE_ZU_REGEN, PrecipType.SNOW, PrecipType.RAIN
    else:
        return
    dp.wmo_code = codes.get(dp.wmo_code, dp.wmo_code)
    if dp.precip_type == falsch:
        dp.precip_type = richtig


def gleiche_niederschlagsart_an(
    timeseries: "NormalizedTimeseries",
) -> "NormalizedTimeseries":
    """Gleicht ``wmo_code`` und eine vorhandene ``precip_type`` je Datenpunkt an
    die Temperatur an (in-place, idempotent). Legt nie eine Art neu an; Punkte
    ohne Wettercode oder ohne Temperatur bleiben unberuehrt."""
    for dp in timeseries.data:
        _gleiche_punkt_an(dp)
    return timeseries
