"""Issue #4044 (S6d3f, Teil von #4017/#3825): Grenzen in Risiko-Bewertung,
Befehls-Antwort und Kurzfassung in den Katalog.

SPEC: docs/specs/fast/schwelle-risk-befehl-kurzfassung-4044.md

- AC-1..AC-3: Vorher-Nachher an den echten Aufrufern (``RiskEngine``,
  ``TripCommandProcessor.process()``, ``CompactSummaryFormatter``). Die
  Erwartungen beschreiben den Stand VOR dem Umbau, muessen dort gruen sein und
  danach gruen bleiben.
- Leser-Tests: Katalogwerte und ihre eine Verarbeitung in ``metric_format``
  (RED: fehlen noch; Importe stehen deshalb IN den Testfunktionen).
- AC-4: Scan und Ausnahmeliste der Ratsche, dazu die Gegenprobe, dass ein
  anderer Katalogwert den echten Aufrufer umschaltet (die Grenze wirkt also
  ueber den Katalog, nicht ueber eine lokale Kopie).

Keine Mocks: echte DTOs, echter Snapshot auf Platte, echte Renderer. Die
Gegenprobe tauscht per ``monkeypatch`` nur den Katalogwert.
"""
from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest

from app.loader import save_trip
from app.models import (
    ForecastDataPoint,
    ForecastMeta,
    GPXPoint,
    MetricConfig,
    NormalizedTimeseries,
    Provider,
    RiskLevel,
    RiskType,
    SegmentWeatherData,
    SegmentWeatherSummary,
    ThunderLevel,
    TripSegment,
    UnifiedWeatherDisplayConfig,
)
from app.trip import Stage, Trip, Waypoint
from output.renderers.compact_summary import CompactSummaryFormatter
from services.risk_engine import RiskEngine
from services.trip_command_processor import InboundMessage, TripCommandProcessor
from services.weather_snapshot import WeatherSnapshotService
from tests.helpers.katalog_verarbeitung_scan import (
    REPO_ROOT, SCHWELLE, lade_ausnahmen, scanne_python,
)

HEUTE = date(2026, 2, 14)
MORGEN = HEUTE + timedelta(days=1)
#: London im Februar: Ortszeit == UTC.
LAT, LON = 51.5, -0.13
#: Vor Beginn jedes Segments, damit keine Stunde als vergangen wegfaellt.
ABRUF = datetime(2026, 2, 14, 5, 0, tzinfo=timezone.utc)

_DREI_DATEIEN = (
    "src/output/renderers/compact_summary.py",
    "src/services/risk_engine.py",
    "src/services/trip_command_processor.py",
)
_HOECHSTSTAND_SOLL = 234  # 238 (main nach #4042) - 4; Obergrenze, spaetere Senkungen erlaubt


def _segment(
    tag: date, start: int, summary: SegmentWeatherSummary,
    stunden: list[ForecastDataPoint] | None = None, dauer: int = 4,
    segment_id: int = 1,
) -> SegmentWeatherData:
    beginn = datetime(tag.year, tag.month, tag.day, start, tzinfo=timezone.utc)
    return SegmentWeatherData(
        segment=TripSegment(
            segment_id=segment_id,
            start_point=GPXPoint(lat=LAT, lon=LON, elevation_m=100.0),
            end_point=GPXPoint(lat=LAT, lon=LON, elevation_m=180.0),
            start_time=beginn, end_time=beginn + timedelta(hours=dauer),
            duration_hours=float(dauer), distance_km=7.0, ascent_m=300.0,
            descent_m=250.0,
        ),
        timeseries=None if stunden is None else NormalizedTimeseries(
            meta=ForecastMeta(
                provider=Provider.OPENMETEO, model="best_match", grid_res_km=2.0),
            data=stunden,
        ),
        aggregated=summary,
        fetched_at=ABRUF,
        provider="openmeteo",
    )


# --------------------------------------------------------------------------
# AC-1: Unsicherheits-Hinweis der Risiko-Bewertung
# --------------------------------------------------------------------------

