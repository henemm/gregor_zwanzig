"""Gemeinsame Test-Naht der Tests zu #3908 (Blitzpotenzial der Ausblickstage aus ICON-EU).

Spec: docs/specs/modules/ausblick_blitzpotenzial_icon_eu.md

ICON-D2 (`de_direct`) und ICON-EU (`eu_direct`) laufen als ECHTE Anbieter gegen lokale
HTTP-Dienste im Adressschema der neuen Ablage (`tests/_dwd_neue_ablage.py`); ersetzt ist
nur die Adresse (`BASE_URL`). Météo-France (`fr_direct`) ueber `tests/helpers/gewitterquellen`.
Kein Mock()/patch(); `monkeypatch` setzt nur Adressen, Konstanten und die Anbieter-
Registry (Muster `test_gewitter_teilausfall_3909.py`, `test_3901_modellende_ergaenzung.py`).
"""
from __future__ import annotations

from contextlib import ExitStack, contextmanager
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from typing import Callable, Iterable, Optional, Union

import numpy as np

from _dwd_neue_ablage import Abruf, ablage_server, konstante_datei, kunst_gitter, werte_datei
from app.config import Location
from app.models import ForecastDataPoint, ForecastMeta, NormalizedTimeseries, Provider

BERLIN = Location(latitude=52.52, longitude=13.40, name="Berlin")          # DE_ALPEN, ohne GeoSphere
GARMISCH = Location(latitude=47.49, longitude=11.09, name="Garmisch")      # DE_ALPEN
ABRUZZEN = Location(latitude=41.8125, longitude=13.375, name="Abruzzen")   # EU_REST (eu_direct)
KORSIKA = Location(latitude=42.0, longitude=9.0, name="Korsika")           # FR (fr_direct)
TOKIO = Location(latitude=35.68, longitude=139.69, name="Tokio")           # ausserhalb ICON-EU

#: Leitfelder am Punkt: ICON-D2 Stundenmaximum, ICON-EU-Signal `lpi`, Météo-France.
LPI_MAX = "lightning_potential_max_lpi_jkg"
LPI = "lightning_potential_lpi_jkg"
BLITZDICHTE = "lightning_density_per_km2_3h"
LEITFELDER = (LPI_MAX, LPI, BLITZDICHTE)

#: Antwort je Datei: Zahl = ueberall dieser Wert, `None` = 404, sonst Callable.
Vorgabe = Union[float, None, Callable[[Abruf, object], object]]


def naiv(ts: datetime) -> datetime:
    return ts.astimezone(timezone.utc).replace(tzinfo=None) if ts.tzinfo else ts


def ziel(abruf: Abruf) -> datetime:
    """Gueltigkeitszeitpunkt (naiv UTC) einer DWD-Datei aus Lauf und Zeitschritt."""
    return datetime.strptime(abruf.lauf, "%Y%m%d%H") + timedelta(hours=abruf.stunde)


def _antwort(vorgabe: Vorgabe, gitter):
    if callable(vorgabe):
        return lambda abruf: vorgabe(abruf, gitter)
    inhalt = None if vorgabe is None else konstante_datei(gitter, vorgabe)
    return lambda _abruf: inhalt


def je_zelle(gitter, wert_je_ort: Callable[[float, float], float]) -> bytes:
    """Datei mit eigenem Wert je Zelle (fuer zwei Orte mit verschiedenen Werten)."""
    return werte_datei(gitter, np.array([wert_je_ort(la, lo)
                                         for la, lo in zip(gitter.lat, gitter.lon)]))


def nur_lpi(wert_lpi: Callable[[Abruf], Optional[float]], sonst: Optional[float] = 0.0):
    """ICON-EU-Antwort: `lpi_con_max` nach `wert_lpi(abruf)` (None = 404), alle anderen
    Groessen (`cape_ml`, `cape_con`, `cin_ml`) konstant `sonst`."""
    def antwort(abruf: Abruf, gitter):
        wert = wert_lpi(abruf) if abruf.param == "lpi_con_max" else sonst
        return None if wert is None else konstante_datei(gitter, wert)
    return antwort


@contextmanager
def dienste(monkeypatch, *, de: Vorgabe = None, eu: Vorgabe = None,
            de_orte: Iterable[Location] = (), eu_orte: Iterable[Location] = (),
            eu_verzoegerung_s: float = 0.0):
    """Lokale Dienste fuer ICON-D2 und ICON-EU. `.de`/`.eu` sind die Server
    (`datenabrufe` = Datendateien ohne CLAT/CLON, in Abrufreihenfolge)."""
    from providers import dwd, dwd_eu
    from providers import base as registry

    registry._ensure_providers_loaded()

    def ausgefallen():
        raise registry.ProviderRequestError("test", "GeoSphere im Test nicht bedient")

    # Zusatzquelle des Alpenraums: im Test nie am echten Netz.
    monkeypatch.setitem(registry._PROVIDER_FACTORIES, "geosphere", ausgefallen)
    punkte = lambda orte: [(o.latitude, o.longitude) for o in orte]  # noqa: E731
    d2 = kunst_gitter("d2", punkte(de_orte) or [(52.52, 13.40)], halbe_weite=0.1)
    eu_gitter = kunst_gitter("eu", punkte(eu_orte) or [(52.52, 13.40)], halbe_weite=0.2)
    with ExitStack() as stapel:
        s_de = stapel.enter_context(ablage_server(
            monkeypatch, dwd, daten=_antwort(de, d2), gitter=d2))
        s_eu = stapel.enter_context(ablage_server(
            monkeypatch, dwd_eu, daten=_antwort(eu, eu_gitter), gitter=eu_gitter,
            verzoegerung_s=eu_verzoegerung_s))
        yield SimpleNamespace(de=s_de, eu=s_eu, eu_gitter=eu_gitter, d2_gitter=d2)


def reihe_ab(start: datetime, stunden: int) -> NormalizedTimeseries:
    """Reihe ohne Gewittersignal ab `start` (UTC), Wettercode ruhig."""
    from app.models import ThunderLevel

    return NormalizedTimeseries(
        meta=ForecastMeta(provider=Provider.OPENMETEO, model="icon_seamless", grid_res_km=2.2),
        data=[ForecastDataPoint(ts=start + timedelta(hours=i), t2m_c=12.0, wind10m_kmh=9.0,
                                wmo_code=1, thunder_level=ThunderLevel.NONE)
              for i in range(stunden)],
    )


def reihe_ab_jetzt(ab_h: int, stunden: int) -> NormalizedTimeseries:
    """Reihe ab `ab_h` Stunden nach der vollen Stunde jetzt (ausserhalb des 90-min-
    Fensters der Radar-Beobachtung, sobald `ab_h >= 3`)."""
    jetzt = datetime.now(timezone.utc).replace(minute=0, second=0, microsecond=0)
    return reihe_ab(jetzt + timedelta(hours=ab_h), stunden)


def lpi_abrufe(srv) -> list[Abruf]:
    return [a for a in srv.datenabrufe if a.param == "lpi_con_max"]


def stunden(reihe) -> list[datetime]:
    return [naiv(dp.ts) for dp in reihe.data]


def herkunft(reihe) -> set[datetime]:
    """Die neue Herkunft je Stunde (`ForecastMeta.extension_lpi_hours`), naiv UTC."""
    return {naiv(t) for t in reihe.meta.extension_lpi_hours}


def anreichern(reihe, ort: Location) -> NormalizedTimeseries:
    from providers.thunder_enrichment import enrich_thunder

    enrich_thunder(reihe, ort)
    return reihe
