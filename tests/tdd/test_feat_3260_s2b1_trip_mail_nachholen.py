"""TDD RED -- #3260 S2b1: Trip-Briefing holt eine gescheiterte Mail nach (PO Variante C).

SPEC: docs/specs/modules/feat_3260_s2b1_trip_mail_nachholen.md (AC-1..AC-10); loest
``fix_1662_versandfehler_nachliefern`` AC-8 ab. RED heute: kein Vermerk bei Teilerfolg,
``email`` fehlt in ``failed_channels``, der Nachholer kennt kein Kanal-Feld (alle Kanaele,
voller Erfolgsweg). Kein Mock-Theater: echte Ausgangsklassen, nur ``send`` am
Transportrand ersetzt; Fixture-Wetter-Scheduler; Einstieg ``_send_trip_report_outcome``
(geplant) und ``TripDispatchStrategy.pre_pass``; echter Zustand im Nutzerverzeichnis.
"""
from __future__ import annotations

import json
import uuid
from datetime import datetime, timedelta, timezone

import pytest

from app.config import Settings
from app.loader import get_data_dir, save_trip
from app.models import TripReportConfig
from tests.helpers.arrival_window_fixtures import stage_date
from tests.helpers.briefing_zeiten import briefing_zeiten_fuer_trip
from tests.helpers.ortstag import ortstag
from tests.helpers.sms_empfaenger import mit_profil_kanaele, profil_rueckadresse
from tests.tdd.test_briefing_anchor_survives_dispatch_failure import (
    LAT,
    LON,
    _DUMMY_EMAIL_FIELDS,
    _SMS_TELEGRAM_FIELDS,
    _briefing_log_channels,
    _data,
    _fixture_scheduler,
    _memory,
    _pending_markers,
    _snapshots,
    _zeitpunkt_ortsstunde,
)
from tests.tdd.test_briefing_anchor_survives_dispatch_failure import _trip as _basis_trip

MAIL_FEHLER = "Mail-Gateway nicht erreichbar (simulierter Ausfall #3260 S2b1)"
KANAELE = ("email", "telegram", "sms", "premium_sms")
KEIN_ANDERER = {"telegram": 0, "sms": 0, "premium_sms": 0}


class _Ausgang:
    """``gesendet``/``versuche`` je Kanal; Kanaele in ``stoerung`` werfen."""

    def __init__(self) -> None:
        self.stoerung: set[str] = set()
        self.leeren()

    def leeren(self) -> None:
        self.gesendet: dict[str, list] = {k: [] for k in KANAELE}
        self.versuche: dict[str, int] = {k: 0 for k in KANAELE}

    def transport(self, kanal: str, inhalt: dict) -> None:
        self.versuche[kanal] += 1
        if kanal in self.stoerung:
            raise RuntimeError(MAIL_FEHLER if kanal == "email"
                               else f"{kanal}-Gateway nicht erreichbar (simulierter Ausfall)")
        self.gesendet[kanal].append(inhalt)


@pytest.fixture
def aus(monkeypatch) -> _Ausgang:
    import services.notification_service as ns
    from output.channels.email import EmailOutput

    a = _Ausgang()

    def _mail_send(self, subject=None, body=None, *args, **kwargs):
        a.transport("email", {"subject": subject, "body": body,
                              "plain": kwargs.get("plain_text_body")})

    class _Sms(ns.SMSOutput):
        def send(self, subject: str, body: str) -> None:
            a.transport("sms", {"body": body})

    class _Premium(ns.PremiumSmsOutput):
        def send(self, subject: str, body: str) -> None:
            a.transport("premium_sms", {"body": body})

    class _Telegram(ns.TelegramOutput):
        def send(self, subject, body, reply_markup=None, *, parse_mode=None,
                 suppress_subject_line=False):
            a.transport("telegram", {"body": body})
            return 4711

    monkeypatch.setattr(EmailOutput, "send", _mail_send)
    monkeypatch.setattr(ns, "SMSOutput", _Sms)
    monkeypatch.setattr(ns, "PremiumSmsOutput", _Premium)
    monkeypatch.setattr(ns, "TelegramOutput", _Telegram)
    return a


def _settings() -> Settings:
    """Alle vier Kanaele sendefaehig; Transport ueber ``aus`` ersetzt (#1477)."""
    s = Settings(**{**_DUMMY_EMAIL_FIELDS, **_SMS_TELEGRAM_FIELDS})
    assert s.can_send_email() and s.can_send_telegram() and s.can_send_sms()
    return s


