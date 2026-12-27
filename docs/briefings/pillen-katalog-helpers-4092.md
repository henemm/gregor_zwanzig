---
spec_file: docs/specs/fast/katalog-pillen-trip-mail-4092.md
spec_sha256: 5a9dbbddd18b2a893727cae559c9b6adff93ccbbb6f7386b08894c88294313cf
spec_frozen_sha256: 5fab51fd762d681afa512c560b234231bd484f705059829f9f43c88d0cccbe65
---

# PO-Briefing: pillen-katalog-helpers-4092

- **Spec:** docs/specs/fast/katalog-pillen-trip-mail-4092.md
- **Issue:** #4092
- **Erstellt:** 2026-12-27

## Was gebaut wird

Reihenfolge, Klasse und Form der Wetter-Pillen in der Trip-Mail kommen aus dem Metrik-Katalog; die Ausgabe bleibt unverändert.

## Definition of Done

Pillen in Mail, SMS und Telegram sind Zeichen für Zeichen unverändert, und der Katalog-Scan meldet für diese Datei nur noch 7 statt 23 Funde.

## Wie geprüft wird

Ein Gleichlauf-Test gegen eine handgeführte Tabelle und die bestehenden Pillen-Tests belegen identische Ausgabe; der Staging-Mailtest folgt erst nach dem Deploy.

## Kritische Anmerkungen

- Die Klassen-Eigenschaft hat im Produkt keinen Leser; sie entsteht nur als Katalogwissen und wird nicht im Betrieb genutzt.
- Der Echtmail-Nachweis (AC-6) läuft erst nach dem Deploy, nicht vor dem Merge.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
