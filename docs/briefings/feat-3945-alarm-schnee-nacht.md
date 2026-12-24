---
spec_file: docs/specs/fast/feat-3945-alarm-schnee-nacht.md
spec_sha256: b31ef255ed5000c350a66a8d3018ab3bff68949143448eeb087b2d34a693fa65
spec_frozen_sha256: 210d508b3a3c0d76d007fa981f07eae5a5b7d75181803e1c09b2721dcfab22cc
---

# PO-Briefing: feat-3945-alarm-schnee-nacht

- **Spec:** docs/specs/fast/feat-3945-alarm-schnee-nacht.md
- **Issue:** #3945
- **Erstellt:** 2026-12-23

## Was gebaut wird

Du wirst gewarnt, wenn Schneehöhe oder Nacht-Tiefsttemperatur nach dem Briefing in den Alarmbereich wechseln.

## Sichtbare Änderung

- **Heute:** Beide Werte sind im Briefing gefärbt. Verschlechtern sie sich danach, erfährst du nichts.
- **Danach:** Alarm und Entwarnung für eingeschaltete Werte. Beispiel Skitouren: Schnee fällt von 35 auf 25 cm, Alarm orange. Beispiel Wandern: Nacht fällt von −1 auf −4 °C, Alarm orange. Skitouren meldet auch zu warme Nächte. Schneehöhe nur bei Skitouren und Wintersport, nur im Alpenraum. Nacht-Alarm nur bei Trips, nie bei Wintersport, Radtour, Wassersport. Geprüft bis 20 Uhr, bei späterer Ankunft bis eine Stunde danach. Bei großem Sprung zum Schlechteren erneuter Alarm.
- **Was wegfällt oder schlechter wird:** Nichts.

## Definition of Done

Bei einem Farbwechsel kommen Alarm und später Entwarnung auf allen vier Kanälen an; das Briefing bleibt unverändert.

## Wie geprüft wird

Automatische Tests prüfen alle Kriterien, Test-Mails nur die Mail; ohne dortigen Schneewert bleibt die Schneehöhe simuliert geprüft.

## Kritische Anmerkungen

- Verlängertes Prüfende bei später Ankunft hat kein Abnahmekriterium; abgedeckt ist nur die frühe Ankunft.
- Bekannter Fehler bleibt: Ohne neues Morgen-Briefing gilt ein gemeldeter Wert am Folgetag weiter.
- Nach Nachtbeginn kommt kein Nacht-Alarm, auch wenn die Vorhersage kippt; bereits entschieden.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
