"""#3571 (S1 von Epic #3090): Werkzeug ``staging_kanal_pruefen.py`` ohne Netz.

SPEC: docs/specs/modules/feat_3571_kanal_pruefung_s1.md (AC-10; der Live-Lauf
gegen Staging gehoert in /e2e-verify)

Pruefling: ``.claude/tools/staging_kanal_pruefen.py`` -- relativ zu dieser
Testdatei per ``importlib`` geladen; fehlt es, scheitert jeder Test einzeln.

Schnittstellen-Vertrag, den diese Tests festschreiben
------------------------------------------------------
    fuehre_lauf(kanaele, *, api, mitschrift_leser, validator_runner, tag,
                lang="de") -> int

* ``kanaele`` Teilmenge von ``["sms", "premium_sms"]``.
* ``api`` (Netzrand, im Betrieb die Staging-API; Vorbild ``StagingApi`` aus
  ``staging_befehl_pruefen.py``): ``registriere(email) -> user_id``,
  ``nutzer_id``, ``lege_trip_an(trip)``, ``hole_trip(trip_id) -> dict``,
  ``sende_test(trip_id, kanal) -> dict`` (``POST /api/briefings/{id}/send
  ?kind=route&channel=<kanal>``), ``loesche_trip(id)``, ``loesche_nutzer()``.
* ``mitschrift_leser() -> list[dict]`` liefert die rohen Mitschrift-Eintraege
  (im Betrieb per ``sudo -n -u gregor-staging`` gelesen, die Datei ist 0600
  des Staging-Dienstnutzers). Das Werkzeug filtert selbst auf den eigenen
  Nutzer und die Ausloesezeit.
* ``validator_runner(argv) -> int`` (im Betrieb ``kanal_validator.py`` als
  Unterprozess); argv traegt ``--kanal``, ``--konfig`` und den Text.
* Private Dateien (Konfig, Texte) 0600; im ``finally`` werden Trip, Nutzer und
  private Dateien entfernt, auch bei Fehlschlag; bleibt der Nutzer stehen,
  steht seine Kennung in der Ausgabe.
* Exit 0 nur, wenn jeder Kanal mit Validator-Exit 0 bestand; Befund 1,
  Umgebungs-/Aufraeumfehler 2 (hoeherer Code gewinnt).

Ersatz-Staging: eine echte Klasse im Prozess (kein Mock()), die Nutzer, Trips
und Testversand nachbildet und beim Testversand einen Mitschrift-Eintrag mit
dem gesendeten Text anlegt.
"""
from __future__ import annotations

import importlib.util
import json
import os
import stat
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from app.config import Settings
from app.loader import get_data_dir
from output.channels.base import ChannelBlockedError
from output.channels.recipient import PremiumSmsRecipient, SmsRecipient

WERKZEUG = Path(__file__).resolve().parents[2] / ".claude" / "tools" / "staging_kanal_pruefen.py"

FREMD_TEXT = "E1 HU- HU- HU-"


def _werkzeug():
    assert WERKZEUG.exists(), f"Werkzeug fehlt: {WERKZEUG}"
    name = "staging_kanal_pruefen_3571"
    if name in sys.modules:
        return sys.modules[name]
    spec = importlib.util.spec_from_file_location(name, WERKZEUG)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    try:
        spec.loader.exec_module(mod)
    except BaseException:
        sys.modules.pop(name, None)
        raise
    return mod


