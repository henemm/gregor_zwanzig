"""Gewitterteil des Telegram-Ausblicks folgt der Kontosprache (Issue #3589).

SPEC: docs/specs/modules/i18n_tg_ausblick_gewitter_3589.md

Echte Renderer (``render_compare_telegram`` ueber die Vergleichs-Fixture,
``render_telegram_bubbles`` ueber die Trip-Golden-Fixture), netzfrei, kein Mock.
Hebt die fruehere Ausnahme #2665 („Ausblick-Gewitter bewusst deutsch") nach
ADR-0104 Nr. 5 ausdruecklich auf; Deutsch bleibt byte-gleich.
"""
from __future__ import annotations

from datetime import date

from output.renderers.comparison import render_compare_telegram
from tests.helpers.telegram_briefing_fixture import _trend, build_texts
from tests.helpers.vergleichs_mail_fixture import (
    JETZT_UTC, KANAL_METRIKEN, PRESET_NAME, _preset, build_result, freeze_time,
)


def _orte_ausblick(lang: str, ort: str = "Lienz") -> str:
    """Ausblick-Block eines Ortes, Zeilenumbrueche zu Leerzeichen gefaltet."""
    with freeze_time(JETZT_UTC):
        text = render_compare_telegram(
            build_result(mit_fehlerort=False), enabled_metrics=KANAL_METRIKEN[:5],
            preset_name=PRESET_NAME, lang=lang, outlook_enabled=True, preset=_preset(),
        )
    zeilen = text.splitlines()
    start = next(i for i, z in enumerate(zeilen) if z.strip() == ort)
    block: list[str] = []
    for z in zeilen[start + 1:]:
        if z and not z.startswith(" "):
            break
        block.append(z.strip())
    kopf = next(i for i, z in enumerate(block) if "outlook" in z or "Ausblick" in z)
    return " ".join(block[kopf + 1:])


def test_ac1_orte_telegram_en_ausblick_gewitter_englisch():
    ausblick = _orte_ausblick("en")
    assert "⚡medium@13 · CAPE, Lightning density" in ausblick, ausblick
    assert "mittel" not in ausblick and "Blitzdichte" not in ausblick, ausblick


def test_ac3_orte_telegram_de_ausblick_unveraendert():
    ausblick = _orte_ausblick("de")
    assert "⚡mittel@13 · CAPE, Blitzdichte" in ausblick, ausblick
    assert "medium" not in ausblick and "Lightning" not in ausblick, ausblick


def _trip_ausblick_zeile(lang: str) -> str:
    trend = _trend(date(2026, 10, 30))
    trend[0]["thunder"] = "MED"
    kopf = "3-day outlook" if lang == "en" else "3-Tages-Ausblick"
    bubble = [b for b in build_texts(lang=lang, multi_day_trend=trend) if b.startswith(kopf)]
    assert len(bubble) == 1, bubble
    return bubble[0].splitlines()[1]


def test_ac2_trip_telegram_en_ausblick_gewitter_englisch_ohne_stundenreihe():
    zeile = _trip_ausblick_zeile("en")
    assert zeile.endswith("⚡medium"), zeile
    assert "mittel" not in zeile, zeile


def test_ac3_trip_telegram_de_ausblick_unveraendert():
    assert _trip_ausblick_zeile("de").endswith("⚡mittel")
