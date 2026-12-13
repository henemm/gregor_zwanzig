"""TDD RED -- Umstieg Deutschland von MeteoAlarm auf DWD direkt (Issue #3842).

SPEC: docs/specs/modules/feat_3842_dwd_warnungen_direkt.md
      Test 9 (AC-7), Test 10 (AC-6), Test 11 (AC-5), Test 13 (AC-9)
      Test 12 (AC-8, Regression) sind die UNVERAENDERTEN Bestandsdateien
      ``test_meteoalarm_feed_*.py``, ``test_meteoalarm_cap_mapper.py``,
      ``test_meteoalarm_feed_aequivalenz_snapshots.py`` -- hier nicht dupliziert.
FIXTURES: tests/fixtures/dwd_cap/README.md

Alles laeuft durch die ECHTEN Einstiege (``TripAlertService.check_all_trips``,
``CompareOfficialAlertService.check_all_compare_presets``, Trip-Briefing
``_send_trip_report_outcome``) mit den ECHTEN Quellklassen in der Registry.
Ersetzt sind nur: die Wetter-Snapshot-Naht (Routen-Geometrie in Garmisch),
die vier Transport-Klassen (Aufzeichner) und der Abruf-Host (lokaler
HTTP-Server mit der eingefrorenen DWD-Aufnahme). Das Alarm-Gedaechtnis
schreibt das Produkt selbst (Lauf 1 meldet eine echte Warnung) -- nie von Hand.
Aufbau: ``_official_alert_allclear_fixtures.py`` (#1441 S2) und
``_dwd_cap_fixtures.py``.

Herkunftsangabe je Kanal (gegen den heutigen Code ermittelt, Gegenprobe in
Test 11): E-Mail (``Quelle: … — <Kreis>``, Fusszeile ``abgerufen bei …``) und
Telegram (Quellzeile) nennen die Herkunft; SMS und Premium-SMS geben sie im
Kurzformat (``Seg 1: !WG:M 03-Mo02``) NICHT aus -- dort wird nur geprueft, dass
nirgends "MeteoAlarm" steht.

Zeit: alle Laeufe unter fester Uhr ab ``T0`` = 2026-12-13 08:17 MEZ, kurz nach
der Aufnahme (die Garmisch-Sturmwarnung gilt 13.12. 03:00 - 14.12. 02:00 MEZ).

RED-Grund: ``services.official_alerts.dwd_cap`` existiert nicht; die echte
Registry fuehrt noch ``MeteoAlarmFeedSource("DE")``.
"""
from __future__ import annotations

import dataclasses
import re
from datetime import datetime, timedelta, timezone

import pytest
from freezegun import freeze_time

from tests.helpers.transport_mitschrift import ALLE_KANAELE, aufzeichner_installieren
from tests.tdd._dwd_cap_fixtures import (
    BOZEN, DWD_PATH, GARMISCH, GARMISCH_REGION, GARMISCH_ZELLE, MA_DE_PATH, MA_IT_PATH,
    STURM_GAP, cache_leeren, caches_leeren, dwd_auf_server, dwd_zip_bytes, eintrag,
    journal, journal_umlenken, ma_de_info, ma_feed_de, ma_feed_it, ma_feed_vorbelegen,
    ma_zellen, nur_quellen, variante, warn_server, zamg_nicht_zustaendig, zip_aus,
)
from tests.tdd._official_alert_allclear_fixtures import (
    _segment, amtliche_eintraege, compare_lauf, compare_nutzer, entwarnungen_gesamt,
    entwarnungs_sendungen, feste_uhr, routen_geometrie_setzen, schnappschuss, trip_briefing,
    trip_lauf, trip_nutzer, trip_vorbedingung_alle_kanaele,
)

#: 08:17 MEZ, Minute != 0 (SMS-Kurzformat), mittags weit weg vom Ortstagwechsel.
T0 = datetime(2026, 12, 13, 7, 17, tzinfo=timezone.utc)
#: Alle Kanaele ab gelb -- die orange (3) und gesenkte gelbe (2) Warnung
#: erreichen so jeden Kanal.
LOW = {k: "LOW" for k in ALLE_KANAELE}
GEFAHR = "wind_gust"
DREI_AUF_ZWEI = re.compile(r"3\s*(?:→|->|>)\s*2")
GAP_LOC = "loc-gap"