class _Staging:
    """Ersatz-Staging: Nutzer, Trips, Testversand mit Mitschrift."""

    def __init__(self) -> None:
        self.nutzer: dict[str, dict] = {}
        self.mitschrift: list[dict] = []
        self.versand: list[tuple[str, str, str]] = []   # (user, trip, kanal)
        self.fehler_bei: set[str] = set()                # "sende_test", "loesche_nutzer", ...
        self.schritte: list[str] = []
        self.empfaenger: dict[str, str] = {}
        self.sprache_beim_versand: dict[str, str | None] = {}
        self.geloeschte_trips: list[str] = []
        self.alte_eintraege: list[dict] = []
        # vorab: ein Eintrag eines fremden Nutzers, juenger als jede Ausloesung
        self._fremd_zeit = datetime.now(timezone.utc) + timedelta(hours=1)

    def api(self):
        return _Api(self)

    def leser(self):
        def lies() -> list[dict]:
            fremd = [{"zeit": self._fremd_zeit.isoformat(), "kanal": k, "user_id": "u-fremd",
                      "empfaenger": "*********999", "text": FREMD_TEXT}
                     for k in ("sms", "premium_sms")]
            return list(self.alte_eintraege) + list(self.mitschrift) + fremd
        return lies


def _profil_lesen(uid: str) -> dict:
    datei = get_data_dir(uid) / "user.json"
    return json.loads(datei.read_text()) if datei.exists() else {}


def _profil_aendern(uid: str, **felder) -> None:
    """Read-Modify-Write auf ``user.json`` unter der isolierten Datenwurzel --
    dieselbe Datei, die die echten Empfaenger-Fabriken lesen."""
    ordner = get_data_dir(uid)
    ordner.mkdir(parents=True, exist_ok=True)
    profil = _profil_lesen(uid)
    profil.update(felder)
    (ordner / "user.json").write_text(json.dumps(profil))


class _Api:
    """Ersatz der Staging-Go-API: Konto-Einrichtung schreibt wie die Go-Routen in
    ``user.json``; der Testversand laeuft durch die ECHTEN Empfaenger-Fabriken
    (``SmsRecipient.for_user`` / ``PremiumSmsRecipient.for_user``) -- ohne
    bestaetigte Nummer bzw. gelernte Rueckadresse blockt er wie das Produkt."""

    def __init__(self, st: _Staging) -> None:
        self._st = st
        self._uid: str | None = None

    @property
    def nutzer_id(self):
        return self._uid

    def registriere(self, email_adresse: str) -> str:
        self._uid = f"u-kanal-{len(self._st.nutzer) + 1}"
        self._st.nutzer[self._uid] = {"email": email_adresse, "trips": {}}
        _profil_aendern(self._uid, id=self._uid, email=email_adresse, language="de",
                        tier="free")
        return self._uid

    # --- Konto-Einrichtung (Go: staging-seed, profile, sms/*, premium-sms-*) ---------

    def profil(self) -> dict:
        return _profil_lesen(self._uid)

    def setze_tarif_premium(self) -> None:
        _profil_aendern(self._uid, tier="premium")

    def setze_sprache(self, lang: str) -> None:
        if "sprache_wirkungslos" in self._st.fehler_bei:
            return
        _profil_aendern(self._uid, language=lang)

    def bestaetige_sms_nummer(self, nummer: str) -> None:
        _profil_aendern(self._uid, sms_to=nummer)
        _profil_aendern(self._uid, sms_verified_number=nummer, sms_verified=True)
        self._st.schritte.append("sms_bestaetigt")

    def lerne_premium_rueckadresse(self, von: str) -> None:
        # Wie premium_sms_connect.go: ohne Tarif premium ergibt der Trockenlauf
        # ``would_skip`` -- das echte KanalApi bricht dann ab.
        if _profil_lesen(self._uid).get("tier") != "premium":
            raise RuntimeError("premium-sms-learn Trockenlauf ohne would_learn (would_skip)")
        _profil_aendern(self._uid, premium_sms_reply_to=von,
                        premium_sms_reply_at=datetime.now(timezone.utc).isoformat())
        self._st.schritte.append("premium_gelernt")

    def lege_trip_an(self, trip: dict) -> None:
        tid = trip.get("id") or f"t-{len(self._st.nutzer[self._uid]['trips']) + 1}"
        trip = {**trip, "id": tid}
        self._st.nutzer[self._uid]["trips"][tid] = trip
        self.letzte_trip_id = tid

    def hole_trip(self, trip_id: str) -> dict:
        return dict(self._st.nutzer[self._uid]["trips"][trip_id])

    def sende_test(self, trip_id: str, kanal: str) -> dict:
        if "sende_test" in self._st.fehler_bei:
            raise RuntimeError("Testversand abgelehnt (HTTP 500)")
        assert trip_id in self._st.nutzer[self._uid]["trips"], "nur eigener Trip"
        # Echtes Empfaenger-Gate (wirft ChannelBlockedError wie der Versandweg).
        settings = Settings(_env_file=None)
        empfaenger = (SmsRecipient.for_user(self._uid, settings) if kanal == "sms"
                      else PremiumSmsRecipient.for_user(self._uid, settings))
        self._st.empfaenger[kanal] = empfaenger.number
        self._st.sprache_beim_versand[kanal] = _profil_lesen(self._uid).get("language")
        self._st.versand.append((self._uid, trip_id, kanal))
        if "ohne_mitschrift" in self._st.fehler_bei:
            return {"ok": True}
        self._st.mitschrift.append({
            "zeit": datetime.now(timezone.utc).isoformat(), "kanal": kanal,
            "user_id": self._uid, "empfaenger": "*********123",
            "text": f"E1 G45@4 R2.0@4 [{self._uid}:{kanal}]"})
        return {"ok": True}

    def loesche_trip(self, trip_id: str) -> None:
        self._st.nutzer[self._uid]["trips"].pop(trip_id, None)
        self._st.geloeschte_trips.append(trip_id)

    def loesche_nutzer(self) -> None:
        if "loesche_nutzer" in self._st.fehler_bei:
            raise RuntimeError("Loeschen abgelehnt (HTTP 500)")
        self._st.nutzer.pop(self._uid, None)


