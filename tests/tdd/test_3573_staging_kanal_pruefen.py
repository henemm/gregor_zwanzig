"""#3573 (S3 von Epic #3090): Werkzeug ``staging_kanal_pruefen.py`` mit Telegram, ohne Netz.

SPEC: docs/specs/modules/feat_3573_kanal_pruefung_s3_telegram_trip.md (AC-9; der
Live-Lauf gegen Staging gehoert in /e2e-verify und ist offen)

Schnittstellen-Vertrag, den diese Tests zu S1 (``test_3571_staging_kanal_pruefen.py``)
hinzufuegen
------------------------------------------------------------------------------
* ``kanaele`` darf ``"telegram"`` enthalten; ``fuehre_lauf(..., stil="rich")``
  waehlt ``telegram_style`` des Wegwerf-Trips (``rich`` | ``kurzform``).
* ``api.verbinde_telegram(chat_id)`` (Staging: Verbindungs-Token + interne Route
  ``telegram-connect``) -- das Werkzeug ruft es VOR dem Testversand mit einer
  erfundenen, je Lauf eindeutigen Chat-ID (``test_chat_id(tag)``); Staging leitet
  den Versand auf den Test-Chat um.
* Der Validator bekommt ``--kanal telegram --konfig ... --text-datei ... --lang``;
  die Textdatei traegt ALLE Telegram-Eintraege des Nutzers ab Ausloesezeit in
  zeitlicher Folge, getrennt durch eine Zeile ``---`` (im Kurzstil nur den
  juengsten).
* ``--kanal`` der Kommandozeile kennt zusaetzlich ``telegram`` und ``alle``.

Ersatz-Staging: echte Klassen im Prozess (kein Mock()); der Testversand laeuft
durch die ECHTE ``TelegramRecipient.for_user``-Fabrik (ohne verbundenen Chat blockt
sie wie das Produkt).
"""
from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from app.config import Settings
from output.channels.base import ChannelBlockedError
from output.channels.recipient import TelegramRecipient
from tests.tdd.test_3571_staging_kanal_pruefen import (
    FREMD_TEXT, _Api, _profil_aendern, _profil_lesen, _Runner, _Staging, _werkzeug,
)

BUBBLES = ["Kopf Bubble", "Kurzuebersicht Bubble", "Tabelle Bubble"]


class _Api3573(_Api):
    """Ersatz der Staging-Go-API mit Telegram: ``verbinde_telegram`` schreibt wie
    die interne Route ``telegram_chat_id`` ins Profil; der Testversand ``telegram``
    laeuft durch die echte Empfaenger-Fabrik und legt je Bubble einen Eintrag an."""

    def verbinde_telegram(self, chat_id: str) -> None:
        _profil_aendern(self._uid, telegram_chat_id=chat_id)
        self._st.schritte.append("telegram_verbunden")
        self._st.chat_ids.append(chat_id)

    def sende_test(self, trip_id: str, kanal: str) -> dict:
        if kanal != "telegram":
            return super().sende_test(trip_id, kanal)
        if "sende_test" in self._st.fehler_bei:
            raise RuntimeError("Testversand abgelehnt (HTTP 500)")
        assert trip_id in self._st.nutzer[self._uid]["trips"], "nur eigener Trip"
        TelegramRecipient.for_user(self._uid, Settings(_env_file=None))  # blockt ohne Chat
        self._st.sprache_beim_versand[kanal] = _profil_lesen(self._uid).get("language")
        self._st.versand.append((self._uid, trip_id, kanal))
        if "ohne_mitschrift" in self._st.fehler_bei:
            return {"ok": True}
        jetzt = datetime.now(timezone.utc)
        bubbles = self._st.telegram_bubbles or BUBBLES
        for n, text in enumerate(bubbles):
            self._st.mitschrift.append({
                "zeit": (jetzt + timedelta(milliseconds=n)).isoformat(), "kanal": "telegram",
                "user_id": self._uid, "empfaenger": "*********123",
                "text": f"{text} [{self._uid}]"})
        return {"ok": True}


class _Staging3573(_Staging):
    def __init__(self) -> None:
        super().__init__()
        self.chat_ids: list[str] = []
        self.telegram_bubbles: list[str] | None = None
        fremd = (datetime.now(timezone.utc) + timedelta(hours=1)).isoformat()
        self.alte_eintraege = []
        self._fremd_telegram = {"zeit": fremd, "kanal": "telegram", "user_id": "u-fremd",
                                "empfaenger": "*********999", "text": FREMD_TEXT}

    def api(self):
        return _Api3573(self)

    def leser(self):
        basis = super().leser()
        return lambda: basis() + [self._fremd_telegram]


