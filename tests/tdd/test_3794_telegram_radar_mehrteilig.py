"""TDD RED -- #3794: Telegram-Radar-Buendel mehrteilig statt still gekuerzt.

SPEC: docs/specs/modules/fix_3794_telegram_radar_mehrteilig.md (AC-1 bis AC-10)

Nachweisform (Kern-Schicht, ohne Netz nach aussen, kein Mock()/patch()/MagicMock):

* Renderer: echter ``render_telegram_parts`` / ``render_telegram`` ueber die Fixture
  ``buendel_viele`` (``tests/tdd/_3713_alarm_fixture.py``, fuer 60 und 200 Orte
  parametrisiert) und den Golden-Fall ``regen_buendel``.
* Versandplan: echte ``render_channel_texts`` / ``plan_telegram``.
* Dispatcher: echter ``NotificationService.send_multi_location_radar_alert`` gegen einen
  ECHTEN lokalen HTTP-Server als Telegram-Bot-API (``TELEGRAM_API_BASE`` umgelenkt,
  Bauart ``_TelegramStub``/``_FakeTelegram`` aus ``test_radar_alert_telegram_style.py``
  und ``test_3710_telegram_orte_versand.py``); bewiesen wird die real gesendete Nutzlast,
  ein gezielter HTTP-500 laesst einzelne Teile scheitern.
* Vorschau: echter ``render_compare_alert_preview`` gegen einen Vergleich mit 60 Orten
  auf Platte (isolierter Daten-Root, echte Nutzerkennung).
* Vorher-Stand: ``tests/fixtures/alarm_3794_mehrteilig/vorher.json`` -- VOR dem Umbau
  mit ``uv run python -m tests.tdd._3713_alarm_fixture 3794`` erzeugt.

Neue Funktionen werden INNERHALB der Testfunktionen importiert, damit die
Regressionstests (AC-1 Teil 1, AC-10) schon heute laufen.

Orakel der Kopfzeile ist der Spec-Wortlaut (nicht der Katalog), damit ein falscher
Katalogtext auffaellt: DE „Regen-Alarm: {n} Orte · Teil {i}/{m}“,
EN „Rain alert: {n} locations · part {i}/{m}“.
"""
from __future__ import annotations

import http.server
import json
import logging
import re
import socket
import threading

import pytest

import output.channels.telegram as tg_module
from app.config import Settings
from tests.helpers import alarm_fixture as af
from tests.helpers.telegram_empfaenger import numerische_chat_id, profil_chat
from tests.tdd._3713_alarm_fixture import (
    EINZUG, FAELLE_3794_TELEGRAM, ORTSZAHLEN_3794, TELEGRAM_MAX, TEST_PREFIX, bloecke,
    buendel_orte, buendel_viele, esc, kanaele_msg, klartext, referenz_3794, sichtbare_zeilen,
    telegram, zeile2,
)

SPRACHEN = ("de", "en")
KOPF_TEIL = {
    "de": "Regen-Alarm: {n} Orte · Teil {i}/{m}",
    "en": "Rain alert: {n} locations · part {i}/{m}",
}
TEIL_WORT = {"de": "Teil", "en": "part"}
QUELLE = {"de": "Quelle: INCA", "en": "Source: INCA"}
BEZUG = {"de": "Ergänzung zur amtlichen Warnung", "en": "Addendum to the official warning"}


# ---------------------------------------------------------------------------
# Helfer
# ---------------------------------------------------------------------------


def _teile(msg, lang: str) -> list[str]:
    from output.renderers.alert.render import render_telegram_parts

    teile = render_telegram_parts(msg, lang=lang)
    assert isinstance(teile, list) and all(isinstance(t, str) for t in teile), teile
    return teile


def _budget() -> int:
    from output.renderers.alert.render import _TELEGRAM_BUDGET

    return _TELEGRAM_BUDGET


