"""TDD RED — Issue #3481: Vergleichsbasis je Kanal auch an Tagen mit Briefing.

SPEC: ``docs/specs/modules/fix_3481_trip_kanal_basis_briefing_tag.md``
(AC-1 .. AC-9, Zwei-Nutzer-Isolation; AC-10 = Bestandstests).

Gepruefte Zusicherung in einem Satz: liegt fuer heute ein DATIERTER
Briefing-Anker vor, ist die Vergleichsbasis des Abweichungs-Alarms je Kanal
der neueste gueltige Stand aus Briefing und Kanal-Merker (Merker nur, wenn
strikt juenger), und der EINE gemeinsame Lauf vergleicht gegen den AELTESTEN
dieser Kanal-Staende. Heute steigt ``_get_cached_weather()`` bei einem
datierten Anker sofort mit ``return dated`` aus und liest den Merker nie.

Test-Politik (kein Mock-Theater): echte ``WeatherSnapshotService``-Dateien in
der pytest-isolierten ``get_data_dir()``-Basis (#1133), echter
``_get_cached_weather()``-Pfad. Welcher Stand gewaehlt wurde, verraten
unverwechselbare Boeen-Werte (``aggregated.gust_max_kmh``) UND das
``fetched_at`` des Rueckgabewerts (daraus entsteht die Footer-Referenzzeit
``reference_at``). Die Schreibzeit (``snapshot_at``) der Dateien wird nach dem
Speichern relativ zur Wanduhr umgeschrieben — reine Testdaten-Manipulation der
Persistenz (Vorbild ``test_alert_channel_anchor_ceiling_fallback.py``), weil
``_kanal_anker_kandidat`` das Alter gegen ``datetime.now`` misst.

Der Wirkungstest zu AC-1 laeuft durch den echten Produktivpfad
``check_all_trips()``; ersetzt wird nur der Provider-Abruf durch eine echte,
netzfreie Implementierung der Abruf-Naht (Haus-Muster aus
``test_alert_channel_anchor_shared_comparison.py``).

Pfadregel #1409: alle Pfade ueber ``app.loader``, nie ein fester Hauptrepo-Pfad.
"""
from __future__ import annotations

import dataclasses
import json
import uuid
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import pytest

from tests.helpers.alert_log_fixtures import (
    gust_alert_trip,
    read_log,
    settings_email_only,
    weather,
)

# Unverwechselbare Boeen-Werte: sie sagen, WELCHER Stand gewaehlt wurde.
BRIEFING_BOE = 11.0
EMAIL_MERKER_BOE = 22.0
SMS_MERKER_BOE = 33.0
FREMDER_MERKER_BOE = 44.0


# ═══════════════════════════════ Hilfen ══════════════════════════════════════


def _nutzer(prefix: str) -> str:
    return f"tdd-3481-{prefix}-{uuid.uuid4().hex[:6]}"


def _wetter(gust_kmh: float, segment=None):
    daten = dataclasses.replace(
        weather(1, gust_max_kmh=gust_kmh), fetched_at=datetime.now(timezone.utc),
    )
    return dataclasses.replace(daten, segment=segment) if segment is not None else daten


def _ortstag(trip) -> date:
    """Der Tag, den der Alarm-Pfad selbst benutzt (``trip_local_today``)."""
    from services.trip_day import trip_local_today

    return trip_local_today(trip, datetime.now(timezone.utc))


def _jetzt_minus(alter: timedelta) -> datetime:
    # Auf ganze Sekunden, damit der Vergleich ueber isoformat stabil bleibt.
    return (datetime.now(timezone.utc) - alter).replace(microsecond=0)


def _snapshots_dir(user_id: str) -> Path:
    from app.loader import get_snapshots_dir

    return get_snapshots_dir(user_id)


def _setze_schreibzeit(pfad: Path, zeitpunkt: datetime) -> None:
    assert pfad.exists(), (
        f"Fixtur-Schutz: {pfad.name!r} muss existieren, sonst misst der Test nichts."
    )
    daten = json.loads(pfad.read_text())
    daten["snapshot_at"] = zeitpunkt.isoformat()
    pfad.write_text(json.dumps(daten, indent=2))


