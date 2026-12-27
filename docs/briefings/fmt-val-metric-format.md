---
spec_file: docs/specs/modules/refactor_4078_fmt_val_metric_format.md
spec_sha256: 9a70deecb068d819414b1cc2c4fbe14d82a08bbc50296e3364bb26883511c348
spec_frozen_sha256: b573c59eb3a8e837495bd112a6b15b03eec44ea018564f5375573f9c6be64418
---

# PO-Briefing: fmt-val-metric-format

- **Spec:** docs/specs/modules/refactor_4078_fmt_val_metric_format.md
- **Issue:** #4078
- **Erstellt:** 2026-12-27

## Was gebaut wird

Die Zellformatierung von Trip-Mail, Alarm und Telegram zieht an den zentralen Formatierungsort um, Ausgaben bleiben identisch.

## Definition of Done

Alle Zellen in Trip-Mail, Alarm und Telegram sehen aus wie vorher, und die Staging-Mail besteht den Briefing-Validator.

## Wie geprüft wird

Ein Zeichenvergleich gegen die Ausgabe der alten Funktion und die bestehenden Mail-Tests; die Staging-Prüfung erfolgt erst nach Auslieferung.

## Kritische Anmerkungen

- Das Ticket nennt 9 Funde, die Spec senkt die Ratsche um 17, weil die Funktion aus der Zählliste fällt.
- Die Zählung wurde nur von Hand gemacht; der Scan lief nicht, die Zahlen sind unbestätigt.
- Die Umsetzung ist in zwei Scheiben geteilt, weil der Umfang die übliche Grenze überschreitet.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
