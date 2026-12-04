---
spec_file: docs/specs/modules/feat_3260_s3b2_pille_abo_ampel.md
spec_sha256: 94c240669dd35a56dcc26754b479442622646f1c1d45444e4fbecf651c4349c7
spec_frozen_sha256: fbc23fc555e3c4d79a6da955e9c59eb83572dc1d349d90d37c007a35d7ecce78
---

# PO-Briefing: feat-3260-s3b2-pille-abo-ampel

- **Spec:** docs/specs/modules/feat_3260_s3b2_pille_abo_ampel.md
- **Issue:** #3260
- **Erstellt:** 2026-12-03

## Was gebaut wird

Die Etappen-Pille zeigt dieselbe schlechteste Ampelfarbe wie das Briefing, in vier Stufen von OK bis Risiko.

## Definition of Done

Unter Allgemein zeigt die Pille bei Böen 46 km/h Kritisch, bei 85 % Bewölkung OK, und jeder Nutzer sieht seine eigene Ampel.

## Wie geprüft wird

Automatische Tests mit echten Daten vergleichen Pille und Briefing; bestimmtes Wetter lässt sich auf Staging nicht erzwingen, dort wird nur das Format geprüft.

## Kritische Anmerkungen

- Wind genau 70 km/h unter Allgemein wechselt von Achten auf Risiko; die Spec nennt das gewollt.
- Nicht verlangt: Fehlende oder abgewählte Werte färben auch den Mail-Stundenpunkt nicht mehr (Fehlerkorrektur).
- Exposition eskaliert die Pille nicht mehr; der SMS-Wettertoken bleibt unverändert.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
