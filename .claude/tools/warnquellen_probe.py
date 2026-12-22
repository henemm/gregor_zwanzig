#!/usr/bin/env python3
"""Live-Probe Warnquellen-Zonenabdeckung (#3852). Nur lesend.

Holt den Gesamtfeed jeder Warnquelle, deren Host auf Staging erreichbar ist
(``app.egress_guard.INVENTORY`` = ``TEST_ACCESS``, heute nur ``dwd_cap`` /
``opendata.dwd.de``), ueber URL und Parser des Quellmoduls und prueft mit
``dwd_cap.unknown_cells``, ob jede Warnzelle der eingecheckten Zonenkarte
bekannt ist. Gesperrte Warn-Hosts werden nie angesprochen. Die Probe schreibt
nichts ins Warn-Journal (Parser-Journal wird in ein Wegwerf-Verzeichnis gelenkt).

Aufruf (braucht die Projekt-venv):
    uv run python3 .claude/tools/warnquellen_probe.py [--url URL] [--timeout S] [--feed-file ZIP] [--json]

Exit 0 = keine unbekannte Zelle, 1 = unbekannte Zelle(n), 2 = Netz-/Abruffehler
(Zonenpruefung nicht erbracht).
"""
from __future__ import annotations

import argparse
import json
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))

import httpx  # noqa: E402

from app import egress_guard  # noqa: E402
from services.official_alerts import dwd_cap, meteoalarm_feed, warn_egress  # noqa: E402

# Alle Warnquellen mit Zonenkarte; die Auswahl filtert zur Laufzeit gegen die
# INVENTORY. Gesperrte Hosts stehen bewusst mit drin (Filter pruefbar, AC-10).
ALL_SOURCES: list[dict] = [
    {"source": "dwd_cap", "host": "opendata.dwd.de", "url": dwd_cap.DWD_CAP_URL},
    {"source": "meteoalarm_feed", "host": "feeds.meteoalarm.org",
     "url": meteoalarm_feed.FEED_BASE_URL},
]


def probe_sources() -> list[dict]:
    """Quellen, deren Host in der INVENTORY als TEST_ACCESS steht."""
    return [q for q in ALL_SOURCES
            if egress_guard.INVENTORY.get(q["host"]) is egress_guard.IsolationKind.TEST_ACCESS]


def _parse_ohne_journal(data: bytes) -> list[dict]:
    """Echter Parser ``dwd_cap._parse_zip``; sein Drift-Journal landet in einer
    Wegwerf-Datei, damit die Probe kein Warn-Journal beschreibt."""
    alt = warn_egress.WARN_CALLS_PATH_OVERRIDE
    with tempfile.TemporaryDirectory() as tmp:
        warn_egress.WARN_CALLS_PATH_OVERRIDE = Path(tmp) / "probe_journal.jsonl"
        try:
            return dwd_cap._parse_zip(httpx.Response(200, content=data))
        finally:
            warn_egress.WARN_CALLS_PATH_OVERRIDE = alt


def _probe_dwd_cap(url: str | None, timeout: float | None, feed_bytes: bytes | None) -> dict:
    try:
        if feed_bytes is None:
            resp = httpx.get(url or dwd_cap.DWD_CAP_URL, timeout=timeout or dwd_cap.TIMEOUT)
            resp.raise_for_status()
            feed_bytes = resp.content
        cells = dwd_cap.unknown_cells(_parse_ohne_journal(feed_bytes))
    except Exception as exc:  # noqa: BLE001 -- jeder Abruf-/Lesefehler = nicht erbracht
        return {"status": "error", "cells": [], "error": f"{type(exc).__name__}: {exc}"}
    return {"status": "unknown" if cells else "ok", "cells": cells, "error": None}


_CHECKS = {"dwd_cap": _probe_dwd_cap}


def probe(url: str | None = None, timeout: float | None = None,
          feed_bytes: bytes | None = None) -> dict:
    """Befund je ausgewaehlter Quelle: {"status": ok|unknown|error, "cells", "error"}."""
    return {q["source"]: _CHECKS[q["source"]](url, timeout, feed_bytes)
            for q in probe_sources() if q["source"] in _CHECKS}


def exit_code(befund: dict) -> int:
    if any(b["status"] == "unknown" for b in befund.values()):
        return 1
    if not befund or any(b["status"] == "error" for b in befund.values()):
        return 2
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--url", default=None, help="Feed-URL ueberschreiben")
    ap.add_argument("--timeout", type=float, default=None, help="Zeitlimit in Sekunden")
    ap.add_argument("--feed-file", type=Path, default=None, help="lokale Feed-Datei statt Abruf")
    ap.add_argument("--json", action="store_true",
                    help="Befund als JSON auf stdout (fuer staging_gate, #3852)")
    args = ap.parse_args(argv)
    feed = args.feed_file.read_bytes() if args.feed_file is not None else None
    befund = probe(url=args.url, timeout=args.timeout, feed_bytes=feed)
    if args.json:
        print(json.dumps(befund))
        return exit_code(befund)
    if not befund:
        print("Keine auf Staging erreichbare Warnquelle -- Zonenpruefung nicht erbracht.")
    for name, b in befund.items():
        if b["status"] == "ok":
            print(f"{name}: ok, keine unbekannte Warnzelle")
        elif b["status"] == "unknown":
            print(f"{name}: UNBEKANNTE Warnzellen: {', '.join(b['cells'])}")
        else:
            print(f"{name}: Abruffehler ({b['error']}) -- Zonenpruefung nicht erbracht",
                  file=sys.stderr)
    return exit_code(befund)


if __name__ == "__main__":
    sys.exit(main())
