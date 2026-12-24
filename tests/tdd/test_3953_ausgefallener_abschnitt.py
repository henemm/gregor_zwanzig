"""TDD RED -- ein Abruffehler macht einen Abschnitt nicht mehr stumm (#3953).

SPEC: docs/specs/fast/fix-3953-ausgefallener-abschnitt.md (AC-1 bis AC-9)

Gemessen an der Wirkstelle: Briefing und Alarm laufen durch die echten Dienste
(Abruf, Versand, Vergleichsstand auf Platte). Gestellt sind nur Uhr, Wetteranbieter
am Netzrand und die lokalen Kanal-Gegenstellen. Etappe 08:00 -> 11:00 -> 15:00 Uhr,
Ziel-Abschnitt bis 20:00 Uhr; Briefing 12:00 Uhr (Abschnitt 1 ist dann vorbei).

Zwei Ausfallwege: eine sonstige Ausnahme laesst den Abschnitt im Abruf-Ergebnis
fehlen; der echte Anbieterfehler (``ProviderRequestError``) und die Budget-Drossel
liefern dagegen einen LEEREN Eintrag mit ``has_error``.
"""
from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest
from freezegun import freeze_time

from app.loader import get_data_root, get_snapshots_dir
from providers.base import ProviderRequestError
from services.weather_cache import reset_shared_weather_cache_for_tests

from tests.helpers.alert_log_fixtures import clean_compare_user, weather
from tests.helpers.kanal_fake_transporte import KANAELE
from tests.tdd import test_3945_alarm_schneehoehe as schnee
from tests.tdd.test_3944_alarm_hoehengrenzen import (
    _eintraege, _texte, _uid, rig,  # noqa: F401 -- Fixture
)
from tests.tdd.test_3945_alarm_nacht import (
    MITTAG, STUMM, NachtOpenMeteo, _alarm, _aufbau, _briefing, _einstellungen, _nacht_trip,
    _neu,
)


class ZielOpenMeteo(NachtOpenMeteo):
    """Wie ``NachtOpenMeteo``, aber mit eigenen Boeen am Ziel (``boe_ziel``)."""

    boe_ziel = 20.0

    def fetch_forecast(self, location, start=None, end=None, **kw):
        reihe = super().fetch_forecast(location, start=start, end=end, **kw)
        if start.astimezone(self.zone).hour == 15:
            for punkt in reihe.data:
                punkt.gust_kmh = self.boe_ziel
        return reihe


def _anbieterfehler(art) -> ProviderRequestError:
    """Wie ``providers/openmeteo.py`` bei einer 503-Antwort."""
    return ProviderRequestError(
        "openmeteo", f"API error: 503 - gestoert: {art}", status_code=503)


#: Fuer Tests, die beide Ausfallwege durchlaufen (Parameter der Fixture ``netz``).
beide_ausfallwege = pytest.mark.parametrize(
    "netz", ["ausnahme", "anbieterfehler"], indirect=True)


def _registrieren(monkeypatch, anbieter):
    import providers.base as register

    monkeypatch.delenv("GZ_TEST_FIXTURE_DIR", raising=False)
    if not register._PROVIDER_FACTORIES:
        register._load_providers()
    monkeypatch.setitem(register._PROVIDER_FACTORIES, "openmeteo", lambda: anbieter)
    reset_shared_weather_cache_for_tests()


@pytest.fixture
def netz(monkeypatch, request):
    anbieter = ZielOpenMeteo()
    if getattr(request, "param", "ausnahme") == "anbieterfehler":
        anbieter.fehler = _anbieterfehler
    _registrieren(monkeypatch, anbieter)
    yield anbieter
    reset_shared_weather_cache_for_tests()


def _uhr(minuten: int) -> str:
    return (datetime.fromisoformat(MITTAG) + timedelta(minutes=minuten)).isoformat()


def _anker(uid: str, trip, kanal: str = "email") -> dict:
    from services.weather_snapshot import WeatherSnapshotService

    geladen = WeatherSnapshotService(user_id=uid).load_alarm_anchor(trip.id, kanal)
    return {str(w.segment.segment_id): w for w in geladen}