def _sichtbare_orte(teil: str, *, vorspann: int) -> list[str]:
    """Ortsnamen aus den Zweizeilern (Zeile 2: ``{EINZUG}{Ort} · ab … · …``)."""
    zeilen = sichtbare_zeilen(teil)[1 + vorspann:]
    zeilen = [z for z in zeilen if not z.startswith("<i>")]
    assert zeilen and len(zeilen) % 2 == 0, (
        f"Orte muessen als Zweizeiler stehen, gefunden {len(zeilen)} Zeilen:\n{teil}")
    orte = []
    for z1, z2 in zip(zeilen[0::2], zeilen[1::2]):
        assert not z1.startswith(EINZUG) and z2.startswith(EINZUG), (z1, z2)
        orte.append(zeile2(z2).split(" · ")[0])
    return orte


def _block_zeilen(teil: str) -> list[str]:
    b = bloecke(teil)
    assert len(b) == 1, f"genau EIN aufklappbarer Block je Teil erwartet, {len(b)}:\n{teil}"
    return [klartext(z) for z in b[0].split("\n") if z.strip()]


def _block_orte(teil: str) -> list[str]:
    """Ortsnamen der Detailzeilen im aufklappbaren Block (``{Ort}: …``), ohne Quelle."""
    return [z.split(": ", 1)[0] for z in _block_zeilen(teil)[:-1]]


# ===========================================================================
# AC-1: passt es, bleibt es (Regressionsschutz, byte-gleich)
# ===========================================================================


@pytest.mark.parametrize("lang", SPRACHEN)
@pytest.mark.parametrize("fall", ["regen_buendel", "buendel_viele"])
def test_ac1_einteiliges_buendel_render_telegram_byte_gleich(fall, lang):
    """[Regressionsschutz, heute gruen] ``render_telegram`` eines Buendels unter dem
    Budget ist Zeichen fuer Zeichen der Stand vor #3794 (20 Orte bzw. Golden)."""
    vorher = referenz_3794()["telegram"][f"{fall}.{lang}"]
    assert telegram(fall, lang) == vorher
    assert f" · {TEIL_WORT[lang]} " not in vorher.split("\n")[0]


@pytest.mark.parametrize("lang", SPRACHEN)
@pytest.mark.parametrize("fall", ["regen_buendel", "buendel_viele"])
def test_ac1_einteiliges_buendel_genau_ein_teil_ohne_teilhinweis(fall, lang):
    """``render_telegram_parts`` liefert fuer ein passendes Buendel GENAU einen Teil,
    byte-gleich zum Vorher-Stand, ohne „Teil i/m“ im Kopf."""
    from tests.tdd._3713_alarm_fixture import nachricht

    vorher = referenz_3794()["telegram"][f"{fall}.{lang}"]
    teile = _teile(nachricht(fall, lang), lang)
    assert teile == [vorher], (
        f"einteiliges Buendel muss genau [Vorher-Text] sein, {len(teile)} Teile")
    assert TEIL_WORT[lang] not in teile[0].split("\n")[0]


# ===========================================================================
# AC-2: jeder Teil passt (auch mit Test-Praefix) -- nie mehr stilles Kuerzen
# ===========================================================================


@pytest.mark.parametrize("lang", SPRACHEN)
@pytest.mark.parametrize("n", ORTSZAHLEN_3794)
def test_ac2_viele_orte_mehrere_teile_jeder_unter_grenze(n, lang):
    teile = _teile(buendel_viele(lang, n), lang)
    assert len(teile) >= 2, f"{n} Orte passen nicht in eine Nachricht, {len(teile)} Teil(e)"
    for i, teil in enumerate(teile, 1):
        assert len(TEST_PREFIX + teil) <= TELEGRAM_MAX, (
            f"Teil {i}: {len(TEST_PREFIX + teil)} Zeichen mit Test-Praefix > {TELEGRAM_MAX}")
        assert len(teil) <= _budget(), (
            f"Teil {i}: {len(teil)} Zeichen > Budget {_budget()} (Reserve 200 + Praefix)")


