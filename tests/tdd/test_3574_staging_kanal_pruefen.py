"""#3574 (S4 von Epic #3090): Werkzeug ``staging_kanal_pruefen.py`` mit Orts-Vergleich, ohne Netz.

SPEC: docs/specs/modules/feat_3574_kanal_pruefung_s4_telegram_orte.md (AC-11; der
Live-Lauf gegen Staging gehoert in /e2e-verify und ist offen)

Schnittstellen-Vertrag, den diese Tests zu S1/S3 hinzufuegen
------------------------------------------------------------
* ``fuehre_lauf(["telegram"], ..., kontext="vergleich")`` legt statt des Trips drei Orte
  und ein Wegwerf-Vergleich-Abo an, setzt den Ausblick fuer beide Briefings
  (``api.setze_placements_vergleich``), verbindet Telegram, loest den Testversand
  ``api.sende_test_vergleich(preset_id, "telegram")`` (``POST /api/briefings/{id}/send
  ?kind=vergleich&channel=telegram``) aus und ruft den Validator mit ``--kontext
  vergleich --konfig <gespeichertes Preset> --orte <id -> Name> --text-datei <Nachricht>
  --lang``.
* Aufraeumen im ``finally``: Abo, Orte, Nutzer, private Dateien; bleibt der Nutzer
  stehen, steht seine Kennung in der Ausgabe (Exit 2).
* Kommandozeile: ``--kontext vergleich`` gilt nur mit ``--kanal telegram`` im Stil ``rich``.

Ersatz-Staging: echte Klassen im Prozess (kein Mock()); der Testversand laeuft durch die
ECHTE ``TelegramRecipient.for_user``-Fabrik (ohne verbundenen Chat blockt sie wie das Produkt).
"""
from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone

import pytest

from app.config import Settings
from output.channels.recipient import TelegramRecipient
from tests.tdd.test_3571_staging_kanal_pruefen import (
    FREMD_TEXT, _profil_lesen, _Runner, _Staging, _werkzeug,
)
from tests.tdd.test_3573_staging_kanal_pruefen import _Api3573

NACHRICHT = "ORTE — Test\nDatum: 29.10.2026\n\nInnsbruck\n   Wind 26 km/h"


class _ApiOrte(_Api3573):
    """Ersatz der Staging-Go-API mit Orten und Vergleich-Abos: Anlegen, Lesen, Tabelle
    schreiben (Merge) und Testversand ``kind=vergleich`` mit Mitschrift-Eintrag."""

    def lege_ort_an(self, ort: dict) -> str:
        self._st.orte.setdefault(self._uid, {})[ort["id"]] = ort
        return ort["id"]

    def lege_preset_an(self, preset: dict) -> str:
        if "lege_preset_an" in self._st.fehler_bei:
            raise RuntimeError("Abo abgelehnt (HTTP 400)")
        pid = f"preset-{len(self._st.presets) + 1}"
        self._st.presets[pid] = {"uid": self._uid, "preset": {
            **preset, "id": pid,
            "display_config": {"placements": {"version": 1, "rows": [{"metric_id": "wind"}]}}}}
        return pid

    def lies_preset(self, preset_id: str) -> dict:
        eintrag = self._st.presets[preset_id]
        assert eintrag["uid"] == self._uid, "nur eigenes Abo"
        return json.loads(json.dumps(eintrag["preset"]))

    def setze_placements_vergleich(self, preset_id: str, placements: dict) -> None:
        self._st.presets[preset_id]["preset"]["display_config"]["placements"] = placements
        self._st.schritte.append("ausblick_gesetzt")

    def sende_test_vergleich(self, preset_id: str, kanal: str) -> dict:
        if "sende_test" in self._st.fehler_bei:
            raise RuntimeError("Testversand abgelehnt (HTTP 500)")
        assert self._st.presets[preset_id]["uid"] == self._uid, "nur eigenes Abo"
        TelegramRecipient.for_user(self._uid, Settings(_env_file=None))  # blockt ohne Chat
        self._st.sprache_beim_versand[kanal] = _profil_lesen(self._uid).get("language")
        self._st.versand.append((self._uid, preset_id, kanal))
        if "ohne_mitschrift" in self._st.fehler_bei:
            return {"ok": True}
        self._st.mitschrift.append({
            "zeit": datetime.now(timezone.utc).isoformat(), "kanal": "telegram",
            "user_id": self._uid, "empfaenger": "*********123", "text": f"{NACHRICHT} [{self._uid}]"})
        return {"ok": True}

    def loesche_preset(self, preset_id: str) -> None:
        self._st.presets.pop(preset_id, None)
        self._st.geloeschte_presets.append(preset_id)

    def loesche_ort(self, ort_id: str) -> None:
        self._st.orte.get(self._uid, {}).pop(ort_id, None)