def _briefing_anker(user_id: str, trip_id: str, tag: date, zeitpunkt: datetime,
                    boe: float = BRIEFING_BOE) -> None:
    """DATIERTER Briefing-Anker von ``tag`` mit Schreibzeit ``zeitpunkt``."""
    from services.weather_snapshot import WeatherSnapshotService

    WeatherSnapshotService(user_id=user_id).save_dated(trip_id, tag, [_wetter(boe)])
    _setze_schreibzeit(
        _snapshots_dir(user_id) / f"{trip_id}_{tag.isoformat()}.json", zeitpunkt,
    )


def _merker(user_id: str, trip_id: str, tag: date, channel: str, boe: float,
            zeitpunkt: datetime) -> None:
    """Kanalscharfer Alarm-Merker mit ``target_date = tag`` und Schreibzeit
    ``zeitpunkt``."""
    from services.weather_snapshot import WeatherSnapshotService

    WeatherSnapshotService(user_id=user_id).save_alarm_anchor(
        trip_id, tag, [_wetter(boe)], channel=channel,
    )
    _setze_schreibzeit(
        _snapshots_dir(user_id) / f"{trip_id}_alarm_anchor_{channel}.json", zeitpunkt,
    )


def _sms_kanal_freischalten(user_id: str) -> None:
    """SMS haengt am Nutzerlevel — ohne ``tier >= standard`` fiele der Kanal
    aus ``_effective_alert_channels()`` heraus."""
    from app.loader import get_data_dir

    verzeichnis = get_data_dir(user_id)
    verzeichnis.mkdir(parents=True, exist_ok=True)
    (verzeichnis / "user.json").write_text(
        json.dumps({"id": user_id, "tier": "premium"}), encoding="utf-8",
    )


def _dienst(user_id: str):
    from services.trip_alert import TripAlertService

    return TripAlertService(settings=settings_email_only(), user_id=user_id)


def _basis(user_id: str, trip, *, tagesgleich: bool = True, nur_lesen: bool = False):
    """Die Vergleichsbasis, die ``check_all_trips()`` als ``cached`` an
    ``check_and_send_alerts()`` reicht (Pruefort = Wirkort)."""
    return _dienst(user_id)._get_cached_weather(
        trip, tagesgleicher_anker_noetig=tagesgleich, nur_lesen=nur_lesen,
    )


def _nur_email_trip(trip_id: str):
    return gust_alert_trip(trip_id, alert_channels={"email": True})


def _email_sms_trip(user_id: str, trip_id: str):
    _sms_kanal_freischalten(user_id)
    trip = gust_alert_trip(trip_id, alert_channels={"email": True, "sms": True})
    kanaele = _dienst(user_id)._effective_alert_channels(trip)
    assert kanaele == {"email", "sms"}, (
        f"Fixtur-Schutz: es muessen ZWEI Alarmkanaele vorliegen, erhalten {kanaele!r}."
    )
    return trip


def _stand(basis) -> tuple[float, datetime]:
    assert basis, "Es liegt ein gueltiger datierter Briefing-Anker vor — Basis darf nicht leer sein."
    fetched = basis[0].fetched_at
    if fetched.tzinfo is None:
        fetched = fetched.replace(tzinfo=timezone.utc)
    return basis[0].aggregated.gust_max_kmh, fetched


def _verzeichnis_abbild(pfad: Path) -> dict:
    if not pfad.exists():
        return {}
    return {
        p.name: (p.stat().st_mtime_ns, p.read_bytes())
        for p in sorted(pfad.iterdir()) if p.is_file()
    }


# ═════════════════════════════════ AC-1 ══════════════════════════════════════


