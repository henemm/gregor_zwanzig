"""#3948 — Alarm-Mail-Pruefer: Einheit und Etappenhoehe bei Nullgrad-/Schneefallgrenze.

Echte Mail aus dem Produktpfad (Rig aus #3944), verfaelscht per String-Ersetzung.
"""
import re

import pytest
from freezegun import freeze_time

from tests.tdd import test_3944_alarm_hoehengrenzen as _t3944
from tests.tdd.test_3944_alarm_hoehengrenzen import (
    FZ,
    GRENZE,
    SL,
    VORMITTAG,
    _mail,
    _pruefer,
    _rig_trip,
    _trip,
    _trip_konfig,
    _uid,
)

rig = _t3944.rig  # Fixture wiederverwenden, ohne F811 bei den Testparametern

_EINHEIT = re.compile(r"(\d)(\u00a0|&nbsp;| )m(?![\w])")


def _mit_einheit(roh, einheit: str) -> int:
    """Ersetzt die Einheit ``m`` nach Zahlen in allen Textteilen; Zahl der Ersetzungen."""
    n = 0
    for teil in roh.walk():
        if teil.is_multipart() or not teil.get_content_type().startswith("text/"):
            continue
        inhalt = teil.get_payload(decode=True).decode()
        neu, k = _EINHEIT.subn(lambda m: f"{m[1]}{m[2]}{einheit}", inhalt)
        del teil["Content-Transfer-Encoding"]
        teil.set_payload(neu, "utf-8")
        n += k
    return n


def _konfig_etappen(*etappen) -> dict:
    """Trip-Einstellung mit Etappen ``(datum | None, hoehe)``."""
    konfig = _trip_konfig(("freezing_level",))
    konfig["stages"] = [
        {"id": f"T{i}", **({"date": d} if d else {}),
         "waypoints": [{"id": f"G{i}", "elevation_m": h}]}
        for i, (d, h) in enumerate(etappen, start=1)]
    return konfig


@pytest.mark.parametrize("lang", ["de", "en"])
@pytest.mark.parametrize("feld", [FZ, SL])
@pytest.mark.parametrize("einheit", ["km", "°C"])
def test_ac1_falsche_einheit_ist_befund(rig, feld, lang, einheit):
    mid = GRENZE[feld][0]
    with freeze_time(VORMITTAG, tick=True):
        _rig_trip(rig, _uid("ac1"), _trip("t-ac1", metrics=(mid,)),
                  {feld: 2500}, {feld: 2300}, lang)
    konfig = _trip_konfig((mid,))
    ok, fehler, _ = _pruefer().validate_message(_mail(rig), konfig, "trip")
    assert ok, fehler  # unverfaelscht besteht die Mail
    roh = _mail(rig)
    assert _mit_einheit(roh, einheit) > 0
    ok, fehler, _ = _pruefer().validate_message(roh, konfig, "trip")
    assert not ok and any("Einheit" in f for f in fehler), fehler


def test_ac2_hoehe_einer_anderen_etappe_passt_nicht(rig):
    with freeze_time(VORMITTAG, tick=True):
        _rig_trip(rig, _uid("ac2"), _trip("t-ac2"), {FZ: 2500}, {FZ: 2300})
    pruefer = _pruefer()
    # Heutige Etappe 2400 m (passt), morgige 4500 m: besteht.
    ok, fehler, _ = pruefer.validate_message(
        _mail(rig), _konfig_etappen(("2026-12-23", 2400), ("2026-12-24", 4500)), "trip")
    assert ok, fehler
    # Heutige Etappe 1600 m (passt nicht), nur die morgige hat 2400 m: Befund.
    ok, fehler, _ = pruefer.validate_message(
        _mail(rig), _konfig_etappen(("2026-12-23", 1600), ("2026-12-24", 2400)), "trip")
    assert not ok and any("Soll-Farbe" in f for f in fehler), fehler


@pytest.mark.parametrize("etappen", [
    [("2027-01-05", 2400)],            # keine Etappe am Tag der Mail
    [(None, 1600), (None, 2400)],      # Etappen ohne Datum
])
def test_ac3_ohne_passende_etappe_wie_bisher(rig, etappen):
    with freeze_time(VORMITTAG, tick=True):
        _rig_trip(rig, _uid("ac3"), _trip("t-ac3"), {FZ: 2500}, {FZ: 2300})
    ok, fehler, _ = _pruefer().validate_message(_mail(rig), _konfig_etappen(*etappen), "trip")
    assert ok, fehler


@pytest.mark.parametrize("datum, besteht", [
    ("Wed, 23 Dec 2026 21:30:00 +0000", True),    # ab 21:00 UTC zaehlt der Folgetag mit
    ("Wed, 23 Dec 2026 10:00:00 +0000", False),   # tagsueber nur der UTC-Tag
])
def test_f001_folgetag_ab_21_uhr_utc(rig, datum, besteht):
    """Nur die Folgetags-Etappe (2400 m) passt zum Farbpaar, die heutige (1600 m) nicht."""
    with freeze_time(VORMITTAG, tick=True):
        _rig_trip(rig, _uid("f001"), _trip("t-f001"), {FZ: 2500}, {FZ: 2300})
    roh = _mail(rig)
    roh.replace_header("Date", datum)
    ok, fehler, _ = _pruefer().validate_message(
        roh, _konfig_etappen(("2026-12-23", 1600), ("2026-12-24", 2400)), "trip")
    if besteht:
        assert ok, fehler
    else:
        assert not ok and any("Soll-Farbe" in f for f in fehler), fehler


@pytest.mark.parametrize("einheit", ["mm", "min"])
def test_f002_einheit_die_mit_m_beginnt_ist_befund(rig, einheit):
    with freeze_time(VORMITTAG, tick=True):
        _rig_trip(rig, _uid("f002"), _trip("t-f002"), {FZ: 2500}, {FZ: 2300})
    roh = _mail(rig)
    assert _mit_einheit(roh, einheit) > 0
    ok, fehler, _ = _pruefer().validate_message(roh, _trip_konfig(("freezing_level",)), "trip")
    assert not ok and any("Einheit" in f for f in fehler), fehler


def test_f002_geschuetztes_leerzeichen_vor_m_besteht(rig):
    """Die echte Mail trennt mit Leerzeichen; NBSP (Text) bzw. ``&nbsp;`` (HTML, vom Pruefer
    vor dem Abgleich zu NBSP entschluesselt) ist dieselbe Einheit ``m``."""
    with freeze_time(VORMITTAG, tick=True):
        _rig_trip(rig, _uid("f002n"), _trip("t-f002n"), {FZ: 2500}, {FZ: 2300})
    roh, n = _mail(rig), 0
    for teil in roh.walk():
        if teil.is_multipart() or not teil.get_content_type().startswith("text/"):
            continue
        trenner = "&nbsp;" if teil.get_content_type() == "text/html" else "\u00a0"
        inhalt = teil.get_payload(decode=True).decode()
        neu, k = re.subn(r"(\d) m(?!\w)", lambda m, t=trenner: f"{m[1]}{t}m", inhalt)
        del teil["Content-Transfer-Encoding"]
        teil.set_payload(neu, "utf-8")
        n += k
    assert n > 0
    ok, fehler, _ = _pruefer().validate_message(roh, _trip_konfig(("freezing_level",)), "trip")
    assert ok, fehler
