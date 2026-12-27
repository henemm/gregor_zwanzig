"""Issue #4082 (S6d4g, Teil von #4018/#3825): Bewertungsregeln der
Risiko-Bewertung ueber ``metric_format``.

SPEC: docs/specs/fast/risk-engine-bewertung-4082.md

- AC-1..AC-3: Vorher-Nachher an ``RiskEngine.assess_segment`` (echter
  Einstieg). Die Erwartungen beschreiben den Stand VOR dem Umbau, muessen dort
  gruen sein und danach gruen bleiben: Grenzwerte je Katalog-Metrik,
  Gewitterstufen, Exposition, Unsicherheits-Hinweis, Reihenfolge und
  Deduplizierung.
- Leser-Tests: ``gewitter_risiko_stufe``, ``risiko_stufe``,
  ``exposition_risiko_stufe`` in ``output.metric_format`` (RED: fehlen noch;
  Importe stehen deshalb IN den Testfunktionen).
- AC-4: die vier Bewertungsmethoden gibt es nicht mehr, und ``risk_engine.py``
  nennt sie nirgends mehr (RED).

Keine Mocks: echte DTOs, echte Engine. Die Gegenproben tauschen per
``monkeypatch.setitem`` nur einen Katalogwert (die Grenze wirkt also ueber den
Katalog, nicht ueber eine lokale Kopie).
"""
from __future__ import annotations

import ast
from datetime import datetime, timedelta, timezone

import pytest

from app.metric_catalog import get_metric
from app.models import (
    ExposedSection,
    GPXPoint,
    RiskLevel,
    RiskType,
    SegmentWeatherData,
    SegmentWeatherSummary,
    ThunderLevel,
    TripSegment,
)
from services.risk_engine import RiskEngine
from tests.helpers.katalog_verarbeitung_scan import REPO_ROOT

HIGH, MOD, LOW = RiskLevel.HIGH, RiskLevel.MODERATE, RiskLevel.LOW
BEGINN = datetime(2026, 2, 14, 8, tzinfo=timezone.utc)
_VIER_METHODEN = (
    "_check_thunder", "_check_catalog_metric", "_check_confidence",
    "_check_wind_exposition",
)


def _segment(summary: SegmentWeatherSummary, start_km: float = 0.0,
             end_km: float = 5.0) -> SegmentWeatherData:
    return SegmentWeatherData(
        segment=TripSegment(
            segment_id=1,
            start_point=GPXPoint(lat=42.0, lon=9.0, elevation_m=1000.0,
                                 distance_from_start_km=start_km),
            end_point=GPXPoint(lat=42.1, lon=9.1, elevation_m=1500.0,
                               distance_from_start_km=end_km),
            start_time=BEGINN, end_time=BEGINN + timedelta(hours=3),
            duration_hours=3.0, distance_km=end_km - start_km, ascent_m=500.0,
            descent_m=0.0,
        ),
        timeseries=None,
        aggregated=summary,
        fetched_at=BEGINN - timedelta(hours=3),
        provider="openmeteo",
    )


def _bewerte(exposed: list[ExposedSection] | None = None, start_km: float = 0.0,
             end_km: float = 5.0, **werte):
    return RiskEngine().assess_segment(
        _segment(SegmentWeatherSummary(**werte), start_km, end_km), exposed).risks


def _paare(**werte) -> list[tuple[RiskType, RiskLevel]]:
    return [(r.type, r.level) for r in _bewerte(**werte)]


# --------------------------------------------------------------------------
# AC-1: Katalog-Metriken an den Grenzen (Vorher-Nachher, heute gruen)
# --------------------------------------------------------------------------

