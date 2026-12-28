---
spec_file: docs/specs/fast/ausnahmeliste-frontend-scheibe-c1.md
spec_sha256: 74830152246472922b4ebaaa980277a1d808ed34f81401d18c4338b9c4c6c8be
spec_frozen_sha256: a08942c8de6ce5ad89b0afd24f9140ed172f671f44d867d441f07cbf171dc086
---

# PO-Briefing: ausnahmeliste-frontend-scheibe-c

- **Spec:** docs/specs/fast/ausnahmeliste-frontend-scheibe-c1.md
- **Issue:** #4020
- **Erstellt:** 2026-12-28

## Was gebaut wird

Sieben Stellen in Anzeige-Bausteinen und Design-Seiten verlieren ihr fest eingebautes Metrik-Wissen; für Nutzer ändert sich nichts Sichtbares.

## Definition of Done

Die Prüfliste für Metrik-Wissen im Frontend zeigt nur noch vier statt elf Funde, und die Design-Seiten sehen unverändert aus.

## Wie geprüft wird

Automatische Tests prüfen Symbole, Farben und die Fundzahl; ob die Seiten optisch unverändert wirken, bestätigt nur eine Sichtprüfung auf Staging.

## Kritische Anmerkungen

- Ursprungsanfrage lag nur als Kurzfassung vor, der Ticket-Volltext wurde nicht gegengeprüft.
- Vier Funde bleiben bewusst offen (Korridor-Editor der Trips); das Ticket bleibt bis zur Folgescheibe offen.
- Die Design-Seite wird teils nur per Sichtprüfung belegt, nicht vollständig automatisch.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
