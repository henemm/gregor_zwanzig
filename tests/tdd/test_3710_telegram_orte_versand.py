"""TDD RED -- #3710 Scheibe A: Versand des Telegram-Orte-Briefings als
Nachrichtenliste (Kopf + je Ort), Vorschau, Mandantentrennung.

SPEC: docs/specs/modules/telegram_orte_steckbrief.md (AC-6 Versand, AC-7 Sender-Fallback,
AC-8, AC-9, AC-10 Kurzform-Waechter, AC-13)

Nachweisform (Haus-Muster ``test_telegram_kurzstil_parse_mode.py`` /
``test_3571_staging_mitschrift.py`` / ``test_compare_briefing_aufbau.py``):

* echter Versandweg ``send_one_compare_preset`` -> ``NotificationService.send_compare_report``
  -> ``TelegramOutput.send`` gegen einen ECHTEN lokalen HTTP-Server (Fake-Telegram,
  ``TELEGRAM_API_BASE`` umgelenkt); bewiesen wird die real gesendete HTTP-Nutzlast;
* Herkunftssperre auf "production" (sonst schaltet der Sender aus dem Worktree auf
  die Test-Chat-ID um und die Zwei-Nutzer-Trennung waere unsichtbar), wie in #3571;
* Wetterlauf ueber eine echte ``ComparisonEngine``-Subklasse mit Golden-Wetter
  (Live-Wetter ist in der Kern-Schicht verboten), Δ-Anker-Schreiber still;
* Mail/SMS ueber Aufzeichnungs-Sinks (nicht Gegenstand dieser Tests).
Kein Mock()/patch()/MagicMock.

Schnittstellen, die diese Tests festschreiben
---------------------------------------------
* ``send_compare_report(..., telegram_text: list[str], ...)``: Normalstil sendet jede
  Nachricht in Reihenfolge mit ``parse_mode="HTML"``; Kurzform genau eine Nachricht
  (SMS-Text) ohne ``parse_mode``. Teilfehler -> Hinweis "Briefing unvollstaendig"
  (``render_telegram_incomplete_hint``) wie ``send_trip_report``.
* NEU ``send_compare_report(..., telegram_reply_markup: dict | None = None)``: eine
  vorhandene Tastatur haengt nur an der LETZTEN Briefing-Nachricht.
* ``ComparePreviewService.render_all_channels(...)["telegram"]`` ist ein ``str``:
  die Nachrichten aus ``compare_briefing_bauen(...)["telegram"]`` (``list[str]``)
  mit je einer Leerzeile (``"\\n\\n"``) verbunden.
"""
from __future__ import annotations

import dataclasses
import html
import http.server
import json
import re
import socket
import threading
from datetime import date, datetime
from pathlib import Path

import pytest

import output.channels.telegram as tg_module
from app.config import Settings
from tests.helpers.telegram_empfaenger import numerische_chat_id, profil_chat
from tests.tdd._3710_steckbrief_helfer import klartext
from tests.tdd._telegram_orte_fixtures import voll_result

ZIELTAG = date(2026, 10, 29)
BOT_TOKEN = "bot-token-3710"
GOLDEN_DIR = Path(__file__).resolve().parents[1] / "golden" / "compare_briefing_aufbau"

NUTZER_A = "orte-3710-a"
NUTZER_B = "orte-3710-b"
ORTE_A = ["Achenkirch", "Brixlegg", "Ellmau"]
ORTE_B = ["Chamonix", "Zermatt"]
ACHT = ["Achenkirch", "Brixlegg", "Ellmau", "Fieberbrunn", "Galtür", "Hintertux", "Ischgl",
        "Jerzens"]


# ---------------------------------------------------------------------------
# Fake-Telegram (echter lokaler HTTP-Server)
# ---------------------------------------------------------------------------


def _freier_port() -> int:
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    return port