def _nutzer(prefix: str) -> str:
    uid = f"tdd-3260b1-{prefix}-{uuid.uuid4().hex[:6]}"
    mit_profil_kanaele(uid, _settings())  # Telegram-Chat, SMS-Nummer, tier premium
    profil_rueckadresse(uid, f"+4917{uuid.uuid4().int % 10**8:08d}")  # ADR-0116
    return uid


def _trip(prefix: str, *, email=True, telegram=True, sms=True, premium=True):
    trip = _basis_trip(f"trip-3260b1-{prefix}-{uuid.uuid4().hex[:6]}")
    morgen, abend = briefing_zeiten_fuer_trip(trip)
    trip.report_config = TripReportConfig(
        trip_id=trip.id, send_email=email, send_telegram=telegram, send_sms=sms,
        send_premium_sms=premium, morning_time=morgen, evening_time=abend,
    )
    return trip


def _scheduler(uid: str, gust: float = 25.0, *, ausfall: int = 0):
    """``ausfall``: so viele Abschnitte (von vorn) kommen als Provider-Fehler-
    Platzhalter zurueck -- genau das, was ``_fetch_weather`` bei Ausfall liefert."""
    if not ausfall:
        return _fixture_scheduler(gust)(settings=_settings(), user_id=uid)
    from app.models import SegmentWeatherSummary

    class _Ausfall(_fixture_scheduler(gust)):
        def _fetch_weather(self, segments, provider=None):
            daten = super()._fetch_weather(segments, provider)
            for d in daten[:ausfall]:
                d.has_error, d.aggregated = True, SegmentWeatherSummary()
                d.error_message = "Provider-Ausfall (#3260 S2b1)"
            return daten

    return _Ausfall(settings=_settings(), user_id=uid)


def _geplanter_lauf(uid: str, trip, *, ausfall: int = 0) -> str:
    """Geplantes Briefing (nicht on_demand) ueber den echten Sendepfad."""
    return _scheduler(uid, ausfall=ausfall)._send_trip_report_outcome(
        trip, "morning", on_demand=False)


def _nachhollauf(uid: str, *, gust: float = 25.0, due=None, ausfall: int = 0) -> None:
    """Der stuendliche Vorlauf (Nachholer) um 09 Uhr Ortszeit."""
    from services.dispatch_orchestrator import TripDispatchStrategy

    strategy = TripDispatchStrategy(settings=_settings(), user_id=uid)
    strategy._service = _scheduler(uid, gust, ausfall=ausfall)
    strategy.pre_pass(now_utc=_zeitpunkt_ortsstunde(9), due=due or [])


def _vermerk_anlegen(uid: str, trip, *, channels=("email",), tag=None,
                     created_at: str | None = None, weitere: list | None = None) -> None:
    """AUSGANGSLAGE: Versandfehler-Vermerk; ``channels=None`` = Bestandsformat."""
    entry: dict = {
        "trip_id": trip.id, "report_type": "morning",
        "date": (tag or ortstag(LAT, LON)).isoformat(), "slot_hour": 7, "slot_minute": 0,
        "failed_segment_ids": [], "attempts": 0, "reason": "dispatch_error",
        "created_at": created_at or datetime.now(timezone.utc).isoformat(),
    }
    if channels is not None:
        entry["channels"] = list(channels)
    d = get_data_dir(uid)
    d.mkdir(parents=True, exist_ok=True)
    (d / "pending_briefings.json").write_text(
        json.dumps({"entries": [entry, *(weitere or [])]}, indent=2), encoding="utf-8")


def _mit_vermerk(prefix: str, **vermerk):
    """Nutzer + gespeicherter Trip + Mail-only-Vermerk (Ausgangslage Nachholer)."""
    uid, trip = _nutzer(prefix), _trip(prefix)
    save_trip(trip, user_id=uid)
    _vermerk_anlegen(uid, trip, **vermerk)
    return uid, trip


def _trip_vermerk(uid: str, trip_id: str):
    for e in _pending_markers(uid):
        if e.get("trip_id") == trip_id and e.get("kind") in (None, "", "route"):
            return e
    return None


def _nicht_mail(aus: _Ausgang) -> dict:
    return {k: aus.versuche[k] for k in ("telegram", "sms", "premium_sms")}


