"""TDD RED -- #3260 S2b2: Orts-Vergleich holt eine gescheiterte Mail nach (PO Variante C).

SPEC: docs/specs/modules/feat_3260_s2b2_orte_mail_nachholen.md (AC-1..AC-10); loest
``feat_3260_s2a_orte_zustellbilanz`` AC-8 und die Teilerfolg-Beschraenkung von
``feat_2587`` ab. Trip-Zwilling: ``test_feat_3260_s2b1_trip_mail_nachholen.py``.

RED heute: der Teilerfolg (Mail kaputt, Telegram zu) hinterlaesst keinen Vermerk; der
Nachholer kennt kein Kanalfeld (alle Kanaele, voller Erfolgsweg mit Anker/Status) und
verwirft bei Slot-Ausgang ``sent`` jeden Vermerk.

Kein Mock-Theater: Fixture ``aus`` (echte Ausgangsklassen, nur ``send`` am Netzrand
schaltbar gestoert) und Wetter-Naht aus dem S2a-Test. Einstieg ist der echte
stuendliche Lauf ``run_briefing_dispatch("vergleich", ...)`` (Zeitplan-Versand UND
Nachholer ``process_compare_pending_markers``); beobachtet wird echter Zustand im
isolierten Nutzerverzeichnis.
"""
# ruff: noqa: F811  (aus = geteilte Fixture als Testparameter)
from __future__ import annotations

import json
import uuid
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import pytest

from app.loader import get_data_dir, get_data_root
from tests.tdd import _handversand_fixtures as hv
from tests.tdd._compare_kette_fixtures import (
    TARGET_DATE, alle_orte, fixture_dict, preset_ablegen, preset_laden, settings_fuer,
)
from tests.tdd.test_feat_3260_s2a_orte_zustellbilanz import (  # noqa: F401 (Fixture)
    _historie, _kurz, _mail_to, _nutzer, _vermerke, aus,
)

D = TARGET_DATE
ALT = "2026-07-08T05:00:00+00:00"
KEIN_ANDERER = {"telegram": 0, "sms": 0, "premium_sms": 0}


def _vergleich(uid: str, stamm: str, **extra) -> str:
    roh = fixture_dict("basis")
    roh.update({"id": f"vgl-{stamm}-{uuid.uuid4().hex[:6]}", "name": f"Vergleich {stamm}",
                "send_telegram": True, "send_sms": True, "send_premium_sms": True, **extra})
    preset_ablegen(uid, roh)
    return roh["id"]


def _vermerk(pid: str, *, mail_only=True, rt="morning", tag=D, stunde=7, attempts=0) -> dict:
    e = {"kind": "vergleich", "preset_id": pid, "report_type": rt, "date": tag.isoformat(),
         "slot_hour": stunde, "slot_minute": 0, "reason": "dispatch_error",
         "failed_segment_ids": [], "attempts": attempts, "created_at": ALT}
    if mail_only:
        e["channels"] = ["email"]
    return e


def _ablage(uid: str, *eintraege: dict) -> None:
    pfad = get_data_dir(uid) / "pending_briefings.json"
    pfad.write_text(json.dumps({"entries": list(eintraege)}, indent=2), encoding="utf-8")


def _lauf(uid: str, stunde: int):
    """Der echte stuendliche Compare-Lauf um ``stunde`` Uhr Ortszeit (Wien) am Tag D."""
    from services.dispatch_orchestrator import run_briefing_dispatch

    jetzt = datetime(D.year, D.month, D.day, stunde, tzinfo=ZoneInfo("Europe/Vienna"))
    return tuple(run_briefing_dispatch("vergleich", uid, jetzt.astimezone(timezone.utc),
                                       data_root=str(get_data_root())))


def _nicht_mail(aus) -> dict:
    return {k: aus.versuche[k] for k in KEIN_ANDERER}


def _mail_text(aus) -> str:
    return " ".join(str(m.get(k) or "") for m in aus.mit.sendungen("email")
                    for k in ("subject", "plain_text_body", "body"))


