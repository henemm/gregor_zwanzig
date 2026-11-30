"""#3572 (S2 von Epic #3090): Werkzeug ``staging_kanal_pruefen.py`` mit Orts-Vergleich, ohne Netz.

SPEC: docs/specs/modules/feat_3572_kanal_pruefung_vergleich.md (AC-14; der
Live-Lauf gegen Staging gehoert in /e2e-verify)

Pruefling: ``.claude/tools/staging_kanal_pruefen.py`` (Lader und Ersatz-Staging
aus ``tests/tdd/test_3571_staging_kanal_pruefen.py`` wiederverwendet). Die
Raender ``api``, ``mitschrift_leser`` und ``validator_runner`` sind echte
Klassen/Funktionen im Prozess (Test-Doubles fuer das Netz), kein Mock()/patch().

Angenommener Schnittstellen-Vertrag (vom Developer so umzusetzen)
-----------------------------------------------------------------
    fuehre_lauf(kanaele, *, api, mitschrift_leser, validator_runner, tag,
                lang="de", heute=None, kontext="beide") -> int

* ``kontext`` in ``{"trip", "orte", "beide"}``, Standard ``beide``; CLI
  ``--kontext trip|orte|beide`` (Standard ``beide``), unbekannt -> Exit 2.
* EIN Wegwerf-Nutzer fuer Trip und Orte (``api.registriere`` genau einmal).
* Orte-Raender (Namen wie ``MailApi`` aus ``staging_mail_pruefen.py``):
  ``lege_ort_an(ort) -> ort_id``, ``lege_preset_an(preset) -> preset_id``,
  ``lies_objekt("compare", preset_id) -> dict`` (gespeichertes Preset),
  ``loesche_ort(id)``, ``loesche_preset(id)``.
* Testversand ``sende_test(objekt_id, kanal, kind="route"|"vergleich")``;
  am HTTP-Rand ``POST /api/briefings/{id}/send?kind=vergleich&channel=<kanal>``.
* Orte-Laeufe: ein Preset mit 3 Orten und eines mit 8 Orten; je Preset und
  Kanal Testversand ``kind=vergleich`` und Validator-Aufruf mit
  ``--kontext orte``, ``--konfig`` = gespeichertes Preset (privat 0600); die
  Premium-SMS bekommt den SMS-Text DESSELBEN Presets als ``--sms-text-datei``.
* Im ``finally``: Orte, Presets, Trip, Nutzer und private Dateien weg, auch
  bei Fehler in jedem Schritt.
* Warn-Regeln, die im Live-Text nicht vorkommen (kein ``!``-Block, kein
  ``X?``), stehen in der Ausgabe als "nicht vorgekommen", nie als bestanden.
"""
from __future__ import annotations

import json
import os
import stat
import tempfile
from datetime import datetime, timezone
from pathlib import Path

import pytest

from app.config import Settings
from output.channels.recipient import PremiumSmsRecipient, SmsRecipient
from tests.tdd.test_3571_staging_kanal_pruefen import FREMD_TEXT, _Api, _Runner, _Staging, _werkzeug


class _OrteStaging(_Staging):
    """Ersatz-Staging S1 plus Orte, Compare-Presets und Testversand ``kind=vergleich``."""

    def __init__(self) -> None:
        super().__init__()
        self.orte: dict[str, dict] = {}          # id -> Ort (mit Eigentuemer)
        self.presets: dict[str, dict] = {}       # id -> Preset (mit Eigentuemer)
        self.angelegte_presets: list[dict] = []  # Verlauf (auch geloeschte)
        self.registrierungen: list[str] = []
        self.versand_kind: list[tuple[str, str, str]] = []   # (kind, objekt_id, kanal)
        self.aufrufe: dict[str, int] = {}
        self.warnung_im_text = False

    def api(self):
        return _OrteApi(self)