#: (Feld, Risiko-Art, Wert, erwartete Stufe oder None). Katalog heute:
#: Wind/Boee mittel ab 50 (>=), hoch ueber 70 (>); Niederschlag mittel ab 20;
#: Regenwahrscheinlichkeit mittel ab 80; Windchill hoch unter -20;
#: Sicht hoch unter 100 m.
_GRENZFAELLE = [
    ("wind_max_kmh", RiskType.WIND, 49.9, None),
    ("wind_max_kmh", RiskType.WIND, 50.0, MOD),
    ("wind_max_kmh", RiskType.WIND, 70.0, MOD),
    ("wind_max_kmh", RiskType.WIND, 70.1, HIGH),
    ("wind_max_kmh", RiskType.WIND, None, None),
    ("gust_max_kmh", RiskType.WIND, 49.9, None),
    ("gust_max_kmh", RiskType.WIND, 50.0, MOD),
    ("gust_max_kmh", RiskType.WIND, 70.0, MOD),
    ("gust_max_kmh", RiskType.WIND, 70.1, HIGH),
    ("gust_max_kmh", RiskType.WIND, None, None),
    ("precip_sum_mm", RiskType.RAIN, 19.9, None),
    ("precip_sum_mm", RiskType.RAIN, 20.0, MOD),
    ("precip_sum_mm", RiskType.RAIN, 200.0, MOD),
    ("precip_sum_mm", RiskType.RAIN, None, None),
    ("pop_max_pct", RiskType.RAIN, 79, None),
    ("pop_max_pct", RiskType.RAIN, 80, MOD),
    ("pop_max_pct", RiskType.RAIN, 100, MOD),
    ("pop_max_pct", RiskType.RAIN, None, None),
    ("wind_chill_min_c", RiskType.WIND_CHILL, -19.9, None),
    ("wind_chill_min_c", RiskType.WIND_CHILL, -20.0, None),
    ("wind_chill_min_c", RiskType.WIND_CHILL, -20.1, HIGH),
    ("wind_chill_min_c", RiskType.WIND_CHILL, -60.0, HIGH),
    ("wind_chill_min_c", RiskType.WIND_CHILL, None, None),
    ("visibility_min_m", RiskType.POOR_VISIBILITY, 101, None),
    ("visibility_min_m", RiskType.POOR_VISIBILITY, 100, None),
    ("visibility_min_m", RiskType.POOR_VISIBILITY, 99, HIGH),
    ("visibility_min_m", RiskType.POOR_VISIBILITY, 0, HIGH),
    ("visibility_min_m", RiskType.POOR_VISIBILITY, None, None),
]


@pytest.mark.parametrize("feld, art, wert, stufe", _GRENZFAELLE)
def test_ac1_katalog_metrik_an_der_grenze(feld, art, wert, stufe):
    """
    GIVEN ein Segment mit genau einem Wert knapp darunter, auf oder ueber der
          Grenze (bzw. unbekannt)
    WHEN  die Risiko-Bewertung laeuft
    THEN  entsteht genau das Risiko von heute (Sicht und Windchill unterhalb,
          die uebrigen oberhalb der Grenze) oder keines.
    """
    erwartet = [] if stufe is None else [(art, stufe)]
    assert _paare(**{feld: wert}) == erwartet


@pytest.mark.parametrize("werte, zusatz", [
    (dict(wind_max_kmh=60.0, gust_max_kmh=45.0), {"gust_kmh": 45.0}),
    (dict(gust_max_kmh=75.0), {"gust_kmh": 75.0}),
    (dict(precip_sum_mm=25.0), {"amount_mm": 25.0}),
    (dict(pop_max_pct=90), {"amount_mm": None}),
    (dict(wind_chill_min_c=-25.0), {"feels_like_c": -25.0}),
    (dict(visibility_min_m=50), {"visibility_m": 50}),
])
def test_ac1_zusatzfelder_wie_heute(werte, zusatz):
    """
    GIVEN ein Segment mit genau einem Risiko
    WHEN  die Risiko-Bewertung laeuft
    THEN  traegt das Risiko dieselben Zusatzfelder wie heute (Boee beim Wind,
          Menge beim Niederschlag, keine Menge bei Regenwahrscheinlichkeit,
          gefuehlte Temperatur, Sicht).
    """
    (risiko,) = _bewerte(**werte)
    for feld, wert in zusatz.items():
        assert getattr(risiko, feld) == wert, feld