def test_ac1_teilerfolg_im_zeitplan_hinterlaesst_mail_only_vermerk_und_raeumt_vollen(aus):
    """AC-1: GIVEN alter voller Vermerk desselben Slots, Mail kaputt, Telegram zu / WHEN
    Zeitplan-Lauf 07:00 / THEN genau ein Vermerk mit ``channels == ["email"]``."""
    uid = _nutzer()
    pid = _vergleich(uid, "ac1", send_sms=False, send_premium_sms=False)
    _ablage(uid, _vermerk(pid, mail_only=False))
    aus.stoerung.add("email")

    _lauf(uid, 7)

    # ADR-0133 (#3710): Kopf + je Ort (2) eine Nachricht, alle an DIESEN Nutzer.
    assert aus.mit.empfaenger("telegram") == [f"chat-{uid}"] * 3, _kurz(aus.mit)
    vermerke = _vermerke(uid, pid)
    assert len(vermerke) == 1, f"Genau ein Mail-only-Vermerk erwartet (AC-1): {vermerke!r}"
    assert vermerke[0].get("channels") == ["email"], f"Nicht Mail-only: {vermerke!r}"
    assert vermerke[0].get("created_at") != ALT, f"Alter voller Vermerk nicht geraeumt: {vermerke!r}"
    assert (vermerke[0]["report_type"], vermerke[0]["date"]) == ("morning", D.isoformat())


def test_ac2_nachholer_schickt_nur_die_mail_mit_hinweis(aus):
    """AC-2: GIVEN Mail-only-Vermerk, alle vier Kanaele an / WHEN Vorlauf 10:00 / THEN nur
    eine Mail mit 'Nachgeliefert', Vermerk weg, Historie genau ein Eintrag nur email."""
    uid = _nutzer()
    pid = _vergleich(uid, "ac2")
    _ablage(uid, _vermerk(pid))

    _lauf(uid, 10)

    assert _nicht_mail(aus) == KEIN_ANDERER, f"Doppelversand (AC-2): {_kurz(aus.mit)}"
    assert aus.mit.empfaenger("email") == [_mail_to(uid)], _kurz(aus.mit)
    assert "nachgeliefert" in _mail_text(aus).lower(), "Kein Nachgeliefert-Hinweis (AC-2)"
    assert _vermerke(uid, pid) == [], _vermerke(uid, pid)
    assert [e.get("channels") for e in _historie(uid)] == [["email"]], _historie(uid)


def test_ac3_mail_nachholen_ohne_anker_alarm_warnungs_oder_status_wirkung(aus, monkeypatch):
    """AC-3: GIVEN Mail-only-Vermerk, Melde-Gedaechtnis, amtliche Warnung im Wetter / WHEN
    Nachholen / THEN Anker, Gedaechtnis, Briefing-Zeitstempel, first_briefing, Status gleich."""
    import services.comparison_engine as ce_mod
    import services.scheduler_dispatch_service as sds_mod
    from services.alert_state import AlertStateService
    from tests.tdd.test_briefing_anchor_survives_dispatch_failure import _official_alert_today

    basis, anker = ce_mod.ComparisonEngine, []

    class _MitWarnung(basis):
        @staticmethod
        def run(*args, **kwargs):
            ergebnis = basis.run(*args, **kwargs)
            for lr in ergebnis.locations:
                lr.official_alerts = [_official_alert_today()]
            return ergebnis

    monkeypatch.setattr(ce_mod, "ComparisonEngine", _MitWarnung)
    monkeypatch.setattr(sds_mod, "_write_compare_alert_snapshots", lambda *a, **k: anker.append(a))
    uid = _nutzer()
    pid = _vergleich(uid, "ac3")
    _ablage(uid, _vermerk(pid))
    gedaechtnis = {"gust_max_kmh": {"last_reported_value": 42.0, "reported_at": "x"}}
    for lid in ("loc-ibk", "loc-bz"):
        AlertStateService(user_id=uid).save(f"{pid}:{lid}", dict(gedaechtnis))
    preset_vorher = preset_laden(uid, pid)
    zeitstempel = get_data_dir(uid) / "briefing_anchor.json"
    zeitstempel_vorher = zeitstempel.read_text() if zeitstempel.exists() else None

    _lauf(uid, 10)

    assert len(aus.mit.sendungen("email")) == 1, f"Vorbedingung Nachhol-Mail: {_kurz(aus.mit)}"
    assert anker == [], f"Alarm-Anker geschrieben (AC-3): {anker!r}"
    for lid in ("loc-ibk", "loc-bz"):
        assert AlertStateService(user_id=uid).load(f"{pid}:{lid}") == gedaechtnis, (
            f"Melde-Gedaechtnis/Warnungs-Stand {lid} veraendert (AC-3)")
    assert (zeitstempel.read_text() if zeitstempel.exists() else None) == zeitstempel_vorher
    assert not (get_data_dir(uid) / "first_briefing.json").exists(), "first_briefing (AC-3)"
    nachher = preset_laden(uid, pid)
    for feld in ("letzter_versand", "top_ort_letzter_versand"):
        assert nachher.get(feld) == preset_vorher.get(feld), f"Preset-Status {feld} (AC-3)"


