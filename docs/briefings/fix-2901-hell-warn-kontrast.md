---
spec_file: docs/specs/fast/fix-2901-hell-warn-kontrast.md
spec_sha256: 35757d1212996ee765f9805c45d2d5c4a1af2670c77087ac7a4cf3cd5e5df7b7
spec_frozen_sha256: b19c03270ace14e63d1a98a2c4aaa6fc9140540e693e92f345ad7de1cac7f3e8
---

# PO-Briefing: fix-2901-hell-warn-kontrast

- **Spec:** docs/specs/fast/fix-2901-hell-warn-kontrast.md
- **Issue:** #2901
- **Erstellt:** 2026-12-18

## Was gebaut wird

Warn-Hinweise und Avatar-Initialen werden im Hellmodus besser lesbar, mit mindestens 4,5:1 Kontrast.

## Definition of Done

Warn-Pill, Warn-Toast und Avatar-Initialen messen auf der Staging-Designseite im Hellmodus mindestens 4,5:1, der bekannte Mangel ist aus dem Test entfernt.

## Wie geprüft wird

Automatische Kontrastrechnung über alle Pill-Töne, Toast-Arten und Avatar-Pastelle in Hell und Dunkel; die echte Darstellung nur per Staging-Messung.

## Kritische Anmerkungen

- Warn-Schrift im Produkt-Hellmodus wird sichtbar etwas dunkler (u. a. Orte-Schritt); Toast-Warnfläche braun statt gelb, Avatar-Initialen dunkel statt weiss.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
