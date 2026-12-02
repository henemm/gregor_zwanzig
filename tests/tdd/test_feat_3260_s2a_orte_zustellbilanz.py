"""TDD RED -- Issue #3260 Schritt 2, Scheibe A: Orts-Briefing Zustellbilanz.

SPEC: docs/specs/modules/feat_3260_s2a_orte_zustellbilanz.md (AC-1..AC-8; AC-8 abgeloest durch #3260 S2b2)
Trip-Vorbild: #1662 (``send_trip_report``, Zustellbilanz).

RED heute, warum: ``NotificationService.send_compare_report`` sendet die Mail
ohne ``try`` als ersten Kanal. Wirft der Mailversand, verlaesst die Ausnahme die
Methode sofort -- Telegram, SMS und Premium-SMS werden nie versucht, der Versand
gilt als gescheitert, die Handversand-Antwort ist ``send_failed``, die
Versand-Historie bleibt leer und es entsteht ein Nachhol-Vermerk.

Test-Politik: kein Mock-Theater. Naehte nur zum Netz:

* Transport: geteilter Aufzeichner ``tests/helpers/transport_mitschrift.py``,
  hier je Kanal (und fuer die Mail je Nutzer) schaltbar gestoert -- die echte
  Ausgangs-Unterklasse wirft beim Senden, wie ein SMTP-/Gateway-Ausfall. Fuer
  AC-1/AC-7 die dokumentierten Transport-Naehte ``mail_sink``/``telegram_sink``/
  ``sms_sink``/``premium_sms_sink`` von ``send_compare_report``.
* Wetter: ``engine_naht`` (echte ``ComparisonEngine``-Unterklasse).

Beobachtet wird echter Zustand im isolierten Nutzerverzeichnis:
``pending_briefings.json``, ``briefing_log.json`` und
``diagnostics/briefing_dispatch_failures.jsonl`` (Diagnose-Spur
``briefing_health``) sowie das, was am Kanal-Ausgang hinausging.
"""
from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone
from pathlib import Path

import pytest

from app.loader import get_data_dir, get_data_root, save_location
from app.user import SavedLocation
from tests.helpers.transport_mitschrift import Kanalmitschrift, aufzeichner_installieren
from tests.tdd import _handversand_fixtures as hv
from tests.tdd._compare_kette_fixtures import (
    ORTE,
    TARGET_DATE,
    alle_orte,
    engine_naht,
    fixture_dict,
    nutzer_anlegen,
    preset_ablegen,
    preset_laden,
    settings_fuer,
    transport_einrichten,
)

D = TARGET_DATE
MAIL_FEHLER = "Mail-Gateway nicht erreichbar (simulierter Ausfall #3260)"


# ---------------------------------------------------------------------------
# Umgebung: Aufzeichner + schaltbar gestoerte Ausgaenge
# ---------------------------------------------------------------------------


class _Ausgang:
    """``mit`` = was hinausging. ``stoerung`` = Kanaele, deren Ausgang wirft;
    ``mail_kaputt_fuer`` = Nutzer, deren Mailversand wirft (AC-4)."""

    def __init__(self, mit: Kanalmitschrift) -> None:
        self.mit = mit
        self.stoerung: set[str] = set()
        self.mail_kaputt_fuer: set[str] = set()
        self.versuche = {"email": 0, "telegram": 0, "sms": 0, "premium_sms": 0}


