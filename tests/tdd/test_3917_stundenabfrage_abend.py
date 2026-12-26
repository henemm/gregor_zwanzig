"""TDD RED -- Issue #3917: Stundenabfrage per Befehl zeigt die Abendstunden,
wenn das Wettermodell zwischen Ankunft und Ortsmitternacht endet.

SPEC: docs/specs/fast/fix-3917-stundenabfrage-abend.md (AC-1 bis AC-3).

RED-Ursache:
* ``_fetch_and_save_snapshot`` (src/services/trip_command_processor.py) ruft
  ``scheduler._fetch_weather(all_segments)`` OHNE ``ergaenzen_bis``. Die
  Modellende-Ergaenzung (#3904) reicht damit nur bis zum Modellende bzw. zur
  Ankunft; der Snapshot der Befehlsabfrage enthaelt keine Abendstunden, die
  Zeile 22 Uhr mit dem Gewitter fehlt (AC-1).
* ``_handle_hours_drilldown`` traegt fuer die Gewitterspalte das Fehlzeichen
  „—“ -- dasselbe Zeichen, das fuer gemessenes „kein Gewitter“ (Stufe NONE)
  steht. Ein fehlender Gewitterwert liest sich als stille Entwarnung (AC-2).
* AC-3 (NONE bleibt „—“) ist Regressionsschutz und darf schon gruen sein.

Mock-frei: echter ``Trip`` ueber ``save_trip``, echte Segment-Umwandlung des
Zeitplaners, echter ``WeatherSnapshotService``-Roundtrip unter der isolierten
Datenwurzel (autouse ``_isolate_data_root``), echter
``TripCommandProcessor().process``. Einzig der Netzabruf ``_fetch_weather``
wird durch eine ECHTE Unterklasse des Zeitplaners ersetzt, deren Signatur
``ergaenzen_bis`` kennt und die eine Reihe genau bis zur uebergebenen Grenze
liefert (ohne Grenze: bis zum Modellende 20 Uhr Ortszeit). Alle Daten erfunden.
"""
from __future__ import annotations

import uuid
from datetime import date, datetime, time, timedelta, timezone
from typing import Optional

from app.loader import get_snapshots_dir, save_trip
from app.models import (
    ForecastDataPoint,
    ForecastMeta,
    NormalizedTimeseries,
    Provider,
    SegmentWeatherData,
    SegmentWeatherSummary,
    ThunderLevel,
)
from app.trip import Stage, Trip, Waypoint
from services.trip_command_processor import (
    InboundMessage,
    TripCommandProcessor,
    _fetch_and_save_snapshot,
    _thunder_words,
)
from services.trip_report_scheduler import TripReportSchedulerService
from utils.timezone import tz_for_coords

from tests.helpers.adhoc_metrik_fixtures import (
    lege_trip_an,
    sende,
    standard_felder,
    stundenzeilen,
)

#: Erfundener Ort in den französischen Alpen (Europe/Paris, nicht UTC).
ORT_LAT, ORT_LON = 45.0, 6.5
TZ = tz_for_coords(ORT_LAT, ORT_LON)

#: Modellende des Erstmodells (Ortszeit, am Zieltag „morgen“).
MODELLENDE_STUNDE = 20
#: Stunde, zu der das Ergaenzungsmodell ein Gewitter meldet (Ortszeit).
GEWITTER_STUNDE = 22


def _lokal(tag: date, stunde: int) -> datetime:
    return datetime.combine(tag, time(0), tzinfo=TZ) + timedelta(hours=stunde)


class _ZeitplanerMitErgaenzung(TripReportSchedulerService):
    """ECHTE Unterklasse: nur der Netzabruf ist ersetzt.

    Die Reihe beginnt heute 00:00 Ortszeit (Ort des Ziels) und endet ohne
    ``ergaenzen_bis`` am Modellende (morgen 20:00), mit ``ergaenzen_bis`` an
    genau dieser Grenze. Hinter dem Modellende traegt das Ergaenzungsmodell um
    22 Uhr ein Gewitter (HIGH), sonst gemessen „kein Gewitter“ (NONE).
    """

    aufrufe: list = []

    def _fetch_weather(self, segments, ergaenzen_bis: Optional[datetime] = None):
        type(self).aufrufe.append(ergaenzen_bis)
        letztes = segments[-1]
        heute = datetime.now(tz=TZ).date()
        morgen = heute + timedelta(days=1)
        ende = ergaenzen_bis or _lokal(morgen, MODELLENDE_STUNDE)
        punkte = []
        ts = _lokal(heute, 0)
        while ts < ende:
            lokal = ts.astimezone(TZ)
            gewitter = (
                ThunderLevel.HIGH
                if lokal.date() == morgen and lokal.hour == GEWITTER_STUNDE
                else ThunderLevel.NONE
            )
            punkte.append(ForecastDataPoint(
                ts=ts.astimezone(timezone.utc),
                t2m_c=12.0, wind10m_kmh=15.0, precip_1h_mm=0.0,
                thunder_level=gewitter,
            ))
            ts += timedelta(hours=1)
        return [SegmentWeatherData(
            segment=letztes,
            timeseries=NormalizedTimeseries(
                meta=ForecastMeta(provider=Provider.OPENMETEO, model="test",
                                  grid_res_km=0.0),
                data=punkte,
            ),
            aggregated=SegmentWeatherSummary(
                temp_min_c=12.0, temp_max_c=12.0,
                thunder_level_max=ThunderLevel.HIGH,
                wind_max_kmh=15.0, precip_sum_mm=0.0, pop_max_pct=10,
            ),
            fetched_at=datetime.now(tz=timezone.utc),
            provider=Provider.OPENMETEO.value,
        )]