@pytest.fixture(autouse=True)
def _feste_uhr_und_caches():
    caches_leeren()
    with feste_uhr(T0):
        yield
    caches_leeren()


@pytest.fixture
def mit(monkeypatch):
    return aufzeichner_installieren(monkeypatch)


# ───────────────────────────── Aufbau ────────────────────────────────────────

def _ma_sturm_garmisch() -> dict:
    """Der echte MeteoAlarm-Eintrag der Aufnahme zur Garmisch-Sturmwarnung
    (II 52, 13.12. 03:00 - 14.12. 02:00 MEZ) -- Gegenstueck zu ``STURM_GAP``."""
    treffer = [w for w in ma_feed_de()["warnings"]
               if GARMISCH_ZELLE in ma_zellen(w["alert"])
               and ma_de_info(w["alert"])["event"] == "STURMBÖEN"
               and ma_de_info(w["alert"])["onset"] == "2026-12-13T03:00:00+01:00"
               and ma_de_info(w["alert"])["expires"] == "2026-12-14T02:00:00+01:00"]
    assert len(treffer) == 1, f"Fixture-Vorbedingung: MeteoAlarm-Gegenstueck eindeutig ({len(treffer)})"
    return treffer[0]


def _garmisch_trip(monkeypatch) -> tuple[str, object]:
    """Frischer Nutzer + Trip (alle vier Alarmkanaele, Schwelle gelb), Wegpunkte
    und Routen-Geometrie im Kreis Garmisch-Partenkirchen."""
    from app.loader import save_trip

    uid, trip = trip_nutzer(monkeypatch, schwellen=LOW)
    trip.stages = [
        dataclasses.replace(st, waypoints=[
            dataclasses.replace(wp, lat=GARMISCH[0] + i * 0.005, lon=GARMISCH[1] + i * 0.005)
            for i, wp in enumerate(st.waypoints)])
        for st in trip.stages
    ]
    save_trip(trip, user_id=uid)
    routen_geometrie_setzen(monkeypatch, [
        _segment(1, *GARMISCH, T0 - timedelta(hours=2), T0 + timedelta(hours=10))])
    return uid, trip


def _garmisch_vergleich(monkeypatch) -> tuple[str, dict]:
    """Frischer Nutzer + Ortsvergleich mit EINEM Ort in Garmisch-Partenkirchen."""
    from app.loader import save_location
    from app.user import SavedLocation

    uid, preset = compare_nutzer(monkeypatch, schwellen=LOW, location_ids=[GAP_LOC])
    save_location(SavedLocation(id=GAP_LOC, name="Garmisch", lat=GARMISCH[0], lon=GARMISCH[1],
                                elevation_m=700), user_id=uid)
    return uid, preset


def _lauf_trip(uid: str, mit, minuten: float):
    """EIN Alarmlauf zum Zeitpunkt ``T0 + minuten``; davor ist die 30-min-TTL
    des Abrufs abgelaufen (Cache geleert), danach Mitschrift genau dieses Laufs."""
    cache_leeren()
    trip_lauf(uid, T0 + timedelta(minutes=minuten))
    return schnappschuss(mit)


def _sturm_eintraege(uid: str, entity: str) -> dict:
    return amtliche_eintraege(uid, entity, hazard=GEFAHR, region=GARMISCH_REGION)


def _texte(sendung: dict) -> str:
    return " ".join(str(sendung.get(f) or "") for f in ("subject", "body", "plain_text_body"))


def _sendungen_gesamt(mitschrift) -> int:
    return sum(len(mitschrift.sendungen(k)) for k in ALLE_KANAELE)


# ═══════════════════════════ Test 9 (AC-7) ═══════════════════════════════════