class _FakeTelegram:
    """Zeichnet jede sendMessage-Nutzlast auf. ``antwort(payload, nr)`` liefert
    ``(status, body)``; Standard: ``200 ok:true``."""

    def __init__(self) -> None:
        self.sent: list[dict] = []
        self.antwort = lambda payload, nr: None
        fake = self

        class Handler(http.server.BaseHTTPRequestHandler):
            def do_POST(self):  # noqa: N802
                body = self.rfile.read(int(self.headers.get("Content-Length", 0)))
                try:
                    payload = json.loads(body.decode())
                except ValueError:
                    payload = {}
                fake.sent.append(payload)
                sonder = fake.antwort(payload, len(fake.sent))
                status, daten = sonder or (200, {"ok": True,
                                                 "result": {"message_id": 5000 + len(fake.sent)}})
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

    def an(self, chat: str) -> list[dict]:
        return [p for p in self.sent if str(p.get("chat_id")) == str(chat)]


class _Sink:
    def __init__(self) -> None:
        self.calls: list = []

    def __call__(self, *args, **kwargs) -> None:
        self.calls.append((args, kwargs))


# ---------------------------------------------------------------------------
# Umgebung
# ---------------------------------------------------------------------------


@pytest.fixture
def umgebung(tmp_path, monkeypatch):
    from app import loader as app_loader

    data_root = tmp_path / "data"
    data_root.mkdir(parents=True, exist_ok=True)
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(app_loader, "_DATA_ROOT", str(data_root))
    try:
        from src.app import loader as src_loader

        monkeypatch.setattr(src_loader, "_DATA_ROOT", str(data_root))
    except ImportError:  # pragma: no cover
        pass
    monkeypatch.setattr(tg_module, "running_origin", lambda module_file: "production")
    monkeypatch.setitem(Settings.model_config, "env_file", None)
    for key in ("GZ_IS_TEST_MODE", "GZ_ENV", "GZ_STAGING_MITSCHRIFT_PFAD",
                "GZ_TELEGRAM_BOT_TOKEN", "GZ_TELEGRAM_TEST_BOT_TOKEN",
                "GZ_TELEGRAM_TEST_CHAT_ID", "GZ_TELEGRAM_CHAT_ID"):
        monkeypatch.delenv(key, raising=False)
    fake = _FakeTelegram()
    monkeypatch.setattr(tg_module, "TELEGRAM_API_BASE", fake.base_url)
    _engine_naht(monkeypatch)
    try:
        yield {"fake": fake, "tmp": tmp_path}
    finally:
        fake.stop()


def _engine_naht(monkeypatch) -> None:
    """Echte Subklasse: liefert je Ort das Golden-Wetter (Vorlage reihum nach der
    Kennungs-Endziffer); der Ort bleibt der gespeicherte Ort des Nutzers."""
    import services.comparison_engine as ce_mod
    import services.scheduler_dispatch_service as sds_mod
    from app.user import ComparisonResult

    vorlagen = voll_result().locations
    original = ce_mod.ComparisonEngine

    class GoldenEngine(original):  # echte Subklasse, kein Mock
        @staticmethod
        def run(*args, **kwargs):
            locations = kwargs.get("locations")
            if locations is None and args:
                locations = args[0]
            ergebnisse = [
                dataclasses.replace(vorlagen[int(loc.id.rsplit("-", 1)[-1]) % len(vorlagen)],
                                    location=loc)
                for loc in list(locations or [])
            ]
            return ComparisonResult(
                locations=ergebnisse, time_window=kwargs.get("time_window", (9, 16)),
                target_date=kwargs.get("target_date", ZIELTAG),
                created_at=datetime(2026, 10, 29, 4, 0),
            )

    monkeypatch.setattr(ce_mod, "ComparisonEngine", GoldenEngine)
    monkeypatch.setattr(sds_mod, "_write_compare_alert_snapshots", lambda *a, **k: None)


