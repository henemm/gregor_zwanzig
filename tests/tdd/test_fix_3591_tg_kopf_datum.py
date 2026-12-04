"""TDD -- #3591: Telegram-Trip-Kopf schreibt das Datum in der Kontosprache.

SPEC: docs/specs/fast/fix-3591-tg-datum.md (AC-1..AC-3)

Echter ``render_telegram_bubbles`` ueber die Golden-Fixture, kein Mock.
Das Soll steht von Hand als Literal. Seit #3712 (ADR-0136) lautet die
Kopfzeile ``{Briefing-Art}-Briefing · {Datum}`` (Katalog ``mail.kopf.briefing``).

Lauf:
    uv run pytest tests/tdd/test_fix_3591_tg_kopf_datum.py -q
"""
from __future__ import annotations

from dataclasses import replace
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

from output.renderers.narrow import render_telegram_bubbles
from tests.helpers.telegram_briefing_fixture import (
    _display_config, _rows, _segment, build_texts,
)


def _kopf(texts: list[str]) -> list[str]:
    return texts[0].split("\n")


def test_ac1_englischer_kopf_datum_in_kontosprache():
    texts = build_texts(lang="en")
    assert _kopf(texts)[1] == "Morning briefing · 29 Oct 2026"
    assert all("29.10.2026" not in t for t in texts)


def test_ac2_deutscher_kopf_unveraendert():
    assert _kopf(build_texts(lang="de"))[1] == "Morgen-Briefing · 29.10.2026"


def test_ac3_englischer_kopf_nimmt_ortsdatum_nicht_utc_datum():
    # Segmentstart 28.10.2026 23:30 UTC = 29.10.2026 00:30 in UTC+1.
    tz = ZoneInfo("Etc/GMT-1")
    seg_data = _segment(1, (0.0, 8.4), (7, 12), [])
    start = datetime(2026, 10, 28, 23, 30, tzinfo=timezone.utc)
    seg_data = replace(seg_data, segment=replace(seg_data.segment, start_time=start))
    bubbles = render_telegram_bubbles(
        segments=[seg_data], seg_tables=[_rows(range(7, 13))], dc=_display_config(),
        report_type="morning", tz=tz, trip_name="GR20 Nord", lang="en",
    )
    kopf = bubbles[0].text.split("\n")
    assert kopf[1] == "Morning briefing · 29 Oct 2026"