def _mail_text(aus: _Ausgang) -> str:
    return " ".join(str(v) for m in aus.gesendet["email"] for v in m.values() if v)


def test_ac1_mail_scheitert_telegram_stellt_zu_mail_vermerk_bleibt_stehen(aus):
    """AC-1: GIVEN geplantes Briefing, Mail scheitert, Telegram/SMS zu / WHEN Lauf endet /
    THEN 'sent' UND Mail-only-Vermerk (Versandfehler) ueberlebt die Erfolgs-Raeumung."""
    uid, trip = _nutzer("ac1"), _trip("ac1")
    aus.stoerung = {"email"}

    outcome = _geplanter_lauf(uid, trip)

    assert outcome == "sent", f"Teilerfolg muss als zugestellt gelten: {outcome!r} (AC-1)"
    assert aus.gesendet["telegram"], "Vorbedingung: Telegram hat zugestellt"
    vermerk = _trip_vermerk(uid, trip.id)
    assert vermerk is not None, (
        f"Mail-only-Vermerk fehlt, Mail nie nachgeholt (AC-1): {_pending_markers(uid)!r}")
    assert vermerk.get("channels") == ["email"], f"Nicht Mail-only: {vermerk!r} (AC-1)"
    assert vermerk.get("reason") == "dispatch_error", vermerk


def test_ac2_nachholer_schickt_nur_die_mail_mit_hinweis_und_raeumt_den_vermerk(aus):
    """AC-2: GIVEN Mail-only-Vermerk, alle vier Kanaele / WHEN Nachhollauf / THEN genau
    eine Mail mit "Nachgeliefert", kein anderer Kanal angesprochen, Vermerk weg."""
    uid, trip = _mit_vermerk("ac2")

    _nachhollauf(uid)

    assert _nicht_mail(aus) == KEIN_ANDERER, (
        f"Mail-Nachholen spricht andere Kanaele an (Doppelversand): {_nicht_mail(aus)!r}")
    assert len(aus.gesendet["email"]) == 1, f"Genau eine Nachhol-Mail: {aus.versuche!r}"
    assert "nachgeliefert" in _mail_text(aus).lower(), "Kein 'Nachgeliefert'-Hinweis (AC-2)"
    assert _trip_vermerk(uid, trip.id) is None, f"Vermerk nicht weg: {_pending_markers(uid)!r}"


def _amtliche_warnung_und_starkregen(monkeypatch) -> None:
    """Echte Warnungsquelle (registriert, Bestand wird nach dem Test zurueckgesetzt)
    und Starkregen-Nowcast am Transportrand (echtes ``NowcastResult``, kein Netz)."""
    import services.official_alerts.base as official_mod
    from services.official_alerts import register_official_alert_source
    from services.radar_service import INTENSITY_HEAVY, NowcastResult, RadarNowcastService
    from tests.tdd.test_briefing_anchor_survives_dispatch_failure import (
        _FixedOfficialAlertSource, _official_alert_today,
    )

    monkeypatch.setattr(official_mod, "_REGISTERED_SOURCES", [])
    register_official_alert_source(_FixedOfficialAlertSource(LAT, LON, _official_alert_today()))

    def _starkregen(self, lat, lon, elevation_m=None, priority="user_briefing", user_id=None):
        return NowcastResult(onset_minutes=15, intensity_label=INTENSITY_HEAVY,
                             source="radar", is_convective=False)

    monkeypatch.setattr(RadarNowcastService, "get_nowcast", _starkregen)


