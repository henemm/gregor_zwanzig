"""TDD RED — Issue #3144: Trip-SMS-Vorschau zeigt wie die zugestellte SMS.

SPEC: docs/specs/modules/feat_3144_sms_vorschau_paritaet.md (AC-1 bis AC-6)

Die Vorschau (``PreviewService.render_sms_preview``) soll den Text zeigen, den
der echte Versand (``TripReportSchedulerService._send_trip_report_outcome``)
zustellt (#1743). Verglichen wird der Nutzer-sichtbare Text: die SMS-Zeile.

Naehte (kein Mock-Theater, Stil von ``test_trip_briefing_aufbau.py``):
* Uhr/Wetter/Transport: die Fixture ``env`` (freezegun, offline
  ``FixtureProvider``, Transport-Mitschrift) aus diesem Nachbartest.
* Amtliche Warnungen haben keine Fixture-Naht: ``get_official_alerts_with_status``
  wird durch einen netzfreien Ersatz mit fester Antwort ersetzt (echte
  ``OfficialAlert``-Werte, wie ein geparster Abruf).
"""
from __future__ import annotations

from datetime import time, timedelta

import pytest

from tests.tdd import test_trip_briefing_aufbau as _basis
from tests.tdd.test_trip_briefing_aufbau import (
    FIXTURES,
    ETAPPE_A, ETAPPE_B, JETZT, NUTZER_A, NUTZER_B, TAG, TRIP_A,
    TRIP_NAME_A, TRIP_NAME_B, _ohne_nacht_display_config, _trip, _trip_anlegen,
    _versand,
)
from tests.tdd.test_trip_briefing_aufbau_luecken import (
    _fixtures_abwandeln, _wetter_setzen,
)

# Fixture aus der Basisdatei uebernehmen (Zuweisung statt Import, sonst F811).
env = _basis.env

MORGEN = TAG + timedelta(days=1)


def _vorschau(uid: str, trip_id: str, report_type: str, ziel=None) -> str:
    """SMS-Vorschau wie der Endpunkt (``ziel=None`` = automatische Etappenwahl)."""
    from services.preview_service import PreviewService

    _betreff, sms = PreviewService().render_sms_preview(
        trip_id, user_id=uid, report_type=report_type,
        target_date=ziel.isoformat() if ziel else None,
    )
    return sms


def _warnungen_setzen(monkeypatch, *, alerts=(), nicht_abrufbar=False, wirft=False):
    """Netzfreier Ersatz fuer den Abruf amtlicher Warnungen (feste Antwort)."""
    import services.official_alerts as oa

    def _abruf(lat, lon, **kwargs):
        if wirft:
            raise RuntimeError("Quelle nicht erreichbar")
        return list(alerts), nicht_abrufbar

    monkeypatch.setattr(oa, "get_official_alerts_with_status", _abruf)


def _gewitterwarnung():
    from services.official_alerts.models import OfficialAlert

    return OfficialAlert(
        source="test", hazard="thunderstorm", level=3, label="Gewitter",
        valid_from=JETZT, valid_to=JETZT + timedelta(hours=10),
    )


def _warn_trip(uid: str, trip_id: str, name: str, etappe: str) -> str:
    """Trip mit eingeschalteten amtlichen Warnungen (Schalter, #1087)."""
    _trip_anlegen(uid, trip_id, name, etappe, official_alerts=True)
    return trip_id


def test_ac1_vorschau_zeigt_amtliche_warnung_wie_versand(env, monkeypatch):
    """AC-1: Given eine amtliche Gewitterwarnung am Etappenort / When Versand und
    SMS-Vorschau desselben Trips laufen / Then zeigt die Vorschau denselben
    Warnblock (``!TS:...``) wie die zugestellte SMS."""
    _warnungen_setzen(monkeypatch, alerts=[_gewitterwarnung()])
    tid = _warn_trip(NUTZER_A, "t3144-warn", TRIP_NAME_A, ETAPPE_A)
    gesendet = _versand(env, NUTZER_A, tid, "morning")["sms"]
    assert "!TS:" in gesendet, f"Vorbedingung: Versand zeigt die Warnung: {gesendet!r}"
    assert _vorschau(NUTZER_A, tid, "morning", TAG) == gesendet