class _OrteApi(_Api):
    def _zaehle(self, schritt: str) -> int:
        self._st.aufrufe[schritt] = self._st.aufrufe.get(schritt, 0) + 1
        return self._st.aufrufe[schritt]

    def registriere(self, email_adresse: str) -> str:
        uid = super().registriere(email_adresse)
        self._st.registrierungen.append(uid)
        return uid

    def lege_trip_an(self, trip: dict) -> None:
        if "lege_trip_an" in self._st.fehler_bei:
            raise RuntimeError("Trip-Anlage abgelehnt (HTTP 500)")
        super().lege_trip_an(trip)

    def lege_ort_an(self, ort: dict) -> str:
        # Fehler erst beim ZWEITEN Ort: der erste steht schon und muss weg.
        if self._zaehle("lege_ort_an") >= 2 and "lege_ort_an" in self._st.fehler_bei:
            raise RuntimeError("Ort-Anlage abgelehnt (HTTP 500)")
        self._st.orte[ort["id"]] = {**ort, "_eigentuemer": self._uid}
        return ort["id"]

    def lege_preset_an(self, preset: dict) -> str:
        # Fehler erst beim ZWEITEN Preset: das erste samt Orten steht schon.
        if self._zaehle("lege_preset_an") >= 2 and "lege_preset_an" in self._st.fehler_bei:
            raise RuntimeError("Preset-Anlage abgelehnt (HTTP 500)")
        for oid in preset.get("location_ids") or []:
            assert self._st.orte.get(oid, {}).get("_eigentuemer") == self._uid, (
                f"Preset verweist auf fremden/fehlenden Ort {oid}")
        pid = f"p-{len(self._st.angelegte_presets) + 1}"
        gespeichert = {**preset, "id": pid, "_eigentuemer": self._uid,
                       "display_config": {"placements": {"version": 1, "rows": []}}}
        self._st.presets[pid] = gespeichert
        self._st.angelegte_presets.append(gespeichert)
        return pid

    def lies_objekt(self, pfad: str, objekt_id: str) -> dict:
        if "lies_objekt" in self._st.fehler_bei:
            raise RuntimeError("GET ohne Objekt")
        if pfad == "trip":
            return self.hole_trip(objekt_id)
        preset = self._st.presets[objekt_id]
        assert preset["_eigentuemer"] == self._uid, "nur eigenes Preset"
        return {k: v for k, v in preset.items() if k != "_eigentuemer"}

    def loesche_ort(self, ort_id: str) -> None:
        self._st.orte.pop(ort_id, None)

    def loesche_preset(self, preset_id: str) -> None:
        if "loesche_preset" in self._st.fehler_bei:
            raise RuntimeError("Preset-Loeschen abgelehnt (HTTP 500)")
        self._st.presets.pop(preset_id, None)

    def sende_test(self, objekt_id: str, kanal: str, kind: str = "route") -> dict:
        if kind == "route":
            self._st.versand_kind.append(("route", objekt_id, kanal))
            return super().sende_test(objekt_id, kanal)
        assert kind == "vergleich", kind
        if "sende_test_vergleich" in self._st.fehler_bei:
            raise RuntimeError("Testversand abgelehnt (HTTP 500)")
        preset = self._st.presets[objekt_id]
        assert preset["_eigentuemer"] == self._uid, "nur eigenes Preset"
        settings = Settings(_env_file=None)
        (SmsRecipient.for_user(self._uid, settings) if kanal == "sms"
         else PremiumSmsRecipient.for_user(self._uid, settings))
        self._st.versand_kind.append(("vergleich", objekt_id, kanal))
        warn = " !TS:H@14" if self._st.warnung_im_text else ""
        self._st.mitschrift.append({
            "zeit": datetime.now(timezone.utc).isoformat(), "kanal": kanal,
            "user_id": self._uid, "empfaenger": "*********123",
            "text": f"O1 D-2/3 W-{warn} O2 D-1/4 W- [{self._uid}:{kanal}:{objekt_id}]"})
        return {"ok": True}