def test_ac3_mail_nachholen_hat_keine_anker_alarm_oder_historien_nebenwirkung(aus, monkeypatch):
    """AC-3: GIVEN Mail-only-Vermerk, Anker 20 km/h, Alarm-Gedaechtnis (inkl. amtlich), kein
    first_briefing/Throttle, amtliche Warnung aktiv, Starkregen im Nowcast / WHEN Nachholen
    mit 48 km/h / THEN alles unveraendert (keine Warnungs-Erfassung/-Abschluss, kein
    Radar-Throttle), Historie genau ein Eintrag nur ``email``."""
    from output.renderers.alert.official_alerts import official_alert_state_key
    from services.alert_state import AlertStateService
    from services.throttle_store import ThrottleStore
    from tests.tdd.test_briefing_anchor_survives_dispatch_failure import _official_alert_today

    _amtliche_warnung_und_starkregen(monkeypatch)
    uid, trip = _nutzer("ac3"), _trip("ac3")
    trip.official_alerts_enabled = True
    save_trip(trip, user_id=uid)
    _vermerk_anlegen(uid, trip)
    _snapshots(uid).save_dated(trip.id, ortstag(LAT, LON), [_data(1, gust_max_kmh=20.0)])
    gedaechtnis = {
        "gust_max_kmh:1": {"last_reported_value": 42.0, "reported_at": "x"},
        "official_alert:region:Gailtal:thunderstorm:none:none": {
            "last_reported_value": 3.0, "reported_at": "x"},
        # Die heute gezeigte Warnung, noch ohne source/scope: Erfassen
        # (record) wie Abschliessen (settle) wuerden diesen Eintrag veraendern.
        official_alert_state_key(_official_alert_today()): {
            "last_reported_value": 2.0, "reported_at": "x"},
    }
    AlertStateService(user_id=uid).save(trip.id, json.loads(json.dumps(gedaechtnis)))
    first_briefing = get_data_dir(uid) / "first_briefing.json"
    assert not first_briefing.exists(), "Vorbedingung: noch kein erstes Briefing"

    _nachhollauf(uid, gust=48.0)

    assert len(aus.gesendet["email"]) == 1, f"Vorbedingung Nachhol-Mail: {aus.versuche!r}"
    dated = _snapshots(uid).load_dated(trip.id, ortstag(LAT, LON))
    assert dated is not None and dated[0].aggregated.gust_max_kmh == pytest.approx(20.0), (
        f"Anker ueberschrieben: {dated and dated[0].aggregated.gust_max_kmh!r} statt 20")
    assert _snapshots(uid).load(trip.id) is None, "Undatierter Anker angelegt (AC-3)"
    assert _memory(uid, trip.id) == gedaechtnis, (
        f"Alarm-Gedaechtnis/amtliche Warnungen veraendert: {_memory(uid, trip.id)!r}")
    assert not first_briefing.exists(), "first_briefing gesetzt (AC-3)"
    assert ThrottleStore(uid).last_sent("radar", trip.id) is None, "Radar-Throttle (AC-3)"
    assert _briefing_log_channels(uid) == [["email"]], (
        f"Historie muss genau [['email']] sein: {_briefing_log_channels(uid)!r} (AC-3)")


def test_ac4_erneut_scheiternde_nachhol_mail_haelt_den_mail_vermerk(aus):
    """AC-4 (1): GIVEN Mail-only-Vermerk, Mail scheitert in zwei Nachhollaeufen / THEN
    Mail-only-Vermerk mit altem ``created_at``, attempts == 2, kein anderer Kanal.
    Ob ``pre_pass`` die Mail-Ausnahme weiterreicht, legt die Spec nicht fest."""
    alt = (datetime.now(timezone.utc) - timedelta(hours=2)).isoformat()
    uid, trip = _mit_vermerk("ac4", created_at=alt)
    aus.stoerung = {"email"}

    for _ in range(2):
        try:
            _nachhollauf(uid)
        except RuntimeError as exc:
            assert MAIL_FEHLER in str(exc), exc

    assert _nicht_mail(aus) == KEIN_ANDERER, f"Andere Kanaele: {_nicht_mail(aus)!r} (AC-4)"
    vermerk = _trip_vermerk(uid, trip.id)
    assert vermerk is not None, f"Vermerk fehlt (AC-4): {_pending_markers(uid)!r}"
    assert vermerk.get("channels") == ["email"], f"Nicht Mail-only: {vermerk!r} (AC-4)"
    assert vermerk.get("created_at") == alt, f"created_at nicht {alt!r}: {vermerk!r} (AC-4)"
    assert vermerk.get("attempts") == 2, f"attempts muss 2 sein: {vermerk!r} (AC-4)"


def test_ac4_mail_vermerk_mit_gestrigem_zieltag_verfaellt(aus):
    """AC-4 (2, Regressionsschutz): GIVEN Mail-only-Vermerk mit gestrigem Zieltag /
    WHEN Nachhollauf / THEN verfaellt ohne Zustellversuch auf irgendeinem Kanal."""
    uid = _nutzer("ac4v")
    trip = _basis_trip(f"trip-3260b1-ac4v-{uuid.uuid4().hex[:6]}", stage_offsets=(-1, 0),
                       send_telegram=True)
    save_trip(trip, user_id=uid)
    _vermerk_anlegen(uid, trip, tag=ortstag(LAT, LON) - timedelta(days=1))

    _nachhollauf(uid)

    assert sum(aus.versuche.values()) == 0, f"Verfallener Vermerk sendet: {aus.versuche!r}"
    assert _trip_vermerk(uid, trip.id) is None, f"Nicht verfallen: {_pending_markers(uid)!r}"


