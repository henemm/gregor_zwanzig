"""#3706 Scheibe C: amtliche Warnung und Entwarnung in der Telegram-Kurzform mit Zeilen.

SPEC: docs/specs/modules/feat_3706_telegram_kurzform_zeilen.md (AC-5, AC-8, AC-9)
      docs/specs/modules/feat_3760_amtlich_kurzform_zeilen.md (AC-1 bis AC-6)

Orte: ``official_telegram_text(style="kurzform")`` gegen den amtlichen SMS-Text
(``render_official_alert_sms_with_allclears``), Warn-Objekte aus
``tests/helpers/amtliche_warnungen_fixture.py``. Trip: echter Versand
``NotificationService.send_official_alert`` mit lokalen Aufzeichnungs-Servern
(Muster ``test_telegram_kurzstil_trip_alert.py``). Eine Warnung = Token + Zeit +
Orte = eine Zeile; das ``+`` der Entwarnung steht am ersten Entwarn-Token.
AC-6/AC-14 decken ``tests/golden/test_amtliche_warnungen_golden.py`` ab.

RED: die Kurzform sendet heute den amtlichen SMS-Text einzeilig.
"""
from __future__ import annotations

import dataclasses
from datetime import datetime, timezone
from types import SimpleNamespace

import pytest

import output.channels.telegram as tg_module
from output.renderers.alert.official_alerts import render_official_alert_sms_with_allclears
from services.alert_channel_texts import official_telegram_text
from services.notification_service import NotificationService
from services.official_alerts.models import OfficialAlert
from tests.helpers import amtliche_warnungen_fixture as af
from tests.helpers.kurzform_zeilen import pruefe_paritaet_mehrzeilig, zeilen
from tests.helpers.nutzer_tier import nutzer_mit_tier
from tests.helpers.sms_empfaenger import mit_profil_kanaele
from tests.tdd.test_telegram_kurzstil_trip_alert import (
    _make_trip, _settings, _SMSStub, _TelegramStub,
)

ENTWARNUNG = ["+TS:M>- Seg 1", "HT:M>0 Route"]


def _orte(fall: str, mit_entwarnung: bool) -> tuple[str, str]:
    warn = af.notices_fuer(fall, "de")
    ac = af.allclears("de") if mit_entwarnung else []
    sms = render_official_alert_sms_with_allclears(warn, ac, tz=af.TZ)[0]
    tg = official_telegram_text(warn, ac, style="kurzform", prefix="GR20 Golden",
                                source_label="Quelle", tz=af.TZ, lang="de")
    return tg, sms


def test_ac5_ac9_orte_mehrere_warnungen_je_eine_zeile():
    tg, sms = _orte("gemischte_stufen", False)
    pruefe_paritaet_mehrzeilig(tg, sms)
    assert zeilen(tg) == ["!AB nur Toulon", "FR:M nur Bastia", "HT:L Do01-23:59 alleOrte"], tg


def test_ac5_ac8_orte_warnung_mit_kopf_und_entwarnung_plus_am_ersten_token():
    tg, sms = _orte("ortsvergleich_nur", True)
    pruefe_paritaet_mehrzeilig(tg, sms)
    assert zeilen(tg) == ["nur Hyeres:", "!WG:M Do23-Fr04", "RA:M Fr07-13", *ENTWARNUNG], tg


def test_ac5_trip_warnung_und_entwarnung_im_versand(monkeypatch):
    def warnung(hazard, stunde):
        return OfficialAlert(source="vigilance", hazard=hazard, level=3, label=hazard,
                             valid_from=datetime(2026, 5, 1, stunde, tzinfo=timezone.utc),
                             valid_to=datetime(2026, 5, 1, stunde + 6, tzinfo=timezone.utc),
                             region_label="Haute-Corse")

    gewitter = OfficialAlert(source="geosphere_warn", hazard="thunderstorm", level=1,
                             label="Gewitter", region_label="Innsbruck-Land")
    roh = [SimpleNamespace(kind="lowered", alert=gewitter, scope_ids=["1"], old_rank=3,
                           new_rank=1, old_level=3, new_level=1),
           SimpleNamespace(kind="ended", alert=af.hitze(), scope_ids=[], old_rank=3,
                           new_rank=0, old_level=3, new_level=0)]
    tg_stub, sms_stub = _TelegramStub(), _SMSStub()
    try:
        monkeypatch.setattr(tg_module, "TELEGRAM_API_BASE", tg_stub.base_url)
        settings = _settings(sms_port=sms_stub.port)
        svc = NotificationService(settings=settings, user_id=mit_profil_kanaele(
            nutzer_mit_tier("tdd-3706-c-trip"), settings))
        svc.send_official_alert(
            trip=_make_trip("kurzform", send_sms=True),
            notices=[(warnung("thunderstorm", 12), ["1"]), (warnung("wind_gust", 14), ["1"])],
            effective_channels={"telegram", "sms"}, telegram_style="kurzform", allclears=roh)
    finally:
        tg_stub.stop()
        sms_stub.stop()
    tg, sms = tg_stub.sent[0]["text"], sms_stub.received[0]["text"]
    assert " +" in sms, f"Vorbedingung: Entwarnung in der SMS: {sms}"
    pruefe_paritaet_mehrzeilig(tg, sms)
    plus = [z for z in zeilen(tg) if z.startswith("+")]
    assert len(plus) == 1 and len(plus[0]) > 1, f"+ am ersten Entwarn-Token: {tg}"


