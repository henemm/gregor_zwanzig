"""TDD -- Issue #3904: Nachtgewitter im Trip-Ausblick, wenn das Modell zwischen
Ankunft und Ortsmitternacht endet.

SPEC: docs/specs/fast/fix-3904-nachtgewitter-modellende.md (AC-1 bis AC-7).

Der echte ``OpenMeteoProvider`` spricht mit dem lokalen Transport aus #3901
(Antworten in der Form von Open-Meteo, Stunden hinter dem Modellende = ``null``).
Geprüft wird am gerenderten Trip-Bericht (Vorschau-Baustein = Versand-Baustein,
#3128) bzw. an den echten Diensten. Kein Mock()/patch().

Lage (erfundener Trip): Zieltag morgen, Folge-Etappe übermorgen mit Ankunft 16:00
Ortszeit. Das Erstmodell endet am Folgetag um 20:00 Ortszeit, das nächste Modell meldet
um 22:00 Ortszeit ein Gewitter.

Wo der Nachtzusatz sichtbar wird: Der Ausblick (Abendbericht) zeigt in seinen Zellen
nur das Tagesfenster (#1848 A3); den Nachtzusatz trägt die Gewitter-Vorschau, die aus
derselben Ausblickzeile abgeleitet wird (``gewitter_aus_trend``, #1275). Gerendert
steht die Vorschau in der Mail, wenn kein Ausblick im selben Bericht steht (#1313),
z. B. im Morgenbericht; dann kommt sie aus dem Gewitter-Rückfall (AC-2), der über
denselben Abrufweg ``_abrufe_fuer_etappen`` läuft.

Uhr: echt, nicht eingefroren. Unter ``freeze_time`` liefert ``time.monotonic`` je nach
Aufruftiefe im Ausblick-Faden echte oder gestellte Zeit (freezegun prüft nur die
obersten Stapelrahmen auf ``threading``), dann verfällt die Frist des Ausblicks.
"""
from __future__ import annotations

import json
import uuid
from datetime import datetime, timedelta, timezone

import pytest

# ruff: noqa: F811  (anbieter = geteilte Fixture als Parameter von om)

from tests.helpers.ortstag import ortstag
from tests.tdd._ausblick_tagesfenster_helfer import anbieter_einhaengen
from tests.tdd.test_3901_modellende_ergaenzung import (  # noqa: F401  (Fixture)
    AROME, ECMWF, ICON, OpenMeteo, anbieter,
)

#: Orte (erfunden): Alpen Frankreich (MEZ), Ostgrönland (UTC-2, ICON-EU + ECMWF),
#: Rocky Mountains (UTC-7, nur ECMWF).
ALPEN = (45.0, 6.5)
OSTGROENLAND = (70.48, -21.97)
ROCKIES = (39.74, -104.99)

#: Etappenwerte einer Ausblickzeile (Aggregat über Start..Ankunft).
ETAPPENWERTE = ("temp_lo", "temp_hi", "precip_mm", "wind_kmh", "wind_dir", "thunder")


class _OhneGewittersignale:
    """Gewitterquelle, die für diesen Ort nichts liefert (kein Ausfall): sonst stünde
    im Bericht der Gewitterausfall (#3888) statt der Vorschau."""


@pytest.fixture
def om(anbieter, tmp_path, monkeypatch):
    """Anbieter aus #3901, Verfügbarkeitsliste auf heute (echte Uhr), Gewitterquellen
    ohne Signale statt ausgefallen."""
    import providers.base as registry

    liste = tmp_path / "model_availability.json"
    liste.write_text(json.dumps({
        "probe_date": datetime.now(timezone.utc).date().isoformat(), "models": {}}))
    for name in ("fr_direct", "de_direct", "eu_direct", "geosphere"):
        monkeypatch.setitem(registry._PROVIDER_FACTORIES, name, _OhneGewittersignale)
    return anbieter


