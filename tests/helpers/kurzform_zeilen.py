"""Test-Helfer #3706: Telegram-Kurzform mit Zeilen gegen den SMS-Text pruefen.

SPEC: docs/specs/modules/feat_3706_telegram_kurzform_zeilen.md (V2 lebt nur hier:
Umbruch-Folgen samt umgebendem Leerraum werden zu EINEM Leerzeichen).
"""
from __future__ import annotations

import re


def normalisiere(tg: str) -> str:
    """Paritaets-Operation der Spec: jede Umbruch-Folge (auch Leerzeile) -> ``" "``."""
    return re.sub(r"\s*\n+\s*", " ", tg)


def zeilen(tg: str) -> list[str]:
    """Nicht-leere Zeilen (Leerzeilen = Blockgrenzen fallen weg)."""
    return [z for z in tg.split("\n") if z]


def bloecke(tg: str) -> list[list[str]]:
    """Bloecke (getrennt durch genau eine Leerzeile) als Zeilenlisten."""
    assert "\n\n\n" not in tg, f"nie zwei Leerzeilen hintereinander: {tg!r}"
    return [b.split("\n") for b in tg.split("\n\n")]


def pruefe_paritaet_mehrzeilig(tg: str, sms: str) -> None:
    """Telegram ist mehrzeilig UND normalisiert Zeichen fuer Zeichen die SMS."""
    assert "\n" not in sms, f"SMS bleibt einzeilig: {sms!r}"
    assert "\n" in tg, f"Telegram-Kurzform muss mehrzeilig sein, ist einzeilig: {tg!r}"
    assert normalisiere(tg) == sms, f"normalisiert != SMS\n  tg ={tg!r}\n  sms={sms!r}"


def kurzform_als_sms(tg: str) -> str:
    """Trip-Telegram-Kurzform (#3706 A1) als SMS-Form: prueft Mehrzeiligkeit
    (ein Token je Zeile, keine Doppel-Leerzeile) und liefert den normalisierten
    Text, gegen den die bestehenden SMS-Inhaltsaussagen in voller Staerke gelten."""
    assert "\n" in tg, f"Telegram-Kurzform muss mehrzeilig sein, ist einzeilig: {tg!r}"
    assert "\n\n\n" not in tg, f"nie zwei Leerzeilen hintereinander: {tg!r}"
    return normalisiere(tg)
