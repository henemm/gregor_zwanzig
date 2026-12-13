"""TDD RED (#3852): Warnquellen-Zonenabdeckung -- Offline-Test und Live-Probe.

SPEC: docs/specs/modules/warnquellen_zonenabdeckung.md -- hier AC-1, AC-2,
AC-3, AC-10 (AC-4..AC-9: tests/tdd/test_staging_gate_warnquellen_probe.py).

GEPRUEFTE SCHNITTSTELLE (existiert noch nicht -- deshalb rot):

  services.official_alerts.dwd_cap.unknown_cells(warnings) -> list[str]
    Zellen aus warning["cells"], weder in dwd_zones.KNOWN_WARNCELLIDS noch mit
    _NO_DRIFT_PREFIXES beginnend, je Zelle einmal, Reihenfolge des ersten
    Auftretens. _log_unknown_cells nutzt sie (Journal-Verhalten unveraendert).

  .claude/tools/warnquellen_probe.py
    ALL_SOURCES, probe_sources(), probe(url, timeout, feed_bytes), main(argv).

Kern-Schicht: kein Mock, kein Netz. Echte Fixture-ZIP (Aufzeichnung DWD
13.12.2026) durch den echten Parser ``_parse_zip``; Journal ueber
``warn_egress.WARN_CALLS_PATH_OVERRIDE`` in tmp_path umgelenkt und als echte
Datei gelesen (Muster tests/tdd/test_dwd_warnzellen_drift.py). Die nicht
erreichbare URL (Discard-Port 9 auf 127.0.0.1) muss als Abruffehler enden.
"""
from __future__ import annotations

import importlib
import importlib.util
import io
import json
import re
import sys
import types
import zipfile
from pathlib import Path

import httpx
import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
FIXTURE_ZIP = (REPO_ROOT / "tests" / "fixtures" / "dwd_cap"
               / "Z_CAP_C_EDZW_LATEST_PVW_STATUS_PREMIUMDWD_DISTRICT_MUL.zip")
PROBE_PATH = REPO_ROOT / ".claude" / "tools" / "warnquellen_probe.py"
DEAD_URL = "http://127.0.0.1:9/"  # Discard-Port: garantiert kein Feed

SEE_ZELLE = "203464000"  # Binnensee-Zelle der Aufzeichnung (#3848)
PHANTOM = "199999999"    # weder Zonenkarte noch ausgenommener Praefix


# --------------------------------------------------------------------------- #
# Hilfen
# --------------------------------------------------------------------------- #

@pytest.fixture
def journal(monkeypatch, tmp_path) -> Path:
    """Warn-Journal in tmp_path umlenken (echte Datei, kein Mock)."""
    from services.official_alerts import warn_egress

    pfad = tmp_path / "warn_service_calls.jsonl"
    monkeypatch.setattr(warn_egress, "WARN_CALLS_PATH_OVERRIDE", pfad)
    return pfad


def _zeilen(pfad: Path) -> list[dict]:
    if not pfad.exists():
        return []
    return [json.loads(z) for z in pfad.read_text(encoding="utf-8").splitlines() if z.strip()]


def _parse_fixture(feed: bytes | None = None) -> list[dict]:
    from services.official_alerts import dwd_cap

    data = feed if feed is not None else FIXTURE_ZIP.read_bytes()
    return dwd_cap._parse_zip(httpx.Response(200, content=data))


def _alle_zellen(warnings: list[dict]) -> list[str]:
    return [c for w in warnings for c in w["cells"]]


def _zip_mit_phantom() -> bytes:
    """Aufzeichnung, in der JEDES ``<area>`` zusaetzlich die Phantom-Zelle traegt.

    Die eingecheckte Fixture bleibt unveraendert; der Drift wird im Testcode
    konstruiert (Muster test_dwd_warnzellen_drift.py)."""
    geocode = (b"<area><geocode><valueName>WARNCELLID</valueName>"
               b"<value>" + PHANTOM.encode() + b"</value></geocode>")
    out = io.BytesIO()
    with zipfile.ZipFile(FIXTURE_ZIP) as src, zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as dst:
        for name in src.namelist():
            dst.writestr(name, re.sub(rb"<area>", geocode, src.read(name)))
    return out.getvalue()