class _StagingOrte(_Staging):
    def __init__(self) -> None:
        super().__init__()
        self.chat_ids: list[str] = []
        self.telegram_bubbles = None
        self.orte: dict[str, dict] = {}
        self.presets: dict[str, dict] = {}
        self.geloeschte_presets: list[str] = []
        fremd = (datetime.now(timezone.utc) + timedelta(hours=1)).isoformat()
        self._fremd_telegram = {"zeit": fremd, "kanal": "telegram", "user_id": "u-fremd",
                                "empfaenger": "*********999", "text": FREMD_TEXT}

    def api(self):
        return _ApiOrte(self)

    def leser(self):
        basis = super().leser()
        return lambda: basis() + [self._fremd_telegram]


class _RunnerOrte(_Runner):
    """Wie ``_Runner``, dazu die Ortsnamen-Datei und das Preset der Konfig."""

    def __call__(self, argv):
        def wert(flag):
            return argv[argv.index(flag) + 1] if flag in argv else None

        orte = wert("--orte")
        from pathlib import Path

        self.orte = json.loads(Path(orte).read_text(encoding="utf-8")) if orte else None
        self.orte_modus = (Path(orte).stat().st_mode & 0o777) if orte else None
        self.preset = json.loads(Path(wert("--konfig")).read_text(encoding="utf-8"))
        self.orte_pfad = Path(orte) if orte else None
        return super().__call__(argv)


@pytest.fixture
def staging():
    return _StagingOrte()


def _lauf(staging, runner, lang="de", tag="t3574-aaaa", kanaele=("telegram",)):
    w = _werkzeug()
    return w.fuehre_lauf(list(kanaele), api=staging.api(), mitschrift_leser=staging.leser(),
                         validator_runner=runner, tag=tag, lang=lang, kontext="vergleich")


def test_ac11_lauf_besteht_und_raeumt_auf(staging):
    """AC-11: Wegwerf-Nutzer, drei Orte, Vergleich-Abo, Telegram verbunden, Testversand
    ``vergleich``, Validator mit ``--kontext vergleich``; danach nichts mehr uebrig."""
    runner = _RunnerOrte(0)
    assert _lauf(staging, runner) == 0
    assert [k for _, _, k in staging.versand] == ["telegram"]
    aufruf = runner.aufrufe[0]
    assert aufruf["kanal"] == "telegram" and aufruf["lang"] == "de"
    assert "--kontext" in aufruf["argv"] and aufruf["argv"][aufruf["argv"].index("--kontext") + 1] == "vergleich"
    assert staging.nutzer == {}, "Wegwerf-Nutzer muss geloescht sein"
    assert staging.presets == {} and staging.geloeschte_presets == ["preset-1"]
    assert all(not orte for orte in staging.orte.values()), "Orte muessen geloescht sein"
    assert not aufruf["konfig_pfad"].exists() and not runner.orte_pfad.exists(), "private Dateien weg"


def test_ac11_validator_bekommt_preset_ortsnamen_und_nur_eigenen_text(staging):
    """AC-11 / Mandantentrennung: Text des eigenen Nutzers, gespeichertes Preset (mit
    Ausblick fuer beide Briefings), Ortsnamen der drei Wegwerf-Orte; nie der Eintrag
    des fremden, juengeren Nutzers."""
    runner = _RunnerOrte(0)
    _lauf(staging, runner)
    aufruf = runner.aufrufe[0]
    assert aufruf["text"] == f"{NACHRICHT} [u-kanal-1]", aufruf["text"]
    assert FREMD_TEXT not in aufruf["text"] and "u-fremd" not in " ".join(aufruf["argv"])
    assert runner.preset["id"] == "preset-1" and runner.preset["send_telegram"] is True
    assert runner.preset["display_config"]["placements"]["outlook_reports"] == ["morning", "evening"]
    assert runner.preset["display_config"]["placements"]["rows"] == [{"metric_id": "wind"}], "Merge, kein Replace"
    assert sorted(runner.orte.values()) == [f"GZK t3574-aaaa Ort {i}" for i in (1, 2, 3)]
    assert list(runner.orte) == runner.preset["location_ids"]
    for modus in (aufruf["konfig_modus"], aufruf["text_modus"], runner.orte_modus):
        assert modus == 0o600, oct(modus)


