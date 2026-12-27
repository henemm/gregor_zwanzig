---
spec_file: docs/specs/fast/katalog-kennungen-dienste-4095.md
spec_sha256: 606cba8db436daf56120dad0f8f8d50790ecb4aea554e2ba1591a5c3f3b57105
spec_frozen_sha256: 0ddd936ec6db1244770ed24dfce8c88bbded6c0a06b41cc828c3a56358888052
---

# PO-Briefing: katalog-kennungen-dienste-4095

- **Spec:** docs/specs/fast/katalog-kennungen-dienste-4095.md
- **Issue:** #4095
- **Erstellt:** 2026-12-27

## Was gebaut wird

Interne Aufräumarbeit: Vortagsvergleich, Telegram-Buttons, Änderungserkennung, Kanal-Reihenfolge und SMS-Ampel lesen Metrik-Kennungen aus dem Katalog; Ausgaben bleiben gleich.

## Definition of Done

Mail, SMS und Telegram sind Zeichen für Zeichen unverändert, die 14 Funde der Prüfliste sind weg und der Höchststand sinkt um 14.

## Wie geprüft wird

Tests vergleichen alle 32 Metriken mit Handtabellen und prüfen unveränderte Ausgaben; Staging-Lauf folgt nach Deploy, nicht vorab.

## Kritische Anmerkungen

- Alarm-Zuordnung kommt als eigene Katalog-Tabelle statt aus vorhandenen Feldern; begründet (Reihenfolge), rein technisch, ohne sichtbare Wirkung.
- Staging-Nachweis (AC-7) entsteht erst nach dem Merge; vorher belegen nur Tests die Gleichheit.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
