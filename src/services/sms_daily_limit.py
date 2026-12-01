"""SMS-/Premium-SMS-Tageslimit je Nutzer (Issue #2412, Scheibe S4a, Epic #2138).

Deckelt den taeglichen Versand ueber die Kanaele SMS und Premium-SMS je
Nutzer, damit ein einzelnes Nutzerkonto keine unbegrenzten Versandkosten
verursacht. Briefing- und Alarm-SMS werden je Kanal in EINEM Zaehler
zusammengezaehlt, mit einer festen Reserve fuer Alarme (die Empfangslage
unterwegs ist unvorhersehbar -- jeder Kanal muss jede Frage beantworten
koennen, CLAUDE.md PO-Korrektur 2026-09-05).

ADR-0116 (Issue #2961 Welle 2): Antworten auf eingehende Befehle
(``purpose="reply"``) zaehlen in einen EIGENEN Zaehler ``<kind>_reply`` mit
eigener Grenze. Ein erschoepftes Antwort-Kontingent sperrt keine Alarme und
umgekehrt. Bestehende Zaehlerdateien ohne dieses Feld bleiben lesbar (fehlend
= 0, tolerantes Lesen statt Migration). Dieselbe Datei traegt auch den
Tageszaehler der Aenderungs-Mitteilungen (``reserve_daily_slot``).

SPEC: docs/specs/modules/sms_daily_limit.md (AC-1..AC-10)

Muster (Sidecar-Lock + atomares tempfile/os.replace-Schreiben, Fail-Open bei
Lock-Timeout): `src/services/throttle_store.py`, `src/services/forecast_budget.py`.
"""
from __future__ import annotations

import fcntl
import json
import logging
import os
import tempfile
from datetime import datetime
from pathlib import Path

from app.loader import get_data_dir
from output.channels.base import ChannelBlockedError
from services import user_tier
from services.file_lock import (
    LOCK_TIMEOUT_SECONDS, acquire_exclusive, open_lock_file, share_state_file,
)
from utils.timezone import to_utc

logger = logging.getLogger("sms_daily_limit")

_FILENAME = "sms_daily_count.json"
_LOCK_SUFFIX = ".lock"
REASON_CODE = "sms_daily_limit_exceeded"


def _path(user_id: str) -> Path:
    return get_data_dir(user_id) / _FILENAME


def _today(now: datetime) -> str:
    """Issue #2412 S4a Nachbesserung: `to_utc()` statt rohem
    `.astimezone(timezone.utc)` -- der Zeitzonen-Waechter
    (`tests/test_output_timezone_guard.py`) flaggt den rohen Aufruf als
    `raw_astimezone` (Fix #1727 S5f). Gleiches Ergebnis, gepruefte Form."""
    return to_utc(now).date().isoformat()


def _load(path) -> dict:
    if not path.exists():
        return {}
    try:
        data = json.loads(path.read_text())
        return data if isinstance(data, dict) else {}
    except (ValueError, OSError):
        # Adversary F001: `ValueError` deckt `json.JSONDecodeError` UND
        # z.B. `UnicodeDecodeError` ab (beide Unterklassen von `ValueError`)
        # -- jede Art von kaputtem Dateiinhalt gilt als leerer Tagesstand,
        # nie als Wurfquelle.
        return {}


def _zaehlerwert(data: dict, kind: str) -> int:
    """Adversary F001 (CRITICAL): ein fremder/kaputter Wert im Zaehlerfeld
    (z.B. `{"sms": "abc"}`, von aussen manipuliert oder durch einen frueheren
    Bug entstanden) darf das Gate NIE zum Werfen bringen -- gilt als 0
    (leerer Tagesstand), WARNING geloggt, fail-open."""
    raw = data.get(kind, 0)
    if raw is None:
        return 0
    try:
        return int(raw)
    except (TypeError, ValueError, OverflowError):
        # Adversary F001c (MEDIUM): `OverflowError` faengt z.B. `1e400`
        # (JSON-Float, der als `inf` geparst wird -- `int(inf)` wirft
        # `OverflowError`, nicht `ValueError`).
        logger.warning(
            "SMS-Tageslimit: unlesbarer Zaehlerwert %r fuer %r -- als 0 "
            "behandelt (fail-open)",
            raw, kind,
        )
        return 0