@pytest.fixture
def aus(monkeypatch) -> _Ausgang:
    transport_einrichten(monkeypatch)
    engine_naht(monkeypatch)
    mit = aufzeichner_installieren(monkeypatch)
    a = _Ausgang(mit)

    from services import notification_service as ns
    import output.channels.email as email_mod
    import services.dispatch_orchestrator as orch_mod

    monkeypatch.setattr(orch_mod.CompareDispatchStrategy, "inter_mail_delay", 0.0)

    email_basis = email_mod.EmailOutput
    telegram_basis = ns.TelegramOutput
    sms_basis = ns.SMSOutput
    premium_basis = ns.PremiumSmsOutput

    def _pruefen(kanal: str, ziel: str = "") -> None:
        a.versuche[kanal] += 1
        if kanal in a.stoerung:
            if kanal == "email":
                raise RuntimeError(MAIL_FEHLER)
            raise RuntimeError(f"{kanal}-Gateway nicht erreichbar (simulierter Ausfall)")
        if kanal == "email" and any(uid in ziel for uid in a.mail_kaputt_fuer):
            raise RuntimeError(MAIL_FEHLER)

    class _Email(email_basis):
        def send(self, subject, body, html=True, plain_text_body=None, to=None, **kw):
            _pruefen("email", " ".join(to or []) + " " + str(self._s.mail_to or ""))
            return super().send(subject, body, html=html, plain_text_body=plain_text_body,
                                to=to, **kw)

    class _Telegram(telegram_basis):
        def send(self, *args, **kwargs):
            _pruefen("telegram")
            return super().send(*args, **kwargs)

    class _Sms(sms_basis):
        def send(self, *args, **kwargs):
            _pruefen("sms")
            return super().send(*args, **kwargs)

    class _Premium(premium_basis):
        def send(self, *args, **kwargs):
            _pruefen("premium_sms")
            return super().send(*args, **kwargs)

    monkeypatch.setattr(email_mod, "EmailOutput", _Email)
    monkeypatch.setattr(ns, "EmailOutput", _Email)
    monkeypatch.setattr(ns, "TelegramOutput", _Telegram)
    monkeypatch.setattr(ns, "SMSOutput", _Sms)
    monkeypatch.setattr(ns, "PremiumSmsOutput", _Premium)
    return a


# ---------------------------------------------------------------------------
# Aufbau und Ablesen
# ---------------------------------------------------------------------------


def _nutzer() -> str:
    uid = nutzer_anlegen()
    for lid, (name, lat, lon) in ORTE.items():
        save_location(SavedLocation(id=lid, name=name, lat=lat, lon=lon, elevation_m=1000),
                      user_id=uid)
    return uid


def _vergleich(uid: str, stamm: str, *, telegram=False, sms=False, premium=False) -> str:
    roh = fixture_dict("basis")
    roh["id"] = f"vgl-{stamm}-{uuid.uuid4().hex[:6]}"
    roh["name"] = f"Vergleich {stamm}"
    roh["send_telegram"] = telegram
    roh["send_sms"] = sms
    roh["send_premium_sms"] = premium
    preset_ablegen(uid, roh)
    return roh["id"]


def _zeitplan_versand(uid: str, pid: str):
    """Regulaerer Zeitplan-Versand (Morgen-Slot, ``on_demand=False``)."""
    from services.scheduler_dispatch_service import send_one_compare_preset

    return send_one_compare_preset(
        preset_laden(uid, pid), settings_fuer(uid), uid, str(get_data_root()),
        all_locations_cache=alle_orte(uid), target_date=D, tage_ab_ortstag=0,
    )


def _json_eintraege(pfad: Path) -> list:
    if not pfad.exists():
        return []
    daten = json.loads(pfad.read_text(encoding="utf-8"))
    return daten.get("entries", []) if isinstance(daten, dict) else daten


def _vermerke(uid: str, pid: str) -> list:
    return [e for e in _json_eintraege(get_data_dir(uid) / "pending_briefings.json")
            if e.get("kind") == "vergleich" and e.get("preset_id") == pid]


def _historie(uid: str) -> list:
    return _json_eintraege(get_data_dir(uid) / "briefing_log.json")


def _diagnose(uid: str) -> list:
    pfad = get_data_dir(uid) / "diagnostics" / "briefing_dispatch_failures.jsonl"
    if not pfad.exists():
        return []
    return [json.loads(z) for z in pfad.read_text(encoding="utf-8").splitlines() if z.strip()]


def _mail_to(uid: str) -> str:
    return json.loads((get_data_dir(uid) / "user.json").read_text())["mail_to"]


def _compare_report(uid: str, kanaele: set, ausgaenge: list, *, mail_sink, telegram_sink=None):
    from services.notification_service import NotificationService

    return NotificationService(settings=settings_fuer(uid), user_id=uid).send_compare_report(
        subject="Vergleich Zustellbilanz", html_body="<p>Vergleich</p>",
        text_body="Vergleich", telegram_text="TG-Vergleich", sms_text="SMS-Vergleich",
        recipients=[_mail_to(uid)], effective_channels=kanaele,
        mail_sink=mail_sink,
        telegram_sink=telegram_sink or (lambda t: ausgaenge.append(("telegram", t))),
        sms_sink=lambda t: ausgaenge.append(("sms", t)),
        premium_sms_sink=lambda t: ausgaenge.append(("premium_sms", t)),
    )


