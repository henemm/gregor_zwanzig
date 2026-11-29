"""TDD RED -- Alarm-Pruef-Trip im Seed-Skript des Staging-Pruefkontos (Issue #2244, AC-10).

SPEC: docs/specs/modules/feat_2244_staging_wetter_anker.md (AC-10)

Kern-Schicht, kein Netz: ``scripts/staging_pruefkonto_mockupdaten.py`` laeuft wie
in tests/tdd/test_staging_pruefkonto_mockupdaten.py mit ``main(argv,
transport=...)`` gegen denselben zustandsbehafteten Fake der Go-Routen (von
dort importiert, damit es EIN Abbild des Go-Vertrags bleibt).

Festgelegte Aufrufschnittstelle (Tech-Lead-Entscheidung in RED): das Laufdatum
ist wie der Transport ein injizierbarer Rand -- ``main(argv, *, transport=None,
heute: date | None = None)``; ohne Angabe gilt der heutige Tag. Nur so laesst
sich "Etappen heute und morgen relativ zum Laufdatum" und "zweiter Lauf an
einem spaeteren Tag" ohne eingefrorene Systemuhr pruefen.

RED heute: ``main`` kennt ``heute`` nicht, und der Seed legt keinen Trip mit
Etappen heute/morgen an.

Ausfuehren:
  uv run pytest tests/tdd/test_staging_pruefkonto_alarm_trip.py -v
"""
from __future__ import annotations

import copy
import inspect
from datetime import date, timedelta

import pytest

from tests.tdd.test_staging_pruefkonto_mockupdaten import (  # noqa: F401 -- fake ist eine Fixture
    PRUEF,
    _modul,
    fake,
)

GR221_ID = "gz2967-gr221-mallorca"
ARCHIV_ID = "gz2967-archiv-kuestenpfad"
TAG = date(2026, 12, 3)  # fixiertes Laufdatum, bewusst nicht der echte heutige Tag


def _lauf_am(mod, server, env, tag: date) -> int:
    if "heute" not in inspect.signature(mod.main).parameters:
        pytest.fail("AC-10: main(argv, *, transport, heute) -- injizierbares Laufdatum fehlt.")
    return mod.main(["--env-datei", str(env)], transport=server.transport(), heute=tag)


def _daten(server) -> dict:
    return server.konten[PRUEF["user"]]["daten"]


def _alarm_trips(server) -> dict[str, dict]:
    """Alle Trips des Pruefkontos ausser den bisherigen Seed-Trips."""
    return {tid: t for tid, t in _daten(server)["trips"].items() if tid not in (GR221_ID, ARCHIV_ID)}


def _tage(trip: dict) -> list[str]:
    return sorted(e["date"] for e in trip.get("stages") or [])


def _muensterland(server) -> dict:
    treffer = [v for v in _daten(server)["compare"].values() if v.get("name") == "Münsterland"]
    assert len(treffer) == 1, f"Fixtur-Schutz: genau ein Preset Münsterland erwartet, war {treffer}"
    return copy.deepcopy(treffer[0])


def test_ac10_seed_legt_alarm_pruef_trip_mit_etappen_heute_und_morgen_an(fake):  # noqa: F811 -- pytest-Fixture
    """AC-10: GIVEN das Pruefkonto und Laufdatum D / WHEN das Seed-Skript laeuft /
    THEN existiert genau ein Alarm-Pruef-Trip mit Etappen an D und D+1, jede
    mit mindestens zwei Wegpunkten (sonst entstehen keine Segmente und der
    Anker-Endpunkt haette nichts abzurufen), weder archiviert noch pausiert."""
    mod = _modul()
    server, env = fake
    assert _lauf_am(mod, server, env, TAG) == 0

    alarm = _alarm_trips(server)
    assert len(alarm) == 1, f"AC-10: genau ein Alarm-Pruef-Trip erwartet, gefunden {sorted(alarm)}"
    trip = next(iter(alarm.values()))
    assert _tage(trip) == [TAG.isoformat(), (TAG + timedelta(days=1)).isoformat()], (
        f"AC-10: Etappen muessen heute und morgen relativ zum Laufdatum liegen, waren {_tage(trip)}"
    )
    for etappe in trip["stages"]:
        assert len(etappe.get("waypoints") or []) >= 2, f"AC-10: Etappe ohne zwei Wegpunkte: {etappe}"
    assert not trip.get("archived_at") and not trip.get("paused_at"), (
        f"AC-10: der Alarm-Pruef-Trip darf nicht stillgelegt sein: {trip}"
    )


def test_ac10_zweiter_lauf_am_selben_tag_aendert_nichts(fake):  # noqa: F811 -- pytest-Fixture
    """AC-10 (Idempotenz): GIVEN ein Seed-Lauf an D / WHEN derselbe Lauf an D
    erneut ausgefuehrt wird / THEN bleibt der gesamte Kontostand identisch, ohne
    zweiten Alarm-Pruef-Trip."""
    mod = _modul()
    server, env = fake
    assert _lauf_am(mod, server, env, TAG) == 0
    assert len(_alarm_trips(server)) == 1, "Fixtur-Schutz: der erste Lauf muss den Alarm-Pruef-Trip anlegen"
    vorher = server.zustand(PRUEF["user"])

    assert _lauf_am(mod, server, env, TAG) == 0

    assert server.zustand(PRUEF["user"]) == vorher, "AC-10: zweiter Lauf am selben Tag hat Daten veraendert"