def test_ac5_bestandsvermerk_ohne_kanalfeld_geht_an_alle_kanaele(aus):
    """AC-5 (Regressionsschutz): GIVEN Bestandsvermerk OHNE ``channels`` + fremder
    Ortsvergleich-Vermerk / WHEN Nachhollauf / THEN an ALLE Kanaele, Trip-Vermerk
    weg, fremder Eintrag unveraendert (RMW)."""
    fremd = {"kind": "vergleich", "preset_id": "p-fremd", "report_type": "morning",
             "date": ortstag(LAT, LON).isoformat(), "reason": "dispatch_error",
             "slot_hour": 6, "attempts": 0, "created_at": "2026-11-30T05:00:00+00:00"}
    uid, trip = _mit_vermerk("ac5", channels=None, weitere=[fremd])

    _nachhollauf(uid)

    g = aus.gesendet
    assert len(g["email"]) == 1, f"Mail fehlt: {aus.versuche!r} (AC-5)"
    assert g["telegram"] and g["sms"] and g["premium_sms"], f"Nicht alle: {aus.versuche!r}"
    assert _trip_vermerk(uid, trip.id) is None, _pending_markers(uid)
    assert [e for e in _pending_markers(uid) if e.get("kind") == "vergleich"] == [fremd], (
        f"Fremder Eintrag wurde veraendert: {_pending_markers(uid)!r} (AC-5)")


@pytest.mark.parametrize("vorher_mail_vermerk, stoerung, trip_kw", [
    pytest.param(True, set(KANAELE), {}, id="ac6a_voller_fehlschlag_ersetzt_mail_vermerk"),
    pytest.param(False, set(KANAELE), {}, id="ac10a_alle_kanaele_scheitern"),
    pytest.param(False, {"email"}, {"telegram": False, "sms": False, "premium": False},
                 id="ac10b_mail_einziger_kanal_scheitert"),
])
def test_ac6a_ac10_voller_fehlschlag_ergibt_vollen_vermerk_ohne_kanalfeld(
        aus, vorher_mail_vermerk, stoerung, trip_kw):
    """AC-6a/AC-10 (Regressionsschutz): GIVEN (ggf. Mail-only-Vermerk,) kein Kanal stellt
    zu / WHEN geplanter Lauf / THEN genau ein VOLLER Vermerk ohne ``channels``."""
    uid, trip = _nutzer("ac6a10"), _trip("ac6a10", **trip_kw)
    if vorher_mail_vermerk:
        _vermerk_anlegen(uid, trip)
    aus.stoerung = stoerung

    with pytest.raises(RuntimeError):
        _geplanter_lauf(uid, trip)

    eigene = [e for e in _pending_markers(uid) if e.get("trip_id") == trip.id]
    assert len(eigene) == 1, f"Genau ein Vermerk je Trip: {eigene!r} (AC-6/AC-10)"
    assert _trip_vermerk(uid, trip.id) is not None, _pending_markers(uid)
    assert eigene[0].get("reason") == "dispatch_error", eigene
    assert "channels" not in eigene[0], f"Voller Vermerk ohne Kanal-Feld: {eigene!r}"


def test_ac6_regulaerer_vollerfolg_raeumt_mail_vermerk(aus):
    """AC-6b: GIVEN Mail-only-Vermerk / WHEN regulaerer Lauf stellt ueberall zu /
    THEN Vermerk weg."""
    uid, trip = _nutzer("ac6b"), _trip("ac6b")
    _vermerk_anlegen(uid, trip)

    assert _geplanter_lauf(uid, trip) == "sent"

    assert aus.gesendet["email"], "Vorbedingung: Mail zugestellt"
    assert _trip_vermerk(uid, trip.id) is None, f"Nicht geraeumt: {_pending_markers(uid)!r}"


