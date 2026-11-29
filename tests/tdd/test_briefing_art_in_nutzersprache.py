"""#3064: Briefing-Art in Befehlsantwort und Servicefehler-Mail in Nutzersprache.

Spec: docs/specs/fast/fix-3064-briefing-typ-de.md (AC-1..AC-4)

Ohne Mocks: AC-1..AC-3 laufen ueber den echten ``TripCommandProcessor`` mit
der Sprache, die ``process()`` je Nachricht setzt (``_lang``/``_en``);
AC-4 ueber den echten Mail-Baustein ``build_service_error_email_html``.
"""
from __future__ import annotations

import re

from services.notification_service import build_service_error_email_html
from services.trip_command_processor import TripCommandProcessor


def _prozessor(lang: str, kurzform: bool = False) -> TripCommandProcessor:
    p = TripCommandProcessor()
    p._lang = lang
    p._en = kurzform
    return p


def test_ac1_de_nutzer_abend_report_gesendet():
    antwort = _prozessor("de")._report_reply_body("sent", "evening")
    assert antwort == "Abend-Report wird jetzt gesendet.", antwort
    assert "Evening" not in antwort


def test_ac2_de_nutzer_morgen_report_nicht_gesendet():
    antwort = _prozessor("de")._report_reply_body("no_stage", "morning")
    assert antwort.startswith("Morgen-Report nicht gesendet:"), antwort
    assert "Morning" not in antwort


def test_ac2_de_alle_fehlerarten_mit_bindestrich():
    p = _prozessor("de")
    for outcome in ("no_weather", "no_channels", "channels_unreachable",
                    "already_in_progress", "invalid_preset", "kaputt"):
        antwort = p._report_reply_body(outcome, "morning")
        assert antwort.startswith("Morgen-Report nicht gesendet:"), (outcome, antwort)


def test_ac3_en_nutzer_unveraendert():
    antwort = _prozessor("en")._report_reply_body("sent", "evening")
    assert antwort == "Evening report is being sent now.", antwort


def test_ac3_kurzform_kanal_bleibt_englisch():
    antwort = _prozessor("de", kurzform=True)._report_reply_body("sent", "evening")
    assert antwort == "Evening report is being sent now.", antwort


def _report_zeile(html: str) -> str:
    m = re.search(r"<strong>Report:</strong>\s*([^<]*)<br>", html)
    assert m, html
    return m.group(1).strip()


def test_ac4_servicefehler_mail_de_zeigt_abend():
    html = build_service_error_email_html(
        "GR20", "evening", "  - Segment 2: HTTP 503", lang="de")
    assert _report_zeile(html) == "Abend"
    assert "Evening" not in html


def test_ac4_servicefehler_mail_en_zeigt_evening():
    html = build_service_error_email_html(
        "GR20", "evening", "  - Segment 2: HTTP 503", lang="en")
    assert _report_zeile(html) == "Evening"