# ===========================================================================
# AC-3: jeder Ort genau einmal, Reihenfolge erhalten, Details im selben Teil
# ===========================================================================


@pytest.mark.parametrize("lang", SPRACHEN)
@pytest.mark.parametrize("n", ORTSZAHLEN_3794)
def test_ac3_jeder_ort_genau_einmal_in_reihenfolge_details_im_selben_teil(n, lang):
    teile = _teile(buendel_viele(lang, n), lang)
    assert len(teile) >= 2, f"{n} Orte: Aufteilung erwartet, {len(teile)} Teil(e)"
    alle = []
    for i, teil in enumerate(teile, 1):
        sichtbar_orte = _sichtbare_orte(teil, vorspann=0)
        assert _block_orte(teil) == sichtbar_orte, (
            f"Teil {i}: Detailzeilen im Block gehoeren nicht zu den Orten dieses Teils\n"
            f"sichtbar: {sichtbar_orte}\nBlock: {_block_orte(teil)}")
        alle += sichtbar_orte
    assert alle == list(buendel_orte(n)), (
        "Orte ueber alle Teile: jeder genau einmal, in der urspruenglichen Reihenfolge; "
        f"fehlend {sorted(set(buendel_orte(n)) - set(alle))[:5]}, "
        f"doppelt {[o for o in set(alle) if alle.count(o) > 1][:5]}")


# ===========================================================================
# AC-4: Kopf „Teil i/m“ mit Gesamtzahl n; Bezug- und Quellzeile in jedem Teil
# ===========================================================================


@pytest.mark.parametrize("n", ORTSZAHLEN_3794)
def test_ac4_kopf_bezug_und_quelle_in_jedem_teil(n):
    lang = "de"
    teile = _teile(buendel_viele(lang, n, addendum_reference=BEZUG[lang]), lang)
    m = len(teile)
    assert m >= 2, f"{n} Orte: Aufteilung erwartet, {m} Teil(e)"
    for i, teil in enumerate(teile, 1):
        zeilen = teil.split("\n")
        assert zeilen[0] == f"<b>{esc(KOPF_TEIL[lang].format(n=n, i=i, m=m))}</b>", (
            f"Teil {i}: Kopf {zeilen[0]!r}")
        assert zeilen[1] == esc(BEZUG[lang]), f"Teil {i}: Bezugszeile fehlt: {zeilen[1]!r}"
        assert _block_zeilen(teil)[-1] == QUELLE[lang], (
            f"Teil {i}: Quellzeile fehlt am Ende des Blocks: {_block_zeilen(teil)[-1:]}")
        # Bezugszeile ist Vorspann, die Orte bleiben Zweizeiler
        assert _sichtbare_orte(teil, vorspann=1)


# ===========================================================================
# AC-5: Englisch -- „part i/m“, Katalog DE/EN
# ===========================================================================


def test_ac5_englischer_kopf_je_teil():
    lang, n = "en", 60
    teile = _teile(buendel_viele(lang, n), lang)
    m = len(teile)
    assert m >= 2
    for i, teil in enumerate(teile, 1):
        assert teil.split("\n")[0] == f"<b>{esc(KOPF_TEIL[lang].format(n=n, i=i, m=m))}</b>"
        assert "Teil" not in teil and "Orte" not in teil.split("\n")[0]


def test_ac5_katalogschluessel_de_en_mit_spec_wortlaut():
    from i18n import t
    from i18n.catalog import get_catalog

    texte = get_catalog().texte
    for lang in SPRACHEN:
        assert "alarm.regen.buendel_teil" in texte[lang], (
            f"Katalogschluessel alarm.regen.buendel_teil fehlt in {lang}")
        assert t("alarm.regen.buendel_teil", lang, n=60, i=2, m=3) == \
            KOPF_TEIL[lang].format(n=60, i=2, m=3)