def test_ac1_juengerer_gueltiger_merker_des_einzigen_kanals_ist_die_basis():
    """AC-1 (Auswahl).

    GIVEN ein datierter Briefing-Anker von heute (vor 3 h) und ein juengerer,
          gueltiger Merker (heute, vor 1 h) des einzigen Kanals ``email``.
    WHEN  der Trip-Alarm seine Vergleichsbasis bestimmt.
    THEN  ist die Basis der Merker; ihr ``fetched_at`` (Quelle der
          Footer-Referenzzeit) ist die Merker-Zeit.

    HEUTE ROT: ``return dated`` — der Merker wird an Briefing-Tagen nie gelesen.
    """
    user_id, trip_id = _nutzer("ac1"), "trip-3481-ac1"
    trip = _nur_email_trip(trip_id)
    heute = _ortstag(trip)
    briefing_at = _jetzt_minus(timedelta(hours=3))
    merker_at = _jetzt_minus(timedelta(hours=1))
    _briefing_anker(user_id, trip_id, heute, briefing_at)
    _merker(user_id, trip_id, heute, "email", EMAIL_MERKER_BOE, merker_at)

    boe, fetched = _stand(_basis(user_id, trip))

    assert boe == pytest.approx(EMAIL_MERKER_BOE), (
        f"AC-1: Basis muss der juengere E-Mail-Merker ({EMAIL_MERKER_BOE} km/h) "
        f"sein, erhalten {boe} km/h — {BRIEFING_BOE} hiesse: der datierte "
        "Briefing-Anker wird ohne Blick auf den Kanal-Merker zurueckgegeben."
    )
    assert fetched == merker_at, (
        f"AC-1: Referenzzeit muss die Merker-Zeit {merker_at.isoformat()} sein, "
        f"erhalten {fetched.isoformat()} (Briefing waere {briefing_at.isoformat()})."
    )


def test_ac1_wirkung_alarm_footer_referenzzeit_ist_die_merker_zeit(monkeypatch):
    """AC-1 (Wirkung am Produktivpfad).

    GIVEN wie oben (Briefing vor 3 h 10 min, E-Mail-Merker vor 1 h 20 min),
          frische Vorhersage 50 km/h — gegen beide Staende ein meldepflichtiges
          Delta, der Alarm geht also in jedem Fall raus.
    WHEN  ``check_all_trips()`` laeuft.
    THEN  traegt der Protokolleintrag als ``reference_at`` die Merker-Zeit
          (dieselbe Groesse, die der Footer anzeigt) und die Mail zeigt die
          Merker-Uhrzeit.
    """
    import services.segment_weather as sw_mod
    from app.loader import save_trip
    from utils.timezone import format_reference_at, tz_for_coords

    user_id, trip_id = _nutzer("ac1w"), "trip-3481-ac1w"
    trip = _nur_email_trip(trip_id)
    save_trip(trip, user_id=user_id)
    heute = _ortstag(trip)
    briefing_at = _jetzt_minus(timedelta(hours=3, minutes=10))
    merker_at = _jetzt_minus(timedelta(hours=1, minutes=20))
    _briefing_anker(user_id, trip_id, heute, briefing_at, boe=10.0)
    _merker(user_id, trip_id, heute, "email", 15.0, merker_at)

    class _FesteWetterquelle:
        """Echte, netzfreie Implementierung der Abruf-Naht."""

        def __init__(self, provider=None) -> None:
            self._provider = provider

        def fetch_segment_weather(self, segment, **kwargs):
            return _wetter(50.0, segment=segment)

    monkeypatch.setattr(sw_mod, "SegmentWeatherService", _FesteWetterquelle)

    mails: list = []
    from services.trip_alert import TripAlertService

    ergebnis = TripAlertService(
        settings=settings_email_only(), user_id=user_id,
        mail_sink=lambda subject, body: mails.append(body),
    ).check_all_trips()

    assert ergebnis.alerts_sent == 1 and mails, (
        f"Fixtur-Schutz: Δ ≥ 35 km/h gegen jede Basis, ein Alarm muss rausgehen "
        f"(alerts_sent={ergebnis.alerts_sent}, mails={len(mails)})."
    )
    eintraege = [e for e in read_log(user_id)["entries"] if e.get("reference_at")]
    assert eintraege, "Fixtur-Schutz: der Alarm muss mit reference_at protokolliert sein."
    referenz = datetime.fromisoformat(eintraege[-1]["reference_at"])
    assert referenz == merker_at, (
        f"AC-1: die Footer-Referenzzeit muss die Merker-Zeit {merker_at.isoformat()} "
        f"sein, protokolliert {referenz.isoformat()} — "
        f"{briefing_at.isoformat()} hiesse: verglichen wurde gegen das Briefing, "
        "obwohl der Empfaenger danach schon einen Alarm bekam."
    )
    tz = tz_for_coords(trip.stages[0].waypoints[0].lat, trip.stages[0].waypoints[0].lon)
    erwartet = format_reference_at(merker_at, tz)
    assert any(erwartet in body for body in mails), (
        f"AC-1: die Alarm-Mail muss die Merker-Uhrzeit {erwartet!r} als Referenz zeigen."
    )


