---
spec_file: docs/specs/modules/was_ist_neu.md
spec_sha256: 4a639e585c34768969547122079dce4b02802877746ca98fb14aee3c2dae159f
spec_frozen_sha256: b00aedb9399ceda4e3cbb7a7ba99ac0166cee0f18fd3a4e969a6b3e61ced7a13
---

# PO-Briefing: was-ist-neu-4120

- **Spec:** docs/specs/modules/was_ist_neu.md
- **Issue:** #4120
- **Erstellt:** 2026-12-28

## Was gebaut wird

Nutzer sehen bei jeder neuen Version in Alltagssprache, was neu ist, im Update-Hinweis und auf einer Seite „Was ist neu“.

## Definition of Done

Update-Hinweis zeigt die Neuerung, Menü führt zur Liste mit Kanal-Etiketten, der Menüfuß nennt die echte Versionsnummer, jeweils auf Deutsch und Englisch.

## Wie geprüft wird

Automatische Tests belegen jede Anforderung aus Nutzersicht; die Wirkung bei einer echten Auslieferung und die harte Pflichtprüfung werden erst nach Deploy beobachtet.

## Kritische Anmerkungen

- Die Pflichtprüfung (ohne Eintrag kein Merge) ist zunächst nur Hinweis und wird nach einer Woche hart.
- Zusätzlich zur Anfrage: Knopf „Nach neuer Version suchen“ und einmaliges „Aktualisiert“; ohne Netz zeigt der Hinweis nur den Standardsatz.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
