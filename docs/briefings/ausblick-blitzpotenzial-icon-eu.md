---
spec_file: docs/specs/modules/ausblick_blitzpotenzial_icon_eu.md
spec_sha256: 4a1872bc9d7caee42a54f385daaf6eb9621d06d611e7bf5c74d9da80bd98b0dc
spec_frozen_sha256: 3047be3a256fd599fb3bafe5412517bb96e93935bcabc04047d5182c107a5b2b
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