@pytest.mark.parametrize("fall", ["quelle_ausgefallen", "abruf_wirft"])
def test_ac2_ausfall_der_warnquelle_zeigt_hinweis_nie_entwarnung(env, monkeypatch, fall):
    """AC-2: Given die Warnquelle ist nicht abrufbar bzw. der Abruf scheitert /
    When die SMS-Vorschau laeuft / Then steht dort derselbe Ausfall-Marker wie
    in der zugestellten SMS und keine Entwarnung (#1348)."""
    ausfall = dict(nicht_abrufbar=fall == "quelle_ausgefallen", wirft=fall == "abruf_wirft")
    tid = _warn_trip(NUTZER_A, "t3144-ausfall", TRIP_NAME_A, ETAPPE_A)
    _warnungen_setzen(monkeypatch, **ausfall)
    gesendet = _versand(env, NUTZER_A, tid, "morning")["sms"]
    _warnungen_setzen(monkeypatch)
    ohne_ausfall = _versand(env, NUTZER_A, tid, "morning")["sms"]
    assert gesendet != ohne_ausfall, "Vorbedingung: der Ausfall ist in der SMS sichtbar"
    _warnungen_setzen(monkeypatch, **ausfall)
    assert _vorschau(NUTZER_A, tid, "morning", TAG) == gesendet


def test_ac3_vorschau_zeigt_datenluecke_wie_versand(env, monkeypatch, tmp_path):
    """AC-3: Given ein Teilausfall (Wetter fuer ein Segment fehlt) im Tagesfenster /
    When Versand und SMS-Vorschau laufen / Then tragen beide dieselben
    ``?``-Token (has_gap wird wie im Versand berechnet)."""
    _wetter_setzen(monkeypatch, _fixtures_abwandeln(tmp_path / "fx", ohne=("stubai.json",)))
    _warnungen_setzen(monkeypatch)
    gesendet = _versand(env, NUTZER_A, TRIP_A, "evening")["sms"]
    assert "?" in gesendet, f"Vorbedingung: der Versand zeigt Luecken-Token: {gesendet!r}"
    assert _vorschau(NUTZER_A, TRIP_A, "evening", MORGEN) == gesendet


def _zielsegment_luecke_fixtures(ziel):
    """Fixture-Reihen, in denen der Zielort-Reihe (innsbruck.json) die Stunden
    14-16 UTC fehlen: das Zielsegment faellt aus (Fehlplatzhalter), das
    Nachtwetter am Ziel ist vollstaendig und schliesst das Tagesfenster."""
    import json

    ziel.mkdir(parents=True, exist_ok=True)
    for name in ("innsbruck.json", "stubai.json", "zillertal.json"):
        daten = json.loads((FIXTURES / name).read_text())
        if name == "innsbruck.json":
            daten["data"] = [p for i, p in enumerate(daten["data"]) if i % 24 not in (14, 15, 16)]
        (ziel / name).write_text(json.dumps(daten))
    return ziel


def test_ac7_nachtwetter_schliesst_luecke_im_zielsegment_in_vorschau_wie_versand(
        env, monkeypatch, tmp_path):
    """AC-7: Given der Zielort-Reihe fehlen Stunden (Zielsegment-Abruf scheitert), das geholte Nachtwetter am Ziel ist
    aber vollstaendig / When Versand und SMS-Vorschau laufen / Then berechnen beide
    ``has_gap`` MIT dem Nachtwetter: keine ``?``-Token, SMS byte-gleich. (Ohne
    das Nachtwetter in der Berechnung truege die Vorschau faelschlich ``?``.)"""
    import services.notification_service as ns

    _wetter_setzen(monkeypatch, _zielsegment_luecke_fixtures(tmp_path / "fx"))
    _warnungen_setzen(monkeypatch)
    gesehen: list = []
    original = ns.compute_has_gap

    def _zaehlend(segments, night_weather, *args, **kwargs):
        gesehen.append(night_weather is not None)
        return original(segments, night_weather, *args, **kwargs)

    monkeypatch.setattr(ns, "compute_has_gap", _zaehlend)
    gesendet = _versand(env, NUTZER_A, TRIP_A, "evening")["sms"]
    assert gesehen == [True], f"Vorbedingung: Nachtwetter liegt vor: {gesehen}"
    assert "?" not in gesendet, f"Vorbedingung: Nacht schliesst die Luecke: {gesendet!r}"
    gesehen.clear()
    assert _vorschau(NUTZER_A, TRIP_A, "evening", MORGEN) == gesendet
    assert gesehen == [True], f"Vorschau berechnet has_gap ohne Nachtwetter: {gesehen}"