# ===========================================================================
# AC-6: Versandplan -- Praefix je Teil, eine HTML-Blase je Teil (fan_out)
# ===========================================================================


@pytest.mark.parametrize("prefix", ["", TEST_PREFIX])
@pytest.mark.parametrize("lang", SPRACHEN)
def test_ac6_plan_eine_html_blase_je_teil_mit_praefix(lang, prefix):
    from services.alert_channel_texts import plan_telegram, render_channel_texts

    msg = buendel_viele(lang, 60)
    teile = _teile(msg, lang)
    texts = render_channel_texts(msg, lang=lang, prefix=prefix)
    assert tuple(texts.telegram_parts) == tuple(prefix + t for t in teile)
    plan = plan_telegram(msg, texts, style="rich", tz=af.TZ, lang=lang, prefix=prefix)
    assert plan.fan_out is True
    assert len(plan.bubbles) == len(teile) >= 2
    for i, (blase, teil) in enumerate(zip(plan.bubbles, teile), 1):
        assert blase.parse_mode == "HTML"
        assert blase.render() == prefix + teil, f"Blase {i} ist nicht Teil {i}"
        assert blase.render().startswith(prefix)


@pytest.mark.parametrize("lang", SPRACHEN)
def test_ac6_einteiliges_buendel_bleibt_eine_blase(lang):
    from services.alert_channel_texts import plan_telegram, render_channel_texts

    msg = buendel_viele(lang, 20)
    texts = render_channel_texts(msg, lang=lang, prefix=TEST_PREFIX)
    assert tuple(texts.telegram_parts) == (texts.telegram_body,)
    assert texts.telegram_body == TEST_PREFIX + referenz_3794()["telegram"][f"buendel_viele.{lang}"]
    plan = plan_telegram(msg, texts, style="rich", tz=af.TZ, lang=lang, prefix=TEST_PREFIX)
    assert plan.fan_out is False and len(plan.bubbles) == 1
    assert plan.bubbles[0].render() == texts.telegram_body


# ===========================================================================
# AC-7 / AC-8: echter NotificationService, echter lokaler Telegram-Server
# ===========================================================================


def _freier_port() -> int:
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    return port


class _FakeTelegram:
    """Echter lokaler HTTP-Server: zeichnet jede sendMessage-Nutzlast auf.
    ``ablehnen(nr)`` -> True laesst die nr-te Anfrage mit HTTP 500 scheitern."""

    def __init__(self) -> None:
        self.sent: list[dict] = []
        self.ablehnen = lambda nr: False
        fake = self

        class Handler(http.server.BaseHTTPRequestHandler):
            def do_POST(self):  # noqa: N802
                roh_in = self.rfile.read(int(self.headers.get("Content-Length", 0)))
                try:
                    payload = json.loads(roh_in.decode())
                except ValueError:
                    payload = {}
                fake.sent.append(payload)
                nr = len(fake.sent)
                if fake.ablehnen(nr):
                    status, daten = 500, {"ok": False, "description": "boom"}
                else:
                    status, daten = 200, {"ok": True, "result": {"message_id": 7000 + nr}}
                roh = json.dumps(daten).encode()
                self.send_response(status)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(roh)))
                self.end_headers()
                self.wfile.write(roh)

            def log_message(self, *args):  # noqa: D401
                pass

        self._server = http.server.ThreadingHTTPServer(("127.0.0.1", _freier_port()), Handler)
        threading.Thread(target=self._server.serve_forever, daemon=True).start()

    @property
    def base_url(self) -> str:
        return f"http://127.0.0.1:{self._server.server_address[1]}"

    def stop(self) -> None:
        self._server.shutdown()


