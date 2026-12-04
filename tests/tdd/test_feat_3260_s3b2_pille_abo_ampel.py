"""TDD RED -- Issue #3260 Schritt 3, Scheibe B2: Etappen-Pille aus der Abo-Ampel.

Spec: docs/specs/modules/feat_3260_s3b2_pille_abo_ampel.md (AC-1..AC-9, AC-11;
AC-10 = Ratsche ``tests/unit/test_ein_katalog_eine_verarbeitung_ratsche.py``,
wird nach der Implementierung mit neu erzeugtem Scan gesenkt).

Kein Mock-Theater: ``_KeyedFakeProvider`` ist eine echte
WeatherProvider-Implementierung (wie in ``test_stage_weather_parity.py``),
alle Bausteine (Segmentbildung, SegmentWeatherService, Ampel-Aufloesung,
Briefing-Renderer) laufen echt; nur die Wetter-Rohdaten sind Fixtures. Kein
Netz. Soll-Werte stehen als Literale da.

Test-Einstiege, die die Implementierung bereitstellen muss
-----------------------------------------------------------
1. ``output.metric_format.zeilen_stufe(row: dict, *, ampel: dict) -> str``
   mit Ergebnis in ``{"green", "yellow", "orange", "red"}``; ``row`` traegt
   Katalog-Spaltenschluessel (``get_metric(mid).col_key``: ``gust``,
   ``wind``, ``precip``, ``pop``, ``visibility``, ``thunder``, ``temp``,
   ``fresh_snow``, ...). ``None`` = nicht bewertet; leere Zeile = ``green``.
   (``ampel`` keyword-only, Projektregel ``test_profil_ampel_kette.py`` F002.)
2. ``output.renderers.email.html._row_risk(row, *, ampel)`` bleibt mit
   Signatur bestehen (Adapter ok/yellow/watch/risk).
3. Pille: der bestehende oeffentliche Pfad
   ``services.stage_weather.compute_stage_weather(trip, provider, user_id=...)``
   bzw. der HTTP-Endpoint ``/api/_internal/trips/{id}/stages-weather`` liefert
   ``risk`` in ``{"green","yellow","orange","red"}`` (oder ``None`` ohne
   Wetterbasis). Die internen Helfer (``_stage_stufe`` usw.) sind frei
   gestaltbar, die Tests rufen sie nicht direkt.

Paritaets-Referenz (AC-5/AC-6) ist der echte Briefing-Pfad
``TripReportFormatter().format_email(...)``: gelesen wird der Zeilenpunkt
(letzte Zelle je Stundenzeile, ``_row_risk``) in den Stundentabellen ``SEG n``.
"""
from __future__ import annotations

import copy
import re
from datetime import date, datetime, timezone
from typing import Optional

import pytest

from app.metric_catalog import build_default_display_config
from app.models import (
    ForecastDataPoint, ForecastMeta, NormalizedTimeseries, Provider, ThunderLevel,
    TripReportConfig,
)
from app.trip import Stage, Trip, Waypoint
from providers.base import ProviderRequestError

TARGET_DATE = date(2026, 7, 15)
_LOW_ELEV = 100.0     # unter der Expositions-Schwelle (1500 m)
_HIGH_ELEV = 1800.0   # ueber der Expositions-Schwelle

VIER = ("green", "yellow", "orange", "red")
_PUNKT_ZU_STUFE = {"ok": "green", "yellow": "yellow", "watch": "orange", "risk": "red"}

ALLGEMEIN = {"template": "allgemein"}
# AC-2: Orange-Grenze der Boeen auf 50 km/h angehoben (sonst wie Allgemein).
BOEEN_ORANGE_50 = {
    "template": "allgemein",
    "metrics": {"gust": {"upper": {"yellow": 30, "orange": 50, "red": 60}}},
}
# AC-8: Wind-/Boeen-Grenzen so hoch, dass 35 km/h fuer DIESE Ampel ruhig ist.
WIND_NACHSICHTIG = {
    "template": "allgemein",
    "metrics": {
        "wind": {"upper": {"yellow": 60, "orange": 80, "red": 100}},
        "gust": {"upper": {"yellow": 70, "orange": 90, "red": 110}},
    },
}
WASSERSPORT = {"template": "wassersport"}


