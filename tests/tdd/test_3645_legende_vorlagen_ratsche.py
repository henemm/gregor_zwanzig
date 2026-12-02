"""Mail-Legende erklärt Grün als „ohne Farbe“ und Ratsche Vorlagen ⇒ Ampel-Leser (#3645).

SPEC: docs/specs/modules/fix_3645_legende_gruen.md

Ohne Mocks: beide HTML-Mails (Trip-Briefing, Ortsvergleich) werden echt in DE
und EN gerendert; die Beschriftung neben dem grünen Legendenpunkt wird aus dem
HTML gelesen. Die Ratsche liest die echten Vorlagen ``AMPEL_TEMPLATES`` und
die Leser-Mengen aus ``app.ampel``.
"""
from __future__ import annotations

import re
from zoneinfo import ZoneInfo

import pytest

GRUEN = "#2f8a3e"

# Trip-HTML: grüner Legendenpunkt, danach das Beschriftungs-Span.
_TRIP_GRUEN = re.compile(
    r'background:' + GRUEN + r';flex-shrink:0;"></span>'
    r'<span style="[^"]*">([^<]+)</span>'
)
# Vergleichs-HTML: grüner Legendenpunkt, danach die Beschriftung als Text.
_VERGLEICH_GRUEN = re.compile(
    r'background:' + GRUEN + r';margin-right:6px;vertical-align:middle;"></span>([^<]+)</span>'
)

SOLL = {"de": "unkritisch / ohne Farbe", "en": "no concern / uncoloured"}


def _trip_html(lang: str) -> str:
    from src.output.renderers.email.html import render_html
    from tests.unit.test_renderers_email import _common_kwargs

    kw = _common_kwargs()
    return render_html(
        segments=kw["segments"], seg_tables=kw["seg_tables"], trip_name="Test-Trip",
        report_type="evening", dc=kw["display_config"], night_rows=[],
        thunder_forecast=None, changes=None, stage_name=kw["stage_name"],
        stage_stats=None, multi_day_trend=None, compact_summary=None,
        tz=ZoneInfo("Europe/Berlin"), friendly_keys=kw["friendly_keys"], lang=lang,
    )


def _vergleich_mail(lang: str) -> tuple[str, str]:
    from tests.helpers.vergleichs_mail_fixture import render_mail

    return render_mail(lang)


def _gruen_label(pattern: re.Pattern[str], html: str) -> str:
    treffer = pattern.findall(html)
    assert len(treffer) == 1, f"Grüner Legendenpunkt nicht eindeutig gefunden: {treffer!r}"
    return treffer[0]


# ---------------------------------------------------------------------------
# AC-1 bis AC-3: Legende in beiden HTML-Mails, DE und EN
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("lang", ["de", "en"])
def test_trip_mail_legende_erklaert_gruen_ohne_farbe(lang):
    """AC-1/AC-3: Trip-Briefing-Legende nennt Grün „unkritisch / ohne Farbe“ bzw. EN-Pendant."""
    assert _gruen_label(_TRIP_GRUEN, _trip_html(lang)) == SOLL[lang]


@pytest.mark.parametrize("lang", ["de", "en"])
def test_vergleichs_mail_legende_erklaert_gruen_ohne_farbe(lang):
    """AC-2/AC-3: Ortsvergleich-Legende (render_compare_html) nennt dieselbe Beschriftung."""
    html, _text = _vergleich_mail(lang)
    assert _gruen_label(_VERGLEICH_GRUEN, html) == SOLL[lang]


@pytest.mark.parametrize("lang", ["de", "en"])
def test_klartext_der_vergleichs_mail_ohne_legende_und_unveraendert(lang):
    """AC-4: Klartext-Teil trägt keine Risiko-Legende und bleibt byte-gleich zur Golden."""
    from tests.helpers.vergleichs_mail_fixture import golden_pfad

    _html, text = _vergleich_mail(lang)
    assert SOLL[lang] not in text
    assert text == golden_pfad(f"ortsvergleich_3orte.{lang}.txt").read_text(encoding="utf-8")


# ---------------------------------------------------------------------------
# AC-5: Ratsche Vorlagen mit Grenzwert ⇒ von der Ampel gelesen oder benannte Ausnahme
# ---------------------------------------------------------------------------

#: Metrik -> Begründung (befristet, je mit offenem Issue). ``temperature_night``
#: (#3650) ist seit #2799 S7a3b in AMPEL_LESER und daher keine Ausnahme mehr.
AUSNAHMEN: dict[str, str] = {
    "freezing_level": "#2799: Ampel relativ zur Etappen-/Ortshöhe, noch nicht gelesen",
    "snowfall_limit": "#2799: Ampel relativ zur Etappen-/Ortshöhe, noch nicht gelesen",
}


def _hat_grenzwert(eintrag: dict) -> bool:
    return any(
        wert is not None
        for seite in ("lower", "upper")
        for wert in (eintrag.get(seite) or {}).values()
    )


def _metriken_mit_grenzwert() -> set[str]:
    from app.ampel_templates import AMPEL_TEMPLATES

    return {
        mid
        for vorlage in AMPEL_TEMPLATES.values()
        for mid, eintrag in vorlage["metrics"].items()
        if _hat_grenzwert(eintrag)
    }


def test_ratsche_jede_vorlagen_grenze_wird_gelesen_oder_ist_ausnahme():
    """AC-5: Metrik mit Grenzwert in einer Vorlage liegt in AMPEL_LESER ∪ AMPEL_ABGELEITET ∪ AUSNAHMEN."""
    from app.ampel import AMPEL_ABGELEITET, AMPEL_LESER

    erlaubt = set(AMPEL_LESER) | set(AMPEL_ABGELEITET) | set(AUSNAHMEN)
    ungelesen = _metriken_mit_grenzwert() - erlaubt
    assert not ungelesen, (
        f"Vorlagen setzen Grenzwerte für {sorted(ungelesen)}, die die Ampel nicht liest. "
        "In AMPEL_LESER aufnehmen oder hier als begründete Ausnahme mit Issue führen.")


@pytest.mark.parametrize("metrik", sorted(AUSNAHMEN))
def test_ratsche_ausnahme_ist_aktuell(metrik):
    """AC-5 Gegenrichtung: jede Ausnahme hat echte Grenzwerte und wird (noch) nicht gelesen."""
    from app.ampel import AMPEL_ABGELEITET, AMPEL_LESER

    assert metrik in _metriken_mit_grenzwert(), f"{metrik}: keine Grenzwerte mehr, Ausnahme streichen"
    assert metrik not in AMPEL_LESER | AMPEL_ABGELEITET, (
        f"{metrik}: wird inzwischen gelesen, Ausnahme ({AUSNAHMEN[metrik]}) streichen")
