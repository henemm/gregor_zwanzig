---
spec_file: docs/specs/fast/feat-3944-alarm-hoehengrenzen.md
spec_sha256: 58e4bc4185ba990ff9df743482223a966142fa958142cccb4212cf9158672cdb
spec_frozen_sha256: 3335bac3e791aa68afb14df7f4926a942a5d34c82d8a6199a2e125a437beead8
---

# PO-Briefing: feat-3944-alarm-hoehengrenzen

- **Spec:** docs/specs/fast/feat-3944-alarm-hoehengrenzen.md
- **Issue:** #3944
- **Erstellt:** 2026-12-23

## Was gebaut wird

Du wirst alarmiert, wenn Nullgrad- oder Schneefallgrenze für deine Etappe oder deinen Ort eine Warnfarbe erreicht.

## Sichtbare Änderung

- **Heute:** Die Nullgradgrenze meldet nach starker Höhenänderung, unabhängig von der Farbe im Briefing. Für die Schneefallgrenze gibt es keinen Alarm.
- **Danach:** Beide melden beim Erreichen der Alarmfarbe deiner Vorlage, wenn die Größe eingeschaltet ist. Beispiel: höchster Punkt 2400 m, Nullgradgrenze fällt von 2500 auf 2300 m: Alarm „orange“. Gemeldet wird erst 50 m jenseits der Farbgrenze, erneut bei weiteren 400 m Verschlechterung im Alarmbereich.
- **Was wegfällt oder schlechter wird:** Große Änderungen im grünen Bereich (etwa 3900 auf 3300 m) melden nicht mehr. Die Empfindlichkeit (entspannt, standard, sensibel) wirkt bei der Nullgradgrenze nur noch als an oder aus. Ohne bekannte Höhe gibt es dafür keinen Alarm mehr.

## Definition of Done

Erreicht eine Grenze die Alarmfarbe samt Puffer, kommt genau ein Alarm in allen vier Kanälen; Änderungen im grünen Bereich bleiben still.

## Wie geprüft wird

Automatische Tests prüfen die Alarmfälle samt Puffer und Sprung; die echte Testmail zeigt nur die Nullgradgrenze, nicht die Schneefallgrenze.

## Kritische Anmerkungen

- Schneefallgrenze hat im Normalbetrieb keinen Wert; ihr neuer Alarm löst dort vorerst nicht aus.
- Bis 50 m hinter der Farbgrenze kann das Briefing orange zeigen, ohne dass ein Alarm kommt.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