# ---------------------------------------------------------------------------
# Echte Bausteine (kein Mock)
# ---------------------------------------------------------------------------

class _KeyedFakeProvider:
    """Echte WeatherProvider-Implementierung: je (lat, lon) ein Dict von
    ``ForecastDataPoint``-Feldern, konstant ueber 24 Stunden. Ruhiger Default
    (15 Grad, Wind/Boeen 10, kein Regen). Fehlt ein Key: echter
    ProviderRequestError (keine Wetterbasis)."""

    name = "keyed-fake"
    _RUHIG = {"t2m_c": 15.0, "wind10m_kmh": 10.0, "gust_kmh": 10.0,
              "precip_1h_mm": 0.0, "wmo_code": 1, "is_day": 1}

    def __init__(self, by_coord: dict, *, leer: bool = False) -> None:
        self._by_coord = by_coord
        self._leer = leer

    def fetch_forecast(self, location, start: Optional[datetime] = None,
                       end: Optional[datetime] = None, enrich_ensemble: bool = True,
                       enrich_snow: bool = True) -> NormalizedTimeseries:
        key = (location.latitude, location.longitude)
        if key not in self._by_coord:
            raise ProviderRequestError("keyed-fake", f"No fixture for {key}")
        felder = {**self._RUHIG, **self._by_coord[key]}
        day = (start or datetime.now(timezone.utc)).date()
        data = [] if self._leer else [
            ForecastDataPoint(
                ts=datetime(day.year, day.month, day.day, h, tzinfo=timezone.utc), **felder)
            for h in range(24)
        ]
        return NormalizedTimeseries(
            meta=ForecastMeta(provider=Provider.OPENMETEO, model="keyed-fake", grid_res_km=1.0),
            data=data,
        )


def _stage(stage_id: str, lat: float, lon: float = -30.0, *, elev: float = _LOW_ELEV) -> Stage:
    """Zwei-Wegpunkt-Etappe auf dem Ozean (Zeitzone faellt auf UTC)."""
    return Stage(id=stage_id, name=stage_id, date=TARGET_DATE, waypoints=[
        Waypoint(id="g1", name="g1", lat=lat, lon=lon, elevation_m=elev,
                 arrival_calculated="08:00"),
        Waypoint(id="g2", name="g2", lat=lat + 0.1, lon=lon, elevation_m=elev,
                 arrival_calculated="10:00"),
    ])


def _wetter(stage: Stage, **felder) -> dict:
    """Provider-Eintraege fuer beide Wegpunkte einer Etappe."""
    return {(wp.lat, wp.lon): dict(felder) for wp in stage.waypoints}


def _dc(ampel: dict, *, aus: tuple = (), nur_abend: tuple = ()):
    dc = build_default_display_config()
    dc.ampel = copy.deepcopy(ampel)
    for mc in dc.metrics:
        if mc.metric_id in aus:
            mc.enabled = False
        if mc.metric_id in nur_abend:
            mc.enabled = True
            mc.morning_enabled = False
            mc.evening_enabled = True
    return dc


def _trip(trip_id: str, stages: list, ampel: dict = ALLGEMEIN, *, aus: tuple = (),
          nur_abend: tuple = (), report_config: Optional[TripReportConfig] = None) -> Trip:
    return Trip(id=trip_id, name=trip_id, stages=stages,
                display_config=_dc(ampel, aus=aus, nur_abend=nur_abend),
                report_config=report_config)


def _pille(trip: Trip, provider, user_id: str = "nutzer_pille_a") -> dict:
    from services.stage_weather import compute_stage_weather

    return compute_stage_weather(trip, provider, user_id=user_id)


def _risk(trip: Trip, provider, stage_id: str, user_id: str = "nutzer_pille_a"):
    result = _pille(trip, provider, user_id)[stage_id]
    assert result is not None, f"Testdaten-Fehler: Etappe {stage_id} ohne Ergebnis"
    return result["risk"]


