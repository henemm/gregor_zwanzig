"""#3574 (S4 von Epic #3090): Telegram im Orte-Lauf von ``staging_kanal_pruefen.py``, ohne Netz.

SPEC: docs/specs/modules/feat_3574_kanal_pruefung_s4_telegram_orte.md (AC-11; der
Live-Lauf gegen Staging gehoert in /e2e-verify und ist offen)

Schnittstellen-Vertrag, den diese Tests zu #3572 (Orte-Lauf) hinzufuegen
------------------------------------------------------------------------
* Der BESTEHENDE Orte-Lauf (``kontext`` ``orte``/``beide``; ein Wegwerf-Nutzer,
  8 Orte, zwei Orts-Vergleiche mit 3 und 8 Orten) prueft zusaetzlich Telegram,
  wenn ``telegram`` unter den Kanaelen ist. Kein zweiter Orte-Pfad.
* Je Orts-Vergleich: ``api.sende_test(preset_id, "telegram", kind="vergleich")``
  (am HTTP-Rand ``POST /api/briefings/{id}/send?kind=vergleich&channel=telegram``),
  danach ALLE Telegram-Eintraege DES Nutzers ab Ausloesezeit aus der Mitschrift (seit
  #3710 / ADR-0134: Kopf + je Ort eine Nachricht = eine Zustellung).
* Validator: ``--kanal telegram --kontext orte --konfig <gespeichertes Preset>
  --orte <Datei {id: Name}> --text-datei <Nachrichten, Trenner ---> --lang <Kontosprache>``;
  alle Dateien privat (0600) und im ``finally`` weg.
* Der Hinweis "Telegram der Orts-Vergleiche folgt mit S4" entfaellt.
* SMS/Premium-SMS der Orte (#3572) und der Trip-Lauf bleiben unveraendert.

Ersatz-Staging: echte Klassen im Prozess (kein Mock()); der Testversand laeuft durch
die ECHTE ``TelegramRecipient.for_user``-Fabrik (ohne verbundenen Chat blockt sie).
"""
from __future__ import annotations

import json
import stat
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from app.config import Settings
from output.channels.base import ChannelBlockedError
from output.channels.recipient import TelegramRecipient
from tests.tdd.test_3571_staging_kanal_pruefen import FREMD_TEXT, _profil_lesen, _werkzeug
from tests.tdd import test_3572_staging_kanal_pruefen_orte as _t3572
from tests.tdd.test_3572_staging_kanal_pruefen_orte import (
    _alles_aufgeraeumt, _OrteApi, _OrteRunner, _OrteStaging,
)

# Fixture aus #3572 weiterverwenden (Zuweisung statt Import: kein F811 an den Parametern).
privat_tmp = _t3572.privat_tmp
from tests.tdd.test_3573_staging_kanal_pruefen import _Api3573, _Staging3573


