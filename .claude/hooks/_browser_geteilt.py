"""Ein gemeinsamer Headless-Chromium je Prozess fuer die Mail-Validatoren (#4167).

Je Browserstart bleibt am MacBook-WindowServer ein Mach-Port liegen
(henemm-infra#1019). Playwright laeuft in einem eigenen Thread: seine
asyncio-Ereignisschleife bliebe sonst im Haupt-Thread offen, und dort
scheiterten ``asyncio.run`` und jedes andere ``sync_playwright()``.

``ausfuehren(auftrag)`` ruft ``auftrag(browser)`` in diesem Thread auf.
Gestartet wird erst beim ersten Auftrag; beendet am Prozessende.
"""
from __future__ import annotations

import atexit
import os
import queue
import threading
from concurrent.futures import Future


class BrowserStartFehler(RuntimeError):
    """Chromium liess sich nicht starten."""


_sperre = threading.Lock()
_auftraege: queue.Queue | None = None
_thread: threading.Thread | None = None
_pid: int | None = None


def _arbeite(auftraege: queue.Queue) -> None:
    from playwright.sync_api import sync_playwright

    treiber = browser = None
    while (eintrag := auftraege.get()) is not None:
        auftrag, ergebnis = eintrag
        try:
            if browser is None or not browser.is_connected():
                try:
                    treiber = treiber or sync_playwright().start()
                    browser = treiber.chromium.launch(headless=True)
                except Exception as e:
                    # Treiber stoppen, damit der naechste Auftrag neu beginnt.
                    if treiber is not None:
                        treiber.stop()
                    treiber = browser = None
                    raise BrowserStartFehler(str(e)) from e
            ergebnis.set_result(auftrag(browser))
        except BaseException as e:  # an den Aufrufer weiterreichen
            ergebnis.set_exception(e)
    if browser is not None:
        browser.close()
    if treiber is not None:
        treiber.stop()


def ausfuehren(auftrag):
    global _auftraege, _thread, _pid
    with _sperre:
        if _thread is None or not _thread.is_alive() or _pid != os.getpid():
            _auftraege, _pid = queue.Queue(), os.getpid()
            _thread = threading.Thread(target=_arbeite, args=(_auftraege,), daemon=True)
            _thread.start()
        ergebnis: Future = Future()
        _auftraege.put((auftrag, ergebnis))
    return ergebnis.result()


@atexit.register
def _beenden() -> None:
    if _thread is not None and _thread.is_alive() and _pid == os.getpid():
        _auftraege.put(None)
        _thread.join(timeout=10)
