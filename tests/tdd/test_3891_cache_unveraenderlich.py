"""TDD RED -- Issue #3891: gleiche Wetterdaten ergeben denselben Gewittervermerk,
egal wie oft verschickt wird.

SPEC: docs/specs/modules/fix_3891_cache_unveraenderlich.md (AC-1 bis AC-7)

Ersetzt wird nur der Netzrand: ``RandProvider`` ist ein echter
``OpenMeteoProvider``, dessen zwei Abrufe (Vorhersage, Ensemble) feste Werte
liefern; am Versandende wird ``EmailOutput.send`` mitgeschrieben. Cache,
Single-Flight, Ensemble-Anpassung und Mail-Aufbau laufen echt.
"""
from __future__ import annotations

# ruff: noqa: F811

import re
import threading
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone

import pytest

from app.models import (
    ForecastDataPoint,
    ForecastMeta,
    GPXPoint,
    NormalizedTimeseries,
    Provider,
    ThunderLevel,
    TripSegment,
)
from providers.openmeteo import EnsembleHourStats, OpenMeteoProvider
from tests.tdd._briefing_parallel_fixtures import (  # noqa: F401
    briefing_settings,
    neue_breite,
    neue_kennung,
    pruefling_aus_worktree,
    umgebung,
    warn_trip,
    warnquellen,
)

pruefling_aus_worktree()

DAEMPFUNG_PCT = 5    # unter MODELLLAUF_DAEMPFUNG_MAX_PCT
ANHEBUNG_PCT = 80    # ab MODELLLAUF_ANHEBUNG_MIN_PCT
ROHWERTE = (ThunderLevel.MED, ("cape",), None, None, None, None)


class RandProvider(OpenMeteoProvider):
    """Open-Meteo mit festen Werten am Netzrand; zaehlt die Abrufe."""

    def __init__(self, anteil_pct: int, *, ausfall: bool = False) -> None:
        super().__init__()
        self._anteil = anteil_pct
        self._ausfall = ausfall
        self.abrufe: list[tuple] = []
        self.im_abruf = threading.Event()
        self.weiter = threading.Event()
        self.weiter.set()

    def fetch_forecast(self, location, start=None, end=None,
                       enrich_ensemble=True, enrich_snow=True):
        self.abrufe.append((location.latitude, start, end))
        self.im_abruf.set()
        assert self.weiter.wait(20), "Testaufbau: Abruf wurde nie freigegeben"
        tag = start.astimezone(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)
        punkte = [
            ForecastDataPoint(
                ts=tag + timedelta(hours=h), t2m_c=15.0, wind10m_kmh=10.0, gust_kmh=20.0,
                precip_1h_mm=0.0, cloud_total_pct=50, pop_pct=10,
                thunder_level=ThunderLevel.MED, thunder_level_signals=["cape"],
            )
            for h in range(48)
        ]
        meta = ForecastMeta(provider=Provider.OPENMETEO, model="test", grid_res_km=1.0,
                            thunder_unavailable=self._ausfall)
        return NormalizedTimeseries(meta=meta, data=punkte)

    def _fetch_ensemble_spread(self, location, start, end):
        tag = start.astimezone(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)
        return {tag + timedelta(hours=h): EnsembleHourStats(1.5, 0.8, self._anteil)
                for h in range(48)}


@pytest.fixture
def rand(monkeypatch, umgebung, warnquellen, tmp_path):
    import services.official_alerts.base as base

    # Keine amtliche Quelle (warnquellen stellt den Bestand danach wieder her).
    base._REGISTERED_SOURCES.clear()
    monkeypatch.setattr("providers.openmeteo.DIAGNOSTICS_PATH", tmp_path / "calls.jsonl")

    def installiere(anteil_pct: int, **kw) -> RandProvider:
        prov = RandProvider(anteil_pct, **kw)
        monkeypatch.setattr("providers.base.get_provider", lambda name, _p=prov: prov)
        return prov
    return installiere


