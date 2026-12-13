"""Kein "-0" im 3-Tages-Ausblick (Nachtrag zu Issue #3707).

SPEC: docs/specs/fast/fix-3707-ausblick-minus-null.md

AC-1/AC-2 direkt an den beiden Ausblick-Formatierern, AC-3 ueber den echten
Telegram-Orte-Renderer (``render_compare_telegram``) mit der deterministischen
Vergleichs-Fixture -- netzfrei, kein Mock.
"""
from __future__ import annotations

import dataclasses
import html

import pytest

from output.renderers.compare_outlook_metric_ids import (
    _outlook_text, format_outlook_range_cell,
)


# ---------------------------------------------------------------------------
# AC-1: Spannen-Zelle "tief/hoch"
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("tief, hoch, dezimalen, erwartet", [
    (-0.3, 7, 0, "0/7"),
    (-0.5, 7, 0, "0/7"),
    (-0.6, 7, 0, "-1/7"),
    (-12.4, -4.2, 0, "-12/-4"),
    (3.0, 7.0, 0, "3/7"),
    (-0.04, 7.26, 1, "0.0/7.3"),
    (-0.3, 7.26, 1, "-0.3/7.3"),
    (-0.3, None, 0, "0/-"),
    (None, -0.2, 0, "0/-"),
])
def test_ac1_spannen_zelle_ohne_negative_null(tief, hoch, dezimalen, erwartet):
    zelle = format_outlook_range_cell(tief, hoch, {"decimals": dezimalen})
    assert zelle == erwartet


def test_ac1_spannen_zelle_hoch_negative_null():
    assert format_outlook_range_cell(-3.0, -0.2, {"decimals": 0}) == "-3/0"


# ---------------------------------------------------------------------------
# AC-2: Einzelwert-Zelle
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("lang", ["de", "en"])
@pytest.mark.parametrize("wert, dezimalen, einheit, erwartet", [
    # #3762: °C ohne Leerzeichen (eine Regel metric_format.mit_einheit).
    (-0.3, 0, "°C", "0°C"),
    (-0.3, 0, "", "0"),
    (-0.6, 0, "°C", "-1°C"),
    (5.0, 0, "km/h", "5 km/h"),
    (-0.04, 1, "mm", "0.0 mm"),
    (2.35, 1, "mm", "2.4 mm"),
])
def test_ac2_einzelwert_ohne_negative_null(wert, dezimalen, einheit, erwartet, lang):
    text = _outlook_text(wert, {"decimals": dezimalen, "unit": einheit}, lang=lang)
    assert text == erwartet


# ---------------------------------------------------------------------------
# AC-3: echter Telegram-Orte-Renderer
# ---------------------------------------------------------------------------

def _ausblick_block(lang: str, tief: float) -> str:
    from output.renderers.comparison import render_compare_telegram
    from tests.helpers.vergleichs_mail_fixture import (
        JETZT_UTC, KANAL_METRIKEN, PRESET_NAME, _preset, build_result, freeze_time,
    )

    result = build_result(mit_fehlerort=False)
    lienz = result.locations[1]
    # Je Ausblick-Tag (8 Punkte im 3-Stunden-Raster) ein Tiefstwert ``tief``,
    # sonst 7 Grad -> Spanne "tief/7".
    lienz.outlook_hourly_data[:] = [
        dataclasses.replace(dp, t2m_c=tief if k % 8 == 0 else 7.0)
        for k, dp in enumerate(lienz.outlook_hourly_data)
    ]
    with freeze_time(JETZT_UTC):
        nachrichten = render_compare_telegram(
            result, enabled_metrics=KANAL_METRIKEN[:5], preset_name=PRESET_NAME,
            lang=lang, outlook_enabled=True, preset=_preset(),
            outlook_metrics=["temperature", "gust"],
        )
    ort = next(n for n in nachrichten if n.startswith("<b>📍 Lienz</b>"))
    start = ort.index("<pre>")
    return ort[start:ort.index("</pre>", start)]


def _temperatur_zellen(lang: str, tief: float) -> list[str]:
    """#3840: Tageswerte der Temperatur-Zeile im gedrehten Ausblick (Zeilenname =
    Katalog-Label der Groesse, keine Einheit im Namen)."""
    from app.metric_catalog import get_metric
    from tests.helpers.ausblick_gedreht import Ausblick

    block = _ausblick_block(lang, tief)
    tabelle = html.unescape(block.removeprefix("<pre>")).split("\n")
    ausblick = Ausblick(tabelle[0].split(), tabelle, [], {})
    werte = ausblick.werte(get_metric("temperature").label(lang))
    assert werte and len(werte) == 3, f"Temperatur-Zeile fehlt:\n{block}"
    return werte


@pytest.mark.parametrize("lang", ["de", "en"])
def test_ac3_telegram_orte_ausblick_kein_minus_null(lang):
    block = _ausblick_block(lang, -0.3)
    assert _temperatur_zellen(lang, -0.3) == ["0/7"] * 3, block  # #3840 gedreht
    assert "-0" not in block, block


@pytest.mark.parametrize("lang", ["de", "en"])
def test_ac3_gegenprobe_echtes_minus_bleibt(lang):
    block = _ausblick_block(lang, -0.6)
    assert _temperatur_zellen(lang, -0.6) == ["-1/7"] * 3, block  # #3840 gedreht
