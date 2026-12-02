"""TDD RED — SMS-Antworten auf Befehle in der Konto-Anzeige (Issue #3653, Epic #3584).

SPEC: docs/specs/modules/feat_3653_sms_eingang_oeffentlich.md (AC-1 bis AC-4)

Seit #3652 zaehlt jede SMS-Antwort auf einen Befehl im eigenen Zaehler
``sms_reply`` (Kontingent Free 0 · Standard 10 · Premium 15). Die
Nutzungs-Antwort ``get_daily_usage`` liefert fuer ``sms`` aber noch kein
``reply_used``/``reply_limit`` -- die Konto-Seite kann die Zeile
„SMS-Antworten auf Befehle" deshalb nicht zeigen.

RED heute, warum: ``get_daily_usage(...)["sms"]`` hat keine Schluessel
``reply_used``/``reply_limit`` -> ``KeyError`` bzw. fehlende Felder.

Kein Mock: echte ``user.json`` mit Tarif im isolierten Testdatenbaum, Zaehler
werden ueber die ECHTE Reservierung ``check_and_reserve(..., "sms", "reply", ...)``
erhoeht (derselbe Pfad wie der SMS-Befehlseingang aus #3652).

Ausfuehren:
  uv run pytest tests/tdd/test_3653_sms_antwort_anzeige.py -v -rA --disable-socket
"""
from __future__ import annotations