class _OrteRunner(_Runner):
    """Validator-Ersatz: haelt zusaetzlich ``--kontext``, die Konfig und den Bezugstext fest."""

    def __init__(self, code: int = 0, wirft: bool = False) -> None:
        super().__init__(code)
        self.wirft = wirft

    def __call__(self, argv: list[str]) -> int:
        code = super().__call__(argv)
        eintrag = self.aufrufe[-1]
        eintrag["kontext"] = argv[argv.index("--kontext") + 1] if "--kontext" in argv else None
        eintrag["konfig"] = json.loads(eintrag["konfig_pfad"].read_text(encoding="utf-8"))
        if "--sms-text-datei" in argv:
            eintrag["bezug"] = Path(argv[argv.index("--sms-text-datei") + 1]).read_text(
                encoding="utf-8")
        if self.wirft:
            raise RuntimeError("Validator-Unterprozess abgestuerzt")
        return code


@pytest.fixture
def staging():
    return _OrteStaging()


@pytest.fixture
def privat_tmp(tmp_path, monkeypatch):
    """Private Arbeitsordner des Werkzeugs (``tempfile.mkdtemp``) landen hier."""
    ordner = tmp_path / "tmp"
    ordner.mkdir()
    monkeypatch.setattr(tempfile, "tempdir", str(ordner))
    return ordner


def _lauf(staging, runner, *, kontext: str | None = None, kanaele=("sms", "premium_sms"),
          lang="de", tag="t3572-aaaa"):
    w = _werkzeug()
    extra = {} if kontext is None else {"kontext": kontext}
    return w.fuehre_lauf(list(kanaele), api=staging.api(), mitschrift_leser=staging.leser(),
                         validator_runner=runner, tag=tag, lang=lang, **extra)


def _orte_aufrufe(runner) -> list[dict]:
    return [a for a in runner.aufrufe if a["kontext"] == "orte"]


def _alles_aufgeraeumt(staging, privat_tmp) -> None:
    assert staging.nutzer == {}, "Wegwerf-Nutzer muss geloescht sein"
    assert staging.orte == {}, f"Orte uebrig: {list(staging.orte)}"
    assert staging.presets == {}, f"Presets uebrig: {list(staging.presets)}"
    assert list(privat_tmp.iterdir()) == [], f"private Dateien uebrig: {list(privat_tmp.iterdir())}"


# ═══════════════════ AC-14: Standard beide, ein Nutzer ═════════════════════════


def test_ac14_standard_beide_ein_nutzer_trip_und_orte_3_und_8(staging, privat_tmp):
    """Ohne Angabe gilt ``beide``: EIN Wegwerf-Nutzer, Trip-Lauf (``kind=route``)
    und Orte-Laeufe mit 3 und 8 Orten (``kind=vergleich``), je SMS und Premium."""
    runner = _OrteRunner(0)
    assert _lauf(staging, runner) == 0
    assert len(staging.registrierungen) == 1, staging.registrierungen
    assert sorted(len(p["location_ids"]) for p in staging.angelegte_presets) == [3, 8]
    route = [(k, kanal) for k, _o, kanal in staging.versand_kind if k == "route"]
    assert route == [("route", "sms"), ("route", "premium_sms")], staging.versand_kind
    vergleich = sorted((o, kanal) for k, o, kanal in staging.versand_kind if k == "vergleich")
    pids = sorted(p["id"] for p in staging.angelegte_presets)
    assert vergleich == sorted((p, k) for p in pids for k in ("sms", "premium_sms")), vergleich
    _alles_aufgeraeumt(staging, privat_tmp)


def test_ac14_orte_validator_mit_kontext_orte_und_gespeichertem_preset(staging, privat_tmp):
    runner = _OrteRunner(0)
    assert _lauf(staging, runner, kontext="orte") == 0
    orte = _orte_aufrufe(runner)
    assert sorted((a["konfig"]["id"], a["kanal"]) for a in orte) == sorted(
        (p["id"], k) for p in staging.angelegte_presets for k in ("sms", "premium_sms")), orte
    for a in orte:
        # gespeichertes Preset (vom Server gelesen), Text des eigenen Nutzers zu DIESEM Preset
        assert len(a["konfig"]["location_ids"]) in (3, 8), a["konfig"]
        assert a["text"].endswith(f":{a['kanal']}:{a['konfig']['id']}]"), a["text"]
        assert FREMD_TEXT not in a["text"]
        assert a["konfig_modus"] == 0o600 and a["text_modus"] == 0o600
        assert not a["konfig_pfad"].exists(), "private Konfig muss im finally weg sein"
    _alles_aufgeraeumt(staging, privat_tmp)