def _ampel(roh: dict) -> dict:
    from app.ampel import resolve_ampel

    return resolve_ampel({"display_config": {"ampel": roh}})


# --- echter Briefing-Pfad (Referenz) ---------------------------------------

def _segment_wetter(trip: Trip, stage: Stage, provider, user_id: str):
    from services.segment_weather import SegmentWeatherService
    from services.trip_segments import convert_trip_to_segments

    scoped = Trip(id=trip.id, name=trip.name, stages=[stage], activity=trip.activity,
                  tempo=trip.tempo, display_config=trip.display_config,
                  report_config=trip.report_config)
    segs = convert_trip_to_segments(scoped, stage.date)
    svc = SegmentWeatherService(provider)
    return segs, [svc.fetch_segment_weather(s, enrich_ensemble=False, user_id=user_id)
                  for s in segs]


def _zeilenpunkte(html: str) -> list[str]:
    """Zeilenpunkte (letzte Zelle je Stundenzeile, ``_row_risk``) aller
    Stundentabellen des Briefings: Streckenabschnitte ``SEG n`` und ``Wetter am
    Ziel`` (Desktop- und Mobil-Fassung zeigen dieselben Punkte)."""
    from output.renderers.email.helpers import _AMPEL_DOT_COLORS

    farbe_zu_stufe = {fill.lower(): lvl for lvl, (fill, _r) in _AMPEL_DOT_COLORS.items()}
    out = []
    for m in re.finditer(r'<table data-table="resp"', html):
        table = html[m.start():html.find("</table>", m.start())]
        for tr in re.findall(r"<tr>(.*?)</tr>", table, re.S):
            if "<th" in tr:
                continue
            letzte = re.findall(r"<td[^>]*>(.*?)</td>", tr, re.S)[-1]
            punkt = re.search(r"border-radius:50%;background:(#[0-9a-fA-F]{6})", letzte)
            assert punkt, f"Testdaten-Fehler: kein Zeilenpunkt in {tr[:200]}"
            out.append(farbe_zu_stufe[punkt.group(1).lower()])
    return out


def _briefing_punkte(trip: Trip, stage: Stage, provider, user_id: str = "nutzer_pille_a",
                     report_type: str = "morning") -> list[str]:
    """Alle Stunden-Risikopunkte, die das echte Briefing der Etappe zeigt."""
    from output.renderers.trip_report import TripReportFormatter
    from services.trip_day import display_tz

    segs, sw = _segment_wetter(trip, stage, provider, user_id)
    report = TripReportFormatter().format_email(
        sw, trip.name, report_type, display_config=trip.display_config,
        report_config=trip.report_config,
        stage_stats={"max_elevation_m": max(wp.elevation_m for wp in stage.waypoints)},
        tz=display_tz(trip, stage.date), trip=trip,
    )
    assert any(s.segment_id == "Ziel" for s in segs), "Messaufbau: Ziel-Segment fehlt"
    assert ">SEG 1</span>" in report.email_html, "Testdaten-Fehler: SEG 1 fehlt im Briefing"
    punkte = _zeilenpunkte(report.email_html)
    assert punkte, "Testdaten-Fehler: Briefing zeigt keine Stundenzeilen"
    return punkte


def _schlechteste(stufen: list[str]) -> str:
    return max(stufen, key=VIER.index)