def _probe_mod():
    assert PROBE_PATH.exists(), f"Probe-Werkzeug fehlt: {PROBE_PATH}"
    spec = importlib.util.spec_from_file_location("warnquellen_probe_under_test", str(PROBE_PATH))
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


# --------------------------------------------------------------------------- #
# AC-1: Aufzeichnung 13.12. -- keine unbekannte Zelle
# --------------------------------------------------------------------------- #

def test_ac1_aufzeichnung_hat_keine_unbekannte_zelle(journal):
    """AC-1: echte Fixture-ZIP durch den echten Parser -> unknown_cells leer;
    die Binnensee-Zelle 203464000 und Kuestenzellen 501... stehen in den
    geparsten Zellen, gelten aber nicht als Zonen-Drift (Stand #3848)."""
    from services.official_alerts import dwd_cap

    warnings = _parse_fixture()
    zellen = _alle_zellen(warnings)
    # Vorbedingungen: die Aufzeichnung traegt die kritischen Faelle wirklich.
    assert SEE_ZELLE in zellen, "Vorbedingung: Binnensee-Zelle fehlt in der Aufzeichnung"
    kueste = [c for c in zellen if c.startswith("501")]
    assert kueste, "Vorbedingung: keine Kuestenzelle 501... in der Aufzeichnung"

    unbekannt = dwd_cap.unknown_cells(warnings)

    assert unbekannt == [], f"Aufzeichnung meldet Zonen-Drift: {unbekannt}"
    assert SEE_ZELLE not in unbekannt
    assert not any(c.startswith("501") for c in unbekannt)


# --------------------------------------------------------------------------- #
# AC-2: synthetisch unbekannte Zelle wird genau einmal gemeldet
# --------------------------------------------------------------------------- #

def test_ac2_unbekannte_zelle_genau_einmal_gemeldet(journal):
    """AC-2: Aufzeichnung plus synthetisch ergaenzte 199999999 (zweimal, in zwei
    Warnungen) -> unknown_cells liefert genau ["199999999"]."""
    from services.official_alerts import dwd_cap

    warnings = _parse_fixture()
    warnings = warnings + [
        {"cells": {PHANTOM: "Phantomkreis"}, "entries": []},
        {"cells": {PHANTOM: "Phantomkreis", SEE_ZELLE: "See"}, "entries": []},
    ]

    assert dwd_cap.unknown_cells(warnings) == [PHANTOM]


def test_ac2_reihenfolge_des_ersten_auftretens(journal):
    """AC-2: mehrere unbekannte Zellen kommen je einmal und in der Reihenfolge
    ihres ersten Auftretens; ausgenommene Praefixe (501..., 2...) nie."""
    from services.official_alerts import dwd_cap

    warnings = [
        {"cells": {"188888888": "B", "501000006": "Kueste"}, "entries": []},
        {"cells": {PHANTOM: "A", "188888888": "B", SEE_ZELLE: "See"}, "entries": []},
    ]

    assert dwd_cap.unknown_cells(warnings) == ["188888888", PHANTOM]


def test_ac2_log_unknown_cells_schreibt_je_zelle_einen_eintrag(journal):
    """AC-2: ueber den echten Parser (Feed mit Phantom-Zelle in jeder Warnung)
    schreibt _log_unknown_cells genau EINEN Drift-Eintrag unknown_warncell fuer
    199999999 -- und keinen fuer See-/Kuestenzellen (Verhalten unveraendert)."""
    from services.official_alerts import dwd_cap

    warnings = _parse_fixture(_zip_mit_phantom())
    # Vorbedingung: die Phantom-Zelle steckt in mehreren Warnungen.
    assert sum(PHANTOM in w["cells"] for w in warnings) >= 2
    # Der neue Baustein liefert dieselbe Auskunft wie das Journal.
    assert dwd_cap.unknown_cells(warnings) == [PHANTOM]

    drift = [z for z in _zeilen(journal) if z.get("drift") == "unknown_warncell"]
    assert [z["zone_code"] for z in drift] == [PHANTOM], drift
    assert drift[0]["service"] == dwd_cap._SERVICE
    assert drift[0]["has_warning"] is True


