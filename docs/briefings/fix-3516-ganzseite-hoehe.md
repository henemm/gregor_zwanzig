---
spec_file: docs/specs/modules/fix_3516_ganzseite_hoehe.md
spec_sha256: 3ef563522b4b58cdad86eef84bb60004f9f2b228817ac81e62051a3ba38ba7b6
spec_frozen_sha256: 22c4afb4fab940cda7b656940b8eaa2d5db5c2ac04267a02e2e1c8589928e454
---

# PO-Briefing: fix-3516-ganzseite-hoehe

- **Spec:** docs/specs/modules/fix_3516_ganzseite_hoehe.md
- **Issue:** #3516
- **Erstellt:** 2026-11-28

## Was gebaut wird

Die Bildaufnahme für Abnahmen wartet, bis die Seite fertig nachgeladen hat, und liefert dann immer die volle Seitenhöhe.

## Definition of Done

Selbsttests belegen volle Höhe bei nachladenden Seiten und klare Fehler statt abgeschnittener Bilder; danach zeigen die erneut aufgenommenen Wetterbilder die ganze Seite.

## Wie geprüft wird

Selbsttests im echten Browser decken alle Kriterien ab; ob die echten Staging-Bilder vollständig sind, zeigt erst der spätere Abnahme-Lauf.

## Kritische Anmerkungen

- Ursache weicht vom Issue ab: nachladender Inhalt, kein Scroll-Container; das Warten ist zusätzlich, das Aufklappen nur Vorsorge.
- Etappen-, Orte- und Übersichtsbilder bei 1280 px sind laut Spec vollständig, nur kürzer als 900 px.
- Der erneute Abnahme-Lauf gehört nicht zu dieser Lieferung.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