# ---------------------------------------------------------------------------
# zeilen_stufe: eine Bewertung je Stundenzeile (metric_format)
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("row, roh_ampel, soll", [
    ({"gust": 46.0}, ALLGEMEIN, "orange"),                 # AC-1
    ({"gust": 46.0}, BOEEN_ORANGE_50, "yellow"),           # AC-2
    ({"gust": 10.0}, ALLGEMEIN, "green"),                  # AC-3
    ({"gust": 35.0}, ALLGEMEIN, "yellow"),                 # AC-3
    ({"gust": 65.0}, ALLGEMEIN, "red"),                    # AC-3
    ({"wind": 70.0, "gust": 20.0}, ALLGEMEIN, "red"),      # AC-9
    ({"cloud": 85.0, "gust": 10.0}, ALLGEMEIN, "green"),   # AC-7
    ({"thunder": ThunderLevel.MED}, ALLGEMEIN, "orange"),  # Gewitter mittel
    ({"thunder": ThunderLevel.HIGH}, ALLGEMEIN, "red"),
    ({"thunder": 25.0}, ALLGEMEIN, "red"),                 # Legacy-Zahl > 20
    ({"thunder": 5.0}, ALLGEMEIN, "orange"),               # Legacy-Zahl > 0
    ({"precip": 2.0, "temp": 29.0}, ALLGEMEIN, "orange"),  # Paar-Eskalation
    ({}, ALLGEMEIN, "green"),                              # leere Zeile
])
def test_zeilen_stufe_bewertet_aus_der_ampel(row, roh_ampel, soll):
    from output.metric_format import zeilen_stufe

    assert zeilen_stufe(row, ampel=_ampel(roh_ampel)) == soll


def test_ac6_zeilen_stufe_und_row_risk_bewerten_none_nicht():
    """AC-6: Wassersport (Wind unten N/4/8, Temperatur unten 0/5/10). Wind und
    Temperatur fehlen (abgewaehlt / Datenloch): kein 0.0-Ersatzwert, keine
    Farbe -- weder in ``zeilen_stufe`` noch im Mail-Stundenpunkt."""
    from output.metric_format import zeilen_stufe
    from output.renderers.email.html import _row_risk

    ampel = _ampel(WASSERSPORT)
    row = {"wind": None, "temp": None, "gust": 10.0, "precip": 0.0}
    assert zeilen_stufe(row, ampel=ampel) == "green"
    assert _row_risk(row, ampel=ampel) == "ok", (
        "AC-6: fehlender Wind darf den Mail-Stundenpunkt nicht als 0.0 km/h faerben")


# ---------------------------------------------------------------------------
# Pille (compute_stage_weather) -- AC-1, AC-2, AC-3, AC-7, AC-9
# ---------------------------------------------------------------------------

def test_ac1_boeen_46_unter_allgemein_orange_wie_briefing():
    stage = _stage("s1", 30.0)
    trip = _trip("trip-ac1", [stage])
    provider = _KeyedFakeProvider(_wetter(stage, gust_kmh=46.0))

    assert _risk(trip, provider, "s1") == "orange", "AC-1: Boeen 46 unter Allgemein = Kritisch"
    assert _schlechteste(_briefing_punkte(trip, stage, provider)) == "orange", (
        "AC-1: das Briefing zeigt fuer dieselbe Etappe orange")


def test_ac2_eigene_ampel_boeen_orange_50_gibt_gelb():
    stage = _stage("s1", 30.5)
    trip = _trip("trip-ac2", [stage], BOEEN_ORANGE_50)
    provider = _KeyedFakeProvider(_wetter(stage, gust_kmh=46.0))

    assert _risk(trip, provider, "s1") == "yellow"


@pytest.mark.parametrize("gust, soll", [
    (10.0, "green"), (35.0, "yellow"), (46.0, "orange"), (65.0, "red"),
])
def test_ac3_pille_liefert_alle_vier_stufen(gust, soll):
    stage = _stage("s1", 31.0 + gust / 100.0)
    trip = _trip(f"trip-ac3-{int(gust)}", [stage])
    provider = _KeyedFakeProvider(_wetter(stage, gust_kmh=gust))

    assert _risk(trip, provider, "s1") == soll


def test_ac7_bewoelkung_85_unter_allgemein_gruen():
    stage = _stage("s1", 32.0)
    trip = _trip("trip-ac7", [stage])
    provider = _KeyedFakeProvider(_wetter(stage, cloud_total_pct=85))

    assert _risk(trip, provider, "s1") == "green"


def test_ac9_wind_exakt_70_unter_allgemein_rot():
    stage = _stage("s1", 32.5)
    trip = _trip("trip-ac9", [stage])
    provider = _KeyedFakeProvider(_wetter(stage, wind10m_kmh=70.0, gust_kmh=20.0))

    assert _risk(trip, provider, "s1") == "red", "AC-9: Wind 70 unter Allgemein = Risiko"