def test_ac1_reihenfolge_hoch_vor_mittel_sonst_wie_die_regeln():
    """
    GIVEN ein Segment mit Risiken aller Arten in gemischten Stufen
    WHEN  die Risiko-Bewertung laeuft
    THEN  stehen die hohen vor den mittleren, innerhalb einer Stufe in der
          Reihenfolge der Regeln (Gewitter, Wind, Regen, Windchill, Sicht).
    """
    assert _paare(
        thunder_level_max=ThunderLevel.MED, wind_max_kmh=71.0,
        precip_sum_mm=25.0, wind_chill_min_c=-25.0, visibility_min_m=50,
    ) == [
        (RiskType.WIND, HIGH), (RiskType.WIND_CHILL, HIGH),
        (RiskType.POOR_VISIBILITY, HIGH),
        (RiskType.THUNDERSTORM, MOD), (RiskType.RAIN, MOD),
    ]


def test_ac1_reihenfolge_mit_hinweis_und_leichtem_gewitter():
    """
    GIVEN hohes Gewitter, mittlerer Regen, leichter Rest und Sicherheit 30
    WHEN  die Risiko-Bewertung laeuft
    THEN  folgt der Unsicherheits-Hinweis als letztes mittleres Risiko.
    """
    assert _paare(
        thunder_level_max=ThunderLevel.HIGH, pop_max_pct=85,
        wind_max_kmh=55.0, confidence_pct_min=30,
    ) == [
        (RiskType.THUNDERSTORM, HIGH), (RiskType.WIND, MOD),
        (RiskType.RAIN, MOD), (RiskType.LOW_CONFIDENCE, MOD),
    ]


@pytest.mark.parametrize("werte, erwartet, zusatz", [
    # Wind mittel, Boee hoch -> ein Wind-Risiko, hoch, mit Boee
    (dict(wind_max_kmh=60.0, gust_max_kmh=71.0), (RiskType.WIND, HIGH),
     {"gust_kmh": 71.0}),
    # Wind hoch, Boee mittel -> hoch gewinnt
    (dict(wind_max_kmh=71.0, gust_max_kmh=60.0), (RiskType.WIND, HIGH),
     {"gust_kmh": 60.0}),
    # beide mittel -> ein mittleres
    (dict(wind_max_kmh=55.0, gust_max_kmh=55.0), (RiskType.WIND, MOD),
     {"gust_kmh": 55.0}),
    # Niederschlag und Regenwahrscheinlichkeit mittel -> das erste bleibt
    (dict(precip_sum_mm=25.0, pop_max_pct=90), (RiskType.RAIN, MOD),
     {"amount_mm": 25.0}),
    # nur Regenwahrscheinlichkeit -> ohne Menge
    (dict(precip_sum_mm=10.0, pop_max_pct=90), (RiskType.RAIN, MOD),
     {"amount_mm": None}),
])
def test_ac1_deduplizierung_je_art(werte, erwartet, zusatz):
    """
    GIVEN zwei Regeln derselben Risiko-Art schlagen an
    WHEN  die Risiko-Bewertung laeuft
    THEN  bleibt je Art genau ein Risiko, die hoehere Stufe gewinnt, bei
          Gleichstand das zuerst entstandene.
    """
    risiken = _bewerte(**werte)
    assert [(r.type, r.level) for r in risiken] == [erwartet]
    for feld, wert in zusatz.items():
        assert getattr(risiken[0], feld) == wert, feld


def test_ac1_ruhiges_segment_ohne_risiko():
    """GIVEN lauter unauffaellige Werte WHEN bewertet wird THEN kein Risiko."""
    assert _paare(
        wind_max_kmh=10.0, gust_max_kmh=20.0, precip_sum_mm=0.0, pop_max_pct=10,
        wind_chill_min_c=5.0, visibility_min_m=20000,
        thunder_level_max=ThunderLevel.NONE, confidence_pct_min=10,
    ) == []