# ═════════════════════════════════ AC-2 ══════════════════════════════════════


def test_ac2_zwei_kanaele_einer_ohne_merker_vergleicht_gegen_briefing():
    """AC-2: E-Mail hat einen juengeren Merker, SMS keinen — der aelteste
    Kanal-Stand ist das Briefing (sonst verpasst SMS eine Aenderung).
    Mutation „juengste statt aelteste Basis" macht diesen Test rot."""
    user_id, trip_id = _nutzer("ac2"), "trip-3481-ac2"
    trip = _email_sms_trip(user_id, trip_id)
    heute = _ortstag(trip)
    briefing_at = _jetzt_minus(timedelta(hours=3))
    _briefing_anker(user_id, trip_id, heute, briefing_at)
    _merker(user_id, trip_id, heute, "email", EMAIL_MERKER_BOE, _jetzt_minus(timedelta(hours=1)))

    boe, fetched = _stand(_basis(user_id, trip))

    assert boe == pytest.approx(BRIEFING_BOE), (
        f"AC-2: der SMS-Kanal kennt nur das Briefing ({BRIEFING_BOE} km/h); "
        f"erhalten {boe} km/h — {EMAIL_MERKER_BOE} hiesse: der juengste statt "
        "der aelteste Kanal-Stand gewinnt."
    )
    assert fetched == briefing_at


# ═════════════════════════════════ AC-3 ══════════════════════════════════════


def test_ac3_zwei_merker_beide_juenger_als_briefing_der_aeltere_gilt():
    """AC-3: Briefing vor 3 h, SMS-Merker vor 2 h, E-Mail-Merker vor 1 h —
    Basis ist der SMS-Merker (aeltester Kanal-Stand).

    HEUTE ROT: ``return dated`` liefert das Briefing."""
    user_id, trip_id = _nutzer("ac3"), "trip-3481-ac3"
    trip = _email_sms_trip(user_id, trip_id)
    heute = _ortstag(trip)
    _briefing_anker(user_id, trip_id, heute, _jetzt_minus(timedelta(hours=3)))
    sms_at = _jetzt_minus(timedelta(hours=2))
    _merker(user_id, trip_id, heute, "sms", SMS_MERKER_BOE, sms_at)
    _merker(user_id, trip_id, heute, "email", EMAIL_MERKER_BOE, _jetzt_minus(timedelta(hours=1)))

    boe, fetched = _stand(_basis(user_id, trip))

    assert boe == pytest.approx(SMS_MERKER_BOE), (
        f"AC-3: erwartet der aeltere der beiden Merker (SMS, {SMS_MERKER_BOE} km/h), "
        f"erhalten {boe} km/h — {BRIEFING_BOE} hiesse: Merker an Briefing-Tagen "
        f"ignoriert; {EMAIL_MERKER_BOE} hiesse: juengster statt aeltester Stand."
    )
    assert fetched == sms_at


# ═════════════════════════════════ AC-4 ══════════════════════════════════════