def _kurz(mit: Kanalmitschrift) -> dict:
    """Kompakte Mitschrift fuer Fehlermeldungen: Kanal -> Empfaenger."""
    return {k: mit.empfaenger(k) for k in mit.kanaele}


def _mail_wirft(**_kw):
    raise RuntimeError(MAIL_FEHLER)


# ═══════════════════════════════ AC-1 ════════════════════════════════════════


def test_ac1_mail_faellt_aus_telegram_sms_premium_werden_trotzdem_zugestellt(aus):
    """AC-1: Mail-Naht wirft, Telegram/SMS/Premium-SMS nehmen an.

    Erwartet: drei zugestellte Kanaele, ``email`` nur in ``failed_channels``
    mit Code ``email_send_failed``, keine Ausnahme, Versand gilt als gesendet.

    RED heute: die Mail-Ausnahme verlaesst ``send_compare_report`` sofort.
    """
    uid = _nutzer()
    ausgaenge: list = []

    try:
        ergebnis = _compare_report(uid, {"email", "telegram", "sms", "premium_sms"},
                                   ausgaenge, mail_sink=_mail_wirft)
    except RuntimeError as exc:
        pytest.fail(
            "AC-1: Mail-Ausfall reisst die anderen Kanaele mit -- die Mail-Ausnahme "
            f"verlaesst send_compare_report ({exc}); zugestellt wurde nur: {ausgaenge!r}"
        )

    assert sorted(k for k, _ in ausgaenge) == ["premium_sms", "sms", "telegram"], ausgaenge
    assert sorted(ergebnis.sent_channels) == ["premium_sms", "sms", "telegram"], ergebnis
    assert ergebnis.sent is True, ergebnis
    assert "email" not in ergebnis.sent_channels, ergebnis
    assert ergebnis.failed_channels == ["email"], ergebnis
    assert ergebnis.blocked_reason_codes.get("email") == "email_send_failed", ergebnis


# ═══════════════════════════════ AC-2 ════════════════════════════════════════


def test_ac2_nur_mail_konfiguriert_und_kaputt_wirft_original_und_vermerkt(aus):
    """AC-2 (Bestandsschutz, heute schon gruen): nur E-Mail, Mail-Transport
    kaputt -> dieselbe Original-Ausnahme wie bisher und ein offener
    Nachhol-Vermerk (feat_2587)."""
    uid = _nutzer()
    pid = _vergleich(uid, "ac2")
    aus.stoerung.add("email")

    with pytest.raises(RuntimeError, match="Mail-Gateway nicht erreichbar"):
        _zeitplan_versand(uid, pid)

    assert aus.versuche["email"] == 1, aus.versuche
    assert [(v["report_type"], v["date"]) for v in _vermerke(uid, pid)] == [
        ("morning", D.isoformat())
    ], _vermerke(uid, pid)


# ═══════════════════════════════ AC-3 ════════════════════════════════════════


def test_ac3_alle_kanaele_scheitern_wirft_mail_ausnahme_ohne_historie_mit_vermerk(aus):
    """AC-3 (Bestandsschutz, heute schon gruen): E-Mail, Telegram und SMS
    scheitern alle -> Mail-Ausnahme, kein Historien-Eintrag, offener Vermerk.
    Nach der Aenderung werden Telegram/SMS zusaetzlich versucht; die Ausnahme
    bleibt die der Mail."""
    uid = _nutzer()
    pid = _vergleich(uid, "ac3", telegram=True, sms=True)
    aus.stoerung.update({"email", "telegram", "sms"})

    with pytest.raises(RuntimeError, match="Mail-Gateway nicht erreichbar"):
        _zeitplan_versand(uid, pid)

    assert aus.mit.kanaele == [], _kurz(aus.mit)
    assert _historie(uid) == [], _historie(uid)
    assert len(_vermerke(uid, pid)) == 1, _vermerke(uid, pid)


# ═══════════════════════════════ AC-4 ════════════════════════════════════════


