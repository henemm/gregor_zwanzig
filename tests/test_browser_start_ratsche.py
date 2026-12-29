"""Issue #4123: Ratsche gegen neue direkte Browserstarts (AC-4, AC-5).

SPEC: docs/specs/fast/browser-fixture-4123.md

Jede Python-Datei unter ``tests/`` und ``.claude/hooks/`` (#4167) mit direktem Browserstart (``.launch(``
oder ``sync_playwright``) muss in ``tests/browser_start_ausnahmen.txt``
stehen; eine gelistete Datei ohne direkten Start ist ebenfalls ein Fehler,
so kann die Liste nur schrumpfen. Neue Tests nutzen die Fixtures aus
``tests/helpers/browser_pool.py``.

Nicht gezaehlt werden die Dateien des Mechanismus selbst und Dateien, die
den Start nur als Skripttext fuer einen Kindprozess enthalten (``EIGENE``):
der Pool startet den gemeinsamen Browser, diese Ratsche und die Pool-Tests
enthalten die Muster nur als Text bzw. in Unterprozess-Testdateien.
"""
from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LISTE = "tests/browser_start_ausnahmen.txt"
MUSTER = re.compile(r"\.launch\(|sync_playwright")
EIGENE = frozenset({
    "tests/helpers/browser_pool.py",
    "tests/test_browser_pool.py",
    "tests/test_browser_start_ratsche.py",
    # Der Browserstart steht nur als Text eines Kindprozess-Skripts: der Test
    # prueft, dass Treiber und Browser eines Kindes nach der Frist weg sind.
    "tests/test_validator_server.py",
    # #4167: startet den einen gemeinsamen Browser der Mail-Validatoren.
    ".claude/hooks/_browser_geteilt.py",
})


def dateien_mit_browserstart(root: Path) -> set[str]:
    """Repo-relative Pfade aller ``tests/**/*.py`` und ``.claude/hooks/*.py``
    mit direktem Start."""
    treffer = set()
    dateien = [*(root / "tests").rglob("*.py"),
               *(root / ".claude" / "hooks").rglob("*.py")]
    for pfad in sorted(dateien):
        rel = pfad.relative_to(root).as_posix()
        if rel in EIGENE:
            continue
        if MUSTER.search(pfad.read_text(encoding="utf-8", errors="replace")):
            treffer.add(rel)
    return treffer


def lies_ausnahmen(root: Path) -> set[str]:
    zeilen = (root / LISTE).read_text(encoding="utf-8").splitlines()
    return {z.strip() for z in zeilen if z.strip() and not z.startswith("#")}


def verstoesse(root: Path) -> list[str]:
    """Fehlermeldungen je Datei; leer heisst: Ratsche gruen."""
    ist = dateien_mit_browserstart(root)
    liste = lies_ausnahmen(root)
    neu = [f"{p}: direkter Browserstart, nicht in {LISTE} -- "
           "Fixture browser/browser_kontext nutzen" for p in sorted(ist - liste)]
    alt = [f"{p}: steht in {LISTE}, startet aber keinen Browser mehr -- "
           "Zeile streichen" for p in sorted(liste - ist)]
    return neu + alt


def _baum(tmp_path: Path, dateien: dict[str, str], liste: list[str]) -> Path:
    for rel, inhalt in dateien.items():
        ziel = tmp_path / rel
        ziel.parent.mkdir(parents=True, exist_ok=True)
        ziel.write_text(inhalt, encoding="utf-8")
    (tmp_path / LISTE).parent.mkdir(parents=True, exist_ok=True)
    (tmp_path / LISTE).write_text("# Kopf\n" + "\n".join(liste) + "\n",
                                  encoding="utf-8")
    return tmp_path


def test_ausgangsstand_ist_gruen_und_liste_vollstaendig():
    """AC-5: die Liste enthaelt genau die heutigen Dateien mit direktem Start."""
    assert verstoesse(ROOT) == []
    assert lies_ausnahmen(ROOT) == dateien_mit_browserstart(ROOT)


def test_neue_datei_mit_launch_ausserhalb_der_liste_scheitert(tmp_path):
    """AC-4: neue Testdatei mit ``chromium.launch()`` -> Fehler mit Dateiname."""
    root = _baum(tmp_path, {
        "tests/tdd/test_alt.py": "b = p.chromium.launch()\n",
        "tests/tdd/test_neu.py": "b = p.chromium.launch(headless=True)\n",
    }, ["tests/tdd/test_alt.py"])
    fehler = verstoesse(root)
    assert len(fehler) == 1
    assert fehler[0].startswith("tests/tdd/test_neu.py: direkter Browserstart")


def test_neuer_validator_mit_eigenem_browser_scheitert(tmp_path):
    """#4167: ein Hook mit eigenem Browserstart -> Fehler mit Dateiname."""
    root = _baum(tmp_path, {
        ".claude/hooks/neuer_mail_validator.py": "b = p.chromium.launch()\n",
    }, [])
    fehler = verstoesse(root)
    assert len(fehler) == 1
    assert fehler[0].startswith(".claude/hooks/neuer_mail_validator.py: direkter")


def test_gelistete_datei_ohne_start_scheitert(tmp_path):
    """AC-4: gelistete Datei ohne direkten Start -> Fehler (Liste schrumpft)."""
    root = _baum(tmp_path, {
        "tests/tdd/test_umgestellt.py": "def test_x(browser):\n    pass\n",
        "tests/tdd/test_bleibt.py": "from playwright.sync_api import sync_playwright\n",
    }, ["tests/tdd/test_umgestellt.py", "tests/tdd/test_bleibt.py"])
    fehler = verstoesse(root)
    assert len(fehler) == 1
    assert fehler[0].startswith("tests/tdd/test_umgestellt.py: steht in")


def test_eigene_dateien_zaehlen_nicht(tmp_path):
    """Pool, Pool-Tests und Ratsche enthalten die Muster, bleiben aber aussen vor."""
    root = _baum(tmp_path, {rel: "p.chromium.launch()\n" for rel in EIGENE}, [])
    assert verstoesse(root) == []