# --------------------------------------------------------------------------- #
# AC-3: Meta-Test -- jede registrierte Quelle mit Zonen-Drift-Journal ist abgedeckt
# --------------------------------------------------------------------------- #

def _pruefe_dwd_cap(fixture: Path) -> list[str]:
    """Pruefroutine dwd_cap: unbekannte Zellen der Aufzeichnung (leer = gut)."""
    from services.official_alerts import dwd_cap

    return dwd_cap.unknown_cells(_parse_fixture(fixture.read_bytes()))


# Quelle (OfficialAlertSource.name) -> Nachweis. Gueltig ist ein Eintrag mit
# Aufzeichnung UND Pruefroutine, oder eine ausdrueckliche, begruendete Ausnahme.
ABDECKUNG: dict[str, dict] = {
    "dwd_cap": {"fixture": FIXTURE_ZIP, "check": _pruefe_dwd_cap, "grund": None},
    "dpc": {
        "fixture": None, "check": None,
        "grund": ("Zonen-Drift ist zonen-/bulletinbasiert (bulletin_only, geometry_only), "
                  "kein Zellabgleich eines Gesamtfeeds; abgedeckt durch "
                  "tests/tdd/test_dpc_zone_drift.py (#1434). Host auf Staging gesperrt, "
                  "keine Live-Probe moeglich."),
    },
    "meteoalarm_feed": {
        "fixture": None, "check": None,
        "grund": ("feeds.meteoalarm.org ist auf Staging BLOCKED (#1348); Aufzeichnungen "
                  "je Land liegen als JSON in tests/fixtures/meteoalarm_feed/, der "
                  "Zonenabgleich ist durch die bestehenden Drift-Tests je Land abgedeckt "
                  "(u. a. test_dwd_warnzellen_drift.py, #1681). Eigene Abdeckung folgt "
                  "mit einer neuen Aufzeichnung."),
    },
}


def _code_nennt(code: types.CodeType, name: str) -> bool:
    if name in code.co_names:
        return True
    return any(isinstance(c, types.CodeType) and _code_nennt(c, name) for c in code.co_consts)


def _fuehrt_drift_journal(module: types.ModuleType) -> bool:
    """Ruft irgendeine im Modul definierte Funktion/Methode ``log_zone_drift``?"""
    for obj in vars(module).values():
        if getattr(obj, "__module__", None) != module.__name__:
            continue
        kandidaten = [obj] if isinstance(obj, types.FunctionType) else (
            [v for v in vars(obj).values()] if isinstance(obj, type) else [])
        for k in kandidaten:
            k = getattr(k, "__func__", k)
            k = getattr(k, "fget", k)
            code = getattr(k, "__code__", None)
            if code is not None and _code_nennt(code, "log_zone_drift"):
                return True
    return False


def _drift_quellen() -> dict[str, str]:
    """Name -> Modulname aller registrierten Quellen mit Zonen-Drift-Journal."""
    from services.official_alerts import base

    out: dict[str, str] = {}
    for source in base._REGISTERED_SOURCES:
        mod = sys.modules[type(source).__module__]
        if _fuehrt_drift_journal(mod):
            out[str(source.name)] = mod.__name__
    return out


def _abdeckungsluecken(abdeckung: dict[str, dict]) -> list[str]:
    """Meldungen je Quelle ohne gueltigen Abdeckungs-Nachweis (leer = gruen)."""
    luecken: list[str] = []
    for name, modul in sorted(_drift_quellen().items()):
        eintrag = abdeckung.get(name)
        if eintrag is None:
            luecken.append(
                f"{name} ({modul}): registrierte Warnquelle mit Zonen-Drift-Journal ohne "
                "Eintrag in ABDECKUNG -- Aufzeichnung unter tests/fixtures/ plus "
                "Pruefroutine ergaenzen oder begruendete Ausnahme eintragen (#3852).")
            continue
        fixture, check, grund = eintrag.get("fixture"), eintrag.get("check"), eintrag.get("grund")
        hat_aufzeichnung = fixture is not None and Path(fixture).is_file() and callable(check)
        hat_grund = isinstance(grund, str) and grund.strip() != ""
        if not (hat_aufzeichnung or hat_grund):
            luecken.append(f"{name} ({modul}): ABDECKUNG-Eintrag ohne Aufzeichnung+Pruefroutine "
                           "und ohne Begruendung.")
    return luecken