def _trip(trip_id: str, heute: date) -> Trip:
    """Zwei Etappen (heute, morgen), Ankunft jeweils 16:00 Ortszeit."""
    return Trip(
        id=trip_id,
        name=f"Abendweg {trip_id[-6:]}",
        stages=[
            Stage(id=f"S{i}", name=f"Etappe {i}", date=heute + timedelta(days=i),
                  waypoints=[
                      Waypoint(id=f"W{i}{n}", name=f"Punkt {n}",
                               lat=ORT_LAT + 0.02 * n, lon=ORT_LON + 0.02 * n,
                               elevation_m=1000.0 + 100 * n,
                               arrival_calculated=zeit)
                      for n, zeit in enumerate(("08:00", "16:00"))
                  ])
            for i in range(2)
        ],
    )


def _zeile(body: str, stunde: int) -> Optional[str]:
    for z in stundenzeilen(body):
        if z.strip().startswith(f"{stunde:02d}"):
            return z
    return None


def _gewitterzelle(zeile: str) -> str:
    """Letzte Zelle der Stundenzeile = Gewitterspalte (Breite 0, rstrip)."""
    return zeile.rstrip().rsplit(None, 1)[-1]


# ===========================================================================
# AC-1 -- Abendstunden nach Modellende im Snapshot der Befehlsabfrage
# ===========================================================================

def test_ac1_stundenabfrage_morgen_zeigt_gewitter_um_22_uhr_nach_modellende(monkeypatch):
    """AC-1 GIVEN das Wettermodell endet morgen 20 Uhr Ortszeit, Ankunft 16 Uhr,
    das Ergaenzungsmodell meldet fuer 22 Uhr ein Gewitter WHEN der Nutzer die
    Stundenabfrage „morgen“ per Befehl ausloest und der Snapshot neu geladen
    wird THEN zeigt die Zeile 22 Uhr das Gewitter und nicht „—“.
    """
    monkeypatch.setattr(_ZeitplanerMitErgaenzung, "aufrufe", [])
    monkeypatch.setattr(
        "services.trip_report_scheduler.TripReportSchedulerService",
        _ZeitplanerMitErgaenzung,
    )
    user_id = f"tdd-3917-ac1-{uuid.uuid4().hex[:6]}"
    jetzt = datetime.now(tz=timezone.utc)
    heute = jetzt.astimezone(TZ).date()
    trip = _trip(f"trip-3917-{uuid.uuid4().hex[:6]}", heute)
    save_trip(trip, user_id)
    assert not (get_snapshots_dir(user_id) / f"{trip.id}.json").exists()

    # Neu laden wie der Befehlsweg (`_handle_query`), danach die Stundenabfrage.
    _fetch_and_save_snapshot(trip=trip, user_id=user_id, today=heute,
                             tomorrow=heute + timedelta(days=1))
    assert _ZeitplanerMitErgaenzung.aufrufe, (
        "Testaufbau: der Zeitplaner-Ersatz wurde nicht gerufen")

    result = TripCommandProcessor().process(InboundMessage(
        trip_name=trip.name, body="### dd_hours_tomorrow",
        sender="wanderer@example.invalid", channel="email",
        received_at=jetzt, user_id=user_id,
    ))
    body = result.confirmation_body or ""
    assert result.success, f"Stundenabfrage ohne Erfolg:\n{body}"

    wort = _thunder_words("de")["HIGH"]
    zeile = _zeile(body, GEWITTER_STUNDE)
    assert zeile is not None, (
        f"AC-1: Zeile {GEWITTER_STUNDE} Uhr fehlt -- der Snapshot der "
        f"Befehlsabfrage endet am Modellende, weil `_fetch_weather` ohne "
        f"`ergaenzen_bis` gerufen wird (Aufrufe: "
        f"{_ZeitplanerMitErgaenzung.aufrufe!r}). Antwort:\n{body}"
    )
    assert wort in zeile and not zeile.rstrip().endswith("—"), (
        f"AC-1: Zeile {GEWITTER_STUNDE} Uhr muss das Gewitter ({wort!r}) "
        f"zeigen, nicht „—“: {zeile!r}"
    )


# ===========================================================================
# AC-2 / AC-3 -- Fehlzeichen der Gewitterspalte
# ===========================================================================

def _gemischt(i: int) -> dict:
    """Gerade Stunden: Gewitterwert fehlt (Temperatur vorhanden); ungerade:
    gemessen „kein Gewitter“ (NONE)."""
    felder = standard_felder(i)
    felder["thunder_level"] = None if i % 2 == 0 else ThunderLevel.NONE
    return felder


