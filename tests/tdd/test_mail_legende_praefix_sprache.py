"""Legenden-Präfix der HTML-Mails folgt der Nutzersprache (#3576, ADR-0104).

Geprüft wird das gerenderte HTML beider Mail-Arten (Trip-Briefing, Ortsvergleich)
in DE und EN, ohne Mocks: der Präfix-Span direkt vor den Farbpunkten der Legende.
"""
from __future__ import annotations

import re
from zoneinfo import ZoneInfo

import pytest

# Trip-HTML: Präfix-Span der Risiko-Legende (eigene helle Section vor dem Footer).
_TRIP_PRAEFIX = re.compile(
    r'letter-spacing:0\.12em;color:#9a978d;text-transform:uppercase;'
    r'margin-right:12px;">([^<]+)</span>'
)
# Vergleichs-HTML: Präfix-Span vor den Legenden-Punkten.
_VERGLEICH_PRAEFIX = re.compile(
    r'text-transform:uppercase;margin-right:16px;">([^<]+)</span>'
    r'<span style="display:inline-block;margin-right:16px;'
)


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


def _vergleich_html(lang: str) -> str:
    from tests.helpers.vergleichs_mail_fixture import render_mail

    html, _text = render_mail(lang)
    return html


def _praefix(pattern: re.Pattern[str], html: str) -> str:
    treffer = pattern.findall(html)
    assert len(treffer) == 1, f"Legenden-Präfix nicht eindeutig gefunden: {treffer!r}"
    return treffer[0]


def test_deutsche_trip_mail_zeigt_risiko_praefix():
    """AC-1: DE-Trip-Mail zeigt „RISIKO“ statt „RISK“ über der Farblegende."""
    html = _trip_html("de")
    assert _praefix(_TRIP_PRAEFIX, html) == "RISIKO"
    assert ">RISK<" not in html


def test_deutsche_vergleichs_mail_zeigt_risiko_praefix():
    """AC-2: DE-Vergleichs-Mail zeigt „Risiko“ (CSS setzt Großbuchstaben)."""
    html = _vergleich_html("de")
    assert _praefix(_VERGLEICH_PRAEFIX, html) == "Risiko"
    assert ">Risk<" not in html


@pytest.mark.parametrize(
    ("render", "pattern", "erwartet"),
    [(_trip_html, _TRIP_PRAEFIX, "RISK"), (_vergleich_html, _VERGLEICH_PRAEFIX, "Risk")],
    ids=["trip", "vergleich"],
)
def test_englische_mails_behalten_risk(render, pattern, erwartet):
    """AC-3: EN-Mails behalten den Präfix byte-gleich („RISK“ bzw. „Risk“)."""
    assert _praefix(pattern, render("en")) == erwartet
