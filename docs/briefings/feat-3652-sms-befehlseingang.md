---
spec_file: docs/specs/modules/feat_3652_sms_befehlseingang.md
spec_sha256: 0c3bc8c677ebb909ab75765d31022d6ee64b98338c147047bfbca67187f99784
spec_frozen_sha256: ceaef2781fcd743ac989a7febe1f293db40aee9fc04b13077d0246ae85c4a41a
---

# PO-Briefing: feat-3652-sms-befehlseingang

- **Spec:** docs/specs/modules/feat_3652_sms_befehlseingang.md
- **Issue:** #3652
- **Erstellt:** 2026-12-01

## Was gebaut wird

Nutzer schicken Befehle per normaler SMS an Gregors Dienstnummer und erhalten die Antwort per SMS.

## Definition of Done

Auf Staging beantwortet Gregor eine echte SMS von der zweiten Nummer per SMS von der Dienstnummer, und alle Tests sind grün.

## Wie geprüft wird

Tests mit zwei Konten beweisen Trennung, Tageslimits, Länge und Absender; der echte Empfang wird nur auf Staging geprüft.

## Kritische Anmerkungen

- Erste Antwort-Erwartung "innerhalb der Poll-Zeit" ist ungenau; gemeint ist wohl der Fünf-Minuten-Takt.
- Alle normalen SMS kommen künftig von der Dienstnummer statt "Gregor"; vom PO entschieden, für Empfänger sichtbar.
- Funktionen-Seite und Konto-Anzeige der SMS-Antworten fehlen bis zum Folge-Ticket #3653.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