@pytest.fixture
def versand(monkeypatch, request):
    """Telegram-only-Settings (Muster #1914), Profil-Chat des Nutzers, Fake-Server."""
    uid = f"tdd-3794-{request.node.name[:40]}".replace("[", "-").replace("]", "")
    uid = re.sub(r"[^A-Za-z0-9_-]", "-", uid)
    chat = numerische_chat_id(uid)
    settings = Settings().model_copy(update={
        "smtp_host": None, "smtp_user": None, "smtp_pass": None, "mail_to": None,
        "telegram_bot_token": "test-token-3794", "telegram_chat_id": chat,
        "telegram_test_chat_id": chat,
        "sms_gateway_url": None, "seven_api_key": None, "sms_to": None,
        "telegram_rate_limit_max_per_window": 1000,
    })
    profil_chat(uid, chat)
    fake = _FakeTelegram()
    monkeypatch.setattr(tg_module, "TELEGRAM_API_BASE", fake.base_url)
    try:
        yield {"uid": uid, "settings": settings, "fake": fake}
    finally:
        fake.stop()


def _entities(n: int):
    from app.user import SavedLocation
    from services.radar_service import NowcastResult

    return [
        (name, SavedLocation(id=f"loc-3794-{i:03d}", name=name, lat=47.27, lon=11.39,
                             elevation_m=574),
         NowcastResult(onset_minutes=10, intensity_label="Starker Regen", source="INCA",
                       is_convective=False))
        for i, name in enumerate(buendel_orte(n), 1)
    ]


def _senden(v, n: int = 60, lang: str = "de"):
    from services.notification_service import NotificationService

    svc = NotificationService(v["settings"], v["uid"], lang=lang)
    return svc.send_multi_location_radar_alert(
        _entities(n), {"telegram"}, telegram_style="rich", preset=None,
    )


def test_ac7_alle_teile_getrennt_in_reihenfolge_zugestellt(versand, caplog):
    caplog.set_level(logging.WARNING, logger="output.channels.telegram")
    n = 60
    result = _senden(versand, n)
    sent = versand["fake"].sent
    m = len(sent)
    assert m >= 2, f"{n} Orte: mehrere Telegram-Nachrichten erwartet, gesendet {m}"
    alle = []
    for i, payload in enumerate(sent, 1):
        text = payload["text"]
        assert payload.get("parse_mode") == "HTML"
        assert len(text) < TELEGRAM_MAX, f"Nachricht {i}: {len(text)} Zeichen"
        assert text.split("\n")[0] == f"<b>{esc(KOPF_TEIL['de'].format(n=n, i=i, m=m))}</b>"
        alle += _sichtbare_orte(text, vorspann=0)
    assert alle == list(buendel_orte(n)), "alle Orte genau einmal, in Reihenfolge"
    assert not [r for r in caplog.records if "truncated" in r.getMessage()], (
        "Kuerzungswarnung des Senders darf nie mehr greifen")
    assert "telegram" in result.sent_channels
    assert result.telegram_fully_sent is True


def test_ac8_teil_2_scheitert_hinweis_unvollstaendig(versand):
    from output.renderers.narrow import render_telegram_incomplete_hint

    versand["fake"].ablehnen = lambda nr: nr == 2
    result = _senden(versand, 100)
    sent = versand["fake"].sent
    assert len(sent) >= 4, (
        f"erwartet: mindestens 3 Teile + Hinweis, gesendet {len(sent)} Anfrage(n)")
    # Teil 2 ist ein MITTLERER Teil: der letzte Teil muss trotzdem gesendet sein.
    m = len(sent) - 1
    assert sent[-2]["text"].startswith("<b>Regen-Alarm: 100 Orte"), sent[-2]["text"][:80]
    assert sent[-2]["text"].split("\n")[0] == \
        f"<b>{esc(KOPF_TEIL['de'].format(n=100, i=m, m=m))}</b>", (
            "nach dem gescheiterten Teil 2 muss der letzte Teil „Teil m/m“ gesendet werden")
    assert sent[-1]["text"] == render_telegram_incomplete_hint(1, lang="de"), (
        "nach einer Teilzustellung muss der Hinweis „unvollständig“ als letzte Nachricht gehen")
    assert result.telegram_fully_sent is False
    assert "telegram" in result.sent_channels


