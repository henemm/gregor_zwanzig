"""Staging-Mitschrift ausgehender Kurznachrichten (Issue #3571, S1 von Epic #3090).

Auf Staging taucht der Sandbox-Versand weder beim Empfaenger noch im
seven.io-Journal auf (Messung 29.11.2026). Damit SMS, Premium-SMS und
Telegram trotzdem gegen die gespeicherte Konfiguration geprueft werden
koennen, haengen die Transporte nach erfolgreichem Gateway-Aufruf je eine
JSON-Zeile an eine private Datei an:

    {"zeit": "<UTC ISO>", "kanal": "sms", "user_id": "...",
     "empfaenger": "*********123", "text": "<exakt gesendet>"}

Regeln (Spec ``docs/specs/modules/feat_3571_kanal_pruefung_s1.md``):

* Bedingung ist allein ``settings.env == "staging"`` -- ausdruecklich NICHT
  ``force_test``/``is_test_mode``: der gilt auch fuer Testnutzer auf
  Produktion und wuerde dort Nachrichtentext aufzeichnen.
* Empfaenger nur maskiert (letzte drei Ziffern, davor ``*``; ADR-0087).
* Datei 0600, selbst angelegtes Verzeichnis 0700, Groesse durch ``MAX_BYTES``
  begrenzt -- aeltere Zeilen fallen zuerst weg, die Datei bleibt gueltiges JSONL.
* Jeder Fehler beim Schreiben wird abgefangen und nur als Warnung geloggt; der
  Versand wird weder abgebrochen noch verzoegert.
"""
from __future__ import annotations

import fcntl
import json
import logging
import os
from datetime import datetime, timezone
from pathlib import Path

logger = logging.getLogger(__name__)

#: Feste Obergrenze der Dateigroesse in Bytes (rollierend).
MAX_BYTES = 1_000_000

#: Dateiname am Standardort unter der Datenwurzel.
DATEINAME = "kanal_mitschrift.jsonl"


def mitschrift_pfad(settings) -> Path:
    """Pfad der Mitschrift: ``settings.staging_mitschrift_pfad`` oder ein
    Standardort unter der Datenwurzel (nie weltlesbar in /tmp)."""
    eigener = getattr(settings, "staging_mitschrift_pfad", None)
    if eigener:
        return Path(eigener)
    from app.loader import get_data_root

    return get_data_root() / "staging_mitschrift" / DATEINAME


def maskiere_empfaenger(empfaenger: object) -> str:
    """Nur die letzten drei Ziffern lesbar, davor je Ziffer ein ``*``."""
    ziffern = "".join(c for c in str(empfaenger or "") if c.isdigit())
    if not ziffern:
        return "***"
    return "*" * max(len(ziffern) - 3, 1) + ziffern[-3:]


def _ist_staging(settings) -> bool:
    return str(getattr(settings, "env", "") or "").strip().lower() == "staging"


def _verzeichnis_anlegen(verzeichnis: Path) -> None:
    if verzeichnis.is_dir():
        return
    verzeichnis.mkdir(parents=True, mode=0o700, exist_ok=True)
    os.chmod(verzeichnis, 0o700)


def _anhaengen_und_begrenzen(pfad: Path, zeile: bytes) -> None:
    fd = os.open(str(pfad), os.O_RDWR | os.O_CREAT, 0o600)
    try:
        os.fchmod(fd, 0o600)
        fcntl.flock(fd, fcntl.LOCK_EX)
        os.lseek(fd, 0, os.SEEK_END)
        os.write(fd, zeile)
        groesse = os.fstat(fd).st_size
        if groesse <= MAX_BYTES:
            return
        os.lseek(fd, 0, os.SEEK_SET)
        inhalt = b""
        while True:
            stueck = os.read(fd, 1 << 20)
            if not stueck:
                break
            inhalt += stueck
        behalten: list[bytes] = []
        summe = 0
        for z in reversed(inhalt.splitlines(keepends=True)):
            if summe + len(z) > MAX_BYTES:
                break
            behalten.append(z)
            summe += len(z)
        neu = b"".join(reversed(behalten))
        os.lseek(fd, 0, os.SEEK_SET)
        os.write(fd, neu)
        os.ftruncate(fd, len(neu))
    finally:
        os.close(fd)


def schreibe_mitschrift(settings, *, kanal: str, user_id: object, empfaenger: object,
                        text: str) -> None:
    """Haengt genau eine Zeile an -- nur auf Staging, nie mit Ausnahme."""
    try:
        if not _ist_staging(settings):
            return
        pfad = mitschrift_pfad(settings)
        eintrag = {
            "zeit": datetime.now(timezone.utc).isoformat(),
            "kanal": kanal,
            "user_id": user_id,
            "empfaenger": maskiere_empfaenger(empfaenger),
            "text": text,
        }
        zeile = (json.dumps(eintrag, ensure_ascii=False) + "\n").encode("utf-8")
        _verzeichnis_anlegen(pfad.parent)
        _anhaengen_und_begrenzen(pfad, zeile)
    except Exception as exc:  # noqa: BLE001 -- Versand darf nie scheitern
        logger.warning("Staging-Mitschrift (%s) nicht geschrieben: %s", kanal, exc)  # i18n-log