def _nutzer(uid: str, orte: list[str], *, stil: str | None = None,
            name: str = "Tiroler Orte") -> dict:
    """Premium-Nutzer mit Profil-Chat, eigenen Orten und einem Orte-Abo; liefert das
    ueber den ECHTEN Loader zurueckgeholte Preset-Dict."""
    from app.loader import (
        compare_preset_to_dict, get_data_dir, load_compare_presets, save_location,
    )
    from app.user import SavedLocation
    from tests.helpers.compare_briefings import write_compare_briefings

    ordner = get_data_dir(uid)
    ordner.mkdir(parents=True, exist_ok=True)
    (ordner / "user.json").write_text(json.dumps({"id": uid, "tier": "premium"}))
    profil_chat(uid, numerische_chat_id(uid))
    ids = []
    for i, name_ort in enumerate(orte):
        lid = f"{uid}-ort-{i}"
        save_location(SavedLocation(id=lid, name=name_ort, lat=47.2 - 0.1 * i, lon=11.4 + 0.1 * i,
                                    elevation_m=800, timezone="Europe/Vienna"), user_id=uid)
        ids.append(lid)
    preset = {
        "id": f"cp-{uid}", "name": name, "user_id": uid, "location_ids": ids,
        "schedule": "daily", "profil": "ALLGEMEIN", "empfaenger": [],
        "created_at": "2026-10-01T00:00:00Z", "send_telegram": True, "send_sms": True,
    }
    if stil:
        preset["display_config"] = {"telegram_style": stil}
    write_compare_briefings(get_data_dir(uid), [preset])
    treffer = [p for p in load_compare_presets(uid) if p.id == preset["id"]]
    assert len(treffer) == 1, f"Vorbedingung: Preset fuer {uid} nicht ladbar"
    return compare_preset_to_dict(treffer[0])


def _settings(tmp: Path, *, env: str = "production") -> Settings:
    return Settings(
        _env_file=None, env=env, is_test_mode=False,
        smtp_host="dummy.invalid", smtp_user="dummy", smtp_pass="dummy",
        mail_to="dummy@example.invalid",
        telegram_bot_token=BOT_TOKEN, telegram_chat_id="123456",
        sms_gateway_url="https://sms.invalid", seven_api_key="k", sms_to="+491700000000",
        staging_mitschrift_pfad=str(tmp / "mitschrift" / "kanal_mitschrift.jsonl"),
    )


def _versand(settings: Settings, uid: str, preset: dict, *, lang: str = "de") -> None:
    from app.loader import load_all_locations
    from services.scheduler_dispatch_service import send_one_compare_preset

    send_one_compare_preset(
        preset, settings, uid, "data", all_locations_cache=load_all_locations(user_id=uid),
        mail_sink=_Sink(), sms_sink=_Sink(), premium_sms_sink=_Sink(), on_demand=True,
        target_date=ZIELTAG, tage_ab_ortstag=0, lang=lang,
    )


def _ort_der_nachricht(payload: dict, orte: list[str]) -> list[str]:
    return [o for o in orte if o in klartext(payload.get("text", ""))]


# ═══════════════════════════ AC-6 (Versand + Mitschrift) ════════════════════


def test_ac6_acht_orte_kommen_alle_an_mitschrift_je_nachricht(umgebung):
    """AC-6: Given ein Abo mit acht Orten und allen Werten / When versendet (echter
    Sender, Staging-Mitschrift) / Then kommen neun Nachrichten an: Kopf, dann je Ort
    genau eine, jede < 4096 Zeichen und ohne Kuerzungshinweis; die Mitschrift traegt
    je Nachricht eine Zeile."""
    tmp, fake = umgebung["tmp"], umgebung["fake"]
    settings = _settings(tmp, env="staging")
    preset = _nutzer(NUTZER_A, ACHT)
    _versand(settings, NUTZER_A, preset)

    sent = fake.an(numerische_chat_id(NUTZER_A))
    assert len(sent) == 9, f"Kopf + 8 Orte erwartet, gesendet {len(sent)}"
    assert all(p.get("parse_mode") == "HTML" for p in sent), [p.get("parse_mode") for p in sent]
    for ort, p in zip(ACHT, sent[1:]):
        assert p["text"].split("\n")[0] == f"<b>📍 {html.escape(ort, quote=False)}</b>", p["text"][:80]
        assert len(p["text"]) < 4096
    # #3840: erlaubt ist allein der Kappungshinweis des Stundenverlaufs (Katalogtext).
    from tests.tdd.test_3574_telegram_orte_validator import _ohne_stundenverlauf_kappung

    assert all("Telegram-Limit" not in _ohne_stundenverlauf_kappung(p["text"]) for p in sent), (
        "keine Kuerzung mehr")

    pfad = tmp / "mitschrift" / "kanal_mitschrift.jsonl"
    eintraege = [json.loads(z) for z in pfad.read_text(encoding="utf-8").splitlines() if z.strip()]
    tg = [e for e in eintraege if e["kanal"] == "telegram" and e["user_id"] == NUTZER_A]
    assert [e["text"] for e in tg] == [p["text"] for p in sent], "Mitschrift = je Nachricht"