#: Katalog: Wind/Boeen "hoch" ueber 70 km/h.
_HOHES_RISIKO = {
    "wind": dict(wind_max_kmh=71.0),
    "boeen": dict(gust_max_kmh=71.0),
    "gewitter": dict(thunder_level_max=ThunderLevel.HIGH),
}
_KEIN_HOHES_RISIKO = {
    "ruhig": dict(wind_max_kmh=10.0),
    "wind_mittel": dict(wind_max_kmh=60.0),
    "gewitter_mittel": dict(thunder_level_max=ThunderLevel.MED),
    # Regen hat im Katalog nur "mittel": auch extremer Regen allein loest
    # den Hinweis heute nicht aus.
    "regen_extrem": dict(precip_sum_mm=200.0, pop_max_pct=100),
    # Hoch, aber keine der drei Risiko-Arten (gefuehlte Kaelte, Sicht).
    "kaelte_und_sicht_hoch": dict(wind_chill_min_c=-60.0, visibility_min_m=1),
}


def _risiken(sicherheit: int | None, werte: dict) -> list[tuple[RiskType, RiskLevel]]:
    summary = SegmentWeatherSummary(confidence_pct_min=sicherheit, **werte)
    risiken = RiskEngine().assess_segment(_segment(HEUTE, 8, summary)).risks
    return [(r.type, r.level) for r in risiken]


_HINWEIS = (RiskType.LOW_CONFIDENCE, RiskLevel.MODERATE)


@pytest.mark.parametrize("fall", sorted(_HOHES_RISIKO))
@pytest.mark.parametrize("sicherheit, hinweis", [
    (0, True), (39, True), (40, False), (41, False), (None, False),
])
def test_ac1_hinweis_bei_hohem_risiko_nur_unter_40(fall, sicherheit, hinweis):
    """
    GIVEN ein Segment mit hohem Wind- oder Gewitterrisiko
    WHEN  die Vorhersage-Sicherheit an der Grenze 40 liegt oder unbekannt ist
    THEN  kommt der Unsicherheits-Hinweis nur darunter dazu; die uebrigen
          Risiken bleiben unveraendert.
    """
    ohne_hinweis = _risiken(None, _HOHES_RISIKO[fall])
    assert ohne_hinweis and ohne_hinweis[0][1] == RiskLevel.HIGH
    erwartet = ohne_hinweis + ([_HINWEIS] if hinweis else [])
    assert _risiken(sicherheit, _HOHES_RISIKO[fall]) == erwartet


@pytest.mark.parametrize("sicherheit, hinweis", [(39, True), (40, False), (None, False)])
def test_ac1_hinweis_bei_hohem_regenrisiko(monkeypatch, sicherheit, hinweis):
    """
    GIVEN ein HOHES Regenrisiko (der Katalog vergibt fuer Regen heute nur
          "mittel"; seit #4082 ueber ``assess_segment`` geprueft, dafuer wird
          im Katalog die Grenze "hoch ueber 30 mm" gesetzt)
    WHEN  die Vorhersage-Sicherheit 39, 40 oder unbekannt ist
    THEN  kommt der Unsicherheits-Hinweis nur bei 39 dazu.
    """
    from app.metric_catalog import get_metric

    monkeypatch.setitem(get_metric("precipitation").risk_thresholds, "high", 30.0)
    risiken = _risiken(sicherheit, dict(precip_sum_mm=40.0))
    assert (RiskType.RAIN, RiskLevel.HIGH) in risiken
    assert (_HINWEIS in risiken) is hinweis


@pytest.mark.parametrize("fall", sorted(_KEIN_HOHES_RISIKO))
@pytest.mark.parametrize("sicherheit", [0, 39, 40, None])
def test_ac1_ohne_hohes_risiko_nie_ein_hinweis(fall, sicherheit):
    """
    GIVEN ein Segment ohne hohes Wind-, Regen- oder Gewitterrisiko
    WHEN  die Vorhersage-Sicherheit beliebig niedrig ist
    THEN  erscheint der Unsicherheits-Hinweis nie.
    """
    assert _HINWEIS not in _risiken(sicherheit, _KEIN_HOHES_RISIKO[fall])


# --------------------------------------------------------------------------
# AC-2: Detail-Knoepfe der Telegram-Zeitleiste (echter Befehlsweg)
# --------------------------------------------------------------------------

@pytest.fixture
def umgebung(tmp_path: Path, monkeypatch) -> Path:
    """Datenverzeichnis auf tmp_path: echte Datei-Ein-/Ausgabe, kein Mock."""
    def _ziel(user_id: str = "default") -> Path:
        return tmp_path / user_id

    monkeypatch.setattr("app.loader.get_data_dir", _ziel)
    monkeypatch.setattr("services.trip_command_processor.get_data_dir", _ziel)
    return tmp_path


