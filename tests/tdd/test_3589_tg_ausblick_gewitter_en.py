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
from output.tokens.dto import HourlyValue
from tests.helpers.orte_telegram_text import orte_telegram_text, ortsbloecke
from tests.helpers.telegram_briefing_fixture import _trend, build_texts
from tests.helpers.telegram_uebersicht import ohne_pre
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
    # ADR-0134 (#3710): je Ort eine Nachricht, Ausblick als Klartext gelesen.
    block = ortsbloecke(orte_telegram_text(text))[ort]
    kopf = next(i for i, z in enumerate(block) if "outlook" in z or "Ausblick" in z)
    return " ".join(block[kopf + 1:])


def test_ac1_orte_telegram_en_ausblick_gewitter_englisch():
    ausblick = _orte_ausblick("en")
    # ADR-0134 (#3710): Stunde im Orte-Telegram als " · 13:00" statt "@13".
    assert "⚡medium · 13:00 · CAPE, Lightning density" in ausblick, ausblick
    assert "mittel" not in ausblick and "Blitzdichte" not in ausblick, ausblick


def test_ac3_orte_telegram_de_ausblick_unveraendert():
    ausblick = _orte_ausblick("de")
    # ADR-0134 (#3710): Stunde im Orte-Telegram als " · 13 Uhr" statt "@13".
    assert "⚡mittel · 13 Uhr · CAPE, Blitzdichte" in ausblick, ausblick
    assert "medium" not in ausblick and "Lightning" not in ausblick, ausblick


def _trip_ausblick_zeile(lang: str) -> str:
    trend = _trend(date(2026, 10, 30))
    trend[0]["thunder"] = "MED"
    kopf = "3-day outlook" if lang == "en" else "3-Tages-Ausblick"
    bubble = [b for b in build_texts(lang=lang, multi_day_trend=trend) if b.startswith(kopf)]
    assert len(bubble) == 1, bubble
    return ohne_pre(bubble[0].splitlines()[1])  # #3712: Ausblick als <pre>


def test_ac2_trip_telegram_en_ausblick_gewitter_englisch_ohne_stundenreihe():
    zeile = _trip_ausblick_zeile("en")
    assert zeile.endswith("⚡medium"), zeile
    assert "mittel" not in zeile, zeile


def test_ac3_trip_telegram_de_ausblick_unveraendert():
    assert _trip_ausblick_zeile("de").endswith("⚡mittel")


# ---------------------------------------------------------------------------
# Adversary-Nachtrag (F001/F002/F003): jede Durchreichung von ``lang`` ist
# einzeln an der Trip-Telegram-Ausblick-Zeile festgenagelt.
# ---------------------------------------------------------------------------

def _ausblick_zeile(lang: str, outlook_metrics=None, **stufe) -> str:
    """Zeile der Ausblick-Bubble des echten Trip-Telegram-Renderers."""
    trend = _trend(date(2026, 10, 30))
    trend[0].update(stufe)
    kopf = "3-day outlook" if lang == "en" else "3-Tages-Ausblick"
    bubble = [b for b in build_texts(lang=lang, multi_day_trend=trend,
                                     outlook_metrics=outlook_metrics)
              if b.startswith(kopf)]
    assert len(bubble) == 1, bubble
    return ohne_pre(" ".join(bubble[0].splitlines()[1:]))  # #3712: Ausblick als <pre>


def test_f001_fester_zweig_en_low_ohne_stundenreihe_light_ohne_blitz():
    """F001: fester Zweig, Nicht-Tag-Zweig (keine Stundenreihe), Stufe LOW --
    EN „light“ ohne ⚡; faengt fehlendes ``lang`` an thunder_cell_telegram
    (narrow.py) und ``_tagesteil(..., lang="de")`` (thunder_branch.py)."""
    zeile = _ausblick_zeile("en", thunder="LOW")
    assert zeile.endswith("  light"), zeile
    assert "leicht" not in zeile and "⚡" not in zeile, zeile
    assert _ausblick_zeile("de", thunder="LOW").endswith("  leicht")