class _Runner:
    """Validator-Ersatz: liest beim Aufruf die uebergebenen Dateien (Rechte,
    Inhalt) und gibt den eingestellten Exit-Code zurueck."""

    def __init__(self, code: int = 0) -> None:
        self.code = code
        self.aufrufe: list[dict] = []

    def __call__(self, argv: list[str]) -> int:
        def wert(flag):
            return argv[argv.index(flag) + 1] if flag in argv else None

        konfig = Path(wert("--konfig"))
        text_pfad = wert("--text-datei")
        eintrag = {
            "argv": list(argv), "kanal": wert("--kanal"), "lang": wert("--lang"),
            "konfig_pfad": konfig, "konfig_modus": stat.S_IMODE(konfig.stat().st_mode),
            "text": Path(text_pfad).read_text(encoding="utf-8") if text_pfad else None,
            "text_modus": stat.S_IMODE(Path(text_pfad).stat().st_mode) if text_pfad else None,
        }
        self.aufrufe.append(eintrag)
        return self.code


@pytest.fixture
def staging():
    return _Staging()


def _lauf(staging, runner, kanaele=("sms", "premium_sms"), lang="de", tag="t3571-aaaa"):
    w = _werkzeug()
    return w.fuehre_lauf(list(kanaele), api=staging.api(), mitschrift_leser=staging.leser(),
                         validator_runner=runner, tag=tag, lang=lang, kontext="trip")


def test_ac10_lauf_besteht_und_raeumt_auf(staging):
    """AC-10: Wegwerf-Nutzer, Trip, Testversand je Kanal, Validierung je Kanal,
    Exit 0; danach kein Nutzer mehr und keine privaten Dateien."""
    runner = _Runner(0)
    assert _lauf(staging, runner) == 0
    assert [k for _, _, k in staging.versand] == ["sms", "premium_sms"]
    assert [a["kanal"] for a in runner.aufrufe] == ["sms", "premium_sms"]
    assert staging.nutzer == {}, "Wegwerf-Nutzer muss geloescht sein"
    for a in runner.aufrufe:
        assert not a["konfig_pfad"].exists(), "private Konfig-Datei muss weg sein"