def test_ac3_alle_registrierten_drift_quellen_sind_abgedeckt(journal):
    """AC-3: jede registrierte Quelle mit log_zone_drift steht in ABDECKUNG; jede
    Aufzeichnung besteht ihre Pruefroutine (keine unbekannte Zelle)."""
    import services.official_alerts  # noqa: F401 -- Registrierung ausloesen

    drift = _drift_quellen()
    assert "dwd_cap" in drift, f"Vorbedingung: dwd_cap nicht als Drift-Quelle erkannt: {drift}"

    luecken = _abdeckungsluecken(ABDECKUNG)
    assert luecken == [], "\n".join(luecken)

    for name in drift:
        eintrag = ABDECKUNG[name]
        if eintrag.get("fixture") is not None:
            befund = eintrag["check"](Path(eintrag["fixture"]))
            assert befund == [], f"{name}: Aufzeichnung {eintrag['fixture']} meldet Drift {befund}"


def test_ac3_gegenprobe_neue_drift_quelle_ohne_eintrag_wird_gemeldet(monkeypatch, tmp_path):
    """AC-3 Gegenprobe: eine zusaetzlich registrierte Dummy-Quelle, deren Modul
    (echte Datei) log_zone_drift fuehrt, macht den Meta-Test rot und wird
    beim Namen genannt."""
    import services.official_alerts  # noqa: F401
    from services.official_alerts import base

    (tmp_path / "dummy_warnquelle_3852.py").write_text(
        "from services.official_alerts import warn_egress\n\n"
        "class DummySource:\n"
        "    name = 'dummy_3852'\n"
        "    def covers(self, lat, lon):\n"
        "        return False\n"
        "    def fetch(self, lat, lon):\n"
        "        warn_egress.log_zone_drift('dummy_3852', 'X', True, 'unknown_zone')\n"
        "        return []\n",
        encoding="utf-8",
    )
    monkeypatch.syspath_prepend(str(tmp_path))
    dummy_mod = importlib.import_module("dummy_warnquelle_3852")
    monkeypatch.setattr(base, "_REGISTERED_SOURCES",
                        [*base._REGISTERED_SOURCES, dummy_mod.DummySource()])

    luecken = _abdeckungsluecken(ABDECKUNG)

    assert len(luecken) == 1, luecken
    assert "dummy_3852" in luecken[0]


def test_ac3_gegenprobe_eintrag_ohne_aufzeichnung_und_ohne_grund_ist_rot():
    """AC-3 Gegenprobe: ein Eintrag fuer eine registrierte Quelle ohne
    Aufzeichnung und mit leerer Begruendung zaehlt nicht als Abdeckung."""
    import services.official_alerts  # noqa: F401

    kaputt = {**ABDECKUNG, "dpc": {"fixture": None, "check": None, "grund": "   "}}

    luecken = _abdeckungsluecken(kaputt)

    assert len(luecken) == 1 and luecken[0].startswith("dpc"), luecken


# --------------------------------------------------------------------------- #
# AC-10: Live-Probe -- nur TEST_ACCESS-Hosts, Befund je Quelle, Exit-Codes
# --------------------------------------------------------------------------- #

