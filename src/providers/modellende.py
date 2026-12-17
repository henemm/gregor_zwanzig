"""Stunden hinter dem Modellende aus dem naechsten Modell (#3901, ADR-0141).

Jedes Open-Meteo-Modell reicht nur bis zu einem festen Vorhersageende; dahinter
liefert der Endpunkt Stunden ohne Werte. Das ist kein Ausfall (ADR-0018): die
fehlenden Stunden kommen still aus dem naechsten Modell der Rangfolge.

Hier liegt die Regel (wo endet das Modell, wer darf ergaenzen, wessen Reihe
gewinnt) ohne Netz; Abruf und Zusammenfuehren bleiben beim Anbieter.

SPEC: docs/specs/modules/orte_ausblick_tagesfenster_vollstaendig.md
"""
from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING, Callable, Iterable, List, Optional, Tuple

from utils.timezone import to_utc

if TYPE_CHECKING:
    from app.models import ForecastDataPoint, NormalizedTimeseries

# (Modell-Kennung, Gitterweite in km, Endpunkt) wie `_candidate_models()`.
Kandidat = Tuple[str, float, str]

# ICON-D2 reicht nur 48 h: hinter einem Modellende liefert `/v1/dwd-icon`
# ICON-EU-Werte. Kennung und CAPE-Leiter muessen dazu passen.
_NIE_ERGAENZUNG = frozenset({"icon_d2"})


def modellende(reihe: "NormalizedTimeseries") -> Optional[datetime]:
    """Zeitpunkt des letzten Temperaturwerts; ``None`` = gar keiner."""
    return max((dp.ts for dp in reihe.data if dp.t2m_c is not None), default=None)


def punkte_hinter_modellende(
    reihe: "NormalizedTimeseries", bis: Optional[datetime] = None,
) -> List["ForecastDataPoint"]:
    """Datenpunkte nach dem Modellende bis einschliesslich ``bis`` (angefragtes
    Ende, ohne Zone = UTC); ohne jeden Temperaturwert alle. Die Antwort reicht
    immer bis zum Ende des UTC-Tags, einen Abruf wert ist nur der angefragte Teil."""
    ende = modellende(reihe)
    grenze = to_utc(bis).replace(tzinfo=None) if bis is not None else None
    return [dp for dp in reihe.data
            if (ende is None or dp.ts > ende) and (grenze is None or dp.ts <= grenze)]


def ergaenzungs_kandidaten(
    modelle: Iterable[Kandidat], befragte_endpunkte: Iterable[str],
) -> List[Kandidat]:
    """Modelle der Rangfolge, deren Endpunkt noch nicht befragt wurde."""
    gesehen = set(befragte_endpunkte)
    kandidaten: List[Kandidat] = []
    for modell in modelle:
        if modell[0] in _NIE_ERGAENZUNG or modell[2] in gesehen:
            continue
        gesehen.add(modell[2])
        kandidaten.append(modell)
    return kandidaten


def abdeckende_reihe(
    kandidaten: Iterable[Kandidat], fehlend: List["ForecastDataPoint"],
    abrufen: Callable[[Kandidat], Optional["NormalizedTimeseries"]],
) -> Optional["NormalizedTimeseries"]:
    """Erste Reihe, die alle fehlenden Stunden abdeckt; sonst die am weitesten
    reichende, ``None`` wenn keine hinter das Modellende kommt. Je Kandidat ein
    Abruf (``abrufen`` liefert ``None`` bei einem Fehlschlag)."""
    beste, bestes_ende = None, None
    for kandidat in kandidaten:
        reihe = abrufen(kandidat)
        ende = modellende(reihe) if reihe is not None else None
        if ende is None or ende < fehlend[0].ts:
            continue
        if bestes_ende is None or ende > bestes_ende:
            beste, bestes_ende = reihe, ende
        if ende >= fehlend[-1].ts:
            break
    return beste
