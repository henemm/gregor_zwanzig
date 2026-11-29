"""#3571 (S1 von Epic #3090): Staging-Mitschrift ausgehender Kurznachrichten.

SPEC: docs/specs/modules/feat_3571_kanal_pruefung_s1.md (AC-1 bis AC-4)

Schnittstellen-Vertrag, den diese Tests festschreiben
------------------------------------------------------
``src/output/channels/staging_mitschrift.py`` (neu):

* ``schreibe_mitschrift(settings, *, kanal, user_id, empfaenger, text) -> None``
  haengt genau eine JSON-Zeile an, NUR wenn ``settings.env == "staging"``
  (nicht ``force_test``/``is_test_mode``). Felder: ``zeit`` (UTC, ISO 8601),
  ``kanal``, ``user_id``, ``empfaenger`` (maskiert: nur die letzten 3 Ziffern
  lesbar, davor ``*``), ``text`` (exakt gesendet). Jeder Fehler wird
  abgefangen und nur als Warnung geloggt.
* ``mitschrift_pfad(settings) -> Path``: ``settings.staging_mitschrift_pfad``
  (neues Settings-Feld, ``GZ_STAGING_MITSCHRIFT_PFAD``), sonst ein Standardort
  unter der Datenwurzel.
* ``MAX_BYTES``: feste Obergrenze der Dateigroesse; beim Ueberschreiten fallen
  die aeltesten Zeilen weg (ganze Zeilen, Datei bleibt gueltiges JSONL).
* Datei 0600, Verzeichnis 0700.

Aufrufer: ``SevenIoChannelBase.send`` (SMS und Premium-SMS) und
``TelegramOutput.send`` rufen sie NACH erfolgreichem Gateway-Aufruf, nie davor,
nie bei Fehler.

Nachweisform: Sink am ``httpx``-Rand (``httpx.post``) mit echter
``httpx.Response`` (Vorbild ``tests/tdd/test_sms_recipient_contract.py``), echte
``Settings`` mit ``_env_file=None``, echte Empfaenger-Fabriken. Kein
Mock()/patch(). Die neuen Namen werden nur INNERHALB der Testfunktionen
importiert, damit jeder Test einzeln rot wird statt die Datei beim Sammeln.
"""
from __future__ import annotations

import contextlib
import json
import logging
import os
import stat
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import httpx
import pytest

