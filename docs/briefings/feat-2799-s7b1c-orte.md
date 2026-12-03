---
spec_file: docs/specs/modules/feat_2799_s7b1c_orte.md
spec_sha256: 796c1f7edaa1b2416b87ea9356bb6f68b2f88588f2b6bc0847d9f98593cae7fc
spec_frozen_sha256: ce18c2256b44d1589fdd63e593c900c306a9f18020e92c84b562538c4a6a89c9
---

# PO-Briefing: feat-2799-s7b1c-orte

- **Spec:** docs/specs/modules/feat_2799_s7b1c_orte.md
- **Issue:** #2799
- **Erstellt:** 2026-12-02

## Was gebaut wird

Im Ortsvergleich wird die Ampel je Ort auf dessen Höhe umgerechnet, sichtbar ändert sich noch nichts.

## Definition of Done

Alle Ortsvergleich-Ausgaben (E-Mail, Telegram, SMS) sind Zeichen für Zeichen unverändert, und die Höhenumrechnung je Ort ist im Test nachgewiesen.

## Wie geprüft wird

Tests vergleichen zwei Orte verschiedener Höhe in jedem Kanal; bestehende Vergleichsdateien bleiben identisch. Sichtbare Wirkung wird erst mit der Freischaltung geprüft.

## Kritische Anmerkungen

- Übersichtstabelle und Kopf nutzen bis zur Freischaltung weiter die Vorlagen-Ampel, nicht die je Ort umgerechnete; bewusst und dokumentiert.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