def test_ac11_telegram_wird_vor_dem_versand_verbunden(staging):
    w = _werkzeug()
    assert _lauf(staging, _RunnerOrte(0), tag="t3574-chat") == 0
    assert staging.schritte == ["telegram_verbunden", "ausblick_gesetzt"]
    assert staging.chat_ids == [w.test_chat_id("t3574-chat")]


@pytest.mark.parametrize("lang", ["de", "en"])
def test_ac11_konto_sprache_geht_an_den_validator(staging, lang):
    runner = _RunnerOrte(0)
    assert _lauf(staging, runner, lang=lang) == 0
    assert runner.aufrufe[0]["lang"] == lang
    assert staging.sprache_beim_versand["telegram"] == lang


def test_ac11_validator_befund_ist_exit_1_und_raeumt_trotzdem_auf(staging):
    assert _lauf(staging, _RunnerOrte(1)) == 1
    assert staging.nutzer == {} and staging.presets == {}


def test_ac11_testversand_abgelehnt_ist_exit_1_und_raeumt_auf(staging):
    staging.fehler_bei.add("sende_test")
    runner = _RunnerOrte(0)
    assert _lauf(staging, runner) == 1
    assert runner.aufrufe == []
    assert staging.nutzer == {} and staging.presets == {}


def test_ac11_kein_mitschrift_eintrag_ist_nie_bestanden(staging, capsys):
    staging.fehler_bei.add("ohne_mitschrift")
    runner = _RunnerOrte(0)
    assert _lauf(staging, runner) == 1
    assert runner.aufrufe == [] and "kein Mitschrift-Eintrag" in capsys.readouterr().err


def test_ac11_abo_nicht_anlegbar_ist_exit_2_und_orte_werden_aufgeraeumt(staging):
    staging.fehler_bei.add("lege_preset_an")
    assert _lauf(staging, _RunnerOrte(0)) == 2
    assert staging.nutzer == {} and all(not o for o in staging.orte.values())


def test_ac11_bleibt_der_nutzer_stehen_ist_exit_2_mit_kennung(staging, capsys):
    staging.fehler_bei.add("loesche_nutzer")
    assert _lauf(staging, _RunnerOrte(0)) == 2
    assert "u-kanal-1" in capsys.readouterr().err


def test_ac11_kommandozeile_vergleich_nur_mit_telegram_rich():
    """AC-11: ``--kontext vergleich`` ohne ``--kanal telegram`` bzw. mit Kurzstil ist ein
    Argumentfehler (Exit 2, vor jedem Zugriff)."""
    w = _werkzeug()
    assert w.main(["--kontext", "vergleich"]) == 2
    assert w.main(["--kontext", "vergleich", "--kanal", "sms"]) == 2
    assert w.main(["--kontext", "vergleich", "--kanal", "telegram", "--stil", "kurzform"]) == 2
    assert w._argumente(["--kanal", "telegram", "--kontext", "vergleich"]).kontext == "vergleich"
    assert w._argumente([]).kontext == "route"


def test_ac11_trip_pfad_bleibt_unveraendert(staging):
    """AC-11: ohne ``kontext`` laeuft der Trip-Pfad wie in S3 (Trip statt Abo, kein
    ``--kontext`` im Validator-Aufruf)."""
    w = _werkzeug()
    runner = _RunnerOrte(0)
    code = w.fuehre_lauf(["telegram"], api=staging.api(), mitschrift_leser=staging.leser(),
                         validator_runner=runner, tag="t3574-trip", lang="de")
    assert code == 0 and staging.presets == {}
    assert "--kontext" not in runner.aufrufe[0]["argv"]


def _echte_api(aufrufe: list, antworten: dict | None = None):
    """Die echte ``KanalApi`` mit aufgezeichnetem HTTP-Rand (Transport)."""
    w = _werkzeug()

    def transport(methode, url, headers, body):
        aufrufe.append((methode, url, body))
        return 200, (antworten or {}).get(methode, {"ok": True})

    api = w._kanal_api_klasse()("https://staging.invalid", "", "geheim", transport,
                                intern_url="http://localhost:8091")
    api._username = "u-echt"
    return api


def test_ac11_echte_api_loest_kind_vergleich_mit_kanal_telegram_aus():
    """AC-11: der echte HTTP-Rand: ``POST /api/briefings/{id}/send?kind=vergleich&channel=telegram``."""
    aufrufe: list = []
    _echte_api(aufrufe).sende_test_vergleich("preset-1", "telegram")
    assert aufrufe == [("POST", "https://staging.invalid/api/briefings/preset-1/send"
                               "?kind=vergleich&channel=telegram", None)], aufrufe