class _TgOrteApi(_OrteApi, _Api3573):
    """Orte-Ersatz (#3572) plus Telegram (#3573) und Testversand ``kind=vergleich``
    auf Telegram: Kopf + je Ort eine Nachricht je Orts-Vergleich in der Mitschrift
    (ADR-0134, #3710)."""

    def sende_test(self, objekt_id: str, kanal: str, kind: str = "route") -> dict:
        if kind != "vergleich" or kanal != "telegram":
            # MRO: _OrteApi (kind=vergleich SMS/Premium) -> _Api3573 (Trip-Telegram) -> _Api
            return super().sende_test(objekt_id, kanal, kind)
        if "sende_test_telegram_vergleich" in self._st.fehler_bei:
            raise RuntimeError("Testversand abgelehnt (HTTP 500)")
        preset = self._st.presets[objekt_id]
        assert preset["_eigentuemer"] == self._uid, "nur eigenes Preset"
        TelegramRecipient.for_user(self._uid, Settings(_env_file=None))  # blockt ohne Chat
        self._st.sprache_beim_versand[kanal] = _profil_lesen(self._uid).get("language")
        self._st.versand_kind.append(("vergleich", objekt_id, kanal))
        jetzt = datetime.now(timezone.utc)
        if "ohne_mitschrift" in self._st.fehler_bei:
            return {"ok": True}
        # aelterer eigener Eintrag (vor der Ausloesung) darf nie geprueft werden
        self._st.mitschrift.append({
            "zeit": (jetzt - timedelta(hours=2)).isoformat(), "kanal": "telegram",
            "user_id": self._uid, "empfaenger": "*********123", "text": "ALT [veraltet]"})
        if (preset.get("display_config") or {}).get("telegram_style") == "kurzform":
            # #3758: Kurzform = EINE mehrzeilige Nachricht (je Ort ein Block).
            self._st.mitschrift.append({
                "zeit": jetzt.isoformat(), "kanal": "telegram", "user_id": self._uid,
                "empfaenger": "*********123",
                "text": f"Ort 1\nW26@14\n\nOrt 2\nW30@15 [{self._uid}:telegram:{objekt_id}]"})
            return {"ok": True}
        # ADR-0134 (#3710): Kopf-Nachricht + je Ort eine Nachricht, je ein Eintrag.
        # Gleiche Zeit: die Zeitfolge ist stabil (Dateifolge), kein Eintrag in der Zukunft.
        for text in ["<b>Test</b> · Morgen-Briefing · 30.11.2026\n1 Ort: Ort 1",
                     f"<b>📍 Ort 1</b>\nWind 26 km/h [{self._uid}:telegram:{objekt_id}]"]:
            self._st.mitschrift.append({
                "zeit": jetzt.isoformat(), "kanal": "telegram",
                "user_id": self._uid, "empfaenger": "*********123", "text": text})
        return {"ok": True}


    def setze_telegram_stil(self, preset_id: str, stil: str) -> None:
        """Wie ``PUT /api/compare/presets/{id}`` mit ``{"display_config": {"telegram_style": …}}``:
        die Go-API mergt display_config eine Ebene tief (mergeBriefingPatch), die
        Tabelle der Erstanlage bleibt erhalten."""
        preset = self._st.presets[preset_id]
        assert preset["_eigentuemer"] == self._uid, "nur eigenes Preset"
        preset["display_config"] = {**(preset.get("display_config") or {}),
                                    "telegram_style": stil}
        self._st.stil_gesetzt.append((preset_id, stil))


class _TgOrteStaging(_OrteStaging, _Staging3573):
    def __init__(self) -> None:
        _Staging3573.__init__(self)
        _OrteStaging.__init__(self)
        self.stil_gesetzt: list[tuple[str, str]] = []

    def api(self):
        return _TgOrteApi(self)


class _TgRunner(_OrteRunner):
    """Haelt zusaetzlich ``--orte`` (Inhalt, Rechte) fest."""

    def __call__(self, argv: list[str]) -> int:
        orte = argv[argv.index("--orte") + 1] if "--orte" in argv else None
        orte_inhalt = json.loads(Path(orte).read_text(encoding="utf-8")) if orte else None
        orte_modus = stat.S_IMODE(Path(orte).stat().st_mode) if orte else None
        code = super().__call__(argv)
        self.aufrufe[-1].update({"orte": orte_inhalt, "orte_modus": orte_modus,
                                 "orte_pfad": Path(orte) if orte else None})
        return code


@pytest.fixture
def staging():
    return _TgOrteStaging()


def _lauf(staging, runner, *, kanaele=("telegram",), kontext="orte", lang="de",
          tag="t3574-aaaa", **extra):
    return _werkzeug().fuehre_lauf(list(kanaele), api=staging.api(),
                                   mitschrift_leser=staging.leser(), validator_runner=runner,
                                   tag=tag, lang=lang, kontext=kontext, **extra)


def _tg_orte(runner) -> list[dict]:
    return [a for a in runner.aufrufe if a["kanal"] == "telegram" and a["kontext"] == "orte"]