def _tage(ort):
    """(Zieltag, Ausblickstag) des Abendberichts am Ort."""
    heute = ortstag(*ort)
    return heute + timedelta(days=1), heute + timedelta(days=2)


def _utc(ort, tag, stunde_lokal):
    """Ortszeit ``stunde_lokal`` am ``tag`` als naive UTC (Takt des Transports)."""
    from utils.timezone import tz_for_coords

    lokal = datetime(tag.year, tag.month, tag.day, tzinfo=tz_for_coords(*ort))
    lokal += timedelta(hours=stunde_lokal)
    return lokal.astimezone(timezone.utc).replace(tzinfo=None)


def _netz(ort=ALPEN, *, erst=AROME, zweit=ICON, modellende=20, gewitter=(22,), **extra):
    """Erstmodell endet am Ausblickstag um ``modellende`` Ortszeit (``None`` = reicht);
    Gewitter (Code 95) liefert ``zweit`` zu den Ortsstunden ``gewitter`` des
    Ausblickstags (Stunde >= 24 = Folgetag)."""
    tag = _tage(ort)[1]
    um = {_utc(ort, tag, h) for h in gewitter}

    def je(pfad, groesse, t):
        if groesse == "weather_code":
            return 95 if pfad == zweit and t in um else 61
        return ...

    ende = {} if modellende is None else {erst: _utc(ort, tag, modellende)}
    return OpenMeteo(ende=ende, je=je, **extra)


def _trip(ort=ALPEN):
    from app.models import TripReportConfig
    from app.trip import Stage, Trip, Waypoint

    lat, lon = ort
    trip_id = f"trip-3904-{uuid.uuid4().hex[:8]}"
    stages = [
        Stage(id=f"S{i}", name=f"Etappe {i}", date=tag, waypoints=[
            Waypoint(id=f"W{i}a", name="Start", lat=lat, lon=lon, elevation_m=1000.0,
                     arrival_calculated="08:00"),
            Waypoint(id=f"W{i}b", name="Ziel", lat=lat + 0.02, lon=lon + 0.02,
                     elevation_m=1200.0, arrival_calculated="16:00"),
        ])
        for i, tag in enumerate(_tage(ort), start=1)
    ]
    trip = Trip(id=trip_id, name="Testweg", stages=stages, official_warnings=None)
    trip.report_config = TripReportConfig(
        trip_id=trip_id, send_email=True, send_telegram=False, send_sms=False)
    trip.official_alerts_enabled = False
    trip.official_alert_triggers_enabled = False
    return trip


def _scheduler():
    from services.trip_report_scheduler import TripReportSchedulerService
    from tests.tdd._briefing_parallel_fixtures import settings_ohne_transport

    dienst = TripReportSchedulerService(settings=settings_ohne_transport(), user_id=None)
    dienst.persist_backfill = False
    return dienst


def _bericht(om, monkeypatch, netz, ort=ALPEN, *, vorher=None):
    """Gerenderter Morgenbericht des Zieltags über den gemeinsamen Baustein (#3128):
    ohne Ausblick, also mit Gewitter-Vorschau für die Folge-Etappe.
    ``vorher(dienst, trip)`` läuft davor im selben geteilten Zwischenspeicher."""
    from services import trip_briefing_aufbau as aufbau

    anbieter_einhaengen(monkeypatch, om(netz))
    dienst, trip = _scheduler(), _trip(ort)
    if vorher is not None:
        vorher(dienst, trip)
    report, *_ = aufbau.trip_briefing_bauen(
        dienst, trip, _tage(ort)[0], "morning",
        now_utc=datetime.now(timezone.utc), user_id=None)
    return report