def test_ac14_premium_orte_bekommt_sms_text_desselben_presets(staging, privat_tmp):
    runner = _OrteRunner(0)
    assert _lauf(staging, runner, kontext="orte") == 0
    premium = [a for a in _orte_aufrufe(runner) if a["kanal"] == "premium_sms"]
    assert len(premium) == 2, premium
    for a in premium:
        assert a["bezug"].endswith(f":sms:{a['konfig']['id']}]"), (a["konfig"]["id"], a["bezug"])


def test_ac14_kontext_orte_legt_keinen_trip_an(staging, privat_tmp):
    runner = _OrteRunner(0)
    assert _lauf(staging, runner, kontext="orte") == 0
    assert [k for k, _o, _c in staging.versand_kind] and all(
        k == "vergleich" for k, _o, _c in staging.versand_kind), staging.versand_kind
    assert staging.geloeschte_trips == []
    assert {a["kontext"] for a in runner.aufrufe} == {"orte"}
    _alles_aufgeraeumt(staging, privat_tmp)


def test_ac14_kontext_trip_legt_keine_orte_an(staging, privat_tmp):
    runner = _OrteRunner(0)
    assert _lauf(staging, runner, kontext="trip") == 0
    assert staging.angelegte_presets == [] and staging.aufrufe.get("lege_ort_an") is None
    assert [k for k, _o, _c in staging.versand_kind] == ["route", "route"]
    assert all(a["kontext"] in (None, "trip") for a in runner.aufrufe), runner.aufrufe
    _alles_aufgeraeumt(staging, privat_tmp)


def test_ac14_validator_befund_orte_ist_exit_1_und_raeumt_auf(staging, privat_tmp):
    assert _lauf(staging, _OrteRunner(1), kontext="orte") == 1
    _alles_aufgeraeumt(staging, privat_tmp)


# ═══════════════════ AC-14: Aufraeumen bei Fehler in jedem Schritt ═════════════


@pytest.mark.parametrize("schritt", [
    "lege_trip_an", "lege_ort_an", "lege_preset_an", "lies_objekt", "sende_test_vergleich",
    "mitschrift", "validator",
])
def test_ac14_fehler_in_jedem_schritt_raeumt_alles_auf(staging, privat_tmp, schritt):
    """Erzwungener Fehler -> nie Exit 0; Orte, Presets, Trip, Nutzer und private
    Dateien sind danach weg (auch Objekte, die vor dem Fehler angelegt wurden)."""
    runner = _OrteRunner(0, wirft=schritt == "validator")
    leser = staging.leser()
    if schritt == "mitschrift":
        def leser():
            raise RuntimeError("sudo cat -> Exit 1")
    else:
        staging.fehler_bei.add(schritt)
    w = _werkzeug()
    kontext = "beide" if schritt == "lege_trip_an" else "orte"
    lauf = w.fuehre_lauf  # Signatur mit ``kontext`` ist Teil des Vertrags (kein TypeError)
    try:
        rc = lauf(["sms", "premium_sms"], api=staging.api(), mitschrift_leser=leser,
                  validator_runner=runner, tag=f"t3572-{schritt}", kontext=kontext)
    except TypeError:
        raise
    except Exception:  # noqa: BLE001 -- auch ein durchgereichter Fehler ist "nie bestanden"
        rc = None
    assert rc != 0, f"Fehler in {schritt} darf nie Exit 0 ergeben"
    # Vorbedingung: der Lauf kam bis zum erzwungenen Fehler (sonst prueft der Test nichts).
    assert len(staging.registrierungen) == 1, staging.registrierungen
    erreicht = {
        "lege_trip_an": True,
        "lege_ort_an": staging.aufrufe.get("lege_ort_an", 0) >= 2,
        "lege_preset_an": staging.aufrufe.get("lege_preset_an", 0) >= 2,
        "lies_objekt": bool(staging.angelegte_presets),
        "sende_test_vergleich": bool(staging.angelegte_presets),
        "mitschrift": any(k == "vergleich" for k, _o, _c in staging.versand_kind),
        "validator": bool(runner.aufrufe),
    }[schritt]
    assert erreicht, f"Vorbedingung: Schritt {schritt} wurde nicht erreicht"
    _alles_aufgeraeumt(staging, privat_tmp)