def test_ac8_alle_teile_scheitern_kanal_nicht_zugestellt(versand):
    versand["fake"].ablehnen = lambda nr: True
    result = _senden(versand, 60)
    teil_anfragen = [p for p in versand["fake"].sent
                     if p.get("text", "").startswith("<b>Regen-Alarm: 60 Orte")]
    assert len(teil_anfragen) >= 2, (
        f"jeder Teil muss einzeln versucht werden, versucht {len(teil_anfragen)}")
    assert "telegram" not in result.sent_channels
    assert "telegram" in result.failed_channels
    assert result.telegram_fully_sent is False


# ===========================================================================
# AC-9: Alarm-Vorschau zeigt dieselben Teile wie der Versand
# ===========================================================================

from tests.helpers.vorschau_umgebung import env  # noqa: E402,F401  (Fixture)

_UHR = re.compile(r"\b\d{1,2}:\d{2}\b")


def _ohne_uhrzeit(text: str) -> str:
    """Vorschau und Versandkette lesen die Wanduhr je fuer sich (Stand/Beginn)."""
    return _UHR.sub("HH:MM", text)


def test_ac9_vorschau_zeigt_dieselben_teile_wie_versand(env):  # noqa: F811
    from app.loader import get_data_dir, save_location
    from services.alert_channel_texts import (
        build_onset_message, plan_telegram, render_channel_texts,
    )
    from services.compare_alert_preview_service import render_compare_alert_preview
    from services.compare_radar_alert import _format_cooldown_display
    from tests.helpers.compare_briefings import write_compare_briefings

    uid, n, lang = env, 60, "de"
    entities = _entities(n)
    for _name, loc, _nc in entities:
        save_location(loc, user_id=uid)
    preset = {
        "id": "cp-3794", "name": "Vorschau 3794", "user_id": uid,
        "location_ids": [loc.id for _n, loc, _nc in entities], "schedule": "daily",
        "profil": "ALLGEMEIN", "hour_from": 9, "hour_to": 16, "forecast_hours": 48,
        "empfaenger": ["a@example.invalid"], "created_at": "2026-07-01T00:00:00Z",
        "alert_cooldown_minutes": 90,
    }
    write_compare_briefings(get_data_dir(uid), [preset])

    vorschau = render_compare_alert_preview("cp-3794", user_id=uid, body={"onsets": [
        {"location_id": loc.id, "onset_minutes": nc.onset_minutes,
         "intensity_label": nc.intensity_label, "source": nc.source,
         "is_convective": nc.is_convective}
        for _n, loc, nc in entities
    ]})

    # Versandkette (dieselben Bausteine wie `_dispatch_alert_message`)
    msg, tz = build_onset_message(
        entities, preset=preset, cooldown_display=_format_cooldown_display(90, lang=lang))
    texts = render_channel_texts(msg, lang=lang)
    plan = plan_telegram(msg, texts, style="rich", tz=tz, lang=lang)
    versand_teile = [b.render() for b in plan.bubbles]

    blasen = vorschau["telegram_bubbles"]
    assert len(blasen) >= 2, f"Vorschau zeigt {len(blasen)} Blase(n), mehrere Teile erwartet"
    assert [_ohne_uhrzeit(b) for b in blasen] == [_ohne_uhrzeit(t) for t in versand_teile]
    alle = [o for b in blasen for o in _sichtbare_orte(b, vorspann=0)]
    assert alle == list(buendel_orte(n))


# ===========================================================================
# AC-10: andere Kanaele und andere Alarmarten unveraendert
# ===========================================================================


