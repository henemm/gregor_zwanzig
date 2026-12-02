---
spec_file: docs/specs/modules/fix_3550_formen_en_kompakt.md
spec_sha256: 523db74fcda07e950412a43d4b86dd31abea51708be0f1772908803d5bc81028
spec_frozen_sha256: bcdf8fbaaf39e344fa89eb46df95ffa770e24630b0343c3482ecc8a857e2706c
---

# PO-Briefing: fix-3550-formen-en-kompakt

- **Spec:** docs/specs/modules/fix_3550_formen_en_kompakt.md
- **Issue:** #3550
- **Erstellt:** 2026-12-01

## Was gebaut wird

Die automatische Darstellungsprüfung der Orte-Mails gilt künftig auch für Englisch, Kompakt-Mails und den einfachen Stundenverlauf.

## Definition of Done

Alle fünf Kriterien sind durch grüne Tests belegt, und das absichtliche Verfälschen einer Erwartung lässt die Prüfung nachweislich rot werden.

## Wie geprüft wird

Echt erzeugte deutsche und englische Orte-Mails werden stellenweise gegen die Soll-Tabelle geprüft; Produktcode bleibt unverändert, Gewitter auf Englisch bleibt ungeprüft.

## Kritische Anmerkungen

- Kompakt-Stundenverlauf wird nicht geprüft, weil Kompakt-Mails keinen zeigen; das Ticket nannte ihn mit.
- Englische Gewitterstufen bleiben ungeprüft (nicht im Katalog, dokumentierte Grenze).

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