# ═══════════════════ AC-11: Telegram im Orte-Lauf ══════════════════════════════


@pytest.mark.parametrize("lang", ["de", "en"])
def test_ac11_orte_lauf_prueft_telegram_je_orts_vergleich(staging, privat_tmp, lang):
    """Nur Telegram, Kontext orte: 8 Orte, Vergleiche mit 3 und 8 Orten, je Vergleich
    ein Testversand ``kind=vergleich&channel=telegram`` und ein Validator-Aufruf."""
    runner = _TgRunner(0)
    assert _lauf(staging, runner, lang=lang) == 0
    assert len(staging.registrierungen) == 1, staging.registrierungen
    assert sorted(len(p["location_ids"]) for p in staging.angelegte_presets) == [3, 8]
    pids = sorted(p["id"] for p in staging.angelegte_presets)
    assert sorted(o for k, o, c in staging.versand_kind if k == "vergleich" and c == "telegram") \
        == pids, staging.versand_kind
    tg = _tg_orte(runner)
    assert sorted(a["konfig"]["id"] for a in tg) == pids, tg
    for a in tg:
        assert a["lang"] == lang, a["argv"]
        assert staging.sprache_beim_versand["telegram"] == lang
    _alles_aufgeraeumt(staging, privat_tmp)


def test_ac11_validator_bekommt_preset_ortsnamen_und_nur_eigene_juengste_nachricht(
        staging, privat_tmp):
    runner = _TgRunner(0)
    assert _lauf(staging, runner) == 0
    tg = _tg_orte(runner)
    assert len(tg) == 2, tg
    for a in tg:
        pid = a["konfig"]["id"]
        # gespeichertes Preset (vom Server gelesen), Nachricht DIESES Presets
        assert len(a["konfig"]["location_ids"]) in (3, 8), a["konfig"]
        assert a["text"].endswith(f":telegram:{pid}]"), a["text"]
        # Kopf + Ortsnachricht derselben Zustellung, getrennt durch '---' (#3710)
        assert a["text"].startswith("<b>Test</b> · ") and "\n---\n<b>📍 Ort 1</b>" in a["text"], a["text"]
        assert "ALT [veraltet]" not in a["text"], "aelterer Eintrag darf nie geprueft werden"
        assert FREMD_TEXT not in a["text"] and "u-fremd" not in " ".join(a["argv"])
        # Ortsnamen in Abo-Folge, id -> Name, aus den angelegten Orten
        assert a["orte"] is not None, "Validator braucht --orte (Ortsnamen)"
        erwartet = {o["id"]: o["name"] for o in _werkzeug().baue_orte("t3574-aaaa", 8)}
        for oid in a["konfig"]["location_ids"]:
            assert a["orte"].get(oid) == erwartet[oid], (oid, a["orte"])
        assert a["konfig_modus"] == a["text_modus"] == a["orte_modus"] == 0o600, a
        assert not a["konfig_pfad"].exists() and not a["orte_pfad"].exists(), \
            "private Dateien muessen im finally weg sein"


def test_ac11_ohne_verbundenen_chat_blockt_das_echte_gate(staging):
    """Gegenprobe des Ersatz-Staging: frisch registrierter Nutzer ohne Chat."""
    api = staging.api()
    api.registriere("gregor-test+t3574-roh@henemm.com")
    ort_id = api.lege_ort_an({"id": "o-roh", "name": "Roh", "lat": 47.2, "lon": 11.4})
    pid = api.lege_preset_an({"name": "V", "location_ids": [ort_id]})
    with pytest.raises(ChannelBlockedError):
        api.sende_test(pid, "telegram", kind="vergleich")


def test_ac11_werkzeug_verbindet_den_chat_vor_dem_orte_versand(staging, privat_tmp):
    w = _werkzeug()
    assert _lauf(staging, _TgRunner(0), tag="t3574-chat") == 0
    assert staging.chat_ids == [w.test_chat_id("t3574-chat")]