def test_ac10_private_dateien_sind_0600(staging):
    runner = _Runner(0)
    _lauf(staging, runner)
    for a in runner.aufrufe:
        assert a["konfig_modus"] == 0o600, oct(a["konfig_modus"])
        if a["text_modus"] is not None:
            assert a["text_modus"] == 0o600, oct(a["text_modus"])


def test_ac10_validator_bekommt_nur_eigenen_text_und_echte_konfig(staging):
    """AC-10 / Mandantentrennung: der Validator prueft den Text des eigenen
    Wegwerf-Nutzers (nicht den juengeren fremden Eintrag) gegen die vom Server
    gelesene Konfiguration des angelegten Trips."""
    runner = _Runner(0)
    _lauf(staging, runner)
    for a in runner.aufrufe:
        assert a["text"] is not None or "--mitschrift" in a["argv"], a["argv"]
        if a["text"] is not None:
            assert FREMD_TEXT not in a["text"], a["text"]
            assert ":" + a["kanal"] + "]" in a["text"], a["text"]
    assert "u-fremd" not in " ".join(sum((a["argv"] for a in runner.aufrufe), []))


def test_ac10_englisches_konto_reicht_lang_en_durch(staging):
    runner = _Runner(0)
    assert _lauf(staging, runner, lang="en") == 0
    assert {a["lang"] for a in runner.aufrufe} == {"en"}, [a["argv"] for a in runner.aufrufe]


def test_ac10_validator_befund_ist_exit_1_und_raeumt_trotzdem_auf(staging):
    runner = _Runner(1)
    assert _lauf(staging, runner) == 1
    assert staging.nutzer == {}
    for a in runner.aufrufe:
        assert not a["konfig_pfad"].exists()


def test_ac10_versandfehler_raeumt_auf(staging):
    """AC-10: erzwungener Fehler beim Testversand -> Exit != 0, weder Nutzer
    noch private Dateien bleiben."""
    staging.fehler_bei.add("sende_test")
    runner = _Runner(0)
    assert _lauf(staging, runner) != 0
    assert staging.nutzer == {}
    assert runner.aufrufe == [], "ohne Versand keine Validierung (nie bestanden)"


def test_ac10_kein_mitschrift_eintrag_ist_nie_bestanden(staging):
    """AC-10: Testversand ohne Mitschrift-Eintrag (z. B. Mitschrift aus) ->
    Exit != 0, nie 0."""
    w = _werkzeug()
    rc = w.fuehre_lauf(["sms"], api=staging.api(), mitschrift_leser=lambda: [],
                       validator_runner=_Runner(0), tag="t3571-leer")
    assert rc != 0
    assert staging.nutzer == {}


def test_ac10_uebrig_gebliebener_nutzer_wird_mit_kennung_gemeldet(staging, capsys):
    staging.fehler_bei.add("loesche_nutzer")
    rc = _lauf(staging, _Runner(0))
    aus = capsys.readouterr()
    (uebrig,) = staging.nutzer
    assert rc == 2, rc
    assert uebrig in aus.out + aus.err


# ═══════════════ Fix-Runde 1 (Adversary F002-F006) ═══════════════════════════


def test_f002_ohne_einrichtung_blockt_das_echte_empfaenger_gate(staging):
    """Gegenprobe des Ersatz-Staging: ein frisch registrierter Nutzer ohne
    bestaetigte Nummer/Rueckadresse wird von den ECHTEN Fabriken geblockt."""
    api = staging.api()
    uid = api.registriere("gregor-test+t3571-roh@henemm.com")
    api.lege_trip_an({"id": "t-roh"})
    for kanal in ("sms", "premium_sms"):
        with pytest.raises(ChannelBlockedError):
            api.sende_test("t-roh", kanal)
    assert uid not in {u for u, _t, _k in staging.versand}