def test_ac4_merker_aelter_als_briefing_briefing_gilt():
    """AC-4 (Nacht-Alarm vor dem Morgen-Briefing): Merker vor 2 h, Briefing
    vor 1 h — das Briefing gilt."""
    user_id, trip_id = _nutzer("ac4a"), "trip-3481-ac4a"
    trip = _nur_email_trip(trip_id)
    heute = _ortstag(trip)
    briefing_at = _jetzt_minus(timedelta(hours=1))
    _briefing_anker(user_id, trip_id, heute, briefing_at)
    _merker(user_id, trip_id, heute, "email", EMAIL_MERKER_BOE, _jetzt_minus(timedelta(hours=2)))

    boe, fetched = _stand(_basis(user_id, trip))

    assert boe == pytest.approx(BRIEFING_BOE), (
        f"AC-4: ein Merker aelter als das Briefing darf nicht gewinnen, erhalten {boe} km/h."
    )
    assert fetched == briefing_at


def test_ac4_gleichstand_der_zeitstempel_briefing_gilt():
    """AC-4 (Gleichstand): Merker und Briefing tragen denselben Zeitstempel —
    das Briefing gewinnt. Mutation ``>=`` statt ``>`` macht diesen Test rot."""
    user_id, trip_id = _nutzer("ac4b"), "trip-3481-ac4b"
    trip = _nur_email_trip(trip_id)
    heute = _ortstag(trip)
    gleich = _jetzt_minus(timedelta(hours=1))
    _briefing_anker(user_id, trip_id, heute, gleich)
    _merker(user_id, trip_id, heute, "email", EMAIL_MERKER_BOE, gleich)

    boe, fetched = _stand(_basis(user_id, trip))

    assert boe == pytest.approx(BRIEFING_BOE), (
        f"AC-4: bei Gleichstand gilt das Briefing ({BRIEFING_BOE} km/h), erhalten {boe} km/h."
    )
    assert fetched == gleich


# ═════════════════════════════════ AC-5 ══════════════════════════════════════


def test_ac5_merker_aelter_als_vier_stunden_wird_ignoriert():
    """AC-5: Briefing vor 6 h, Merker vor 5 h (juenger als das Briefing, aber
    ueber der 4-h-Grenze) — der Merker ist ungueltig, das Briefing gilt.
    Mutation „Merker ohne Gueltigkeitspruefung" macht diesen Test rot."""
    user_id, trip_id = _nutzer("ac5a"), "trip-3481-ac5a"
    trip = _nur_email_trip(trip_id)
    heute = _ortstag(trip)
    briefing_at = _jetzt_minus(timedelta(hours=6))
    _briefing_anker(user_id, trip_id, heute, briefing_at)
    _merker(user_id, trip_id, heute, "email", EMAIL_MERKER_BOE, _jetzt_minus(timedelta(hours=5)))

    boe, fetched = _stand(_basis(user_id, trip))

    assert boe == pytest.approx(BRIEFING_BOE), (
        f"AC-5: ein Merker ueber 4 h Alter ist ungueltig, erhalten {boe} km/h."
    )
    assert fetched == briefing_at


def test_ac5_merker_mit_gestrigem_target_date_wird_ignoriert():
    """AC-5: Briefing vor 3 h, Merker vor 1 h, aber ``target_date = gestern``
    — der Merker ist ungueltig, das Briefing gilt."""
    user_id, trip_id = _nutzer("ac5b"), "trip-3481-ac5b"
    trip = _nur_email_trip(trip_id)
    heute = _ortstag(trip)
    briefing_at = _jetzt_minus(timedelta(hours=3))
    _briefing_anker(user_id, trip_id, heute, briefing_at)
    _merker(user_id, trip_id, heute - timedelta(days=1), "email", EMAIL_MERKER_BOE,
            _jetzt_minus(timedelta(hours=1)))

    boe, fetched = _stand(_basis(user_id, trip))

    assert boe == pytest.approx(BRIEFING_BOE), (
        f"AC-5: ein Merker vom falschen Tag ist ungueltig, erhalten {boe} km/h."
    )
    assert fetched == briefing_at


# ═════════════════════════════════ AC-6 ══════════════════════════════════════


