"""#3706 Scheibe A1: Trip-Briefing in der Telegram-Kurzform, ein Token je Zeile.

SPEC: docs/specs/modules/feat_3706_telegram_kurzform_zeilen.md
(AC-1, AC-7, AC-8 Etappenkopf, AC-12, AC-13, AC-15)

Echter Versandweg ``NotificationService.send_trip_report`` mit lokalen
Aufzeichnungs-Servern fuer Telegram und seven.io (Muster und Fixture aus
``test_telegram_kurzstil_trip_briefing.py``): verglichen wird die real
zugestellte Telegram-Nutzlast mit der real zugestellten SMS.
AC-6/AC-14 (SMS-, Langform-, E-Mail-, Premium-Goldens byte-gleich) und AC-15
(Vorschau liest ``report.sms_text``) decken die bestehenden Tests ab; hier nur
die Zusicherung, dass die SMS einzeilig bleibt.

RED: die Kurzform sendet heute ``report.sms_text`` unveraendert (eine Zeile).
"""
from __future__ import annotations

import json
from datetime import datetime, timezone

import output.channels.telegram as tg_module
from app.loader import get_data_dir
from services.notification_service import NotificationService
from services.official_alerts.models import OfficialAlert
from tests.helpers.kurzform_zeilen import pruefe_paritaet_mehrzeilig, zeilen
from tests.helpers.sms_empfaenger import mit_profil_kanaele
from tests.tdd.test_telegram_kurzstil_trip_briefing import (
    _make_request, _make_trip, _settings, _SMSStub, _TelegramStub,
)

_GEFAHREN = ["thunderstorm", "rain", "wind_gust", "snow", "black_ice", "extreme_heat",
             "extreme_cold", "wildfire_risk", "flood", "access_ban", "avalanche"]


def _ueberlast_warnungen() -> list[OfficialAlert]:
    return [OfficialAlert(source="meteoalarm", hazard=h, level=4, label=h,
                          valid_from=datetime(2026, 5, 1, 9 + i % 5, tzinfo=timezone.utc),
                          valid_to=datetime(2026, 5, 1, 15 + i % 3, tzinfo=timezone.utc),
                          region_label="Haute-Corse") for i, h in enumerate(_GEFAHREN)]


def _versand(monkeypatch, *, name="Kurzstil-Trip", lang="de", ueberlast=False):
    tg, sms = _TelegramStub(), _SMSStub()
    try:
        monkeypatch.setattr(tg_module, "TELEGRAM_API_BASE", tg.base_url)
        settings = _settings(tg.port, sms.port)
        uid = f"tdd-3706-a1-{lang}"
        d = get_data_dir(uid)
        d.mkdir(parents=True, exist_ok=True)
        (d / "user.json").write_text(json.dumps({"id": uid, "tier": "standard", "language": lang}))
        svc = NotificationService(settings=settings, user_id=mit_profil_kanaele(uid, settings))
        trip = _make_trip("kurzform")
        trip.name = name
        request = _make_request(trip, send_sms=True)
        if ueberlast:
            request.segment_weather[0].official_alerts = _ueberlast_warnungen()
        svc.send_trip_report(request)
    finally:
        tg.stop()
        sms.stop()
    assert len(tg.sent) == 1 and len(sms.received) == 1
    return tg.sent[0]["text"], sms.received[0]["text"]


def test_ac1_ac7_ein_token_je_zeile_und_normalisiert_gleich_sms(monkeypatch):
    tg, sms = _versand(monkeypatch)
    pruefe_paritaet_mehrzeilig(tg, sms)
    # Kopf "Kurzstil-T" ohne Leerzeichen: jede SMS-Einheit ist genau eine Zeile.
    assert tg.split("\n") == sms.split(" "), tg


def test_ac8_etappenkopf_mit_km_bleibt_eine_zeile(monkeypatch):
    tg, sms = _versand(monkeypatch, name="Col de Lar km0-11")
    assert sms.startswith("Col de Lar km0-11 "), sms
    pruefe_paritaet_mehrzeilig(tg, sms)
    assert tg.split("\n")[0] == "Col de Lar km0-11", tg
    assert tg.split("\n")[1:] == sms[len("Col de Lar km0-11 "):].split(" "), tg


def test_ac12_deutsch_und_englisch_gleiche_zeilenstruktur(monkeypatch):
    tg_de, _ = _versand(monkeypatch, lang="de")
    tg_en, _ = _versand(monkeypatch, lang="en")
    assert len(zeilen(tg_de)) > 1, tg_de
    assert tg_de.split("\n") == tg_en.split("\n"), (tg_de, tg_en)


def test_ac13_ueberlast_gleiche_kuerzung_in_sms_und_telegram(monkeypatch):
    tg, sms = _versand(monkeypatch, name="Col de Lar km1000-1150", ueberlast=True)
    assert len(sms) <= 160, (len(sms), sms)
    assert "SU2" not in sms and "!TS:H@11" in sms, f"Vorbedingung Kuerzung: {sms}"
    pruefe_paritaet_mehrzeilig(tg, sms)
    assert "SU2" not in zeilen(tg) and "!TS:H@11" in zeilen(tg), tg


def test_ac9_token_mit_innerem_leerzeichen_bleibt_eine_zeile():
    """AC-9 (Adversary F001): ein Token mit innerem Leerzeichen (Zeitfenster
    ``@Do15 13-18``) bleibt in der Kurzform unzerteilt genau EINE Zeile.

    Direkt am gemeinsamen Zeichner ``render_line`` mit realen Token-Objekten:
    derselbe Aufruf liefert mit Trenner " " die SMS, mit "\\n" die Kurzform."""
    from output.tokens.dto import Token, TokenLine
    from output.tokens.render import render_line

    def _linie() -> TokenLine:
        return TokenLine(stage_name="Col de Lar km0-11", report_type="morning", tokens=(
            Token("N", "8", "forecast", 10, list_position=0),
            Token("G", "45->72@Do15 13-18", "forecast", 20, list_position=1),
            Token("TS:", "H@Do15 14-17", "official_alert", 90),
            Token("R", "2@14", "forecast", 30, list_position=2),
        ))

    sms = render_line(_linie(), 160)
    tg = render_line(_linie(), 160, trenner="\n")
    assert sms == "Col de Lar km0-11 N8 G45->72@Do15 13-18 !TS:H@Do15 14-17 R2@14", sms
    pruefe_paritaet_mehrzeilig(tg, sms)
    assert tg.split("\n") == [
        "Col de Lar km0-11", "N8", "G45->72@Do15 13-18", "!TS:H@Do15 14-17", "R2@14",
    ], tg
