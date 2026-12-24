---
spec_file: docs/specs/fast/feat-3960-alarme-folgen-alarm-ab.md
spec_sha256: 2065ef0b88ba99849fde6cb95759a483d7471b747902341b1304f9f017f57460
spec_frozen_sha256: 596991a9ea3936bf66c12bd70d101bd9d86938656c4c9d23887958ab7df03200
---

# PO-Briefing: feat-3960-alarme-folgen-alarm-ab

- **Spec:** docs/specs/fast/feat-3960-alarme-folgen-alarm-ab.md
- **Issue:** #3960 (mit #3961)
- **Erstellt:** 2026-12-24

## Was gebaut wird

Bei „Alarm ab: Nie“ kommen auch keine Früher-/Später-Meldungen mehr; Nacht-Gewitter warnt immer erst ab „hoch“.

## Definition of Done

Live meldet bei „Nie“ weder Trip noch Ort einen verschobenen Beginn; bei „Orange“ oder „Rot“ kommt die Meldung weiterhin.

## Wie geprüft wird

Tests prüfen alle Abnahmepunkte; auf der Testumgebung wird nur der verschobene Beginn mit „Orange“ und „Nie“ nachgeprüft.

## Kritische Anmerkungen

- Trotz „Nie“ warnt nachts das gesetzte Häkchen (so entschieden); Test-Alarme zeigen weiterhin Beispiele.
- „Orange“ oder „Rot“ ändert Früher-/Später-Meldungen nicht: immer ab 1 Stunde früher, 3 später.
- Alte Einstellungen wirken nicht mehr; laut Bestandsprüfung verliert kein bestehendes Abo einen Alarm.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