def _datei(uid: str, trip, kanal: str = "email"):
    return get_snapshots_dir(uid) / f"{trip.id}_alarm_anchor_{kanal}.json"


def _ausfall(rig, uid: str, netz, *, uhr=None, **wetter) -> dict:  # noqa: F811
    """Ein Lauf, in dem das Ziel ausfaellt und Abschnitt 2 wegen Boeen alarmiert."""
    netz.kaputt = {"ziel"}
    neu = _alarm(rig, uid, netz, uhr=uhr, **{"boe": 70.0, **wetter})
    netz.kaputt = set()
    assert {k: len(v) for k, v in neu.items()} == {k: 1 for k in KANAELE}, neu
    assert "Böen" in neu["email"][0] and "Nacht" not in neu["email"][0], neu["email"]
    return neu


def _vergleichszeit(uid: str) -> str:
    """HH:MM (UTC) der Vergleichsbasis aus dem juengsten Protokolleintrag."""
    return datetime.fromisoformat(_eintraege(uid)[-1]["reference_at"]).strftime("%H:%M")


# ═══════════ AC-1 / AC-2 / AC-3 — das Ziel wird weiter geprueft ══════════════

@beide_ausfallwege
def test_ac1_nacht_am_ziel_alarmiert_nach_dem_ausfall_auf_allen_kanaelen(rig, netz):  # noqa: F811
    uid, _ = _aufbau(rig, "a1", netz, -1.0)
    _ausfall(rig, uid, netz)
    neu = _alarm(rig, uid, netz, nacht=-9.0)
    assert {k: len(v) for k, v in neu.items()} == {k: 1 for k in KANAELE}, neu
    for kanal in ("email", "telegram"):
        text = neu[kanal][0].replace("−", "-")
        assert "Nacht von gelb auf rot verschärft: -1,0 °C → -9,0 °C" in text, text
    for kanal in ("sms", "premium_sms"):
        assert "N-1->-9:Y>R" in neu[kanal][0], neu[kanal]


@beide_ausfallwege
def test_ac2_boeen_am_ziel_melden_nach_dem_ausfall_auch_das_ziel(rig, netz):  # noqa: F811
    uid, trip = _aufbau(rig, "a2", netz, -1.0)
    _ausfall(rig, uid, netz)
    neu = _alarm(rig, uid, netz, boe_ziel=75.0)
    assert len(neu["email"]) == 1 and "Ziel" in neu["email"][0], neu
    assert "75" in neu["email"][0], neu["email"]
    assert _anker(uid, trip)["Ziel"].aggregated.gust_max_kmh == 75.0


@beide_ausfallwege
def test_ac3_vergleichsstand_mischt_frisch_und_mitgefuehrt_in_zeitfolge(rig, netz):  # noqa: F811
    uid, trip = _aufbau(rig, "a3", netz, -1.0)
    _ausfall(rig, uid, netz)
    for kanal in KANAELE:
        anker = _anker(uid, trip, kanal)
        assert list(anker) == ["1", "2", "Ziel"], (kanal, list(anker))
        assert [w.aggregated.gust_max_kmh for w in anker.values()] == [20.0, 70.0, 20.0]
        assert anker["Ziel"].aggregated.temp_night_min_c == -1.0


@beide_ausfallwege
def test_ac3_ausgefallener_mittlerer_abschnitt_steht_vor_dem_ziel(rig, netz):  # noqa: F811
    """Faellt Abschnitt 2 aus und das Ziel alarmiert, bleibt die Zeitfolge."""
    uid, trip = _aufbau(rig, "a3m", netz, -1.0)
    netz.kaputt = {"tag"}
    assert len(_alarm(rig, uid, netz, boe_ziel=70.0)["email"]) == 1
    anker = _anker(uid, trip)
    assert [(k, w.aggregated.gust_max_kmh) for k, w in anker.items()] == [
        ("1", 20.0), ("2", 20.0), ("Ziel", 70.0)]


# ═══════════ AC-4 / AC-5 — Vergleichszeit ════════════════════════════════════

