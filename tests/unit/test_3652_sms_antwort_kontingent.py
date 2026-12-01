"""TDD RED — Issue #3652: Antwort-Kontingent ``sms_reply``, Absender
Dienstnummer, Staging-Trennung, Rueckbuchung.

SPEC: docs/specs/modules/feat_3652_sms_befehlseingang.md
Abgedeckt: AC-6, AC-7, AC-8, AC-11, AC-12, AC-13.

Messpunkt ist der ECHTE seven.io-Versandweg: ``SMSOutput`` sendet an einen
echten lokalen HTTP-Server (``SevenIoStub`` aus
``test_3652_sms_befehlseingang``, Muster ``test_premium_sms_versand``);
geprueft werden die tatsaechlich abgesendeten POSTs (``from``, ``to``,
``text``) und die echte Zaehlerdatei ``sms_daily_count.json`` des Kontos —
nicht Aufrufe. Kein ``Mock()``/``patch()``.

Festgelegte Schnittstellen:

* ``services.user_tier.daily_sms_reply_limit(user_id) -> int``:
  free 0 · standard 10 · premium 15 (PO-Entscheidung 2026-12-01).
* Zaehlerfeld ``sms_reply`` in ``sms_daily_count.json`` (= ``_counter_key("sms",
  "reply")``), getrennt von ``sms`` (Briefing+Alarm), ``premium_sms`` und
  ``premium_sms_reply``.
* ``NotificationService.send_command_reply_sms(result, settings) -> None``.
* ``output.channels.seven_io_base.SERVICE_SENDER_NUMBER = "4916092172595"``:
  die gemeinsame Dienstnummer-Konstante; ``premium_sms.PREMIUM_SMS_SENDER``
  ist derselbe Wert (Import statt Duplikat).
* Absender normaler SMS: ohne ``GZ_SMS_FROM`` die Dienstnummer; auf Staging
  (``env == "staging"``) NIE die Prod-Dienstnummer — auch dann nicht, wenn
  ``GZ_SMS_FROM`` versehentlich auf sie gesetzt ist.

Der erwartete Absender steht hier bewusst als Literal (nicht importiert):
ein importierter Wert zoege jede Aenderung der Konstante still mit
(Begruendung wie ``test_premium_sms_versand``).
"""
from __future__ import annotations

from datetime import datetime, timezone
from types import SimpleNamespace

import pytest

from app.config import Settings
# Reihenfolge wie im Produktivpfad: erst der Reader (zieht den Prozessor
# zyklusfrei nach), sonst bricht ``trip_command_processor`` am Ringimport.
from tests.unit.test_3652_sms_befehlseingang import (
    HANDY_A,
    HANDY_B,
    STUB_KEY,
    SevenIoStub,
    _e164,
    kennung,
    konto,
    transport_env,
    zaehler,
)
from services.trip_command_processor import CommandResult  # noqa: E402  (nach dem Reader)

DIENSTNUMMER = "4916092172595"


@pytest.fixture
def stub(monkeypatch):
    s = SevenIoStub()
    transport_env(monkeypatch, s)
    yield s
    s.stop()


def _heute() -> str:
    return datetime.now(timezone.utc).date().isoformat()


def _zaehler_setzen(user_id: str, **felder) -> None:
    from app.loader import get_data_dir
    import json

    pfad = get_data_dir(user_id) / "sms_daily_count.json"
    pfad.write_text(json.dumps({"date": _heute(), "sms": 0, "premium_sms": 0, **felder}))


def _einstellungen(user_id: str, **ueberschreiben) -> Settings:
    return Settings(_env_file=None, **ueberschreiben).with_user_profile(user_id)


def _antwort(text: str = "Status: Hochtour") -> CommandResult:
    return CommandResult(success=True, command="status", confirmation_subject="Status",
                         confirmation_body=text)


def _antworten(user_id: str, n: int, settings: Settings | None = None) -> None:
    from services.notification_service import NotificationService

    settings = settings or _einstellungen(user_id)
    service = NotificationService(settings, user_id=user_id)
    for i in range(n):
        service.send_command_reply_sms(_antwort(f"Antwort {i + 1}"), settings)


def _alarm(user_id: str, settings: Settings | None = None) -> bool:
    """Ein echter Alarm-SMS-Versand ueber den produktiven Alarmweg
    (``_dispatch_compare_official_sms``: Gate ``sms``/``alert``)."""
    from services.notification_service import NotificationService

    settings = settings or _einstellungen(user_id)
    kopf = SimpleNamespace(sms="Amtliche Warnung Gewitter")  # Wertobjekt mit .sms
    return NotificationService(settings, user_id=user_id)._dispatch_compare_official_sms(
        "Ort", kopf, None)


