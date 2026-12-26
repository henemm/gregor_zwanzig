---
spec_file: docs/specs/fast/schwelle-sms-trip-4039.md
spec_sha256: ff6bdd6a632490b8fa4bfc32e3f33b5ea399063700dd787758a7adc76b38ba94
spec_frozen_sha256: b2d62da1ec391de329cbda9231c4678351ec51a4ad239632de3041cab648b2e0
---

# PO-Briefing: schwelle-sms-trip-4039

- **Spec:** docs/specs/fast/schwelle-sms-trip-4039.md
- **Issue:** #4039
- **Erstellt:** 2026-12-26

## Was gebaut wird

Die Regel, ab wann ein Stundenwert in der Trip-SMS zählt, wandert aus der SMS-Erzeugung in den zentralen Metrik-Katalog.

## Definition of Done

Die Trip-SMS ist für feste Testfälle Zeichen für Zeichen unverändert, und die Prüfliste für Altlasten zeigt für die SMS-Datei keinen Fund mehr.

## Wie geprüft wird

Ein Vorher-Nachher-Vergleich der SMS-Texte und die Altlasten-Prüfung belegen es; der Produktionsnachweis nach der Auslieferung ist nicht vorab testbar.

## Kritische Anmerkungen

- Die Spec stellt zwei Stellen mehr um (17 statt 15), weil die Erkennung sie übersah; Verhalten bleibt gleich.
- Taupunkt unter null zählt weiter nicht; bewusst unverändert, eine Änderung wäre sichtbar und eine eigene Entscheidung.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