import json
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
for _p in (str(ROOT), str(ROOT / "src")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from app.loader import get_data_dir  # noqa: E402


def _kennung(praefix: str) -> str:
    """Mandantenkennung OHNE "tdd"/"test" (sonst greift `is_test_user_id`)."""
    return f"smsantwort-{praefix}-{uuid.uuid4().hex[:8]}"


def _nutzer_anlegen(uid: str, tier: str) -> None:
    d = get_data_dir(uid)
    d.mkdir(parents=True, exist_ok=True)
    (d / "user.json").write_text(json.dumps({"id": uid, "tier": tier}))


def _jetzt() -> datetime:
    return datetime.now(timezone.utc)


def _antworten_zaehlen(uid: str, anzahl: int, kind: str = "sms") -> None:
    """Zaehlt `anzahl` Antworten ueber die echte Reservierung (#3652/ADR-0116)."""
    from services import sms_daily_limit

    for _ in range(anzahl):
        sms_daily_limit.check_and_reserve(uid, kind, "reply", _jetzt())


def _nutzung(uid: str) -> dict:
    from services import sms_daily_limit

    return sms_daily_limit.get_daily_usage(uid, _jetzt())


def test_ac1_standard_nutzer_sieht_sms_antworten_3_von_10():
    """AC-1: Standard-Konto mit 3 gezaehlten SMS-Antworten -> reply_used 3, reply_limit 10."""
    uid = _kennung("std")
    _nutzer_anlegen(uid, "standard")
    _antworten_zaehlen(uid, 3)

    sms = _nutzung(uid)["sms"]

    assert sms.get("reply_used") == 3, f"AC-1: sms.reply_used soll 3 sein, Antwort: {sms}"
    assert sms.get("reply_limit") == 10, f"AC-1: sms.reply_limit soll 10 sein, Antwort: {sms}"
    assert sms["used"] == 0, f"AC-1: Antworten zaehlen nicht ins SMS-Grundkontingent: {sms}"


def test_ac1_standard_nutzer_ohne_antworten_sieht_0_von_10():
    """AC-1: ohne beantwortete Befehle heute -> 0 von 10 (Feld vorhanden, nicht fehlend)."""
    uid = _kennung("std0")
    _nutzer_anlegen(uid, "standard")

    sms = _nutzung(uid)["sms"]

    assert sms.get("reply_used") == 0, f"AC-1: sms.reply_used soll 0 sein, Antwort: {sms}"
    assert sms.get("reply_limit") == 10, f"AC-1: sms.reply_limit soll 10 sein, Antwort: {sms}"


def test_ac2_premium_sms_antworten_getrennt_von_premium_sms_antworten():
    """AC-2: Premium mit 4 SMS-Antworten -> 4 von 15; Premium-SMS-Antworten eigener Zaehler."""
    uid = _kennung("prem")
    _nutzer_anlegen(uid, "premium")
    _antworten_zaehlen(uid, 4, kind="sms")
    _antworten_zaehlen(uid, 1, kind="premium_sms")

    nutzung = _nutzung(uid)

    assert nutzung["sms"].get("reply_used") == 4, f"AC-2: sms.reply_used soll 4 sein: {nutzung}"
    assert nutzung["sms"].get("reply_limit") == 15, f"AC-2: sms.reply_limit soll 15 sein: {nutzung}"
    assert nutzung["premium_sms"]["reply_used"] == 1, (
        f"AC-2: Premium-SMS-Antworten bleiben getrennt (1), bekommen {nutzung['premium_sms']}"
    )
    assert nutzung["premium_sms"]["reply_limit"] == 15


def test_ac3_free_nutzer_hat_kein_sms_antwortkontingent():
    """AC-3: Free-Konto -> sms.reply_limit 0 (Konto-Seite zeigt die Zeile nicht)."""
    uid = _kennung("free")
    _nutzer_anlegen(uid, "free")

    sms = _nutzung(uid)["sms"]

    assert "reply_limit" in sms, f"AC-3: sms.reply_limit muss als 0 geliefert werden, Antwort: {sms}"
    assert sms["reply_limit"] == 0, f"AC-3: Free hat kein SMS-Antwortkontingent, Antwort: {sms}"
    assert sms.get("reply_used") == 0, f"AC-3: Free hat keinen Verbrauch, Antwort: {sms}"


def test_ac4_zwei_nutzer_sehen_nur_den_eigenen_antwortzaehler():
    """AC-4 (Mandantentrennung): A hat 3, B hat 7 Antworten -> jeder sieht seinen Stand."""
    uid_a, uid_b = _kennung("a"), _kennung("b")
    for uid, anzahl in ((uid_a, 3), (uid_b, 7)):
        _nutzer_anlegen(uid, "standard")
        _antworten_zaehlen(uid, anzahl)

    a = _nutzung(uid_a)["sms"]
    b = _nutzung(uid_b)["sms"]

    assert (a.get("reply_used"), a.get("reply_limit")) == (3, 10), f"AC-4: Nutzer A: {a}"
    assert (b.get("reply_used"), b.get("reply_limit")) == (7, 10), f"AC-4: Nutzer B: {b}"


@pytest.fixture
def client():
    from fastapi import FastAPI
    from fastapi.testclient import TestClient

    from api.routers import internal

    app = FastAPI()
    app.include_router(internal.router)
    return TestClient(app)


def test_ac4_endpoint_liefert_je_nutzer_eigene_sms_antwortzahl(client):
    """AC-4 ueber den echten internen Endpoint (den die Go-API durchreicht)."""
    uid_a, uid_b = _kennung("ep-a"), _kennung("ep-b")
    for uid, anzahl in ((uid_a, 3), (uid_b, 7)):
        _nutzer_anlegen(uid, "standard")
        _antworten_zaehlen(uid, anzahl)

    a = client.get("/api/_internal/sms/daily-usage", params={"user_id": uid_a})
    b = client.get("/api/_internal/sms/daily-usage", params={"user_id": uid_b})

    assert a.status_code == 200 and b.status_code == 200, (a.text, b.text)
    assert a.json()["sms"].get("reply_used") == 3, f"AC-4: Nutzer A: {a.json()}"
    assert b.json()["sms"].get("reply_used") == 7, f"AC-4: Nutzer B: {b.json()}"
    assert a.json()["sms"].get("reply_limit") == 10