# ═══════════════════════════ Tarif-Grenzen ═══════════════════════════════════


@pytest.mark.parametrize("tier, grenze", [("free", 0), ("standard", 10), ("premium", 15)])
def test_daily_sms_reply_limit_je_tarif(tier, grenze):
    """PO-Entscheidung 2026-12-01: Antwort-SMS je Tag Free 0 · Standard 10 ·
    Premium 15. RED heute: Funktion fehlt."""
    from services import user_tier

    uid = kennung(tier)
    konto(uid, tier=tier, handy=HANDY_A)
    assert user_tier.daily_sms_reply_limit(uid) == grenze


# ═══════════════════════════ AC-6 ════════════════════════════════════════════


def test_ac6_standard_zehnte_antwort_geht_elfte_nicht_alarm_unberuehrt(stub):
    """AC-6. GIVEN ein Standard-Konto mit 3 heute schon versandten
    Briefing/Alarm-SMS / WHEN 11 Befehlsantworten gesendet werden / THEN
    gehen genau 10 hinaus (die 10. ja, die 11. nicht), ``sms_reply`` steht
    auf 10, der Alarm-Zaehler ``sms`` bleibt 3, und ein Alarm geht danach
    weiterhin hinaus.

    RED heute: ``send_command_reply_sms`` fehlt."""
    uid = kennung("std")
    konto(uid, tier="standard", handy=HANDY_A)
    _zaehler_setzen(uid, sms=3)

    _antworten(uid, 11)

    texte = [e["text"] for e in stub.an(_e164(HANDY_A))]
    assert texte == [f"Antwort {i}" for i in range(1, 11)], f"AC-6: 1..10 ja, 11 nein: {texte!r}"
    stand = zaehler(uid)
    assert stand.get("sms_reply") == 10, stand
    assert stand.get("sms") == 3, f"AC-6: Alarm-/Briefing-Zaehler unveraendert: {stand}"

    stub.leeren()
    assert _alarm(uid) is True, "AC-6: das Alarm-Kontingent ist von Antworten unberuehrt"
    assert [e["text"] for e in stub.received] == ["Amtliche Warnung Gewitter"], stub.received
    assert zaehler(uid).get("sms") == 4


def test_f009_kontingent_erschoepft_befehl_wirkt_nur_antwort_entfaellt(monkeypatch, stub):
    """F009 (Tech-Lead-Festlegung, wie Premium nach ADR-0116). GIVEN ein
    Standard-Konto hat heute schon 10 SMS-Antworten / WHEN es per SMS "pause
    2d" schickt / THEN wirkt der Befehl (Trip pausiert), es geht KEINE
    Antwort-SMS hinaus, ``sms_reply`` bleibt 10 und die Aenderung wird per
    E-Mail und Telegram mitgeteilt."""
    from tests.unit.test_3652_sms_befehlseingang import (
        ausgaenge_installieren, eingang, pausiert, sms,
    )
    from tests.tdd.test_premium_sms_kommandopfad import _trip_anlegen

    aus = ausgaenge_installieren(monkeypatch)
    uid = kennung("std")
    konto(uid, tier="standard", handy=HANDY_A)
    _trip_anlegen(uid, name="Hochtour Voll")
    _zaehler_setzen(uid, sms_reply=10)

    eingang(monkeypatch, [sms(HANDY_A, "pause 2d")])

    assert pausiert(uid), "F009: der Befehl wird trotz erschoepftem Kontingent ausgefuehrt"
    assert stub.received == [], f"F009: keine Antwort-SMS: {stub.received!r}"
    assert zaehler(uid).get("sms_reply") == 10, zaehler(uid)
    assert len(aus.je_kanal["email"]) == 1 and len(aus.je_kanal["telegram"]) == 1, aus


# ═══════════════════════════ AC-7 ════════════════════════════════════════════