def test_ac10_probe_quellen_nur_test_access_hosts():
    """AC-10: probe_sources() enthaelt dwd_cap mit opendata.dwd.de und der
    echten Feed-URL, nur TEST_ACCESS-Hosts aus der echten INVENTORY, keinen
    BLOCKED-Host; ALL_SOURCES kennt mindestens einen gesperrten Host, der
    herausgefiltert wird."""
    from app.egress_guard import INVENTORY, IsolationKind
    from services.official_alerts import dwd_cap

    mod = _probe_mod()
    quellen = mod.probe_sources()

    assert {"source": "dwd_cap", "host": "opendata.dwd.de", "url": dwd_cap.DWD_CAP_URL} in quellen
    for q in quellen:
        assert INVENTORY.get(q["host"]) is IsolationKind.TEST_ACCESS, q
        assert INVENTORY.get(q["host"]) is not IsolationKind.BLOCKED, q

    gesperrt = [q for q in mod.ALL_SOURCES if INVENTORY.get(q["host"]) is IsolationKind.BLOCKED]
    assert gesperrt, "ALL_SOURCES muss gesperrte Warnquellen kennen (Filter sonst unpruefbar)"
    for q in gesperrt:
        assert q not in quellen, f"gesperrter Host in der Probe-Auswahl: {q}"


def test_ac10_auswahl_folgt_der_inventory_zur_laufzeit(monkeypatch):
    """AC-10: wird opendata.dwd.de in der INVENTORY gesperrt, faellt dwd_cap aus
    der Auswahl -- die Probe liest die Freigabe, statt sie fest zu verdrahten."""
    from app import egress_guard

    mod = _probe_mod()
    monkeypatch.setitem(egress_guard.INVENTORY, "opendata.dwd.de", egress_guard.IsolationKind.BLOCKED)

    assert all(q["source"] != "dwd_cap" for q in mod.probe_sources())


def test_ac10_probe_mit_aufzeichnung_ist_ok(journal):
    """AC-10: probe(feed_bytes=Aufzeichnung) -> dwd_cap status ok, keine Zellen."""
    mod = _probe_mod()

    befund = mod.probe(feed_bytes=FIXTURE_ZIP.read_bytes())

    assert befund["dwd_cap"]["status"] == "ok", befund
    assert befund["dwd_cap"]["cells"] == []
    assert befund["dwd_cap"]["error"] is None


def test_ac10_probe_meldet_unbekannte_zelle_ohne_journal_eintrag(journal):
    """AC-10 (+ Side effects der Spec: keine Journal-Eintraege): Feed mit
    Phantom-Zelle -> status unknown mit genau dieser Zelle; die Probe schreibt
    dabei nichts ins Warn-Journal."""
    mod = _probe_mod()

    befund = mod.probe(feed_bytes=_zip_mit_phantom())

    assert befund["dwd_cap"]["status"] == "unknown", befund
    assert befund["dwd_cap"]["cells"] == [PHANTOM]
    assert _zeilen(journal) == [], "Probe hat ins Warn-Journal geschrieben"


def test_ac10_unerreichbarer_feed_ist_abruffehler():
    """AC-10: nicht erreichbare URL -> status error mit Fehlertext, keine Exception."""
    mod = _probe_mod()

    befund = mod.probe(url=DEAD_URL, timeout=1.0)

    assert befund["dwd_cap"]["status"] == "error", befund
    assert isinstance(befund["dwd_cap"]["error"], str) and befund["dwd_cap"]["error"]


def test_ac10_main_exitcodes_und_ausgabe(journal, tmp_path, capsys):
    """AC-10: main --feed-file Aufzeichnung -> 0; Feed mit Phantom -> 1 und die
    Zelle in der Ausgabe; unerreichbare URL -> 2. Ausgabe nennt die Quelle."""
    mod = _probe_mod()

    assert mod.main(["--feed-file", str(FIXTURE_ZIP)]) == 0
    out = capsys.readouterr()
    assert "dwd_cap" in out.out + out.err

    phantom_zip = tmp_path / "phantom.zip"
    phantom_zip.write_bytes(_zip_mit_phantom())
    assert mod.main(["--feed-file", str(phantom_zip)]) == 1
    out = capsys.readouterr()
    assert PHANTOM in out.out + out.err

    assert mod.main(["--url", DEAD_URL, "--timeout", "1"]) == 2
    out = capsys.readouterr()
    assert "dwd_cap" in out.out + out.err