@pytest.mark.parametrize("lang", SPRACHEN)
@pytest.mark.parametrize("n", ORTSZAHLEN_3794)
def test_ac10_uebrige_kanaele_des_grossen_buendels_unveraendert(n, lang):
    """[Regressionsschutz, heute gruen] E-Mail, Betreff, SMS, Premium-SMS und
    Telegram-Kurzform (mit/ohne Test-Praefix) byte-gleich; E-Mail traegt alle Orte."""
    jetzt = kanaele_msg(buendel_viele(lang, n), lang)
    assert jetzt == referenz_3794()["kanaele"][f"buendel_{n}.{lang}"]
    for ort in buendel_orte(n):
        assert ort in jetzt["klartext"], f"{ort} fehlt in der E-Mail"


@pytest.mark.parametrize("lang", SPRACHEN)
@pytest.mark.parametrize("fall", FAELLE_3794_TELEGRAM)
def test_ac10_telegram_langform_anderer_alarme_unveraendert(fall, lang):
    """[Regressionsschutz, heute gruen] Einzel-Radar, Nachtrag, Aenderungs-Alarm
    (inkl. Kappungsfall) und einteiliges Buendel im Telegram byte-gleich."""
    assert telegram(fall, lang) == referenz_3794()["telegram"][f"{fall}.{lang}"]


@pytest.mark.parametrize("lang", SPRACHEN)
@pytest.mark.parametrize("fall", ["regen_einzel", "nachtrag", "abweichung_wind",
                                  "abweichung_mehrfach", "maximal"])
def test_ac10_nicht_buendel_ueber_budget_bleibt_ein_teil(fall, lang):
    """Befund F001: nur das Radar-BUENDEL wird geteilt. Einzel-Radar und
    Aenderungs-Alarm bleiben auch UEBER dem Budget genau ein Teil, byte-gleich
    zu ``render_telegram``, ohne „Teil i/m“-Kopf."""
    from output.renderers.alert.render import render_telegram, render_telegram_parts
    from tests.tdd._3713_alarm_fixture import nachricht

    msg = nachricht(fall, lang)
    text = render_telegram(msg, lang=lang)
    budget = len(text) // 2
    assert len(text) > budget
    teile = render_telegram_parts(msg, lang=lang, budget=budget)
    assert teile == [text], f"{fall}: Nicht-Buendel darf nie geteilt werden, {len(teile)} Teile"
    assert f" · {TEIL_WORT[lang]} " not in teile[0].split("\n")[0]


@pytest.mark.parametrize("lang", SPRACHEN)
def test_ac10_aenderungs_alarm_ueber_budget_plan_eine_blase(lang):
    """Befund F001, Versandplan: ein Aenderungs-Alarm, dessen Text das echte
    ``_TELEGRAM_BUDGET`` ueberschreitet (24 Ereignisse), bleibt EINE Blase ohne
    fan_out -- die Teilung gilt nur dem Radar-Buendel."""
    from output.renderers.alert.render import render_telegram
    from services.alert_channel_texts import plan_telegram, render_channel_texts
    from tests.tdd._3713_alarm_fixture import MAXIMAL_METRIKEN, _msg, maximal_events

    msg = _msg(events=maximal_events(6, MAXIMAL_METRIKEN * 2))
    text = render_telegram(msg, lang=lang)
    assert len(text) > _budget(), "Fall muss ueber dem Budget liegen"
    texts = render_channel_texts(msg, lang=lang, prefix=TEST_PREFIX)
    assert tuple(texts.telegram_parts) == (TEST_PREFIX + text,)
    plan = plan_telegram(msg, texts, style="rich", tz=af.TZ, lang=lang, prefix=TEST_PREFIX)
    assert plan.fan_out is False and len(plan.bubbles) == 1
    assert plan.bubbles[0].parse_mode == "HTML"
    assert plan.bubbles[0].render() == TEST_PREFIX + text
