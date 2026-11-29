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
import stat
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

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
        self.fehler_bei: set[str] = set()                # "sende_test", "loesche_nutzer"
        # vorab: ein Eintrag eines fremden Nutzers, juenger als jede Ausloesung
        self._fremd_zeit = datetime.now(timezone.utc) + timedelta(hours=1)

    def api(self):
        return _Api(self)

    def leser(self):
        def lies() -> list[dict]:
            fremd = [{"zeit": self._fremd_zeit.isoformat(), "kanal": k, "user_id": "u-fremd",
                      "empfaenger": "*********999", "text": FREMD_TEXT}
                     for k in ("sms", "premium_sms")]
            return list(self.mitschrift) + fremd
        return lies


class _Api:
    def __init__(self, st: _Staging) -> None:
        self._st = st
        self._uid: str | None = None

    @property
    def nutzer_id(self):
        return self._uid

    def registriere(self, email_adresse: str) -> str:
        self._uid = f"u-{len(self._st.nutzer) + 1}"
        self._st.nutzer[self._uid] = {"email": email_adresse, "trips": {}}
        return self._uid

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
        self._st.versand.append((self._uid, trip_id, kanal))
        self._st.mitschrift.append({
            "zeit": datetime.now(timezone.utc).isoformat(), "kanal": kanal,
            "user_id": self._uid, "empfaenger": "*********123",
            "text": f"E1 G45@4 R2.0@4 [{self._uid}:{kanal}]"})
        return {"ok": True}

    def loesche_trip(self, trip_id: str) -> None:
        self._st.nutzer[self._uid]["trips"].pop(trip_id, None)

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
                         validator_runner=runner, tag=tag, lang=lang)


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