# ═══════════════════════════ AC-7 (Sender-Fallback) ═════════════════════════


def test_ac7_http_400_fallback_ohne_html_mit_gleichem_inhalt(umgebung):
    """AC-7: Given ein Ortsname mit "<" und "&" / When Telegram die HTML-Nachricht
    mit 400 ablehnt / Then geht sie ohne parse_mode mit demselben Inhalt (Tags
    entfernt, Entities aufgeloest) erneut raus; das Briefing bleibt vollstaendig."""
    fake = umgebung["fake"]
    fake.antwort = lambda p, nr: (
        (400, {"ok": False, "description": "Bad Request: can't parse entities"})
        if p.get("parse_mode") == "HTML" and "&lt;Nord&gt;" in p.get("text", "") else None)
    preset = _nutzer(NUTZER_A, ["Alm <Nord> & Süd", "Lienz"])
    _versand(_settings(umgebung["tmp"]), NUTZER_A, preset)

    sent = fake.an(numerische_chat_id(NUTZER_A))
    html_versuche = [i for i, p in enumerate(sent)
                     if p.get("parse_mode") == "HTML" and "&lt;Nord&gt; &amp; Süd" in p["text"]]
    assert html_versuche, f"Ortsnachricht muss escaped als HTML gesendet werden: {sent!r}"[:400]
    i = html_versuche[-1]
    assert i + 1 < len(sent), "nach der 400 muss der Fallback folgen"
    fallback = sent[i + 1]
    assert "parse_mode" not in fallback, fallback
    assert fallback["text"] == klartext(sent[i]["text"]), "Fallback = gleicher Inhalt ohne Tags"
    assert "Alm <Nord> & Süd" in fallback["text"]
    alle = [klartext(p["text"]) for p in sent]
    assert not any("unvollständig" in t for t in alle), "Fallback zugestellt -> kein Hinweis"
    assert len([p for p in sent if p.get("parse_mode") == "HTML"]) == 3, "Kopf + 2 Orte als HTML"


# ═══════════════════════════ AC-8 ════════════════════════════════════════════


def test_ac8_teilfehler_reihenfolge_und_hinweis_unvollstaendig(umgebung):
    """AC-8: Given eine Nachrichtenliste, bei der eine Zustellung fehlschlaegt /
    Then gehen Kopf und Orte in Reihenfolge raus und der Nutzer erhaelt den Hinweis
    "unvollstaendig"."""
    fake = umgebung["fake"]
    fake.antwort = lambda p, nr: (500, {"ok": False}) if nr == 2 else None
    preset = _nutzer(NUTZER_A, ORTE_A)
    _versand(_settings(umgebung["tmp"]), NUTZER_A, preset)

    sent = fake.an(numerische_chat_id(NUTZER_A))
    assert len(sent) == 5, f"Kopf + 3 Orte + Hinweis erwartet, waren {len(sent)}: " + str(
        [p.get("text", "")[:40] for p in sent])
    kopf = sent[0]["text"]
    assert "3 Orte: Achenkirch, Brixlegg, Ellmau" in kopf, kopf
    assert [_ort_der_nachricht(p, ORTE_A) for p in sent[1:4]] == [[o] for o in ORTE_A], (
        "Ortsnachrichten in Abo-Reihenfolge")
    assert "unvollständig" in klartext(sent[4]["text"]), sent[4]["text"]