def test_ac11_kein_s4_hinweis_mehr(staging, privat_tmp, capsys):
    assert _lauf(staging, _TgRunner(0)) == 0
    aus = capsys.readouterr()
    assert "folgt mit S4" not in aus.out + aus.err, aus.out + aus.err


def test_ac11_alle_kanaele_orte_sms_premium_und_telegram_je_vergleich(staging, privat_tmp):
    """``--kanal alle`` im Orte-Lauf: SMS, Premium-SMS (#3572 unveraendert) UND Telegram."""
    runner = _TgRunner(0)
    assert _lauf(staging, runner, kanaele=("sms", "premium_sms", "telegram")) == 0
    pids = sorted(p["id"] for p in staging.angelegte_presets)
    orte = [a for a in runner.aufrufe if a["kontext"] == "orte"]
    assert sorted((a["konfig"]["id"], a["kanal"]) for a in orte) == sorted(
        (p, k) for p in pids for k in ("premium_sms", "sms", "telegram")), orte
    for a in orte:
        if a["kanal"] == "premium_sms":
            assert a["bezug"].endswith(f":sms:{a['konfig']['id']}]"), a["bezug"]
        if a["kanal"] != "telegram":
            assert a["orte"] is None, "SMS/Premium-SMS der Orte bleiben unveraendert (#3572)"
    _alles_aufgeraeumt(staging, privat_tmp)


def test_ac11_beide_sms_und_telegram_trip_und_orte(staging, privat_tmp):
    """``beide``: ein Nutzer; Trip-Lauf SMS + Telegram (S3 unveraendert), Orte-Lauf je
    Vergleich SMS + Telegram."""
    runner = _TgRunner(0)
    assert _lauf(staging, runner, kanaele=("sms", "telegram"), kontext="beide") == 0
    assert len(staging.registrierungen) == 1, staging.registrierungen
    trip = [a["kanal"] for a in runner.aufrufe if a["kontext"] is None]
    assert trip == ["sms", "telegram"], trip
    orte = sorted(a["kanal"] for a in runner.aufrufe if a["kontext"] == "orte")
    assert orte == ["sms", "sms", "telegram", "telegram"], orte
    _alles_aufgeraeumt(staging, privat_tmp)


def test_ac11_validator_befund_ist_exit_1_und_raeumt_auf(staging, privat_tmp):
    assert _lauf(staging, _TgRunner(1)) == 1
    _alles_aufgeraeumt(staging, privat_tmp)


def test_ac11_kein_eintrag_in_der_mitschrift_ist_nie_bestanden(staging, privat_tmp):
    staging.fehler_bei.add("ohne_mitschrift")
    runner = _TgRunner(0)
    assert _lauf(staging, runner) != 0
    assert _tg_orte(runner) == [], "ohne Eintrag kein Validator-Lauf"
    _alles_aufgeraeumt(staging, privat_tmp)


@pytest.mark.parametrize("schritt", [
    "lege_ort_an", "lege_preset_an", "lies_objekt", "sende_test_telegram_vergleich",
    "mitschrift", "validator",
])
def test_ac11_fehler_in_jedem_schritt_raeumt_alles_auf(staging, privat_tmp, schritt):
    """Erzwungener Fehler im Telegram-Orte-Lauf -> nie Exit 0; Orte, Presets, Nutzer
    und private Dateien sind danach weg."""
    runner = _TgRunner(0, wirft=schritt == "validator")
    leser = staging.leser()
    if schritt == "mitschrift":
        def leser():
            raise RuntimeError("sudo cat -> Exit 1")
    else:
        staging.fehler_bei.add(schritt)
    try:
        rc = _werkzeug().fuehre_lauf(["telegram"], api=staging.api(), mitschrift_leser=leser,
                                     validator_runner=runner, tag=f"t3574-{schritt}",
                                     kontext="orte")
    except Exception:  # noqa: BLE001 -- auch ein durchgereichter Fehler ist "nie bestanden"
        rc = None
    assert rc != 0, f"Fehler in {schritt} darf nie Exit 0 ergeben"
    erreicht = {
        "lege_ort_an": staging.aufrufe.get("lege_ort_an", 0) >= 2,
        "lege_preset_an": staging.aufrufe.get("lege_preset_an", 0) >= 2,
        "lies_objekt": bool(staging.angelegte_presets),
        "sende_test_telegram_vergleich": bool(staging.angelegte_presets),
        "mitschrift": any(c == "telegram" for k, _o, c in staging.versand_kind
                          if k == "vergleich"),
        "validator": bool(runner.aufrufe),
    }[schritt]
    assert erreicht, f"Vorbedingung: Schritt {schritt} wurde nicht erreicht"
    _alles_aufgeraeumt(staging, privat_tmp)


