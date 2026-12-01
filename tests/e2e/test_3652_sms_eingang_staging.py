"""Live-Schicht (nur ``/e2e-verify``): normale SMS als Befehlseingang auf STAGING.

Issue #3652 (Epic #3584). SPEC: docs/specs/modules/feat_3652_sms_befehlseingang.md
AC-1 (echter Eingang, Antwort kommt an), AC-11 (Empfang: Absender ist die
Dienstnummer-Strecke, nie "Gregor"), AC-12 (Staging-Antwort nie von der
Prod-Dienstnummer).

Die zweite seven.io-Nummer spielt das Handy des Prueferkontos: sie ist auf
Staging die BESTAETIGTE Handynummer des Prueferkontos (``sms_verified_number
== sms_to``, SMS-Tarif, aktiver Trip). Der Test schickt von ihr "status" an
die Staging-Eingangsnummer und liest die Antwort im seven.io-Journal der
zweiten Nummer selbst ab (Vorbild ``tests/tdd/test_premium_sms_empfang_live.py``).

Laeuft NIE automatisch: Marker ``live`` + ``staging`` (per ``pyproject.toml``
deselektiert) PLUS zweistufiges Opt-in ``GZ_STAGING_E2E=1`` und
``GZ_SMS_LIVE_DIALOG=1`` (kostet echte SMS). Nummern und Schluessel kommen
ausschliesslich aus der Umgebung, nie aus Spec-/Testtext:

- ``GZ_SEVEN_API_KEY``                 seven.io-Zugang (Journal lesen, Senden)
- ``GZ_SMS_E2E_FROM_NUMBER``           zweite seven.io-Nummer (Handy des Prueferkontos)
- ``GZ_SMS_E2E_TARGET_NUMBER``         Staging-Eingangsnummer (Dienstnummer-Strecke von Staging)
- ``GZ_SMS_E2E_PROD_SERVICE_NUMBER``   optional, Default = oeffentliche Prod-Dienstnummer

Bekannte Falle (Memory, gemessen 26.09.2026, #2417): mit dem Prod-Zugang ersetzt
seven.io den Absender der zweiten Nummer im Ausgangsjournal durch ``InfoSMS``.
Deshalb prueft der Test VOR dem Warten, ob ``from`` im Ausgangsjournal erhalten
blieb, und bricht sonst mit einem klaren Befund ab (keine weiteren bezahlten SMS).
"""
from __future__ import annotations

import os
import time

import httpx
import pytest

from tests.tdd._gsm7_charset import assert_gsm7_clean

SEND_URL = "https://gateway.seven.io/api/sms"
JOURNAL_INBOUND_URL = "https://gateway.seven.io/api/journal/inbound"
JOURNAL_OUTBOUND_URL = "https://gateway.seven.io/api/journal/outbound"
PROD_DIENSTNUMMER_DEFAULT = "4916092172595"  # oeffentlich (#1676)
GRENZE = 153

_POLL_ZYKLEN = 6
_POLL_INTERVALL_SEKUNDEN = 2 * 60  # 12 Min Gesamtfrist (Poll-Takt */5 + Push-Weg)


def _aktiviert() -> bool:
    if os.environ.get("GZ_STAGING_E2E") != "1" or os.environ.get("GZ_SMS_LIVE_DIALOG") != "1":
        return False
    return all(os.environ.get(k) for k in (
        "GZ_SEVEN_API_KEY", "GZ_SMS_E2E_FROM_NUMBER", "GZ_SMS_E2E_TARGET_NUMBER"))


pytestmark = [
    pytest.mark.live,
    pytest.mark.staging,
    pytest.mark.skipif(
        not _aktiviert(),
        reason=(
            "Staging-Live-Dialog normale SMS: nur /e2e-verify mit GZ_STAGING_E2E=1, "
            "GZ_SMS_LIVE_DIALOG=1 und GZ_SEVEN_API_KEY/GZ_SMS_E2E_FROM_NUMBER/"
            "GZ_SMS_E2E_TARGET_NUMBER (kostet echte SMS)"
        ),
    ),
]


def _key() -> str:
    return os.environ["GZ_SEVEN_API_KEY"]


def _handy() -> str:
    return os.environ["GZ_SMS_E2E_FROM_NUMBER"].lstrip("+")


def _ziel() -> str:
    return os.environ["GZ_SMS_E2E_TARGET_NUMBER"].lstrip("+")


def _prod_dienstnummer() -> str:
    return os.environ.get("GZ_SMS_E2E_PROD_SERVICE_NUMBER", PROD_DIENSTNUMMER_DEFAULT).lstrip("+")