def test_ac10_lauf_an_spaeterem_tag_frischt_auf_ohne_duplikate_und_laesst_bestand(fake):  # noqa: F811 -- pytest-Fixture
    """AC-10: GIVEN ein Seed-Lauf an D / WHEN das Skript an D+5 erneut laeuft /
    THEN traegt DERSELBE Alarm-Pruef-Trip jetzt Etappen an D+5 und D+6 (keine
    alten Tage, kein Duplikat), und Trip ``gz2967-gr221-mallorca`` sowie Preset
    „Münsterland" sind unveraendert."""
    mod = _modul()
    server, env = fake
    assert _lauf_am(mod, server, env, TAG) == 0
    erst = _alarm_trips(server)
    assert len(erst) == 1, f"Fixtur-Schutz: erster Lauf ohne Alarm-Pruef-Trip ({sorted(erst)})"
    gr221_vorher = copy.deepcopy(_daten(server)["trips"][GR221_ID])
    muenster_vorher = _muensterland(server)
    trip_ids_vorher = set(_daten(server)["trips"])

    spaeter = TAG + timedelta(days=5)
    assert _lauf_am(mod, server, env, spaeter) == 0

    zweit = _alarm_trips(server)
    assert set(zweit) == set(erst), f"AC-10: Duplikat/anderer Trip statt Auffrischen: {sorted(zweit)}"
    assert set(_daten(server)["trips"]) == trip_ids_vorher, "AC-10: Trip-Bestand hat sich veraendert"
    assert _tage(next(iter(zweit.values()))) == [spaeter.isoformat(), (spaeter + timedelta(days=1)).isoformat()], (
        f"AC-10: Etappen nicht auf das neue Laufdatum aufgefrischt: {_tage(next(iter(zweit.values())))}"
    )
    assert _daten(server)["trips"][GR221_ID] == gr221_vorher, "AC-10: Trip gz2967-gr221-mallorca veraendert"
    assert _muensterland(server) == muenster_vorher, "AC-10: Preset Münsterland veraendert"


def _alarm_lauf(trip) -> tuple[bool, list]:
    """Echte Alarm-Entscheidung der Produktion (``TripAlertService.
    check_and_send_alerts``) mit einer starken Boeen-Verschaerfung 5 -> 90 km/h;
    Zustellung ueber die ``mail_sink``-Naht statt SMTP."""
    from services.trip_alert import TripAlertService
    from tests.helpers.alert_log_fixtures import settings_email_only, weather

    mails: list = []
    gesendet = TripAlertService(
        settings=settings_email_only(), user_id=f"tdd-2244-seed-{TAG.isoformat()}",
        mail_sink=lambda subject, body: mails.append((subject, body)),
    ).check_and_send_alerts(
        trip, [weather(1, gust_max_kmh=5.0)], fresh_weather=[weather(1, gust_max_kmh=90.0)],
    )
    return gesendet, mails


def test_ac10_f001_seed_alarm_trip_ist_fuer_den_echten_alarmlauf_alarmfaehig(fake):  # noqa: F811 -- pytest-Fixture
    """AC-10 / F001: GIVEN der vom Seed angelegte Alarm-Pruef-Trip (so, wie der
    Go-Store ihn haelt, ueber den Produktions-Parser geladen) / WHEN die echte
    Alarm-Entscheidung eine starke Verschaerfung sieht / THEN wird ein Alarm
    zugestellt -- der Trip hat KEINE andere Alarmquelle (keine Regeln, kein
    Preset, keine Stufen), seine Alarmfaehigkeit haengt also allein an dem,
    was der Seed schreibt. Gegenprobe: derselbe Trip mit abgeschaltetem
    ``alert_on_changes`` alarmiert nicht (der Test misst die Seed-Einstellung)."""
    from app.loader import load_trip_from_dict
    from tests.helpers.briefing_zeiten import briefing_zeiten_fuer_trip

    mod = _modul()
    server, env = fake
    assert _lauf_am(mod, server, env, TAG) == 0
    alarm = _alarm_trips(server)
    assert len(alarm) == 1, f"Fixtur-Schutz: genau ein Alarm-Pruef-Trip erwartet, {sorted(alarm)}"
    trip = load_trip_from_dict(copy.deepcopy(next(iter(alarm.values()))))
    # Vorbedingung, keine Zusicherung: Briefing-Zeiten ausserhalb des
    # 60-Minuten-Vorlaufs (#1594), sonst haengt das Ergebnis an der Wanduhr.
    trip.report_config.morning_time, trip.report_config.evening_time = briefing_zeiten_fuer_trip(trip)

    gesendet, mails = _alarm_lauf(trip)

    assert gesendet and mails, (
        "AC-10 / F001: der Seed-Alarm-Trip muss fuer den echten Abweichungs-Alarm "
        f"alarmfaehig sein (report_config={trip.report_config})"
    )

    gegenprobe = copy.deepcopy(trip)
    gegenprobe.report_config.alert_on_changes = False
    assert _alarm_lauf(gegenprobe) == (False, []), (
        "Fixtur-Schutz: ohne alert_on_changes darf der Trip nicht alarmieren -- "
        "sonst misst dieser Test nicht die Seed-Einstellung"
    )