def test_ac14_preset_nicht_loeschbar_meldet_und_loescht_rest(staging, privat_tmp, capsys):
    """Scheitert das Loeschen eines Presets, werden Orte und Nutzer trotzdem
    entfernt, und der Lauf endet mit Exit 2 (Aufraeumfehler gewinnt)."""
    staging.fehler_bei.add("loesche_preset")
    rc = _lauf(staging, _OrteRunner(0), kontext="orte")
    assert rc == 2, rc
    assert staging.nutzer == {} and staging.orte == {}
    assert staging.presets, "Vorbedingung: Preset blieb stehen"
    assert any(pid in capsys.readouterr().err for pid in staging.presets)


# ═══════════════════ AC-14: "nicht vorgekommen", nie bestanden ═════════════════


def test_ac14_nicht_vorgekommene_warnregeln_werden_ausgewiesen(staging, privat_tmp, capsys):
    """Live-Texte ohne ``!``-Block und ohne ``X?``: die Warn-Regeln erscheinen
    als "nicht vorgekommen", in keiner solchen Zeile steht PASS/bestanden; der
    Lauf selbst besteht (Exit 0)."""
    assert _lauf(staging, _OrteRunner(0), kontext="orte") == 0
    aus = capsys.readouterr()
    zeilen = [z for z in (aus.out + aus.err).splitlines() if "nicht vorgekommen" in z]
    assert zeilen, aus.out + aus.err
    for z in zeilen:
        assert "PASS" not in z and "bestanden" not in z.lower(), z


def test_ac14_vorgekommene_warnung_wird_nicht_als_nicht_vorgekommen_gefuehrt(staging, privat_tmp,
                                                                             capsys):
    """Gegenprobe: traegt der Live-Text einen ``!``-Block, steht die amtliche
    Warnung nicht unter "nicht vorgekommen"."""
    staging.warnung_im_text = True
    assert _lauf(staging, _OrteRunner(0), kontext="orte") == 0
    aus = capsys.readouterr()
    zeilen = [z for z in (aus.out + aus.err).splitlines() if "nicht vorgekommen" in z]
    assert not any("Warnung" in z or "!" in z for z in zeilen), zeilen


# ═══════════════════ Echte Raender: HTTP und CLI ═══════════════════════════════


def test_ac14_echte_api_loest_kind_vergleich_mit_kanal_aus():
    w = _werkzeug()
    aufrufe: list[tuple] = []

    def transport(methode, url, headers, body):
        aufrufe.append((methode, url))
        return 200, {"ok": True}

    api = w._kanal_api_klasse()("https://staging.invalid", "", "geheim", transport,
                                intern_url="http://localhost:8091")
    api._username = "u-echt"
    api.sende_test("p-1", "sms", kind="vergleich")
    api.sende_test("gzk-x-trip", "premium_sms")
    assert aufrufe == [
        ("POST", "https://staging.invalid/api/briefings/p-1/send?kind=vergleich&channel=sms"),
        ("POST", "https://staging.invalid/api/briefings/gzk-x-trip/send"
                 "?kind=route&channel=premium_sms"),
    ], aufrufe