def test_t9_umstieg_kein_neualarm_keine_schein_entwarnung_alt_eintrag_still(monkeypatch, mit):
    """AC-7 (Test 9).
    GIVEN ein Trip in Garmisch-Partenkirchen; VOR dem Umstieg meldet der echte
          Alarm-Pfad die Sturmwarnung ueber ``MeteoAlarmFeedSource("DE")``
          (Gedaechtnis-Eintrag mit Registry-Name ``meteoalarm_feed``)
    WHEN  nach dem Umstieg (nur ``DwdCapSource`` registriert) der naechste Lauf
          dieselbe, weiter laufende Warnung aus dem DWD-Paket sieht, und danach
          zwei Laeufe ein DWD-Paket OHNE diese Warnung sehen
    THEN  kein neuer Alarm und keine Entwarnung in allen drei Laeufen; der
          Alt-Eintrag bleibt unveraendert (kein ``absent_since``, kein
          ``ended_at``) -- still bis zum Ablauf seines Zeitraums.
    Gegenprobe im Test: die DWD-Quelle liefert in Lauf 2 nachweislich dieselbe
    Warnungs-Identitaet (sonst waere "kein Alarm" nur Schweigen). Dass dieselbe
    Abfolge mit einem ``dwd_cap``-Eintrag sehr wohl entwarnt, belegt Test 13 (a).
    """
    from output.renderers.alert.official_alerts import official_alert_state_key
    from services.official_alerts import get_official_alerts_with_sources
    from services.official_alerts.meteoalarm_feed import MeteoAlarmFeedSource

    uid, trip = _garmisch_trip(monkeypatch)
    ma_feed_vorbelegen("DE", {"warnings": [_ma_sturm_garmisch()]})
    with nur_quellen(MeteoAlarmFeedSource("DE")):
        trip_lauf(uid, T0)
        erst = schnappschuss(mit)
    trip_vorbedingung_alle_kanaele(erst)
    vorher = _sturm_eintraege(uid, trip.id)
    assert len(vorher) == 1 and next(iter(vorher.values())).get("source") == "meteoalarm_feed", (
        f"Vorbedingung: ein Gedaechtnis-Eintrag mit Quelle meteoalarm_feed: {vorher!r}")
    alt_key = next(iter(vorher))

    with warn_server() as server:
        dwd_cap = dwd_auf_server(monkeypatch, server)
        name, xml = eintrag(STURM_GAP)
        server.dwd(zip_aus({name: xml}))
        with nur_quellen(dwd_cap.DwdCapSource()):
            with freeze_time(T0 + timedelta(minutes=15)):
                quellen = get_official_alerts_with_sources(*GARMISCH)
            ok, dwd_alerts = quellen["dwd_cap"]
            assert ok and alt_key in {official_alert_state_key(a) for a in dwd_alerts}, (
                f"Gegenprobe: DWD liefert dieselbe Warnungs-Identitaet {alt_key}: {dwd_alerts}")
            zwei = _lauf_trip(uid, mit, 15)
            nach_zwei = _sturm_eintraege(uid, trip.id)
            server.dwd(zip_aus({}))
            drei = _lauf_trip(uid, mit, 30)
            vier = _lauf_trip(uid, mit, 45)
        nachher = _sturm_eintraege(uid, trip.id)

    assert _sendungen_gesamt(zwei) == 0, f"AC-7: Umstieg loeste einen zweiten Alarm aus: {zwei!r}"
    assert nach_zwei == vorher, f"AC-7: Gedaechtnis nach dem Umstieg veraendert: {vorher!r} -> {nach_zwei!r}"
    assert entwarnungen_gesamt(drei) + entwarnungen_gesamt(vier) == 0, (
        f"AC-7: Schein-Entwarnung ueber den Quellwechsel: {drei!r} {vier!r}")
    assert _sendungen_gesamt(drei) + _sendungen_gesamt(vier) == 0, (drei, vier)
    assert nachher == vorher, f"AC-7: Alt-Eintrag nicht still: {vorher!r} -> {nachher!r}"


# ═══════════════════════════ Test 10 (AC-6) ══════════════════════════════════