@pytest.fixture
def post(monkeypatch):
    """Mitschrift der Mail am Transportrand."""
    from output.channels.email import EmailOutput

    mails: list[str] = []
    monkeypatch.setattr(EmailOutput, "send",
                        lambda self, *, subject, body, **kw: mails.append(body))
    return mails


def _werte(dp) -> tuple:
    return (dp.thunder_level, tuple(dp.thunder_level_signals or ()),
            dp.thunder_probability_pct, dp.spread_t2m_k, dp.spread_precip_mm,
            dp.confidence_pct)


def _versand(trip, user_id: str) -> list:
    """EIN echter Abendversand; liefert je Segment die Werte, die der Bericht bekam."""
    from services.trip_report_scheduler import TripReportSchedulerService

    class Beobachter(TripReportSchedulerService):
        def _build_trip_report_request(self, **kwargs):
            self.segmente = kwargs["segment_weather"]
            return super()._build_trip_report_request(**kwargs)

    dienst = Beobachter(settings=briefing_settings(), user_id=user_id)
    ergebnis = dienst._send_trip_report_outcome(
        trip, "evening", on_demand=True, target_date=trip.stages[0].date)
    assert ergebnis == "sent", f"Setup: Versand nicht gelungen ({ergebnis})"
    assert all(s.timeseries and s.timeseries.data for s in dienst.segmente)
    return [[_werte(dp) for dp in s.timeseries.data] for s in dienst.segmente]


def _trip():
    lat = neue_breite()
    return warn_trip([(lat, 11.40), (lat + 0.01, 11.41)])


def _stufenwoerter(mail: str) -> list[str]:
    """Gewitterstufen im sichtbaren Mailtext, in Reihenfolge."""
    text = re.sub(r"<[^>]+>", " ", re.sub(r"(?s)<style.*?</style>", " ", mail))
    return re.findall(r"\b(gering|niedrig|leicht|mittel|mäßig|hoch)\b", text.lower())


def _segment(lat: float, sid=1) -> TripSegment:
    start = (datetime.now(timezone.utc) + timedelta(days=1)).replace(
        hour=8, minute=0, second=0, microsecond=0)
    punkt = GPXPoint(lat=lat, lon=11.40, elevation_m=1000.0, distance_from_start_km=0.0)
    return TripSegment(segment_id=sid, start_point=punkt, end_point=punkt, start_time=start,
                       end_time=start + timedelta(hours=4), duration_hours=4.0,
                       distance_km=0.0, ascent_m=0, descent_m=0)


def _dienst(user_id: str):
    from services.trip_report_scheduler import TripReportSchedulerService

    return TripReportSchedulerService(settings=briefing_settings(), user_id=user_id)


def _cache_eintraege() -> list:
    from services.weather_cache import get_shared_weather_cache

    eintraege = list(get_shared_weather_cache()._cache.values())
    assert eintraege, "Setup: nichts im Cache"
    return eintraege


def test_ac1_dreimal_verschickt_dreimal_dieselbe_abgeschwaechte_stufe(rand, post):
    """GIVEN Stufe mittel, Modellanteil unter der Daempfungsschwelle WHEN derselbe
    Trip dreimal in der Cache-Frist verschickt wird THEN nennen alle drei
    Nachrichten dieselbe, EINMAL abgeschwaechte Stufe."""
    rand(DAEMPFUNG_PCT)
    trip, nutzer = _trip(), neue_kennung("3891")
    laeufe = [_versand(trip, nutzer) for _ in range(3)]

    stufen = [{w[0] for seg in lauf for w in seg} for lauf in laeufe]
    assert len(post) == 3
    woerter = [_stufenwoerter(m) for m in post]
    assert woerter[0], "Setup: die Mail nennt keine Gewitterstufe"
    assert stufen == [{ThunderLevel.LOW}] * 3, f"Stufen je Versand: {stufen}"
    assert woerter[0] == woerter[1] == woerter[2]


