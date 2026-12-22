"""
Issue #338 — Gemeinsames Open-Meteo-Abruf-Logging (Diagnose).

Konsolidiert die Logging-Logik, die ursprünglich in
`src/providers/openmeteo.py` lag (Commit bd8e1e2), an EINER Stelle, damit beide
Python-Ausgangspunkte (OpenMeteoProvider + GeoSphereProvider) denselben Zähler
befüllen (DRY). Reine Observability, fail-soft — Diagnose darf einen Abruf NIE
beeinträchtigen.

Append-only JSONL nach `diagnostics_path()` — `<Datenwurzel>/diagnostics/`,
aufgelöst über `app.loader.get_data_root()` (#1633).
"""
from __future__ import annotations

import contextvars
import json
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterator, List, Optional, Tuple

from utils.journal_rotation import rotate_if_needed

# Test-Override (Path) oder None. Issue #1633: der Pfad wird bei JEDEM Zugriff
# über `diagnostics_path()` aufgelöst, nie beim Import — eine Modul-Konstante mit
# Initialisierer bindet vor jeder Testfixture und ignoriert `GZ_DATA_DIR`.
DIAGNOSTICS_PATH: Optional[Path] = None

# Issue #2883: groessenbasierte Rotation mit genau EINER Vorgaenger-Generation
# (``<journal>.1``, Muster #2224). Zur Aufrufzeit gelesen, in Tests per
# ``monkeypatch`` ueberschreibbar.
OPENMETEO_JOURNAL_MAX_BYTES = 8 * 1024 * 1024


def diagnostics_path() -> Path:
    """Zielpfad des Open-Meteo-Diagnosejournals, bei jedem Zugriff aufgelöst."""
    if DIAGNOSTICS_PATH is not None:
        return Path(DIAGNOSTICS_PATH)
    from app.loader import get_data_root

    return Path(get_data_root()) / "diagnostics" / "openmeteo_calls.jsonl"

# Mapping Aufrufer-Funktionsname (im Stack) -> Diagnose-Quelle.
# Reihenfolge = Priorität (äußerste/spezifischste Quelle zuerst).
# F002-Fix (#338): Vorschau-Einstiegsfunktionen weit oben — die Vorschau ist die
# äußerste Quelle, ihre gesamte Last soll als "vorschau" erfasst werden.
# Issue #338 (Erweiterung): _fetch_openmeteo_clouds GANZ OBEN — der
# Geosphere-Clouds-Pfad ist die spezifischste Quelle und darf nicht von
# "vergleich"/"briefing"-Frames im Stack überdeckt werden.
_CALL_SOURCE_MARKERS: List[Tuple[str, str]] = [
    ("_fetch_openmeteo_clouds", "geosphere_clouds"),
    ("render_sms_preview", "vorschau"),
    ("_fetch_fresh_weather", "alarm"),
    ("_build_stage_trend", "trend"),
    ("_enrich_ensemble_for_trip", "ensemble"),
    ("_fetch_ensemble_spread", "ensemble"),
    ("_fetch_uv_data", "uv"),
    ("_fetch_night_weather", "briefing_nacht"),
    ("_fetch_weather", "briefing"),
    ("compare", "vergleich"),
]


# Issue #1765 Scheibe B1: ausdruecklich gesetzte Quelle des AKTUELLEN
# Verarbeitungspfads. Die Marker-Liste oben liest den Aufruf-Stapel des
# AUSFUEHRENDEN Threads -- wandert die Arbeit in einen eigenen Thread
# (ThreadPoolExecutor), taucht dort keiner der 10 Marker mehr auf und das
# Journal bucht faelschlich "unbekannt" (belegt: 7,4 % der Eintraege).
# ``ContextVar`` isoliert korrekt ueber Threads/Tasks (Vorbild:
# official_alerts/warn_egress.py:55-57): ein neuer Thread startet mit leerem
# Kontext, ein anderswo aktiver Override faerbt also nicht auf ihn ab.
_call_source_override: contextvars.ContextVar[Optional[str]] = contextvars.ContextVar(
    "gz_call_source_override", default=None
)


@contextmanager
def override_call_source(source: str) -> Iterator[None]:
    """Setzt die Diagnose-Quelle fuer den aktuellen Verarbeitungspfad und nimmt
    sie am Ende des Blocks wieder zurueck.

    Das Zuruecksetzen ist Pflicht, nicht Kosmetik: ein ``ThreadPoolExecutor``
    verwendet seine Threads wieder -- ein stehengebliebener Wert vererbte die
    Quelle in eine spaetere, fachlich ANDERE Anfrage.
    """
    token = _call_source_override.set(source)
    try:
        yield
    finally:
        _call_source_override.reset(token)


def resolve_call_source() -> str:
    """Issue #338: Diagnose-Quelle aus den Aufrufer-Frame-Namen ableiten.

    Issue #1765 B1: Ein ausdruecklich gesetzter Override (``override_call_source``)
    geht VOR -- er ist die einzige Quelle, die einen Threadwechsel ueberlebt.
    Ohne Override bleibt es unveraendert bei den 10 Namens-Markern.
    """
    override = _call_source_override.get()
    if override is not None:
        return override

    import inspect

    names = [f.function for f in inspect.stack()[:25]]
    for marker, source in _CALL_SOURCE_MARKERS:
        if any(marker in n for n in names):
            return source
    return "unbekannt"


def log_api_call(
    endpoint: str,
    status: Optional[int],
    error: Optional[str] = None,
    path: Optional[Path] = None,
) -> None:
    """
    Issue #338: Einen ausgehenden Open-Meteo-Abruf protokollieren (fail-soft).

    Hängt eine JSONL-Zeile (ts, endpoint, status, source, error) an
    `diagnostics_path()` an. Jeder Fehler wird geschluckt — Diagnose darf den
    Abruf NIE beeinträchtigen.

    Issue #3834: ein uebergebenes ``path`` hat Vorrang vor
    `diagnostics_path()` — so reichen Aufrufer einen Override durch, ohne den
    Modul-Global umzuschalten (Thread-Race bei parallelem Loggen).
    """
    try:
        path = Path(path) if path is not None else diagnostics_path()
        path.parent.mkdir(parents=True, exist_ok=True)
        rotate_if_needed(path, OPENMETEO_JOURNAL_MAX_BYTES)
        line = json.dumps({
            "ts": datetime.now(timezone.utc).isoformat(),
            "endpoint": endpoint,
            "status": status,
            "source": resolve_call_source(),
            "error": error,
        })
        with path.open("a") as fh:
            fh.write(line + "\n")
    except Exception:
        pass  # Diagnose darf den Abruf NIE beeinträchtigen