# ---------------------------------------------------------------------------
# AC-4: zwei Nutzer, eigene Ampel, gleiche Wetterlage (HTTP, user_id aus Kontext)
# ---------------------------------------------------------------------------

def test_ac4_zwei_nutzer_je_eigene_ampel():
    from fastapi.testclient import TestClient

    from api.main import app
    from api.routers import internal as internal_router
    from app.loader import save_trip

    stage_a, stage_b = _stage("s1", 33.0), _stage("s1", 33.0)
    save_trip(_trip("pille-trip", [stage_a], ALLGEMEIN), user_id="pille-nutzer-a")
    save_trip(_trip("pille-trip", [stage_b], BOEEN_ORANGE_50), user_id="pille-nutzer-b")
    provider = _KeyedFakeProvider(_wetter(stage_a, gust_kmh=46.0))

    app.dependency_overrides[internal_router.get_stage_weather_provider] = lambda: provider
    try:
        client = TestClient(app)
        url = "/api/_internal/trips/pille-trip/stages-weather"
        resp_a = client.get(url, params={"user_id": "pille-nutzer-a"})
        resp_b = client.get(url, params={"user_id": "pille-nutzer-b"})
        resp_default = client.get(url, params={"user_id": "default"})
    finally:
        app.dependency_overrides.pop(internal_router.get_stage_weather_provider, None)

    assert resp_a.status_code == 200 and resp_b.status_code == 200, (resp_a.text, resp_b.text)
    assert resp_a.json()["results"]["s1"]["risk"] == "orange"
    assert resp_b.json()["results"]["s1"]["risk"] == "yellow"
    assert resp_default.status_code == 404, "kein Rueckfall auf den Nutzer 'default'"


# ---------------------------------------------------------------------------
# AC-5: Paritaet Pille == schlechtester Stunden-Risikopunkt des Briefings
# ---------------------------------------------------------------------------

_PARITAET = [
    ("ruhig", {}),
    ("boeen46", {"gust_kmh": 46.0}),
    ("boeen35", {"gust_kmh": 35.0}),
    ("wind70", {"wind10m_kmh": 70.0, "gust_kmh": 20.0}),
    ("gewitter_mittel", {"thunder_level": ThunderLevel.MED}),
    ("regen6", {"precip_1h_mm": 6.0}),
    ("regen_hitze", {"precip_1h_mm": 2.0, "t2m_c": 29.0}),
]


def test_ac5_pille_gleich_schlechtestem_briefing_punkt():
    stages = [_stage(name, 34.0 + i) for i, (name, _w) in enumerate(_PARITAET)]
    by_coord: dict = {}
    for stage, (_name, felder) in zip(stages, _PARITAET):
        by_coord.update(_wetter(stage, **felder))
    provider = _KeyedFakeProvider(by_coord)
    trip = _trip("trip-ac5", stages)

    pille = _pille(trip, provider)
    ist = {s.id: pille[s.id]["risk"] for s in stages}
    briefing = {s.id: _schlechteste(_briefing_punkte(trip, s, provider)) for s in stages}

    assert ist == briefing, f"AC-5: Pille {ist} != Briefing {briefing}"
    assert set(ist.values()) == set(VIER), f"Messaufbau: alle vier Stufen belegt, war {ist}"


# ---------------------------------------------------------------------------
# AC-6: abgewaehlte Windspalte bei niedrigen Wind-Untergrenzen
# ---------------------------------------------------------------------------

def test_ac6_abgewaehlter_wind_faerbt_weder_pille_noch_briefing():
    stage = _stage("s1", 42.0)
    trip = _trip("trip-ac6", [stage], WASSERSPORT, aus=("wind",))
    provider = _KeyedFakeProvider(_wetter(stage, wind10m_kmh=None, gust_kmh=10.0, t2m_c=20.0))

    assert _risk(trip, provider, "s1") == "green"
    assert set(_briefing_punkte(trip, stage, provider)) == {"green"}, (
        "AC-6: die abgewaehlte Windspalte darf den Mail-Stundenpunkt nicht orange faerben")


