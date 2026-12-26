"""Telegram-Live-Fixture nimmt den Ortstag des Trips, nicht den Kalendertag
des Testprozesses (Issue #3939).

Der Testprozess läuft bewusst in ``America/St_Johns`` (UTC-3:30, Wächter
#1402). Zwischen 00:00 und 03:30 UTC liegt sein Kalendertag einen Tag hinter
dem Ortstag des Fixture-Trips (Korsika, Europe/Paris). Vorher legte die
Fixture Etappen für ``date.today()`` (Prozesstag) an, ``morgen`` fehlte und
der Live-Lauf meldete "noch keine Wetterdaten".

Deterministisch, ohne Netz, ``data_dir=tmp_path``; die Uhr wird allein über
den Parameter ``jetzt`` gestellt (keine Mocks, kein ``patch``).
"""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import pytest

from tests.tdd import _telegram_live_fixture as fx

CHAT_ID = "3939000001"

# 01:30 UTC: Ortstag (Europe/Paris, 02:30) = 26.12., Prozesstag
# (America/St_Johns, 22:00) = 25.12.
NACHT = datetime(2026, 12, 26, 1, 30, tzinfo=timezone.utc)
# 12:00 UTC: Prozess- und Ortstag identisch (26.12.).
MITTAG = datetime(2026, 12, 26, 12, 0, tzinfo=timezone.utc)
ORTSTAG = date(2026, 12, 26)


def _etappen_tage(trip) -> set[date]:
    return {s.date for s in trip.stages}


def test_nacht_zeitpunkt_liegt_im_prozess_einen_tag_zurueck():
    """Vorbedingung des Szenarios: der Prozesstag weicht nachts wirklich ab."""
    prozesstag = NACHT.astimezone(ZoneInfo("America/St_Johns")).date()
    assert prozesstag == ORTSTAG - timedelta(days=1)


@pytest.mark.parametrize("jetzt", [NACHT, MITTAG], ids=["0130utc", "1200utc"])
def test_ortstag_helfer_liefert_kalendertag_am_trip_ort(jetzt):
    """AC-1/AC-2: der Helfer rechnet in die Ortszone des Trips um."""
    assert fx._ortstag(jetzt) == ORTSTAG


@pytest.mark.parametrize("jetzt", [NACHT, MITTAG], ids=["0130utc", "1200utc"])
def test_fixture_trip_hat_etappen_fuer_ortstag_heute_und_morgen(tmp_path, jetzt):
    """AC-1 (Nacht) und AC-2 (Mittag): Etappen für Ortstag heute + morgen,
    Trip am Ortstag aktiv."""
    data_dir = str(tmp_path)
    user_id = fx.ensure_test_user_with_active_trip(
        chat_id=CHAT_ID, data_dir=data_dir, jetzt=jetzt
    )

    trip = fx.active_trip_for(user_id=user_id, data_dir=data_dir, jetzt=jetzt)
    assert trip is not None, "Trip muss am Ortstag als aktiv gelten"
    tage = _etappen_tage(trip)
    assert ORTSTAG in tage, f"Etappe für Ortstag heute fehlt: {sorted(tage)}"
    assert ORTSTAG + timedelta(days=1) in tage, (
        f"Etappe für Ortstag morgen fehlt: {sorted(tage)}"
    )
    assert trip.start_date <= ORTSTAG <= trip.end_date


@pytest.mark.parametrize("jetzt", [NACHT, MITTAG], ids=["0130utc", "1200utc"])
def test_snapshot_zieltag_folgt_dem_ortstag(tmp_path, jetzt):
    """AC-3: auch der Zieltag der Wetterablage stammt aus dem Ortstag."""
    data_dir = str(tmp_path)
    user_id = fx.ensure_test_user_with_active_trip(
        chat_id=CHAT_ID, data_dir=data_dir, jetzt=jetzt
    )
    trip = fx.active_trip_for(user_id=user_id, data_dir=data_dir, jetzt=jetzt)
    assert trip is not None

    assert fx._snapshot_zieltag(trip, jetzt) == ORTSTAG


def test_zweiter_aufruf_in_der_nacht_bleibt_beim_ortstag(tmp_path):
    """Idempotenz auch nachts: ein zweiter Aufruf zum selben Zeitpunkt hält die
    Etappen auf Ortstag heute + morgen."""
    data_dir = str(tmp_path)
    fx.ensure_test_user_with_active_trip(chat_id=CHAT_ID, data_dir=data_dir, jetzt=NACHT)
    user_id = fx.ensure_test_user_with_active_trip(
        chat_id=CHAT_ID, data_dir=data_dir, jetzt=NACHT
    )
    trip = fx.active_trip_for(user_id=user_id, data_dir=data_dir, jetzt=NACHT)
    assert trip is not None
    assert {ORTSTAG, ORTSTAG + timedelta(days=1)} <= _etappen_tage(trip)
