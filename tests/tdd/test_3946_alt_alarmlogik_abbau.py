"""Issue #3946: Abbau der alten Aenderungs-Alarmlogik, Verhalten unveraendert.

SPEC: docs/specs/fast/feat-3946-alt-alarmlogik-abbau.md

Geprueft wird am Wirkort: der Alarmlauf eines Trips (``check_and_send_alerts``
und ``check_all_trips``) und die Auswertung (``DeviationAlertEngine.evaluate``).
Alle Faelle liefen gegen den Stand vor dem Abbau ebenso gruen; die Sollwerte
stammen aus dem Vergleich alt gegen neu
(``docs/artifacts/feat-3946-alt-alarmlogik-abbau/vergleich-alt-neu.txt``).
"""
from __future__ import annotations

from datetime import datetime, timezone

import pytest

from app.ampel import resolve_ampel
from app.models import (
    AlertMetric, AlertRule, AlertRuleKind, AlertSeverity, MetricConfig,
    SegmentWeatherSummary, UnifiedWeatherDisplayConfig,
)
from services.deviation_alert_engine import DeviationAlertEngine
from services.point_weather import AlertEvaluationConfig, PointWeatherData
from tests.helpers.alert_log_fixtures import settings_email_only, weather
from tests.tdd.test_2794_teil3_alarmquelle import (
    MIT_ALARM_AB, OHNE_ALARM_AB, _ampel, _block1_lauf, _block2_lauf, _premium,
    _trip, _uid,
)

TH, RAIN = "thunder_onset_utc", "precip_heavy_onset_utc"


# ═══ AC-1 / AC-2: welche Trips ueberhaupt alarmieren ═════════════════════════

def _regel(enabled: bool) -> AlertRule:
    return AlertRule(id="r", kind=AlertRuleKind.DELTA, metric=AlertMetric.WIND_GUST,
                     threshold=20.0, severity=AlertSeverity.WARNING, enabled=enabled)


def _nur(quelle: str):
    """Trip mit ``alert_on_changes=False``, dessen einzige Alarmquelle ``quelle``
    ist. Boeen springen gruen -> orange; ohne ampel-Schluessel gilt fuer die
    Farbe die Vorlage „allgemein" (Boeen „Alarm ab Orange")."""
    trip = _trip(f"trip-3946-{quelle}", MIT_ALARM_AB)
    dc = trip.display_config
    if quelle == "ampel":
        return trip
    dc.ampel = None
    if quelle == "ampel_nie":
        dc.ampel = _ampel(boeen=OHNE_ALARM_AB)
    elif quelle == "stufen":
        dc.metric_alert_levels = {"wind_gust": "standard"}
    elif quelle == "preset":
        dc.alert_preset = "standard"
    elif quelle == "preset_aus":
        dc.alert_preset = "deaktiviert"
    elif quelle == "regel":
        trip.alert_rules = [_regel(True)]
    elif quelle == "regel_aus":
        trip.alert_rules = [_regel(False)]
    elif quelle == "ohne_anzeige_einstellung":
        trip.display_config = None
    return trip


QUELLEN = [
    ("ampel", True), ("stufen", True), ("preset", True), ("regel", True),
    ("keine", False), ("ampel_nie", False), ("preset_aus", False), ("regel_aus", False),
    ("ohne_anzeige_einstellung", False),
]


@pytest.mark.parametrize("quelle,alarmiert", QUELLEN)
def test_ac1_ac2_einzelaufruf(quelle, alarmiert):
    """GIVEN alert_on_changes=False und nur diese eine Quelle / WHEN Boeen auf
    Alarmfarbe springen / THEN Alarm genau bei einer aktiven Quelle."""
    mails = _block1_lauf(_uid(f"b1-{quelle}"), _nur(quelle))
    assert bool(mails) is alarmiert, (quelle, mails)