@beide_ausfallwege
def test_ac4_vergleichszeit_ist_der_stand_des_gemeldeten_ziels(rig, netz):  # noqa: F811
    uid, _ = _aufbau(rig, "a4", netz, -1.0)
    _ausfall(rig, uid, netz)
    assert _vergleichszeit(uid) == "10:00"
    text = _alarm(rig, uid, netz, nacht=-9.0)["email"]
    assert len(text) == 1 and "Nacht" in text[0] and "12:00" in text[0], text
    assert "12:15" not in text[0], text
    assert _vergleichszeit(uid) == "10:00"


@beide_ausfallwege
def test_ac4_vergleichszeit_ist_der_stand_von_abschnitt_2(rig, netz):  # noqa: F811
    """Das Ziel traegt weiter 12:00 Uhr; gemeldet wird nur Abschnitt 2 (12:15 Uhr)."""
    uid, trip = _aufbau(rig, "a4b", netz, -1.0)
    _ausfall(rig, uid, netz)
    # Beide Staende liegen nebeneinander im Vergleichsstand.
    assert _anker(uid, trip)["Ziel"].fetched_at.strftime("%H:%M") == "10:00"
    text = _alarm(rig, uid, netz, boe=20.0)["email"]
    assert len(text) == 1 and "Böen" in text[0] and "12:15" in text[0], text
    assert _vergleichszeit(uid) == "10:15"


@beide_ausfallwege
def test_ac4_mehrere_gemeldete_abschnitte_nennen_den_aeltesten_stand(rig, netz):  # noqa: F811
    uid, _ = _aufbau(rig, "a4m", netz, -1.0)
    _ausfall(rig, uid, netz)
    text = _alarm(rig, uid, netz, boe=20.0, nacht=-9.0)["email"]
    assert len(text) == 1 and "Nacht" in text[0] and "Böen" in text[0], text
    assert "12:15" not in text[0], text
    assert _vergleichszeit(uid) == "10:00"


@beide_ausfallwege
def test_ac5_zwei_ausfaelle_nacheinander_behalten_den_urspruenglichen_stand(rig, netz):  # noqa: F811
    uid, trip = _aufbau(rig, "a5", netz, -1.0)
    _ausfall(rig, uid, netz)
    _ausfall(rig, uid, netz, boe=20.0)
    staende = {k: w.fetched_at.strftime("%H:%M") for k, w in _anker(uid, trip).items()}
    assert staende == {"1": "10:00", "2": "10:30", "Ziel": "10:00"}
    text = _alarm(rig, uid, netz, nacht=-9.0)["email"]
    assert len(text) == 1 and "-1,0 °C → -9,0 °C" in text[0].replace("−", "-"), text
    assert "12:00" in text[0] and "12:30" not in text[0], text
    assert _vergleichszeit(uid) == "10:00"


# ═══════════ Anbieterfehler und Budget-Drossel — leerer Eintrag ══════════════

def _drossel_lauf(rig, uid: str, trip, netz, *, uhr: str) -> dict:  # noqa: F811
    """Ein Alarm-Lauf bei aufgebrauchtem Tageskontingent: Abschnitt 2 kommt aus dem
    geteilten Cache (vorher von einem ungedrosselten Briefing-Abruf gefuellt), das
    Ziel weist die echte Budget-Pruefung ab."""
    from services.forecast_budget import ForecastBudgetGate
    from services.segment_weather import SegmentWeatherService
    from services.trip_alert import TripAlertService

    vorher = {k: len(rig.angenommen[k]) for k in KANAELE}
    with freeze_time(uhr, tick=True):
        dienst = TripAlertService(settings=_einstellungen(rig, uid, "de"), user_id=uid,
                                  throttle_hours=0)
        basis = {str(w.segment.segment_id): w.segment for w in
                 dienst._get_cached_weather(trip, tagesgleicher_anker_noetig=True)}
        SegmentWeatherService(netz).fetch_segment_weather(
            basis["2"], enrich_ensemble=False, enrich_snow=False, user_id=None)
        assert ForecastBudgetGate(None).reserve(
            "user_briefing", units=ForecastBudgetGate.DAILY_BUDGET)
        netz.abrufe.clear()
        dienst.check_all_trips()
    assert netz.abrufe == [], "gedrosselter Lauf darf den Anbieter nicht erreichen"
    (get_data_root() / "diagnostics" / "forecast_budget.json").unlink()
    return _neu(rig, vorher)


