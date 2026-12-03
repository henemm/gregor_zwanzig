"""Golden-Byte-Vergleich der Orte-Kompakt-Mail (Issue #2799 S7b1c, AC-5).

SPEC: docs/specs/modules/feat_2799_s7b1c_orte.md (Test Plan, Vorab-Commit).

Die Dateien ``tests/golden/vergleichs_mail/ortsvergleich_3orte_kompakt.{de,en}.txt``
entstanden mit dem Code VOR S7b1c (eigener Commit). Fixture wie die Orte-Goldens
(``tests/helpers/vergleichs_mail_fixture.build_result``: drei Orte plus
Fehler-Ort, feste Uhr). Je Sprache zwei Abschnitte: Ausblick ohne Auswahl
(Trend-Tokens) und mit Ausblick-Auswahl (Spalten). Echter Renderer
``render_compare_compact``.

Regeneration (nur bewusst!): ``uv run python -m tests.golden.test_orte_kompakt_golden de en``
"""
from __future__ import annotations

import pytest
from freezegun import freeze_time

from tests.helpers.vergleichs_mail_fixture import (
    JETZT_UTC, TRENNER, _preset, build_result, golden_pfad,
)

AUSBLICK_AUSWAHL = ["temperature", "precipitation", "thunder", "wind", "gust", "freezing_level"]


def _datei(lang: str) -> str:
    return f"ortsvergleich_3orte_kompakt.{lang}.txt"


def render_kompakt(lang: str) -> str:
    from output.renderers.email.compact_compare import render_compare_compact

    with freeze_time(JETZT_UTC):
        teile = [
            render_compare_compact(build_result(), preset=_preset(), lang=lang,
                                   outlook_enabled=True, outlook_metrics=auswahl)
            for auswahl in (None, AUSBLICK_AUSWAHL)
        ]
    return TRENNER.join(teile)


@pytest.mark.parametrize("lang", ["de", "en"])
def test_orte_kompakt_byte_gleich(lang):
    soll = golden_pfad(_datei(lang)).read_text(encoding="utf-8")
    assert render_kompakt(lang).encode("utf-8") == soll.encode("utf-8")


if __name__ == "__main__":
    import sys

    for sprache in sys.argv[1:] or ["de", "en"]:
        pfad = golden_pfad(_datei(sprache))
        pfad.write_text(render_kompakt(sprache), encoding="utf-8")
        print(pfad)