def test_ac2_anhebung_alle_sechs_werte_in_jedem_versand_gleich(rand, post):
    """GIVEN Modellanteil ueber der Anhebungsschwelle WHEN mehrfach verschickt
    THEN sind alle sechs Werte in allen Versaenden gleich und der Cache
    behaelt die Rohwerte."""
    rand(ANHEBUNG_PCT)
    trip, nutzer = _trip(), neue_kennung("3891")
    laeufe = [_versand(trip, nutzer) for _ in range(3)]

    stufe, traeger, anteil, s_t, s_p, _ = laeufe[0][0][0]
    assert (stufe, anteil, s_t, s_p) == (ThunderLevel.HIGH, ANHEBUNG_PCT, 1.5, 0.8)
    assert "modelllauf" in traeger
    assert laeufe[0] == laeufe[1] == laeufe[2]

    roh = {_werte(dp) for e in _cache_eintraege() for dp in e.timeseries.data}
    assert roh == {ROHWERTE}, f"Der Cache haelt keine Rohwerte mehr: {roh}"


def test_ac3_zwei_segmente_mit_derselben_reihe_je_einmal_abgeschwaecht(rand):
    """GIVEN zwei Segmente mit derselben Cache-Reihe WHEN ein Versandlauf sie
    laedt und anpasst THEN ist jedes genau einmal abgeschwaecht."""
    prov = rand(DAEMPFUNG_PCT)
    lat = neue_breite()
    dienst = _dienst(neue_kennung("3891"))
    daten = dienst._fetch_weather([_segment(lat, 1), _segment(lat, 2)])
    assert len(prov.abrufe) == 1, "Setup: beide Segmente muessen dieselbe Reihe bekommen"
    dienst._enrich_ensemble_for_trip(None, daten)

    stufen = [{dp.thunder_level for dp in d.timeseries.data} for d in daten]
    assert stufen == [{ThunderLevel.LOW}, {ThunderLevel.LOW}]


def _leader_und_wartender(prov, monkeypatch, lat: float, a: str, b: str) -> tuple:
    """Zwei gleichzeitige Abrufe desselben Punkts; liefert (Leader, Wartender).

    ``erster`` steckt nachweislich schon im Provider-Abruf, bevor ``zweiter``
    startet -- also ist er der Leader und der andere der Wartende."""
    from services import segment_weather as sw

    prov.weiter.clear()
    ergebnisse: list = []
    echt = sw._FLIGHTS.run

    def mitlesen(*args, **kw):
        res = echt(*args, **kw)
        ergebnisse.append(res.is_leader)
        return res

    monkeypatch.setattr(sw._FLIGHTS, "run", mitlesen)

    def lauf(uid):
        return sw.SegmentWeatherService(prov).fetch_segment_weather(
            _segment(lat), enrich_ensemble=False, user_id=uid)

    with ThreadPoolExecutor(2) as pool:
        erster = pool.submit(lauf, a)
        assert prov.im_abruf.wait(20)
        zweiter = pool.submit(lauf, b)
        # Der Zweite braucht nur den Weg bis zum Single-Flight; ob er wirklich
        # mitgewartet hat, prueft die Leader-Zaehlung unten.
        with pytest.raises(TimeoutError):
            zweiter.result(1.0)
        prov.weiter.set()
        eins, zwei = erster.result(20), zweiter.result(20)

    assert len(prov.abrufe) == 1
    assert sorted(ergebnisse) == [False, True], "Setup: der Zweite hat nicht mitgewartet"
    return eins, zwei