# ---------------------------------------------------------------------------
# AC-8: Exposition eskaliert die Pille nicht, SMS-WE bleibt
# ---------------------------------------------------------------------------

def test_ac8_exposition_eskaliert_pille_nicht_sms_we_bleibt():
    """Etappe ueber 1500 m (exponiert), Wind/Boeen 35 km/h. Unter der
    nachsichtigen Ampel ist das ruhig (Wind gelb erst ab 60, Boeen ab 70); die
    Expositionsregel der RiskEngine (Wind ab 30) faerbte die Pille bisher gelb."""
    from app.ampel import resolve_ampel
    from output.renderers.sms_trip import SMSTripFormatter
    from services.wind_exposition import WindExpositionService

    stage = _stage("s1", 43.0, elev=_HIGH_ELEV)
    trip = _trip("trip-ac8", [stage], WIND_NACHSICHTIG)
    provider = _KeyedFakeProvider(_wetter(stage, wind10m_kmh=35.0, gust_kmh=35.0))

    assert _risk(trip, provider, "s1") == "green", "AC-8: Exposition faerbt die Pille nicht"

    segs, sw = _segment_wetter(trip, stage, provider, "nutzer_pille_a")
    exposed = WindExpositionService().detect_exposed_from_segments(segs, min_elevation_m=1500.0)
    assert exposed, "Messaufbau: die Etappe muss exponiert sein"
    sms = SMSTripFormatter().format_sms(sw, exposed_sections=exposed, ampel=resolve_ampel(trip))
    assert "GratWind" in sms, f"AC-8: SMS-WE unveraendert (GratWind), war {sms!r}"


# ---------------------------------------------------------------------------
# Auswahl des Briefings: Morgen aus, Abend an
# ---------------------------------------------------------------------------

def test_morgen_aus_abend_an_nimmt_das_abend_briefing():
    """Boeen sind nur im Abend-Briefing gewaehlt. Ist das Morgen-Briefing aus,
    bewertet die Pille nach dem ersten eingeschalteten (Abend): orange."""
    stage = _stage("s1", 44.0)
    trip = _trip("trip-abend", [stage], nur_abend=("gust",),
                 report_config=TripReportConfig(morning_enabled=False, evening_enabled=True))
    provider = _KeyedFakeProvider(_wetter(stage, gust_kmh=46.0))

    assert _risk(trip, provider, "s1") == "orange"


def test_morgen_an_nimmt_das_morgen_briefing():
    """Gegenprobe: Morgen-Briefing an, Boeen nur abends gewaehlt -> das
    Morgen-Briefing bewertet keine Boeen, die Pille bleibt gruen."""
    stage = _stage("s1", 44.5)
    trip = _trip("trip-morgen", [stage], nur_abend=("gust",),
                 report_config=TripReportConfig(morning_enabled=True, evening_enabled=True))
    provider = _KeyedFakeProvider(_wetter(stage, gust_kmh=46.0))

    assert _risk(trip, provider, "s1") == "green"


# ---------------------------------------------------------------------------
# AC-11: ohne Wetterbasis keine Stufe (kein Falsch-Gruen)
# ---------------------------------------------------------------------------

def test_ac11_ohne_wetterbasis_keine_stufe():
    stage = _stage("ohne", 45.0)
    trip = _trip("trip-ac11", [stage])

    assert _pille(trip, _KeyedFakeProvider({}))["ohne"] is None, "Abruf scheitert"
    leer = _KeyedFakeProvider(_wetter(stage), leer=True)
    result = _pille(trip, leer)["ohne"]
    assert result is None or result.get("risk") is None, (
        f"AC-11: ohne Datenpunkte keine Stufe, war {result}")


# ---------------------------------------------------------------------------
# Adversary Runde 1 (F001-F004): Zusicherungen dort pruefen, wo sie wirken
# ---------------------------------------------------------------------------