def test_ac14_echte_api_kennt_orte_und_preset_raender():
    """Anlegen, Lesen und Loeschen von Orten und Presets am HTTP-Rand (Routen
    wie ``staging_mail_pruefen.MailApi``)."""
    w = _werkzeug()
    aufrufe: list[tuple] = []

    def transport(methode, url, headers, body):
        aufrufe.append((methode, url.replace("https://staging.invalid", "")))
        if methode == "POST" and url.endswith("/api/compare/presets"):
            return 200, {"id": "p-9"}
        if methode == "GET":
            return 200, {"id": "p-9", "location_ids": ["o-1"]}
        return 200, {}

    api = w._kanal_api_klasse()("https://staging.invalid", "", "geheim", transport,
                                intern_url="http://localhost:8091")
    api._username = "u-echt"
    assert api.lege_ort_an({"id": "o-1", "name": "Ort", "lat": 47.2, "lon": 11.4}) == "o-1"
    assert api.lege_preset_an({"name": "V", "location_ids": ["o-1"]}) == "p-9"
    assert api.lies_objekt("compare", "p-9")["id"] == "p-9"
    api.loesche_preset("p-9")
    api.loesche_ort("o-1")
    assert aufrufe == [
        ("POST", "/api/locations"), ("POST", "/api/compare/presets"),
        ("GET", "/api/compare/presets/p-9"), ("DELETE", "/api/compare/presets/p-9"),
        ("DELETE", "/api/locations/o-1"),
    ], aufrufe


@pytest.mark.parametrize("argv,erwartet", [
    ([], "beide"), (["--kontext", "orte"], "orte"), (["--kontext", "trip"], "trip"),
    (["--kontext", "beide"], "beide"),
])
def test_ac14_cli_kontext_standard_beide(argv, erwartet):
    assert _werkzeug()._argumente(argv).kontext == erwartet


def test_ac14_cli_unbekannter_kontext_ist_exit_2():
    w = _werkzeug()
    assert w._argumente(["--kontext", "orte"]).kontext == "orte", "Gegenprobe: gueltiger Wert"
    assert w.main(["--kontext", "quatsch"]) == 2


def test_ac14_private_dateien_der_orte_laeufe_sind_0600(staging, privat_tmp):
    runner = _OrteRunner(0)
    assert _lauf(staging, runner) == 0
    assert _orte_aufrufe(runner), "Vorbedingung: Orte-Laeufe"
    for a in runner.aufrufe:
        assert stat.S_IMODE(a["konfig_modus"]) == 0o600, oct(a["konfig_modus"])


# ═══════════════════ Fix-Loop 1 (Adversary F006): Kurzkanaele am Wegwerf-Preset ═══


def test_ac14_wegwerf_preset_sendet_nur_kurzkanaele():
    """AC-14 (F006): das Preset schaltet E-Mail aus, SMS und Premium-SMS an."""
    preset = _werkzeug().baue_preset("t3572-aaaa", ["o1", "o2", "o3"])
    assert (preset["send_email"], preset["send_sms"], preset["send_premium_sms"]) == (
        False, True, True), preset
    assert preset["location_ids"] == ["o1", "o2", "o3"], preset


def test_ac14_angelegte_presets_tragen_die_kurzkanaele(staging, privat_tmp):
    """AC-14 (F006) dort, wo es wirkt: genau so beim Server angelegt (3 und 8 Orte)."""
    assert _lauf(staging, _OrteRunner(0), kontext="orte") == 0
    kanaele = [(p["send_email"], p["send_sms"], p["send_premium_sms"])
               for p in staging.angelegte_presets]
    assert kanaele == [(False, True, True)] * 2, staging.angelegte_presets


# ═══════════ Integration mit #3573 (F008, F009): Telegram bleibt Trip-only ═══════════


def _tg_staging():
    """Ersatz-Staging mit Orten UND Telegram (#3573-Ersatz) -- echte Klassen, kein Mock."""
    from tests.tdd.test_3573_staging_kanal_pruefen import _Api3573, _Staging3573

    class _OrteTgApi(_OrteApi, _Api3573):
        pass

    class _OrteTgStaging(_OrteStaging, _Staging3573):
        def api(self):
            return _OrteTgApi(self)

    return _OrteTgStaging()


def test_f008_orte_lauf_nur_telegram_weist_auf_s4_hin_ohne_orte_anzulegen(privat_tmp, capsys):
    """F008: Telegram der Orts-Vergleiche folgt mit S4 (#3574). Der Orte-Lauf mit
    nur Telegram legt nichts an, ruft keinen Validator, meldet den Hinweis, Exit 0."""
    staging, runner = _tg_staging(), _OrteRunner(0)
    assert _lauf(staging, runner, kontext="orte", kanaele=("telegram",)) == 0
    ausgabe = capsys.readouterr().out
    assert "HINWEIS" in ausgabe and "#3574" in ausgabe, ausgabe
    assert staging.aufrufe.get("lege_ort_an", 0) == 0 and staging.angelegte_presets == [], (
        staging.aufrufe, staging.angelegte_presets)
    assert runner.aufrufe == [], [a["kanal"] for a in runner.aufrufe]
    assert staging.versand_kind == [], staging.versand_kind
    _alles_aufgeraeumt(staging, privat_tmp)