def test_f002_werkzeug_bestaetigt_nummer_und_lernt_rueckadresse_vor_dem_versand(staging):
    """F002: das Werkzeug richtet das Konto ein, BEVOR es ausloest: beide
    Testversaende passieren das echte Empfaenger-Gate, mit den erfundenen
    Testnummern des Laufs (Sandbox, keine echte Zustellung)."""
    w = _werkzeug()
    tag = "t3571-gate"
    assert _lauf(staging, _Runner(0), tag=tag) == 0
    sms_nummer, rueckadresse = w.test_nummern(tag)
    assert staging.empfaenger == {"sms": sms_nummer, "premium_sms": rueckadresse}
    assert staging.schritte == ["sms_bestaetigt", "premium_gelernt"]
    assert [k for _, _, k in staging.versand] == ["sms", "premium_sms"]


def test_f002_testnummern_je_lauf_eindeutig_und_wohlgeformt():
    w = _werkzeug()
    a, b = w.test_nummern("t3571-a"), w.test_nummern("t3571-b")
    assert a != b and a[0] != a[1]
    for nummer in a + b:
        assert nummer.startswith("+49") and nummer[1:].isdigit() and len(nummer) == 15, nummer


def test_f002_live_schluessel_in_der_staging_env_bricht_ab():
    w = _werkzeug()
    w.pruefe_kein_live_versand({"GZ_SEVEN_SANDBOX_KEY": "x", "GZ_SEVEN_API_KEY": ""})
    for schluessel in ("GZ_SEVEN_API_KEY", "gz_seven_api_key"):
        with pytest.raises(RuntimeError):
            w.pruefe_kein_live_versand({schluessel: "live"})


def test_f003_englisches_konto_traegt_language_en_beim_versand(staging):
    """F003: ``lang=en`` stellt das KONTO auf Englisch (Profil ``language``), nicht
    nur ein Etikett am Validator."""
    assert _lauf(staging, _Runner(0), lang="en") == 0
    assert staging.sprache_beim_versand == {"sms": "en", "premium_sms": "en"}


def test_f003_deutsches_konto_traegt_language_de(staging):
    assert _lauf(staging, _Runner(0), lang="de") == 0
    assert staging.sprache_beim_versand == {"sms": "de", "premium_sms": "de"}


def test_f003_wirkungslose_spracheinstellung_bricht_ab_und_raeumt_auf(staging):
    staging.fehler_bei.add("sprache_wirkungslos")
    runner = _Runner(0)
    assert _lauf(staging, runner, lang="en") == 2
    assert staging.versand == [] and runner.aufrufe == []
    assert staging.nutzer == {}


def test_f004_alter_eigener_eintrag_vor_der_ausloesung_zaehlt_nicht(staging):
    """F004: ein Eintrag DESSELBEN Nutzers von vor der Ausloesezeit wird nie
    geprueft; ohne neuen Eintrag ist der Lauf nicht bestanden."""
    alt = (datetime.now(timezone.utc) - timedelta(hours=1)).isoformat()
    staging.alte_eintraege = [{"zeit": alt, "kanal": k, "user_id": "u-kanal-1",
                               "empfaenger": "*********123", "text": "E1 G45@4 [alt]"}
                              for k in ("sms", "premium_sms")]
    staging.fehler_bei.add("ohne_mitschrift")
    runner = _Runner(0)
    assert _lauf(staging, runner) != 0
    assert runner.aufrufe == [], [a["text"] for a in runner.aufrufe]


def test_f004_eigener_eintrag_filtert_zeit_nutzer_und_kanal():
    w = _werkzeug()
    seit = datetime(2026, 11, 29, 10, 0, tzinfo=timezone.utc)
    e = [{"zeit": "2026-11-29T09:59:59+00:00", "kanal": "sms", "user_id": "u", "text": "alt"},
         {"zeit": "2026-11-29T10:00:05+00:00", "kanal": "sms", "user_id": "u", "text": "neu"},
         {"zeit": "2026-11-29T10:00:01+00:00", "kanal": "sms", "user_id": "u", "text": "mitte"},
         {"zeit": "2026-11-29T10:00:09+00:00", "kanal": "sms", "user_id": "x", "text": "fremd"},
         {"zeit": "2026-11-29T10:00:09+00:00", "kanal": "premium_sms", "user_id": "u",
          "text": "anderer Kanal"}]
    assert w.eigener_eintrag(e, "sms", "u", seit)["text"] == "neu"
    assert w.eigener_eintrag(e[:1], "sms", "u", seit) is None