# --- #3760 Zusatztests (Spec feat_3760, AC-4 bis AC-6, Kopf-Regel 2) ---


def _tg_sms(warn, ac, lang="de"):
    sms = render_official_alert_sms_with_allclears(warn, ac, tz=af.TZ)[0]
    tg = official_telegram_text(warn, ac, style="kurzform", prefix="GR20 Golden",
                                source_label="Quelle", tz=af.TZ, lang=lang)
    return tg, sms


def test_3760_nur_entwarnung_kopf_und_entwarnblock():
    """Nur-Entwarnung mit gemeinsamem Ort: Kopf allein, je Entwarnung eine Zeile, + am ersten."""
    ac = [dataclasses.replace(n, sms_scope="Seg 1") for n in af.allclears("de")]
    tg, sms = _tg_sms([], ac)
    pruefe_paritaet_mehrzeilig(tg, sms)
    z = zeilen(tg)
    assert z[0] == "Seg 1:", tg
    assert z[1].startswith("+") and len(z[1]) > 1 and not z[2].startswith("+"), tg
    assert len(z) == 1 + len(ac), tg


def test_3760_ac4_ueberlast_gleiche_kuerzung_plus_k_eigene_zeile():
    """Zu viele Warnungen: SMS und Telegram lassen dieselben weg, `+k` steht allein in der letzten Zeile."""
    basis = af.notices_fuer("gemischte_stufen", "de")
    viele = [dataclasses.replace(basis[i % len(basis)], sms_scope=f"Ortschaft-Nummer-{i:02d}")
             for i in range(12)]
    tg, sms = _tg_sms(viele, [])
    assert len(sms) <= 140 and " +" in sms, f"Vorbedingung Ueberlast: {sms}"
    pruefe_paritaet_mehrzeilig(tg, sms)
    letzte = zeilen(tg)[-1]
    assert letzte.startswith("+") and letzte[1:].isdigit(), tg


def test_3760_etappen_praefix_und_ortskopf_bleiben_eine_zeile():
    """Regel 2: `S5 Seg 1:` (Praefix + gemeinsamer Ort) ist eine Zeile, danach je Warnung eine Zeile."""
    basis = af.notices_fuer("ortsvergleich_nur", "de")
    warn = [dataclasses.replace(n, stage_number=5, sms_scope="Seg 1") for n in basis]
    tg, sms = _tg_sms(warn, [])
    pruefe_paritaet_mehrzeilig(tg, sms)
    z = zeilen(tg)
    assert z[0] == "S5 Seg 1:", tg
    assert len(z) == 1 + len(warn), tg


def test_3760_ac5_de_gleich_en():
    """ADR-0104: Kurzform sprachunabhaengig, Text und Zeilen in DE und EN gleich."""
    warn = af.notices_fuer("ortsvergleich_nur", "de")
    ac = af.allclears("de")
    tg_de, _ = _tg_sms(warn, ac, "de")
    tg_en, _ = _tg_sms(warn, ac, "en")
    assert "\n" in tg_de, tg_de
    assert tg_de == tg_en


def test_3760_ac6_sms_unveraendert_einzeilig():
    """Default-Trenner: die amtliche SMS bleibt einzeilig wie bisher."""
    tg, sms = _orte("ortsvergleich_nur", True)
    assert sms == "nur Hyeres: !WG:M Do23-Fr04 RA:M Fr07-13 +TS:M>- Seg 1 HT:M>0 Route"


# --- #3760 Nachtrag Gegenpruefung (F001-F003: Praefix ohne Ortskopf, Notschnitt) ---


def test_3760_etappen_praefix_ohne_ortskopf_eigene_zeile():
    """F001: uneinheitliche Orte + Etappe 5: `S5` steht allein in der ersten Zeile,
    danach je Warnung eine Zeile; die SMS beginnt unveraendert mit `S5 `."""
    warn = [dataclasses.replace(n, stage_number=5)
            for n in af.notices_fuer("gemischte_stufen", "de")]
    tg, sms = _tg_sms(warn, [])
    pruefe_paritaet_mehrzeilig(tg, sms)
    assert zeilen(tg) == ["S5", "!AB nur Toulon", "FR:M nur Bastia", "HT:L Do01-23:59 alleOrte"], tg
    assert sms == "S5 !AB nur Toulon FR:M nur Bastia HT:L Do01-23:59 alleOrte", sms


