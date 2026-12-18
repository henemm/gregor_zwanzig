"""Live-Test -- #3908: Blitzpotenzial der Ausblickstage aus ICON-EU gegen opendata.dwd.de.

Spec: docs/specs/modules/ausblick_blitzpotenzial_icon_eu.md (AC-14, AC-15; AC-16 ist der
Staging-Nachweis in `/e2e-verify` und steht nicht hier)

Marker `live`: laeuft NICHT im Commit-Gate (`addopts` schliesst `live` aus), nur in der
Live-Schicht (`uv run pytest tests/tdd/test_3908_live.py -m live`). Echte Anbieter,
echtes Netz, keine Attrappen. Vertrag fuer Phase 6: siehe
`test_3908_icon_eu_abruf.py` und `test_3908_anschluss_verlaengerung.py`.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

import httpx
import pytest

from _dwd_neue_ablage import dienst_gitter_lader
from app.config import Location
from tests.tdd._3908_helfer import (
    BERLIN, GARMISCH, LEITFELDER, TOKIO, anreichern, herkunft, naiv, reihe_ab_jetzt,
)

pytestmark = [pytest.mark.live, pytest.mark.timeout(300)]

PARIS = Location(latitude=48.85, longitude=2.35, name="Paris")


def _belegt(dp) -> bool:
    return any(getattr(dp, f) is not None for f in LEITFELDER)


def _punktwert_datei_84(ort: Location) -> tuple[datetime, float]:
    """(Gueltigkeitszeit naiv UTC, Punktwert) der Datei +84 des Hauptlaufs, den die
    Verlaengerung nimmt (erster Kandidat mit veroeffentlichter Datei)."""
    from providers import dwd_eu

    with httpx.Client(timeout=60.0, follow_redirects=True) as client:
        for lauf in dwd_eu._hauptlauf_kandidaten(datetime.now(timezone.utc)):
            antwort = client.get(dwd_eu._build_url(lauf, 84, "lpi_con_max"))
            if antwort.status_code == 404:
                continue
            antwort.raise_for_status()
            wert = dwd_eu._read_point_value(
                antwort.content, ort.latitude, ort.longitude, "lpi_con_max",
                dienst_gitter_lader(client, dwd_eu, lauf))
            return naiv(lauf + timedelta(hours=84)), wert
    pytest.fail("Kein Hauptlauf mit Datei +84 veroeffentlicht")


@pytest.mark.parametrize("ort", [BERLIN, PARIS, GARMISCH], ids=lambda o: o.name)
def test_ac14_96h_mindestens_90_prozent_belegt_und_wert_84_wie_datei(ort):
    """AC-14: GIVEN Berlin, Paris, Garmisch / WHEN eine 96-h-Reihe live angereichert wird /
    THEN tragen mindestens 90 % der Stunden Blitzpotenzial (bzw. Météo-France-
    Blitzdichte), und die Stunde +84 des Hauptlaufs traegt den Punktwert der Datei 84."""
    reihe = anreichern(reihe_ab_jetzt(1, 96), ort)
    quote = sum(_belegt(dp) for dp in reihe.data) / len(reihe.data)
    assert quote >= 0.9, f"{ort.name}: nur {quote:.0%} der Stunden belegt"
    zeit, wert = _punktwert_datei_84(ort)
    stunde = next(dp for dp in reihe.data if naiv(dp.ts) == zeit)
    assert naiv(stunde.ts) in herkunft(reihe)
    assert stunde.lightning_potential_lpi_jkg == pytest.approx(wert)


def test_ac14_tokio_bleibt_unveraendert():
    """AC-14: GIVEN Tokio (ausserhalb ICON-EU) / WHEN live angereichert / THEN kein
    Blitzpotenzial, keine Luecke, keine Herkunft aus der Verlaengerung."""
    reihe = anreichern(reihe_ab_jetzt(1, 96), TOKIO)
    assert not any(_belegt(dp) for dp in reihe.data)
    assert not any(dp.thunder_gap for dp in reihe.data)
    assert reihe.meta.extension_lpi_hours == []


def test_ac15_trip_segment_ab_plus_60h_live_ganz_belegt():
    """AC-15: GIVEN ein Trip-Segment in Berlin ab +60 h / WHEN es live angereichert wird
    / THEN traegt jede Stunde Blitzpotenzial, ohne Luecke."""
    reihe = anreichern(reihe_ab_jetzt(60, 8), BERLIN)
    fehlend = [dp.ts for dp in reihe.data if dp.lightning_potential_lpi_jkg is None]
    assert fehlend == [], f"Stunden ohne Blitzpotenzial: {fehlend}"
    assert not any(dp.thunder_gap for dp in reihe.data)
