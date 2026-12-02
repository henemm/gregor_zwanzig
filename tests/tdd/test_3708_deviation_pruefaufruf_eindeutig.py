"""#3708: jeder Prüfaufruf von ``send_gate_test_mails.py --only deviation`` trifft genau seine Mail.

Spec: docs/specs/fast/fix-3708-deviation-pruefaufruf.md (AC-1..AC-3)

Kern-Schicht, kein Netz, kein Mock: das Skript läuft echt bis zum Draht (Fixture ``draht``,
aufzeichnende SMTP-Gegenstelle); geprüft werden die dekodierten Betreffe der echt gerenderten
Mails gegen die gedruckten ``--subject-contains``-Werte. Der Prüfer
(``deviation_alert_mail_validator.py``) filtert per ``fragment in betreff`` und nimmt die neueste
passende Mail; trifft ein Wert mehrere Mails, prüft er die falsche.
"""
# ruff: noqa: F811
from __future__ import annotations

import email
import email.header
import json

import pytest

from tests.tdd.test_3626_deviation_gate_testmails import (
    FIX, FIX_SCHWELLE, _absolut, _lauf_deviation, _pruefaufrufe, _wert,
)
from tests.tdd.test_gate_testmails_zweisprachig import _skript, draht  # noqa: F401

_SOLL = [("trip", FIX["trip"]), ("vergleich", FIX["vergleich"]),
         ("trip", FIX_SCHWELLE["trip"]), ("vergleich", FIX_SCHWELLE["vergleich"])]


def _betreff(roh: str) -> str:
    kopf = email.message_from_string(roh)["Subject"]
    return str(email.header.make_header(email.header.decode_header(kopf)))


@pytest.mark.parametrize("lang", ["de", "en"])
def test_ac1_jeder_pruefaufruf_trifft_genau_seine_mail(draht, capsys, lang):
    mails, _token, out = _lauf_deviation(draht, capsys, lang)
    aufrufe = _pruefaufrufe(out)
    assert len(mails) == 4 and len(aufrufe) == 4, out
    betreffe = [_betreff(roh) for _an, roh in mails]
    for i, argv in enumerate(aufrufe):
        filt = _wert(argv, "--subject-contains")
        treffer = {j for j, b in enumerate(betreffe) if filt in b}
        assert treffer == {i}, f"Aufruf {i + 1} ({filt!r}) trifft {treffer}: {betreffe}"


@pytest.mark.parametrize("lang", ["de", "en"])
def test_ac2_filter_mit_token_uebrige_argumente_unveraendert(draht, capsys, lang):
    _mails, token, out = _lauf_deviation(draht, capsys, lang)
    aufrufe = _pruefaufrufe(out)
    assert len(aufrufe) == 4, out
    for argv, (kontext, fixture) in zip(aufrufe, _SOLL):
        assert token in _wert(argv, "--subject-contains"), argv
        assert _wert(argv, "--kontext") == kontext, argv
        assert _absolut(_wert(argv, "--konfig")) == fixture.resolve(), argv
        assert _wert(argv, "--lang") == lang, argv


@pytest.mark.parametrize("fall", ["trip", "trip-schwelle"])
def test_trip_praefix_entspricht_fixture_namen(fall):
    """Die Präfix-Konstante ist dieselbe Quelle wie der Trip-Name der Fixture (kein Drift)."""
    skript = _skript()
    fixture = {"trip": FIX["trip"], "trip-schwelle": FIX_SCHWELLE["trip"]}[fall]
    name = json.loads(fixture.read_text(encoding="utf-8"))["name"]
    assert skript.DEVIATION_PRAEFIX[fall] == name