def _zeile_mit_temperatur(body: str, i: int) -> str:
    """Zeile des Fixtur-Punkts ``i`` (Temperatur 10+i °C ist je Punkt eindeutig)."""
    treffer = [z for z in stundenzeilen(body) if f" {10 + i}°C" in f" {z.split(None, 1)[1]}"]
    assert treffer, f"Testaufbau: keine Zeile mit {10 + i}°C in:\n{body}"
    return treffer[0]


def test_ac2_fehlender_gewitterwert_zeigt_fragezeichen_statt_strich():
    """AC-2 GIVEN im Snapshot fehlt fuer eine Stunde der Gewitterwert, die
    Temperatur ist vorhanden WHEN die Stundenabfrage diese Stunde ausgibt
    THEN zeigt die Gewitterspalte „?“, nicht „—“ (keine stille Entwarnung).
    """
    fix = lege_trip_an("3917ac2", _gemischt)
    result = sende(fix, "### dd_hours_today", channel="email")
    body = result.confirmation_body or ""
    assert result.success, f"Stundenabfrage ohne Erfolg:\n{body}"

    for i in (2, 4):
        zelle = _gewitterzelle(_zeile_mit_temperatur(body, i))
        assert zelle == "?", (
            f"AC-2: Stunde ohne Gewitterwert muss „?“ zeigen, zeigt {zelle!r} "
            f"(„—“ heisst „kein Gewitter“ = stille Entwarnung). Antwort:\n{body}"
        )


def test_ac3_gemessen_kein_gewitter_bleibt_strich():
    """AC-3 GIVEN fuer eine Stunde ist ausdruecklich „kein Gewitter“ (Stufe
    NONE) gemessen WHEN die Stundenabfrage diese Stunde ausgibt THEN zeigt die
    Gewitterspalte weiterhin „—“.
    """
    fix = lege_trip_an("3917ac3", _gemischt)
    result = sende(fix, "### dd_hours_today", channel="email")
    body = result.confirmation_body or ""
    assert result.success, f"Stundenabfrage ohne Erfolg:\n{body}"

    for i in (1, 3):
        zelle = _gewitterzelle(_zeile_mit_temperatur(body, i))
        assert zelle == "—", (
            f"AC-3: gemessen „kein Gewitter“ muss „—“ bleiben, zeigt {zelle!r}. "
            f"Antwort:\n{body}"
        )


# ===========================================================================
# Adversary F001 -- Zeitplaner ohne `ergaenzen_bis` bekommt den Parameter nicht
# ===========================================================================

class _ZeitplanerOhneParameter(_ZeitplanerMitErgaenzung):
    """ECHTE Unterklasse mit fester Signatur (wie Stellvertreter/andere
    Anbieter): ``_fetch_weather(self, segments)`` kennt ``ergaenzen_bis`` nicht.
    Ein unbedingtes Durchreichen wuerde hier mit TypeError scheitern, den
    ``_fetch_and_save_snapshot`` still verschluckt -- kein Snapshot."""

    def _fetch_weather(self, segments):
        return super()._fetch_weather(segments)


def test_f001_zeitplaner_ohne_parameter_schreibt_trotzdem_snapshot(monkeypatch):
    """F001 GIVEN ein Zeitplaner, dessen ``_fetch_weather`` keinen Parameter
    ``ergaenzen_bis`` kennt WHEN ``_fetch_and_save_snapshot`` laeuft THEN wird
    der Snapshot geschrieben und die Stundenabfrage „morgen“ liefert Zeilen.
    """
    monkeypatch.setattr(_ZeitplanerMitErgaenzung, "aufrufe", [])
    monkeypatch.setattr(
        "services.trip_report_scheduler.TripReportSchedulerService",
        _ZeitplanerOhneParameter,
    )
    user_id = f"tdd-3917-f001-{uuid.uuid4().hex[:6]}"
    jetzt = datetime.now(tz=timezone.utc)
    heute = jetzt.astimezone(TZ).date()
    trip = _trip(f"trip-3917-{uuid.uuid4().hex[:6]}", heute)
    save_trip(trip, user_id)

    _fetch_and_save_snapshot(trip=trip, user_id=user_id, today=heute,
                             tomorrow=heute + timedelta(days=1))

    assert (get_snapshots_dir(user_id) / f"{trip.id}.json").exists(), (
        "F001: kein Snapshot geschrieben -- `ergaenzen_bis` wurde an einen "
        "`_fetch_weather` ohne diesen Parameter gereicht (TypeError still "
        "verschluckt)."
    )
    result = TripCommandProcessor().process(InboundMessage(
        trip_name=trip.name, body="### dd_hours_tomorrow",
        sender="wanderer@example.invalid", channel="email",
        received_at=jetzt, user_id=user_id,
    ))
    body = result.confirmation_body or ""
    assert result.success and stundenzeilen(body), (
        f"F001: Stundenabfrage ohne Zeilen:\n{body}")
