---
spec_file: docs/specs/fast/fix-3815-orte-wetterdialog.md
spec_sha256: fefd36e0e0b16b03282af7240d0ed776fc94aa232a2e0722452759df97837826
spec_frozen_sha256: 580da4ca698a56d3db3391efdc86ff51dbb1a1b524dab52f305c44300bec9cd0
---

# PO-Briefing: fix-3815-orte-wetterdialog

- **Spec:** docs/specs/fast/fix-3815-orte-wetterdialog.md
- **Issue:** #3815
- **Erstellt:** 2026-12-05

## Was gebaut wird

In der Orte-Liste verschwindet der wirkungslose Wetter-Knopf samt Dialog; Bearbeiten, Löschen und gespeicherte Ortsdaten bleiben unverändert.

## Definition of Done

Auf der Orte-Seite zeigt jeder Ort nur noch Bearbeiten und Löschen, und gespeicherte Anzeige-Einstellungen eines Orts bleiben beim Speichern erhalten.

## Wie geprüft wird

Ein Frontend-Test belegt den fehlenden Knopf; der Datenerhalt beim Speichern ist durch bestehende Tests und einen manuellen Staging-Check gedeckt.

## Kritische Anmerkungen

- Abweichung vom Ticket: Der Dialog wird entfernt statt angeschlossen; das Ticket erlaubt beides, der Befund (keine Wirkung) begründet es.
- Die Orte-Schnittstelle für Wetter-Einstellungen bleibt technisch bestehen, ungenutzt. Teil 1 (Idealwerte) war schon mit #3813 erledigt.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