def test_ac4_vorschau_holt_nachtwetter_auch_ohne_bedarf(env, monkeypatch):
    """AC-4: Given ein Trip ohne Nacht-Anzeige (``night_weather_needed`` False) /
    When die SMS-Vorschau laeuft / Then holt sie das Nachtwetter wie der Versand
    (fuer den Nutzer der Anfrage) und die SMS ist byte-gleich zur zugestellten."""
    _warnungen_setzen(monkeypatch)
    trip_id = "t3144-ohne-nacht"
    _trip_anlegen(NUTZER_A, trip_id, TRIP_NAME_A, ETAPPE_A,
                  display_config=_ohne_nacht_display_config(trip_id))
    gesendet = _versand(env, NUTZER_A, trip_id, "morning")["sms"]
    env["beob"].leeren()
    assert _vorschau(NUTZER_A, trip_id, "morning", TAG) == gesendet
    assert env["beob"].nacht_nutzer == [NUTZER_A], (
        f"Vorschau holt das Nachtwetter nicht wie der Versand: {env['beob'].nacht_nutzer}"
    )


def _alter_trip(uid: str, trip_id: str, name: str, *, tag=None, stunden=(8, 11, 14)) -> None:
    """Trip mit einer Etappe (Default: lange vorbei, Test-Ersatz-Fall #768)."""
    from app.loader import save_trip
    from app.models import TripReportConfig
    from app.trip import Stage, TimeWindow, Trip, Waypoint
    from tests.tdd.test_trip_briefing_aufbau import INNSBRUCK, STUBAI

    coords = [INNSBRUCK, STUBAI, (INNSBRUCK[0] + 0.02, INNSBRUCK[1] + 0.02)]
    wps = [
        Waypoint(id=f"A{j}", name=f"W{j}", lat=lat, lon=lon, elevation_m=600 + 300 * j,
                 time_window=TimeWindow(start=time(stunden[j], 0), end=time(stunden[j], 0)))
        for j, (lat, lon) in enumerate(coords)
    ]
    etappe = Stage(id="T0", name="Alt 1", date=tag or TAG - timedelta(days=10),
                   start_time=time(stunden[0], 0), waypoints=wps)
    save_trip(Trip(
        id=trip_id, name=name, stages=[etappe],
        report_config=TripReportConfig(trip_id=trip_id, send_sms=True),
    ), user_id=uid)


def test_ac5_vorschau_folgt_dem_test_ersatz_des_versands(env, monkeypatch):
    """AC-5: Given ein Trip, dessen Etappe in der Vergangenheit liegt, und ein
    Test-Versand mit Etappen-Ersatz (#768) / When die SMS-Vorschau ohne
    ausdruecklichen Tag laeuft / Then zeigt sie dieselbe SMS wie der Test-Versand
    (Wetter-Abruf auf heute geklemmt statt Fehler ``vorschau_wetter_fehlt``)."""
    from services.trip_report_scheduler import TripReportSchedulerService

    _warnungen_setzen(monkeypatch)
    _alter_trip(NUTZER_A, "t3144-alt", TRIP_NAME_A)
    mit = env["mitschrift"]
    mit.leeren()
    ausgang = TripReportSchedulerService(user_id=NUTZER_A)._send_trip_report_outcome(
        _trip(NUTZER_A, "t3144-alt"), "morning", allow_test_fallback=True,
    )
    assert ausgang in ("sent", "no_channels"), f"Vorbedingung: Test-Versand: {ausgang!r}"
    gesendet = "\n".join(s["body"] for s in mit.sendungen("sms"))
    assert gesendet, "Vorbedingung: Test-Versand hat eine SMS zugestellt"
    assert _vorschau(NUTZER_A, "t3144-alt", "morning") == gesendet