ROOT = Path(__file__).resolve().parents[2]
for _p in (str(ROOT), str(ROOT / "src")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from app.config import Settings  # noqa: E402
from app.loader import get_data_dir, get_data_root  # noqa: E402
from output.channels import premium_sms as premium_mod  # noqa: E402
from output.channels import sms as sms_mod  # noqa: E402
from output.channels import telegram as telegram_mod  # noqa: E402
from output.channels.base import OutputError  # noqa: E402

from tests.helpers.sms_empfaenger import premium_ausgang, sms_ausgang  # noqa: E402
from tests.helpers.telegram_empfaenger import numerische_chat_id, profil_ausgang  # noqa: E402

GATEWAY = "https://gateway.seven.invalid/api/sms"
SANDBOX_KEY = "seven-sandbox-key-3571"
PROD_KEY = "seven-prod-key-3571"  # gitleaks:allow (erfundener Testwert)
BOT_TOKEN = "bot-token-3571"
TEST_BOT_TOKEN = "test-bot-token-3571"

NUMMER_A = "+41790000123"
NUMMER_B = "+41790000456"
RUECK_A = "4917000000789"

KUNDE_A = "kunde-mitschrift-a"
KUNDE_B = "kunde-mitschrift-b"

TEXT_SMS = "E1 CT:SCT@4 R2.0@4 G45@4 W- D15/15 !TS:M@10"
TEXT_PREMIUM = "E1 CT:SCT@4 R2.0@4 G45@4"


# ---------------------------------------------------------------------------
# Netzrand
# ---------------------------------------------------------------------------


class _Sink:
    """Antwortet wie seven.io bzw. Telegram. ``seven_status``/``seven_text``
    steuern Gateway-Fehler; jeder Aufruf wird aufgezeichnet."""

    def __init__(self) -> None:
        self.calls: list[dict] = []
        self.seven_status = 200
        self.seven_text = "100"
        self.telegram_status = 200

    def __call__(self, url, headers=None, data=None, json=None, timeout=None, **kwargs):
        req = httpx.Request("POST", url)
        if url == GATEWAY:
            self.calls.append({"kanal": "seven", "data": dict(data or {})})
            return httpx.Response(self.seven_status, text=self.seven_text, request=req)
        if url.startswith(telegram_mod.TELEGRAM_API_BASE):
            self.calls.append({"kanal": "telegram", "json": dict(json or {})})
            if self.telegram_status != 200:
                return httpx.Response(self.telegram_status, json={"ok": False}, request=req)
            return httpx.Response(200, json={"ok": True, "result": {"message_id": 4711}},
                                  request=req)
        raise AssertionError(f"unerwarteter POST an {url!r}")


@pytest.fixture(autouse=True)
def _hermetisch(monkeypatch):
    for mod in (sms_mod, premium_mod, telegram_mod):
        monkeypatch.setattr(mod, "running_origin", lambda module_file: "production")
    monkeypatch.setitem(Settings.model_config, "env_file", None)
    for key in ("GZ_SMS_TO", "GZ_SMS_FROM", "GZ_IS_TEST_MODE", "GZ_ENV", "GZ_SMS_GATEWAY_URL",
                "GZ_SEVEN_API_KEY", "GZ_SEVEN_SANDBOX_KEY", "GZ_STAGING_MITSCHRIFT_PFAD",
                "GZ_TELEGRAM_BOT_TOKEN", "GZ_TELEGRAM_TEST_BOT_TOKEN",
                "GZ_TELEGRAM_TEST_CHAT_ID", "GZ_TELEGRAM_CHAT_ID"):
        monkeypatch.delenv(key, raising=False)


@pytest.fixture
def sink(monkeypatch) -> _Sink:
    s = _Sink()
    monkeypatch.setattr(httpx, "post", s)
    return s


def _settings(pfad: Path, *, env: str = "staging", **overrides) -> Settings:
    werte = dict(
        _env_file=None,
        env=env,
        is_test_mode=False,
        sms_gateway_url=GATEWAY,
        seven_api_key=PROD_KEY,
        seven_sandbox_key=SANDBOX_KEY,
        telegram_bot_token=BOT_TOKEN,
        staging_mitschrift_pfad=str(pfad),
    )
    werte.update(overrides)
    return Settings(**werte)


def _zeilen(pfad: Path) -> list[dict]:
    if not pfad.exists():
        return []
    return [json.loads(z) for z in pfad.read_text(encoding="utf-8").splitlines() if z.strip()]


def _sende_alle(settings: Settings, uid: str, *, sms_nummer=NUMMER_A, rueck=RUECK_A) -> str:
    """SMS, Premium-SMS und Telegram ueber die echten Ausgaenge; liefert die
    Telegram-Chat-ID."""
    sms_ausgang(settings, uid, sms_nummer).send("", TEXT_SMS)
    premium_ausgang(settings, uid, rueck).send("", TEXT_PREMIUM)
    chat = numerische_chat_id(uid)
    profil_ausgang(settings, uid, chat).send("Briefing", TEXT_SMS, suppress_subject_line=True)
    return chat


def _maskiert_ok(maskiert: str, roh: str) -> None:
    ziffern = "".join(c for c in roh if c.isdigit())
    assert maskiert.endswith(ziffern[-3:]), maskiert
    assert ziffern not in maskiert, f"Empfaenger im Klartext: {maskiert!r}"
    vorne = maskiert[:-3]
    assert vorne and set(vorne) == {"*"}, f"vor den letzten 3 Ziffern nur Sternchen: {maskiert!r}"


# ═══════════════════════════ AC-1 ════════════════════════════════════════════


def test_ac1_staging_schreibt_je_kanal_genau_einen_eintrag(sink, tmp_path):
    """AC-1: Given env=staging und erfolgreicher Versand ueber SMS, Premium-SMS
    und Telegram / When die Nachrichten den Transport verlassen / Then je genau
    ein Eintrag mit Zeit, Kanal, user_id, maskiertem Empfaenger und exaktem Text."""
    pfad = tmp_path / "mitschrift" / "kanal_mitschrift.jsonl"
    vorher = datetime.now(timezone.utc) - timedelta(seconds=1)
    chat = _sende_alle(_settings(pfad), KUNDE_A)

    eintraege = _zeilen(pfad)
    assert [e["kanal"] for e in eintraege] == ["sms", "premium_sms", "telegram"], eintraege
    for e in eintraege:
        assert e["user_id"] == KUNDE_A, e
        zeit = datetime.fromisoformat(e["zeit"].replace("Z", "+00:00"))
        assert zeit.tzinfo is not None and zeit.utcoffset() == timedelta(0), e["zeit"]
        assert vorher <= zeit <= datetime.now(timezone.utc) + timedelta(seconds=1), e["zeit"]
    sms, premium, tg = eintraege
    assert sms["text"] == TEXT_SMS
    assert premium["text"] == TEXT_PREMIUM
    assert tg["text"] == TEXT_SMS
    _maskiert_ok(sms["empfaenger"], NUMMER_A)
    _maskiert_ok(premium["empfaenger"], RUECK_A)
    _maskiert_ok(tg["empfaenger"], chat)


def test_ac1_text_ist_byte_fuer_byte_der_gesendete(sink, tmp_path):
    """AC-1: der Eintrag traegt genau den Text, den das Gateway bekam (auch
    Telegram mit Betreffzeile, so wie sie wirklich gesendet wurde)."""
    pfad = tmp_path / "m.jsonl"
    settings = _settings(pfad)
    sms_ausgang(settings, KUNDE_A, NUMMER_A).send("", TEXT_SMS)
    profil_ausgang(settings, KUNDE_A, numerische_chat_id(KUNDE_A)).send("Betreff", "Zeile")
    gesendet = [c["data"]["text"] if c["kanal"] == "seven" else c["json"]["text"]
                for c in sink.calls]
    assert [e["text"] for e in _zeilen(pfad)] == gesendet, (gesendet, _zeilen(pfad))


def test_ac1_zwei_nutzer_tragen_je_eigene_user_id(sink, tmp_path):
    """AC-1 / Mandantentrennung: zwei Nutzer senden; jeder Eintrag traegt die
    user_id seines Absenders, keiner ``default``."""
    pfad = tmp_path / "m.jsonl"
    settings = _settings(pfad)
    sms_ausgang(settings, KUNDE_A, NUMMER_A).send("", "A-Text")
    sms_ausgang(settings, KUNDE_B, NUMMER_B).send("", "B-Text")
    paare = [(e["user_id"], e["text"]) for e in _zeilen(pfad)]
    assert paare == [(KUNDE_A, "A-Text"), (KUNDE_B, "B-Text")], paare


# ═══════════════════════════ AC-2 ════════════════════════════════════════════


def _alle_mitschriften() -> list[Path]:
    return [p for p in get_data_root().rglob("*mitschrift*") if p.is_file()]


def test_ac2_production_schreibt_nichts(sink, tmp_path):
    """AC-2: env=production -> weder Datei noch Eintrag, auch nicht am
    Standardort unter der Datenwurzel."""
    pfad = tmp_path / "m" / "kanal_mitschrift.jsonl"
    _sende_alle(_settings(pfad, env="production"), KUNDE_A)
    assert len(sink.calls) == 3, "Vorbedingung: alle drei Sendungen gingen raus"
    assert not pfad.exists() and not pfad.parent.exists(), "AC-2: nichts anlegen"
    assert _alle_mitschriften() == []


def test_ac2_production_testnutzer_force_test_schreibt_nichts(sink, tmp_path):
    """AC-2: Produktion mit einem Testnutzer (``is_test_user`` im Profil ->
    ``with_user_profile`` schaltet auf ``for_testing``, Sandbox-Key,
    is_test_mode wahr) -> trotzdem keine Mitschrift (Bedingung ist env, nicht
    force_test)."""
    uid = "pruefkonto-3571"
    ordner = get_data_dir(uid)
    ordner.mkdir(parents=True, exist_ok=True)
    chat = numerische_chat_id(uid)
    (ordner / "user.json").write_text(json.dumps({
        "id": uid, "tier": "premium", "is_test_user": True,
        "sms_to": NUMMER_A, "sms_verified_number": NUMMER_A, "telegram_chat_id": chat,
    }))
    pfad = tmp_path / "m" / "kanal_mitschrift.jsonl"
    basis = _settings(pfad, env="production", telegram_test_bot_token=TEST_BOT_TOKEN,
                      telegram_test_chat_id=chat)
    settings = basis.with_user_profile(uid)
    assert settings.is_test_mode and settings.seven_api_key == SANDBOX_KEY, "Vorbedingung"
    sms_ausgang(settings, uid).send("", TEXT_SMS)
    profil_ausgang(settings, uid).send("B", TEXT_SMS, suppress_subject_line=True)
    assert len(sink.calls) == 2, sink.calls
    assert not pfad.exists() and not pfad.parent.exists()
    assert _alle_mitschriften() == []


def test_ac2_direktaufruf_ausserhalb_staging_schreibt_nichts(tmp_path):
    """AC-2 am Modul selbst: ``schreibe_mitschrift`` mit env production bzw.
    development legt nichts an."""
    from output.channels.staging_mitschrift import schreibe_mitschrift

    for env in ("production", "development", ""):
        pfad = tmp_path / (env or "leer") / "m.jsonl"
        schreibe_mitschrift(_settings(pfad, env=env), kanal="sms", user_id=KUNDE_A,
                            empfaenger=NUMMER_A, text="x")
        assert not pfad.parent.exists(), env


# ═══════════════════════════ AC-3 ════════════════════════════════════════════


def test_ac3_rechte_datei_0600_verzeichnis_0700(sink, tmp_path):
    """AC-3: Datei 0600, Verzeichnis 0700, unabhaengig von der umask."""
    alte = os.umask(0o022)
    try:
        pfad = tmp_path / "neu" / "kanal_mitschrift.jsonl"
        sms_ausgang(_settings(pfad), KUNDE_A, NUMMER_A).send("", TEXT_SMS)
    finally:
        os.umask(alte)
    assert stat.S_IMODE(pfad.stat().st_mode) == 0o600, oct(pfad.stat().st_mode)
    assert stat.S_IMODE(pfad.parent.stat().st_mode) == 0o700, oct(pfad.parent.stat().st_mode)


def test_ac3_obergrenze_rolliert_aelteste_zeilen_fallen_zuerst(tmp_path, monkeypatch):
    """AC-3: mehr Eintraege als die Obergrenze erlaubt -> Datei bleibt unter
    ``MAX_BYTES``, bleibt gueltiges JSONL, die juengsten Eintraege bleiben in
    ihrer Reihenfolge, die aeltesten fallen weg."""
    from output.channels import staging_mitschrift as sm

    monkeypatch.setattr(sm, "MAX_BYTES", 2000)
    pfad = tmp_path / "m.jsonl"
    settings = _settings(pfad)
    for i in range(200):
        sm.schreibe_mitschrift(settings, kanal="sms", user_id=KUNDE_A,
                               empfaenger=NUMMER_A, text=f"Nachricht {i:03d}")
    assert pfad.stat().st_size <= 2000, pfad.stat().st_size
    texte = [e["text"] for e in _zeilen(pfad)]
    assert texte, "es muss etwas stehen bleiben"
    assert texte[-1] == "Nachricht 199", texte[-3:]
    assert "Nachricht 000" not in texte
    nummern = [int(t.split()[1]) for t in texte]
    assert nummern == list(range(nummern[0], 200)), "lueckenlos die juengsten, in Folge"


def test_ac3_standardpfad_liegt_unter_der_datenwurzel(tmp_path):
    """AC-3: ohne Einstellung liegt die Mitschrift unter der Datenwurzel,
    nicht weltlesbar in /tmp."""
    from output.channels.staging_mitschrift import mitschrift_pfad

    s = Settings(_env_file=None, env="staging")
    p = mitschrift_pfad(s)
    assert get_data_root().resolve() in p.resolve().parents, p
    assert p.parent != Path("/tmp") and p.parent.name == "staging_mitschrift", p


# ═══════════════════════════ AC-4 ════════════════════════════════════════════


def test_ac4_schreibfehler_bricht_den_versand_nicht(sink, tmp_path, caplog):
    """AC-4: nicht beschreibbares Verzeichnis -> Versand bleibt erfolgreich
    (keine Ausnahme), genau eine Gateway-Sendung, nur eine Warnung im Log."""
    gesperrt = tmp_path / "gesperrt"
    gesperrt.mkdir()
    gesperrt.chmod(0o500)
    try:
        if os.access(gesperrt, os.W_OK):
            pytest.skip("laeuft als root -- Verzeichnis bleibt beschreibbar")
        settings = _settings(gesperrt / "sub" / "m.jsonl")
        with caplog.at_level(logging.WARNING):
            sms_ausgang(settings, KUNDE_A, NUMMER_A).send("", TEXT_SMS)
            mid = profil_ausgang(settings, KUNDE_A, numerische_chat_id(KUNDE_A)).send(
                "B", TEXT_SMS, suppress_subject_line=True)
    finally:
        gesperrt.chmod(0o700)
    assert mid == 4711, "Telegram-Versand muss erfolgreich zurueckkommen"
    assert len(sink.calls) == 2, sink.calls
    warnungen = [r for r in caplog.records if r.levelno == logging.WARNING
                 and "itschrift" in r.getMessage()]
    assert warnungen, "AC-4: Schreibfehler als Warnung loggen"
    assert not any(r.levelno >= logging.ERROR and "itschrift" in r.getMessage()
                   for r in caplog.records)


def test_ac4_schreibfehler_am_modul_wirft_nie(tmp_path):
    """AC-4 am Modul: ein Pfad, dessen Elternteil eine Datei ist, wirft nicht."""
    from output.channels.staging_mitschrift import schreibe_mitschrift

    blocker = tmp_path / "datei"
    blocker.write_text("x")
    schreibe_mitschrift(_settings(blocker / "m.jsonl"), kanal="sms", user_id=KUNDE_A,
                        empfaenger=NUMMER_A, text="x")


@pytest.mark.parametrize("status,text", [(500, "kaputt"), (200, "901")],
                         ids=["http_500", "seven_fehlercode"])
def test_ac4_gateway_fehler_schreibt_nichts(sink, tmp_path, status, text):
    """AC-4: vom Gateway abgelehnter Versand -> Fehler wie bisher, kein Eintrag."""
    sink.seven_status, sink.seven_text = status, text
    pfad = tmp_path / "m.jsonl"
    settings = _settings(pfad)
    with pytest.raises(OutputError):
        sms_ausgang(settings, KUNDE_A, NUMMER_A).send("", TEXT_SMS)
    with pytest.raises(OutputError):
        premium_ausgang(settings, KUNDE_A, RUECK_A).send("", TEXT_PREMIUM)
    assert _zeilen(pfad) == []


def test_ac4_telegram_fehler_schreibt_nichts(sink, tmp_path):
    """AC-4: Telegram antwortet mit Fehler -> kein Eintrag."""
    sink.telegram_status = 403
    pfad = tmp_path / "m.jsonl"
    with contextlib.suppress(OutputError):
        profil_ausgang(_settings(pfad), KUNDE_A, numerische_chat_id(KUNDE_A)).send(
            "B", "x", suppress_subject_line=True)
    assert len(sink.calls) == 1, "Vorbedingung: Telegram wurde angesprochen"
    assert _zeilen(pfad) == []


def test_ac4_eintrag_erst_nach_dem_gateway(tmp_path, monkeypatch):
    """AC-4 (Reihenfolge): waehrend der Gateway-Aufruf laeuft, steht noch kein
    Eintrag -- geschrieben wird erst nach dem Erfolg."""
    pfad = tmp_path / "m.jsonl"
    beim_aufruf: list[int] = []

    def gateway(url, headers=None, data=None, json=None, timeout=None, **kw):
        beim_aufruf.append(len(_zeilen(pfad)))
        return httpx.Response(200, text="100", request=httpx.Request("POST", url))

    monkeypatch.setattr(httpx, "post", gateway)
    sms_ausgang(_settings(pfad), KUNDE_A, NUMMER_A).send("", TEXT_SMS)
    assert beim_aufruf == [0], beim_aufruf
    assert len(_zeilen(pfad)) == 1


# ═══════════════ Fix-Runde 1, F001: Telegram-400-Fallback ════════════════════


class _FallbackSink:
    """Telegram lehnt die HTML-Fassung mit 400 ab; die Fallback-Fassung (ohne
    parse_mode) beantwortet ``fallback_status``. Zeichnet die Mitschrift-Zeilen
    im Moment jedes Aufrufs mit auf."""

    def __init__(self, pfad: Path, fallback_status: int = 200) -> None:
        self.pfad, self.fallback_status = pfad, fallback_status
        self.calls: list[dict] = []
        self.zeilen_beim_aufruf: list[int] = []

    def __call__(self, url, headers=None, data=None, json=None, timeout=None, **kwargs):
        req = httpx.Request("POST", url)
        self.calls.append(dict(json or {}))
        self.zeilen_beim_aufruf.append(len(_zeilen(self.pfad)))
        if (json or {}).get("parse_mode") == "HTML":
            return httpx.Response(400, json={"ok": False}, request=req)
        if self.fallback_status != 200:
            return httpx.Response(self.fallback_status, json={"ok": False}, request=req)
        return httpx.Response(200, json={"ok": True, "result": {"message_id": 99}}, request=req)


def test_f001_fallback_schreibt_genau_den_gesendeten_fallback_text(tmp_path, monkeypatch):
    """F001: HTML abgelehnt (400), Fallback ohne parse_mode erfolgreich -> genau
    EIN Eintrag mit dem tatsaechlich gesendeten Fallback-Text (Tags weg,
    Entities aufgeloest), erst nach dem Erfolg."""
    pfad = tmp_path / "m.jsonl"
    sink = _FallbackSink(pfad)
    monkeypatch.setattr(httpx, "post", sink)
    mid = profil_ausgang(_settings(pfad), KUNDE_A, numerische_chat_id(KUNDE_A)).send(
        "B", "<b>E1</b> G45@4 &amp; R2", parse_mode="HTML", suppress_subject_line=True)
    assert mid == 99
    assert len(sink.calls) == 2 and "parse_mode" not in sink.calls[1], sink.calls
    eintraege = _zeilen(pfad)
    assert [e["text"] for e in eintraege] == [sink.calls[1]["text"]] == ["E1 G45@4 & R2"]
    assert eintraege[0]["kanal"] == "telegram" and eintraege[0]["user_id"] == KUNDE_A
    assert sink.zeilen_beim_aufruf == [0, 0], "Eintrag erst nach dem erfolgreichen Fallback"


def test_f001_gescheiterter_fallback_schreibt_nichts(tmp_path, monkeypatch):
    pfad = tmp_path / "m.jsonl"
    sink = _FallbackSink(pfad, fallback_status=500)
    monkeypatch.setattr(httpx, "post", sink)
    with pytest.raises(OutputError):
        profil_ausgang(_settings(pfad), KUNDE_A, numerische_chat_id(KUNDE_A)).send(
            "B", "<b>E1</b>", parse_mode="HTML", suppress_subject_line=True)
    assert len(sink.calls) == 2
    assert _zeilen(pfad) == []