def test_t10_registrierung_de_vom_dwd_it_weiter_meteoalarm_feeds_germany_nie_abgerufen(
    monkeypatch, tmp_path,
):
    """AC-6 (Test 10).
    GIVEN die ECHTE Registrierung (Reihenfolge aus ``services.official_alerts``)
    WHEN  die Warnungen fuer Garmisch-Partenkirchen und fuer Bozen ueber die
          echten Feed-Quellen-Instanzen der Registry (in Registry-Reihenfolge)
          abgefragt werden -- ein lokaler Server bedient DWD und MeteoAlarm
          und zaehlt die Pfade
    THEN  steht ``DwdCapSource`` genau einmal nach ``MeteoAlarmFeedSource("AT")``
          und vor ``MeteoAlarmFeedSource("CH")``/``DpcSource``, es gibt keine
          ``MeteoAlarmFeedSource("DE")`` mehr; fuer Garmisch antwortet ``dwd_cap``
          (mit Warnungen), fuer Bozen weiterhin ``meteoalarm_feed`` (IT);
          ``feeds-germany`` wird NIE abgerufen; das Journal fuehrt ``dwd_cap:DE``
          und kein ``meteoalarm_feed:DE``.
    """
    import services.official_alerts.base as oa_base
    from services.official_alerts import get_official_alerts_with_sources, meteoalarm_feed
    from services.official_alerts.dpc import DpcSource
    from services.official_alerts.meteoalarm_feed import MeteoAlarmFeedSource

    jpfad = journal_umlenken(monkeypatch, tmp_path)
    with warn_server() as server:
        dwd_cap = dwd_auf_server(monkeypatch, server)
        registry = list(oa_base._REGISTERED_SOURCES)

        def pos(pred):
            treffer = [i for i, s in enumerate(registry) if pred(s)]
            assert len(treffer) == 1, f"genau ein Treffer erwartet, {len(treffer)}: {registry}"
            return treffer[0]

        def feed(land):
            return lambda s: isinstance(s, MeteoAlarmFeedSource) and s.country == land

        assert not [s for s in registry if isinstance(s, MeteoAlarmFeedSource)
                    and s.country == "DE"], "MeteoAlarmFeedSource('DE') ist noch registriert"
        p_dwd = pos(lambda s: isinstance(s, dwd_cap.DwdCapSource))
        assert pos(feed("AT")) < p_dwd < pos(feed("CH")), "Tie-Break-Reihenfolge verletzt"
        assert p_dwd < pos(lambda s: isinstance(s, DpcSource))

        feeds = [s for s in registry if isinstance(s, (MeteoAlarmFeedSource, dwd_cap.DwdCapSource))]
        server.dwd(dwd_zip_bytes())
        server.json(MA_DE_PATH, ma_feed_de())
        server.json(MA_IT_PATH, ma_feed_it())
        monkeypatch.setattr(meteoalarm_feed, "FEED_BASE_URL", server.base_url)
        for punkt in (GARMISCH, BOZEN):
            zamg_nicht_zustaendig(*punkt)

        with nur_quellen(*feeds):
            garmisch = get_official_alerts_with_sources(
                *GARMISCH, now=datetime(2026, 12, 13, 7, 5, tzinfo=timezone.utc))
            bozen = get_official_alerts_with_sources(
                *BOZEN, now=datetime(2026, 7, 31, 10, 0, tzinfo=timezone.utc))
        abrufe = dict(server.abrufe)

    ok, alerts = garmisch["dwd_cap"]
    assert ok and alerts and all(a.source == "dwd" for a in alerts), garmisch
    assert not garmisch.get("meteoalarm_feed", (False, []))[1], (
        f"MeteoAlarm darf fuer Garmisch keine Warnung mehr liefern: {garmisch}")
    assert "dwd_cap" not in bozen, f"DWD ist fuer Bozen nicht zustaendig: {bozen}"
    it_ok, it_alerts = bozen["meteoalarm_feed"]
    assert it_ok and any(a.region_label == "Trentino Alto Adige" for a in it_alerts), bozen

    assert abrufe.get(MA_DE_PATH, 0) == 0, f"feeds-germany wurde abgerufen: {abrufe}"
    assert abrufe.get(DWD_PATH, 0) >= 1 and abrufe.get(MA_IT_PATH, 0) >= 1, abrufe
    dienste = {z.get("service") for z in journal(jpfad)}
    assert "dwd_cap:DE" in dienste and "meteoalarm_feed:DE" not in dienste, dienste


# ═══════════════════════════ Test 11 (AC-5) ══════════════════════════════════


def _alarm_lauf(flaeche: str, monkeypatch, mit, quelle) -> object:
    with nur_quellen(quelle):
        if flaeche == "trip":
            uid, _trip = _garmisch_trip(monkeypatch)
            cache_leeren()
            trip_lauf(uid, T0)
        else:
            uid, _preset = _garmisch_vergleich(monkeypatch)
            cache_leeren()
            compare_lauf(uid, T0)
    return schnappschuss(mit)


