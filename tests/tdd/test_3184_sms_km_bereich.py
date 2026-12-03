"""TDD RED -- Issue #3184: Trip-SMS verliert den km-Bereich im Etappennamen.

SPEC: docs/specs/modules/feat_3184_sms_km_bereich.md
Echter Versandweg ``SMSTripFormatter().format_sms``, kein Mock.
"""
from __future__ import annotations

from output.renderers.sms_trip import SMSTripFormatter
from tests.helpers.ampel_allgemein import AMPEL_ALLGEMEIN
from tests.tdd import _sms_token_format_fixtures as F


def _format_sms(stage_name: str) -> str:
    return SMSTripFormatter().format_sms(
        [F.segment()], stage_name=stage_name, report_type="evening", tz=F.TZ,
        night_weather=F.night_weather(), max_length=160, ampel=AMPEL_ALLGEMEIN,
    )


def test_ac1_km_bereich_bleibt_im_kopf():
    sms = _format_sms("GR221 Mallorca km0-11")
    assert sms.startswith("GR221 Mall km0-11 "), sms


def test_ac2_name_ohne_km_wird_weiter_gekuerzt():
    assert _format_sms("Ballone Langname").startswith("Ballone La "), _format_sms("Ballone Langname")
    assert _format_sms("Etappe 3: Kamm").startswith("E3 ")


def test_ac3_teilstring_km_ist_kein_km_bereich():
    assert _format_sms("Wanderung Okmulgee").startswith("Wanderung "), _format_sms("Wanderung Okmulgee")
    assert _format_sms("Tagesetappe Parkmuseum Rundweg").startswith("Tagesetapp "), _format_sms("Tagesetappe Parkmuseum Rundweg")


def test_ac3_km_bereich_mit_leerzeichen():
    assert _format_sms("GR221 Mallorca km 5-9").startswith("GR221 Mall km 5-9 ")


def test_ac3_km_hinter_buchstabe_oder_ziffer_ist_kein_km_bereich():
    assert _format_sms("Marathon10km5").startswith("Marathon10 "), _format_sms("Marathon10km5")
    assert _format_sms("Huette5km3 Rundweg").startswith("Huette5km3 "), _format_sms("Huette5km3 Rundweg")


def test_f_m1_ueberlanger_km_bereich_bricht_versand_nicht_ab():
    sms = _format_sms("Tour km0-" + "1" * 300)
    assert len(sms) <= 160, sms


def test_f_m2_km_ohne_ziffer_ist_kein_km_bereich():
    assert _format_sms("Tour km Rundweg").startswith("Tour km Ru"), _format_sms("Tour km Rundweg")
