---
spec_file: docs/specs/modules/feat_3260_s1e_pruefkatalog_erwartete_form.md
spec_sha256: 7a4b5e0f951b2100e5f2e8e57402c2947400af2a86c4b5de778e4fb1ce2ee35f
spec_frozen_sha256: 736866b4f0037c5976b237d50288810105adef13f6bafc43bdfd63c3c48cda9e
---

# PO-Briefing: feat-3260-s1e-pruefkatalog-orte-matrix

- **Spec:** docs/specs/modules/feat_3260_s1e_pruefkatalog_erwartete_form.md
- **Issue:** #3260
- **Erstellt:** 2026-11-29

## Was gebaut wird

Die Mail-Prüfungen verlangen je Wert die richtige Form: Zahl, Wort, Symbol, Ampelpunkt oder Kompass, statt nur Zahl oder nicht Zahl.

## Definition of Done

Die Darstellungs-Tests schlagen rot an, wenn ein Wert in falscher Form erscheint, und sind sonst grün; Produktverhalten bleibt unverändert.

## Wie geprüft wird

Echte Mails beider Nutzerarten werden gegen die handgeschriebene Tabelle geprüft; SMS, Premium-SMS und Telegram-Textfälle sowie Orte-Matrix bleiben ausgenommen.

## Kritische Anmerkungen

- Abweichung: Statt Formfeld je Fall (verlangt) gibt es eine Tabellenzuordnung; keine Änderung an den Fall-Listen.
- Bekannte Renderer-Fehler (Gewitter roh, Ticket 3515) werden als Ausnahme toleriert, nicht behoben.

## Freigabe-Frage

Ist es für dich in Ordnung, dass die erwartete Form als Tabellenzuordnung statt als eigenes Feld je Prüffall geführt wird?

## Ampel

Ampel: rot