@pytest.mark.parametrize("flaeche", ["trip", "vergleich"])
def test_t11_herkunft_dwd_in_allen_kanaelen_nie_meteoalarm(monkeypatch, mit, flaeche):
    """AC-5 (Test 11).
    GIVEN eine deutsche Warnung (Garmisch-Sturm) aus dem DWD-Paket und ein Trip
          bzw. Ortsvergleich mit allen vier Kanaelen
    WHEN  der Alarm ausgeliefert wird
    THEN  nennen E-Mail und Telegram die Herkunft "DWD", und KEIN Kanal (auch
          SMS/Premium-SMS) nennt "MeteoAlarm".
    Gegenprobe (heutiger Weg, eigener Nutzer): dieselbe Warnung ueber
    ``MeteoAlarmFeedSource("DE")`` nennt in E-Mail und Telegram "MeteoAlarm" --
    die Kanaele geben die Herkunft also wirklich aus.
    """
    from services.official_alerts.meteoalarm_feed import MeteoAlarmFeedSource

    with warn_server() as server:
        dwd_cap = dwd_auf_server(monkeypatch, server)
        name, xml = eintrag(STURM_GAP)
        server.dwd(zip_aus({name: xml}))
        dwd = _alarm_lauf(flaeche, monkeypatch, mit, dwd_cap.DwdCapSource())
    trip_vorbedingung_alle_kanaele(dwd)
    for kanal in ALLE_KANAELE:
        for s in dwd.sendungen(kanal):
            assert "MeteoAlarm" not in _texte(s), f"{flaeche}/{kanal}: falsche Herkunft: {_texte(s)!r}"
    for kanal in ("email", "telegram"):
        assert any("DWD" in _texte(s) for s in dwd.sendungen(kanal)), (
            f"{flaeche}/{kanal}: Herkunft 'DWD' fehlt: {dwd.sendungen(kanal)!r}")

    ma_feed_vorbelegen("DE", {"warnings": [_ma_sturm_garmisch()]})
    gegen = _alarm_lauf(flaeche, monkeypatch, mit, MeteoAlarmFeedSource("DE"))
    for kanal in ("email", "telegram"):
        assert any("MeteoAlarm" in _texte(s) for s in gegen.sendungen(kanal)), (
            f"Gegenprobe {flaeche}/{kanal}: heutiger Weg nennt MeteoAlarm nicht: {gegen!r}")


def test_t11_briefing_nennt_herkunft_dwd(monkeypatch, mit):
    """AC-5 (Test 11, Briefing).
    GIVEN ein Trip mit Etappe morgen in Garmisch-Partenkirchen und das DWD-Paket
          mit der Sturmwarnung 14.12. 02:00-10:00 MEZ
    WHEN  das echte Abend-Briefing (E-Mail, Telegram) versendet wird
    THEN  nennen E-Mail und Telegram die Herkunft "DWD" und nirgends "MeteoAlarm".
    """

    class _Sz:
        flaeche = "trip"

        def __init__(self, uid, trip):
            self.uid, self.trip = uid, trip

        def zeit(self, minuten):
            return T0 + timedelta(minutes=minuten)

    uid, trip = _garmisch_trip(monkeypatch)
    with warn_server() as server:
        dwd_cap = dwd_auf_server(monkeypatch, server)
        server.dwd(dwd_zip_bytes())
        with nur_quellen(dwd_cap.DwdCapSource()):
            ergebnis = trip_briefing(_Sz(uid, trip), 5)
    snap = schnappschuss(mit)
    assert ergebnis == "sent", f"Vorbedingung: Briefing zugestellt, war {ergebnis!r}"
    for kanal in ("email", "telegram"):
        texte = " ".join(_texte(s) for s in snap.sendungen(kanal))
        assert "STURMBÖEN" in texte or "Sturm" in texte, f"{kanal}: Warnung fehlt im Briefing"
        assert "DWD" in texte, f"{kanal}: Herkunft 'DWD' fehlt im Briefing"
        assert "MeteoAlarm" not in texte, f"{kanal}: falsche Herkunft im Briefing"


# ═══════════════════════════ Test 13 (AC-9) ══════════════════════════════════


@pytest.mark.parametrize("fall", ["vorzeitig_beendet", "gesenkt", "abruf_gescheitert",
                                  "planmaessiger_ablauf"])