def test_f006_premium_bekommt_den_sms_text_des_eigenen_nutzers_als_bezug(staging):
    runner = _Runner(0)
    assert _lauf(staging, runner) == 0
    sms, premium = runner.aufrufe
    assert "--sms-text-datei" not in sms["argv"]
    bezug = Path(premium["argv"][premium["argv"].index("--sms-text-datei") + 1])
    assert not bezug.exists(), "privater Bezug muss im finally weg sein"
    assert sms["text"].endswith(":sms]") and premium["text"].endswith(":premium_sms]")


def test_f006_premium_bezugstext_ist_der_sms_text(staging):
    """Der Bezug wird beim Validator-Aufruf gelesen (Inhalt = SMS-Text des Laufs)."""
    gelesen: dict[str, str] = {}

    class _BezugRunner(_Runner):
        def __call__(self, argv):
            if "--sms-text-datei" in argv:
                gelesen["bezug"] = Path(argv[argv.index("--sms-text-datei") + 1]).read_text()
            return super().__call__(argv)

    runner = _BezugRunner(0)
    assert _lauf(staging, runner) == 0
    assert gelesen["bezug"] == runner.aufrufe[0]["text"]


def test_f006_trip_wird_auch_bei_stehen_gebliebenem_nutzer_geloescht(staging, capsys):
    staging.fehler_bei.add("loesche_nutzer")
    assert _lauf(staging, _Runner(0), tag="t3571-rest") == 2
    (uebrig,) = staging.nutzer
    assert staging.geloeschte_trips == ["gzk-t3571-rest-trip"]
    assert staging.nutzer[uebrig]["trips"] == {}
    fehler = capsys.readouterr().err
    assert f"uebrig geblieben: {uebrig}" in fehler, fehler


def test_f006_echte_api_loest_kind_route_mit_kanal_aus():
    """Der echte HTTP-Rand: ``POST /api/briefings/{id}/send?kind=route&channel=..``
    am Netzrand aufgezeichnet (Transport), nicht im Werkzeug nachgebildet."""
    w = _werkzeug()
    aufrufe: list[tuple] = []

    def transport(methode, url, headers, body):
        aufrufe.append((methode, url, dict(headers), body))
        return 200, {"ok": True}

    api = w._kanal_api_klasse()("https://staging.invalid", "", "geheim", transport,
                                intern_url="http://localhost:8091")
    api._username = "u-echt"
    api.sende_test("gzk-x-trip", "premium_sms")
    ((methode, url, _h, _b),) = aufrufe
    assert methode == "POST"
    assert url == ("https://staging.invalid/api/briefings/gzk-x-trip/send"
                   "?kind=route&channel=premium_sms"), url


