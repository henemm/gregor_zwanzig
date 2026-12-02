"""Live-Schicht: normale SMS als Befehlseingang in PRODUKTION (AC-1).

Issue #3652 (Epic #3584). SPEC: docs/specs/modules/feat_3652_sms_befehlseingang.md
AC-1 (echter Eingang, Antwort kommt an), AC-11 (Absender der Antwort ist die
Dienstnummer, nie "Gregor"), AC-10 (<= 153 Zeichen, GSM-7-rein).

Warum Produktion und nicht Staging (Adversary F010, Tech-Lead-Entscheidung):
Staging hat keinen Eingangsweg -- der Journal-Poll laeuft ausserhalb der
Produktion nur als Trockenlauf (kein Befehl, kein Versand), die Dienstnummer
ist die Prod-Nummer, und Staging darf das Prod-Journal nie verarbeiten.
Deshalb gilt wie beim Premium-Dialog (``tests/tdd/test_premium_sms_empfang_live.py``,
AC-27): **Pflichtschritt NACH dem Prod-Deploy, VOR dem Issue-Close**, nie Teil
der normalen Test-/CI-Ausfuehrung. AC-12 (Staging sendet nie von der
Prod-Nummer) bleibt im Kern nachgewiesen
(``tests/unit/test_3652_sms_antwort_kontingent.py::test_ac12_*``).

Ablauf (nur ueber die echten Wege, kein Schreiben an ``user.json`` vorbei an Go):

1. Login mit dem Prod-Pruefkonto. Vorbedingung: SMS-Tarif (standard/premium),
   ein aktiver Trip, KEINE eigene Handynummer (``sms_to`` leer). Ist eine
   Nummer eingetragen, bricht der Test VOR jeder Aenderung ab -- eine fremde
   bestaetigte Nummer liesse sich nicht ohne neuen Code zurueckholen.
2. Die zweite seven.io-Nummer wird ueber ``PUT /api/auth/profile`` als
   Handynummer eingetragen; Go schickt den Bestaetigungscode per SMS an sie,
   der Test liest ihn im seven.io-Eingangsjournal und loest ihn ueber
   ``POST /api/auth/sms/verify`` ein.
3. Von der zweiten Nummer geht "status" an die Dienstnummer; die Antwort muss
   im Eingangsjournal der zweiten Nummer ankommen.
4. ``finally``: ``PUT /api/auth/profile {"sms_to": ""}`` -- Go raeumt Nummer,
   Bestaetigung und Code vollstaendig ab (Read-Modify-Write im Go-Store, nur
   dieses Feld). Danach wird der Vorzustand (keine Handynummer) geprueft.

Wechselwirkung (bewusst nur fuer die Testdauer): Die zweite Nummer ist die
Premium-Rueckadresse des PO-Kontos (Garmin-Rolle im Premium-Dialog). Waehrend
sie hier als bestaetigte Handynummer gilt, schlaegt sie laut AC-4 die
Garmin-Zuordnung -- der Premium-Dialog darf deshalb NICHT gleichzeitig laufen.
Nach Schritt 4 gilt wieder die Garmin-Zuordnung.

Laeuft NIE automatisch: Marker ``live`` (per ``pyproject.toml`` deselektiert)
PLUS Opt-in ``GZ_SMS_LIVE_DIALOG=1`` (kostet echte SMS: 1 Code + 1 Befehl +
1 Antwort). Nummern, Zugaenge und Schluessel kommen ausschliesslich aus der
Umgebung, nie aus Spec-/Testtext:

- ``GZ_SEVEN_API_KEY``              seven.io-Produktivzugang (Journal lesen, Senden)
- ``GZ_SMS_LIVE_FROM_NUMBER``       zweite seven.io-Nummer (Handy des Pruefkontos)
- ``GZ_SMS_LIVE_PRUEFKONTO_USER``   Prod-Pruefkonto (nie ein echter Nutzer)
- ``GZ_SMS_LIVE_PRUEFKONTO_PASSWORD``
- ``GZ_SMS_LIVE_BASE_URL``          optional, Default ``https://gregor20.henemm.com``

Bekannte Falle (Memory, gemessen 26.09.2026, #2417): mit dem Prod-Zugang
ersetzt seven.io den Absender der zweiten Nummer im Ausgangsjournal durch
``InfoSMS``. Der Test prueft das VOR dem Warten und bricht sonst mit einem
klaren Befund ab (keine weiteren bezahlten SMS); die Nummer wird trotzdem
im ``finally`` wieder ausgetragen.
"""
from __future__ import annotations

import os
import re
import time