def test_ac4_erneut_scheiternde_nachhol_mail_haelt_mail_only_vermerk(aus):
    """AC-4: GIVEN Mail-only-Vermerk, Mail kaputt / WHEN Nachholen / THEN Mail-only-Vermerk
    mit altem ``created_at``, attempts 1, kein anderer Kanal versucht."""
    uid = _nutzer()
    pid = _vergleich(uid, "ac4")
    _ablage(uid, _vermerk(pid))
    aus.stoerung.add("email")

    _lauf(uid, 10)

    assert _nicht_mail(aus) == KEIN_ANDERER, f"Andere Kanaele versucht (AC-4): {aus.versuche!r}"
    vermerke = _vermerke(uid, pid)
    assert len(vermerke) == 1, f"Genau ein Vermerk (AC-4): {vermerke!r}"
    assert vermerke[0].get("channels") == ["email"], f"Nicht Mail-only: {vermerke!r}"
    assert vermerke[0].get("created_at") == ALT and vermerke[0].get("attempts") == 1, vermerke


@pytest.mark.parametrize("abschalten", ["send_email_false", "ohne_mail_to"])
def test_ac5_mail_abgeschaltet_vermerk_wird_neutral_verworfen(aus, abschalten):
    """AC-5: GIVEN Mail-only-Vermerk, Mail im Abo aus bzw. kein mail_to / WHEN Nachholen /
    THEN nichts gesendet, Vermerk weg, Lauf zaehlt (0, 0)."""
    uid = _nutzer()
    pid = _vergleich(uid, "ac5", **({"send_email": False} if abschalten == "send_email_false"
                                    else {}))
    if abschalten == "ohne_mail_to":
        hv.profil_ohne_mail_to(uid)
    _ablage(uid, _vermerk(pid))

    ergebnis = _lauf(uid, 10)

    assert sum(aus.versuche.values()) == 0, f"Es wurde gesendet (AC-5): {_kurz(aus.mit)}"
    assert _vermerke(uid, pid) == [], _vermerke(uid, pid)
    assert ergebnis == (0, 0), f"Neutral zaehlen (AC-5): {ergebnis!r}"


@pytest.mark.parametrize("fall", ["zieltag_vorbei", "pausiert", "geloescht", "abgelaufen"])
def test_ac6_mail_only_vermerk_wird_wie_bisher_verworfen(aus, fall):
    """AC-6 (Regressionsschutz): Zieltag vorbei, pausiert, geloescht, abgelaufen ⇒ drop."""
    uid = _nutzer()
    extra = {"pausiert": {"paused_at": "2026-07-01T00:00:00Z"},
             "abgelaufen": {"end_date": "2026-01-01"}}.get(fall, {})
    pid = _vergleich(uid, f"ac6-{fall}", **extra)
    if fall == "geloescht":
        (get_data_dir(uid) / "briefings" / f"{pid}.json").unlink()
    _ablage(uid, _vermerk(pid, tag=D - timedelta(days=1) if fall == "zieltag_vorbei" else D))

    _lauf(uid, 10)

    assert sum(aus.versuche.values()) == 0, f"Verworfener Vermerk sendet: {_kurz(aus.mit)}"
    assert _vermerke(uid, pid) == [], f"Nicht verworfen ({fall}): {_vermerke(uid, pid)!r}"


