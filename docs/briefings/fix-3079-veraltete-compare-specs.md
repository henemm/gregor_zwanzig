---
spec_file: docs/specs/modules/fix_3079_veraltete_compare_specs.md
spec_sha256: 88f32ee87a1baba0abde6bb721eaf03c1ee1e30adfbd582f1c4fc980b8eff334
spec_frozen_sha256: 057f766cb35cbdb8bc110c9a4295b3667b16c73058b4bb08f7765c75271233fa
---

# PO-Briefing: fix-3079-veraltete-compare-specs

- **Spec:** docs/specs/modules/fix_3079_veraltete_compare_specs.md
- **Issue:** #3079
- **Erstellt:** 2026-12-01

## Was gebaut wird

Veraltete, dauerhaft rote Vergleichs-Tests werden entfernt; zwei echte Prüflücken werden durch neue automatische Tests geschlossen.

## Definition of Done

Die alten Tests sind entfernt, die Ersatztests für Trip und Vergleich laufen grün in der CI, und alle sechs CI-Prüfungen bestehen vor dem Deploy.

## Wie geprüft wird

Neue Tests prüfen verzögertes Laden und Speicherfehler für Trip und Vergleich; das frühere Zurücksetzen nach Fehlern wird bewusst nicht mehr geprüft.

## Kritische Anmerkungen

- Neue Tests beschreiben nur heutiges Verhalten und sind nie rot; ihre Wirksamkeit zeigt erst die spätere Mutationsprobe.
- Zusatz zum Ticket: Die Zählschwelle einer Schutzprüfung sinkt von 23 auf 20, weil drei gezählte Pfade wegfallen.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