class _TgOrteApiMitZwischeneintrag(_TgOrteApi):
    """Wie ``_TgOrteApi``, dazu ein AELTERER, fehlerhafter Telegram-Eintrag desselben
    Nutzers NACH der Ausloesezeit (z. B. eine fruehere Nachricht desselben Laufs)."""

    def sende_test(self, objekt_id: str, kanal: str, kind: str = "route") -> dict:
        antwort = super().sende_test(objekt_id, kanal, kind)
        if kind == "vergleich" and kanal == "telegram":
            juengster = self._st.mitschrift.pop()
            self._st.mitschrift.append({**juengster, "text": "ZWISCHEN [fehlerhaft]"})
            self._st.mitschrift.append(juengster)
        return antwort


class _TgOrteStagingMitZwischeneintrag(_TgOrteStaging):
    def api(self):
        return _TgOrteApiMitZwischeneintrag(self)


def test_ac11_alle_telegram_eintraege_ab_ausloesezeit_sind_eine_zustellung(privat_tmp):
    """F004 (seit #3710 / ADR-0134 umgekehrt): das Orte-Briefing ist Kopf + je Ort eine
    Nachricht -- JEDER Eintrag desselben Nutzers ab Ausloesezeit gehoert zur Zustellung
    und geht in Zeitfolge in den Validator-Text; Eintraege VOR der Ausloesezeit nie."""
    staging = _TgOrteStagingMitZwischeneintrag()
    runner = _TgRunner(0)
    assert _lauf(staging, runner) == 0
    tg = _tg_orte(runner)
    assert len(tg) == 2, tg
    for a in tg:
        assert "\n---\nZWISCHEN [fehlerhaft]\n---\n" in a["text"], a["text"]
        assert "ALT [veraltet]" not in a["text"], a["text"]
        assert a["text"].endswith(f":telegram:{a['konfig']['id']}]"), a["text"]
    _alles_aufgeraeumt(staging, privat_tmp)


def test_ac11_validator_bekommt_die_briefing_art_des_testversands(staging, privat_tmp):
    """F002: ohne ``--briefing`` gaelte der Ausblick als an, sobald IRGENDEIN Briefing ihn
    hat. Das Werkzeug reicht die Briefing-Art des Testversands ``kind=vergleich`` durch."""
    runner = _TgRunner(0)
    assert _lauf(staging, runner) == 0
    tg = _tg_orte(runner)
    assert tg
    for a in tg:
        argv = a["argv"]
        assert "--briefing" in argv, argv
        assert argv[argv.index("--briefing") + 1] == "morning", argv


def test_ac11_briefing_art_gleich_dem_produkt_einzelversand():
    """F002 Drift-Waechter: der Einzelversand des Orts-Vergleichs (ohne Zieltag,
    ``tage_ab_ortstag = 0``, ohne ``report_type``) ist im Produkt das Morgen-Briefing."""
    from services.scheduler_dispatch_service import _compare_slot

    art, _stunde, _minute = _compare_slot({}, 0, None, None)
    assert art == _werkzeug().VERGLEICH_TESTVERSAND_BRIEFING == "morning"


