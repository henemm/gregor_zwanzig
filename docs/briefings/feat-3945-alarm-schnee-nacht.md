---
spec_file: docs/specs/fast/feat-3945-alarm-schnee-nacht.md
spec_sha256: d473f4313c06c7f6c0fd12a56666e5a3470789a358bf76dd0b0c1ff8a2dd9a96
spec_frozen_sha256: 7616f13ec2ebaf80e8bf1f559c74165fe5771de7dd8af58c268d6c55caf0f8c3
---

# PO-Briefing: feat-3945-alarm-schnee-nacht

- **Spec:** docs/specs/fast/feat-3945-alarm-schnee-nacht.md
- **Issue:** #3945
- **Erstellt:** 2026-12-23

## Was gebaut wird

Du wirst gewarnt, wenn Schneehöhe oder Nacht-Tiefsttemperatur nach dem Briefing in den Alarmbereich wechseln.

## Sichtbare Änderung

- **Heute:** Beide Werte sind im Briefing gefärbt. Verschlechtern sie sich danach, erfährst du nichts.
- **Danach:** Alarm und Entwarnung für eingeschaltete Werte. Beispiel Skitouren: Schnee fällt von 35 auf 25 cm, Alarm orange. Beispiel Wandern: Nacht fällt von −1 auf −4 °C, Alarm orange. Skitouren meldet auch zu warme Nächte. Schneehöhe nur bei Skitouren und Wintersport, nur im Alpenraum. Nacht-Alarm nur bei Trips, geprüft bis 20 Uhr, bei späterer Ankunft bis eine Stunde danach. Bei großem Sprung zum Schlechteren kommt ein erneuter Alarm.
- **Was wegfällt oder schlechter wird:** Nichts.

## Definition of Done

Bei einem Farbwechsel kommen Alarm und später Entwarnung auf allen vier Kanälen an; das Briefing selbst bleibt unverändert.

## Wie geprüft wird

Automatische Tests prüfen alle Kriterien, Test-Mails die Zustellung; fehlt dort der Schneewert, bleibt die Schneehöhe nur simuliert geprüft.

## Kritische Anmerkungen

- Nach dem Prüfende am Abend kommt kein Nacht-Alarm, auch wenn die Vorhersage kippt; laut Spec entschieden.
- Das verlängerte Prüfende bei später Ankunft hat kein eigenes Abnahmekriterium; nur frühe Ankunft.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