def test_ac6_faelliger_regulaerer_slot_wartet_vermerk_bleibt(aus):
    """AC-6 (Regressionsschutz): regulaerer Slot desselben Zieltags faellig ⇒ wait."""
    from services.scheduler_dispatch_service import process_compare_pending_markers

    uid = _nutzer()
    pid = _vergleich(uid, "ac6-wait")
    _ablage(uid, _vermerk(pid))
    preset = preset_laden(uid, pid)
    jetzt = datetime(D.year, D.month, D.day, 7, tzinfo=ZoneInfo("Europe/Vienna"))

    ergebnis = process_compare_pending_markers(
        [preset], uid, str(get_data_root()), settings_fuer(uid),
        jetzt.astimezone(timezone.utc), alle_orte(uid), [(preset, D, 0)])

    assert ergebnis == (0, 0) and sum(aus.versuche.values()) == 0, aus.versuche
    assert [e.get("channels") for e in _vermerke(uid, pid)] == [["email"]], _vermerke(uid, pid)


@pytest.mark.parametrize("mail_only", [False, True], ids=["voller_verworfen", "mail_only_nachgeholt"])
def test_ac7_slot_ausgang_sent(aus, mail_only):
    """AC-7: GIVEN Slot-Speicher 'sent' (#1777) / WHEN Nachholen / THEN voller Vermerk
    verworfen ohne Versand, Mail-only-Vermerk dagegen nur per Mail nachgeholt."""
    from services.briefing_slots import compare_slot_store

    uid = _nutzer()
    pid = _vergleich(uid, "ac7")
    _ablage(uid, _vermerk(pid, mail_only=mail_only))
    compare_slot_store(uid).record_outcome(pid, "morning", D, "sent")

    _lauf(uid, 10)

    assert _vermerke(uid, pid) == [], _vermerke(uid, pid)
    assert _nicht_mail(aus) == KEIN_ANDERER, f"Andere Kanaele (AC-7): {_kurz(aus.mit)}"
    erwartet = [_mail_to(uid)] if mail_only else []
    assert aus.mit.empfaenger("email") == erwartet, f"AC-7 ({mail_only=}): {_kurz(aus.mit)}"


def test_ac8_voller_vermerk_gewinnt_gegen_mail_only_im_selben_zieltag(aus):
    """AC-8: GIVEN Mail-only (07:00, frueher) und voller Vermerk (18:00) fuer Preset/D /
    WHEN Nachholen / THEN genau ein Versand ueber ALLE Kanaele, beide Vermerke weg."""
    uid = _nutzer()
    pid = _vergleich(uid, "ac8", evening_enabled=True, evening_time="18:00:00")
    _ablage(uid, _vermerk(pid), _vermerk(pid, mail_only=False, rt="evening", stunde=18))

    _lauf(uid, 10)

    # Premium-SMS stellt in diesem Aufbau (Lauf-Zeit 2026-07) nicht zu; Mail/Telegram/SMS genuegen.
    # ADR-0133 (#3710): einmal Telegram = Kopf + je Ort (2) eine Nachricht.
    for kanal, anzahl in (("email", 1), ("telegram", 3), ("sms", 1)):
        assert len(aus.mit.sendungen(kanal)) == anzahl, f"{kanal} nicht genau einmal: {_kurz(aus.mit)}"
    assert _vermerke(uid, pid) == [], _vermerke(uid, pid)


def test_ac9_handversand_mit_mailausfall_hinterlaesst_keinen_vermerk(aus):
    """AC-9 (Bestand on_demand): Handversand, Mail kaputt, Telegram zu ⇒ kein Vermerk."""
    uid = _nutzer()
    pid = _vergleich(uid, "ac9", send_sms=False, send_premium_sms=False)
    aus.stoerung.add("email")

    r = hv.neu_senden(hv.client(), pid, uid, "vergleich")

    assert r.status_code == 200 and aus.mit.empfaenger("telegram"), (r.status_code, _kurz(aus.mit))
    assert _vermerke(uid, pid) == [], f"Handversand vermerkt (AC-9): {_vermerke(uid, pid)!r}"