@pytest.fixture
def staging():
    return _Staging3573()


def _lauf(staging, runner, kanaele=("telegram",), lang="de", tag="t3573-aaaa", stil="rich"):
    w = _werkzeug()
    return w.fuehre_lauf(list(kanaele), api=staging.api(), mitschrift_leser=staging.leser(),
                         validator_runner=runner, tag=tag, lang=lang, stil=stil, kontext="trip")


def test_ac9_telegram_lauf_besteht_und_raeumt_auf(staging):
    runner = _Runner(0)
    assert _lauf(staging, runner) == 0
    assert [k for _, _, k in staging.versand] == ["telegram"]
    assert [a["kanal"] for a in runner.aufrufe] == ["telegram"]
    assert runner.aufrufe[0]["lang"] == "de"
    assert staging.nutzer == {}, "Wegwerf-Nutzer muss geloescht sein"
    assert not runner.aufrufe[0]["konfig_pfad"].exists(), "private Konfig muss weg sein"


def test_ac9_validator_bekommt_alle_bubbles_des_eigenen_nutzers_in_folge(staging):
    runner = _Runner(0)
    _lauf(staging, runner)
    text = runner.aufrufe[0]["text"]
    uid = "u-kanal-1"
    assert text == "\n---\n".join(f"{b} [{uid}]" for b in BUBBLES), text
    assert FREMD_TEXT not in text and "u-fremd" not in " ".join(runner.aufrufe[0]["argv"])
    assert runner.aufrufe[0]["text_modus"] == 0o600, oct(runner.aufrufe[0]["text_modus"])
    assert runner.aufrufe[0]["konfig_modus"] == 0o600


def test_ac9_ohne_verbundenen_chat_blockt_das_echte_gate(staging):
    """Gegenprobe des Ersatz-Staging: frisch registrierter Nutzer ohne Chat."""
    api = staging.api()
    api.registriere("gregor-test+t3573-roh@henemm.com")
    api.lege_trip_an({"id": "t-roh"})
    with pytest.raises(ChannelBlockedError):
        api.sende_test("t-roh", "telegram")


def test_ac9_werkzeug_verbindet_den_chat_vor_dem_versand(staging):
    w = _werkzeug()
    assert _lauf(staging, _Runner(0), tag="t3573-chat") == 0
    assert staging.schritte == ["telegram_verbunden"]
    assert staging.chat_ids == [w.test_chat_id("t3573-chat")]


def test_ac9_testchat_ids_je_lauf_eindeutig_numerisch_und_nicht_die_des_seeds():
    w = _werkzeug()
    a, b = w.test_chat_id("t3573-a"), w.test_chat_id("t3573-b")
    assert a != b
    for chat in (a, b):
        assert chat.isdigit() and 9 <= len(chat) <= 12, chat
        assert chat != "2967000001", "Chat-ID des Pruefkonto-Seeds"


def test_ac9_nur_sms_laeufe_verbinden_keinen_telegram_chat(staging):
    assert _lauf(staging, _Runner(0), kanaele=("sms",), tag="t3573-sms") == 0
    assert staging.chat_ids == [] and "telegram_verbunden" not in staging.schritte


def test_ac9_englisches_konto_reicht_lang_en_durch(staging):
    runner = _Runner(0)
    assert _lauf(staging, runner, lang="en") == 0
    assert runner.aufrufe[0]["lang"] == "en"
    assert staging.sprache_beim_versand == {"telegram": "en"}


def test_ac9_alle_drei_kanaele_zusammen(staging):
    runner = _Runner(0)
    assert _lauf(staging, runner, kanaele=("sms", "premium_sms", "telegram")) == 0
    assert [a["kanal"] for a in runner.aufrufe] == ["sms", "premium_sms", "telegram"]
    assert staging.nutzer == {}