@pytest.mark.parametrize("metrik, schluessel, neu, feld, wert, vorher, nachher", [
    ("wind", "medium", 55.0, "wind_max_kmh", 50.0, MOD, None),
    ("gust", "high", 80.0, "gust_max_kmh", 75.0, HIGH, MOD),
    ("precipitation", "medium", 25.0, "precip_sum_mm", 20.0, MOD, None),
    ("rain_probability", "medium", 90, "pop_max_pct", 80, MOD, None),
    ("wind_chill", "high_lt", -30.0, "wind_chill_min_c", -25.0, HIGH, None),
    ("visibility", "high_lt", 40.0, "visibility_min_m", 50, HIGH, None),
])
def test_ac1_gegenprobe_grenze_wirkt_ueber_den_katalog(
        monkeypatch, metrik, schluessel, neu, feld, wert, vorher, nachher):
    """
    GIVEN eine im Katalog verschobene Grenze
    WHEN  derselbe Wert bewertet wird
    THEN  aendert sich das Risiko (die Grenze wirkt ueber den Katalog).
    """
    def _stufe():
        risiken = _bewerte(**{feld: wert})
        return risiken[0].level if risiken else None

    assert _stufe() == vorher
    monkeypatch.setitem(get_metric(metrik).risk_thresholds, schluessel, neu)
    assert _stufe() == nachher


# --------------------------------------------------------------------------
# AC-2: Gewitterstufen (Vorher-Nachher, heute gruen)
# --------------------------------------------------------------------------

@pytest.mark.parametrize("gewitter, erwartet", [
    (ThunderLevel.HIGH, [(RiskType.THUNDERSTORM, HIGH)]),
    (ThunderLevel.MED, [(RiskType.THUNDERSTORM, MOD)]),
    (ThunderLevel.LOW, [(RiskType.THUNDERSTORM, LOW)]),
    (ThunderLevel.NONE, []),
    (None, []),
])
def test_ac2_gewitterstufe(gewitter, erwartet):
    """
    GIVEN ein Segment mit Gewitterstufe hoch, mittel, leicht, keine oder
          unbekannt
    WHEN  die Risiko-Bewertung laeuft
    THEN  entsteht ein Gewitter-Risiko hoch, mittel, leicht bzw. keines.
    """
    assert _paare(thunder_level_max=gewitter) == erwartet


@pytest.mark.parametrize("gewitter, erwartet", [
    (ThunderLevel.LOW, [(RiskType.THUNDERSTORM, LOW)]),
    (ThunderLevel.MED, [(RiskType.THUNDERSTORM, MOD)]),
    (None, []),
])
def test_ac2_hohe_cape_zaehlt_nicht_zusaetzlich(gewitter, erwartet):
    """
    GIVEN eine hohe CAPE (3000 J/kg) neben der Gewitterstufe
    WHEN  die Risiko-Bewertung laeuft
    THEN  bleibt es bei genau dem Gewitter-Risiko der Stufe (bzw. keinem).
    """
    assert _paare(thunder_level_max=gewitter, cape_max_jkg=3000.0) == erwartet


# --------------------------------------------------------------------------
# AC-3: Exposition und Unsicherheits-Hinweis (Vorher-Nachher, heute gruen)
# --------------------------------------------------------------------------

def _grat(start_km: float, end_km: float) -> ExposedSection:
    return ExposedSection(start_km=start_km, end_km=end_km,
                          max_elevation_m=2200.0, exposition_type="GRAT")


def _exposition(exposed=None, start_km=0.0, end_km=5.0, **werte):
    return [(r.level, r.gust_kmh) for r in
            _bewerte(exposed, start_km, end_km, **werte)
            if r.type == RiskType.WIND_EXPOSITION]


#: Katalog heute: Exposition Wind mittel ab 30, hoch ab 50; Boee mittel ab
#: 40, hoch ab 60 (jeweils einschliesslich).
@pytest.mark.parametrize("wind, boe, stufe", [
    (29.9, None, None), (30.0, None, MOD), (49.9, None, MOD), (50.0, None, HIGH),
    (None, 39.9, None), (None, 40.0, MOD), (None, 59.9, MOD), (None, 60.0, HIGH),
    (None, None, None),
    (29.9, 39.9, None),
    (30.0, 39.9, MOD), (29.9, 40.0, MOD), (30.0, 40.0, MOD),
    (30.0, 60.0, HIGH), (50.0, 39.9, HIGH), (50.0, 60.0, HIGH),
    (10.0, 60.0, HIGH),
])
def test_ac3_exposition_wind_und_boe(wind, boe, stufe):
    """
    GIVEN ein Segment, das einen exponierten Abschnitt ueberlappt
    WHEN  Wind und Boee unter, auf oder ueber den Expositions-Grenzen liegen
    THEN  entsteht das Expositions-Risiko wie heute: hoch vor mittel, mit der
          Boee als Zusatzfeld, oder keines.
    """
    erwartet = [] if stufe is None else [(stufe, boe)]
    assert _exposition([_grat(2.0, 3.0)], wind_max_kmh=wind,
                       gust_max_kmh=boe) == erwartet