def test_f008_gemischt_beide_telegram_nur_im_trip_lauf(privat_tmp):
    """F008: ``sms`` + ``telegram`` mit ``beide``: ein Wegwerf-Nutzer; im Orte-Lauf nur
    SMS (je Vergleich), Telegram wird genau einmal im Trip-Lauf geprueft."""
    staging, runner = _tg_staging(), _OrteRunner(0)
    assert _lauf(staging, runner, kontext="beide", kanaele=("sms", "telegram")) == 0
    assert len(staging.registrierungen) == 1, staging.registrierungen
    orte = _orte_aufrufe(runner)
    assert [a["kanal"] for a in orte] == ["sms", "sms"], [a["kanal"] for a in orte]
    trip = [a["kanal"] for a in runner.aufrufe if a["kontext"] is None]
    assert trip == ["sms", "telegram"], trip
    assert sorted(k for kind, _o, k in staging.versand_kind if kind == "vergleich") == [
        "sms", "sms"], staging.versand_kind
    _alles_aufgeraeumt(staging, privat_tmp)


def _main_mit_ersatz(monkeypatch, tmp_path, staging, runner, kontext: str) -> int:
    """``main()`` mit den Ersatz-Raendern: Staging-API, Mitschrift-Leser und Validator
    sind die In-Prozess-Ersatzklassen dieser Tests (kein Netz, kein sudo, kein uv)."""
    w = _werkzeug()
    pw = w._lade_modul("_gz_staging_befehl_pruefen", "staging_befehl_pruefen.py")
    env_datei = tmp_path / "staging.env"
    env_datei.write_text("GZ_AUTH_USER=helfer\nGZ_AUTH_PASS=pw\nGZ_CORE_SHARED_SECRET=geheim\n"
                         "GZ_STAGING_BASE_URL=https://staging.invalid\n")
    monkeypatch.setattr(pw, "STAGING_ENV", env_datei)
    for key in [k for k in list(os.environ) if k.startswith("GZ_")]:
        monkeypatch.delenv(key, raising=False)
    api = staging.api()
    monkeypatch.setattr(w, "_kanal_api_klasse", lambda: (lambda *a, **k: api))
    monkeypatch.setattr(w, "mitschrift_leser_aus_env", lambda env: staging.leser())
    monkeypatch.setattr(w, "validator_runner_echt", runner)
    return w.main(["--kanal", "beide", "--kontext", kontext])


def test_f009_main_reicht_kontext_trip_durch(monkeypatch, tmp_path, staging, privat_tmp):
    runner = _OrteRunner(0)
    assert _main_mit_ersatz(monkeypatch, tmp_path, staging, runner, "trip") == 0
    assert staging.aufrufe.get("lege_ort_an", 0) == 0 and staging.angelegte_presets == []
    assert {kind for kind, _o, _k in staging.versand_kind} == {"route"}, staging.versand_kind
    assert _orte_aufrufe(runner) == [] and len(runner.aufrufe) == 2, runner.aufrufe
    _alles_aufgeraeumt(staging, privat_tmp)


def test_f009_main_reicht_kontext_orte_durch(monkeypatch, tmp_path, staging, privat_tmp):
    runner = _OrteRunner(0)
    assert _main_mit_ersatz(monkeypatch, tmp_path, staging, runner, "orte") == 0
    assert staging.geloeschte_trips == [], staging.geloeschte_trips
    assert {kind for kind, _o, _k in staging.versand_kind} == {"vergleich"}, staging.versand_kind
    assert len(_orte_aufrufe(runner)) == len(runner.aufrufe) == 4, runner.aufrufe
    _alles_aufgeraeumt(staging, privat_tmp)