def test_t13_entwarnung_aus_dem_dwd_paket(monkeypatch, mit, fall):
    """AC-9 (Test 13).
    GIVEN eine deutsche Warnung wurde ueber ``dwd_cap`` gemeldet (Gedaechtnis-
          Eintrag mit ``source == "dwd_cap"``, erzeugt ueber den echten Alarm-Pfad)
    WHEN  (a) zwei Laeufe bei gesundem DWD-Abruf die Warnung nicht mehr enthalten,
          (b) ein Lauf sie mit niedrigerer Stufe (Severity Minor) liefert,
          (c) zwei Laeufe mit HTTP 500 stattfinden,
          (d) die Warnung planmaessig ablaeuft und danach fehlt
    THEN  (a) nach dem zweiten Lauf eine Entwarnung "beendet" auf jedem Kanal,
          Herkunft "DWD"; (b) eine Entwarnung "3 -> 2" und Gedaechtnis auf 2;
          (c) keine Entwarnung und kein Zustandswechsel; (d) keine Entwarnung.
    """
    uid, trip = _garmisch_trip(monkeypatch)
    name, xml = eintrag(STURM_GAP)
    if fall == "planmaessiger_ablauf":
        name, xml = variante(xml, kennung="ABLAUF", expires="2026-12-13T08:47:00+01:00")

    with warn_server() as server:
        dwd_cap = dwd_auf_server(monkeypatch, server)
        server.dwd(zip_aus({name: xml}))
        with nur_quellen(dwd_cap.DwdCapSource()):
            erst = _lauf_trip(uid, mit, 0)
            trip_vorbedingung_alle_kanaele(erst)
            vorher = _sturm_eintraege(uid, trip.id)
            assert len(vorher) == 1 and next(iter(vorher.values())).get("source") == "dwd_cap", (
                f"Vorbedingung: Gedaechtnis-Eintrag mit Quelle dwd_cap: {vorher!r}")

            if fall == "vorzeitig_beendet":
                server.dwd(zip_aus({}))
                eins, zwei = _lauf_trip(uid, mit, 15), _lauf_trip(uid, mit, 30)
            elif fall == "gesenkt":
                n2, x2 = variante(xml, kennung="GESENKT", severity="Minor")
                server.dwd(zip_aus({n2: x2}))
                eins, zwei = None, _lauf_trip(uid, mit, 15)
            elif fall == "abruf_gescheitert":
                server.dwd(b"Internal Server Error", status=500)
                eins, zwei = _lauf_trip(uid, mit, 15), _lauf_trip(uid, mit, 30)
            else:
                server.dwd(zip_aus({}))
                eins, zwei = _lauf_trip(uid, mit, 30), _lauf_trip(uid, mit, 45)
        nachher = _sturm_eintraege(uid, trip.id)

    if fall == "vorzeitig_beendet":
        assert entwarnungen_gesamt(eins) == 0, f"AC-9 (a): Lauf 1 der Abwesenheit muss still sein: {eins!r}"
        for kanal in ALLE_KANAELE:
            assert len(entwarnungs_sendungen(zwei, kanal)) == 1, (
                f"AC-9 (a): genau eine Entwarnung auf {kanal}: {zwei!r}")
        mail = _texte(entwarnungs_sendungen(zwei, "email")[0])
        assert "beendet" in mail and "DWD" in mail and "MeteoAlarm" not in mail, mail
        assert next(iter(nachher.values())).get("ended_at"), f"AC-9 (a): Tombstone fehlt: {nachher!r}"
    elif fall == "gesenkt":
        mails = entwarnungs_sendungen(zwei, "email")
        assert len(mails) == 1 and DREI_AUF_ZWEI.search(_texte(mails[0])), (
            f"AC-9 (b): Entwarnung 'Stufe 3 -> 2' erwartet: {zwei!r}")
        assert any(e.get("last_reported_value") == 2.0 for e in nachher.values()), (
            f"AC-9 (b): Gedaechtnis nicht gesenkt: {nachher!r}")
    elif fall == "abruf_gescheitert":
        assert entwarnungen_gesamt(eins) + entwarnungen_gesamt(zwei) == 0, (
            f"AC-9 (c): gescheiterter Abruf ergab eine Entwarnung: {eins!r} {zwei!r}")
        assert nachher == vorher, f"AC-9 (c): Zustand veraendert: {vorher!r} -> {nachher!r}"
    else:
        assert entwarnungen_gesamt(eins) + entwarnungen_gesamt(zwei) == 0, (
            f"AC-9 (d): planmaessiger Ablauf ergab eine Entwarnung: {eins!r} {zwei!r}")