@pytest.mark.parametrize("exposed, start_km, end_km, ueberlappt", [
    (None, 0.0, 5.0, False),
    ([], 0.0, 5.0, False),
    ([_grat(2.0, 3.0)], 0.0, 5.0, True),
    ([_grat(4.9, 8.0)], 0.0, 5.0, True),
    ([_grat(5.0, 8.0)], 0.0, 5.0, False),   # beruehrt nur am Ende
    ([_grat(0.0, 5.0)], 5.0, 9.0, False),   # beruehrt nur am Anfang
    ([_grat(0.0, 5.1)], 5.0, 9.0, True),
    ([_grat(10.0, 12.0), _grat(1.0, 2.0)], 0.0, 5.0, True),
    ([_grat(10.0, 12.0)], 0.0, 5.0, False),
])
def test_ac3_exposition_nur_bei_ueberlappung(exposed, start_km, end_km, ueberlappt):
    """
    GIVEN hoher Wind und ein Segment, das einen exponierten Abschnitt
          ueberlappt oder nicht (bzw. ihn nur beruehrt)
    WHEN  die Risiko-Bewertung laeuft
    THEN  entsteht das Expositions-Risiko nur bei echter Ueberlappung.
    """
    erwartet = [(HIGH, 65.0)] if ueberlappt else []
    assert _exposition(exposed, start_km, end_km, wind_max_kmh=55.0,
                       gust_max_kmh=65.0) == erwartet


def test_ac3_exposition_steht_neben_dem_wind_risiko():
    """
    GIVEN Wind 55 (mittel) auf einem exponierten Abschnitt (hoch)
    WHEN  die Risiko-Bewertung laeuft
    THEN  stehen Expositions-Risiko (hoch) und Wind-Risiko (mittel) beide da.
    """
    assert _paare(exposed=[_grat(1.0, 2.0)], wind_max_kmh=55.0) == [
        (RiskType.WIND_EXPOSITION, HIGH), (RiskType.WIND, MOD),
    ]


_HINWEIS = (RiskType.LOW_CONFIDENCE, MOD)

#: Hohe Risiken, die den Hinweis ausloesen (Gewitter, Wind, Boee).
_LOEST_AUS = {
    "gewitter": dict(thunder_level_max=ThunderLevel.HIGH),
    "wind": dict(wind_max_kmh=71.0),
    "boe": dict(gust_max_kmh=71.0),
}
#: Hohe Risiken anderer Art und mittlere Risiken loesen nicht aus.
_LOEST_NICHT_AUS = {
    "kaelte": dict(wind_chill_min_c=-30.0),
    "sicht": dict(visibility_min_m=10),
    "exposition_hoch": dict(exposed=[_grat(1.0, 2.0)], wind_max_kmh=55.0),
    "gewitter_mittel": dict(thunder_level_max=ThunderLevel.MED),
    "wind_mittel": dict(wind_max_kmh=60.0),
    "regen_mittel": dict(precip_sum_mm=200.0, pop_max_pct=100),
    "ruhig": dict(),
}


@pytest.mark.parametrize("fall", sorted(_LOEST_AUS))
@pytest.mark.parametrize("sicherheit, hinweis", [
    (0, True), (39, True), (40, False), (41, False), (None, False),
])
def test_ac3_hinweis_bei_hohem_risiko_nur_unter_40(fall, sicherheit, hinweis):
    """
    GIVEN ein hohes Gewitter-, Wind- oder Boeen-Risiko
    WHEN  die Vorhersage-Sicherheit 0/39/40/41 oder unbekannt ist
    THEN  kommt der Unsicherheits-Hinweis nur unter 40, als letztes Risiko.
    """
    ohne = _paare(**_LOEST_AUS[fall])
    assert ohne and ohne[0][1] == HIGH
    assert _paare(confidence_pct_min=sicherheit, **_LOEST_AUS[fall]) == (
        ohne + ([_HINWEIS] if hinweis else []))


