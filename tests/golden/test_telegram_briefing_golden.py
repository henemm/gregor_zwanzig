"""Golden-Byte-Vergleich des deutschen Telegram-Briefings (Issue #2669, AC-2).

SPEC: docs/specs/modules/i18n_p7_telegram_2669.md

Die Datei ``telegram_briefing/briefing_normalstil.de.txt`` wurde mit dem Code
VOR der Sprachumstellung erzeugt und eingecheckt. Deutsch muss byte-gleich
bleiben -- sowohl ohne ``lang`` (Bestandsaufrufer) als auch mit ``lang="de"``.
Gewollte Aenderungen danach: das Ausblick-Datum ``Fr 30.10.`` (AC-8) und die
Briefing-Art im Kopf in Nutzersprache (``Morgen`` statt ``Morning``, #3052),
sowie die Kurzuebersicht im Tagesfenster 04-19 statt der Gehzeit-Zeilen
(``W 14-25``, ``G 24-35@15``; Spec-Nachtrag Runde 7 #3047, B-L1, ADR-0035/0095:
Werte wie SMS/Mail aus der Zeitreihe, letzte Anzeigestunde des Ziels 15)
und die Temperatur-Zeile im Tagesfenster statt der Gehzeit (``T 8.0-13.5``,
#3091, PO 2026-11-30). Seit #3712 (ADR-0136) neu erzeugt: Kopf, Warnung und
Kurzuebersicht stehen in EINER ersten Nachricht (Achtung-Block, „Auf einen
Blick“, aufklappbare Datenhinweise), der Ausblick als ``<pre>``-Tabelle;
Segment- und Aktionen-Nachrichten sind unveraendert (``tests/tdd/
test_3712_trip_telegram_achtung.py`` AC-11 gegen die Referenz vor dem Umbau).
``*.en.txt`` ist die englische Referenz; Restwoerter aus P4/P6 (Gewitterstufe,
Warnungs-Rahmen) wandern mit diesen Paketen nach. Echter Renderer, kein Mock.
"""
from __future__ import annotations

import pytest

from tests.helpers.telegram_briefing_fixture import (
    BUBBLE_SEP, build_texts, golden_path, join_bubbles,
)


def _golden_bubbles() -> list[str]:
    raw = golden_path("de").read_text(encoding="utf-8")
    assert raw.endswith("\n")
    return raw[:-1].split(BUBBLE_SEP)


@pytest.mark.parametrize("kwargs", [{}, {"lang": "de"}], ids=["ohne_lang", "lang_de"])
def test_deutsche_bubbles_byte_gleich_zur_golden_datei(kwargs):
    golden = _golden_bubbles()
    texts = build_texts(**kwargs)
    assert len(texts) == len(golden)
    for i, (ist, soll) in enumerate(zip(texts, golden)):
        assert ist.encode("utf-8") == soll.encode("utf-8"), f"Bubble {i} weicht ab"
    assert join_bubbles(texts) == golden_path("de").read_text(encoding="utf-8")


def test_englische_referenz_byte_gleich():
    assert join_bubbles(build_texts(lang="en")) == golden_path("en").read_text(encoding="utf-8")