def test_ac6_merker_eines_anderen_kanals_fliesst_nicht_in_die_sms_basis():
    """AC-6: Merker nur fuer E-Mail (juenger als Briefing), zweiter Kanal SMS
    ohne eigenen Merker — der SMS-Anteil ist das Briefing, also ist die
    gemeinsame Basis das Briefing. Mutation „Rueckfall auf anderen Kanal"
    liefert den E-Mail-Merker und macht diesen Test rot."""
    user_id, trip_id = _nutzer("ac6"), "trip-3481-ac6"
    trip = _email_sms_trip(user_id, trip_id)
    heute = _ortstag(trip)
    briefing_at = _jetzt_minus(timedelta(hours=3))
    _briefing_anker(user_id, trip_id, heute, briefing_at)
    _merker(user_id, trip_id, heute, "email", EMAIL_MERKER_BOE, _jetzt_minus(timedelta(hours=2)))
    assert not (_snapshots_dir(user_id) / f"{trip_id}_alarm_anchor_sms.json").exists()

    boe, fetched = _stand(_basis(user_id, trip))

    assert boe == pytest.approx(BRIEFING_BOE), (
        f"AC-6: der SMS-Kanal hat keinen Merker, seine Basis ist das Briefing "
        f"({BRIEFING_BOE} km/h); erhalten {boe} km/h — der E-Mail-Merker darf "
        "nicht in die SMS-Basis einfliessen."
    )
    assert fetched == briefing_at


def test_ac6_merker_eines_nicht_konfigurierten_kanals_zaehlt_nicht():
    """AC-6 (Kontamination): einziger Kanal ``email`` ohne Merker; ein
    frischer Merker des NICHT konfigurierten Kanals ``telegram`` liegt vor —
    er zaehlt nicht, das Briefing gilt."""
    user_id, trip_id = _nutzer("ac6b"), "trip-3481-ac6b"
    trip = _nur_email_trip(trip_id)
    heute = _ortstag(trip)
    briefing_at = _jetzt_minus(timedelta(hours=3))
    _briefing_anker(user_id, trip_id, heute, briefing_at)
    _merker(user_id, trip_id, heute, "telegram", FREMDER_MERKER_BOE,
            _jetzt_minus(timedelta(hours=1)))

    boe, fetched = _stand(_basis(user_id, trip))

    assert boe == pytest.approx(BRIEFING_BOE), (
        f"AC-6: der Merker eines fremden Kanals ({FREMDER_MERKER_BOE} km/h) darf "
        f"die Basis nicht stellen, erhalten {boe} km/h."
    )
    assert fetched == briefing_at


# ═════════════════════════════════ AC-7 ══════════════════════════════════════


def test_ac7_amtliche_warnungen_behalten_den_datierten_briefing_anker():
    """AC-7: ``tagesgleicher_anker_noetig=False`` mit juengerem Merker —
    Ergebnis bleibt der datierte Briefing-Anker."""
    user_id, trip_id = _nutzer("ac7"), "trip-3481-ac7"
    trip = _nur_email_trip(trip_id)
    heute = _ortstag(trip)
    briefing_at = _jetzt_minus(timedelta(hours=3))
    _briefing_anker(user_id, trip_id, heute, briefing_at)
    _merker(user_id, trip_id, heute, "email", EMAIL_MERKER_BOE, _jetzt_minus(timedelta(hours=1)))

    boe, fetched = _stand(_basis(user_id, trip, tagesgleich=False))

    assert boe == pytest.approx(BRIEFING_BOE), (
        f"AC-7: fuer amtliche Warnungen bleibt der datierte Anker die Basis, "
        f"erhalten {boe} km/h."
    )
    assert fetched == briefing_at


# ═════════════════════════════════ AC-8 ══════════════════════════════════════


def test_ac8_ohne_datierten_anker_bleibt_die_bisherige_kette():
    """AC-8: kein datierter Anker, nur ein undatierter, briefing-gestuetzter
    Anker von heute plus ein gueltiger E-Mail-Merker — wie bisher gilt der
    Merker (rollierender Anker vor undatiertem Rueckfall)."""
    from services.weather_snapshot import WeatherSnapshotService

    user_id, trip_id = _nutzer("ac8"), "trip-3481-ac8"
    trip = _nur_email_trip(trip_id)
    heute = _ortstag(trip)
    WeatherSnapshotService(user_id=user_id).save(trip_id, [_wetter(BRIEFING_BOE)], heute)
    merker_at = _jetzt_minus(timedelta(hours=1))
    _merker(user_id, trip_id, heute, "email", EMAIL_MERKER_BOE, merker_at)
    assert not (_snapshots_dir(user_id) / f"{trip_id}_{heute.isoformat()}.json").exists()

    boe, fetched = _stand(_basis(user_id, trip))

    assert boe == pytest.approx(EMAIL_MERKER_BOE), (
        f"AC-8: ohne datierten Anker gilt die bisherige Kette (gueltiger Merker), "
        f"erhalten {boe} km/h."
    )
    assert fetched == merker_at