@pytest.mark.parametrize("sicherheit, hinweis", [(39, True), (40, False), (None, False)])
def test_ac3_hinweis_bei_hohem_regenrisiko(monkeypatch, sicherheit, hinweis):
    """
    GIVEN ein hohes Regenrisiko (der Katalog vergibt fuer Regen heute nur
          "mittel"; die Grenze "hoch ueber 30 mm" wird dafuer im Katalog gesetzt)
    WHEN  die Vorhersage-Sicherheit 39, 40 oder unbekannt ist
    THEN  kommt der Unsicherheits-Hinweis nur bei 39 dazu.
    """
    monkeypatch.setitem(get_metric("precipitation").risk_thresholds, "high", 30.0)
    paare = _paare(precip_sum_mm=40.0, confidence_pct_min=sicherheit)
    assert paare[0] == (RiskType.RAIN, HIGH)
    assert (_HINWEIS in paare) is hinweis


@pytest.mark.parametrize("fall", sorted(_LOEST_NICHT_AUS))
@pytest.mark.parametrize("sicherheit", [0, 39, 40, None])
def test_ac3_ohne_hohes_gewitter_wind_regen_nie_ein_hinweis(fall, sicherheit):
    """
    GIVEN kein hohes Gewitter-, Wind- oder Regen-Risiko (hohe Kaelte, Sicht
          oder Exposition zaehlen nicht)
    WHEN  die Vorhersage-Sicherheit beliebig niedrig ist
    THEN  erscheint der Unsicherheits-Hinweis nie.
    """
    werte = dict(_LOEST_NICHT_AUS[fall])
    assert _HINWEIS not in _paare(confidence_pct_min=sicherheit, **werte)


# --------------------------------------------------------------------------
# Leser in metric_format (RED: Funktionen fehlen noch)
# --------------------------------------------------------------------------

@pytest.mark.parametrize("level, erwartet", [
    (ThunderLevel.HIGH, HIGH), (ThunderLevel.MED, MOD), (ThunderLevel.LOW, LOW),
    (ThunderLevel.NONE, None), (None, None), ("UNBEKANNT", None),
])
def test_leser_gewitter_risiko_stufe(level, erwartet):
    """GIVEN eine Gewitterstufe WHEN gefragt wird THEN die Risikostufe oder None."""
    from output.metric_format import gewitter_risiko_stufe

    assert gewitter_risiko_stufe(level) == erwartet


@pytest.mark.parametrize("metric_id, wert, erwartet", [
    # Wind und Boee: mittel ab 50 (>=), hoch ueber 70 (>)
    ("wind", 49.9, None), ("wind", 50.0, MOD), ("wind", 70.0, MOD),
    ("wind", 70.1, HIGH), ("wind", None, None),
    ("gust", 49.9, None), ("gust", 50.0, MOD), ("gust", 70.0, MOD),
    ("gust", 70.1, HIGH), ("gust", None, None),
    # Niederschlag, Regenwahrscheinlichkeit: nur mittel
    ("precipitation", 19.9, None), ("precipitation", 20.0, MOD),
    ("precipitation", 500.0, MOD), ("precipitation", None, None),
    ("rain_probability", 79, None), ("rain_probability", 80, MOD),
    ("rain_probability", 100, MOD),
    # Windchill und Sicht: hoch unterhalb (<)
    ("wind_chill", -20.0, None), ("wind_chill", -20.1, HIGH),
    ("wind_chill", 10.0, None), ("wind_chill", None, None),
    ("visibility", 100, None), ("visibility", 99, HIGH), ("visibility", 0, HIGH),
    ("visibility", None, None),
    # unbekannte Kennung, Metrik ohne Schwellen
    ("gibt_es_nicht", 1000.0, None), ("cape", 5000.0, None),
])
def test_leser_risiko_stufe(metric_id, wert, erwartet):
    """GIVEN Kennung und Wert WHEN gefragt wird THEN die Stufe wie heute oder None."""
    from output.metric_format import risiko_stufe

    assert risiko_stufe(metric_id, wert) == erwartet