def test_ac6_zwei_nutzer_je_eigene_vorschau_und_eigene_nachtabfrage(env, monkeypatch):
    """AC-6: Given zwei Nutzer mit je eigenem Trip / When beide ihre SMS-Vorschau
    abrufen / Then entspricht jede der eigenen zugestellten SMS, das Nachtwetter
    wird je fuer den Nutzer der Anfrage geholt (nie ``default``, nie der andere)
    und der fremde Trip ist nicht abrufbar."""
    _warnungen_setzen(monkeypatch, alerts=[_gewitterwarnung()])
    tid_a = _warn_trip(NUTZER_A, "t3144-zwei-a", TRIP_NAME_A, ETAPPE_A)
    tid_b = _warn_trip(NUTZER_B, "t3144-zwei-b", TRIP_NAME_B, ETAPPE_B)
    gesendet_a = _versand(env, NUTZER_A, tid_a, "morning")["sms"]
    gesendet_b = _versand(env, NUTZER_B, tid_b, "morning")["sms"]
    assert "!TS:" in gesendet_a and "!TS:" in gesendet_b
    env["beob"].leeren()
    assert _vorschau(NUTZER_A, tid_a, "morning", TAG) == gesendet_a
    assert _vorschau(NUTZER_B, tid_b, "morning", TAG) == gesendet_b
    assert env["beob"].nacht_nutzer == [NUTZER_A, NUTZER_B]
    with pytest.raises(Exception):
        _vorschau(NUTZER_A, tid_b, "morning", TAG)


def test_ac5_ausdruecklicher_tag_ohne_etappe_bleibt_fehler_trotz_alter_etappe(env, monkeypatch):
    """AC-5 (Halbsatz 2): Given ein Trip, dessen einzige Etappe in der
    Vergangenheit liegt / When die SMS-Vorschau MIT ausdruecklichem Tag laeuft,
    an dem es keine Etappe gibt / Then greift der Test-Ersatz NICHT: die Vorschau
    meldet ``vorschau_etappe_fehlt`` statt still die alte Etappe zu zeigen."""
    _warnungen_setzen(monkeypatch)
    _alter_trip(NUTZER_A, "t3144-alt-tag", TRIP_NAME_A)
    assert _vorschau(NUTZER_A, "t3144-alt-tag", "morning"), (
        "Vorbedingung: ohne Tag zeigt die Vorschau die Ersatz-Etappe"
    )
    with pytest.raises(LookupError) as fehler:
        _vorschau(NUTZER_A, "t3144-alt-tag", "morning", TAG)
    assert getattr(fehler.value, "code", None) == "vorschau_etappe_fehlt", fehler.value


def test_ac3_luecke_ausserhalb_des_konfigurierten_fensters_kein_fragezeichen(
        env, monkeypatch, tmp_path):
    """AC-3 (konfiguriertes Tagesfenster): Given ein Teilausfall (Wetter ab
    Stubai fehlt), der im Default-Fenster ``?`` erzeugt, aber ausserhalb des am
    Trip eingestellten engen Fensters (5-10 Uhr) liegt / When Versand und
    SMS-Vorschau laufen / Then tragen beide KEIN ``?`` und sind byte-gleich
    (has_gap nutzt das konfigurierte Fenster, nicht den Default)."""
    from app.loader import save_trip

    _wetter_setzen(monkeypatch, _fixtures_abwandeln(tmp_path / "fx", ohne=("stubai.json",)))
    _warnungen_setzen(monkeypatch)
    tid = "t3144-enges-fenster"
    _trip_anlegen(NUTZER_A, tid, TRIP_NAME_A, ETAPPE_A)
    mit_default = _versand(env, NUTZER_A, tid, "evening")["sms"]
    assert "?" in mit_default, f"Vorbedingung: Default-Fenster zeigt die Luecke: {mit_default!r}"
    trip = _trip(NUTZER_A, tid)  # Read-Modify-Write: nur das Fenster aendern
    trip.report_config.day_window_start_hour = 5
    trip.report_config.day_window_end_hour = 10
    save_trip(trip, user_id=NUTZER_A)
    gesendet = _versand(env, NUTZER_A, tid, "evening")["sms"]
    assert "?" not in gesendet, f"Luecke ausserhalb des Fensters markiert: {gesendet!r}"
    assert _vorschau(NUTZER_A, tid, "evening", MORGEN) == gesendet
