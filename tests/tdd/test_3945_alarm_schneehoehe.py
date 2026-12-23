"""TDD RED -- Alarm bei Schneehoehe nach Farbwechsel (#3945, Teil 1).

SPEC: docs/specs/fast/feat-3945-alarm-schnee-nacht.md (AC-1 bis AC-4, AC-13 und
die Schnee-Anteile von AC-9 bis AC-12).

Gemessen an der Wirkstelle: echte Einstiege ``TripAlertService`` und
``CompareAlertService.check_all_compare_presets``, echter Schnappschuss
(Speichern und Laden), echter Abruf- und Zwischenspeicherweg. Gestellt ist nur
der Netzrand: ein Wetteranbieter, der die Schneehoehe wie SNOWGRID ausschliesslich
auf Anfrage liefert, und die lokalen Kanal-Gegenstellen (``KanalRig``). Kein
``Mock()``/``patch()``/``MagicMock``, kein Netz; jede Kennung ist ein frischer Nutzer.

Skitouren: Schneehoehe unten rot < 15, orange < 30, gelb < 50 cm, Alarm ab Orange.
Allgemein: keine Grenze, Alarm nie.
"""
from __future__ import annotations

import json
import os
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
from freezegun import freeze_time

from app.loader import save_location, save_trip
from app.models import (
    ForecastDataPoint, ForecastMeta, MetricConfig, NormalizedTimeseries, Provider,
)
from app.user import SavedLocation
from services.weather_cache import reset_shared_weather_cache_for_tests

from tests.helpers.alert_log_fixtures import (
    LAT, LON, clean_compare_user, compare_data_root, weather,
)
from tests.helpers.compare_briefings import write_compare_briefings
from tests.helpers.kanal_fake_transporte import (
    KANAELE, premium_profil_schreiben, premium_rueckadresse,
)
from tests.helpers.ortstag import ortstag
from tests.tdd._gsm7_charset import assert_gsm7_clean
from tests.tdd.test_3944_alarm_hoehengrenzen import (
    PRESET, _eintraege, _mail, _preset, _pruefer, _sprache, _texte, _trip, _trip_konfig, _uid,
    rig,  # noqa: F401 -- Fixture
)

SD, BOE = "snow_depth_cm", "gust_max_kmh"
SCHNEE = ("snow_depth", "gust")
#: Orte des Vergleichs: verschiedene Koordinaten, damit jeder eigene Werte hat.
ORT_LAT = {"a": 47.0, "b": 47.3}
#: AC-14: Briefing-Ausgaben, aufgenommen mit dem App-Code VOR #3945.
GOLDEN = Path(__file__).parents[1] / "fixtures" / "golden_3945"


# ───────────────────────────── Wetter und Laeufe ─────────────────────────────

def _reihe(start: datetime, stunden: int, schnee, boe) -> NormalizedTimeseries:
    """Stundenreihe; die Schneehoehe steht wie bei SNOWGRID in jeder Stunde gleich."""
    return NormalizedTimeseries(
        meta=ForecastMeta(provider=Provider.OPENMETEO, model="test", grid_res_km=1.0),
        data=[ForecastDataPoint(ts=start + timedelta(hours=i), t2m_c=5.0, gust_kmh=boe,
                                snow_depth_cm=schnee) for i in range(stunden)])


def _wetter(schnee, boe=20.0):
    sw = weather(1, **{SD: schnee, BOE: boe})
    start = datetime.now(timezone.utc).replace(minute=0, second=0, microsecond=0)
    sw.timeseries = _reihe(start, 3, schnee, boe)
    return sw


def _dienst(rig, uid: str, lang: str = "de"):  # noqa: F811
    from services.trip_alert import TripAlertService

    seit = datetime.now(timezone.utc) - timedelta(minutes=5)
    premium_profil_schreiben(uid, reply_at=seit)
    _sprache(uid, lang)
    return TripAlertService(settings=rig.settings(premium_reply_at=seit), user_id=uid,
                            throttle_hours=0)


def _briefing(uid: str, trip, wetter) -> None:
    """Der datierte Schnappschuss, den das Briefing von heute schreibt."""
    from services.weather_snapshot import WeatherSnapshotService

    WeatherSnapshotService(user_id=uid).save_dated(trip.id, ortstag(LAT, LON), [wetter])