def test_ac7_premium_fuenfzehn_antworten_sechzehnte_verworfen_zaehler_getrennt(stub):
    """AC-7. GIVEN ein Premium-Konto mit vorhandenen Staenden in allen
    anderen Zaehlern / WHEN 16 Befehlsantworten per SMS gesendet werden /
    THEN gehen 15 hinaus, die 16. nicht; nur ``sms_reply`` bewegt sich (15),
    ``sms``, ``premium_sms`` und ``premium_sms_reply`` bleiben stehen.

    RED heute: ``send_command_reply_sms`` fehlt."""
    uid = kennung("prem")
    konto(uid, tier="premium", handy=HANDY_A)
    _zaehler_setzen(uid, sms=2, premium_sms=1, premium_sms_reply=4)

    _antworten(uid, 16)

    assert len(stub.an(_e164(HANDY_A))) == 15, stub.received
    stand = zaehler(uid)
    assert stand.get("sms_reply") == 15, stand
    assert (stand.get("sms"), stand.get("premium_sms"), stand.get("premium_sms_reply")) == (2, 1, 4), stand


def test_ac7_kontingent_je_konto_getrennt(stub):
    """Mandantentrennung: das erschoepfte Kontingent von A sperrt B nicht,
    B's Zaehler ist unabhaengig. RED heute: ``send_command_reply_sms`` fehlt."""
    anna, bert = kennung("anna"), kennung("bert")
    konto(anna, tier="standard", handy=HANDY_A)
    konto(bert, tier="standard", handy=HANDY_B)

    _antworten(anna, 11)
    _antworten(bert, 1)

    assert len(stub.an(_e164(HANDY_A))) == 10 and len(stub.an(_e164(HANDY_B))) == 1, stub.received
    assert zaehler(anna).get("sms_reply") == 10 and zaehler(bert).get("sms_reply") == 1


# ═══════════════════════════ AC-8 ════════════════════════════════════════════


def test_ac8_free_konto_bekommt_keine_antwort_sms(stub):
    """AC-8. GIVEN ein Free-Konto mit bestaetigter Handynummer / WHEN eine
    Befehlsantwort per SMS gesendet werden soll / THEN geht nichts hinaus und
    ``sms_reply`` bleibt 0 (keine Kosten).

    RED heute: ``send_command_reply_sms`` fehlt (AttributeError)."""
    uid = kennung("free")
    konto(uid, tier="free", handy=HANDY_A)

    _antworten(uid, 1)

    assert stub.received == [], stub.received
    assert not zaehler(uid).get("sms_reply"), zaehler(uid)


def test_ac8_waechter_free_konto_ueber_den_echten_eingang_ohne_versand(monkeypatch, stub):
    """AC-8 ueber den echten Eingang — Waechter, heute GRUEN (es wird heute
    gar nichts verarbeitet). Nach der Umsetzung: auch ein Free-Konto, dessen
    Befehl verarbeitet oder verworfen wird, loest keinen SMS- und keinen
    Premium-SMS-Versand aus."""
    from tests.unit.test_3652_sms_befehlseingang import ausgaenge_installieren, eingang, sms
    from tests.tdd.test_premium_sms_kommandopfad import _trip_anlegen

    aus = ausgaenge_installieren(monkeypatch)
    uid = kennung("free")
    konto(uid, tier="free", handy=HANDY_A)
    _trip_anlegen(uid, name="Hochtour Frei")

    eingang(monkeypatch, [sms(HANDY_A, "status")])

    assert stub.received == [], stub.received
    assert aus.je_kanal["premium_sms"] == [], aus
    assert not zaehler(uid).get("sms_reply"), zaehler(uid)


# ═══════════════════════════ AC-11 ═══════════════════════════════════════════


def test_ac11_gemeinsame_dienstnummer_konstante():
    """AC-11 (Quelle): eine gemeinsame Konstante fuer SMS und Premium-SMS
    statt zweier Duplikate. RED heute: ImportError."""
    from output.channels import premium_sms
    from output.channels.seven_io_base import SERVICE_SENDER_NUMBER

    assert SERVICE_SENDER_NUMBER == DIENSTNUMMER
    assert premium_sms.PREMIUM_SMS_SENDER == SERVICE_SENDER_NUMBER


def test_ac11_antwort_sms_kommt_von_der_dienstnummer(stub):
    """AC-11 (Antwort). RED heute: ``send_command_reply_sms`` fehlt."""
    uid = kennung("std")
    konto(uid, tier="standard", handy=HANDY_A)
    _antworten(uid, 1)
    assert [e.get("from") for e in stub.received] == [DIENSTNUMMER], stub.received