def _tagesstand(data: dict, today: str) -> dict:
    """Fremdes/fehlendes Datum gilt als frischer Nullstand -- EINE Regel fuer
    Schreib- (`check_and_reserve`) und Lesepfad (`get_daily_usage`)."""
    if data.get("date") != today:
        return {"date": today, "sms": 0, "premium_sms": 0}
    return data


def _write(path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(dir=str(path.parent), prefix=".sms_daily_count_", suffix=".tmp")
    try:
        with os.fdopen(fd, "w") as f:
            share_state_file(f.fileno())
            f.write(json.dumps(data))
        os.replace(tmp_name, path)
    except OSError:
        if os.path.exists(tmp_name):
            os.unlink(tmp_name)
        raise


def _counter_key(kind: str, purpose: str) -> str:
    """Zaehlerfeld: Antworten haben ein eigenes Feld (ADR-0116)."""
    return f"{kind}_reply" if purpose == "reply" else kind


def _cap(user_id: str, kind: str, purpose: str) -> int:
    """Obergrenze fuer `kind`/`purpose` nach Tier (Spec: Obergrenzen-Tabelle)."""
    if kind == "sms":
        limit = user_tier.daily_sms_limit(user_id)
        reserve = user_tier.SMS_ALARM_RESERVE
    else:
        limit = user_tier.daily_premium_sms_limit(user_id)
        reserve = user_tier.PREMIUM_SMS_ALARM_RESERVE
    if purpose == "briefing":
        return max(0, limit - reserve)
    if purpose == "reply":
        # ADR-0116: eigenes Kontingent auf eigenem Zaehler. Ohne
        # Grundlimit des Kanals (free) bleibt es 0; SMS-Antworten seit #3652.
        if limit <= 0:
            return 0
        if kind == "sms":
            return user_tier.daily_sms_reply_limit(user_id)
        return user_tier.daily_premium_sms_reply_limit(user_id)
    return limit  # purpose == "alert"


def check_and_reserve(user_id: str, kind: str, purpose: str, now: datetime) -> None:
    """Prueft die Tagesobergrenze und reserviert atomar EINE Einheit.

    Wirft `ChannelBlockedError(kind, ..., reason_code=REASON_CODE)`, wenn das
    Kontingent fuer `kind`/`purpose` bereits ausgeschoepft ist -- OHNE zu
    inkrementieren. Sonst wird der Tageswert fuer `kind` um 1 erhoeht
    (Reservierung) und die Zaehlerdatei atomar geschrieben.

    Fail-open bei Lock-Timeout (analog `throttle_store.py`/`forecast_budget.py`):
    eine WARNING wird geloggt, der Versand bleibt ungezaehlt zugelassen.
    Adversary F001 (CRITICAL): dasselbe Fail-Open gilt fuer JEDE weitere
    I/O-Stoerung (Sperrdatei nicht oeffenbar, Schreibfehler beim Persistieren)
    -- das Gate wirft NIE etwas ausser `ChannelBlockedError` bei einer
    tatsaechlichen Sperre.
    """
    try:
        cap = _cap(user_id, kind, purpose)
    except Exception as e:  # noqa: BLE001 — Adversary F009 fail-CLOSED
        # Ein nicht ermittelbarer Tarif ist PROJEKTWEIT fail-closed
        # (Praezedenz `premium_sms_allowed`-Docstring, Issue #1676) --
        # anders als operative Speicherfehler (F007, bewusst
        # fail-open: Sperrdatei/Schreiben) ist eine kaputte/fremde
        # Tarifangabe kein Infrastruktur-, sondern ein
        # Rechte-Problem. Im Zweifel SPERREN (cap=0) wie bei free.
        logger.warning(
            "SMS-Tageslimit: Tier-/Cap-Ermittlung fuer %s fehlgeschlagen "
            "(%s) -- fail-closed, Kontingent gilt als erschoepft",
            user_id, e,
        )
        cap = 0
    if cap <= 0:
        # Kein Kontingent (free/fail-closed): sperren OHNE mkdir/Sperrdatei.
        raise ChannelBlockedError(kind, "SMS-Tageslimit erreicht", reason_code=REASON_CODE)
    path = _path(user_id)
    lock_path = str(path) + _LOCK_SUFFIX
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        fd = open_lock_file(lock_path)
    except OSError as e:
        logger.warning(
            "SMS-Tageslimit: Sperrdatei %s nicht erreichbar (%s) -- "
            "Pruefung uebersprungen (fail-open)",
            lock_path, e,
        )
        return
    try:
        if not acquire_exclusive(fd, LOCK_TIMEOUT_SECONDS):
            logger.warning(
                "Dateisperre %s nicht innerhalb %.2fs erhalten -- "
                "SMS-Tageslimit-Pruefung uebersprungen (fail-open)",
                lock_path, LOCK_TIMEOUT_SECONDS,
            )
            return
        try:
            today = _today(now)
            data = _tagesstand(_load(path), today)
            key = _counter_key(kind, purpose)
            current = _zaehlerwert(data, key)
            if current >= cap:
                raise ChannelBlockedError(
                    kind, "SMS-Tageslimit erreicht", reason_code=REASON_CODE,
                )
            data[key] = current + 1
            data.setdefault("sms", 0)
            data.setdefault("premium_sms", 0)
            try:
                _write(path, data)
            except OSError as e:
                logger.warning(
                    "SMS-Tageslimit: Schreiben von %s fehlgeschlagen (%s) -- "
                    "Reservierung nicht persistiert, Versand bleibt "
                    "zugelassen (fail-open)",
                    path, e,
                )
        finally:
            fcntl.flock(fd, fcntl.LOCK_UN)
    finally:
        os.close(fd)


def release_reservation(user_id: str, kind: str, now: datetime, purpose: str = "") -> None:
    """Gegenstueck zu `check_and_reserve` -- dekrementiert den Zaehler von
    `kind` (bei ``purpose="reply"`` den Antwort-Zaehler, ADR-0116) um 1, nur
    fuer den laufenden Tag. Nur aus dem Fehlerzweig eines tatsaechlich
    fehlgeschlagenen Transports aufrufen, nie bei einer Sperre.

    Randfall Tageswechsel: stimmt das gespeicherte Datum nicht mit `now`
    ueberein, wird NICHT dekrementiert (No-op) -- ein Rueckbuchen in den
    bereits zurueckgesetzten neuen Tag waere falsch. Der Zaehler geht nie
    unter 0 (Floor).

    Adversary F001 (CRITICAL): wie `check_and_reserve` fail-open bei JEDER
    I/O-Stoerung (Sperrdatei, Schreibfehler) -- ein Rollback, der selbst
    scheitert, darf NIE die urspruengliche Transportfehler-Behandlung des
    Aufrufers ueberdecken.
    """
    path = _path(user_id)
    lock_path = str(path) + _LOCK_SUFFIX
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        fd = open_lock_file(lock_path)
    except OSError as e:
        logger.warning(
            "SMS-Tageslimit: Sperrdatei %s nicht erreichbar (%s) -- "
            "Rollback uebersprungen (fail-open)",
            lock_path, e,
        )
        return
    try:
        if not acquire_exclusive(fd, LOCK_TIMEOUT_SECONDS):
            logger.warning(
                "Dateisperre %s nicht innerhalb %.2fs erhalten -- "
                "SMS-Tageslimit-Rollback uebersprungen (fail-open)",
                lock_path, LOCK_TIMEOUT_SECONDS,
            )
            return
        try:
            today = _today(now)
            data = _load(path)
            if not data or data.get("date") != today:
                return  # Tageswechsel zwischen Reservierung und Release -- No-op
            key = _counter_key(kind, purpose)
            current = _zaehlerwert(data, key)
            data[key] = max(0, current - 1)
            try:
                _write(path, data)
            except OSError as e:
                logger.warning(
                    "SMS-Tageslimit: Rollback-Schreiben von %s fehlgeschlagen "
                    "(%s) -- Zaehlerstand bleibt unveraendert (fail-open)",
                    path, e,
                )
        finally:
            fcntl.flock(fd, fcntl.LOCK_UN)
    finally:
        os.close(fd)


def reserve_daily_slot(user_id: str, key: str, cap: int, now: datetime) -> bool:
    """Allgemeiner Tageszaehler in derselben Datei (ADR-0116, z. B. die
    Aenderungs-Mitteilungen): ``True`` und +1, solange ``key`` unter ``cap``
    liegt, sonst ``False`` ohne Aenderung. Gleiche Sperre und dasselbe
    Fail-Open wie ``check_and_reserve`` (Sperr-/Schreibfehler => zugelassen).
    Freigabe ueber ``release_reservation(user_id, key, now)``."""
    path = _path(user_id)
    lock_path = str(path) + _LOCK_SUFFIX
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        fd = open_lock_file(lock_path)
    except OSError as e:
        logger.warning("Tageszaehler %s: Sperrdatei nicht erreichbar (%s) -- fail-open", key, e)
        return True
    try:
        if not acquire_exclusive(fd, LOCK_TIMEOUT_SECONDS):
            logger.warning("Tageszaehler %s: Sperre nicht erhalten -- fail-open", key)
            return True
        try:
            data = _tagesstand(_load(path), _today(now))
            current = _zaehlerwert(data, key)
            if current >= cap:
                return False
            data[key] = current + 1
            data.setdefault("sms", 0)
            data.setdefault("premium_sms", 0)
            try:
                _write(path, data)
            except OSError as e:
                logger.warning("Tageszaehler %s: Schreiben fehlgeschlagen (%s) -- fail-open", key, e)
            return True
        finally:
            fcntl.flock(fd, fcntl.LOCK_UN)
    finally:
        os.close(fd)


def seed_daily_usage(user_id: str, sms: int | None, premium_sms: int | None, now: datetime) -> dict:
    """Staging-Testwerkzeug (Issue #2423): setzt den heutigen Tageszaehler.

    Nicht gesetzte Felder (None) behalten den heutigen Stand (nach
    Tageswechsel-Regel 0). Kein Kappen auf das Limit (Overshoot). Lock +
    atomares Schreiben wie `check_and_reserve`; anders als dort KEIN
    fail-open -- ein Testwerkzeug darf einen Fehler nicht verschweigen.
    Rueckgabe: neuer Stand `{"sms": N, "premium_sms": M}`."""
    path = _path(user_id)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd = open_lock_file(str(path) + _LOCK_SUFFIX)
    try:
        if not acquire_exclusive(fd, LOCK_TIMEOUT_SECONDS):
            raise TimeoutError(f"Dateisperre fuer {path} nicht erhalten")
        try:
            data = _tagesstand(_load(path), _today(now))
            if sms is not None:
                data["sms"] = sms
            if premium_sms is not None:
                data["premium_sms"] = premium_sms
            data.setdefault("sms", 0)
            data.setdefault("premium_sms", 0)
            _write(path, data)
            return {"sms": _zaehlerwert(data, "sms"), "premium_sms": _zaehlerwert(data, "premium_sms")}
        finally:
            fcntl.flock(fd, fcntl.LOCK_UN)
    finally:
        os.close(fd)


def get_daily_usage(user_id: str, now: datetime) -> dict:
    """Tagesstand fuer die Konto-Anzeige (S4b, Issue #2412). Rein lesend, KEIN
    Lock: `_write` ersetzt atomar, ein Leser sieht nie einen Teilzustand.
    Wirft nie -- kaputte Zaehlerdatei => used=0, kaputter Tarif => limit=0."""
    data = _tagesstand(_load(_path(user_id)), _today(now))

    def _limit(fn, kind: str) -> int:
        try:
            return fn(user_id)
        except Exception as e:  # noqa: BLE001 -- Anzeige sperrt nichts, daher fail-open
            logger.warning(
                "SMS-Tageskontingent-Anzeige: Tier-Ermittlung (%s) fuer %s "
                "fehlgeschlagen (%s) -- Limit als 0 angezeigt", kind, user_id, e,
            )
            return 0

    return {
        "sms": {
            "used": _zaehlerwert(data, "sms"),
            "limit": _limit(user_tier.daily_sms_limit, "sms"),
            "reserve": user_tier.SMS_ALARM_RESERVE,
            # #3653: Antworten auf Befehle per normaler SMS (#3652), eigenes Kontingent.
            "reply_used": _zaehlerwert(data, "sms_reply"),
            "reply_limit": _limit(user_tier.daily_sms_reply_limit, "sms_reply"),
        },
        "premium_sms": {
            "used": _zaehlerwert(data, "premium_sms"),
            "limit": _limit(user_tier.daily_premium_sms_limit, "premium_sms"),
            "reserve": user_tier.PREMIUM_SMS_ALARM_RESERVE,
            # ADR-0116: Antworten auf eingehende Befehle, eigenes Kontingent.
            "reply_used": _zaehlerwert(data, "premium_sms_reply"),
            "reply_limit": _limit(user_tier.daily_premium_sms_reply_limit, "premium_sms_reply"),
        },
    }
