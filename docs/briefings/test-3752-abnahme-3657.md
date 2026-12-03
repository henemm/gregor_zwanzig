---
spec_file: docs/specs/fast/test-3752-abnahme-3657.md
spec_sha256: c27c7f3290eb76ee13bf6fe340322055b50648c533881ce0dc02db00b2b824a2
spec_frozen_sha256: 05fe7bab9f09f4fdcf20d44b565bdbb50f0540be834d0155bf633c2fe4e96173
---

# PO-Briefing: test-3752-abnahme-3657

- **Spec:** docs/specs/fast/test-3752-abnahme-3657.md
- **Issue:** #3752
- **Erstellt:** 2026-12-03

## Was gebaut wird

Eine automatische Prüfung auf Staging, die zeigt, dass Hilfe und Willkommen-Text in Deutsch und Englisch „Orte-Abo“ nennen.

## Definition of Done

Die Prüfung läuft auf Staging in Deutsch und Englisch grün, der Testnutzer ist gelöscht, danach geht die Änderung live.

## Wie geprüft wird

Ein neu registrierter Testnutzer öffnet Hilfe und Startseite; geprüft werden Sollwortlaut und das Fehlen des alten Namens „Ortsvergleich“.

## Kritische Anmerkungen

- Livegang, Selbsttest und Schließen von #3657 stehen nur als Schritte, nicht als prüfbare Kriterien in der Spec.
- Das Löschen des Testnutzers wird nicht eigens nachgewiesen, nur behauptet.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