def test_ac6_faellige_regulaere_stunde_wartet_ohne_nachholversand(aus):
    """AC-6c: GIVEN Mail-only-Vermerk, Trip regulaer faellig / WHEN Vorlauf / THEN nichts
    gesendet, Vermerk bleibt fuer den regulaeren Versand stehen."""
    uid, trip = _mit_vermerk("ac6c")

    _nachhollauf(uid, due=[(trip, "morning", stage_date(LAT, LON))])

    assert sum(aus.versuche.values()) == 0, f"Faellig, aber gesendet: {aus.versuche!r}"
    vermerk = _trip_vermerk(uid, trip.id)
    assert vermerk is not None and vermerk.get("channels") == ["email"], (
        f"Mail-Vermerk muss bei faelliger Stunde bleiben: {_pending_markers(uid)!r}")


def test_ac7_mail_inzwischen_abgeschaltet_vermerk_wird_neutral_verworfen(aus):
    """AC-7: GIVEN Mail-only-Vermerk, Mail danach fuer den Trip abgeschaltet / WHEN
    Nachhollauf / THEN nichts versendet (kein Kanal), Vermerk weg."""
    uid, trip = _nutzer("ac7"), _trip("ac7")
    _vermerk_anlegen(uid, trip)
    trip.report_config.send_email = False
    save_trip(trip, user_id=uid)

    _nachhollauf(uid)

    assert sum(aus.versuche.values()) == 0, (
        f"Mail aus: weder Mail noch anderer Kanal darf senden: {aus.versuche!r} (AC-7)")
    assert _trip_vermerk(uid, trip.id) is None, f"Nicht verworfen: {_pending_markers(uid)!r}"


def test_ac8_send_trip_report_meldet_email_in_failed_channels(aus):
    """AC-8: GIVEN Mail scheitert, Telegram/SMS/Premium zu / WHEN Ergebnis von
    ``send_trip_report`` im echten geplanten Lauf (aufzeichnende Huelle um die echte
    Methode) / THEN ``failed_channels`` fuehrt ``email`` mit ``email_send_failed``."""
    uid, trip = _nutzer("ac8"), _trip("ac8")
    aus.stoerung = {"email"}
    scheduler = _scheduler(uid)
    echt = scheduler._notification_service.send_trip_report
    ergebnisse: list = []

    def _aufzeichnen(request):
        ergebnisse.append(echt(request))
        return ergebnisse[-1]

    scheduler._notification_service.send_trip_report = _aufzeichnen
    assert scheduler._send_trip_report_outcome(trip, "morning", on_demand=False) == "sent"

    assert len(ergebnisse) == 1, ergebnisse
    r = ergebnisse[0]
    assert "email" not in r.sent_channels and "telegram" in r.sent_channels, r
    assert "email" in r.failed_channels, f"failed_channels ohne email: {r.failed_channels!r}"
    assert r.blocked_reason_codes.get("email") == "email_send_failed", (
        f"Code fuer die gescheiterte Mail fehlt: {r.blocked_reason_codes!r} (AC-8)")


def test_ac9_mail_vermerk_und_nachholen_bei_a_beruehren_b_nicht(aus):
    """AC-9: GIVEN Nutzer A und B, B regulaer voll bedient / WHEN bei A scheitert die Mail,
    dann Nachholer B, dann A / THEN Vermerk nur bei A, B unveraendert und ohne Versand,
    A's Nachholer sendet genau eine Mail."""
    uid_a, uid_b = _nutzer("ac9-a"), _nutzer("ac9-b")
    assert uid_a != uid_b and "default" not in (uid_a, uid_b)
    trip_a, trip_b = _trip("ac9a"), _trip("ac9b")
    save_trip(trip_a, user_id=uid_a)
    save_trip(trip_b, user_id=uid_b)

    assert _geplanter_lauf(uid_b, trip_b) == "sent"
    b_ablage, b_historie = _pending_markers(uid_b), _briefing_log_channels(uid_b)

    aus.stoerung = {"email"}
    assert _geplanter_lauf(uid_a, trip_a) == "sent"
    aus.stoerung = set()

    vermerk_a = _trip_vermerk(uid_a, trip_a.id)
    assert vermerk_a is not None and vermerk_a.get("channels") == ["email"], (
        f"Bei A fehlt der Mail-only-Vermerk: {_pending_markers(uid_a)!r} (AC-9)")
    assert _pending_markers(uid_b) == b_ablage, "A's Vermerk ist bei B gelandet (AC-9)"

    aus.leeren()
    _nachhollauf(uid_b)
    assert sum(aus.versuche.values()) == 0, f"B's Nachholer hat gesendet: {aus.versuche!r}"

    _nachhollauf(uid_a)
    assert len(aus.gesendet["email"]) == 1 and _nicht_mail(aus) == KEIN_ANDERER, (
        f"A's Mail-Nachholen falsch: {aus.versuche!r} (AC-9)")
    assert _pending_markers(uid_b) == b_ablage, "B's Ablage wurde veraendert (AC-9)"
    assert _briefing_log_channels(uid_b) == b_historie, "B's Historie wurde veraendert (AC-9)"