def test_f002_echte_api_lernroute_mit_core_auth_am_loopback():
    """Die Premium-Rueckadresse wird ueber die interne Lernroute gelernt: erst
    Trockenlauf, nur bei ``would_learn`` fuer DIESEN Nutzer scharf."""
    w = _werkzeug()
    aufrufe: list[tuple] = []

    def transport(methode, url, headers, body):
        aufrufe.append((methode, url, dict(headers), body))
        if url.endswith("/premium-sms-link-code"):
            return 200, {"code": "K1"}
        if url.endswith("/premium-sms-learn") and body.get("dry_run"):
            return 200, {"outcome": "would_learn", "user_id": "u-echt"}
        return 200, {}

    api = w._kanal_api_klasse()("https://staging.invalid", "", "geheim", transport,
                                intern_url="http://localhost:8091")
    api._username = "u-echt"
    api.lerne_premium_rueckadresse("+4917136000001")
    lern = [a for a in aufrufe if a[1].endswith("/premium-sms-learn")]
    assert [a[3]["dry_run"] for a in lern] == [True, False]
    for _m, url, headers, body in lern:
        assert url.startswith("http://localhost:8091/") and headers == {"X-GZ-Core-Auth": "geheim"}
        assert body["from"] == "+4917136000001" and body["code"] == "K1"

    fremd: list[tuple] = []

    def transport_fremd(methode, url, headers, body):
        fremd.append(url)
        if url.endswith("/premium-sms-link-code"):
            return 200, {"code": "K1"}
        return 200, {"outcome": "would_learn", "user_id": "jemand-anders"}

    api2 = w._kanal_api_klasse()("https://staging.invalid", "", "geheim", transport_fremd,
                                 intern_url="http://localhost:8091")
    api2._username = "u-echt"
    with pytest.raises(Exception):
        api2.lerne_premium_rueckadresse("+4917136000001")
    assert sum(u.endswith("/premium-sms-learn") for u in fremd) == 1, "nie scharf fuer Fremde"


# ═══════════════ Fix-Runde 2 (Adversary F009-F011) ═══════════════════════════


def test_f010_rueckadresse_braucht_vorher_den_premium_tarif(staging):
    """Die Lernroute lernt nur im Tarif premium (premium_sms_connect.go:
    sonst would_skip); das Werkzeug setzt den Tarif VOR dem Lernen."""
    api = staging.api()
    api.registriere("gregor-test+t3571-tarif@henemm.com")
    with pytest.raises(RuntimeError):
        api.lerne_premium_rueckadresse("+4917136000002")
    assert _lauf(staging, _Runner(0)) == 0
    assert staging.empfaenger["premium_sms"] == _werkzeug().test_nummern("t3571-aaaa")[1]


def test_f009_main_bricht_bei_aktivem_live_schluessel_vor_jedem_schreibzugriff(tmp_path, monkeypatch,
                                                                               capsys):
    """F009: ``main()`` liest die Staging-.env; fuehrt sie einen aktiven
    ``GZ_SEVEN_API_KEY``, endet es mit Exit 2, ohne einen Nutzer anzulegen (kein
    einziger HTTP-Aufruf am Netzrand)."""
    w = _werkzeug()
    pw = w._lade_modul("_gz_staging_befehl_pruefen", "staging_befehl_pruefen.py")
    env_datei = tmp_path / "staging.env"
    env_datei.write_text("GZ_AUTH_USER=helfer\nGZ_AUTH_PASS=pw\nGZ_CORE_SHARED_SECRET=geheim\n"
                         "GZ_SEVEN_API_KEY=live-schluessel\n"
                         "GZ_STAGING_BASE_URL=https://staging.invalid\n")
    monkeypatch.setattr(pw, "STAGING_ENV", env_datei)
    for key in [k for k in list(os.environ) if k.startswith("GZ_")]:
        monkeypatch.delenv(key, raising=False)
    aufrufe: list = []

    def transport_fabrik():
        def transport(methode, url, headers, body):
            aufrufe.append((methode, url))
            return 500, {}
        return transport

    monkeypatch.setattr(pw, "http_transport", transport_fabrik)
    assert w.main(["--kanal", "beide"]) == 2
    assert aufrufe == [], aufrufe
    fehler = capsys.readouterr().err
    assert "GZ_SEVEN_API_KEY" in fehler and "live-schluessel" not in fehler, fehler