def test_ac4_zwei_nutzer_mailausfall_bei_a_laesst_b_unberuehrt_und_bleibt_bei_a(aus):
    """AC-4: A und B je mit E-Mail und Telegram; bei A scheitert die Mail.

    Erwartet: B bekommt Mail und Telegram an SEINE Empfaenger; A bekommt
    Telegram an SEINEN Chat, keine Sendung geht an Empfaenger des anderen.

    RED heute: die Mail-Ausnahme von A verhindert As Telegram-Zustellung.
    """
    a, b = _nutzer(), _nutzer()
    assert a != b and "default" not in (a, b)
    pid_a = _vergleich(a, "ac4-a", telegram=True)
    pid_b = _vergleich(b, "ac4-b", telegram=True)
    aus.mail_kaputt_fuer.add(a)

    fehler_a = None
    try:
        _zeitplan_versand(a, pid_a)
    except RuntimeError as exc:
        fehler_a = exc
    _zeitplan_versand(b, pid_b)

    assert aus.mit.empfaenger("email") == [_mail_to(b)], _kurz(aus.mit)
    # ADR-0133 (#3710): je Nutzer Kopf + je Ort (2) eine Nachricht an SEINEN Chat.
    assert sorted(aus.mit.empfaenger("telegram")) == sorted([f"chat-{a}"] * 3 + [f"chat-{b}"] * 3), (
        f"AC-4: Telegram von A wurde nicht zugestellt, weil die Mail-Ausnahme den "
        f"Versand abbrach ({fehler_a}); Mitschrift: {_kurz(aus.mit)}"
    )
    assert fehler_a is None, f"AC-4: Teilerfolg von A darf nicht werfen: {fehler_a}"
    for sendung in aus.mit.sendungen("telegram"):
        betreff = sendung["subject"] or ""
        ziel = sendung["empfaenger"]
        if ziel == f"chat-{a}":
            assert "ac4-b" not in betreff, sendung
        else:
            assert ziel == f"chat-{b}" and "ac4-a" not in betreff, sendung


# ═══════════════════════════════ AC-5 ════════════════════════════════════════


def test_ac5_handversand_teilerfolg_meldet_failed_channels_und_diagnose_spur(aus):
    """AC-5: Handversand mit E-Mail + Telegram, Mail kaputt.

    Erwartet: Antwort ``status`` ok, ``failed_channels`` enthaelt ``email``,
    ``sent_channels`` = ``["telegram"]``; Diagnose-Spur (Art ``vergleich``)
    fuer das Preset.

    RED heute: die Mail-Ausnahme macht aus dem Handversand ``send_failed``.
    """
    uid = _nutzer()
    pid = _vergleich(uid, "ac5", telegram=True)
    aus.stoerung.add("email")

    r = hv.neu_senden(hv.client(), pid, uid, "vergleich")
    antwort = hv.body(r)

    assert r.status_code == 200 and antwort.get("status") == "ok", (
        "AC-5: Teilerfolg (Telegram zugestellt) muss als gesendet gelten, "
        f"Antwort war {r.status_code} {antwort!r}; Mitschrift {_kurz(aus.mit)}"
    )
    assert antwort.get("sent_channels") == ["telegram"], antwort
    assert antwort.get("failed_channels") == ["email"], antwort
    assert [(e["kind"], e["entity_id"]) for e in _diagnose(uid)] == [("vergleich", pid)], (
        _diagnose(uid)
    )


# ═══════════════════════════════ AC-6 ════════════════════════════════════════


def test_ac6_historie_nach_teilerfolg_nur_zugestellte_kanaele_ohne_mailadresse(aus):
    """AC-6: Teilerfolg (Mail kaputt, Telegram + SMS zugestellt) im Zeitplan.

    Erwartet: genau ein Historien-Eintrag mit ``channels`` = Telegram/SMS,
    ohne ``email`` und ohne ``mail_to``.

    RED heute: Mail-Ausnahme -> kein Historien-Eintrag.
    """
    uid = _nutzer()
    pid = _vergleich(uid, "ac6", telegram=True, sms=True)
    aus.stoerung.add("email")

    fehler = None
    try:
        _zeitplan_versand(uid, pid)
    except RuntimeError as exc:
        fehler = exc

    eintraege = [e for e in _historie(uid) if e.get("entity_id") == pid]
    assert len(eintraege) == 1, (
        f"AC-6: Teilerfolg muss in der Versand-Historie stehen, Mail-Ausnahme ({fehler}) "
        f"verhinderte den Eintrag: {_historie(uid)!r}"
    )
    assert sorted(eintraege[0]["channels"]) == ["sms", "telegram"], eintraege
    assert "mail_to" not in eintraege[0], eintraege
    assert _mail_to(uid) not in json.dumps(eintraege), eintraege


