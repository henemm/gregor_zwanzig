"""Issue #4123: ein gemeinsamer Browser je Testlauf (AC-1..AC-3).

SPEC: docs/specs/fast/browser-fixture-4123.md

Das Verhalten der Fixtures und des Zaehlers wird in einem echten
Unterprozess-pytest-Lauf mit echtem Chromium geprueft: nur dort ist die
Zahl der Browserstarts des Laufs eindeutig (im Hauptlauf zaehlen alle
anderen Testdateien mit) und die Reihenfolge zweier Tests garantiert (unter
xdist koennten zwei Tests auf verschiedenen Workern landen).
"""
from __future__ import annotations

import os
import re
import subprocess
import sys
import textwrap
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
PLUGIN = "tests.helpers.browser_pool"


def _lauf(tmp_path: Path, dateien: dict[str, str], *extra: str,
          max_starts: str | None = None,
          plugin: str = PLUGIN) -> subprocess.CompletedProcess:
    """Schreibt die Testdateien nach ``tmp_path`` und laesst sie in einem
    eigenen pytest-Prozess mit dem Browser-Pool-Plugin laufen."""
    for name, inhalt in dateien.items():
        (tmp_path / name).write_text(textwrap.dedent(inhalt), encoding="utf-8")
    env = dict(os.environ)
    env.pop("BROWSER_START_MAX", None)
    env.pop("PYTEST_ADDOPTS", None)
    env["PYTHONPATH"] = str(ROOT)
    if max_starts is not None:
        env["BROWSER_START_MAX"] = max_starts
    befehl = [sys.executable, "-m", "pytest", "-p", plugin,
              "-p", "no:cacheprovider", "--rootdir", str(tmp_path),
              *extra, *dateien]
    return subprocess.run(befehl, cwd=tmp_path, env=env, capture_output=True,
                          text=True, timeout=240)


def _starts(ausgabe: str) -> dict[str, int]:
    zeile = next(z for z in ausgabe.splitlines() if z.startswith("Browserstarts:"))
    return {art: int(n) for art, n in re.findall(r"(\w+)=(\d+)", zeile)}


ZWEI_TESTS_GEMEINSAM = """
    GESEHEN = []

    def test_erster(browser):
        GESEHEN.append(browser)

    def test_zweiter(browser, browser_fuer):
        assert browser is GESEHEN[0]
        assert browser_fuer("chromium") is browser
"""


@pytest.mark.timeout(300)
def test_zwei_tests_teilen_einen_browser_und_zaehler_zeigt_einen_start(tmp_path):
    """AC-1: zwei Tests mit ``browser`` bekommen dasselbe Objekt, gezaehlt
    wird genau ein Chromium-Start; die Grenze 1 haelt der Lauf ein."""
    lauf = _lauf(tmp_path, {"test_gemeinsam.py": ZWEI_TESTS_GEMEINSAM},
                 max_starts="1")
    assert lauf.returncode == 0, lauf.stdout[-3000:] + lauf.stderr[-2000:]
    assert "2 passed" in lauf.stdout
    assert _starts(lauf.stdout) == {"chromium": 1}


KONTEXT_TESTS = """
    VORGAENGER = []

    def test_erster(browser_kontext):
        browser_kontext.add_cookies(
            [{"name": "spur", "value": "1", "url": "https://example.invalid"}])
        browser_kontext.new_page().set_content("<p>alt</p>")
        VORGAENGER.append(browser_kontext)

    def test_zweiter(browser_kontext):
        import pytest
        from playwright.sync_api import Error
        alt = VORGAENGER[0]
        assert browser_kontext is not alt
        with pytest.raises(Error):
            alt.new_page()
        assert browser_kontext.cookies() == []
        assert browser_kontext.pages == []
"""


@pytest.mark.timeout(300)
def test_kontext_wird_geschlossen_und_naechster_ist_leer(tmp_path):
    """AC-2: der Kontext eines Tests ist nach seinem Ende geschlossen, der
    naechste Test bekommt einen neuen Kontext ohne Cookies und Seiten."""
    lauf = _lauf(tmp_path, {"test_kontext.py": KONTEXT_TESTS})
    assert lauf.returncode == 0, lauf.stdout[-3000:] + lauf.stderr[-2000:]
    assert "2 passed" in lauf.stdout
    assert _starts(lauf.stdout) == {"chromium": 1}


SCHLEIFE_FREI_NACH_POOL = {
    "test_a_pool.py": """
    def test_nutzt_pool(browser):
        browser.new_page().close()
    """,
    "test_b_danach.py": """
    import asyncio
    from playwright.sync_api import sync_playwright

    def test_asyncio_run_geht_nach_dem_pool():
        async def eins():
            return 1
        assert asyncio.run(eins()) == 1

    def test_eigenes_sync_playwright_geht_nach_dem_pool():
        with sync_playwright() as p:
            assert p.chromium.name == "chromium"
    """,
}


@pytest.mark.timeout(300)
def test_nach_dem_pool_laufen_asyncio_run_und_fremdes_sync_playwright(tmp_path):
    """AC-6: der Pool darf in anderen Testdateien desselben Prozesses weder
    ``asyncio.run`` noch ein eigenes ``sync_playwright()`` blockieren."""
    lauf = _lauf(tmp_path, SCHLEIFE_FREI_NACH_POOL, "-p", "no:randomly")
    assert lauf.returncode == 0, lauf.stdout[-3000:] + lauf.stderr[-2000:]
    assert "3 passed" in lauf.stdout