def test_ac11_echte_api_orte_abo_und_tabelle_ueber_die_go_routen():
    """AC-11: Orte und Abo ueber ``/api/locations`` und ``/api/compare/presets``, die Tabelle
    ueber ``PUT /api/briefings/{id}/placements?kind=vergleich``, Loeschen ueber die Sammlungen."""
    aufrufe: list = []
    api = _echte_api(aufrufe, {"POST": {"id": "p-1"}, "GET": {"id": "p-1", "name": "x"}})
    assert api.lege_ort_an({"id": "o-1", "name": "Ort", "lat": 47.0, "lon": 11.0}) == "o-1"
    assert api.lege_preset_an({"name": "x"}) == "p-1"
    assert api.lies_preset("p-1")["id"] == "p-1"
    api.setze_placements_vergleich("p-1", {"version": 1, "rows": []})
    api.loesche_preset("p-1")
    api.loesche_ort("o-1")
    assert [(m, u.replace("https://staging.invalid", "")) for m, u, _b in aufrufe] == [
        ("POST", "/api/locations"), ("POST", "/api/compare/presets"),
        ("GET", "/api/compare/presets/p-1"),
        ("PUT", "/api/briefings/p-1/placements?kind=vergleich"),
        ("DELETE", "/api/compare/presets/p-1"), ("DELETE", "/api/locations/o-1")], aufrufe
    assert aufrufe[3][2] == {"version": 1, "rows": []}


def test_ac11_echte_api_verweigert_testversand_ohne_wegwerf_nutzer():
    api = _echte_api([])
    api._username = "default"
    with pytest.raises(RuntimeError, match="Wegwerf-Nutzer"):
        api.sende_test_vergleich("preset-1", "telegram")


def _env_ohne_live_schluessel(tmp_path, monkeypatch):
    import os

    w = _werkzeug()
    pw = w._lade_modul("_gz_staging_befehl_pruefen", "staging_befehl_pruefen.py")
    env_datei = tmp_path / "staging.env"
    env_datei.write_text("GZ_AUTH_USER=helfer\nGZ_AUTH_PASS=pw\nGZ_CORE_SHARED_SECRET=geheim\n"
                         "GZ_STAGING_BASE_URL=https://staging.invalid\n")
    monkeypatch.setattr(pw, "STAGING_ENV", env_datei)
    for key in [k for k in list(os.environ) if k.startswith("GZ_")]:
        monkeypatch.delenv(key, raising=False)
    return w


def test_ac11_main_reicht_kontext_und_kanal_an_den_lauf(tmp_path, monkeypatch):
    """AC-11: ``main`` ruft den Lauf mit ``kontext="vergleich"`` und dem Kanal telegram; ohne
    ``--kontext`` bleibt es ``route``. (Aufruf des Laufs aufgezeichnet, kein Netz.)"""
    w = _env_ohne_live_schluessel(tmp_path, monkeypatch)
    gesehen: list[dict] = []

    def lauf(kanaele, **kw):
        gesehen.append({"kanaele": kanaele, "kontext": kw.get("kontext"), "stil": kw.get("stil"),
                        "lang": kw.get("lang")})
        return 0

    monkeypatch.setattr(w, "fuehre_lauf", lauf)
    assert w.main(["--kanal", "telegram", "--kontext", "vergleich", "--lang", "en"]) == 0
    assert w.main(["--kanal", "telegram"]) == 0
    assert gesehen == [
        {"kanaele": ["telegram"], "kontext": "vergleich", "stil": "rich", "lang": "en"},
        {"kanaele": ["telegram"], "kontext": "route", "stil": "rich", "lang": "de"}]


@pytest.mark.parametrize("argv", [["--kontext", "vergleich"],
                                  ["--kontext", "vergleich", "--kanal", "sms"],
                                  ["--kontext", "vergleich", "--kanal", "alle"],
                                  ["--kontext", "vergleich", "--kanal", "telegram", "--stil", "kurzform"]])
def test_ac11_main_lehnt_vergleich_ausser_telegram_rich_vor_jedem_zugriff_ab(tmp_path, monkeypatch, argv):
    """AC-11: ``--kontext vergleich`` ausser mit ``--kanal telegram`` im Stil ``rich`` ist ein
    Argumentfehler: Exit 2, der Lauf wird nie gestartet."""
    w = _env_ohne_live_schluessel(tmp_path, monkeypatch)
    gesehen: list = []
    monkeypatch.setattr(w, "fuehre_lauf", lambda *a, **k: gesehen.append(k) or 0)
    assert w.main(argv) == 2
    assert gesehen == []