@pytest.mark.parametrize("quelle,alarmiert", QUELLEN[:-1])
def test_ac1_ac2_prueflauf(quelle, alarmiert, monkeypatch):
    """Derselbe Trip im regelmaessigen Prueflauf ueber alle Trips (den Fall ohne
    Anzeige-Einstellung gibt es hier nicht: der Lader ergaenzt sie)."""
    ergebnis, mails = _block2_lauf(_uid(f"b2-{quelle}"), _nur(quelle), monkeypatch)
    assert (ergebnis.alerts_sent, bool(mails)) == (int(alarmiert), alarmiert), (quelle, mails)


# ═══ AC-3: Beginn-Alarme (frueher/spaeter) ═══════════════════════════════════

NIE = resolve_ampel({"display_config": {"ampel": {
    "template": "allgemein",
    "metrics": {m: {"alarm_ab": "never"} for m in resolve_ampel({})["metrics"]},
}}})


def _dc(**aktiv: bool) -> UnifiedWeatherDisplayConfig:
    """Wetter-Auswahl; ``temperature`` haelt sie gefuellt (leer = nie eingestellt)."""
    metriken = {"temperature": True, **aktiv}
    return UnifiedWeatherDisplayConfig(trip_id="t-3946", metrics=[
        MetricConfig(metric_id=m, enabled=an) for m, an in metriken.items()])


def _punkt(stunde: float) -> PointWeatherData:
    beginn = datetime(2026, 8, 20, int(stunde), int(stunde % 1 * 60))
    return PointWeatherData(
        id="1", name="P", lat=47.0, lon=12.0, timeseries=None,
        aggregated=SegmentWeatherSummary(**{TH: beginn, RAIN: beginn}),
        fetched_at=datetime.now(timezone.utc), provider="t-3946",
    )


def _gemeldet(dc, levels, verschiebung_h: float, ergaenzen: bool = False) -> list[str]:
    """Gemeldete Beginn-Groessen ueber den echten Pruefweg der Engine."""
    config = AlertEvaluationConfig(
        metric_alert_levels=levels, display_config=dc,
        supplement_missing_levels=ergaenzen, ampel=NIE)
    ergebnis = DeviationAlertEngine().evaluate(
        [_punkt(12)], [_punkt(12 + verschiebung_h)], config, {})
    return [c.metric for c in ergebnis.changes]


@pytest.mark.parametrize("levels", [None, {}, {"thunder_level": "off"}, {"wind_gust": "sensibel"}])
@pytest.mark.parametrize("verschiebung,meldet", [(-1, True), (-0.5, False), (2.5, False), (3, True)])
def test_ac3_ohne_gespeicherte_stufe_gilt_standard(levels, verschiebung, meldet):
    """GIVEN Gewitter und Regen aktiv, keine Beginn-Stufe gespeichert / WHEN der
    Beginn sich verschiebt / THEN Alarm ab 1 h frueher bzw. 3 h spaeter."""
    assert _gemeldet(_dc(thunder=True, precipitation=True), levels, verschiebung) == (
        [TH, RAIN] if meldet else [])


@pytest.mark.parametrize("stufe,frueher,spaeter", [
    ("entspannt", 2, 4), ("standard", 1, 3), ("sensibel", 1, 2)])
def test_ac3_gespeicherte_stufe_bestimmt_die_schwelle(stufe, frueher, spaeter):
    dc = _dc(thunder=True, precipitation=True)
    levels = {"thunder_onset": stufe, "precipitation_heavy_onset": "off"}
    for h, soll in ((-frueher, [TH]), (-frueher + 0.5, []), (spaeter, [TH]), (spaeter - 0.5, [])):
        assert _gemeldet(dc, levels, h) == soll, (stufe, h)


