"""Kontingentschutz fuer Open-Meteo-Ensemble-Abrufe (Issue #3834).

Der Ensemble-Host teilt ein Tageskontingent je IP. Ohne Schutz fragte Gregor
denselben Punkt+Tag je Trip-Lauf mehrfach ab und nach einem 429 immer wieder
neu. Dieses Modul sitzt am einzigen Netzweg
(``OpenMeteoProvider._fetch_ensemble_spread``) und bietet:

- Cache je Schluessel (Host, Punkt auf 3 Dezimalen, gerundete Hoehe,
  Datumsfenster), TTL 3 h bei Erfolg, 10 min fuer leere Antworten.
- Single-Flight: ein Lock je Schluessel, parallele Aufrufer warten.
- 429-Pause: "Daily" im Body -> bis 00:00 UTC, sonst 15 min. Persistiert als
  JSON unter ``<Datenwurzel>/diagnostics/`` (fail-open bei Fehlern).
- Genau ein Journal-Eintrag ``ensemble``/``self_throttled`` je Pause-Eintritt.
"""
from __future__ import annotations

import json
import logging
import os
import tempfile
import threading
from collections import OrderedDict
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Callable, Dict, Optional, Tuple

logger = logging.getLogger(__name__)

PAUSE_FILENAME = "ensemble_pause.json"
TTL_OK = timedelta(hours=3)
TTL_LEER = timedelta(minutes=10)
PAUSE_KURZ = timedelta(minutes=15)
MAX_EINTRAEGE = 256

_lock = threading.Lock()
_cache: "OrderedDict[Tuple, Tuple[datetime, Dict]]" = OrderedDict()
_key_locks: Dict[Tuple, threading.Lock] = {}
_pause_bis: Optional[datetime] = None
_pause_geladen = False
_clock: Optional[Callable[[], datetime]] = None


def set_clock(fn: Optional[Callable[[], datetime]]) -> None:
    """Injizierbare Uhr fuer Tests (``None`` = echte UTC-Zeit)."""
    global _clock
    _clock = fn


def _jetzt() -> datetime:
    return _clock() if _clock is not None else datetime.now(timezone.utc)


def reset() -> None:
    """Cache, Locks und Pause im SPEICHER leeren (Pausedatei bleibt)."""
    global _pause_bis, _pause_geladen
    with _lock:
        _cache.clear()
        _key_locks.clear()
        _pause_bis = None
        _pause_geladen = False


def schluessel(host: str, location: Any, start: Optional[datetime],
               end: Optional[datetime]) -> Tuple:
    """Cache-Schluessel: exakte Gleichheit, keine Covers-Regel (#1983)."""
    elev = getattr(location, "elevation_m", None)
    return (
        host,
        round(float(location.latitude), 3),
        round(float(location.longitude), 3),
        int(round(elev)) if elev is not None else None,
        start.strftime("%Y-%m-%d") if start else None,
        end.strftime("%Y-%m-%d") if end else None,
    )


def _pause_pfad() -> Path:
    from app.loader import get_data_root

    return get_data_root() / "diagnostics" / PAUSE_FILENAME


def _pause_aus_datei() -> Optional[datetime]:
    """Pause aus der Datei lesen; jeder Fehler -> ``None`` (fail-open)."""
    try:
        pfad = _pause_pfad()
        if not pfad.exists():
            return None
        daten = json.loads(pfad.read_text())
        bis = datetime.fromisoformat(daten["until"])
        if bis.tzinfo is None:
            return None
        return bis
    except Exception as e:  # noqa: BLE001 -- fail-open
        logger.warning("Ensemble-Pausedatei unlesbar, ignoriert: %s", e)
        return None