def test_budget_drossel_laesst_das_ziel_im_vergleichsstand(rig, netz):  # noqa: F811
    uid, trip = _aufbau(rig, "bd", netz, -1.0)
    netz.boe = 70.0
    neu = _drossel_lauf(rig, uid, trip, netz, uhr=_uhr(15))
    assert len(neu["email"]) == 1 and "Böen" in neu["email"][0], neu
    ziel = _anker(uid, trip)["Ziel"]
    assert (ziel.aggregated.temp_night_min_c, ziel.aggregated.gust_max_kmh) == (-1.0, 20.0)
    assert ziel.fetched_at.strftime("%H:%M") == "10:00"
    neu = _alarm(rig, uid, netz, uhr=_uhr(30), nacht=-9.0)
    assert {k: len(v) for k, v in neu.items()} == {k: 1 for k in KANAELE}, neu
    assert "-1,0 °C → -9,0 °C" in neu["email"][0].replace("−", "-"), neu["email"]


def test_gemeldete_nacht_am_gestoerten_ziel_kommt_nicht_doppelt(rig, netz):  # noqa: F811
    """Der Zielabruf scheitert beim Anbieter, der Nachtabruf danach klappt und
    alarmiert. Der Folgelauf mit gleicher Nacht bleibt still, spaeter Entwarnung."""
    uid, trip = _aufbau(rig, "nd", netz, -1.0)
    netz.fehler, netz.kaputt = _anbieterfehler, {"ziel"}
    neu = _alarm(rig, uid, netz, nacht=-9.0)
    assert len(neu["email"]) == 1 and "Nacht von gelb auf rot" in neu["email"][0], neu
    assert _anker(uid, trip)["Ziel"].aggregated.gust_max_kmh == 20.0
    netz.kaputt = set()
    assert _alarm(rig, uid, netz, nacht=-9.0) == STUMM
    assert "Entwarnung Nacht" in _alarm(rig, uid, netz, nacht=1.0)["email"][0]


# ═══════════ Hilfsfunktionen: Rueckfall und Reihenfolge ══════════════════════

def _abschnitt(kennung, stunde: int, **werte):
    """Abschnitt mit Beginn ``stunde`` Uhr UTC; der Stand traegt dieselbe Stunde."""
    w = weather(kennung, **werte)
    w.segment.start_time = datetime(2026, 7, 20, stunde, tzinfo=timezone.utc)
    w.segment.end_time = w.segment.start_time + timedelta(hours=1)
    w.fetched_at = w.segment.start_time
    return w


@pytest.mark.parametrize("gemeldet,stunde", [
    (["7"], 9), ([""], 9), ([], 9), (["2"], 8), (["7", "2"], 8), (["1", "2"], 8),
], ids=["unbekannt", "ohne_kennung", "nichts", "bekannt", "gemischt", "aeltester"])
def test_vergleichszeit_faellt_auf_den_ersten_abschnitt_zurueck(gemeldet, stunde):
    from services.trip_alert import _vergleichszeit

    basis = [_abschnitt(1, 9), _abschnitt(2, 8), _abschnitt("Ziel", 7)]
    zeit = _vergleichszeit([SimpleNamespace(segment_id=k) for k in gemeldet], basis)
    assert zeit == datetime(2026, 7, 20, stunde, tzinfo=timezone.utc)
    assert _vergleichszeit([], []) is None