def _nur_entwarnung(ac, limit):
    sms = render_official_alert_sms_with_allclears([], ac, tz=af.TZ, limit=limit)
    tg = render_official_alert_sms_with_allclears([], ac, tz=af.TZ, limit=limit, sep="\n")
    return tg, sms


def _pruefe_wortgrenzen_schnitt(gekuerzt: str, voll: str, limit: int) -> None:
    assert len(gekuerzt) <= limit and gekuerzt.endswith("..."), (gekuerzt, limit)
    kern = gekuerzt[:-3]
    assert voll.startswith(kern) and voll[len(kern)] in " \n", (
        f"Schnitt mitten im Token: {gekuerzt!r} aus {voll!r}")


def _viele_entwarnungen(gemeinsamer_ort: bool):
    ac = af.allclears("de")
    return [dataclasses.replace(ac[i % 2], sms_scope="Seg 1" if gemeinsamer_ort
                                else f"Ortschaft-{i:02d}") for i in range(12)]


@pytest.mark.parametrize("gemeinsamer_ort, limit", [(True, 40), (False, 140), (False, 60)])
def test_3760_nur_entwarnung_ueberlang_gleicher_schnitt(gemeinsamer_ort, limit):
    """F002/F003: ueberlange Nur-Entwarnung wird in SMS und Telegram an derselben
    Wortgrenze gekuerzt, endet mit `...`, bleibt <= limit und gilt in beiden als
    nicht zugestellt."""
    ac = _viele_entwarnungen(gemeinsamer_ort)
    (tg, tg_ok), (sms, sms_ok) = _nur_entwarnung(ac, limit)
    voll_tg, _ = _nur_entwarnung(ac, 10**6)
    voll_sms = _nur_entwarnung(ac, 10**6)[1][0]
    assert len(voll_sms) > limit, f"Vorbedingung ueberlang: {voll_sms}"
    pruefe_paritaet_mehrzeilig(tg, sms)
    _pruefe_wortgrenzen_schnitt(sms, voll_sms, limit)
    _pruefe_wortgrenzen_schnitt(tg, voll_tg[0], limit)
    assert tg_ok is False and sms_ok is False


def test_3760_nur_entwarnung_ueberlang_im_echten_telegram_pfad():
    """F002 ueber den Kanalbaustein: Kurzform (Limit 140) == gekuerzte SMS, normalisiert."""
    ac = _viele_entwarnungen(False)
    tg, sms = _tg_sms([], ac)
    pruefe_paritaet_mehrzeilig(tg, sms)
    assert sms.endswith("...") and len(sms) <= 140 and len(tg) <= 140, (tg, sms)


@pytest.mark.parametrize("gemeinsamer_ort", [True, False])
def test_3760_nur_entwarnung_genau_am_limit_bleibt_vollstaendig(gemeinsamer_ort):
    """F003: Text genau so lang wie das Limit -> vollstaendig, Entwarnung zugestellt;
    ein Zeichen weniger Limit -> gekuerzt, nicht zugestellt (beide Kanaele gleich)."""
    ac = _viele_entwarnungen(gemeinsamer_ort)
    (voll_tg, _), (voll_sms, _) = _nur_entwarnung(ac, 10**6)
    n = len(voll_sms)
    assert len(voll_tg) == n
    (tg, tg_ok), (sms, sms_ok) = _nur_entwarnung(ac, n)
    assert (tg, tg_ok, sms, sms_ok) == (voll_tg, True, voll_sms, True)
    (tg, tg_ok), (sms, sms_ok) = _nur_entwarnung(ac, n - 1)
    assert tg_ok is False and sms_ok is False
    assert len(tg) <= n - 1 and len(sms) <= n - 1 and sms.endswith("...")
    pruefe_paritaet_mehrzeilig(tg, sms)


@pytest.mark.parametrize("sep", [" ", "\n"])
def test_3760_stufe4_notschnitt_mit_trenner(sep):
    """Stufe 4: selbst das blanke Kuerzel passt nicht -> Wortgrenzen-Schnitt mit `...`,
    in SMS und Telegram-Kurzform identisch (das Kuerzel enthaelt keinen Zeilen-Trenner)."""
    from output.renderers.alert.official_alerts import _sms_pack_with_fallback

    text = _sms_pack_with_fallback("Seg 1:" + sep, ["!LANGES-KUERZEL Wort Wort Wort"], [],
                                   20, "", sep=sep)
    assert text == "!LANGES-KUERZEL...", repr(text)