ZWEI_DIREKTE_STARTS = """
    from playwright.sync_api import sync_playwright

    def test_startet_zweimal():
        with sync_playwright() as p:
            for _ in range(2):
                p.chromium.launch().close()
"""


@pytest.mark.timeout(300)
def test_abschlusszeile_zaehlt_starts_je_art_mit_datei(tmp_path):
    """AC-3: die Abschlusszeile nennt die Starts je Browserart, der Zaehler
    nennt die aufrufende Datei; ohne Grenze bleibt der Lauf gruen."""
    lauf = _lauf(tmp_path, {"test_direkt.py": ZWEI_DIREKTE_STARTS})
    assert lauf.returncode == 0, lauf.stdout[-3000:] + lauf.stderr[-2000:]
    assert _starts(lauf.stdout) == {"chromium": 2}
    assert "test_direkt.py" in lauf.stdout


@pytest.mark.timeout(300)
def test_grenze_eins_laesst_lauf_mit_zwei_starts_scheitern(tmp_path):
    """AC-3: mit ``BROWSER_START_MAX=1`` scheitert ein Lauf mit zwei
    Chromium-Starts, obwohl der Test selbst gruen ist."""
    lauf = _lauf(tmp_path, {"test_direkt.py": ZWEI_DIREKTE_STARTS},
                 max_starts="1")
    assert "1 passed" in lauf.stdout
    assert lauf.returncode != 0, lauf.stdout[-3000:]
    assert "BROWSER_START_MAX" in lauf.stdout
    assert _starts(lauf.stdout) == {"chromium": 2}


@pytest.mark.timeout(300)
def test_xdist_ein_browser_je_worker_und_summe_im_controller(tmp_path):
    """xdist: je Worker hoechstens ein Start, der Controller druckt die Summe."""
    zwei = """
        def test_eins(browser):
            assert browser.is_connected()

        def test_zwei(browser):
            assert browser.is_connected()
    """
    dateien = {"test_a.py": zwei, "test_b.py": zwei}
    lauf = _lauf(tmp_path, dateien, "-n", "2")
    assert lauf.returncode == 0, lauf.stdout[-3000:] + lauf.stderr[-2000:]
    assert "4 passed" in lauf.stdout
    assert 1 <= _starts(lauf.stdout).get("chromium", 0) <= 2


HAUPTLAUF_KONTEXT = """
    def test_kontext(browser_kontext):
        seite = browser_kontext.new_page()
        seite.set_content("<p id='x'>da</p>")
        assert seite.inner_text("#x") == "da"
"""


@pytest.mark.timeout(300)
def test_fixture_ueber_tests_conftest_eingebunden(tmp_path):
    """Einbindung: allein ``tests/conftest.py`` (ohne ``-p`` auf den Pool)
    stellt die Fixtures bereit. Bewusst im Unterprozess: im Hauptlauf darf
    kein Pool-Browser offen bleiben, sonst scheitern spaetere Tests mit
    eigenem ``sync_playwright()`` an der laufenden Sync-Schleife."""
    lauf = _lauf(tmp_path, {"test_einbindung.py": HAUPTLAUF_KONTEXT},
                 plugin="tests.conftest")
    assert lauf.returncode == 0, lauf.stdout[-3000:] + lauf.stderr[-2000:]
    assert "1 passed" in lauf.stdout
    assert _starts(lauf.stdout) == {"chromium": 1}


# --------------------------------------------------------------------------
# #4167: die Mail-Validatoren teilen sich einen Browser je Prozess
# --------------------------------------------------------------------------

_VALIDATOR_SKRIPT = r'''
import asyncio, importlib.util, sys
sys.path.insert(0, ".")
from tests.helpers import browser_pool
browser_pool.installiere_zaehler()

def lade(name):
    spec = importlib.util.spec_from_file_location(
        name, ".claude/hooks/briefing_mail_validator.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod

ok = ('<html><body><table data-table="resp"><tr><td>08:00</td></tr>'
      '</table></body></html>')
for mod in (lade("bmv_a"), lade("bmv_b")):
    for _ in range(2):
        assert mod._check_rendered(ok) == []
    assert any("keine Wetterdaten-Tabelle" in f
               for f in mod._check_rendered("<html><body>leer</body></html>"))
print("STARTS", browser_pool.starts_je_art())

# Haupt-Thread bleibt frei von der Playwright-Ereignisschleife.
asyncio.run(asyncio.sleep(0))
from playwright.sync_api import sync_playwright
with sync_playwright():
    pass
print("HAUPTTHREAD frei")

# Abgestuerzter Browser wird beim naechsten Aufruf ersetzt.
import _browser_geteilt
_browser_geteilt.ausfuehren(lambda browser: browser.close())
assert lade("bmv_c")._check_rendered(ok) == []
print("NEUSTART", browser_pool.starts_je_art())
'''


def test_validator_startet_einen_browser_je_prozess():
    """#4167: viele Pruefungen, auch ueber mehrere Modul-Instanzen, teilen
    sich einen Browser; der Prozess endet danach von selbst."""
    res = subprocess.run(
        [sys.executable, "-c", _VALIDATOR_SKRIPT], cwd=ROOT,
        capture_output=True, text=True, timeout=120,
    )
    assert res.returncode == 0, res.stdout + res.stderr
    assert "STARTS {'chromium': 1}" in res.stdout
    assert "HAUPTTHREAD frei" in res.stdout
    assert "NEUSTART {'chromium': 2}" in res.stdout
