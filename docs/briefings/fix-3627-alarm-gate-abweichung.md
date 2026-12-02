---
spec_file: docs/specs/modules/fix_3627_alarm_gate_abweichung.md
spec_sha256: 8a07b3e55093ae6e5484dd44482832dbb45dc9ea80b7ad01ab5f73a0cb6113a2
spec_frozen_sha256: e4c18fcc5287923b5178b4061ab5d8e8873fb3a46757f50f421fb9d0a1402e6d
---

# PO-Briefing: fix-3627-alarm-gate-abweichung

- **Spec:** docs/specs/modules/fix_3627_alarm_gate_abweichung.md
- **Issue:** #3627
- **Erstellt:** 2026-12-02

## Was gebaut wird

Änderungen an Alarm-Mails brauchen künftig auch eine bestandene Abweichungs-Alarm-Prüfung, und Prüfer melden bei fremdem Mailtyp kein Bestehen mehr.

## Definition of Done

Ein Commit an Alarm-Mail-Code wird ohne frische Radar- und Abweichungs-Prüfung abgelehnt, und eine fremde Mail lässt beide Prüfer durchfallen.

## Wie geprüft wird

Echte Läufe der Commit-Sperre und der Prüfer an echten Mail-Dateien belegen jede Anforderung; der Mailinhalt für Nutzer bleibt unberührt.

## Kritische Anmerkungen

- Alarm-Änderungen werden aufwendiger: zwei Nachweise statt einem; bewusst grob, da nicht unterschieden wird, welcher Alarm betroffen ist.
- Die Warn-Mail-Datei allein verlangt den Abweichungs-Nachweis nicht; eine sinnvolle Auslegung des Tickets.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