def test_f001_nachholen_bei_totalem_wetterausfall_bleibt_mail_only(aus):
    """F001 (AC-2/AC-4): GIVEN Mail-only-Vermerk / WHEN Nachhollauf, Wetter faellt TOTAL
    aus / THEN kein Ausfall-Hinweis an irgendeinen Kanal, der Vermerk bleibt Mail-only
    (nicht durch einen vollen Wetter-Vermerk ersetzt) und ``attempts`` waechst."""
    uid, trip = _mit_vermerk("f001")

    _nachhollauf(uid, ausfall=2)

    assert sum(aus.versuche.values()) == 0, (
        f"Mail-Nachholen darf keinen Ausfall-Hinweis senden: {aus.versuche!r} (F001)")
    vermerk = _trip_vermerk(uid, trip.id)
    assert vermerk is not None, f"Vermerk verschwunden: {_pending_markers(uid)!r} (F001)"
    assert vermerk.get("channels") == ["email"], (
        f"Mail-only-Vermerk durch vollen ersetzt (spaeter Doppelversand): {vermerk!r}")
    assert vermerk.get("reason") == "dispatch_error" and vermerk.get("attempts") == 1, vermerk


def test_f002_nachholen_mit_teilausfall_hinterlaesst_keinen_vollen_vermerk(aus):
    """F002 (AC-2): GIVEN Mail-only-Vermerk / WHEN Nachhollauf mit EINEM fehlerhaften
    Abschnitt, die Mail stellt zu / THEN nur die Mail, kein Vermerk bleibt (kein voller
    Teilausfall-Vermerk, der spaeter Telegram/SMS erneut beschickte)."""
    uid, trip = _mit_vermerk("f002")

    _nachhollauf(uid, ausfall=1)

    assert len(aus.gesendet["email"]) == 1, f"Genau eine Nachhol-Mail: {aus.versuche!r}"
    assert _nicht_mail(aus) == KEIN_ANDERER, f"Andere Kanaele: {_nicht_mail(aus)!r} (F002)"
    assert _trip_vermerk(uid, trip.id) is None, (
        f"Nach zugestellter Nachhol-Mail bleibt ein Vermerk: {_pending_markers(uid)!r}")
    aus.leeren()
    _nachhollauf(uid)
    assert sum(aus.versuche.values()) == 0, (
        f"Folgelauf versendet erneut (Doppelversand): {aus.versuche!r} (F002)")


def test_f004_teilausfall_und_mail_fehler_voller_vermerk_hat_vorrang(aus):
    """F004 (Tech-Lead-Entscheidung, Spec Known Limitations): GIVEN regulaerer Lauf mit
    EINEM fehlerhaften Abschnitt, Mail scheitert, Telegram/SMS stellen zu / WHEN Lauf
    endet / THEN der volle Teilausfall-Vermerk (ohne ``channels``) ersetzt den
    Mail-only-Vermerk -- seine Nachlieferung erreicht alle Kanaele inkl. Mail."""
    uid, trip = _nutzer("f004"), _trip("f004")
    aus.stoerung = {"email"}

    assert _geplanter_lauf(uid, trip, ausfall=1) == "sent"

    assert aus.gesendet["telegram"], "Vorbedingung: Telegram hat zugestellt"
    eigene = [e for e in _pending_markers(uid) if e.get("trip_id") == trip.id]
    assert len(eigene) == 1, f"Genau ein Vermerk je Trip: {eigene!r} (F004)"
    assert "channels" not in eigene[0], f"Voller Vermerk erwartet: {eigene!r} (F004)"
    assert eigene[0].get("failed_segment_ids"), f"Teilausfall-Vermerk erwartet: {eigene!r}"