# ═══════════════════════════════ AC-7 ════════════════════════════════════════


def test_ac7_telegram_konfigfehler_bei_kaputter_mail_wird_durchgereicht(aus):
    """AC-7 (Interlock #1288/#1290): Mail-Naht wirft, Telegram-Naht wirft
    ``OutputConfigError`` -> der Konfigurationsfehler kommt hoch.

    RED heute: die Mail-Ausnahme verlaesst die Methode, BEVOR Telegram
    versucht wird -- der Konfigurationsfehler wird nie sichtbar.
    """
    from output.channels.base import OutputConfigError

    uid = _nutzer()
    ausgaenge: list = []
    telegram_versucht: list = []

    def _telegram_fehlkonfiguriert(text):
        telegram_versucht.append(text)
        raise OutputConfigError("telegram", "Bot-Token fehlt (simuliert)")

    with pytest.raises(OutputConfigError, match="Bot-Token fehlt"):
        try:
            _compare_report(uid, {"email", "telegram"}, ausgaenge,
                            mail_sink=_mail_wirft, telegram_sink=_telegram_fehlkonfiguriert)
        except RuntimeError as exc:
            if not isinstance(exc, OutputConfigError):
                pytest.fail(
                    "AC-7: Telegram wurde nie versucht (Versuche: "
                    f"{len(telegram_versucht)}), die Mail-Ausnahme ({exc}) ueberdeckt "
                    "den Telegram-Konfigurationsfehler"
                )
            raise


# ═══════════════════════════════ AC-8 ════════════════════════════════════════


def test_ac8_teilerfolg_raeumt_alten_und_hinterlaesst_mail_only_vermerk(aus):
    """AC-8 -- abgeloest durch #3260 S2b2 (Spec feat_3260_s2b2_orte_mail_nachholen,
    AC-1): ein frueherer offener (voller) Vermerk desselben Slots liegt vor; danach
    Teilerfolg (Mail kaputt, Telegram zugestellt).

    Erwartet: der alte volle Vermerk ist geraeumt, und es liegt genau ein
    Mail-only-Vermerk (``channels == ["email"]``) vor -- die Mail wird spaeter
    kanalgenau nachgeholt.
    """
    uid = _nutzer()
    pid = _vergleich(uid, "ac8", telegram=True)
    alt = datetime(2026, 7, 7, 5, tzinfo=timezone.utc).isoformat()
    pfad = get_data_dir(uid) / "pending_briefings.json"
    pfad.write_text(json.dumps({"entries": [{
        "kind": "vergleich", "preset_id": pid, "report_type": "morning",
        "date": D.isoformat(), "slot_hour": 7, "reason": "dispatch_error",
        "failed_segment_ids": [], "attempts": 0, "created_at": alt,
    }]}), encoding="utf-8")
    aus.stoerung.add("email")

    fehler = None
    try:
        _zeitplan_versand(uid, pid)
    except RuntimeError as exc:
        fehler = exc

    # ADR-0133 (#3710): Kopf + je Ort (2) eine Nachricht, alle an DIESEN Nutzer.
    assert aus.mit.empfaenger("telegram") == [f"chat-{uid}"] * 3, (
        f"AC-8: Telegram nicht zugestellt, Mail-Ausnahme brach ab ({fehler}): {_kurz(aus.mit)}"
    )
    vermerke = _vermerke(uid, pid)
    assert len(vermerke) == 1, (
        f"AC-8 (S2b2): genau ein Mail-only-Vermerk erwartet ({fehler}): {vermerke!r}"
    )
    assert vermerke[0].get("channels") == ["email"], f"Nicht Mail-only: {vermerke!r}"
    assert vermerke[0].get("created_at") != alt, (
        f"AC-8 (S2b2): der alte volle Vermerk wurde nicht geraeumt: {vermerke!r}"
    )