def test_ac4_mitwartender_abruf_bleibt_von_der_anpassung_unberuehrt(rand, monkeypatch):
    """GIVEN zwei gleichzeitige Abrufe, einer wartet im Single-Flight mit
    WHEN der eine seine Punkte anpasst THEN behaelt der andere die Rohwerte."""
    prov = rand(DAEMPFUNG_PCT)
    a, b = neue_kennung("3891a"), neue_kennung("3891b")
    eins, zwei = _leader_und_wartender(prov, monkeypatch, neue_breite(), a, b)

    _dienst(a)._enrich_ensemble_for_trip(None, [eins])
    assert {dp.thunder_level for dp in eins.timeseries.data} == {ThunderLevel.LOW}
    assert {_werte(dp) for dp in zwei.timeseries.data} == {ROHWERTE}


def test_ac4_anpassung_des_mitwartenden_erreicht_weder_leader_noch_cache(rand, monkeypatch):
    """GIVEN zwei gleichzeitige Abrufe WHEN der MITWARTENDE seine Punkte anpasst
    THEN behalten der Leader und ein spaeterer Cache-Treffer die Rohwerte."""
    from services.segment_weather import SegmentWeatherService

    prov = rand(DAEMPFUNG_PCT)
    lat = neue_breite()
    a, b = neue_kennung("3891a"), neue_kennung("3891b")
    eins, zwei = _leader_und_wartender(prov, monkeypatch, lat, a, b)

    _dienst(b)._enrich_ensemble_for_trip(None, [zwei])
    assert {dp.thunder_level for dp in zwei.timeseries.data} == {ThunderLevel.LOW}
    assert {_werte(dp) for dp in eins.timeseries.data} == {ROHWERTE}

    drei = SegmentWeatherService(prov).fetch_segment_weather(
        _segment(lat), enrich_ensemble=False, user_id=a)
    assert len(prov.abrufe) == 1, "Setup: der dritte Abruf muss ein Cache-Treffer sein"
    assert {_werte(dp) for dp in drei.timeseries.data} == {ROHWERTE}


def test_treffer_aus_vorgaenger_flug_gehoert_nicht_dem_cache(rand, monkeypatch):
    """GIVEN zwischen Cache-Miss und eigenem Flug hat ein fremder Abruf den Punkt
    in den Cache geschrieben WHEN der Aufrufer diesen Treffer anpasst THEN sieht
    ein weiterer Abruf die Rohwerte."""
    from services import segment_weather as sw

    prov = rand(DAEMPFUNG_PCT)
    lat = neue_breite()
    a, b = neue_kennung("3891a"), neue_kennung("3891b")
    echt = sw._FLIGHTS.run
    fremder_lief = False
    aeussere: list = []

    def abruf(uid):
        return sw.SegmentWeatherService(prov).fetch_segment_weather(
            _segment(lat), enrich_ensemble=False, user_id=uid)

    def fremder_zuerst(*args, **kw):
        nonlocal fremder_lief
        if fremder_lief:  # der fremde Abruf selbst: direkt an das echte run
            return echt(*args, **kw)
        fremder_lief = True
        abruf(b)
        aeussere.append(echt(*args, **kw))
        return aeussere[-1]

    monkeypatch.setattr(sw._FLIGHTS, "run", fremder_zuerst)
    eigener = abruf(a)
    assert len(prov.abrufe) == 1
    assert [(r.is_leader, r.value.kind) for r in aeussere] == [(True, "hit")], (
        "Setup: der eigene Flug muss den Treffer des Vorgaengers finden")

    _dienst(a)._enrich_ensemble_for_trip(None, [eigener])
    assert {dp.thunder_level for dp in eigener.timeseries.data} == {ThunderLevel.LOW}
    spaeter = abruf(b)
    assert len(prov.abrufe) == 1, "Setup: der spaetere Abruf muss ein Cache-Treffer sein"
    assert {_werte(dp) for dp in spaeter.timeseries.data} == {ROHWERTE}


