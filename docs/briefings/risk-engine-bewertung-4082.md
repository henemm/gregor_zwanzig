---
spec_file: docs/specs/fast/risk-engine-bewertung-4082.md
spec_sha256: b06eb579d1d200ffc44a9a332923568d56c9587b0e94aa1b6e9566aff27ccb17
spec_frozen_sha256: 59bcdc90c280836a1a60258541e8a535d641f0f7f24b80fdfb86d6443de3e47d
---

# PO-Briefing: risk-engine-bewertung-4082

- **Spec:** docs/specs/fast/risk-engine-bewertung-4082.md
- **Issue:** #4082
- **Erstellt:** 2026-12-27

## Was gebaut wird

Die Bewertungsregeln der Risiko-Bewertung wandern in die zentrale Ablage, Alarme und Warnungen bleiben für Nutzer unverändert.

## Definition of Done

Die vier alten Bewertungsfunktionen existieren nicht mehr, der Prüf-Scan meldet für die Risiko-Bewertung keinen Fund, und dieselben Risiken erscheinen wie bisher.

## Wie geprüft wird

Vorher-Nachher-Tests an allen Grenzwerten und gezielt verfälschte Vergleiche belegen gleiches Verhalten; den Betrieb prüft erst ein Selbsttest nach Auslieferung.

## Kritische Anmerkungen

- Keine — Spec deckt die Anfrage ab, jede Anforderung hat einen Test.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