def test_ac8_tastatur_nur_an_der_letzten_nachricht(umgebung):
    """AC-8 (Tastatur): Given eine vorhandene Tastatur / When die Nachrichtenliste
    versendet wird / Then haengt sie nur an der letzten Nachricht; alle Nachrichten
    gehen im HTML-Modus raus."""
    from services.notification_service import NotificationService

    fake = umgebung["fake"]
    settings = _settings(umgebung["tmp"])
    _nutzer(NUTZER_A, ORTE_A)
    tastatur = {"inline_keyboard": [[{"text": "Abo", "callback_data": "abo"}]]}
    nachrichten = ["<b>Tiroler Orte</b> · Briefing · 29.10.2026\n3 Orte: A, B",
                   "<b>📍 A</b>\nWind 10 km/h", "<b>📍 B</b>\nWind 12 km/h"]
    NotificationService(settings, NUTZER_A, lang="de").send_compare_report(
        subject="Tiroler Orte", html_body="<p>x</p>", text_body="x",
        telegram_text=nachrichten, sms_text="O1 W10", recipients=[],
        effective_channels={"telegram"}, telegram_reply_markup=tastatur,
    )
    sent = fake.an(numerische_chat_id(NUTZER_A))
    assert [p["text"] for p in sent] == nachrichten
    assert all(p.get("parse_mode") == "HTML" for p in sent)
    assert [("reply_markup" in p) for p in sent] == [False, False, True], sent
    assert sent[-1]["reply_markup"] == tastatur


# ═══════════════════════════ AC-9 ════════════════════════════════════════════


def test_ac9_zwei_nutzer_strikt_getrennt(umgebung):
    """AC-9: Given zwei Nutzer mit je eigenem Orte-Abo und eigenem Chat / When beide
    Briefings versendet werden / Then bekommt jeder nur die Nachrichten seiner Orte
    an seinen Chat (Kopf + je Ort), kein Ort des anderen taucht auf."""
    fake = umgebung["fake"]
    settings = _settings(umgebung["tmp"])
    preset_a = _nutzer(NUTZER_A, ORTE_A, name="Tirol A")
    preset_b = _nutzer(NUTZER_B, ORTE_B, name="Westalpen B")
    _versand(settings, NUTZER_A, preset_a)
    _versand(settings, NUTZER_B, preset_b)

    chat_a, chat_b = numerische_chat_id(NUTZER_A), numerische_chat_id(NUTZER_B)
    assert {str(p.get("chat_id")) for p in fake.sent} == {chat_a, chat_b}, "nur die zwei Chats"
    for chat, eigene, fremde, n in ((chat_a, ORTE_A, ORTE_B + ["Westalpen B"], 4),
                                    (chat_b, ORTE_B, ORTE_A + ["Tirol A"], 3)):
        sent = fake.an(chat)
        assert len(sent) == n, f"Chat {chat}: Kopf + {n - 1} Orte erwartet, waren {len(sent)}"
        assert [_ort_der_nachricht(p, eigene) for p in sent[1:]] == [[o] for o in eigene]
        for p in sent:
            for f in fremde:
                assert f not in klartext(p["text"]), f"Chat {chat} erhielt fremdes {f!r}"


# ═══════════════════════════ AC-10 (Waechter) ═══════════════════════════════


def test_ac10_kurzform_versand_eine_nachricht_ohne_parse_mode_waechter(umgebung):
    """AC-10 -- REGRESSIONS-WAECHTER (heute bewusst gruen, muss gruen bleiben):
    Given Telegram-Stil Kurzform / When versendet / Then genau eine Nachricht ohne
    parse_mode, Text = die SMS des Abos (Zeichen fuer Zeichen)."""
    fake = umgebung["fake"]
    sms = _Sink()
    preset = _nutzer(NUTZER_A, ORTE_A, stil="kurzform")
    from app.loader import load_all_locations
    from services.scheduler_dispatch_service import send_one_compare_preset

    send_one_compare_preset(
        preset, _settings(umgebung["tmp"]), NUTZER_A, "data",
        all_locations_cache=load_all_locations(user_id=NUTZER_A), mail_sink=_Sink(),
        sms_sink=sms, premium_sms_sink=_Sink(), on_demand=True, target_date=ZIELTAG,
        tage_ab_ortstag=0, lang="de",
    )
    sent = fake.an(numerische_chat_id(NUTZER_A))
    assert len(sent) == 1, f"Kurzform = genau eine Nachricht, waren {len(sent)}"
    assert "parse_mode" not in sent[0]
    # #3758: Kurzform mehrzeilig (ein Token je Zeile), normalisiert == SMS.
    from tests.helpers.kurzform_zeilen import kurzform_als_sms

    text = kurzform_als_sms(sent[0]["text"])
    assert sms.calls and text == sms.calls[0][0][0], (sent[0]["text"], sms.calls)
    assert re.match(r"^O1\n", sent[0]["text"]), sent[0]["text"]


