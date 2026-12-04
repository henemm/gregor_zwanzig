---
spec_file: docs/specs/modules/feat_3713_alarm_telegram_zeilen.md
spec_sha256: a32ef1cf7af72cc3a93bf7353edf6b460f2c6ece2a9f4c62b5037a480cb318ed
spec_frozen_sha256: cc581f74e328899a941fc71046da377a4ef5fdce682c13ce5b2bf5490acfb08b
---

# PO-Briefing: feat-3713-alarm-telegram-zeilen

- **Spec:** docs/specs/modules/feat_3713_alarm_telegram_zeilen.md
- **Issue:** #3713
- **Erstellt:** 2026-12-04

## Was gebaut wird

Änderungs- und Radar-Alarme erscheinen in Telegram je Ereignis in zwei Zeilen, Stundenwerte und Details sind aufklappbar.

## Definition of Done

Auf Staging zugestellte Änderungs- und Radar-Alarme zeigen das neue Zeilenbild; E-Mail, SMS und Premium-SMS bleiben Zeichen für Zeichen unverändert.

## Wie geprüft wird

Tests prüfen Aufbau, Inhaltsgleichheit, Maximallänge, Englisch und Nutzertrennung; das Aussehen auf echten Handys zeigt nur der Staging-Versand.

## Kritische Anmerkungen

- Radar-Alarm hat keinen Vorher-Wert, also kein „alt → neu“, anders als im Ticket; das Radar-Layout ist nicht entschieden.
- Bezugszeile des Radar-Nachtrags bleibt sichtbar statt aufklappbar; Inhalt unverändert.
- Die Beispiele der Spec ersetzen die bisherigen Prüf-Vorlagen.

## Freigabe-Frage

Ist das Radar-Layout ohne Vorher-Wert (Wetterwort mit Zeitangabe, Details aufklappbar) für dich in Ordnung?

## Ampel

Ampel: rot