def _ausblick(om, monkeypatch, netz, ort=ALPEN):
    """(Ausblickzeile der Folge-Etappe, daraus abgeleitete Gewitter-Vorschau) über den
    echten Ausblick des Abendberichts (``_build_stage_trend``)."""
    from utils.timezone import tz_for_coords

    anbieter_einhaengen(monkeypatch, om(netz))
    dienst, trip, tz = _scheduler(), _trip(ort), tz_for_coords(*ort)
    ergebnis = dienst._build_stage_trend(
        trip, _tage(ort)[0], now_utc=datetime.now(timezone.utc), tz=tz,
        report_type="evening")
    assert ergebnis.rows and len(ergebnis.rows) == 1, ergebnis
    vorschau, _fehlt = dienst.gewitter_aus_trend(
        trip, _tage(ort)[0], tz=tz, multi_day_trend=ergebnis.rows)
    return ergebnis.rows[0], vorschau["+1"]["text"]


def _nachtzusatz(text: str) -> bool:
    return "nachts" in text and "ab 22:00" in text


def _ergaenzungen(netz, erst=AROME):
    return [e for e in netz.endpunkte() if e != erst]


def _gewitterstunden(zeile):
    return sorted({hv.hour for hv in zeile["hourly_thunder"] if hv.value > 0})


# --- AC-1 -------------------------------------------------------------------


def test_ac1_ausblickzeile_traegt_das_nachtgewitter_hinter_dem_modellende(om, monkeypatch):
    netz = _netz()
    zeile, vorschau = _ausblick(om, monkeypatch, netz)
    assert _gewitterstunden(zeile) == [22]
    assert _nachtzusatz(vorschau), vorschau
    assert ICON in netz.endpunkte(), "Vorbedingung: ergänzt wurde"


def test_ac1_gerenderter_bericht_zeigt_das_nachtgewitter(om, monkeypatch):
    report = _bericht(om, monkeypatch, _netz())
    assert _nachtzusatz(report.email_plain), report.email_plain
    assert _nachtzusatz(report.email_html), "HTML ohne Nachtzusatz"


def test_ac1_gegenprobe_reicht_das_erstmodell_steht_der_zusatz_im_bericht(om, monkeypatch):
    """Dieselbe Darstellung trägt den Zusatz, wenn das Erstmodell das Gewitter selbst
    liefert: die Tests messen die Ergänzung, nicht den Zeilenbau."""
    report = _bericht(om, monkeypatch, _netz(zweit=AROME, modellende=None))
    assert _nachtzusatz(report.email_plain), report.email_plain
    assert _nachtzusatz(_ausblick(om, monkeypatch, _netz(zweit=AROME, modellende=None))[1])


# --- AC-2 -------------------------------------------------------------------


def test_ac2_gewitter_vorschau_ohne_ausblick_meldet_das_nachtgewitter(om, monkeypatch):
    """Gewitter-Rückfall (kein Ausblick vorhanden) über ``_abrufe_fuer_etappen``."""
    from utils.timezone import tz_for_coords

    anbieter_einhaengen(monkeypatch, om(_netz()))
    vorschau = _scheduler()._build_thunder_forecast_from_trend_or_fetch(
        _trip(), _tage(ALPEN)[0], now_utc=datetime.now(timezone.utc),
        tz=tz_for_coords(*ALPEN), multi_day_trend=None)
    assert vorschau and "+1" in vorschau, vorschau
    assert _nachtzusatz(vorschau["+1"]["text"]), vorschau["+1"]


# --- AC-3 -------------------------------------------------------------------


def _etappe_jetzt(ort=ALPEN):
    """Etappe, die gerade läuft (Alarmlauf fragt nur laufende Etappen ab)."""
    from app.models import GPXPoint, SegmentWeatherData, SegmentWeatherSummary, TripSegment

    jetzt = datetime.now(timezone.utc).replace(minute=0, second=0, microsecond=0)
    punkt = GPXPoint(lat=ort[0], lon=ort[1], elevation_m=1000.0, distance_from_start_km=0.0)
    segment = TripSegment(
        segment_id=1, start_point=punkt, end_point=punkt,
        start_time=jetzt - timedelta(hours=1), end_time=jetzt + timedelta(hours=1),
        duration_hours=2.0, distance_km=5.0, ascent_m=200, descent_m=0)
    return SegmentWeatherData(
        segment=segment, timeseries=None, aggregated=SegmentWeatherSummary(),
        fetched_at=jetzt, provider="openmeteo")