def _lauf(rig, uid: str, trip, neu=None, lang: str = "de") -> list[str]:  # noqa: F811
    """Ein Alarm-Lauf gegen den GELADENEN Vergleichsstand; ``neu`` None = echter
    Abruf. Rueckgabe: die Klartexte der dabei zugestellten Mails."""
    dienst = _dienst(rig, uid, lang)
    basis = dienst._get_cached_weather(trip, tagesgleicher_anker_noetig=True)
    assert basis, "kein Vergleichsstand geladen"
    vorher = rig.anzahl_angenommen("email")
    dienst.check_and_send_alerts(trip, basis, fresh_weather=None if neu is None else [neu])
    return [_klartext(rig, i) for i in range(vorher, rig.anzahl_angenommen("email"))]


def _klartext(rig, i: int) -> str:  # noqa: F811
    import email

    msg = email.message_from_string(rig.angenommen["email"][i]["roh"])
    return next(t.get_payload(decode=True).decode() for t in msg.walk()
                if t.get_content_type() == "text/plain")


def _skitour(tag: str, **extra):
    return _trip(tag, template="skitouren", **{"metrics": SCHNEE, **extra})


class SchneeOpenMeteo:
    """Echter Provider-Fake: liefert die Schneehoehe nur, wenn der Abruf sie
    verlangt (wie ``OpenMeteoProvider._enrich_snow``). ``stand`` = {Breite:
    (cm|None, Boeen)}; ``abrufe`` = (Breite, Schnee verlangt) je Netzaufruf."""

    name = "openmeteo"

    def __init__(self, stand: dict) -> None:
        self.stand, self.abrufe = stand, []

    def fetch_forecast(self, location, start=None, end=None,
                       enrich_ensemble: bool = True, enrich_snow: bool = True):
        breite = round(location.latitude, 1)
        self.abrufe.append((breite, enrich_snow))
        schnee, boe = self.stand[breite]
        beginn = start.astimezone(timezone.utc).replace(minute=0, second=0, microsecond=0)
        stunden = int((end - beginn).total_seconds() // 3600) + 1
        return _reihe(beginn, stunden, schnee if enrich_snow else None, boe)


@pytest.fixture
def netz(monkeypatch):
    """Registriert den Anbieter als „openmeteo" (dieselbe Naht wie
    ``tests/tdd/test_compare_anker_ortsmitternacht.py``)."""
    import providers.base as register

    anbieter = SchneeOpenMeteo({})
    monkeypatch.delenv("GZ_TEST_FIXTURE_DIR", raising=False)
    if not register._PROVIDER_FACTORIES:
        register._load_providers()
    monkeypatch.setitem(register._PROVIDER_FACTORIES, "openmeteo", lambda: anbieter)
    reset_shared_weather_cache_for_tests()
    yield anbieter
    reset_shared_weather_cache_for_tests()


def _netz_lauf(rig, uid: str, trip, netz, schnee, boe) -> list[str]:  # noqa: F811
    netz.stand[LAT] = (schnee, boe)
    reset_shared_weather_cache_for_tests()
    return _lauf(rig, uid, trip)


# ─────────────────────────────── Vergleich ───────────────────────────────────

def _vergleich_briefing(uid: str, netz, auswahl, template="skitouren", folge=("a", "b"),
                        stand=(35.0, 20.0), lang: str = "de") -> dict:
    """Orte und Einstellung anlegen und den Anker ueber den ECHTEN Schreibweg
    des Briefing-Versands setzen."""
    from services.scheduler_dispatch_service import _write_compare_alert_snapshots

    clean_compare_user(uid)
    orte = [SavedLocation(id=o, name=f"Ort {o}", lat=ORT_LAT[o], lon=LON, elevation_m=2000)
            for o in folge]
    for ort in orte:
        save_location(ort, user_id=uid)
    preset = _preset(uid, {o: 2000 for o in folge}, auswahl, template)
    if auswahl is None:
        del preset["display_config"]["active_metrics"]
    write_compare_briefings(compare_data_root() / uid, [preset])
    premium_profil_schreiben(uid, reply_at=datetime.now(timezone.utc) - timedelta(minutes=5))
    _sprache(uid, lang)
    netz.stand.update({ORT_LAT[o]: stand for o in folge})
    reset_shared_weather_cache_for_tests()
    _write_compare_alert_snapshots(PRESET, orte, uid, preset, 0)
    return preset


def _vergleich_lauf(rig, uid: str, netz, **stand) -> None:  # noqa: F811
    from services.compare_alert import CompareAlertService

    netz.stand.update({ORT_LAT[o]: w for o, w in stand.items()})
    reset_shared_weather_cache_for_tests()
    CompareAlertService(
        settings=rig.settings(premium_reply_at=datetime.now(timezone.utc) - timedelta(minutes=5)),
        user_id=uid,
    ).check_all_compare_presets()


# ═══════════ AC-1 / AC-12 — Farbwechsel, Name, Einheit, Kuerzel ══════════════

@pytest.mark.parametrize("lang", ["de", "en"])
def test_ac1_ac12_farbwechsel_alarmiert_einmal_in_allen_vier_kanaelen(rig, lang):  # noqa: F811
    uid, trip = _uid("sd1"), _skitour("t-sd1")
    _briefing(uid, trip, _wetter(35.0))
    _lauf(rig, uid, trip, _wetter(25.0), lang)
    texte = _texte(rig)
    for kanal in KANAELE:
        assert rig.anzahl_angenommen(kanal) == 1, rig
    eintraege = _eintraege(uid)
    assert len(eintraege) == 1 and eintraege[0]["changes_count"] == 1, eintraege
    assert eintraege[0]["severity"] == "MODERATE", eintraege
    assert eintraege[0].get("event_at") is None, eintraege  # Messwert ohne Stunde

    satz = ("Schneehöhe von gelb auf orange verschärft: 35 cm → 25 cm" if lang == "de"
            else "Snow depth worsened from yellow to orange: 35 cm → 25 cm")
    for kanal in ("html", "email", "telegram"):
        assert satz in texte[kanal], f"{kanal}/{lang}: {satz!r} fehlt in {texte[kanal]!r}"
        klar = re.sub(r"<[^>]+>", " ", texte[kanal])
        assert not re.search(r"\d\d:\d\d\W+35\W+25\b", klar), f"{kanal}: Stundenzeile {klar!r}"
        for wort in ("stärkste Stunde", "peak hour", "vorher → jetzt", "before → now"):
            assert wort not in klar, (kanal, wort)
    assert "❄️" in texte["telegram"], texte["telegram"]
    for kanal, grenze in (("sms", 140), ("premium_sms", 153)):
        assert re.search(r"\bSD35->25:Y>O(?!@)", texte[kanal]), texte[kanal]
        assert len(texte[kanal]) <= grenze, texte[kanal]
        assert_gsm7_clean(texte[kanal], f"{kanal}/{lang}")

    # Zweiter Lauf mit gleichem Wert: Ruhe.
    rig.zaehler_leeren()
    _lauf(rig, uid, trip, _wetter(25.0), lang)
    assert rig.alle_versuche() == 0, rig


def test_ac12_im_buendel_nennt_nur_die_andere_groesse_eine_stunde(rig):  # noqa: F811
    """Zusammen mit den Boeen: deren Stundenzeilen bleiben, die Schneehoehe hat keine."""
    uid, trip = _uid("sd12b"), _skitour("t-sd12b")
    _briefing(uid, trip, _wetter(35.0, 20.0))
    _lauf(rig, uid, trip, _wetter(25.0, 60.0))
    texte = _texte(rig)
    assert "Schneehöhe von gelb auf orange" in texte["email"], texte["email"]
    zeilen = re.findall(r"^\d\d:\d\d \| (.*)$", texte["email"], re.M)
    assert len(zeilen) == 3 and set(zeilen) == {"mäßig → sehr stark"}, texte["email"]
    satz = next(z for z in texte["email"].splitlines() if "Schneehöhe von" in z)
    assert not re.search(r"\d\d:\d\d", satz), satz
    assert re.search(r"\bSD35->25:Y>O(?!@)", texte["sms"]), texte["sms"]


# ═══════════ AC-2 / AC-13 — Puffer, Entwarnung, Sprung ═══════════════════════

def test_ac2_puffer_und_entwarnung(rig):  # noqa: F811
    uid, trip = _uid("sd2"), _skitour("t-sd2")
    _briefing(uid, trip, _wetter(35.0))
    assert _lauf(rig, uid, trip, _wetter(28.5)) == []  # Puffer 2 cm auch beim Alarm
    assert len(_lauf(rig, uid, trip, _wetter(25.0))) == 1
    assert _lauf(rig, uid, trip, _wetter(31.0)) == []
    assert _lauf(rig, uid, trip, _wetter(32.0)) == []
    ende = _lauf(rig, uid, trip, _wetter(35.0))
    assert len(ende) == 1, ende
    assert "Entwarnung Schneehöhe: von orange auf gelb entspannt (25 cm → 35 cm)" in ende[0], ende
    assert _lauf(rig, uid, trip, _wetter(35.0)) == []


def test_ac13_weiter_rot_erst_ab_10_cm_tiefer(rig):  # noqa: F811
    uid, trip = _uid("sd13"), _skitour("t-sd13")
    _briefing(uid, trip, _wetter(35.0))
    erst = _lauf(rig, uid, trip, _wetter(13.0))
    assert len(erst) == 1 and "von gelb auf rot" in erst[0], erst
    uid = _uid("sd13b")
    _briefing(uid, trip, _wetter(14.0))
    assert _lauf(rig, uid, trip, _wetter(8.0)) == []
    assert _lauf(rig, uid, trip, _wetter(4.1)) == []
    sprung = _lauf(rig, uid, trip, _wetter(4.0))
    assert len(sprung) == 1 and "weiter rot, großer Sprung" in sprung[0], sprung
    assert _lauf(rig, uid, trip, _wetter(0.0)) == []  # 0 cm ist ein Wert, 4 cm tiefer


def test_schneefrei_ist_ein_wert_und_mehr_schnee_alarmiert_nie(rig):  # noqa: F811
    uid, trip = _uid("sd0"), _skitour("t-sd0")
    _briefing(uid, trip, _wetter(35.0))
    mails = _lauf(rig, uid, trip, _wetter(0.0))
    assert len(mails) == 1 and "von gelb auf rot verschärft: 35 cm → 0 cm" in mails[0], mails
    uid = _uid("sd0b")
    _briefing(uid, trip, _wetter(35.0))
    assert _lauf(rig, uid, trip, _wetter(250.0)) == []


# ═══════════ AC-3 — nie bzw. abgewaehlt: kein Alarm, kein Abruf ══════════════

def _abgewaehlt():
    trip = _skitour("t-sd3", metrics=("gust",))
    trip.display_config.metrics.append(MetricConfig(metric_id="snow_depth", enabled=False))
    return trip


@pytest.mark.parametrize("bau", [
    lambda: _trip("t-sd3", template="allgemein", metrics=SCHNEE), _abgewaehlt,
    lambda: _skitour("t-sd3", metrics=("gust",))], ids=["allgemein", "abgewaehlt", "fehlt"])
def test_ac3_kein_alarm_und_kein_schneeabruf(rig, netz, bau):  # noqa: F811
    uid, trip = _uid("sd3"), bau()
    _briefing(uid, trip, _wetter(35.0))
    assert _netz_lauf(rig, uid, trip, netz, 5.0, 20.0) == []
    assert netz.abrufe and not any(schnee for _, schnee in netz.abrufe), netz.abrufe
    # Auch ein vorliegender Wert alarmiert nicht.
    assert _lauf(rig, uid, trip, _wetter(5.0)) == []


def test_ac1_ac3_gepruefte_schneehoehe_wird_abgerufen_und_alarmiert(rig, netz):  # noqa: F811
    """Gegenprobe zu AC-3 im selben Aufbau, ueber den ganzen Scheduler-Lauf."""
    uid, trip = _uid("sd3k"), _skitour("t-sd3k")
    save_trip(trip, user_id=uid)
    _briefing(uid, trip, _wetter(35.0))
    netz.stand[LAT] = (25.0, 20.0)
    assert _dienst(rig, uid).check_all_trips().alerts_sent == 1
    assert netz.abrufe == [(LAT, True)], netz.abrufe
    assert "SD35->25:Y>O" in _texte(rig)["sms"], rig


# ═══════════ AC-4 — Orts-Vergleich mit Briefing-Anker ════════════════════════

@pytest.mark.parametrize("folge", [("a", "b"), ("b", "a")])
def test_ac4_nur_der_betroffene_ort_wird_genannt(rig, netz, folge):  # noqa: F811
    from services.compare_weather_snapshot import CompareWeatherSnapshotService

    uid = _uid("sd4")
    try:
        _vergleich_briefing(uid, netz, [SD], folge=folge)
        anker = CompareWeatherSnapshotService(user_id=uid)
        assert [anker.load(PRESET, o)[0].aggregated.snow_depth_cm for o in folge] == [35.0] * 2
        _vergleich_lauf(rig, uid, netz, a=(25.0, 20.0))
        texte = _texte(rig)
        for kanal in ("html", "email", "telegram"):
            assert "Ort a" in texte[kanal] and "Ort b" not in texte[kanal], texte[kanal]
            assert "35 cm → 25 cm" in texte[kanal], texte[kanal]
        for kanal in ("sms", "premium_sms"):
            assert re.search(r"-SD25:Y>O(?!@)", texte[kanal]), texte[kanal]
        assert not re.findall(r"^\d\d:\d\d \| ", texte["email"], re.M), texte["email"]
    finally:
        clean_compare_user(uid)


@pytest.mark.parametrize("auswahl,template,verlangt", [
    ([SD], "skitouren", True), ([SD], "allgemein", False), ([BOE], "skitouren", False),
    ([], "skitouren", False), (None, "skitouren", True), (None, "allgemein", False)])
def test_ac3_ac4_anker_und_pruefung_fragen_den_schnee_gleich_ab(
        rig, netz, auswahl, template, verlangt):  # noqa: F811
    uid = _uid("sd4g")
    try:
        _vergleich_briefing(uid, netz, auswahl, template, folge=("a",))
        beim_briefing, netz.abrufe = netz.abrufe, []
        _vergleich_lauf(rig, uid, netz, a=(5.0, 20.0))
        assert beim_briefing == [(ORT_LAT["a"], verlangt)]
        assert netz.abrufe == [(ORT_LAT["a"], verlangt)]
        assert rig.anzahl_angenommen("email") == int(verlangt), rig
    finally:
        clean_compare_user(uid)


def test_wintersport_hat_eigene_grenzen(rig, netz):  # noqa: F811
    """10/20/40 cm: 25 -> 21 cm bleibt gelb, 17 cm ist orange."""
    uid = _uid("sdws")
    try:
        _vergleich_briefing(uid, netz, [SD], "wintersport", folge=("a",), stand=(25.0, 20.0))
        _vergleich_lauf(rig, uid, netz, a=(21.0, 20.0))
        assert rig.alle_versuche() == 0, rig
        _vergleich_lauf(rig, uid, netz, a=(17.0, 20.0))
        assert "von gelb auf orange verschärft: 25 cm → 17 cm" in _texte(rig)["email"]
    finally:
        clean_compare_user(uid)


# ═══════════ AC-9 — Altbestand und gescheiterter Abruf ═══════════════════════

@pytest.mark.parametrize("alt,neu", [(None, 5.0), (35.0, None)], ids=["altbestand", "ausfall"])
def test_ac9_ohne_wert_alarmieren_nur_die_boeen(rig, netz, alt, neu):  # noqa: F811
    uid, trip = _uid("sd9"), _skitour("t-sd9")
    _briefing(uid, trip, _wetter(alt, 20.0))
    mails = _netz_lauf(rig, uid, trip, netz, neu, 60.0)
    assert len(mails) == 1 and "Böen" in mails[0] and "Schneehöhe" not in mails[0], mails


# ═══════════ AC-10 — der Vergleichswert ueberlebt einen Ausfall ══════════════

def test_ac10_trip_behaelt_den_vergleichswert_nach_boeen_alarm(rig, netz):  # noqa: F811
    uid, trip = _uid("sd10"), _skitour("t-sd10")
    _briefing(uid, trip, _wetter(35.0, 20.0))
    assert len(_netz_lauf(rig, uid, trip, netz, None, 60.0)) == 1
    mails = _netz_lauf(rig, uid, trip, netz, 25.0, 60.0)
    assert len(mails) == 1 and "Böen" not in mails[0], mails
    assert "Schneehöhe von gelb auf orange verschärft: 35 cm → 25 cm" in mails[0], mails


def test_ac10_vergleich_behaelt_den_vergleichswert_je_ort(rig, netz):  # noqa: F811
    from services.compare_weather_snapshot import CompareWeatherSnapshotService

    uid = _uid("sd10o")
    try:
        _vergleich_briefing(uid, netz, [SD, BOE])
        _vergleich_lauf(rig, uid, netz, a=(None, 60.0), b=(33.0, 60.0))
        merker = CompareWeatherSnapshotService(user_id=uid)
        staende = {o: merker.load_alarm_anchor(PRESET, o, "email")[0].aggregated for o in "ab"}
        # Fehlt der frische Wert, bleibt der bisherige; sonst gilt der frische.
        assert {o: s.snow_depth_cm for o, s in staende.items()} == {"a": 35.0, "b": 33.0}
        assert {s.gust_max_kmh for s in staende.values()} == {60.0}
        rig.zaehler_leeren()
        _vergleich_lauf(rig, uid, netz, a=(25.0, 60.0))
        text = _texte(rig)["email"]
        assert "Schneehöhe von gelb auf orange verschärft: 35 cm → 25 cm" in text, text
        assert "Ort b" not in text, text
    finally:
        clean_compare_user(uid)


def test_ac10_trip_anker_uebernimmt_den_frischen_wert_des_eigenen_abschnitts(rig):  # noqa: F811
    from services.weather_snapshot import WeatherSnapshotService

    uid, trip = _uid("sd10f"), _skitour("t-sd10f")
    dienst = _dienst(rig, uid)
    zwei = [_wetter(35.0, 20.0), _wetter(44.0, 20.0)]
    frisch = [_wetter(None, 60.0), _wetter(41.0, 60.0)]
    zwei[1].segment.segment_id = frisch[1].segment.segment_id = 2
    dienst.check_and_send_alerts(trip, zwei[::-1], fresh_weather=frisch)
    anker = WeatherSnapshotService(user_id=uid).load_alarm_anchor(trip.id, "email")
    assert [(s.segment.segment_id, s.aggregated.snow_depth_cm, s.aggregated.gust_max_kmh)
            for s in anker] == [(1, 35.0, 60.0), (2, 41.0, 60.0)]
    assert frisch[0].aggregated.snow_depth_cm is None  # geteilter Cache bleibt unberuehrt


def test_ac10_schneefrei_ersetzt_den_alten_vergleichswert(rig):  # noqa: F811
    """0 cm ist ein frischer Wert, kein Ausfall: der Merker traegt danach 0, nicht 35."""
    from services.weather_snapshot import WeatherSnapshotService

    uid, trip = _uid("sd10n"), _skitour("t-sd10n")
    _briefing(uid, trip, _wetter(35.0))
    assert len(_lauf(rig, uid, trip, _wetter(0.0))) == 1
    anker = WeatherSnapshotService(user_id=uid).load_alarm_anchor(trip.id, "email")
    assert [s.aggregated.snow_depth_cm for s in anker] == [0.0]


# ═══════════ AC-11 — zwei Nutzer ═════════════════════════════════════════════

@pytest.mark.parametrize("reihenfolge", [("a", "b"), ("b", "a")])
def test_ac11_nur_der_nutzer_mit_weniger_schnee_bekommt_den_alarm(rig, reihenfolge):  # noqa: F811
    kennung = {"a": _uid("sd11-a"), "b": _uid("sd11-b")}
    neu = {"a": 25.0, "b": 35.0}
    trips = {w: _skitour(f"t-sd11-{w}") for w in "ab"}
    for wer in reihenfolge:
        _briefing(kennung[wer], trips[wer], _wetter(35.0))
    for wer in reihenfolge:
        _lauf(rig, kennung[wer], trips[wer], _wetter(neu[wer]))
    for kanal in KANAELE:
        assert rig.anzahl_versuche(kanal) == 1, rig
    assert rig.angenommen["premium_sms"][0]["to"] == premium_rueckadresse(kennung["a"])
    assert len(_eintraege(kennung["a"])) == 1
    assert _eintraege(kennung["b"]) == []


# ═══════════ AC-12 — Alarm-Mail-Pruefer und Staging-Anker ════════════════════

@pytest.mark.parametrize("lang", ["de", "en"])
def test_ac12_pruefer_besteht_gegen_die_trip_mail(rig, lang):  # noqa: F811
    uid, trip = _uid("sd12"), _skitour("t-sd12")
    _briefing(uid, trip, _wetter(35.0))
    _lauf(rig, uid, trip, _wetter(25.0), lang)
    pruefer = _pruefer()

    def pruefe(metrics, template):
        ok, fehler, _ = pruefer.validate_message(
            _mail(rig), _trip_konfig(metrics, template=template), "trip")
        return ok, " ".join(fehler)

    ok, fehler = pruefe(("snow_depth",), "skitouren")
    assert ok, fehler
    # Gegenprobe: andere Grenzen, ohne Grenze, abgewaehlt -> Befund.
    # Skitouren 15/30/50: 35 -> 25 cm = gelb -> orange; Wintersport 10/20/40: gelb -> gelb.
    soll = "Soll-Farbe gelb → gelb" if lang == "de" else "Soll-Farbe yellow → yellow"
    assert soll in pruefe(("snow_depth",), "wintersport")[1]
    assert "steht auf nie" in pruefe(("snow_depth",), "allgemein")[1]
    assert "ohne aktive Alarmquelle" in pruefe(("gust",), "skitouren")[1]


def mit_stundenzeile(msg, label: str):
    """Die Mail mit EINER stimmigen Stundenzeile „10:00 | 5" unter dem Ereignis
    ``label``, in HTML und Text: ausser der Zeile selbst ist nichts zu beanstanden."""
    for teil in msg.walk():
        if teil.is_multipart():
            continue
        text = teil.get_payload(decode=True).decode()
        if teil.get_content_type() == "text/plain":
            satz = next(z for z in text.splitlines() if z.strip().startswith(f"{label} "))
            neu = text.replace(satz, satz + "\n10:00 | 5", 1)
        else:
            ende = text.index("</table>", text.index(f">{label} ")) + len("</table>")
            neu = (text[:ende] + '<table style="margin:4px 0 8px"><tr><td>10:00</td><td>5</td></tr>'
                   "</table>" + text[ende:])
        del teil["Content-Transfer-Encoding"]
        teil.set_payload(neu, "utf-8")
    return msg


@pytest.mark.parametrize("lang,label", [("de", "Schneehöhe"), ("en", "Snow depth")])
def test_ac12_pruefer_meldet_stundenzeilen_der_schneehoehe(rig, lang, label):  # noqa: F811
    """Buendel mit Boeen (die haben Stundenzeilen); eine unter der Schneehoehe -> Befund.
    Feste Uhr: die drei Boeen-Stunden ab jetzt liefen abends sonst ueber Mitternacht."""
    with freeze_time("2026-12-23T09:00:00+00:00", tick=True):
        uid, trip = _uid("sd12s"), _skitour("t-sd12s")
        _briefing(uid, trip, _wetter(35.0, 20.0))
        _lauf(rig, uid, trip, _wetter(25.0, 60.0), lang)
    pruefer, konfig = _pruefer(), _trip_konfig(SCHNEE, template="skitouren")
    ok, fehler, _ = pruefer.validate_message(_mail(rig), konfig, "trip")
    assert ok, fehler
    ok, fehler, _ = pruefer.validate_message(mit_stundenzeile(_mail(rig), label), konfig, "trip")
    befund = f"{label}: Stundenzeile 10:00 bei einer Größe ohne Tagesverlauf"
    assert not ok and fehler == [f"HTML: {befund}", f"Text: {befund}"], fehler


@pytest.mark.parametrize("lang", ["de", "en"])
def test_ac12_pruefer_besteht_gegen_die_orte_mail(rig, netz, lang):  # noqa: F811
    uid = _uid("sd12o")
    try:
        preset = _vergleich_briefing(uid, netz, [SD], lang=lang)
        _vergleich_lauf(rig, uid, netz, a=(25.0, 20.0), b=(10.0, 20.0))
        ok, fehler, _ = _pruefer().validate_message(_mail(rig), preset, "vergleich")
        assert ok, fehler
        ohne = {**preset, "display_config": {
            **preset["display_config"], "active_metrics": [BOE]}}
        ok, fehler, _ = _pruefer().validate_message(_mail(rig), ohne, "vergleich")
        assert not ok and any("ohne aktive Alarmquelle" in f for f in fehler), fehler
        nie = {**preset, "display_config": {
            **preset["display_config"], "ampel": {"template": "allgemein"}}}
        ok, fehler, _ = _pruefer().validate_message(_mail(rig), nie, "vergleich")
        assert not ok and any("steht auf nie" in f for f in fehler), fehler
    finally:
        clean_compare_user(uid)


def test_ac12_staging_anker_loest_den_schnee_alarm_im_trip_aus(rig, netz):  # noqa: F811
    from services.staging_weather_anchor import set_weather_anchor
    from tests.tdd.test_staging_weather_anchor import _stage

    uid, trip = _uid("sd12t"), _skitour("t-sd12t")
    trip.stages = [_stage(1, ortstag(64.13, -21.90))]
    save_trip(trip, user_id=uid)
    netz.stand.update({64.1: (25.0, 20.0), 64.2: (25.0, 20.0)})
    antwort = set_weather_anchor(uid, "trip", trip.id, None, {SD: -10})
    assert (antwort["fresh"], antwort["anchor"]) == ({SD: 25.0}, {SD: 35.0})
    assert _dienst(rig, uid).check_all_trips().alerts_sent == 1
    assert "35 cm → 25 cm" in _texte(rig)["email"]


def test_ac12_staging_anker_loest_den_schnee_alarm_im_vergleich_aus(rig, netz):  # noqa: F811
    from services.staging_weather_anchor import set_weather_anchor

    uid = _uid("sd12v")
    try:
        _vergleich_briefing(uid, netz, [SD], stand=(25.0, 20.0))
        antwort = set_weather_anchor(uid, "compare", PRESET, "a", {SD: -10})
        assert (antwort["fresh"], antwort["anchor"]) == ({SD: 25.0}, {SD: 35.0})
        _vergleich_lauf(rig, uid, netz)
        text = _texte(rig)["email"]
        assert "35 cm → 25 cm" in text and "Ort b" not in text, text
    finally:
        clean_compare_user(uid)


# ═══════════ AC-14 — das Briefing bleibt unveraendert ════════════════════════

@pytest.mark.parametrize("lang", ["de", "en"])
@pytest.mark.parametrize("vorlage", ["skitouren", "wandern"])
def test_ac14_briefing_mit_nacht_und_schneehoehe_ist_zeichengleich(monkeypatch, vorlage, lang):
    """Abend-Briefing mit Nacht-Tiefsttemperatur und Schneehoehe ueber den echten
    Versandweg: Mail (HTML und Text), Telegram, SMS und Premium-SMS sind
    zeichengleich zum Stand vor #3945. Aufnahme nur bei gewollter Aenderung:
    ``GZ_GOLDEN_3945_AUFNEHMEN=1``."""
    from tests.tdd.test_2799_s7a3a_schneehoehe import _trip as briefing

    aus = briefing(monkeypatch, vorlage, lang=lang, trip_id="t-sd14", t2m_c=-14.0,
                   folge=["temperature", "temperature_night", "wind", "snow_depth"])
    assert re.search(r"\bSD", aus["sms"]) and re.search(r"\bSD", aus["premium_sms"]), aus["sms"]
    pfad = GOLDEN / f"{vorlage}.{lang}.json"
    if os.environ.get("GZ_GOLDEN_3945_AUFNEHMEN") == "1":
        pfad.parent.mkdir(parents=True, exist_ok=True)
        pfad.write_text(json.dumps(aus, ensure_ascii=False, indent=1, sort_keys=True) + "\n",
                        encoding="utf-8")
    soll = json.loads(pfad.read_text(encoding="utf-8"))
    assert sorted(aus) == sorted(soll) == ["html", "plain", "premium_sms", "sms", "telegram"]
    for kanal in soll:
        assert aus[kanal] == soll[kanal], f"{vorlage}/{lang}: {kanal} weicht ab"
