---
spec_file: docs/specs/modules/feat_3260_s6a_spec_supersedes.md
spec_sha256: 261c0afb66de4ede22df318d07814e2449d61e6218c990532cf307dfee156ab1
spec_frozen_sha256: 0018c028bafd274f32031edea74d67b418d20fa8ba4c990ff371e2515ef124fa
---

# PO-Briefing: docs-3817-spec-supersedes

- **Spec:** docs/specs/modules/feat_3260_s6a_spec_supersedes.md
- **Issue:** #3817
- **Erstellt:** 2026-12-05

## Was gebaut wird

Überholte Vorgaben tragen künftig einen Hinweis, durch welche neuere sie abgelöst sind, und ein automatischer Test hält das aktuell.

## Definition of Done

Alte Vorgaben nennen ihre Nachfolger, die fünf ausgelieferten Vorgaben stehen nicht mehr auf Entwurf, und der Wächter-Test ist grün.

## Wie geprüft wird

Der Test prüft Verweise in beide Richtungen am echten Bestand und mit Probefällen; ob alle Entwürfe zutreffend sind, prüft er nicht.

## Kritische Anmerkungen

- Nur fünf benannte Vorgaben werden auf Entwurf geprüft; sonstige ausgelieferte Entwürfe fängt allein ein neuer Hinweis im Auslieferungsschritt.
- Die Bewölkungs-SMS-Vorgabe (Schritt 5) ist ausgenommen und kommt mit Issue #3816.
- Eine im Ticket genannte Vorgabe (gefühlte Temperatur) bekommt keinen Verweis; die Spec hält das für einen Nummernfehler.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