# ═══════════════════════════ AC-13 ═══════════════════════════════════════════


def test_ac13_vorschau_nachrichten_mit_leerzeile(umgebung):
    """AC-13: Given ein Orte-Abo / When die Telegram-Vorschau angefordert wird /
    Then zeigt sie Kopf und Ortsnachrichten, je durch eine Leerzeile getrennt."""
    from app.loader import load_all_locations
    from services import compare_briefing_aufbau as aufbau
    from services.compare_preview_service import ComparePreviewService

    preset = _nutzer(NUTZER_A, ORTE_A)
    vorschau = ComparePreviewService().render_all_channels(
        preset["id"], user_id=NUTZER_A, target_date=ZIELTAG.isoformat())
    orte = aufbau.order_locations_by_ids(load_all_locations(user_id=NUTZER_A),
                                         preset["location_ids"])
    bericht = aufbau.compare_briefing_bauen(preset, orte, ZIELTAG, NUTZER_A, lang="de")

    msgs = bericht["telegram"]
    assert isinstance(msgs, list) and len(msgs) == 4, (
        f"Baustein liefert Kopf + 3 Orte als Liste, war {type(msgs).__name__}")
    assert isinstance(vorschau["telegram"], str)
    assert vorschau["telegram"] == "\n\n".join(msgs), "Vorschau = Nachrichten mit Leerzeile"


# ═══════════════════════════ Fehlkonfiguration (Adversary F002) ═════════════


def test_fehlkonfiguration_telegram_wird_durchgereicht_nicht_als_gesendet(umgebung):
    """Interlock #1288/#1290 (Spec: Versandschleife wie ``send_trip_report``):
    Given ein Telegram-Sender im Test-Modus OHNE Test-Bot-Token (echte
    Konfiguration, der echte Token-Guard wirft ``OutputConfigError``) / When
    die Orte-Nachrichtenliste versendet wird / Then verschwindet die permanente
    Fehlkonfiguration nicht im Fail-Soft-Netz: ``send_compare_report`` reicht
    ``OutputConfigError`` durch, Telegram gilt nicht als gesendet, und keine
    Nachricht erreicht den Server."""
    from output.channels.base import ChannelBlockedError, OutputConfigError
    from services.notification_service import NotificationService

    fake = umgebung["fake"]
    # Test-Chat vorhanden (Empfaenger aufloesbar), Test-Bot-Token fehlt -> der
    # Token-Guard (#1363) meldet eine permanente Fehlkonfiguration.
    settings = _settings(umgebung["tmp"]).model_copy(
        update={"is_test_mode": True, "telegram_test_chat_id": "777"})
    assert settings.can_send_telegram() and not settings.telegram_test_bot_token, "Vorbedingung"
    _nutzer(NUTZER_A, ORTE_A)
    nachrichten = ["<b>Tiroler Orte</b> · Briefing · 29.10.2026\n3 Orte: A, B",
                   "<b>📍 A</b>\nWind 10 km/h", "<b>📍 B</b>\nWind 12 km/h"]

    ergebnis = None
    with pytest.raises(OutputConfigError, match="Test-Bot-Token") as info:
        ergebnis = NotificationService(settings, NUTZER_A, lang="de").send_compare_report(
            subject="Tiroler Orte", html_body="<p>x</p>", text_body="x",
            telegram_text=nachrichten, sms_text="O1 W10", recipients=[],
            effective_channels={"telegram"},
        )
    assert not isinstance(info.value, ChannelBlockedError), "echte Fehlkonfiguration, keine Sperre"
    assert ergebnis is None, f"Fehlkonfiguration darf nicht als Ergebnis enden: {ergebnis!r}"
    assert fake.sent == [], f"bei Fehlkonfiguration darf nichts rausgehen: {fake.sent!r}"