def _knoepfe(befehl: str, *segmente: SegmentWeatherData) -> list[tuple[str, str]]:
    """Alle Knoepfe der Antwort auf ``befehl`` als (Text, Rueckruf)."""
    def _punkt(kennung: str) -> Waypoint:
        return Waypoint(id=kennung, name=f"WP {kennung}", lat=LAT, lon=LON,
                        elevation_m=120)

    trip = Trip(id="trip-4044", name="Trip 4044", stages=[
        Stage(id="T1", name="Etappe heute", date=HEUTE, waypoints=[_punkt("W1")]),
        Stage(id="T2", name="Etappe morgen", date=MORGEN, waypoints=[_punkt("W2")]),
    ])
    save_trip(trip, "default")
    WeatherSnapshotService("default").save(trip.id, list(segmente), HEUTE)
    antwort = TripCommandProcessor().process(InboundMessage(
        trip_name=trip.name, body=f"### query: {befehl}", sender="123",
        channel="telegram", received_at=ABRUF, user_id="default",
    ))
    assert antwort.success, antwort.confirmation_body
    return [(k["text"], k["callback_data"])
            for reihe in antwort.reply_markup["inline_keyboard"] for k in reihe]


_TAGE = {"timeline_heute": (HEUTE, "today"), "timeline_morgen": (MORGEN, "tomorrow")}


def _erwartet(token: str, *, wind: bool = False, regen: bool = False) -> list:
    knoepfe = []
    if wind:
        knoepfe.append(("🔍 Wind", f"dd_wind_{token}"))
    if regen:
        knoepfe.append(("🔍 Niederschlag", f"dd_precip_{token}"))
    return [*knoepfe, ("⬅️ Zurück", "glance")]


@pytest.mark.parametrize("befehl", sorted(_TAGE))
@pytest.mark.parametrize("wind, pop, regen, wind_knopf, regen_knopf", [
    # Wind allein
    (39.0, None, None, False, False),
    (39.9, None, None, False, False),
    (40.0, None, None, True, False),
    (None, None, None, False, False),
    # Regenwahrscheinlichkeit allein
    (None, 29, None, False, False),
    (None, 30, None, False, True),
    (None, 0, None, False, False),
    # Regenmenge allein
    (None, None, 0.9, False, False),
    (None, None, 1.0, False, True),
    (None, None, 0.0, False, False),
    # Regen: eine der beiden Groessen genuegt, sonst keine
    (None, 29, 0.9, False, False),
    (None, 30, 0.9, False, True),
    (None, 29, 1.0, False, True),
    # beide Knoepfe in fester Reihenfolge
    (40.0, 30, 1.0, True, True),
])
def test_ac2_detail_knoepfe_ab_grenze_einschliesslich(
        umgebung, befehl, wind, pop, regen, wind_knopf, regen_knopf):
    """
    GIVEN ein Tag der Zeitleiste mit Werten an den Grenzen (oder unbekannt)
    WHEN  die Zeitleiste per Telegram abgerufen wird
    THEN  erscheinen genau die Knoepfe von heute: Wind ab 40, Niederschlag ab
          30 % oder ab 1,0 mm, jeweils einschliesslich.
    """
    tag, token = _TAGE[befehl]
    summary = SegmentWeatherSummary(
        temp_min_c=5.0, temp_max_c=9.0, wind_max_kmh=wind, pop_max_pct=pop,
        precip_sum_mm=regen,
    )
    assert _knoepfe(befehl, _segment(tag, 8, summary)) == _erwartet(
        token, wind=wind_knopf, regen=regen_knopf)


def test_ac2_regenmenge_zaehlt_als_tagessumme(umgebung):
    """
    GIVEN zwei Abschnitte mit je 0,5 mm am selben Tag
    WHEN  die Zeitleiste abgerufen wird
    THEN  erscheint der Niederschlags-Knopf (Tagessumme 1,0 mm).
    """
    halb = SegmentWeatherSummary(temp_min_c=5.0, temp_max_c=9.0, precip_sum_mm=0.5)
    assert _knoepfe(
        "timeline_heute",
        _segment(HEUTE, 8, halb), _segment(HEUTE, 12, halb, segment_id=2),
    ) == _erwartet("today", regen=True)


# --------------------------------------------------------------------------
# AC-3: Regenmuster der Kurzfassung (Regen in allen Stunden)
# --------------------------------------------------------------------------

