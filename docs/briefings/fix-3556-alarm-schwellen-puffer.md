---
spec_file: docs/specs/modules/fix_3556_alarm_schwellen_puffer.md
spec_sha256: d100a1d783d2338a422b42ebf64e50bb6674622906ace8ecdc41a343a61c7537
spec_frozen_sha256: 237dd8307eaa475fb0666a31d6f3042455db55557f1c2f577cf9ac502b445071
---

# PO-Briefing: fix-3556-alarm-schwellen-puffer

- **Spec:** docs/specs/modules/fix_3556_alarm_schwellen_puffer.md
- **Issue:** #3556
- **Erstellt:** 2026-11-29

## Was gebaut wird

Alarme pendeln nicht mehr an der Ampel-Schwelle, und Stundenzeilen bekommen eine Überschrift und deutsches Dezimalkomma.

## Definition of Done

Der Verlauf 4,0 → 5,0 → 4,95 mm Regen löst keinen Alarm aus, echte Änderungen alarmieren weiterhin, auf Produktion ausgeliefert.

## Wie geprüft wird

Automatische Tests decken alle 14 Kriterien ab, das letzte über echte Zustellung auf Staging; die Alltagswirkung auf Produktion bleibt unbeobachtet.

## Kritische Anmerkungen

- Alarme kommen bewusst später (Regen orange erst ab 5,5 mm, Entwarnung unter 4,5 mm), so von dir entschieden.
- Die Stundenzeilen können im Ausnahmefall Stunden zeigen, die den Alarm nicht begründen; dafür entsteht ein Folgeticket.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