def test_ac3_alarmlauf_ruft_kein_ergaenzungsmodell_ab(om, monkeypatch):
    from services.trip_alert import TripAlertService

    gespeichert = _etappe_jetzt()
    ende = gespeichert.segment.end_time.replace(tzinfo=None)
    netz = OpenMeteo(ende={AROME: ende + timedelta(hours=2)})
    anbieter_einhaengen(monkeypatch, om(netz))
    alarm = TripAlertService.__new__(TripAlertService)
    alarm._user_id, alarm._run_deadline_at = "nutzer-3904-alarm", None
    frisch = alarm._fetch_fresh_weather([gespeichert])
    assert len(frisch) == 1 and not frisch[0].has_error, frisch
    assert netz.endpunkte() == [AROME]


def test_ac3_gegenprobe_dieselbe_etappe_mit_ausblick_grenze_wird_ergaenzt(om, monkeypatch):
    """Die Lage von AC-3 hätte eine Ergänzung ausgelöst, wenn der Abruf die Grenze des
    Ausblicks trüge: der Alarmlauf ist nicht bloß zufällig ohne Zusatzabruf."""
    from services.segment_weather import SegmentWeatherService
    from services.weather_cache import WeatherCacheService

    segment = _etappe_jetzt().segment
    netz = OpenMeteo(ende={AROME: segment.end_time.replace(tzinfo=None) + timedelta(hours=2)})
    SegmentWeatherService(om(netz), cache=WeatherCacheService()).fetch_segment_weather(
        segment, enrich_ensemble=False, enrich_snow=False,
        ergaenzen_bis=segment.end_time + timedelta(hours=4))
    assert netz.endpunkte()[:2] == [AROME, ICON], netz.abrufe


# --- AC-4 -------------------------------------------------------------------


def test_ac4_reicht_das_modell_ueber_mitternacht_gibt_es_keinen_zusatzabruf(om, monkeypatch):
    netz = _netz(modellende=25, zweit=AROME)
    report = _bericht(om, monkeypatch, netz)
    assert _nachtzusatz(report.email_plain), "Vorbedingung: Bericht mit Vorschau"
    assert _ergaenzungen(netz) == [], netz.abrufe
    netz = _netz(modellende=25, zweit=AROME)
    assert _nachtzusatz(_ausblick(om, monkeypatch, netz)[1]), "Vorbedingung: Ausblick"
    assert _ergaenzungen(netz) == [], netz.abrufe


# --- AC-5 -------------------------------------------------------------------


def test_ac5_eintrag_ohne_ergaenzung_bedient_den_ausblick_nicht(om, monkeypatch):
    def hauptpfad_vorher(dienst, trip):
        etappe = trip.stages[1]
        segmente = dienst._convert_trip_to_segments(trip, etappe.date)
        wetter = dienst._fetch_weather(segmente)
        assert wetter and not wetter[0].has_error

    netz = _netz()
    report = _bericht(om, monkeypatch, netz, vorher=hauptpfad_vorher)
    assert _nachtzusatz(report.email_plain), report.email_plain


def test_ac5_ausblick_eintrag_bedient_den_hauptpfad(om):
    """Umgekehrt enthält der Ausblick-Eintrag mehr: der Hauptpfad danach ruft nicht ab."""
    from services.segment_weather import SegmentWeatherService
    from services.weather_cache import WeatherCacheService

    segment = _etappe_jetzt().segment
    netz = OpenMeteo(ende={AROME: segment.end_time.replace(tzinfo=None) + timedelta(hours=2)})
    dienst = SegmentWeatherService(om(netz), cache=WeatherCacheService())
    dienst.fetch_segment_weather(segment, enrich_ensemble=False, enrich_snow=False,
                                 ergaenzen_bis=segment.end_time + timedelta(hours=4))
    abrufe = len(netz.abrufe)
    zweit = dienst.fetch_segment_weather(segment, enrich_ensemble=False, enrich_snow=False)
    assert len(netz.abrufe) == abrufe
    assert zweit.timeseries.meta.extension_model == "icon_eu"