def test_ac5_anderer_nutzer_liest_nach_trip_versand_die_rohwerte(rand, post):
    """GIVEN Trip-Versand von Nutzer A hat den Punkt geladen WHEN Nutzer B
    denselben Punkt aus dem Cache liest THEN sieht B die Rohwerte."""
    from services.segment_weather import SegmentWeatherService
    from services.trip_segments import convert_trip_to_segments

    prov = rand(DAEMPFUNG_PCT)
    a, b = neue_kennung("3891a"), neue_kennung("3891b")
    trip = _trip()
    _versand(trip, a)
    vorher = len(prov.abrufe)
    segment = convert_trip_to_segments(trip, trip.stages[0].date)[0]
    gelesen = SegmentWeatherService(prov).fetch_segment_weather(
        segment, enrich_ensemble=False, user_id=b)

    assert len(prov.abrufe) == vorher, "Setup: B muss aus dem Cache bedient werden"
    assert {_werte(dp) for dp in gelesen.timeseries.data} == {ROHWERTE}
    assert gelesen.aggregated.thunder_level_max == ThunderLevel.MED


def test_ac6_kennzeichnung_fehlender_gewittersignale_ueberlebt_den_cache(rand):
    """GIVEN Gewittersignale fehlen WHEN aus dem Cache bedient THEN bleibt
    ``meta.thunder_unavailable`` gesetzt."""
    from services.segment_weather import SegmentWeatherService

    prov = rand(DAEMPFUNG_PCT, ausfall=True)
    dienst, seg = SegmentWeatherService(prov), _segment(neue_breite())
    erster = dienst.fetch_segment_weather(seg, enrich_ensemble=False)
    zweiter = dienst.fetch_segment_weather(seg, enrich_ensemble=False)

    assert len(prov.abrufe) == 1
    assert erster.timeseries.meta.thunder_unavailable is True
    assert zweiter.timeseries.meta.thunder_unavailable is True


def test_meta_und_signallisten_eines_abrufers_gehoeren_nicht_dem_cache(rand):
    """Spec "Implementation Details": auch ``meta`` und die Signallisten sind je
    Abruf eine Kopie -- beim frischen Abruf UND beim Cache-Treffer."""
    from services.segment_weather import SegmentWeatherService

    prov = rand(DAEMPFUNG_PCT, ausfall=True)
    dienst, seg = SegmentWeatherService(prov), _segment(neue_breite())

    def abruf():
        reihe = dienst.fetch_segment_weather(seg, enrich_ensemble=False).timeseries
        assert len(prov.abrufe) == 1, "Setup: nur der erste Abruf darf frisch sein"
        return reihe

    reihe = abruf()
    for veraendert in ("frischer Abruf", "Cache-Treffer"):
        reihe.meta.thunder_unavailable = False
        reihe.data[0].thunder_level_signals.append("fremd")
        reihe = abruf()
        gesehen = (reihe.meta.thunder_unavailable, reihe.data[0].thunder_level_signals)
        assert gesehen == (True, ["cape"]), f"{veraendert} teilt sich Daten mit dem Cache"


def test_ac7_nur_der_erste_versand_ruft_wetter_ab(rand, post):
    """GIVEN drei Versaende in der Cache-Frist THEN ruft nur der erste ab, und
    ein Cache-Treffer traegt den Zeitstempel des ersten Abrufs."""
    from services.segment_weather import SegmentWeatherService

    prov = rand(DAEMPFUNG_PCT)
    trip, nutzer = _trip(), neue_kennung("3891")
    _versand(trip, nutzer)
    nach_erstem = len(prov.abrufe)
    assert nach_erstem == len(set(prov.abrufe)), "derselbe Punkt wurde doppelt abgerufen"
    _versand(trip, nutzer)
    _versand(trip, nutzer)
    assert len(prov.abrufe) == nach_erstem

    dienst, seg = SegmentWeatherService(prov), _segment(neue_breite())
    dienst.fetch_segment_weather(seg, enrich_ensemble=False)
    treffer = [dienst.fetch_segment_weather(seg, enrich_ensemble=False) for _ in range(2)]
    eintrag = _cache_eintraege()[-1]
    assert [t.fetched_at for t in treffer] == [eintrag.cached_at] * 2