import httpx
import pytest

from services.inbound_sms_reader import SERVICE_NUMBER
from tests.tdd._gsm7_charset import assert_gsm7_clean

SEND_URL = "https://gateway.seven.io/api/sms"
JOURNAL_INBOUND_URL = "https://gateway.seven.io/api/journal/inbound"
JOURNAL_OUTBOUND_URL = "https://gateway.seven.io/api/journal/outbound"
BASE_URL_DEFAULT = "https://gregor20.henemm.com"
GRENZE = 153

_POLL_ZYKLEN = 3
_POLL_INTERVALL_SEKUNDEN = 5 * 60  # 15 Min Gesamtfrist wie AC-27 (Poll-Takt + Push-Weg)
_CODE_ZYKLEN = 12
_CODE_INTERVALL_SEKUNDEN = 10  # Bestaetigungscode: bis 2 Min (gilt 10 Min)

_ENV_PFLICHT = (
    "GZ_SEVEN_API_KEY", "GZ_SMS_LIVE_FROM_NUMBER",
    "GZ_SMS_LIVE_PRUEFKONTO_USER", "GZ_SMS_LIVE_PRUEFKONTO_PASSWORD",
)


def _aktiviert() -> bool:
    if os.environ.get("GZ_SMS_LIVE_DIALOG") != "1":
        return False
    return all(os.environ.get(k) for k in _ENV_PFLICHT)


pytestmark = [
    pytest.mark.live,
    pytest.mark.skipif(
        not _aktiviert(),
        reason=(
            "Prod-Live-Dialog normale SMS (AC-1): Pflichtschritt NACH dem Prod-Deploy, "
            "nur mit GZ_SMS_LIVE_DIALOG=1 und " + "/".join(_ENV_PFLICHT)
            + " (kostet echte SMS; nie parallel zum Premium-Dialog)"
        ),
    ),
]


def _key() -> str:
    return os.environ["GZ_SEVEN_API_KEY"]


def _handy() -> str:
    """Journal-Form der zweiten Nummer (nur Ziffern)."""
    return os.environ["GZ_SMS_LIVE_FROM_NUMBER"].lstrip("+")


def _basis() -> str:
    return os.environ.get("GZ_SMS_LIVE_BASE_URL", BASE_URL_DEFAULT).rstrip("/")


def _journal(url: str) -> list[dict]:
    antwort = httpx.get(url, headers={"X-Api-Key": _key()}, params={"limit": 100}, timeout=15)
    assert antwort.status_code == 200, f"{url}: HTTP {antwort.status_code} (Befund, kein Flake)"
    return antwort.json() or []


def _max_id(eintraege: list[dict]) -> int:
    return max((int(e.get("id", 0)) for e in eintraege), default=0)


def _neu_an_handy(nach_id: int) -> list[dict]:
    return sorted(
        (e for e in _journal(JOURNAL_INBOUND_URL)
         if (e.get("to") or "").lstrip("+") == _handy() and int(e.get("id", 0)) > nach_id),
        key=lambda e: int(e["id"]),
    )


def _login() -> httpx.Client:
    client = httpx.Client(base_url=_basis(), timeout=20)
    antwort = client.post("/api/auth/login", json={
        "username": os.environ["GZ_SMS_LIVE_PRUEFKONTO_USER"],
        "password": os.environ["GZ_SMS_LIVE_PRUEFKONTO_PASSWORD"],
    })
    assert antwort.status_code == 200, f"Login Pruefkonto: HTTP {antwort.status_code}"
    return client


def _profil(client: httpx.Client) -> dict:
    antwort = client.get("/api/auth/profile")
    assert antwort.status_code == 200, f"Profil lesen: HTTP {antwort.status_code}"
    return antwort.json()


def _sms_nummer_setzen(client: httpx.Client, nummer: str) -> dict:
    """Nur das Feld ``sms_to`` -- Go aendert genau dieses (Read-Modify-Write)."""
    antwort = client.put("/api/auth/profile", json={"sms_to": nummer})
    assert antwort.status_code == 200, (
        f"sms_to={'leer' if not nummer else 'zweite Nummer'}: HTTP {antwort.status_code} "
        f"{antwort.text[:200]!r}")
    return antwort.json()