# --- AC-6 -------------------------------------------------------------------


def test_ac6_zone_westlich_von_utc_zeigt_das_nachtgewitter(om, monkeypatch):
    """Ostgrönland (UTC-2): 22:00 Ortszeit ist nach UTC-Mitternacht."""
    netz = _netz(OSTGROENLAND, erst=ICON, zweit=ECMWF)
    report = _bericht(om, monkeypatch, netz, OSTGROENLAND)
    assert _nachtzusatz(report.email_plain), report.email_plain
    assert ECMWF in netz.endpunkte(), "Vorbedingung: ergänzt wurde"
    zeile, vorschau = _ausblick(
        om, monkeypatch, _netz(OSTGROENLAND, erst=ICON, zweit=ECMWF), OSTGROENLAND)
    assert _gewitterstunden(zeile) == [22] and _nachtzusatz(vorschau), vorschau


def test_ac6_reicht_das_modell_kommt_das_nachtgewitter_ohne_zusatzabruf(om, monkeypatch):
    """Rocky Mountains (UTC-7, nur ECMWF): die Abendstunden liegen im nächsten UTC-Tag;
    der Abruf reicht dafür weiter, ein Zusatzabruf entsteht nicht."""
    netz = _netz(ROCKIES, erst=ECMWF, zweit=ECMWF, modellende=None)
    report = _bericht(om, monkeypatch, netz, ROCKIES)
    assert _nachtzusatz(report.email_plain), report.email_plain
    assert set(netz.endpunkte()) == {ECMWF}


def test_ac6_der_folgetag_sickert_nicht_in_die_ausblickzeile(om, monkeypatch):
    """Ostgrönland: der bis in den nächsten UTC-Tag reichende Abruf endet an der
    Ortsmitternacht; ein Gewitter am Folgetag um 12:00 Ortszeit erscheint nicht als
    Stunde der Ausblickzeile (die Zeile kennt nur Stunden, kein Datum)."""
    zeile, _ = _ausblick(om, monkeypatch, _netz(
        OSTGROENLAND, erst=ICON, zweit=ICON, modellende=None, gewitter=(36,)), OSTGROENLAND)
    assert _gewitterstunden(zeile) == []
    zeile, _ = _ausblick(om, monkeypatch, _netz(
        OSTGROENLAND, erst=ICON, zweit=ICON, modellende=None, gewitter=(23,)), OSTGROENLAND)
    assert _gewitterstunden(zeile) == [23], "Vorbedingung: der Ortstag reicht bis 23 Uhr"


# --- AC-7 -------------------------------------------------------------------


def test_ac7_scheitert_die_ergaenzung_bleibt_der_bericht_und_die_etappenwerte(
        om, monkeypatch):
    netz = _netz(status={ICON: 503, ECMWF: 503})
    report = _bericht(om, monkeypatch, netz)
    assert report.email_plain and not _nachtzusatz(report.email_plain)
    assert _ergaenzungen(netz), "Vorbedingung: Ergänzung versucht"


@pytest.mark.parametrize("lage", ["ergaenzt", "gescheitert"])
def test_ac7_etappenwerte_gleich_wie_ohne_modellende(om, monkeypatch, lage):
    status = {ICON: 503, ECMWF: 503} if lage == "gescheitert" else None
    zeile = _ausblick(om, monkeypatch, _netz(status=status))[0]
    soll = _ausblick(om, monkeypatch, _netz(modellende=None, gewitter=()))[0]
    assert {k: zeile[k] for k in ETAPPENWERTE} == {k: soll[k] for k in ETAPPENWERTE}