# ═════════════════════════════════ AC-9 ══════════════════════════════════════


def test_ac9_vorschau_liefert_dieselbe_basis_und_schreibt_nichts():
    """AC-9: Alarm-Vorschau (``nur_lesen=True`` ueber
    ``trip_preview_series``) und Alarmlauf bestimmen bei gleichem Dateizustand
    dieselbe Basis (den juengeren Merker), und der Snapshot-Ordner bleibt
    unveraendert (Dateien, Inhalte, Dateizeiten)."""
    from services.alert_preview_hours import trip_preview_series

    user_id, trip_id = _nutzer("ac9"), "trip-3481-ac9"
    trip = _nur_email_trip(trip_id)
    heute = _ortstag(trip)
    _briefing_anker(user_id, trip_id, heute, _jetzt_minus(timedelta(hours=3)))
    merker_at = _jetzt_minus(timedelta(hours=1))
    _merker(user_id, trip_id, heute, "email", EMAIL_MERKER_BOE, merker_at)

    vorher = _verzeichnis_abbild(_snapshots_dir(user_id))
    alarm = _stand(_basis(user_id, trip))
    lesend = _stand(_basis(user_id, trip, nur_lesen=True))
    vorschau_anker, _frisch = trip_preview_series(
        trip, user_id=user_id, now_utc=datetime.now(timezone.utc),
        # Netzfreie Abruf-Naht der Vorschau (Funktionsparameter): frische
        # Reihe mit Zeitreihe, sonst verwirft die Vorschau alles.
        fetch=lambda anker: [_wetter(50.0, segment=a.segment) for a in anker],
    )
    nachher = _verzeichnis_abbild(_snapshots_dir(user_id))

    assert nachher == vorher, (
        "AC-9: die Basis-Aufloesung muss rein lesend sein — der Snapshot-Ordner "
        f"hat sich veraendert ({sorted(set(nachher) ^ set(vorher)) or 'Inhalt/Zeit'})."
    )
    assert lesend == alarm, (
        f"AC-9: Vorschau-Basis {lesend} muss gleich der Alarm-Basis {alarm} sein."
    )
    assert _stand(vorschau_anker) == alarm, (
        "AC-9: trip_preview_series muss dieselbe Basis wie der Alarm liefern."
    )
    assert alarm == (pytest.approx(EMAIL_MERKER_BOE), merker_at), (
        f"AC-9: beide muessen den juengeren Merker liefern, erhalten {alarm}."
    )


# ═══════════════════════════ Zwei-Nutzer-Isolation ═══════════════════════════


def test_zwei_nutzer_merker_des_einen_beeinflusst_den_anderen_nicht():
    """Mandantentrennung: Nutzer A hat Briefing + juengeren Merker, Nutzer B
    mit gleicher Trip-ID nur ein Briefing. A bekommt seinen Merker, B sein
    eigenes Briefing — nie den Merker von A."""
    user_a, user_b = _nutzer("iso-a"), _nutzer("iso-b")
    trip_id = "trip-3481-iso"
    trip = _nur_email_trip(trip_id)
    heute = _ortstag(trip)
    briefing_b_at = _jetzt_minus(timedelta(hours=3))
    _briefing_anker(user_a, trip_id, heute, _jetzt_minus(timedelta(hours=3)))
    merker_a_at = _jetzt_minus(timedelta(hours=1))
    _merker(user_a, trip_id, heute, "email", EMAIL_MERKER_BOE, merker_a_at)
    _briefing_anker(user_b, trip_id, heute, briefing_b_at, boe=55.0)

    boe_b, fetched_b = _stand(_basis(user_b, trip))
    assert boe_b == pytest.approx(55.0), (
        f"Isolation: Nutzer B muss sein eigenes Briefing (55 km/h) bekommen, "
        f"erhalten {boe_b} km/h."
    )
    assert fetched_b == briefing_b_at

    boe_a, fetched_a = _stand(_basis(user_a, trip))
    assert boe_a == pytest.approx(EMAIL_MERKER_BOE), (
        f"Nutzer A muss seinen juengeren Merker bekommen, erhalten {boe_a} km/h."
    )
    assert fetched_a == merker_a_at