def test_reihenfolge_folgt_der_startzeit_nicht_der_kennung():
    """Als Text stuende „10" vor „2"; mitgefuehrt sind 2 (gestoert) und Ziel (fehlt)."""
    from services.trip_alert import _anker_mit_mitgefuehrten

    basis = [_abschnitt(k, h, gust_max_kmh=20.0)
             for k, h in ((1, 6), (2, 7), (10, 15), ("Ziel", 16))]
    gestoert = _abschnitt(2, 7)
    gestoert.has_error = True
    frisch = [_abschnitt(1, 6, gust_max_kmh=30.0), gestoert,
              _abschnitt(10, 15, gust_max_kmh=30.0)]
    anker, mitgefuehrt = _anker_mit_mitgefuehrten(frisch, basis)
    assert [(str(w.segment.segment_id), w.aggregated.gust_max_kmh) for w in anker] == [
        ("1", 30.0), ("2", 20.0), ("10", 30.0), ("Ziel", 20.0)]
    assert mitgefuehrt == {"2", "Ziel"}


# ═══════════ AC-6 — Alter des Vergleichsstands ═══════════════════════════════

@pytest.mark.parametrize("minuten,boe_2", [(120 + 238, 70.0), (120 + 242, 20.0)],
                         ids=["juengster_unter_4h", "juengster_ueber_4h"])
def test_ac6_das_alter_misst_sich_am_juengsten_abschnitt(rig, netz, minuten, boe_2):  # noqa: F811
    """Briefing 12:00, Alarm mit ausgefallenem Ziel 14:00: das Ziel ist an beiden
    Pruefzeiten aelter als vier Stunden, entscheidend ist Abschnitt 2."""
    from services.trip_alert import TripAlertService

    uid, trip = _aufbau(rig, "a6", netz, -1.0)
    _ausfall(rig, uid, netz, uhr=_uhr(120))
    with freeze_time(_uhr(minuten)):
        dienst = TripAlertService(settings=_einstellungen(rig, uid, "de"), user_id=uid)
        basis = dienst._get_cached_weather(trip, tagesgleicher_anker_noetig=True)
    werte = {str(w.segment.segment_id): w.aggregated.gust_max_kmh for w in basis}
    assert werte == {"1": 20.0, "2": boe_2, "Ziel": 20.0}


# ═══════════ AC-7 — Orts-Vergleich ═══════════════════════════════════════════

@pytest.mark.parametrize("fehler", [RuntimeError, _anbieterfehler],
                         ids=["ausnahme", "anbieterfehler"])
def test_ac7_ausgefallener_ort_wird_im_naechsten_lauf_wieder_geprueft(
        rig, monkeypatch, fehler):  # noqa: F811
    """Bestandsverhalten: je Ort eine eigene Datei, nur ausgeloeste Orte schreiben."""
    class OrtOpenMeteo(schnee.SchneeOpenMeteo):
        kaputt: set = set()

        def fetch_forecast(self, location, **kw):
            if round(location.latitude, 1) in self.kaputt:
                raise fehler("Anbieter gestoert")
            return super().fetch_forecast(location, **kw)

    anbieter, uid = OrtOpenMeteo({}), _uid("a7")
    _registrieren(monkeypatch, anbieter)
    try:
        schnee._vergleich_briefing(uid, anbieter, [schnee.SD, schnee.BOE])
        anbieter.kaputt = {schnee.ORT_LAT["a"]}
        schnee._vergleich_lauf(rig, uid, anbieter, a=(25.0, 20.0), b=(25.0, 20.0))
        text = _texte(rig)["email"]
        assert "35 cm → 25 cm" in text and "Wo & wann: Ort b\n" in text, text
        rig.zaehler_leeren()
        anbieter.kaputt = set()
        schnee._vergleich_lauf(rig, uid, anbieter)
        text = _texte(rig)["email"]
        assert "Ort a" in text and "35 cm → 25 cm" in text and "Ort b" not in text, text
    finally:
        clean_compare_user(uid)
        reset_shared_weather_cache_for_tests()


# ═══════════ AC-8 — Bestand und Lauf ohne Ausfall ════════════════════════════