class _StundenProvider(_KeyedFakeProvider):
    """Wie ``_KeyedFakeProvider``, aber ``extra`` nur in den UTC-Stunden
    ``stunden`` (sonst ruhig) -- damit Tagesfenster und Zeitzone wirken."""

    def __init__(self, by_coord: dict, stunden: set, extra: dict) -> None:
        super().__init__(by_coord)
        self._stunden = stunden
        self._extra = extra

    def fetch_forecast(self, location, start=None, end=None, enrich_ensemble=True,
                       enrich_snow=True) -> NormalizedTimeseries:
        import dataclasses

        ts = super().fetch_forecast(location, start, end, enrich_ensemble, enrich_snow)
        data = [dataclasses.replace(dp, **self._extra) if dp.ts.hour in self._stunden else dp
                for dp in ts.data]
        return NormalizedTimeseries(meta=ts.meta, data=data)


def test_f001_windrichtung_seitenkanal_faerbt_pille_wie_briefing():
    """F001: Radtour, Sektor N markiert, Wind 22 km/h aus Norden. Wind allein
    ist gelb (20/30/45), die Windrichtungs-Ampel (10/20/30) orange: die Pille
    folgt dem Seitenkanal wie der Stundenpunkt des Briefings."""
    stage = _stage("s1", 50.0)
    ampel = {"template": "radtour",
             "metrics": {"wind_direction": {"modus": "sektoren", "sektoren": ["N"]}}}
    trip = _trip("trip-f001", [stage], ampel)
    provider = _KeyedFakeProvider(
        _wetter(stage, wind10m_kmh=22.0, gust_kmh=10.0, wind_direction_deg=0.0))

    assert _risk(trip, provider, "s1") == "orange"
    assert _schlechteste(_briefing_punkte(trip, stage, provider)) == "orange"


@pytest.mark.parametrize("stunden, soll", [
    ({1, 2}, "green"),    # vor dem Tagesfenster (4-19 Uhr)
    ({6}, "orange"),      # im Fenster, vor der Ankunft
])
def test_f002_boeen_nur_im_tagesfenster_zaehlen(stunden, soll):
    """F002: Boeen 46 nur in einzelnen Stunden (Ozean-Etappe, Zone UTC). Ausserhalb
    des konfigurierten Tagesfensters zeigt das Briefing keine Zeile -- die Pille
    bleibt gruen; im Fenster orange. Jeweils gleich dem Briefing."""
    stage = _stage("s1", 51.0 + len(stunden) / 10.0)
    trip = _trip(f"trip-f002-{min(stunden)}", [stage])
    provider = _StundenProvider(_wetter(stage), stunden, {"gust_kmh": 46.0})

    assert _risk(trip, provider, "s1") == soll
    assert _schlechteste(_briefing_punkte(trip, stage, provider)) == soll


def test_f002_fenster_in_der_ortszeit_nicht_utc():
    """F002 (Zeitzone): Etappe bei Rom (Europe/Rome, Juli UTC+2). Boeen 46 um
    02/03 Uhr UTC = 04/05 Uhr Ortszeit liegen IM Fenster (ab 4 Uhr Ortszeit);
    in UTC gelesen laegen sie davor. Soll orange, gleich dem Briefing."""
    stage = _stage("s1", 42.0, 12.0)
    trip = _trip("trip-f002-tz", [stage])
    provider = _StundenProvider(_wetter(stage), {2, 3}, {"gust_kmh": 46.0})

    assert _risk(trip, provider, "s1") == "orange"
    assert _schlechteste(_briefing_punkte(trip, stage, provider)) == "orange"


def test_f003_abgewaehlter_wind_mit_wert_faerbt_pille_nicht():
    """F003a: Wassersport, Windspalte abgewaehlt, Wind 50 km/h (gewaehlt waere
    das rot). Die Pille bewertet nur gewaehlte Metriken: green, wie das Briefing."""
    stage = _stage("s1", 52.0)
    trip = _trip("trip-f003a", [stage], WASSERSPORT, aus=("wind",))
    provider = _KeyedFakeProvider(_wetter(stage, wind10m_kmh=50.0, gust_kmh=10.0, t2m_c=20.0))

    assert _risk(trip, provider, "s1") == "green"
    assert set(_briefing_punkte(trip, stage, provider)) == {"green"}


