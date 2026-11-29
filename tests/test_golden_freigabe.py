"""Wächter: keine Golden-Datei ohne Freigabe-Vermerk (Issue #1996, Audit B-08).

Jede Datei unter ``tests/golden/`` (außer Python-Modulen) braucht einen Eintrag in
``tests/golden/FREIGABE.json`` mit dem SHA-256 ihres aktuellen Inhalts. Wer eine
Golden-Datei regeneriert, ohne die Freigabe zu vermerken, macht diesen Test rot.

Rot heißt: Ausgabe ansehen und nach ``docs/reference/gates_und_ratschen.md`` →
„Golden-Freigabe" freigeben — fachlich sichtbare Änderung: Vorschauseite an den PO;
rein technische: Checkliste, dann
``uv run python3 tests/golden/freigabe.py --art technisch --beleg '#NNNN'``.
Nie diesen Test aufweichen und nie die Prüfsumme von Hand nachtragen.

Regel-Budget: Prüfdatum 2027-02-27 — Fang = eine Regenerierung, die ohne den
Wächter ungeprüft als neue Baseline eingefroren worden wäre.
"""
from __future__ import annotations

import importlib.util
import json
import shutil
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
GOLDEN = REPO / "tests" / "golden"


def _modul():
    spec = importlib.util.spec_from_file_location("golden_freigabe", GOLDEN / "freigabe.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_jede_golden_datei_hat_vermerk_zum_aktuellen_inhalt():
    f = _modul()
    neu, geaendert, verwaist = f.abweichungen(f.lade())
    meldung = []
    if neu:
        meldung.append("Golden-Dateien ohne Freigabe-Vermerk:\n  " + "\n  ".join(neu))
    if geaendert:
        meldung.append(
            "Golden-Dateien regeneriert ohne neue Freigabe (Inhalt ≠ Vermerk):\n  " + "\n  ".join(geaendert)
        )
    if verwaist:
        meldung.append("Vermerke ohne Golden-Datei:\n  " + "\n  ".join(verwaist))
    assert not meldung, (
        "\n".join(meldung)
        + "\n\nAusgabe ansehen, nach docs/reference/gates_und_ratschen.md → „Golden-Freigabe“ "
        "freigeben und mit tests/golden/freigabe.py vermerken."
    )


def test_vermerke_sind_wohlgeformt():
    f = _modul()
    fehler = []
    for rel, e in f.lade()["dateien"].items():
        if e.get("art") not in f.ARTEN:
            fehler.append(f"{rel}: art {e.get('art')!r} ∉ {f.ARTEN}")
        if not f.BELEG_RE.match(str(e.get("beleg", ""))):
            fehler.append(f"{rel}: beleg {e.get('beleg')!r} ist keine Issue-/PR-Nummer")
        if not f.DATUM_RE.match(str(e.get("datum", ""))):
            fehler.append(f"{rel}: datum {e.get('datum')!r} nicht JJJJ-MM-TT")
        # „bestand“ ist der eingefrorene Einführungsstand und wird nie neu vergeben.
        if e.get("art") == "bestand" and e.get("datum") != "2026-11-29":
            fehler.append(f"{rel}: art 'bestand' nur mit Einführungsdatum 2026-11-29")
    assert not fehler, "\n".join(fehler)


BESTAND_LISTE = REPO / "tests" / "fixtures" / "golden_bestand_2026-11-29.txt"
# Eingefroren bei Einführung: die Liste darf nie wachsen oder getauscht werden.
BESTAND_LISTE_SHA256 = "15fc11a160a73a610c4f17197cf719392fdb304c7dac8b4cc40e66aeb694bf25"


def test_bestand_wird_nie_neu_vergeben():
    """„bestand“ gilt nur für die 321 Dateien des Einführungsstands; ein von Hand
    eingetragener neuer Bestandsvermerk (neue oder getauschte Datei) ist rot."""
    import hashlib

    roh = BESTAND_LISTE.read_bytes()
    assert hashlib.sha256(roh).hexdigest() == BESTAND_LISTE_SHA256, (
        "Eingefrorene Bestandsliste verändert — sie darf nie angepasst werden."
    )
    erlaubt = set(roh.decode("utf-8").split())
    f = _modul()
    fremd = sorted(
        rel for rel, e in f.lade()["dateien"].items() if e.get("art") == "bestand" and rel not in erlaubt
    )
    assert not fremd, "art 'bestand' für Dateien außerhalb des Einführungsstands:\n  " + "\n  ".join(fremd)


@pytest.fixture
def kopie(tmp_path, monkeypatch):
    """Werkzeug gegen eine Kopie des Golden-Baums (Inhalte + Manifest)."""
    f = _modul()
    ziel = tmp_path / "golden"
    shutil.copytree(GOLDEN, ziel, ignore=shutil.ignore_patterns("__pycache__"))
    monkeypatch.setattr(f, "GOLDEN_DIR", ziel)
    monkeypatch.setattr(f, "MANIFEST", ziel / "FREIGABE.json")
    return f, ziel


def test_regenerierung_ohne_freigabe_wird_erkannt_und_vermerk_heilt_sie(kopie):
    f, ziel = kopie
    rel = f.golden_dateien()[0]
    (ziel / rel).write_bytes((ziel / rel).read_bytes() + b"\n")  # „regeneriert“
    (ziel / "sms" / "neu.de.txt").write_text("neu\n", encoding="utf-8")
    (ziel / "x" / "y").mkdir(parents=True)
    (ziel / "x" / "y" / "tief.txt").write_text("tief\n", encoding="utf-8")
    neu, geaendert, verwaist = f.abweichungen(f.lade())
    assert geaendert == [rel] and neu == ["sms/neu.de.txt", "x/y/tief.txt"] and verwaist == []
    assert f.main(["--pruefen"]) == 1

    assert f.main(["--art", "technisch", "--beleg", "#1996"]) == 0
    assert f.abweichungen(f.lade()) == ([], [], [])
    eintrag = json.loads((ziel / "FREIGABE.json").read_text(encoding="utf-8"))["dateien"][rel]
    assert eintrag["art"] == "technisch" and eintrag["beleg"] == "#1996"


def test_vermerk_verlangt_art_und_beleg_und_vergibt_nie_bestand(kopie):
    f, _ = kopie
    for argv in (["--beleg", "#1996"], ["--art", "technisch"], ["--art", "technisch", "--beleg", "1996"],
                 ["--art", "bestand", "--beleg", "#1996"]):
        with pytest.raises(SystemExit):
            f.main(argv)


def test_geloeschte_golden_datei_faellt_beim_vermerk_aus_dem_manifest(kopie):
    f, ziel = kopie
    rel = f.golden_dateien()[-1]
    (ziel / rel).unlink()
    assert f.abweichungen(f.lade())[2] == [rel]
    f.main(["--art", "technisch", "--beleg", "#1996"])
    assert rel not in f.lade()["dateien"]