def _kurzfassung(regen: list[float]) -> str:
    stunden = [
        ForecastDataPoint(
            ts=datetime(2026, 2, 14, 8 + i, tzinfo=timezone.utc), precip_1h_mm=mm)
        for i, mm in enumerate(regen)
    ]
    segment = _segment(
        HEUTE, 8, SegmentWeatherSummary(precip_sum_mm=sum(regen)), stunden,
        dauer=len(regen))
    dc = UnifiedWeatherDisplayConfig(
        trip_id="trip-4044",
        metrics=[MetricConfig(metric_id="precipitation", enabled=True)])
    return CompactSummaryFormatter().format_stage_summary(
        [segment], "Etappe", dc, tz=ZoneInfo("UTC"))


@pytest.mark.parametrize("regen, erwartet", [
    # Schnitt 1,5: Spitze 3,0 = genau das Doppelte
    ([1.0, 1.0, 3.0, 1.0], "Etappe: mäßiger Regen max 10:00"),
    # Schnitt 1,4975: Spitze 2,99 knapp unter dem Doppelten (2,995)
    ([1.0, 1.0, 2.99, 1.0], "Etappe: mäßiger Regen"),
    # deutlich darueber / gleichmaessig
    ([1.0, 1.0, 1.0, 9.0], "Etappe: mäßiger Regen max 11:00"),
    ([1.0, 1.0, 1.0, 1.0], "Etappe: leichter Regen"),
    # Schnitt 0: keine Spitzenstunde
    ([0.0, 0.0, 0.0, 0.0], "Etappe: trocken"),
])
def test_ac3_spitzenstunde_ab_doppeltem_schnitt(regen, erwartet):
    """
    GIVEN Regen in allen Stunden des Tages (bzw. gar keiner)
    WHEN  die staerkste Stunde das Doppelte des Schnitts erreicht oder knapp
          darunter bleibt
    THEN  nennt der Satz die Spitzenstunde bzw. nur das Regenwort (Muster
          "durchgehend"), Zeichen fuer Zeichen wie vor dem Umbau.
    """
    assert _kurzfassung(regen) == erwartet


# --------------------------------------------------------------------------
# Leser: Katalogwerte und Regelfunktionen (RED)
# --------------------------------------------------------------------------

def test_katalog_traegt_die_drei_grenzen():
    """
    GIVEN der Katalog
    WHEN  die Grenzen gelesen werden
    THEN  stehen dort 40 %, 40 km/h / 30 % / 1,0 mm und Faktor 2.
    """
    from app.metric_catalog import (
        AUFKLAPPEN_AB, REGEN_SPITZE_AB_SCHNITT_FAKTOR,
        VORHERSAGE_UNSICHER_UNTER_PCT, get_metric,
    )

    assert VORHERSAGE_UNSICHER_UNTER_PCT == 40
    assert AUFKLAPPEN_AB == {"wind": 40, "rain_probability": 30, "precipitation": 1.0}
    assert REGEN_SPITZE_AB_SCHNITT_FAKTOR == 2
    for kennung in AUFKLAPPEN_AB:
        assert get_metric(kennung).id == kennung


@pytest.mark.parametrize("pct, erwartet", [
    (None, False), (0, True), (39, True), (39.9, True), (40, False), (100, False),
])
def test_leser_vorhersage_unsicher(pct, erwartet):
    """GIVEN eine Sicherheit WHEN gefragt wird THEN unsicher nur unter 40."""
    from output.metric_format import vorhersage_unsicher

    assert vorhersage_unsicher(pct) is erwartet


@pytest.mark.parametrize("metric_id, wert, erwartet", [
    ("wind", None, False), ("wind", 0, False), ("wind", 39.9, False),
    ("wind", 40, True), ("wind", 41, True),
    ("rain_probability", None, False), ("rain_probability", 29, False),
    ("rain_probability", 30, True),
    ("precipitation", None, False), ("precipitation", 0.9, False),
    ("precipitation", 1.0, True),
])
def test_leser_aufklappen_lohnt(metric_id, wert, erwartet):
    """GIVEN ein Tageswert WHEN gefragt wird THEN lohnt es ab der Grenze."""
    from output.metric_format import aufklappen_lohnt

    assert aufklappen_lohnt(metric_id, wert) is erwartet