def _bestaetigen(client: httpx.Client, nach_id: int) -> None:
    for _ in range(_CODE_ZYKLEN):
        for eintrag in _neu_an_handy(nach_id):
            treffer = re.search(r"\b(\d{6})\b", eintrag.get("text") or "")
            if treffer:
                antwort = client.post("/api/auth/sms/verify", json={"code": treffer.group(1)})
                assert antwort.status_code == 200, (
                    f"Code einloesen: HTTP {antwort.status_code} {antwort.text[:200]!r}")
                assert _profil(client).get("sms_verified") is True, "Nummer nicht bestaetigt"
                return
        time.sleep(_CODE_INTERVALL_SEKUNDEN)
    raise AssertionError("Bestaetigungscode kam nicht an der zweiten Nummer an (Befund)")


def _senden(text: str) -> None:
    antwort = httpx.post(
        SEND_URL, headers={"X-Api-Key": _key()},
        data={"to": SERVICE_NUMBER, "from": _handy(), "text": text}, timeout=15,
    )
    assert antwort.status_code == 200 and antwort.text.strip() == "100", (
        f"Senden von der zweiten Nummer fehlgeschlagen: HTTP {antwort.status_code} "
        f"{antwort.text[:200]!r}")


def _absender_blieb_erhalten(nach_id: int) -> None:
    """Falle InfoSMS: bleibt ``from`` nicht die zweite Nummer, kann Prod den
    Absender nie zuordnen -- sofort stoppen."""
    eigene = [e for e in _journal(JOURNAL_OUTBOUND_URL)
              if int(e.get("id", 0)) > nach_id
              and (e.get("to") or "").lstrip("+") == SERVICE_NUMBER]
    assert eigene, "Ausgangsjournal zeigt die Befehls-SMS nicht (Befund, Stufe 1)"
    absender = (eigene[-1].get("from") or "").lstrip("+")
    assert absender == _handy(), (
        f"seven.io hat den Absender ersetzt ({absender!r} statt der zweiten Nummer) -- "
        "Prod kann die Nachricht keinem Konto zuordnen. Befund wie #2417 (InfoSMS), "
        "kein Flake; keine weiteren bezahlten SMS senden.")


def _warte_auf_antwort(nach_id: int) -> dict:
    for versuch in range(_POLL_ZYKLEN):
        neu = _neu_an_handy(nach_id)
        if neu:
            return neu[0]
        if versuch < _POLL_ZYKLEN - 1:
            time.sleep(_POLL_INTERVALL_SEKUNDEN)
    raise AssertionError(
        "AC-1: keine Antwort-SMS an der zweiten Nummer innerhalb der Frist -- stufenweise "
        "pruefen: Ausgangsjournal, Eingang an der Dienstnummer, Prod-Log (premium_sms_poll).")


def test_ac1_ac11_status_per_sms_wird_per_sms_beantwortet():
    """AC-1: "status" von der bestaetigten Handynummer des Pruefkontos an die
    Dienstnummer -> Antwort-SMS kommt auf derselben Nummer an. AC-11: Absender
    ist die Dienstnummer (beantwortbar), nie "Gregor". AC-10: <= 153, GSM-7."""
    client = _login()
    vorher = _profil(client)
    assert vorher.get("sms_allowed") is True, "Vorbedingung: Pruefkonto im SMS-Tarif"
    assert not vorher.get("sms_to") and not vorher.get("pending_sms_to"), (
        "Vorbedingung: Pruefkonto ohne eigene Handynummer -- Test aendert nichts")
    try:
        start = _max_id(_journal(JOURNAL_INBOUND_URL))
        _sms_nummer_setzen(client, "+" + _handy())
        _bestaetigen(client, start)

        start_eingang = _max_id(_journal(JOURNAL_INBOUND_URL))
        start_ausgang = _max_id(_journal(JOURNAL_OUTBOUND_URL))
        _senden("status")
        time.sleep(10)
        _absender_blieb_erhalten(start_ausgang)

        antwort = _warte_auf_antwort(start_eingang)
        text = antwort.get("text") or ""
        absender = (antwort.get("from") or "").lstrip("+")
        assert absender == SERVICE_NUMBER, (
            f"AC-11: Antwort muss von der Dienstnummer kommen, kam von {absender!r}")
        assert text.strip(), "AC-1: leere Antwort"
        assert len(text) <= GRENZE, f"AC-10: {len(text)} > {GRENZE}: {text!r}"
        assert_gsm7_clean(text, "Antwort-SMS status")
    finally:
        nachher = _sms_nummer_setzen(client, "")
        assert not nachher.get("sms_to") and not nachher.get("pending_sms_to") \
            and nachher.get("sms_verified") is False, (
                "Rueckbau: Pruefkonto traegt noch eine Handynummer -- der Premium-Dialog "
                "(Garmin-Rolle der zweiten Nummer) bricht sonst (AC-4)")
        client.close()
