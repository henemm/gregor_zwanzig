"""pytest-Plugin: ein gemeinsamer Browser je Testlauf (Issue #4123).

SPEC: docs/specs/fast/browser-fixture-4123.md

Anlass: je Browserstart bleibt am MacBook-WindowServer ein Mach-Port liegen
(henemm-infra#1019). Deshalb:

* Fixtures ``browser`` (Chromium) und ``browser_fuer(name)``: genau ein
  Browser je Testdatei (Modul-Scope, Start erst bei Bedarf) und Browserart,
  statt einer je Test. ``browser_kontext`` gibt je Test einen frischen
  Kontext und schliesst ihn danach.
  Bewusst Modul- und nicht Session-Scope: ein gestartetes Sync-Playwright
  haelt im Haupt-Thread eine laufende asyncio-Schleife offen; solange sie
  lebt, scheitern im selben Prozess jedes ``asyncio.run`` und jedes andere
  ``sync_playwright()`` (die Validatoren aus ``.claude/hooks`` laufen in
  Tests im Prozess). Mit dem Ende der Testdatei wird Playwright gestoppt.
* Zaehler: jeder ``BrowserType.launch``-Aufruf im Prozess (sync und async)
  wird mit Browserart und aufrufender Datei gezaehlt; der Wrapper reicht
  Argumente und Ergebnis unveraendert durch. Die Abschlusszeile lautet
  ``Browserstarts: chromium=N ...``; unter xdist sammelt der Controller die
  Zahlen der Worker ein.
* ``BROWSER_START_MAX=<n>``: der Lauf scheitert, wenn eine Browserart mehr
  als n-mal gestartet wurde.

Eingebunden ueber ``pytest_plugins`` in ``tests/conftest.py``.
"""
from __future__ import annotations

import functools
import os
import sys
from collections import Counter
from pathlib import Path

import pytest

# (Browserart, aufrufende Datei) -> Zahl der Starts in diesem Prozess bzw.
# (im xdist-Controller) Summe ueber alle Worker.
_STARTS: Counter[tuple[str, str]] = Counter()
_WORKEROUTPUT_KEY = "browser_starts_4123"
_MAX_ENV = "BROWSER_START_MAX"
_PLAYWRIGHT_DIR = None


def _playwright_dir() -> str:
    global _PLAYWRIGHT_DIR
    if _PLAYWRIGHT_DIR is None:
        import playwright
        _PLAYWRIGHT_DIR = str(Path(playwright.__file__).resolve().parent)
    return _PLAYWRIGHT_DIR


def _aufrufende_datei() -> str:
    """Erste Datei ausserhalb von Playwright und diesem Wrapper im Stack."""
    frame = sys._getframe(2)
    pw_dir = _playwright_dir()
    while frame is not None:
        datei = str(Path(frame.f_code.co_filename).resolve())
        if not datei.startswith(pw_dir):
            try:
                return Path(datei).relative_to(Path.cwd()).as_posix()
            except ValueError:
                return datei
        frame = frame.f_back
    return "?"


def _zaehlender_wrapper(original):
    @functools.wraps(original)
    def launch(self, *args, **kwargs):
        _STARTS[(self.name, _aufrufende_datei())] += 1
        return original(self, *args, **kwargs)

    launch._browser_pool_original = original
    return launch


def installiere_zaehler() -> None:
    """Ersetzt ``BrowserType.launch`` (sync und async) genau einmal."""
    from playwright.async_api import BrowserType as AsyncBrowserType
    from playwright.sync_api import BrowserType as SyncBrowserType

    for klasse in (SyncBrowserType, AsyncBrowserType):
        if not hasattr(klasse.launch, "_browser_pool_original"):
            klasse.launch = _zaehlender_wrapper(klasse.launch)


def starts_je_art() -> dict[str, int]:
    summe: Counter[str] = Counter()
    for (art, _datei), n in _STARTS.items():
        summe[art] += n
    return dict(sorted(summe.items()))


def _grenze() -> int | None:
    wert = os.environ.get(_MAX_ENV, "").strip()
    return int(wert) if wert else None


def _ueberschritten() -> dict[str, int]:
    grenze = _grenze()
    if grenze is None:
        return {}
    return {art: n for art, n in starts_je_art().items() if n > grenze}


# --------------------------------------------------------------------------
# Hooks
# --------------------------------------------------------------------------

def pytest_configure(config):
    installiere_zaehler()


@pytest.hookimpl(optionalhook=True)
def pytest_testnodedown(node, error):
    """xdist-Controller: Zahlen eines beendeten Workers aufsummieren."""
    for eintrag in getattr(node, "workeroutput", {}).get(_WORKEROUTPUT_KEY, []):
        art, datei, n = eintrag
        _STARTS[(art, datei)] += n


@pytest.hookimpl(tryfirst=True)
def pytest_sessionfinish(session, exitstatus):
    config = session.config
    if hasattr(config, "workerinput"):
        config.workeroutput[_WORKEROUTPUT_KEY] = [
            [art, datei, n] for (art, datei), n in _STARTS.items()]
        return
    if _ueberschritten() and session.exitstatus == pytest.ExitCode.OK:
        session.exitstatus = pytest.ExitCode.TESTS_FAILED


def pytest_terminal_summary(terminalreporter, exitstatus, config):
    if hasattr(config, "workerinput"):
        return
    je_art = starts_je_art()
    teile = " ".join(f"{art}={n}" for art, n in je_art.items()) or "keine"
    terminalreporter.write_line(f"Browserstarts: {teile}")
    for (art, datei), n in sorted(_STARTS.items(), key=lambda e: -e[1]):
        terminalreporter.write_line(f"  {art} {n}x {datei}")
    zuviel = _ueberschritten()
    if zuviel:
        terminalreporter.write_line(
            f"FEHLER: {_MAX_ENV}={_grenze()} ueberschritten: "
            + " ".join(f"{art}={n}" for art, n in zuviel.items()), red=True)


# --------------------------------------------------------------------------
# Fixtures
# --------------------------------------------------------------------------

@pytest.fixture(scope="module")
def browser_fuer():
    """``browser_fuer(name)`` -> der eine Browser dieser Art je Testdatei."""
    from playwright.sync_api import sync_playwright

    laufend = {}
    browser = {}

    def holen(name: str = "chromium"):
        if name not in browser:
            if "pw" not in laufend:
                laufend["pw"] = sync_playwright().start()
            browser[name] = getattr(laufend["pw"], name).launch()
        return browser[name]

    yield holen
    for b in browser.values():
        b.close()
    if "pw" in laufend:
        laufend["pw"].stop()


@pytest.fixture(scope="module")
def browser(browser_fuer):
    """Der gemeinsame Chromium-Browser der Testdatei."""
    return browser_fuer("chromium")


@pytest.fixture
def browser_kontext(browser):
    """Frischer Kontext je Test; wird nach dem Test geschlossen."""
    kontext = browser.new_context()
    yield kontext
    kontext.close()
