---
spec_file: docs/specs/modules/was_ist_neu.md
spec_sha256: 599264b3fabffb20ce52784dfebe0ded98dd7e3fb61cdaa59758d59e79c3bad9
spec_frozen_sha256: edc52b205ee1f47beba12ef8af66cf52d98c514036f6eba0f22863c55080cca0
---

# PO-Briefing: was-ist-neu-4120

- **Spec:** docs/specs/modules/was_ist_neu.md
- **Issue:** #4120
- **Erstellt:** 2026-12-28

## Was gebaut wird

Nutzer sehen bei jeder neuen Version in Alltagssprache, was neu ist: im Update-Hinweis und auf einer Seite „Was ist neu“.

## Definition of Done

Update-Hinweis nennt die Neuerung, das Menü führt zur Liste mit Kanal-Etiketten, überall steht „die Version „{n}““, auf Deutsch und Englisch.

## Wie geprüft wird

Automatische Tests belegen jede Anforderung aus Nutzersicht; Wirkung bei echter Auslieferung und die harte Pflichtprüfung lassen sich erst nach Deploy beobachten.

## Kritische Anmerkungen

- Pflichtprüfung (ohne Eintrag kein Merge) ist zunächst nur Hinweis, wird ab 04.01.2027 hart; Nachweis erst dann möglich.
- Zusätzlich zur Anfrage: Knopf „Nach neuer Version suchen“ und einmaliges „Aktualisiert“.
- Ohne Netz zeigt der Hinweis nur den Standardsatz „Kleine Verbesserungen und Fehlerbehebungen.“

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