def _journal(url: str) -> list[dict]:
    antwort = httpx.get(url, headers={"X-Api-Key": _key()}, params={"limit": 100}, timeout=15)
    assert antwort.status_code == 200, f"{url}: HTTP {antwort.status_code} (Befund, kein Flake)"
    return antwort.json() or []


def _max_id(eintraege: list[dict]) -> int:
    return max((int(e.get("id", 0)) for e in eintraege), default=0)


def _senden(text: str) -> None:
    antwort = httpx.post(
        SEND_URL, headers={"X-Api-Key": _key()},
        data={"to": _ziel(), "from": _handy(), "text": text}, timeout=15,
    )
    assert antwort.status_code == 200 and antwort.text.strip() == "100", (
        f"Senden von der zweiten Nummer fehlgeschlagen: HTTP {antwort.status_code} "
        f"{antwort.text[:200]!r}")


def _absender_blieb_erhalten(nach_id: int) -> None:
    """Falle InfoSMS: bleibt ``from`` im Ausgangsjournal nicht die zweite
    Nummer, kann Staging den Absender nie zuordnen — sofort stoppen."""
    eigene = [e for e in _journal(JOURNAL_OUTBOUND_URL)
              if int(e.get("id", 0)) > nach_id and (e.get("to") or "").lstrip("+") == _ziel()]
    assert eigene, "Ausgangsjournal zeigt die Befehls-SMS nicht (Befund, Stufe 1)"
    absender = (eigene[-1].get("from") or "").lstrip("+")
    assert absender == _handy(), (
        f"seven.io hat den Absender ersetzt ({absender!r} statt der zweiten Nummer) -- "
        "Staging kann die Nachricht keinem Konto zuordnen. Befund wie #2417 (InfoSMS), "
        "kein Flake; keine weiteren bezahlten SMS senden.")


def _warte_auf_antwort(nach_id: int) -> dict:
    letzter: list[dict] = []
    for versuch in range(_POLL_ZYKLEN):
        letzter = _journal(JOURNAL_INBOUND_URL)
        treffer = [e for e in letzter
                   if (e.get("to") or "").lstrip("+") == _handy() and int(e.get("id", 0)) > nach_id]
        if treffer:
            return sorted(treffer, key=lambda e: int(e["id"]))[0]
        if versuch < _POLL_ZYKLEN - 1:
            time.sleep(_POLL_INTERVALL_SEKUNDEN)
    raise AssertionError(
        "AC-1: keine Antwort-SMS an der zweiten Nummer innerhalb der Frist -- stufenweise "
        "pruefen: Ausgangsjournal, Eingang an der Staging-Nummer, Staging-Log "
        f"(premium_sms_poll). Letzter Journal-Stand: {letzter[-5:]!r}")


def test_ac1_ac11_ac12_status_per_sms_wird_per_sms_beantwortet():
    """AC-1: "status" von der bestaetigten Handynummer des Prueferkontos an die
    Staging-Eingangsnummer -> Antwort-SMS kommt auf derselben Nummer an.
    AC-11: Absender der Antwort ist die Dienstnummer-Strecke (beantwortbar),
    nie ein Name wie "Gregor". AC-12: auf Staging nie die Prod-Dienstnummer.
    AC-10: Antwort <= 153 Zeichen, GSM-7-rein."""
    assert _ziel() != _prod_dienstnummer(), (
        "AC-12 Vorbedingung: die Staging-Eingangsstrecke darf nicht die Prod-Dienstnummer sein")
    start_eingang = _max_id(_journal(JOURNAL_INBOUND_URL))
    start_ausgang = _max_id(_journal(JOURNAL_OUTBOUND_URL))

    _senden("status")
    time.sleep(10)
    _absender_blieb_erhalten(start_ausgang)

    antwort = _warte_auf_antwort(start_eingang)
    text = antwort.get("text") or ""
    absender = (antwort.get("from") or "").lstrip("+")

    assert absender.isdigit(), f"AC-11: Absender muss eine beantwortbare Nummer sein, ist {absender!r}"
    assert absender.lower() != "gregor"
    assert absender == _ziel(), f"AC-11: Antwort kommt von der Eingangsstrecke {_ziel()!r}, nicht {absender!r}"
    assert absender != _prod_dienstnummer(), (
        f"AC-12: Staging-Antwort von der Prod-Dienstnummer {absender!r}")
    assert text.strip(), "AC-1: leere Antwort"
    assert len(text) <= GRENZE, f"AC-10: {len(text)} > {GRENZE}: {text!r}"
    assert_gsm7_clean(text, "Antwort-SMS status")