def test_ac10_vermerk_und_nachholen_nur_bei_nutzer_a(aus):
    """AC-10: GIVEN A und B, bei A scheitert die Mail im Zeitplan / WHEN Nachholer B, dann A /
    THEN Vermerk nur bei A, B unveraendert ohne Versand, Nachhol-Mail nur an A."""
    a, b = _nutzer(), _nutzer()
    assert a != b and "default" not in (a, b)
    pid_a = _vergleich(a, "ac10-a", send_sms=False, send_premium_sms=False)
    pid_b = _vergleich(b, "ac10-b", send_sms=False, send_premium_sms=False)
    aus.mail_kaputt_fuer.add(a)
    _lauf(a, 7)
    _lauf(b, 7)
    aus.mail_kaputt_fuer.clear()

    assert [e.get("channels") for e in _vermerke(a, pid_a)] == [["email"]], _vermerke(a, pid_a)
    b_ablage, b_historie = _vermerke(b, pid_b), _historie(b)
    assert b_ablage == [], b_ablage
    aus.mit.leeren()
    _lauf(b, 10)
    assert aus.mit.kanaele == [], f"B's Nachholer hat gesendet: {_kurz(aus.mit)}"

    _lauf(a, 10)
    assert aus.mit.empfaenger("email") == [_mail_to(a)], _kurz(aus.mit)
    assert aus.mit.empfaenger("telegram") == [], f"Doppelversand bei A: {_kurz(aus.mit)}"
    assert _vermerke(a, pid_a) == [] and _vermerke(b, pid_b) == b_ablage
    assert _historie(b) == b_historie, "B's Historie veraendert (AC-10)"


def test_ac3_ac4_scheiternde_nachhol_mail_ohne_anker_und_gedaechtnis_wirkung(aus, monkeypatch):
    """AC-3 + AC-4 (Adversary F001): GIVEN Mail-only-Vermerk, Melde-Gedaechtnis, Mail kaputt /
    WHEN Nachholen wirft im Versand / THEN Anker, Gedaechtnis, Briefing-Zeitstempel gleich,
    Vermerk bleibt Mail-only mit attempts+1 -- auch der Ausnahme-Zweig gehoert dem Briefing."""
    import services.scheduler_dispatch_service as sds_mod
    from services.alert_state import AlertStateService

    anker = []
    monkeypatch.setattr(sds_mod, "_write_compare_alert_snapshots", lambda *a, **k: anker.append(a))
    uid = _nutzer()
    pid = _vergleich(uid, "f001")
    _ablage(uid, _vermerk(pid, attempts=2))
    gedaechtnis = {"gust_max_kmh": {"last_reported_value": 42.0, "reported_at": "x"}}
    for lid in ("loc-ibk", "loc-bz"):
        AlertStateService(user_id=uid).save(f"{pid}:{lid}", dict(gedaechtnis))
    zeitstempel = get_data_dir(uid) / "briefing_anchor.json"
    zeitstempel_vorher = zeitstempel.read_text() if zeitstempel.exists() else None
    aus.stoerung.add("email")

    _lauf(uid, 10)

    assert aus.versuche["email"] == 1, f"Vorbedingung Nachhol-Versuch: {aus.versuche!r}"
    assert anker == [], f"Alarm-Anker im Ausnahme-Zweig geschrieben (AC-3): {anker!r}"
    for lid in ("loc-ibk", "loc-bz"):
        assert AlertStateService(user_id=uid).load(f"{pid}:{lid}") == gedaechtnis, (
            f"Melde-Gedaechtnis {lid} im Ausnahme-Zweig zurueckgesetzt (AC-3)")
    assert (zeitstempel.read_text() if zeitstempel.exists() else None) == zeitstempel_vorher
    vermerke = _vermerke(uid, pid)
    assert [e.get("channels") for e in vermerke] == [["email"]], vermerke
    assert vermerke[0].get("created_at") == ALT and vermerke[0].get("attempts") == 3, vermerke
