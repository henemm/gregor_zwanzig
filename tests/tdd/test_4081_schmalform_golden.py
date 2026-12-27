"""Gegenprobe vorher/nachher fuer die Telegram-Kurzform (Issue #4081, AC-1).

SPEC: docs/specs/fast/telegram-schmalform-gewitter-fuss-4081.md AC-1.

Das Soll (``tests/golden/telegram_schmalform_4081/soll.json``) ist mit dem
UNVERAENDERTEN Code vor #4081 erzeugt (``python tests/tdd/test_4081_schmalform_golden.py
--erzeugen``). Je Fall -- Gewitterstufe NONE/LOW/MED/HIGH im Tagesfenster x
Ziel-Datenluecke ``has_gap`` x Hagelhinweis (unbekannt/ja/nein) x Luecke der
Gewitterdaten im Fenster x Sprache -- wird die erste Telegram-Nachricht
(Kurzuebersicht „Auf einen Blick" und Tagesfuss in den Datenhinweisen) ueber
den echten Renderer-Einstieg gerendert und Zeichen fuer Zeichen verglichen.
Dazu der Rueckfallpfad der Kurzuebersicht ohne Tagesfenster-Kontext
(``_overview_line`` ueber die Gehzeit-Zeilen). Echte Modellobjekte, kein Mock.
"""
from __future__ import annotations

import json
import sys
from dataclasses import replace
from itertools import product
from pathlib import Path

import pytest

from app.ampel import ampel_mit_bezug, resolve_ampel
from app.models import ThunderLevel
from output.renderers.narrow import _overview_line, render_telegram_bubbles_mit_ampel
from utils.timezone import local_hour
from tests.helpers.telegram_briefing_fixture import (
    HOECHSTE_STELLE_M, TZ, _display_config, _rows, _segment,
)

SOLL = (Path(__file__).resolve().parents[1] / "golden" / "telegram_schmalform_4081"
        / "soll.json")

STUFEN = ("NONE", "LOW", "MED", "HIGH")
HAGEL = {"unbekannt": None, "ja": True, "nein": False}


def _fall_id(stufe: str, has_gap: bool, hagel: str, luecke: bool, lang: str) -> str:
    return f"{stufe}|gap={int(has_gap)}|hagel={hagel}|luecke={int(luecke)}|{lang}"


FAELLE = [_fall_id(*k) for k in product(STUFEN, (False, True), HAGEL, (False, True),
                                        ("de", "en"))]


def _seg(seg_id, km, hours, stufe: ThunderLevel, hagel, luecke: bool):
    seg = _segment(seg_id, km, hours, [])
    data = []
    for dp in seg.timeseries.data:
        h = local_hour(dp.ts, TZ)  # naive Zeitstempel = UTC (#1345)
        im_gewitter = 13 <= h <= 15
        data.append(replace(
            dp, thunder_level=stufe if im_gewitter else ThunderLevel.NONE,
            hail_flag=hagel if im_gewitter else (None if hagel is None else False),
            thunder_gap=luecke and h == 10))
    return replace(seg, timeseries=replace(seg.timeseries, data=data),
                   aggregated=replace(seg.aggregated, thunder_level_max=stufe))


def _rows_mit(stufe: str, hours: range) -> list[dict]:
    return [{**r, "thunder": stufe if 13 <= int(r["time"]) <= 15 else "NONE"}
            for r in _rows(hours)]


def erste_nachricht(stufe: str, has_gap: bool, hagel: str, luecke: bool, lang: str) -> str:
    lvl = ThunderLevel[stufe]
    segments = [_seg(1, (0.0, 8.4), (7, 12), lvl, HAGEL[hagel], luecke),
                _seg("Ziel", (8.4, 14.2), (12, 16), lvl, HAGEL[hagel], luecke)]
    tables = [_rows_mit(stufe, range(7, 13)), _rows_mit(stufe, range(12, 17))]
    dc = _display_config()
    bubbles = render_telegram_bubbles_mit_ampel(
        segments=segments, seg_tables=tables, dc=dc,
        ampel=ampel_mit_bezug(resolve_ampel(dc), HOECHSTE_STELLE_M),
        report_type="morning", tz=TZ, trip_name="GR20 Nord", has_gap=has_gap,
        lang=lang)
    return bubbles[0].text


def rueckfall_zeile(stufe: str, has_gap: bool, lang: str) -> str:
    dc = _display_config()
    return _overview_line(
        "thunder", [_rows_mit(stufe, range(7, 17))], set(), has_gap=has_gap,
        ampel=resolve_ampel(dc), lang=lang)


def _ist() -> dict:
    ist = {}
    for stufe, has_gap, hagel, luecke, lang in product(
            STUFEN, (False, True), HAGEL, (False, True), ("de", "en")):
        ist[_fall_id(stufe, has_gap, hagel, luecke, lang)] = erste_nachricht(
            stufe, has_gap, hagel, luecke, lang)
    for stufe, has_gap, lang in product(STUFEN, (False, True), ("de", "en")):
        ist[f"rueckfall|{stufe}|gap={int(has_gap)}|{lang}"] = rueckfall_zeile(
            stufe, has_gap, lang)
    return ist


@pytest.fixture(scope="module")
def soll() -> dict:
    return json.loads(SOLL.read_text(encoding="utf-8"))


@pytest.mark.parametrize("fall", FAELLE)
def test_ac1_erste_nachricht_zeichengleich(soll, fall):
    stufe, gap, hagel, luecke, lang = fall.split("|")
    ist = erste_nachricht(stufe, gap.endswith("1"), hagel.split("=")[1],
                          luecke.endswith("1"), lang)
    assert ist == soll[fall]


@pytest.mark.parametrize("stufe, has_gap, lang", list(product(
    STUFEN, (False, True), ("de", "en"))))
def test_ac1_rueckfall_kurzuebersicht_zeichengleich(soll, stufe, has_gap, lang):
    assert rueckfall_zeile(stufe, has_gap, lang) == soll[
        f"rueckfall|{stufe}|gap={int(has_gap)}|{lang}"]


def test_ac1_soll_deckt_alle_faelle_und_unterscheidet_sie(soll):
    """Selbsttest: das Soll ist vollstaendig, und die Faelle sind nicht alle
    gleich (sonst bewiese der Vergleich nichts ueber Stufe/Hagel/Luecke)."""
    assert set(FAELLE) <= set(soll)
    for lang in ("de", "en"):
        stufen_texte = {soll[_fall_id(s, False, "unbekannt", False, lang)] for s in STUFEN}
        assert len(stufen_texte) == 4
        assert soll[_fall_id("HIGH", False, "ja", False, lang)] != soll[
            _fall_id("HIGH", False, "nein", False, lang)]
        assert soll[_fall_id("MED", False, "unbekannt", True, lang)] != soll[
            _fall_id("MED", False, "unbekannt", False, lang)]
        assert soll[_fall_id("NONE", True, "unbekannt", False, lang)] != soll[
            _fall_id("NONE", False, "unbekannt", False, lang)]


if __name__ == "__main__" and "--erzeugen" in sys.argv:
    SOLL.parent.mkdir(parents=True, exist_ok=True)
    SOLL.write_text(json.dumps(_ist(), ensure_ascii=False, indent=1, sort_keys=True) + "\n",
                    encoding="utf-8")
    print(f"{SOLL}: {len(_ist())} Faelle")