def test_f003_gewaehlter_wind_ohne_wert_faerbt_pille_nicht():
    """F003b: Wassersport (Wind-Untergrenzen N/4/8), Windspalte gewaehlt, Wert
    fehlt: kein 0.0-Ersatz in der Pillenzeile -- green."""
    stage = _stage("s1", 52.5)
    trip = _trip("trip-f003b", [stage], WASSERSPORT)
    provider = _KeyedFakeProvider(_wetter(stage, wind10m_kmh=None, gust_kmh=10.0, t2m_c=20.0))

    assert _risk(trip, provider, "s1") == "green"


@pytest.mark.parametrize("thunder, soll", [(25.0, "red"), (5.0, "orange"), (0.0, None)])
def test_f004_gewitterzelle_legacy_zahl_getoent(thunder, soll):
    """F004: Mail-Gewitterzelle mit rohem Zahlenwert (Legacy #1425) wird ueber
    ``gewitter_stufe`` getoent: > 20 rot, > 0 orange, sonst ungetoent."""
    from output.renderers.email.design_tokens import tone_css
    from output.renderers.email.html import _render_html_table

    html = _render_html_table([{"time": "14", "gust": 10.0, "thunder": thunder}],
                              friendly_keys=set(), indicator_keys=set(),
                              ampel=_ampel(ALLGEMEIN))
    zelle = re.search(r'<td style="([^"]*)" data-label="Thdr"', html)
    assert zelle, "Messaufbau: Gewitterzelle fehlt"
    if soll is None:
        assert "background:" not in zelle.group(1)
    else:
        assert f"background:{tone_css(soll)[0]};" in zelle.group(1)


# ---------------------------------------------------------------------------
# Adversary F006: unbekannte Kennung in der Ansicht wird gemeldet
# ---------------------------------------------------------------------------

def test_unbekannte_metrik_in_der_ansicht_wird_gemeldet_und_faerbt_nicht(monkeypatch, caplog):
    """F006: eine Kennung ohne Register-Eintrag in der Briefing-Ansicht wird
    verworfen UND als WARNING gemeldet (#1405: nichts still schlucken); die
    Pille bleibt wie ohne sie (Boeen 46 unter Allgemein = orange).

    Datenweg: es gibt heute keinen echten Weg, auf dem eine unbekannte
    Kennung in ``view.email`` gelangt -- gespeicherte Tabellen filtert
    ``placements._read_row``, die Grundauswahl ``grundauswahl`` (beide ueber
    ``_METRICS_BY_ID``). Der Zweig ist Schutz gegen kuenftige Ansichts-
    Quellen. Daher ein schmaler ``monkeypatch``: er ruft die ECHTE
    ``resolve_trip_view`` und haengt nur eine Fremd-Kennung vorne an.
    """
    import dataclasses
    import logging

    from services import stage_weather
    from services.channel_list_resolver import ChannelRow

    echt = stage_weather.resolve_trip_view

    def _mit_fremd_id(rc, dc, report_type):
        view = echt(rc, dc, report_type)
        fremd = ChannelRow("altkennung_xyz", True, None, -1)
        return dataclasses.replace(view, email=(fremd, *(view.email or ())))

    monkeypatch.setattr(stage_weather, "resolve_trip_view", _mit_fremd_id)
    stage = _stage("s1", 53.0)
    trip = _trip("trip-f006", [stage])
    provider = _KeyedFakeProvider(_wetter(stage, gust_kmh=46.0))

    with caplog.at_level(logging.WARNING, logger="services.stage_weather"):
        assert _risk(trip, provider, "s1") == "orange"

    meldungen = [r for r in caplog.records
                 if r.name == "services.stage_weather" and r.levelno == logging.WARNING]
    assert any("altkennung_xyz" in r.getMessage() for r in meldungen), (
        f"F006: verworfene Kennung muss gemeldet werden, war {[r.getMessage() for r in meldungen]}")
