"""Issue #2924: Cooldown-Hinweis und Fusszeile der Alarm-Mail in viel zu
grosser Schrift (iPhone, Apple Mail).

SPEC: docs/specs/modules/fix_2924_alarm_mail_schriftgroesse.md

Echter Renderer ueber die deterministische Alarm-Fixture (#2667), keine Mocks.
Geprueft wird das HTML, das der Nutzer zugestellt bekommt.
"""
from __future__ import annotations

import re
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

import pytest

from tests.helpers.alarm_fixture import als_text, golden_pfad, render_fall

SPRACHEN = ("de", "en")
KASTEN_FAELLE = ("regen_einzel", "regen_buendel", "nachtrag")
ALLE_FAELLE = (
    "abweichung_wind", "abweichung_mehrfach", "regen_einzel",
    "regen_spaet", "regen_buendel", "nachtrag",
)

_KASTEN = re.compile(r'<div style="(border-left:4px solid [^"]*)">')
_FUSS = re.compile(r'<p style="([^"]*)">(?:Stand|As of|Updated)[^<]*</p>')
_BODY = re.compile(r'<body style="([^"]*)">')


def _html(fall: str, lang: str) -> str:
    return render_fall(fall, lang)["html"]


@pytest.mark.parametrize("lang", SPRACHEN)
@pytest.mark.parametrize("fall", KASTEN_FAELLE)
def test_ac1_hinweiskasten_feste_groesse_14px(fall, lang):
    kaesten = _KASTEN.findall(_html(fall, lang))
    assert kaesten, f"{fall}/{lang}: kein Hinweiskasten gerendert"
    for stil in kaesten:
        assert "font-size:14px" in stil, f"{fall}/{lang}: Kasten ohne 14px: {stil}"


@pytest.mark.parametrize("lang", SPRACHEN)
@pytest.mark.parametrize("fall", ALLE_FAELLE)
def test_ac2_fusszeile_stand_13px(fall, lang):
    html = _html(fall, lang)
    fuesse = _FUSS.findall(html)
    assert fuesse, f"{fall}/{lang}: keine Stand-Fusszeile gefunden"
    for stil in fuesse:
        assert "font-size:13px" in stil, f"{fall}/{lang}: Fusszeile ohne 13px: {stil}"


@pytest.mark.parametrize("lang", SPRACHEN)
@pytest.mark.parametrize("fall", ALLE_FAELLE)
def test_ac3_body_schaltet_ios_autosizing_ab(fall, lang):
    m = _BODY.search(_html(fall, lang))
    assert m, f"{fall}/{lang}: kein <body style>"
    assert "-webkit-text-size-adjust:100%" in m.group(1)
    assert "text-size-adjust:100%" in m.group(1).replace("-webkit-text-size-adjust", "")


@pytest.mark.parametrize("lang", SPRACHEN)
@pytest.mark.parametrize("fall", ALLE_FAELLE)
def test_ac4_ac5_textkanaele_byte_gleich(fall, lang):
    k = render_fall(fall, None if lang == "de" else lang)
    assert als_text(k).encode("utf-8") == golden_pfad(fall, lang, "txt").read_bytes()


def test_ac6_legacy_deviation_alert_unveraendert():
    from output.renderers.alert.render import render_deviation_alert

    html, _plain = render_deviation_alert(
        [], [], "Trip", tz=ZoneInfo("Europe/Berlin"),
        sent_at=datetime(2026, 10, 29, 4, 0, tzinfo=timezone.utc),
    )
    assert html.startswith('<html><body style="font-family:sans-serif;">')
    assert "text-size-adjust" not in html
    assert "font-size" not in html


@pytest.mark.parametrize("lang", SPRACHEN)
def test_ac2_ac3_nur_verschiebung_mail(lang):
    """AC-2/AC-3 im Pfad `_render_email_onset_shift_only`: Nachricht NUR mit
    Beginn-Verschiebung (keine events), echter Renderer ueber render_email."""
    from app.ampel import resolve_ampel
    from output.renderers.alert.model import AlertMessage
    from output.renderers.alert.render import render_email
    from tests.helpers.alarm_fixture import _verschiebung

    msg = AlertMessage(
        trip_short="GR20 Golden", stand_at="06:00", events=(),
        onset_shift_events=(_verschiebung(),), ampel=resolve_ampel(None),
    )
    html, _plain = render_email(msg, lang=lang)
    m = _BODY.search(html)
    assert m, f"{lang}: kein <body style>"
    assert "-webkit-text-size-adjust:100%" in m.group(1)
    assert "text-size-adjust:100%" in m.group(1).replace("-webkit-text-size-adjust", "")
    fuesse = _FUSS.findall(html)
    assert fuesse, f"{lang}: keine Stand-Fusszeile gefunden"
    for stil in fuesse:
        assert "font-size:13px" in stil, f"{lang}: Fusszeile ohne 13px: {stil}"