def test_ac11_echte_api_loest_kind_vergleich_channel_telegram_aus():
    w = _werkzeug()
    aufrufe: list[tuple] = []

    def transport(methode, url, headers, body):
        aufrufe.append((methode, url))
        return 200, {"ok": True}

    api = w._kanal_api_klasse()("https://staging.invalid", "", "geheim", transport,
                                intern_url="http://localhost:8091")
    api._username = "u-echt"
    api.sende_test("p-1", "telegram", kind="vergleich")
    assert aufrufe == [
        ("POST", "https://staging.invalid/api/briefings/p-1/send?kind=vergleich&channel=telegram"),
    ], aufrufe


# ═══════════════════ #3758 AC-7: --stil kurzform im Orte-Lauf ══════════════════


@pytest.mark.parametrize("lang", ["de", "en"])
def test_3758_ac7_orte_lauf_mit_kurzform_prueft_den_kurzstil(staging, privat_tmp, capsys, lang):
    """``--stil kurzform`` im Orte-Kontext: jedes Orts-Vergleich-Preset traegt nach dem
    Anlegen ``display_config.telegram_style == "kurzform"`` (Merge, Tabelle bleibt), der
    Validator bekommt das GESPEICHERTE Preset mit Kurzstil und die eine mehrzeilige
    Nachricht normalisiert zu einer Zeile; die Ausgabe nennt den Stil."""
    runner = _TgRunner(0)
    assert _lauf(staging, runner, lang=lang, stil="kurzform") == 0
    pids = sorted(p["id"] for p in staging.angelegte_presets)
    assert sorted(staging.stil_gesetzt) == [(p, "kurzform") for p in pids], staging.stil_gesetzt
    tg = _tg_orte(runner)
    assert sorted(a["konfig"]["id"] for a in tg) == pids, tg
    for a in tg:
        dc = a["konfig"]["display_config"]
        assert dc["telegram_style"] == "kurzform", a["konfig"]
        assert "placements" in dc, "display_config gemergt, nicht ersetzt"
        assert "\n" not in a["text"], a["text"]
        assert a["text"] == (f"Ort 1 W26@14 Ort 2 W30@15 "
                             f"[{staging_uid(a)}:telegram:{a['konfig']['id']}]"), a["text"]
    aus = capsys.readouterr().out
    assert aus.count(f"PASS telegram ({lang}, kurzform)") == 2, aus
    assert "rich)" not in aus, aus
    _alles_aufgeraeumt(staging, privat_tmp)


def staging_uid(aufruf: dict) -> str:
    """Nutzerkennung aus dem Ende des Validator-Texts (``[uid:telegram:pid]``)."""
    return aufruf["text"].rsplit("[", 1)[1].split(":", 1)[0]


def test_3758_ac7_orte_lauf_rich_bleibt_standard_ohne_stil_aenderung(staging, privat_tmp, capsys):
    runner = _TgRunner(0)
    assert _lauf(staging, runner) == 0
    assert staging.stil_gesetzt == [], "rich: Preset unveraendert"
    for a in _tg_orte(runner):
        assert "telegram_style" not in a["konfig"]["display_config"], a["konfig"]
    assert capsys.readouterr().out.count("PASS telegram (de, rich)") == 2


def test_3758_ac7_echte_api_setzt_den_stil_per_merge_put():
    w = _werkzeug()
    aufrufe: list[tuple] = []

    def transport(methode, url, headers, body):
        aufrufe.append((methode, url, body))
        return 200, {"ok": True}

    api = w._kanal_api_klasse()("https://staging.invalid", "", "geheim", transport,
                                intern_url="http://localhost:8091")
    api._username = "u-echt"
    api.setze_telegram_stil("p-1", "kurzform")
    assert len(aufrufe) == 1, aufrufe
    methode, url, body = aufrufe[0]
    assert (methode, url) == ("PUT", "https://staging.invalid/api/compare/presets/p-1")
    rumpf = json.loads(body) if isinstance(body, (str, bytes)) else body
    assert rumpf == {"display_config": {"telegram_style": "kurzform"}}, rumpf