def test_ac11_alarm_sms_kommt_von_der_dienstnummer(stub):
    """AC-11 (Alarm) ueber den produktiven Alarmweg. RED heute: ohne
    ``GZ_SMS_FROM`` wird gar kein ``from`` gesendet (seven.io-Standard)."""
    uid = kennung("std")
    konto(uid, tier="standard", handy=HANDY_A)
    assert _alarm(uid) is True
    assert [e.get("from") for e in stub.received] == [DIENSTNUMMER], stub.received


def test_ac11_briefing_sms_kommt_von_der_dienstnummer(stub):
    """AC-11 (Briefing) ueber den echten Briefing-Versandweg
    (``_build_trip_report_request`` -> ``send_trip_report`` -> SMS-Kanal).
    RED heute: kein ``from`` im POST."""
    from tests.unit.test_premium_sms_versand import _dispatch

    uid = kennung("std")
    konto(uid, tier="standard", handy=HANDY_A)
    settings = _einstellungen(uid)
    _dispatch(uid, stub, send_sms=True, send_premium_sms=False, settings=settings)

    gesendet = stub.an(_e164(HANDY_A))
    assert len(gesendet) == 1, f"Vorbedingung: genau ein Briefing per SMS: {stub.received!r}"
    assert gesendet[0].get("from") == DIENSTNUMMER, gesendet[0]
    assert gesendet[0].get("from") != "Gregor"


# ═══════════════════════════ AC-12 ═══════════════════════════════════════════


def _staging(uid: str, **ueberschreiben) -> Settings:
    """Staging-Konfiguration: ``GZ_ENV=staging`` (with_user_profile zwingt
    dort den Testmodus mit Sandbox-Schluessel, ``config.py``)."""
    s = Settings(_env_file=None, env="staging", **ueberschreiben).with_user_profile(uid)
    assert s.is_test_mode and s.seven_api_key == STUB_KEY, "Vorbedingung Staging-Settings"
    return s


def test_ac12_staging_ohne_absender_einstellung_nie_prod_dienstnummer(stub):
    """AC-12 — Waechter, heute GRUEN: auf Staging traegt eine Alarm-SMS nie
    die Prod-Dienstnummer als Absender (sonst landeten Antworten im
    Prod-Journal). Bewacht die Umsetzung, die die Konstante setzt."""
    uid = kennung("stg")
    konto(uid, tier="standard", handy=HANDY_A)
    assert _alarm(uid, _staging(uid)) is True
    assert len(stub.received) == 1, stub.received
    assert stub.received[0].get("from") != DIENSTNUMMER, stub.received[0]


def test_ac12_staging_mit_versehentlich_gesetzter_prod_nummer_sendet_nicht_von_ihr(stub):
    """AC-12 (fail-closed). GIVEN Staging, dessen ``GZ_SMS_FROM``
    versehentlich die Prod-Dienstnummer traegt / WHEN eine SMS (Alarm und
    Antwort) gesendet wird / THEN ist der Absender NICHT die
    Prod-Dienstnummer.

    RED heute: ``sms_from`` wird ungeprueft als Absender gesetzt."""
    uid = kennung("stg")
    konto(uid, tier="standard", handy=HANDY_A)
    settings = _staging(uid, sms_from=DIENSTNUMMER)

    assert _alarm(uid, settings) is True
    assert len(stub.received) == 1, stub.received
    assert stub.received[0].get("from") != DIENSTNUMMER, stub.received[0]


# ═══════════════════════════ AC-13 ═══════════════════════════════════════════


@pytest.mark.parametrize("fehler", ["code", "http"])
def test_ac13_transportfehler_bucht_sms_reply_zurueck(stub, fehler):
    """AC-13. GIVEN ein Standard-Konto mit 4 erfolgreichen Antworten / WHEN
    die 5. am Gateway scheitert (seven.io-Fehlercode bzw. HTTP 500) / THEN
    steht ``sms_reply`` wieder auf 4 und der Alarm-Zaehler ist unveraendert;
    ein Fehler bricht den Aufrufer nicht ab.

    RED heute: ``send_command_reply_sms`` fehlt."""
    uid = kennung("std")
    konto(uid, tier="standard", handy=HANDY_A)
    _zaehler_setzen(uid, sms=2)
    _antworten(uid, 4)
    assert zaehler(uid).get("sms_reply") == 4, zaehler(uid)

    stub.fehler = fehler
    _antworten(uid, 1)

    stand = zaehler(uid)
    assert stand.get("sms_reply") == 4, f"AC-13: Reservierung zurueckgebucht: {stand}"
    assert stand.get("sms") == 2, stand