def test_ac8_lauf_ohne_ausfall_schreibt_kein_zusaetzliches_feld(rig, netz):  # noqa: F811
    """Briefing 08:00, Lauf 09:00 Uhr: kein Abschnitt ist beendet oder ausgefallen."""
    uid, trip = _uid("a8"), _nacht_trip("t-a8")
    _briefing(rig, uid, trip, uhr=_uhr(-240))
    assert len(_alarm(rig, uid, netz, uhr=_uhr(-180), boe=70.0)["email"]) == 1
    daten = json.loads(_datei(uid, trip).read_text())
    assert set(daten) == {"trip_id", "target_date", "snapshot_at", "provider", "segments"}
    assert [str(s["segment_id"]) for s in daten["segments"]] == ["1", "2", "Ziel"]
    assert not any("stand_at" in s for s in daten["segments"])
    zeiten = {w.fetched_at for w in _anker(uid, trip).values()}
    assert zeiten == {datetime.fromisoformat(daten["snapshot_at"])}


@pytest.mark.parametrize("stand_at", [None, "kaputt", 17, ""],
                         ids=["fehlt", "unlesbar", "zahl", "leer"])
def test_ac8_bestandsdatei_und_unlesbarer_stand_gelten_ab_schreibzeit(
        rig, netz, stand_at):  # noqa: F811
    uid, trip = _aufbau(rig, "a8b", netz, -1.0)
    _ausfall(rig, uid, netz)
    pfad = _datei(uid, trip)
    daten = json.loads(pfad.read_text())
    for abschnitt in daten["segments"]:
        abschnitt.pop("stand_at", None)
        if stand_at is not None:
            abschnitt["stand_at"] = stand_at
    pfad.write_text(json.dumps(daten))
    anker = _anker(uid, trip)
    assert {w.fetched_at for w in anker.values()} == {
        datetime.fromisoformat(daten["snapshot_at"])}
    assert anker["2"].aggregated.gust_max_kmh == 70.0


def test_ac8_stand_ohne_zeitzone_gilt_als_utc(rig, netz):  # noqa: F811
    """Eine Zeit ohne Zone darf den Altersvergleich nicht zum Absturz bringen."""
    uid, trip = _aufbau(rig, "a8z", netz, -1.0)
    _ausfall(rig, uid, netz)
    pfad = _datei(uid, trip)
    daten = json.loads(pfad.read_text())
    daten["segments"][-1]["stand_at"] = "2026-07-20T10:00:00"
    pfad.write_text(json.dumps(daten))
    letzter = list(_anker(uid, trip).values())[-1]
    assert letzter.fetched_at == datetime(2026, 7, 20, 10, tzinfo=timezone.utc)


# ═══════════ AC-9 — zwei Nutzer ══════════════════════════════════════════════

@beide_ausfallwege
@pytest.mark.parametrize("reihenfolge", [("a", "b"), ("b", "a")])
def test_ac9_jeder_nutzer_behaelt_nur_seinen_vergleichsstand(
        rig, netz, reihenfolge):  # noqa: F811
    """Gleicher Trip; nur bei „a" faellt das Ziel aus. „b" hatte im Briefing -2 °C."""
    nacht, konten, trip = {"a": -1.0, "b": -2.0}, {}, _nacht_trip("t-a9")
    for wer in reihenfolge:
        konten[wer] = _uid(f"a9{wer}")
        netz.nacht = nacht[wer]
        _briefing(rig, konten[wer], trip)
    for wer in reihenfolge:
        netz.kaputt = {"ziel"} if wer == "a" else set()
        # Am Ziel 30 statt 20 km/h: nur „b" darf das uebernehmen.
        assert len(_alarm(rig, konten[wer], netz, uhr=_uhr(15), nacht=nacht[wer], boe=70.0,
                          boe_ziel=30.0)["email"]) == 1
    netz.kaputt = set()
    ziele = {w: _anker(konten[w], trip)["Ziel"].aggregated for w in "ab"}
    assert {w: (z.temp_night_min_c, z.gust_max_kmh) for w, z in ziele.items()} == {
        "a": (-1.0, 20.0), "b": (-2.0, 30.0)}
    texte = {w: _alarm(rig, konten[w], netz, uhr=_uhr(30), nacht=-9.0) for w in reihenfolge}
    for wer, alt in (("a", "-1,0"), ("b", "-2,0")):
        assert texte[wer] != STUMM
        assert f"{alt} °C → -9,0 °C" in texte[wer]["email"][0].replace("−", "-"), texte[wer]
