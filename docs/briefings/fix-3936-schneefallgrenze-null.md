---
spec_file: docs/specs/fast/fix-3936-schneefallgrenze-null.md
spec_sha256: 1c03caaa9da1cfa7229724f3cee7f108b13ecaa3008e1b454c69c2cb351c8964
spec_frozen_sha256: 711f9f6f00d345bc492babdbb8de73aea48c932adb6e3f1054bffd103a4d8c56
---

# PO-Briefing: fix-3936-schneefallgrenze-null

- **Spec:** docs/specs/fast/fix-3936-schneefallgrenze-null.md
- **Issue:** #3936
- **Erstellt:** 2026-12-23

## Was gebaut wird

Eine fehlende Schneefallgrenze erscheint nicht mehr als null Meter und verdeckt keine kritische Stunde.

## Sichtbare Änderung

- **Heute:** Eine einzige Stunde ohne Wert lässt den Mehrtages-Ausblick „0 m“ ungefärbt zeigen; die Orte-Stundentabelle zeigt „0“.
- **Danach:** Der Ausblick zeigt die echte Höhe, etwa „1500 m“ orange; ohne jeden Wert steht „–“. Höhen erscheinen auf ganze Meter gerundet, im Änderungsalarm „2600“ statt „2600,0“.
- **Was wegfällt oder schlechter wird:** Die Anzeige „0“ bei der Schneefallgrenze. Der Änderungsalarm meldet keinen Wechsel mehr zwischen „kein Wert“ und einer Höhe.

## Definition of Done

Im Beispiel zeigt der Ausblick 1500 m orange, ganz ohne Werte „–“, beide Testmails bestehen die Prüfung und alles ist live.

## Wie geprüft wird

Tests mit gestellten Wetterdaten belegen die Kriterien; auf dem Testserver ist keine Schneefallgrenze mit Wert zu sehen.

## Kritische Anmerkungen

- Neu auftauchende Schneefallgrenze soll nicht alarmieren; das Abnahmekriterium prüft nur die Gegenrichtung.
- Mitgeändert: Höhen werden gerundet, auch in den Stundenwerten von Trip-Mail, Telegram und Änderungsalarm.
- Die Mail-Prüfer kontrollieren Färbungen im Mehrtages-Ausblick nicht; das leisten nur die Tests.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