@pytest.mark.parametrize("spitze, schnitt, erwartet", [
    (3.0, 1.5, True), (2.99, 1.5, False), (3.01, 1.5, True),
    (1.0, 1.0, False), (0.0, 0.0, False), (5.0, 0.0, False),
])
def test_leser_regen_spitze_sticht_heraus(spitze, schnitt, erwartet):
    """GIVEN Spitze und Schnitt WHEN gefragt wird THEN ab dem Doppelten,
    bei Schnitt 0 nie."""
    from output.metric_format import regen_spitze_sticht_heraus

    assert regen_spitze_sticht_heraus(spitze, schnitt) is erwartet


# --------------------------------------------------------------------------
# AC-4: Ratsche und Gegenprobe (RED)
# --------------------------------------------------------------------------

def test_ac4_drei_dateien_ohne_schwelle_im_katalog_scan():
    """
    GIVEN der Katalog-Scan
    WHEN  er die drei Dateien liest
    THEN  meldet er dort keinen SCHWELLE-Fund.
    """
    funde = [f for f in scanne_python([REPO_ROOT / d for d in _DREI_DATEIEN], REPO_ROOT)
             if f.art == SCHWELLE]
    assert not funde, "\n".join(str(f) for f in funde)


def test_ac4_ausnahmeliste_ohne_schwelle_der_drei_dateien():
    """
    GIVEN die Ausnahmeliste und die Konstante der Ratsche
    WHEN  sie gelesen werden
    THEN  steht fuer die drei Dateien keine SCHWELLE mehr, und beide
          Hoechststaende sind gleich und hoechstens 234.
    """
    from tests.unit.test_ein_katalog_eine_verarbeitung_ratsche import HOECHSTSTAND

    ausnahmen = lade_ausnahmen()
    rest = sorted(d for d in _DREI_DATEIEN
                  if SCHWELLE in ausnahmen["eintraege"].get(d, {}))
    assert not rest, f"SCHWELLE noch in der Ausnahmeliste: {rest}"
    assert ausnahmen["hoechststand"] == HOECHSTSTAND <= _HOECHSTSTAND_SOLL


def _katalogwert_tauschen(monkeypatch, name: str, wert) -> None:
    """Im Katalog (Pflicht, raising) und, falls ``metric_format`` den Wert beim
    Import bindet, auch dort."""
    import app.metric_catalog as katalog
    import output.metric_format as verarbeitung

    monkeypatch.setattr(katalog, name, wert)
    monkeypatch.setattr(verarbeitung, name, wert, raising=False)


def test_ac4_gegenprobe_sicherheitsgrenze_wirkt_in_der_risiko_bewertung(monkeypatch):
    """GIVEN Grenze 39 statt 40 WHEN bewertet wird THEN kein Hinweis bei 39."""
    _katalogwert_tauschen(monkeypatch, "VORHERSAGE_UNSICHER_UNTER_PCT", 39)
    assert _HINWEIS not in _risiken(39, _HOHES_RISIKO["wind"])
    assert _HINWEIS in _risiken(38, _HOHES_RISIKO["wind"])


@pytest.mark.parametrize("kennung, feld, wert", [
    ("wind", "wind_max_kmh", 40.0),
    ("rain_probability", "pop_max_pct", 30),
    ("precipitation", "precip_sum_mm", 1.0),
])
def test_ac4_gegenprobe_aufklappgrenze_wirkt_in_der_zeitleiste(
        umgebung, monkeypatch, kennung, feld, wert):
    """GIVEN eine angehobene Grenze WHEN die Zeitleiste kommt THEN fehlt der Knopf."""
    grenzen = {"wind": 40, "rain_probability": 30, "precipitation": 1.0}
    _katalogwert_tauschen(monkeypatch, "AUFKLAPPEN_AB", {**grenzen, kennung: wert + 1})
    summary = SegmentWeatherSummary(temp_min_c=5.0, temp_max_c=9.0, **{feld: wert})
    assert _knoepfe("timeline_heute", _segment(HEUTE, 8, summary)) == _erwartet("today")


def test_ac4_gegenprobe_spitzenfaktor_wirkt_in_der_kurzfassung(monkeypatch):
    """GIVEN Faktor 3 statt 2 WHEN der Satz entsteht THEN keine Spitzenstunde."""
    _katalogwert_tauschen(monkeypatch, "REGEN_SPITZE_AB_SCHNITT_FAKTOR", 3)
    assert _kurzfassung([1.0, 1.0, 3.0, 1.0]) == "Etappe: mäßiger Regen"