@pytest.mark.parametrize("dc,levels,soll", [
    # „off" gilt je Beginn-Groesse, die andere bleibt auf Standard.
    (_dc(thunder=True, precipitation=True), {"thunder_onset": "off"}, [RAIN]),
    # Abgewaehlte oder nicht gelistete Metrik: kein Alarm, auch mit Stufe.
    (_dc(thunder=False, precipitation=True), {"thunder_onset": "sensibel"}, [RAIN]),
    (_dc(precipitation=True), {"thunder_onset": "sensibel"}, [RAIN]),
    (_dc(thunder=False, precipitation=False), {}, []),
    # Unbekannte Stufe: kein Alarm fuer diese Groesse.
    (_dc(thunder=True, precipitation=True), {"thunder_onset": "gibtsnicht"}, [RAIN]),
    # Nie eingestellte Auswahl (leeres metrics[]): ohne jede Stufe nichts, mit
    # irgendeiner Stufe gelten beide Beginn-Alarme.
    (UnifiedWeatherDisplayConfig(trip_id="t", metrics=[]), None, []),
    (UnifiedWeatherDisplayConfig(trip_id="t", metrics=[], alert_preset="standard"), None, []),
    (UnifiedWeatherDisplayConfig(trip_id="t", metrics=[]), {"wind_gust": "off"}, [TH, RAIN]),
])
def test_ac3_kein_beginn_alarm_bei_off_oder_abwahl(dc, levels, soll):
    assert _gemeldet(dc, levels, -4) == soll


@pytest.mark.parametrize("ergaenzen,soll", [(False, []), (True, [TH, RAIN])])
def test_ac3_vergleich_ohne_metrik_auswahl(ergaenzen, soll):
    """Ohne Auswahl (``display_config=None``) ergaenzt nur der Schalter des
    Vergleichs fehlende Stufen."""
    assert _gemeldet(None, {"wind_gust": "standard"}, -4, ergaenzen) == soll


@pytest.mark.parametrize("aktiv,alarm", [(True, True), (False, False)])
def test_ac3_beginn_alarm_geht_ueber_den_alarmlauf_hinaus(aktiv, alarm):
    """Dieselbe Regel bis zum Versand (``check_and_send_alerts``)."""
    from services.trip_alert import TripAlertService

    uid, mails = _uid("onset"), []
    trip = _trip("trip-3946-onset", OHNE_ALARM_AB)
    trip.report_config.alert_on_changes = True
    trip.display_config.metrics = _dc(thunder=aktiv).metrics
    _premium(uid)
    TripAlertService(
        settings=settings_email_only(), user_id=uid, throttle_hours=0,
        mail_sink=lambda subject, body, **_kw: mails.append(subject),
    ).check_and_send_alerts(
        trip, [weather(1, **{TH: datetime(2026, 8, 20, 17)})],
        fresh_weather=[weather(1, **{TH: datetime(2026, 8, 20, 15)})])
    assert bool(mails) is alarm, mails


def test_gelbe_aenderung_wird_nicht_verschluckt():
    """#638 am Wirkort: auch die geringste Schwere (Gelb) wird gemeldet, wenn
    der Nutzer „Alarm ab Gelb" gewaehlt hat."""
    ampel = resolve_ampel({"display_config": {"ampel": _ampel(boeen={"alarm_ab": "yellow"})}})

    def punkt(boeen, pid="1"):
        p = _punkt(12)
        p.id, p.aggregated = pid, SegmentWeatherSummary(gust_max_kmh=boeen)
        return p

    config = AlertEvaluationConfig(display_config=_dc(gust=True), ampel=ampel)
    engine = DeviationAlertEngine()
    # Zwei Abschnitte: gemeldet wird nur der, dessen Farbe wechselt.
    ergebnis = engine.evaluate(
        [punkt(20.0), punkt(20.0, "2")], [punkt(25.0, "2"), punkt(35.0)], config, {})
    assert [(c.metric, c.segment_id, c.severity.value) for c in ergebnis.changes] == [
        ("gust_max_kmh", "1", "minor")]
    # Ohne passenden Abschnitt im frischen Stand gibt es keinen Vergleich.
    assert not engine.evaluate([punkt(20.0)], [punkt(35.0, "2")], config, {}).changes
