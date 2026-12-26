---
spec_file: docs/specs/fast/validator-soll-konfig-mailtrust-4016.md
spec_sha256: 61dacd07a88fa62b1aaac1f4c96f8fe4a72149b3554df4957650dca110644e0f
spec_frozen_sha256: 9391eace62bca25ba1575ae667165627c0473fc0360ab22ae710c7fcffc2cfc3
---

# PO-Briefing: validator-soll-konfig-mailtrust-4016

- **Spec:** docs/specs/fast/validator-soll-konfig-mailtrust-4016.md
- **Issue:** #4016
- **Erstellt:** 2026-12-26

## Was gebaut wird

Die Mail-Prüfwerkzeuge rechnen ihre Soll-Werte selbst und nutzen keinen Produktcode mehr; die Ausnahmeliste schrumpft um 14 Einträge.

## Definition of Done

Der Katalog-Scan meldet keine Produktimporte in den Prüfern mehr, der Höchststand sinkt auf 330, alle genannten Tests sind grün.

## Wie geprüft wird

Ein neuer Vergleichstest hält Handregel und Produkt gleich, bestehende Tests belegen unveränderte Mailprüfung; echte Staging-Mail erst nach Deploy.

## Kritische Anmerkungen

- Issue-Text war nicht lesbar; Abgleich nur gegen die Zusammenfassung im Auftrag.
- Mail-Echtheitsprüfung wird nicht von Hand nachgebaut, sondern in ein gemeinsames Modul verschoben; bewusst, damit keine zwei Sicherheits-Parser auseinanderlaufen.
- Abnahme gegen echte Staging-Mail ist erst nach dem Deploy möglich.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