def test_f002_fester_zweig_en_tag_reiner_low_token_ohne_blitz():
    """F002: fester Zweig, Tag-Zweig mit Stundenreihe, reiner LOW-Token
    ``light@13`` -- ohne ⚡; faengt ``_token_is_pure_low`` ohne ``lang`` und
    fehlendes ``lang`` an thunder_cell_telegram (narrow.py)."""
    zeile = _ausblick_zeile("en", thunder="LOW",
                            hourly_thunder=(HourlyValue(hour=13, value=1),))
    # #3712: Ausblick im Orte-Zeilenbau, Stunde " · 13:00" / " · 13 Uhr" statt "@13".
    assert zeile.endswith("  light · 13:00"), zeile
    assert "⚡" not in zeile, zeile
    assert _ausblick_zeile("de", thunder="LOW", hourly_thunder=(
        HourlyValue(hour=13, value=1),)).endswith("  leicht · 13 Uhr")


def test_f002_fester_zweig_en_tag_gemischter_token_mit_blitz():
    """F002: gemischter Token (light frueh, high spaeter) behaelt das ⚡ --
    Regressionsanker gegen eine Ueberkorrektur der LOW-Regel in EN."""
    zeile = _ausblick_zeile("en", thunder="HIGH", hourly_thunder=(
        HourlyValue(hour=11, value=1), HourlyValue(hour=15, value=3)))
    assert zeile.endswith("⚡light · 11:00 (high · 15:00)"), zeile  # #3712


def _gedreht(lang: str, outlook_metrics, **stufe):
    """#3840: gedrehter Ausblick (konfigurierbarer Zweig) der echten Trip-Bubble."""
    from i18n import t
    from tests.helpers.ausblick_gedreht import ausblick_lesen

    trend = _trend(date(2026, 10, 30))
    trend[0].update(stufe)
    kopf = t("telegram.kopf.ausblick", lang)
    bubble = [b for b in build_texts(lang=lang, multi_day_trend=trend,
                                     outlook_metrics=outlook_metrics) if b.startswith(kopf)]
    assert len(bubble) == 1, bubble
    a = ausblick_lesen(bubble[0], kopf)
    return a, a.werte(t("telegram.ausblick_zeile.thunder", lang))


def test_f003_konfigurierbarer_zweig_en_med_und_low():
    """F003: konfigurierbarer Zweig (outlook_metrics mit thunder) -- EN MED
    „⚡medium“, LOW „light“ ohne ⚡; faengt fehlendes ``lang`` an
    thunder_cell_telegram im konfigurierbaren Zweig (narrow.py)."""
    metriken = ["temperature", "thunder"]
    # #3840: gedreht -- die Gewitter-Zelle traegt die Stufe (⚡ entfaellt in der Zelle).
    a_med, med = _gedreht("en", metriken, thunder="MED", cells=["5/15", "x"])
    assert med and med[0] == "medium", a_med.tabelle
    a_low, low = _gedreht("en", metriken, thunder="LOW", cells=["5/15", "x"])
    assert low and low[0] == "light", a_low.tabelle
    alles = "\n".join(a_med.tabelle + a_med.darunter + a_low.tabelle + a_low.darunter)
    assert "mittel" not in alles and "leicht" not in alles, alles


def test_f003_konfigurierbarer_zweig_en_tag_token_englisch():
    """F003: konfigurierbarer Zweig mit Stundenreihe -- der Tages-Token
    ``medium@13`` stammt aus ``format_trend_tokens(..., lang=lang)``; faengt
    fehlendes ``lang`` an format_trend_tokens im konfigurierbaren Zweig."""
    a, werte = _gedreht("en", ["temperature", "thunder"], thunder="MED",
                        cells=["5/15", "x"], hourly_thunder=(HourlyValue(hour=13, value=2),))
    # #3840: Stufe in der Zelle, der volle Tages-Token als Vermerk unter der Tabelle.
    assert werte and werte[0] == "medium", a.tabelle
    assert f"{a.tage[0]} ↳ ⚡ medium · 13:00" in a.darunter, a.darunter
    assert "mittel" not in "\n".join(a.tabelle + a.darunter)