def test_ac9_trip_traegt_telegram_schalter_und_stil(staging):
    runner = _Runner(0)
    _lauf(staging, runner)
    # Konfig ist nach dem Lauf weg; Inhalt beim Aufruf mitgeschnitten -> ueber Trip des Ersatz-Staging
    w = _werkzeug()
    from datetime import date

    trip = w.baue_trip("t3573-x", date(2026, 12, 1), stil="kurzform")
    assert trip["report_config"]["send_telegram"] is True
    assert trip["report_config"]["telegram_style"] == "kurzform"
    standard = w.baue_trip("t3573-x", date(2026, 12, 1))
    assert standard["report_config"]["telegram_style"] == "rich"
    assert standard["report_config"]["send_sms"] is True, "S1 unveraendert"


def test_ac9_kurzstil_reicht_nur_den_juengsten_eintrag_durch(staging):
    staging.telegram_bubbles = ["E1 G45@4 R2.0@4"]
    runner = _Runner(0)
    assert _lauf(staging, runner, stil="kurzform") == 0
    assert runner.aufrufe[0]["text"] == "E1 G45@4 R2.0@4 [u-kanal-1]"


def test_ac9_kein_telegram_eintrag_ist_nie_bestanden(staging):
    staging.fehler_bei.add("ohne_mitschrift")
    runner = _Runner(0)
    assert _lauf(staging, runner) != 0
    assert runner.aufrufe == []
    assert staging.nutzer == {}


def test_ac9_alter_eigener_eintrag_vor_der_ausloesung_zaehlt_nicht(staging):
    alt = (datetime.now(timezone.utc) - timedelta(hours=1)).isoformat()
    staging.alte_eintraege = [{"zeit": alt, "kanal": "telegram", "user_id": "u-kanal-1",
                               "empfaenger": "*********123", "text": "alt"}]
    staging.fehler_bei.add("ohne_mitschrift")
    runner = _Runner(0)
    assert _lauf(staging, runner) != 0
    assert runner.aufrufe == []


def test_ac9_versandfehler_raeumt_auf(staging):
    staging.fehler_bei.add("sende_test")
    runner = _Runner(0)
    assert _lauf(staging, runner) != 0
    assert staging.nutzer == {}
    assert runner.aufrufe == []


def test_ac9_validator_befund_ist_exit_1_und_raeumt_trotzdem_auf(staging):
    runner = _Runner(1)
    assert _lauf(staging, runner) == 1
    assert staging.nutzer == {}


def test_ac9_eigene_eintraege_filtern_zeit_nutzer_kanal_und_ordnen_nach_zeit():
    w = _werkzeug()
    seit = datetime(2026, 11, 30, 10, 0, tzinfo=timezone.utc)
    e = [{"zeit": "2026-11-30T09:59:59+00:00", "kanal": "telegram", "user_id": "u", "text": "alt"},
         {"zeit": "2026-11-30T10:00:05+00:00", "kanal": "telegram", "user_id": "u", "text": "b"},
         {"zeit": "2026-11-30T10:00:01+00:00", "kanal": "telegram", "user_id": "u", "text": "a"},
         {"zeit": "2026-11-30T10:00:09+00:00", "kanal": "telegram", "user_id": "x", "text": "fremd"},
         {"zeit": "2026-11-30T10:00:09+00:00", "kanal": "sms", "user_id": "u", "text": "sms"}]
    assert [x["text"] for x in w.eigene_eintraege(e, "telegram", "u", seit)] == ["a", "b"]
    assert w.eigene_eintraege(e[:1], "telegram", "u", seit) == []


def test_ac9_kommandozeile_kennt_telegram_und_alle():
    w = _werkzeug()
    assert w._argumente(["--kanal", "telegram"]).kanal == "telegram"
    assert w._argumente(["--kanal", "alle"]).kanal == "alle"
    assert w._argumente([]).kanal == "beide", "S1-Standard bleibt"
    assert w._argumente(["--stil", "kurzform"]).stil == "kurzform"
    assert w._argumente([]).stil == "rich"


def test_ac9_konfig_enthaelt_den_telegram_stil_des_server_trips(staging):
    """Der Validator liest den Stil aus der vom Server gelesenen Konfiguration:
    das Werkzeug reicht sie unveraendert durch."""
    mitgeschnitten: list[dict] = []

    class _Lesender(_Runner):
        def __call__(self, argv):
            pfad = Path(argv[argv.index("--konfig") + 1])
            mitgeschnitten.append(json.loads(pfad.read_text(encoding="utf-8")))
            return super().__call__(argv)

    assert _lauf(staging, _Lesender(0), stil="kurzform") == 0
    assert mitgeschnitten[0]["report_config"]["telegram_style"] == "kurzform"