def test_f011_echte_api_richtet_tarif_sprache_und_sms_nummer_ueber_die_go_routen_ein():
    """F011: am echten HTTP-Rand aufgezeichnet -- Tarif (staging-seed), Sprache
    (``language``), Nummer (``sms_to``), Staging-Code und Bestaetigung mit genau
    diesem Code."""
    w = _werkzeug()
    aufrufe: list[tuple] = []

    def transport(methode, url, headers, body):
        aufrufe.append((methode, url.replace("https://staging.invalid", ""), body))
        if url.endswith("/api/auth/sms/staging-code"):
            return 200, {"code": "481516"}
        return 200, {}

    api = w._kanal_api_klasse()("https://staging.invalid", "", "geheim", transport,
                                intern_url="http://localhost:8091")
    api._username = "u-echt"
    api.setze_tarif_premium()
    api.setze_sprache("en")
    api.bestaetige_sms_nummer("+4917135000001")
    assert aufrufe == [
        ("POST", "/api/auth/staging-seed", {"tier": "premium", "sms": 0, "premium_sms": 0}),
        ("PUT", "/api/auth/profile", {"language": "en"}),
        ("PUT", "/api/auth/profile", {"sms_to": "+4917135000001"}),
        ("POST", "/api/auth/sms/staging-code", None),
        ("POST", "/api/auth/sms/verify", {"code": "481516"}),
    ], aufrufe


def test_f011_staging_code_ohne_code_bricht_ab():
    w = _werkzeug()

    def transport(methode, url, headers, body):
        return 200, {}

    api = w._kanal_api_klasse()("https://staging.invalid", "", "geheim", transport)
    api._username = "u-echt"
    with pytest.raises(Exception):
        api.bestaetige_sms_nummer("+4917135000001")


# ---------------------------------------------------------------------------
# Fix-Runde nach Live-Befund auf Staging
# ---------------------------------------------------------------------------

class _SudoAufzeichnung:
    """Ersatz fuer ``subprocess.run`` am sudo-Rand: zeichnet die argv auf und
    liefert eine Mitschrift-Zeile, wie ``cat`` sie ausgeben wuerde."""

    def __init__(self) -> None:
        self.argv: list[list[str]] = []

    def __call__(self, argv, **kwargs):
        import subprocess
        self.argv.append(list(argv))
        return subprocess.CompletedProcess(argv, 0, stdout='{"kanal": "sms"}\n', stderr="")


def test_fix_lesenutzer_ist_ohne_umgebung_der_staging_dienstnutzer():
    """AC-3/AC-10: Mitschrift 0600 in Verzeichnis 0700 ist nur fuer den Eigentuemer
    lesbar; das ist der Staging-Dienstnutzer ``gregor-staging``. Ohne
    ``GZ_STAGING_MITSCHRIFT_LESER`` liest das Werkzeug als dieser Nutzer."""
    w = _werkzeug()
    lauf = _SudoAufzeichnung()
    eintraege = w.mitschrift_leser_aus_env({}, lauf=lauf)()
    assert eintraege == [{"kanal": "sms"}]
    argv = lauf.argv[0]
    assert argv[:4] == ["sudo", "-n", "-u", "gregor-staging"], argv
    assert argv[-1] == w.STANDARD_MITSCHRIFT, argv


def test_fix_lesenutzer_bleibt_per_umgebung_ueberschreibbar():
    w = _werkzeug()
    lauf = _SudoAufzeichnung()
    w.mitschrift_leser_aus_env({"GZ_STAGING_MITSCHRIFT_LESER": "anderer",
                                "GZ_STAGING_MITSCHRIFT_PFAD": "/x/m.jsonl"}, lauf=lauf)()
    assert lauf.argv[0] == ["sudo", "-n", "-u", "anderer", "cat", "/x/m.jsonl"], lauf.argv


def test_fix_validator_laeuft_ueber_uv_run_mit_projektabhaengigkeiten(staging):
    """AC-10: das Werkzeug laeuft dokumentiert per System-``python3``; der Validator
    braucht Projektabhaengigkeiten (pydantic) und startet daher ueber ``uv run``,
    nicht ueber ``sys.executable``."""
    w = _werkzeug()
    runner = _Runner(0)
    assert _lauf(staging, runner) == 0
    assert runner.aufrufe, "Validator muss aufgerufen werden"
    for a in runner.aufrufe:
        assert a["argv"][:4] == ["uv", "run", "python3", str(w.VALIDATOR)], a["argv"]
        assert sys.executable not in a["argv"], a["argv"]
