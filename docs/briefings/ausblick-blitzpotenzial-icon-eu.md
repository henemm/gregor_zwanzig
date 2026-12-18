---
spec_file: docs/specs/modules/ausblick_blitzpotenzial_icon_eu.md
spec_sha256: e7090fc2c8b14b3ac80210e2686481cf0cd78097836ecd2f72131bf7ac4d7923
spec_frozen_sha256: ff3b9997b87e41286554165d9f6ba5367bbffbf86bf0858818c8179904c61c63
---

# PO-Briefing: ausblick-blitzpotenzial-icon-eu

- **Spec:** docs/specs/modules/ausblick_blitzpotenzial_icon_eu.md
- **Issue:** #3908
- **Erstellt:** 2026-12-18

## Was gebaut wird

Alle drei Ausblickstage in Orte- und Trip-Bericht zeigen Blitzpotenzial, auch Tag 2 und 3, ohne Hinweis im Bericht.

## Definition of Done

Echt zugestellte Staging-Mails für Orte und Trip zeigen an allen drei Ausblickstagen Blitzpotenzial und keinen Ersatzquellen-Hinweis.

## Wie geprüft wird

Tests mit aufgezeichneten Wetterdateien prüfen Logik und alle Kanäle; Live- und Staging-Proben belegen Berlin, Paris, Garmisch und echte Mails.

## Kritische Anmerkungen

- Beim Ausrollen springen die Gewitterstufen an Tag 2 und 3 einmalig, was Änderungsalarme auslösen kann (bewusst hingenommen).
- Ab Tag 2 gilt ein Dreier- oder Sechserwert: Gewitter erscheint höchstens zu früh, das Tagesmaximum stimmt.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