# ═══════════════════════ Randfaelle der Briefing-Basis ═══════════════════════


def test_naiver_briefing_zeitstempel_wird_als_utc_gelesen_merker_gilt():
    """Adversary F001: ein datierter Briefing-Anker mit NAIVEM ``snapshot_at``
    (ohne Offset, in UTC gemeint — Alt-Datei) plus juengerer, gueltiger
    E-Mail-Merker. Die Basis ist der Merker; der Vergleich naiv-gegen-aware
    darf den Alarm nicht verstummen lassen (Basis ``None``)."""
    from services.weather_snapshot import WeatherSnapshotService

    user_id, trip_id = _nutzer("naiv"), "trip-3481-naiv"
    trip = _nur_email_trip(trip_id)
    heute = _ortstag(trip)
    briefing_at = _jetzt_minus(timedelta(hours=3))
    merker_at = _jetzt_minus(timedelta(hours=1))
    _briefing_anker(user_id, trip_id, heute, briefing_at)
    pfad = _snapshots_dir(user_id) / f"{trip_id}_{heute.isoformat()}.json"
    daten = json.loads(pfad.read_text())
    daten["snapshot_at"] = briefing_at.replace(tzinfo=None).isoformat()
    pfad.write_text(json.dumps(daten, indent=2))
    _merker(user_id, trip_id, heute, "email", EMAIL_MERKER_BOE, merker_at)
    geladen = WeatherSnapshotService(user_id=user_id).load_dated(trip_id, heute)
    assert geladen and geladen[0].fetched_at.tzinfo is None, (
        "Fixtur-Schutz: der Briefing-Anker muss einen NAIVEN Zeitstempel tragen."
    )

    basis = _basis(user_id, trip)

    assert basis is not None, (
        "F001: ein naiver Briefing-Zeitstempel darf die Vergleichsbasis nicht "
        "verschwinden lassen (naiv-gegen-aware-Vergleich bricht ab)."
    )
    boe, fetched = _stand(basis)
    assert boe == pytest.approx(EMAIL_MERKER_BOE), (
        f"F001: naiv = UTC, der Merker ist juenger — erwartet {EMAIL_MERKER_BOE} km/h, "
        f"erhalten {boe} km/h."
    )
    assert fetched == merker_at


def test_leere_kanalliste_mit_briefing_anker_basis_ist_das_briefing():
    """Adversary F002: der Trip hat einen expliziten Kanal-Override, der
    keinen Kanal einschaltet (``alert_channels={"email": False}``) — die rohe
    Kanalliste ist leer. Mit datiertem Briefing-Anker bleibt die Basis das
    Briefing, nicht ``None``."""
    user_id, trip_id = _nutzer("leer"), "trip-3481-leer"
    trip = gust_alert_trip(trip_id, alert_channels={"email": False})
    kanaele = _dienst(user_id)._effective_alert_channels(trip)
    assert kanaele == set(), (
        f"Fixtur-Schutz: die rohe Kanalliste muss leer sein, erhalten {kanaele!r}."
    )
    heute = _ortstag(trip)
    briefing_at = _jetzt_minus(timedelta(hours=3))
    _briefing_anker(user_id, trip_id, heute, briefing_at)

    basis = _basis(user_id, trip)

    assert basis is not None, (
        "F002: ohne Kanaele muss die Basis das Briefing sein, nicht None."
    )
    boe, fetched = _stand(basis)
    assert boe == pytest.approx(BRIEFING_BOE)
    assert fetched == briefing_at