def test_leser_risiko_stufe_hoch_unterhalb_hat_vorrang(monkeypatch):
    """
    GIVEN eine Metrik mit hoch-unterhalb UND mittel-Grenze
    WHEN  ein Wert unter beiden liegt bzw. nur die mittel-Grenze erreicht
    THEN  gewinnt hoch-unterhalb zuerst, sonst gilt mittel (Reihenfolge
          high_lt, high, medium).
    """
    from output.metric_format import risiko_stufe

    schwellen = get_metric("visibility").risk_thresholds
    monkeypatch.setitem(schwellen, "medium", 0.0)
    assert risiko_stufe("visibility", 50) == HIGH
    assert risiko_stufe("visibility", 150) == MOD


def test_leser_risiko_stufe_liest_den_katalog(monkeypatch):
    """GIVEN eine verschobene Katalog-Grenze WHEN gefragt wird THEN gilt sie."""
    from output.metric_format import risiko_stufe

    monkeypatch.setitem(get_metric("wind").risk_thresholds, "high", 60.0)
    assert risiko_stufe("wind", 65.0) == HIGH


@pytest.mark.parametrize("wind, boe, erwartet", [
    (29.9, None, None), (30.0, None, MOD), (50.0, None, HIGH),
    (None, 39.9, None), (None, 40.0, MOD), (None, 60.0, HIGH),
    (None, None, None), (29.9, 39.9, None),
    (30.0, 40.0, MOD), (30.0, 60.0, HIGH), (50.0, 39.9, HIGH), (10.0, 60.0, HIGH),
])
def test_leser_exposition_risiko_stufe(wind, boe, erwartet):
    """GIVEN Wind und Boee WHEN gefragt wird THEN hoch vor mittel, sonst None."""
    from output.metric_format import exposition_risiko_stufe

    assert exposition_risiko_stufe(wind, boe) == erwartet


def test_leser_exposition_ohne_schwellen_wird_uebersprungen(monkeypatch):
    """GIVEN Wind ohne Expositions-Grenzen WHEN gefragt wird THEN zaehlt nur die Boee."""
    from output.metric_format import exposition_risiko_stufe

    schwellen = get_metric("wind").exposition_risk_thresholds
    monkeypatch.delitem(schwellen, "high")
    monkeypatch.delitem(schwellen, "medium")
    assert exposition_risiko_stufe(80.0, None) is None
    assert exposition_risiko_stufe(80.0, 45.0) == MOD


# --------------------------------------------------------------------------
# AC-4: die vier Methoden entfallen ersatzlos (RED)
# --------------------------------------------------------------------------

@pytest.mark.parametrize("name", _VIER_METHODEN)
def test_ac4_methode_gibt_es_nicht_mehr(name):
    """GIVEN die Risiko-Bewertung WHEN nach der Methode gefragt wird THEN fehlt sie."""
    assert not hasattr(RiskEngine, name), f"RiskEngine.{name} existiert noch"


def test_ac4_risk_engine_nennt_die_methoden_nirgends():
    """
    GIVEN der Quelltext der Risiko-Bewertung
    WHEN  er nach Definition, Aufruf oder Verweis der vier Methoden durchsucht
          wird (unabhaengig vom Scan-Helfer)
    THEN  gibt es keinen Treffer.
    """
    def _name(knoten: ast.AST) -> str | None:
        if isinstance(knoten, (ast.FunctionDef, ast.AsyncFunctionDef)):
            return knoten.name
        if isinstance(knoten, ast.Attribute):
            return knoten.attr
        if isinstance(knoten, ast.Name):
            return knoten.id
        return None

    pfad = REPO_ROOT / "src/services/risk_engine.py"
    baum = ast.parse(pfad.read_text(encoding="utf-8"))
    treffer = sorted((k.lineno, _name(k)) for k in ast.walk(baum)
                     if _name(k) in _VIER_METHODEN)
    assert not treffer, treffer