def _pause_schreiben(bis: datetime, detail: str) -> None:
    """Atomar per Temp-Datei + Ersetzen; Fehler werden geschluckt."""
    try:
        pfad = _pause_pfad()
        pfad.parent.mkdir(parents=True, exist_ok=True)
        fd, tmp = tempfile.mkstemp(dir=str(pfad.parent), prefix=".ensemble_pause.")
        with os.fdopen(fd, "w") as f:
            json.dump({"until": bis.isoformat(), "detail": detail}, f)
        os.replace(tmp, pfad)
    except Exception as e:  # noqa: BLE001 -- fail-open
        logger.warning("Ensemble-Pausedatei nicht schreibbar: %s", e)


def pausiert() -> bool:
    """True, solange eine 429-Pause aktiv ist (Datei einmal je Reset lesen)."""
    global _pause_bis, _pause_geladen
    with _lock:
        if not _pause_geladen:
            _pause_bis = _pause_aus_datei()
            _pause_geladen = True
        return _pause_bis is not None and _jetzt() < _pause_bis


def melde_429(body: str) -> None:
    """429 erhalten: Pause setzen; Journal NUR beim Eintritt (nicht verlaengern)."""
    global _pause_bis, _pause_geladen
    from providers.enrichment_health import (
        OUTCOME_SELF_THROTTLED, PATH_ENSEMBLE, log_enrichment_call,
    )
    from services.forecast_budget import sekunden_bis_utc_mitternacht

    jetzt = _jetzt()
    taeglich = "daily" in (body or "").lower()
    if taeglich:
        bis = jetzt + timedelta(seconds=sekunden_bis_utc_mitternacht(jetzt))
    else:
        bis = jetzt + PAUSE_KURZ
    detail = "429_daily" if taeglich else "429_short"
    with _lock:
        if _pause_bis is not None and jetzt < _pause_bis:
            return
        _pause_bis = bis
        _pause_geladen = True
    _pause_schreiben(bis, detail)
    log_enrichment_call(PATH_ENSEMBLE, OUTCOME_SELF_THROTTLED, detail=detail)


def _aus_cache(key: Tuple) -> Optional[Dict]:
    with _lock:
        eintrag = _cache.get(key)
        if eintrag is None:
            return None
        ablauf, wert = eintrag
        if _jetzt() >= ablauf:
            del _cache[key]
            return None
        _cache.move_to_end(key)  # LRU: Treffer zaehlt als Nutzung
        return dict(wert)


def _in_cache(key: Tuple, wert: Dict) -> None:
    ttl = TTL_OK if wert else TTL_LEER
    with _lock:
        _cache[key] = (_jetzt() + ttl, dict(wert))
        _cache.move_to_end(key)
        while len(_cache) > MAX_EINTRAEGE:
            _cache.popitem(last=False)


def _key_lock(key: Tuple) -> threading.Lock:
    with _lock:
        return _key_locks.setdefault(key, threading.Lock())


def _key_lock_freigeben(key: Tuple, lock: threading.Lock) -> None:
    """Lock nach dem Abruf entfernen, damit ``_key_locks`` nicht waechst.
    Sicher wegen des Double-Checks: Wartende halten noch die Referenz, neue
    Aufrufer finden das Ergebnis im Cache."""
    with _lock:
        if _key_locks.get(key) is lock:
            del _key_locks[key]


def _single_flight(key: Tuple, laden: Callable[[], Dict]) -> Dict:
    treffer = _aus_cache(key)  # Double-Check nach dem Warten
    if treffer is not None:
        return treffer
    if pausiert():
        return {}
    wert = laden()
    if not pausiert():  # 429-Ergebnis nicht cachen
        _in_cache(key, wert)
    return dict(wert)


def abrufen(key: Tuple, laden: Callable[[], Dict]) -> Dict:
    """Gecachter Single-Flight-Abruf; in der Pause ``{}`` ohne Netzaufruf."""
    treffer = _aus_cache(key)
    if treffer is not None:
        return treffer
    lock = _key_lock(key)
    try:
        with lock:
            return _single_flight(key, laden)
    finally:
        _key_lock_freigeben(key, lock)
